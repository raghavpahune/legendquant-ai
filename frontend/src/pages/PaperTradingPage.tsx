import { useState } from 'react';
import type {
  Account,
  Instrument,
  InstrumentScanItem,
  JournalEntry,
  OrderItem,
  PortfolioSummary,
  PositionItem,
  RiskEvaluation,
  SignalItem,
  StrategyDefinition,
} from '../types';

interface PaperTradingPageProps {
  accounts: Account[];
  selectedAccountId: string;
  onSelectAccount: (id: string) => void;
  strategies: StrategyDefinition[];
  instruments: Instrument[];
  scanResults: InstrumentScanItem[];
  signals: SignalItem[];
  orders: OrderItem[];
  positions: PositionItem[];
  portfolio: PortfolioSummary | null;
  journal: JournalEntry[];
  busy: boolean;
  onSeedSetup: () => Promise<void>;
  onScan: () => Promise<void>;
  onGenerateSignals: (instrumentId: string, strategyCode: string) => Promise<SignalItem[]>;
  onEvaluateRisk: (accountId: string, instrumentId: string, signalId?: string) => Promise<RiskEvaluation>;
  onSubmitOrder: (params: {
    account_id: string;
    instrument_id: string;
    signal_id: string;
    risk_decision_id: string;
    requested_quantity: number;
    limit_price: string;
    stop_price: string;
  }) => Promise<OrderItem>;
  onExecuteOrder: (orderId: string) => Promise<void>;
  onClosePosition: (positionId: string) => Promise<void>;
}

export function PaperTradingPage({
  accounts,
  selectedAccountId,
  onSelectAccount,
  strategies,
  instruments,
  scanResults,
  signals,
  orders,
  positions,
  portfolio,
  journal,
  busy,
  onSeedSetup,
  onScan,
  onGenerateSignals,
  onEvaluateRisk,
  onSubmitOrder,
  onExecuteOrder,
  onClosePosition,
}: PaperTradingPageProps) {
  const [selectedStrategy, setSelectedStrategy] = useState('sample_sma_volume');
  const [selectedInstrumentId, setSelectedInstrumentId] = useState('');
  const [selectedSignalId, setSelectedSignalId] = useState('');
  const [riskEval, setRiskEval] = useState<RiskEvaluation | null>(null);
  const [submittedOrderId, setSubmittedOrderId] = useState('');

  const effectiveInstId = selectedInstrumentId || instruments[0]?.id || '';
  const instSignals = signals.filter((s) => s.instrument_id === effectiveInstId);
  const effectiveSigId = selectedSignalId || instSignals[0]?.id || '';
  const openPos = positions.find((p) => p.status === 'open');
  const pendingOrder = orders.find((o) => o.id === submittedOrderId) ?? orders.find((o) => o.status === 'pending');

  const handleGenerate = async () => {
    if (!effectiveInstId) return;
    const generated = await onGenerateSignals(effectiveInstId, selectedStrategy);
    if (generated.length > 0) {
      setSelectedSignalId(generated[0].id);
    }
    setRiskEval(null);
  };

  const handleRiskEval = async () => {
    if (!selectedAccountId || !effectiveInstId) return;
    const res = await onEvaluateRisk(selectedAccountId, effectiveInstId, effectiveSigId || undefined);
    setRiskEval(res);
  };

  const handleSubmitOrder = async () => {
    if (!selectedAccountId || !effectiveInstId || !riskEval || !riskEval.approved || !effectiveSigId) return;
    const order = await onSubmitOrder({
      account_id: selectedAccountId,
      instrument_id: effectiveInstId,
      signal_id: effectiveSigId,
      risk_decision_id: riskEval.decision.id,
      requested_quantity: riskEval.decision.quantity,
      limit_price: riskEval.reference_price,
      stop_price: riskEval.stop_price,
    });
    setSubmittedOrderId(order.id);
  };

  return (
    <div>
      <div className="page-header">
        <div>
          <h2 className="page-title">Paper Trading Workbench</h2>
          <p className="page-desc">
            Step-by-step interactive paper execution pipeline backed by atomic database persistence. Live trading is permanently disabled.
          </p>
        </div>
        <button type="button" className="btn btn-secondary" disabled={busy} onClick={() => void onSeedSetup()}>
          Ensure Demo Account, Sample Strategy & Data
        </button>
      </div>

      <div className="stepper">
        <span className={`step-pill ${selectedAccountId ? 'done' : 'active'}`}>1. Account</span>
        <span className={`step-pill ${strategies.length > 0 ? 'done' : 'active'}`}>2. Strategy</span>
        <span className={`step-pill ${scanResults.length > 0 ? 'done' : ''}`}>3. Scan</span>
        <span className={`step-pill ${instSignals.length > 0 ? 'done' : ''}`}>4. Signals</span>
        <span className={`step-pill ${riskEval?.approved ? 'done' : ''}`}>5. Risk Check</span>
        <span className={`step-pill ${orders.length > 0 ? 'done' : ''}`}>6. Order</span>
        <span className={`step-pill ${openPos ? 'done' : ''}`}>7. Execution / Position</span>
        <span className={`step-pill ${journal.length > 0 ? 'done' : ''}`}>8. Portfolio / Journal</span>
      </div>

      <div className="card">
        <h3 className="card-title">Step 1–3: Account, Strategy & Instrument Scan</h3>
        <div className="form-grid">
          <div className="field">
            <label htmlFor="wf-account">Paper Account</label>
            <select
              id="wf-account"
              value={selectedAccountId}
              onChange={(e) => onSelectAccount(e.target.value)}
            >
              {accounts.map((a) => (
                <option key={a.id} value={a.id}>
                  {a.name} (Cash: ₹{a.cash})
                </option>
              ))}
            </select>
          </div>
          <div className="field">
            <label htmlFor="wf-strategy">Strategy</label>
            <select
              id="wf-strategy"
              value={selectedStrategy}
              onChange={(e) => setSelectedStrategy(e.target.value)}
            >
              <option value="sample_sma_volume">sample_sma_volume (Experimental)</option>
              {strategies
                .filter((s) => s.code !== 'sample_sma_volume')
                .map((s) => (
                  <option key={s.id} value={s.code}>
                    {s.code} ({s.status})
                  </option>
                ))}
            </select>
          </div>
          <div className="field">
            <label htmlFor="wf-instrument">Instrument</label>
            <select
              id="wf-instrument"
              value={effectiveInstId}
              onChange={(e) => setSelectedInstrumentId(e.target.value)}
            >
              {instruments.length === 0 ? (
                <option value="">No instruments ingested</option>
              ) : (
                instruments.map((inst) => (
                  <option key={inst.id} value={inst.id}>
                    {inst.symbol}@{inst.exchange} ({inst.provenance})
                  </option>
                ))
              )}
            </select>
          </div>
        </div>
        <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
          <button type="button" className="btn btn-secondary" disabled={busy} onClick={() => void onScan()}>
            Scan Instruments
          </button>
          <button
            type="button"
            className="btn btn-primary"
            disabled={busy || !effectiveInstId}
            onClick={() => void handleGenerate()}
          >
            Generate Signals
          </button>
        </div>
      </div>

      <div className="card">
        <h3 className="card-title">Step 4–6: Signal Selection, Risk Validation & Order Submission</h3>
        <div className="form-grid">
          <div className="field">
            <label htmlFor="wf-signal">Persisted Signal</label>
            <select
              id="wf-signal"
              value={effectiveSigId}
              onChange={(e) => setSelectedSignalId(e.target.value)}
            >
              {instSignals.length === 0 ? (
                <option value="">No signals generated yet</option>
              ) : (
                instSignals.map((sig) => (
                  <option key={sig.id} value={sig.id}>
                    {sig.direction.toUpperCase()} · {sig.bar_time}
                  </option>
                ))
              )}
            </select>
          </div>
        </div>

        <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', marginBottom: 12 }}>
          <button
            type="button"
            className="btn btn-primary"
            disabled={busy || !selectedAccountId || !effectiveInstId}
            onClick={() => void handleRiskEval()}
          >
            Validate with Risk Engine
          </button>
          <button
            type="button"
            className="btn btn-primary"
            disabled={busy || !riskEval || !riskEval.approved || !effectiveSigId}
            onClick={() => void handleSubmitOrder()}
          >
            Submit Paper Buy Order
          </button>
        </div>

        {riskEval && (
          <div className={`banner ${riskEval.approved ? 'banner-ok' : 'banner-error'}`} style={{ marginBottom: 0 }}>
            <strong>Risk Verdict: {riskEval.decision.verdict.toUpperCase()}</strong> — {riskEval.decision.reason}.{' '}
            Quantity: <span className="num">{riskEval.decision.quantity}</span> · Ref Price:{' '}
            <span className="num">{riskEval.reference_price}</span> · Stop:{' '}
            <span className="num">{riskEval.stop_price}</span> · Potential Loss:{' '}
            <span className="num">₹{riskEval.decision.potential_loss}</span>
          </div>
        )}
      </div>

      <div className="card">
        <h3 className="card-title">Step 7–8: Execution, Position, Portfolio & Journal</h3>
        <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap', marginBottom: 12 }}>
          <button
            type="button"
            className="btn btn-primary"
            disabled={busy || !pendingOrder || (pendingOrder.status !== 'pending' && pendingOrder.status !== 'partial')}
            onClick={() => pendingOrder && void onExecuteOrder(pendingOrder.id)}
          >
            Execute Pending Order
          </button>
          <button
            type="button"
            className="btn btn-secondary"
            disabled={busy || !openPos}
            onClick={() => openPos && void onClosePosition(openPos.id)}
          >
            Close Open Position & Record Journal
          </button>
        </div>

        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))', gap: 12, fontSize: 13 }}>
          <div>
            <strong>Pending Order:</strong>{' '}
            {pendingOrder ? `${pendingOrder.side.toUpperCase()} ${pendingOrder.requested_quantity} (${pendingOrder.status})` : 'None'}
          </div>
          <div>
            <strong>Open Position:</strong>{' '}
            {openPos ? `${openPos.quantity} sh @ ${openPos.average_price} (Stop ${openPos.stop_price})` : 'Flat'}
          </div>
          <div>
            <strong>Portfolio Cash:</strong>{' '}
            {portfolio ? `₹ ${portfolio.cash} (Total Eq: ₹ ${portfolio.total_equity})` : '—'}
          </div>
          <div>
            <strong>Journal Entries:</strong> {journal.length}
          </div>
        </div>
      </div>
    </div>
  );
}
