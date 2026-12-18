import { useState, type FormEvent } from 'react';
import type { BacktestRunResult, Instrument } from '../types';

interface BacktestingPageProps {
  instruments: Instrument[];
  result: BacktestRunResult | null;
  busy: boolean;
  onRunBacktest: (params: {
    instrument_id?: string;
    initial_cash: string;
    risk_fraction: string;
    stop_fraction: string;
    volume_participation: string;
    target_fraction?: string;
  }) => Promise<void>;
}

export function BacktestingPage({
  instruments,
  result,
  busy,
  onRunBacktest,
}: BacktestingPageProps) {
  const [instrumentId, setInstrumentId] = useState('');
  const [initialCash, setInitialCash] = useState('1000000.00');
  const [riskFraction, setRiskFraction] = useState('0.01');
  const [stopFraction, setStopFraction] = useState('0.02');
  const [participation, setParticipation] = useState('1.0');
  const [targetFraction, setTargetFraction] = useState('');

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    await onRunBacktest({
      ...(instrumentId ? { instrument_id: instrumentId } : {}),
      initial_cash: initialCash,
      risk_fraction: riskFraction,
      stop_fraction: stopFraction,
      volume_participation: participation,
      ...(targetFraction.trim() ? { target_fraction: targetFraction.trim() } : {}),
    });
  };

  return (
    <div>
      <div className="page-header">
        <div>
          <h2 className="page-title">Backtesting</h2>
          <p className="page-desc">
            Deterministic non-mutating simulation using the Phase 1/2 engine. Does not alter paper account balances or historical journals.
          </p>
        </div>
      </div>

      <div className="card">
        <form onSubmit={(e) => void handleSubmit(e)}>
          <div className="form-grid">
            <div className="field">
              <label htmlFor="bt-inst">Data Source</label>
              <select
                id="bt-inst"
                value={instrumentId}
                onChange={(e) => setInstrumentId(e.target.value)}
              >
                <option value="">Sample CSV Fixture (LQDEMO@SAMPLE)</option>
                {instruments.map((inst) => (
                  <option key={inst.id} value={inst.id}>
                    {inst.symbol}@{inst.exchange} ({inst.provenance})
                  </option>
                ))}
              </select>
            </div>
            <div className="field">
              <label htmlFor="bt-cash">Initial Cash</label>
              <input id="bt-cash" value={initialCash} onChange={(e) => setInitialCash(e.target.value)} />
            </div>
            <div className="field">
              <label htmlFor="bt-risk">Risk Fraction</label>
              <input id="bt-risk" value={riskFraction} onChange={(e) => setRiskFraction(e.target.value)} />
            </div>
            <div className="field">
              <label htmlFor="bt-stop">Stop Fraction</label>
              <input id="bt-stop" value={stopFraction} onChange={(e) => setStopFraction(e.target.value)} />
            </div>
            <div className="field">
              <label htmlFor="bt-part">Volume Participation (0..1]</label>
              <input id="bt-part" value={participation} onChange={(e) => setParticipation(e.target.value)} />
            </div>
            <div className="field">
              <label htmlFor="bt-tgt">Optional Target Fraction</label>
              <input
                id="bt-tgt"
                placeholder="e.g. 0.05"
                value={targetFraction}
                onChange={(e) => setTargetFraction(e.target.value)}
              />
            </div>
          </div>
          <button type="submit" className="btn btn-primary" disabled={busy}>
            Run Simulation Backtest
          </button>
        </form>
      </div>

      {result && (
        <>
          <div className="kpi-grid">
            <div className="kpi-card">
              <div className="kpi-label">Total Equity</div>
              <div className="kpi-value num">₹ {result.total_equity}</div>
            </div>
            <div className="kpi-card">
              <div className="kpi-label">Realized P&L</div>
              <div className={`kpi-value num ${Number(result.realized_pnl) >= 0 ? 'positive' : 'negative'}`}>
                ₹ {result.realized_pnl}
              </div>
            </div>
            <div className="kpi-card">
              <div className="kpi-label">Total Fees / Slippage</div>
              <div className="kpi-value num">₹ {result.total_fees} / ₹ {result.total_slippage}</div>
            </div>
            <div className="kpi-card">
              <div className="kpi-label">Bars / Trades</div>
              <div className="kpi-value num">{result.bars_evaluated} / {result.trades.length}</div>
            </div>
          </div>

          <div className="card">
            <h3 className="card-title">Simulated Trades ({result.source_label})</h3>
            {result.trades.length === 0 ? (
              <p style={{ margin: 0, color: '#475569' }}>No closed trades in this run (open qty: {result.open_quantity}).</p>
            ) : (
              <div className="table-wrap">
                <table>
                  <thead>
                    <tr>
                      <th>Entry Time</th>
                      <th>Entry Price</th>
                      <th>Exit Time</th>
                      <th>Exit Price</th>
                      <th>Qty</th>
                      <th>Net P&L</th>
                      <th>Reason</th>
                    </tr>
                  </thead>
                  <tbody>
                    {result.trades.map((t, idx) => (
                      <tr key={`${t.entry_time}-${idx}`}>
                        <td className="mono" style={{ fontSize: 12 }}>{t.entry_time}</td>
                        <td className="num">{t.entry_price}</td>
                        <td className="mono" style={{ fontSize: 12 }}>{t.exit_time}</td>
                        <td className="num">{t.exit_price}</td>
                        <td className="num">{t.quantity}</td>
                        <td className={`num ${Number(t.net_pnl) >= 0 ? 'positive' : 'negative'}`}>₹ {t.net_pnl}</td>
                        <td className="mono">{t.exit_reason}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </>
      )}
    </div>
  );
}
