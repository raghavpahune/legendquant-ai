import { useMemo, useState, type FormEvent } from 'react';
import { EquityChart } from '../components/EquityChart';
import type {
  AdjustmentMode,
  Instrument,
  ResearchBacktestPayload,
  ResearchBacktestResult,
  ResearchRunDetail,
  ResearchRunSummary,
  ResearchStrategyItem,
  StrategyComparisonPayload,
  StrategyComparisonResult,
  WalkForwardPayload,
  WalkForwardResult,
} from '../types';

type ResearchTab = 'analytics' | 'compare' | 'walk-forward' | 'history';

interface QuantResearchPageProps {
  instruments: Instrument[];
  researchStrategies: ResearchStrategyItem[];
  researchRuns: ResearchRunSummary[];
  busy: boolean;
  onRunResearchBacktest: (payload: ResearchBacktestPayload) => Promise<ResearchBacktestResult>;
  onRunWalkForward: (payload: WalkForwardPayload) => Promise<WalkForwardResult>;
  onRunCompare: (payload: StrategyComparisonPayload) => Promise<StrategyComparisonResult>;
  onRefreshHistory: () => Promise<void>;
  onLoadRunDetail: (runId: string) => Promise<ResearchRunDetail>;
}

export function QuantResearchPage({
  instruments,
  researchStrategies,
  researchRuns,
  busy,
  onRunResearchBacktest,
  onRunWalkForward,
  onRunCompare,
  onRefreshHistory,
  onLoadRunDetail,
}: QuantResearchPageProps) {
  const [tab, setTab] = useState<ResearchTab>('analytics');

  // Shared configuration inputs
  const [strategyCode, setStrategyCode] = useState('quant_momentum');
  const [selectedIds, setSelectedIds] = useState<string[]>([]);
  const [benchmarkId, setBenchmarkId] = useState('');
  const [includeSample, setIncludeSample] = useState(false);
  const [startDate, setStartDate] = useState('');
  const [endDate, setEndDate] = useState('');
  const [initialCash, setInitialCash] = useState('1000000.00');
  const [feeBps, setFeeBps] = useState('5');
  const [slippageBps, setSlippageBps] = useState('5');
  const [participation, setParticipation] = useState('1.0');
  const [maxPositions, setMaxPositions] = useState('5');
  const [adjustmentMode, setAdjustmentMode] = useState<AdjustmentMode>('split_bonus');

  // Walk-forward params
  const [wfSplits, setWfSplits] = useState('3');
  const [wfTrainRatio, setWfTrainRatio] = useState('0.70');
  const [wfEmbargo, setWfEmbargo] = useState('1');

  // Strategy comparison picker
  const [compareCodes, setCompareCodes] = useState<string[]>([
    'quant_momentum',
    'minervini',
    'quant_mean_reversion',
    'weinstein',
  ]);

  // Results state
  const [btResult, setBtResult] = useState<ResearchBacktestResult | null>(null);
  const [wfResult, setWfResult] = useState<WalkForwardResult | null>(null);
  const [cmpResult, setCmpResult] = useState<StrategyComparisonResult | null>(null);
  const [historyFilter, setHistoryFilter] = useState<string>('all');
  const [inspectedRun, setInspectedRun] = useState<ResearchRunDetail | null>(null);

  const selectableInstruments = useMemo(
    () => (includeSample ? instruments : instruments.filter((i) => i.is_sample === 0)),
    [instruments, includeSample],
  );
  const realBenchmarks = useMemo(
    () => instruments.filter((i) => i.is_sample === 0),
    [instruments],
  );
  const filteredRuns = useMemo(() => {
    if (historyFilter === 'all') return researchRuns;
    return researchRuns.filter((r) => r.run_type === historyFilter);
  }, [researchRuns, historyFilter]);

  const toggleInstrument = (id: string) => {
    setSelectedIds((prev) =>
      prev.includes(id) ? prev.filter((item) => item !== id) : [...prev, id],
    );
  };

  const toggleCompareCode = (code: string) => {
    setCompareCodes((prev) =>
      prev.includes(code) ? prev.filter((c) => c !== code) : [...prev, code],
    );
  };

  const handleBacktestSubmit = async (e: FormEvent) => {
    e.preventDefault();
    try {
      const res = await onRunResearchBacktest({
        strategy_code: strategyCode,
        instrument_ids: selectedIds,
        benchmark_instrument_id: benchmarkId || null,
        timeframe: '1d',
        include_sample: includeSample,
        start_date: startDate || null,
        end_date: endDate || null,
        initial_cash: initialCash,
        fee_bps: feeBps,
        slippage_bps: slippageBps,
        volume_participation: participation,
        max_positions: Number(maxPositions) || 5,
        adjustment_mode: adjustmentMode,
      });
      setBtResult(res);
    } catch {
      // Top-level alert banner handles error state cleanly
    }
  };

  const handleWalkForwardSubmit = async (e: FormEvent) => {
    e.preventDefault();
    try {
      const wf = await onRunWalkForward({
        strategy_code: strategyCode,
        instrument_ids: selectedIds,
        benchmark_instrument_id: benchmarkId || null,
        timeframe: '1d',
        include_sample: includeSample,
        n_splits: Number(wfSplits) || 3,
        train_ratio: wfTrainRatio,
        embargo_bars: Number(wfEmbargo) || 1,
        initial_cash: initialCash,
        fee_bps: feeBps,
        slippage_bps: slippageBps,
        volume_participation: participation,
        max_positions: Number(maxPositions) || 5,
        adjustment_mode: adjustmentMode,
      });
      setWfResult(wf);
    } catch {
      // Handled via top-level alert banner
    }
  };

  const handleCompareSubmit = async (e: FormEvent) => {
    e.preventDefault();
    try {
      const cmp = await onRunCompare({
        strategy_codes: compareCodes,
        instrument_ids: selectedIds,
        benchmark_instrument_id: benchmarkId || null,
        timeframe: '1d',
        include_sample: includeSample,
        start_date: startDate || null,
        end_date: endDate || null,
        initial_cash: initialCash,
        fee_bps: feeBps,
        slippage_bps: slippageBps,
        volume_participation: participation,
        max_positions: Number(maxPositions) || 5,
        adjustment_mode: adjustmentMode,
      });
      setCmpResult(cmp);
    } catch {
      // Handled via top-level alert banner
    }
  };

  const strategyChoices = researchStrategies.length > 0
    ? researchStrategies.map((s) => ({ code: s.code, label: `${s.name} (${s.research_category})` }))
    : [
        { code: 'quant_momentum', label: 'Cross-Horizon Momentum (Momentum)' },
        { code: 'minervini', label: 'Mark Minervini — Trend Template (Trend Following)' },
        { code: 'quant_mean_reversion', label: 'Uptrend Pullback Mean Reversion (Mean Reversion)' },
        { code: 'weinstein', label: 'Stan Weinstein — Stage Analysis (Breakout)' },
        { code: 'sample_sma_volume', label: 'Sample SMA & Volume Cross (Volume-Based)' },
        { code: 'quant_multifactor', label: 'Multi-Factor Composite (Multi-Factor)' },
      ];

  return (
    <div>
      <div className="page-header">
        <div>
          <h2 className="page-title">Quantitative Research Engine</h2>
          <p className="page-desc">
            Causal multi-stock historical simulation, walk-forward out-of-sample validation, market-regime analytics, and persisted research history. Paper-only; live trading disabled.
          </p>
        </div>
        <button
          type="button"
          className="btn btn-secondary"
          disabled={busy}
          onClick={() => void onRefreshHistory()}
        >
          Refresh History
        </button>
      </div>

      <div className="subtab-bar" role="tablist" aria-label="Quantitative Research tabs">
        <button
          type="button"
          role="tab"
          aria-selected={tab === 'analytics'}
          className={`subtab-btn ${tab === 'analytics' ? 'active' : ''}`}
          onClick={() => setTab('analytics')}
        >
          Backtest &amp; Performance Analytics
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={tab === 'compare'}
          className={`subtab-btn ${tab === 'compare' ? 'active' : ''}`}
          onClick={() => setTab('compare')}
        >
          Strategy Comparison
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={tab === 'walk-forward'}
          className={`subtab-btn ${tab === 'walk-forward' ? 'active' : ''}`}
          onClick={() => setTab('walk-forward')}
        >
          Walk-Forward Validation
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={tab === 'history'}
          className={`subtab-btn ${tab === 'history' ? 'active' : ''}`}
          onClick={() => setTab('history')}
        >
          Research History ({researchRuns.length})
        </button>
      </div>

      {tab !== 'history' && (
        <div className="card">
          <h3 className="card-title">Universe, Costs &amp; Risk Simulation Scope</h3>
          <div className="form-grid">
            <div className="field">
              <label htmlFor="qr-bench">Benchmark Index</label>
              <select
                id="qr-bench"
                value={benchmarkId}
                onChange={(e) => setBenchmarkId(e.target.value)}
              >
                <option value="">None / Equal-Weight Proxy</option>
                {realBenchmarks.map((b) => (
                  <option key={b.id} value={b.id}>
                    {b.symbol}@{b.exchange} ({b.provenance})
                  </option>
                ))}
              </select>
            </div>
            <div className="field">
              <label htmlFor="qr-cash">Initial Capital (₹)</label>
              <input id="qr-cash" value={initialCash} onChange={(e) => setInitialCash(e.target.value)} />
            </div>
            <div className="field">
              <label htmlFor="qr-fee">Transaction Fee (bps)</label>
              <input id="qr-fee" value={feeBps} onChange={(e) => setFeeBps(e.target.value)} />
            </div>
            <div className="field">
              <label htmlFor="qr-slip">Slippage (bps)</label>
              <input id="qr-slip" value={slippageBps} onChange={(e) => setSlippageBps(e.target.value)} />
            </div>
            <div className="field">
              <label htmlFor="qr-part">Volume Participation (0..1]</label>
              <input id="qr-part" value={participation} onChange={(e) => setParticipation(e.target.value)} />
            </div>
            <div className="field">
              <label htmlFor="qr-maxpos">Max Open Positions</label>
              <input id="qr-maxpos" value={maxPositions} onChange={(e) => setMaxPositions(e.target.value)} />
            </div>
            <div className="field">
              <label htmlFor="qr-adj-mode">Corporate Action Mode</label>
              <select
                id="qr-adj-mode"
                value={adjustmentMode}
                onChange={(e) => setAdjustmentMode(e.target.value as AdjustmentMode)}
              >
                <option value="split_bonus">Split + Bonus Adjusted</option>
                <option value="split_bonus_dividend">Split + Bonus + Dividend</option>
                <option value="unadjusted">Unadjusted (+ Open Position Continuity)</option>
              </select>
            </div>
            {tab !== 'walk-forward' && (
              <>
                <div className="field">
                  <label htmlFor="qr-start">Start Date (Optional)</label>
                  <input id="qr-start" type="date" value={startDate} onChange={(e) => setStartDate(e.target.value)} />
                </div>
                <div className="field">
                  <label htmlFor="qr-end">End Date (Optional)</label>
                  <input id="qr-end" type="date" value={endDate} onChange={(e) => setEndDate(e.target.value)} />
                </div>
              </>
            )}
          </div>

          <div style={{ marginBottom: 10 }}>
            <div style={{ fontSize: 13, fontWeight: 600, marginBottom: 6 }}>
              Target Instruments ({selectedIds.length === 0 ? 'All available in scope' : `${selectedIds.length} selected`}):
            </div>
            <div style={{ display: 'flex', flexWrap: 'wrap', gap: 10 }}>
              {selectableInstruments.length === 0 ? (
                <span className="muted" style={{ fontSize: 13 }}>
                  No instruments loaded for current filter. Ingest NSE/BSE historical data or enable sample inclusion below.
                </span>
              ) : (
                selectableInstruments.map((inst) => (
                  <label key={inst.id} className="checkbox-row">
                    <input
                      type="checkbox"
                      checked={selectedIds.includes(inst.id)}
                      onChange={() => toggleInstrument(inst.id)}
                    />
                    <span>
                      {inst.symbol}@{inst.exchange}{' '}
                      <span className="muted" style={{ fontSize: 11 }}>
                        ({inst.is_sample === 1 ? 'SYNTHETIC' : inst.provenance})
                      </span>
                    </span>
                  </label>
                ))
              )}
            </div>
          </div>

          <label className="checkbox-row">
            <input
              type="checkbox"
              checked={includeSample}
              onChange={(e) => {
                setIncludeSample(e.target.checked);
                if (!e.target.checked) {
                  setSelectedIds((prev) =>
                    prev.filter((id) => instruments.find((i) => i.id === id)?.is_sample === 0),
                  );
                }
              }}
            />
            Allow synthetic sample fixture in universe (explicitly warned as non-real data)
          </label>
        </div>
      )}

      {tab === 'analytics' && (
        <div>
          <div className="card">
            <h3 className="card-title">Run Historical Backtest &amp; Performance Analytics</h3>
            <form onSubmit={(e) => void handleBacktestSubmit(e)} style={{ display: 'flex', gap: 12, flexWrap: 'wrap', alignItems: 'end' }}>
              <div className="field" style={{ minWidth: 280, flex: 1 }}>
                <label htmlFor="qr-strategy">Strategy</label>
                <select
                  id="qr-strategy"
                  value={strategyCode}
                  onChange={(e) => setStrategyCode(e.target.value)}
                >
                  {strategyChoices.map((s) => (
                    <option key={s.code} value={s.code}>
                      {s.label}
                    </option>
                  ))}
                </select>
              </div>
              <button type="submit" className="btn btn-primary" disabled={busy}>
                Run Research Backtest
              </button>
            </form>
          </div>

          {btResult && (
            <div>
              {btResult.metrics.sample_sufficiency !== 'SUFFICIENT' && (
                <div className="banner banner-warn">
                  <strong>Sample Sufficiency ({btResult.metrics.sample_sufficiency}):</strong>{' '}
                  {btResult.metrics.sufficiency_notes.join(' · ')}
                </div>
              )}
              {btResult.warnings.length > 0 && (
                <div className="banner banner-warn">
                  {btResult.warnings.join(' · ')}
                </div>
              )}

              <div className="kpi-grid">
                <div className="kpi-card">
                  <div className="kpi-label">Total Return</div>
                  <div className={`kpi-value num ${Number(btResult.metrics.total_return_pct) >= 0 ? 'positive' : 'negative'}`}>
                    {btResult.metrics.total_return_pct}%
                  </div>
                </div>
                <div className="kpi-card">
                  <div className="kpi-label">CAGR (Annualized)</div>
                  <div className="kpi-value num">
                    {btResult.metrics.cagr_pct !== null ? `${btResult.metrics.cagr_pct}%` : 'Insufficient (<90d)'}
                  </div>
                </div>
                <div className="kpi-card">
                  <div className="kpi-label">Max Drawdown</div>
                  <div className="kpi-value num negative">{btResult.metrics.max_drawdown_pct}%</div>
                </div>
                <div className="kpi-card">
                  <div className="kpi-label">Sharpe / Sortino</div>
                  <div className="kpi-value num">
                    {btResult.metrics.sharpe_ratio ?? 'N/A'} / {btResult.metrics.sortino_ratio ?? 'N/A'}
                  </div>
                </div>
                <div className="kpi-card">
                  <div className="kpi-label">Win Rate / Profit Factor</div>
                  <div className="kpi-value num">
                    {btResult.metrics.win_rate_pct !== null ? `${btResult.metrics.win_rate_pct}%` : 'N/A'} / {btResult.metrics.profit_factor ?? 'N/A'}
                  </div>
                </div>
                <div className="kpi-card">
                  <div className="kpi-label">Trades / Avg Hold</div>
                  <div className="kpi-value num">
                    {btResult.metrics.trade_count} ({btResult.metrics.avg_holding_days ?? '—'}d)
                  </div>
                </div>
                <div className="kpi-card">
                  <div className="kpi-label">Benchmark Excess</div>
                  <div className="kpi-value num">
                    {btResult.metrics.excess_return_pct !== null ? `${btResult.metrics.excess_return_pct}%` : 'No Benchmark'}
                  </div>
                </div>
                <div className="kpi-card">
                  <div className="kpi-label">Fees &amp; Slippage</div>
                  <div className="kpi-value num">
                    ₹ {btResult.metrics.total_fees} / ₹ {btResult.metrics.total_slippage}
                  </div>
                </div>
              </div>

              <div className="card">
                <EquityChart
                  points={btResult.equity_curve}
                  title={`${btResult.strategy_code} (${btResult.start_date} to ${btResult.end_date})`}
                />
              </div>

              {btResult.applied_corporate_actions && btResult.applied_corporate_actions.length > 0 && (
                <div className="card">
                  <h3 className="card-title">
                    Corporate Action Adjustments Applied ({btResult.adjustment_mode ?? adjustmentMode})
                  </h3>
                  <div className="table-wrap">
                    <table>
                      <thead>
                        <tr>
                          <th>Symbol</th>
                          <th>Type</th>
                          <th>Ex-Date</th>
                          <th>Share Factor</th>
                          <th>Price Factor</th>
                          <th>Bars Adjusted</th>
                          <th>Source</th>
                        </tr>
                      </thead>
                      <tbody>
                        {btResult.applied_corporate_actions.map((ca, idx) => (
                          <tr key={`${ca.action_id}-${idx}`}>
                            <td><strong>{ca.symbol}</strong></td>
                            <td><span className="badge badge-paper">{ca.action_type}</span></td>
                            <td className="mono">{ca.ex_date}</td>
                            <td className="num">{ca.share_factor}</td>
                            <td className="num">{ca.price_factor}</td>
                            <td className="num">{ca.bars_affected}</td>
                            <td className="mono">{ca.source}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              )}

              {btResult.position_adjustments && btResult.position_adjustments.length > 0 && (
                <div className="card">
                  <h3 className="card-title">Open-Position Continuity Events Across Ex-Dates</h3>
                  <div className="table-wrap">
                    <table>
                      <thead>
                        <tr>
                          <th>Symbol</th>
                          <th>Ex-Date</th>
                          <th>Action</th>
                          <th>Qty (Before → After)</th>
                          <th>Avg Entry (Before → After)</th>
                          <th>Stop (Before → After)</th>
                          <th>Frac Entitlement</th>
                        </tr>
                      </thead>
                      <tbody>
                        {btResult.position_adjustments.map((pe, idx) => (
                          <tr key={`${pe.symbol}-${pe.ex_date}-${idx}`}>
                            <td><strong>{pe.symbol}</strong></td>
                            <td className="mono">{pe.ex_date}</td>
                            <td><span className="badge badge-paper">{pe.action_type}</span></td>
                            <td className="num">{pe.before_quantity} → {pe.after_quantity}</td>
                            <td className="num">{pe.before_average_price} → {pe.after_average_price}</td>
                            <td className="num">{pe.before_stop_price} → {pe.after_stop_price}</td>
                            <td className="num">{pe.fractional_entitlement}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              )}

              <div className="card">
                <h3 className="card-title">Market-Regime Performance Breakdown</h3>
                <div className="table-wrap">
                  <table>
                    <thead>
                      <tr>
                        <th>Causal Regime</th>
                        <th>Bars</th>
                        <th>Segment Return</th>
                        <th>Avg Bar Return</th>
                        <th>Trades Entered</th>
                        <th>Win Rate</th>
                      </tr>
                    </thead>
                    <tbody>
                      {btResult.regime_breakdown.map((reg) => (
                        <tr key={reg.regime}>
                          <td><strong>{reg.regime}</strong></td>
                          <td className="num">{reg.bars_count}</td>
                          <td className={`num ${Number(reg.segment_return_pct) >= 0 ? 'positive' : 'negative'}`}>
                            {reg.segment_return_pct}%
                          </td>
                          <td className="num">{reg.avg_bar_return_pct}%</td>
                          <td className="num">{reg.trade_count}</td>
                          <td className="num">{reg.win_rate_pct !== null ? `${reg.win_rate_pct}%` : '—'}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>

              <div className="card">
                <h3 className="card-title">Simulated Trades ({btResult.trades.length})</h3>
                {btResult.trades.length === 0 ? (
                  <p className="muted" style={{ margin: 0 }}>
                    No closed trades executed in this window (open positions: {btResult.metrics.open_positions_count}).
                  </p>
                ) : (
                  <div className="table-wrap">
                    <table>
                      <thead>
                        <tr>
                          <th>Symbol</th>
                          <th>Entry</th>
                          <th>Exit</th>
                          <th>Qty</th>
                          <th>Hold (d)</th>
                          <th>Fees / Slip</th>
                          <th>Net P&amp;L</th>
                          <th>Return %</th>
                          <th>Reason</th>
                          <th>Regime</th>
                        </tr>
                      </thead>
                      <tbody>
                        {btResult.trades.map((tr, i) => (
                          <tr key={`${tr.symbol}-${tr.entry_time}-${i}`}>
                            <td><strong>{tr.symbol}</strong></td>
                            <td className="num">{tr.entry_price} <span className="muted mono" style={{ fontSize: 11 }}>{tr.entry_time.slice(0, 10)}</span></td>
                            <td className="num">{tr.exit_price} <span className="muted mono" style={{ fontSize: 11 }}>{tr.exit_time.slice(0, 10)}</span></td>
                            <td className="num">{tr.quantity}</td>
                            <td className="num">{tr.holding_days}</td>
                            <td className="num">{tr.fees} / {tr.slippage}</td>
                            <td className={`num ${Number(tr.net_pnl) >= 0 ? 'positive' : 'negative'}`}>₹ {tr.net_pnl}</td>
                            <td className={`num ${Number(tr.return_pct) >= 0 ? 'positive' : 'negative'}`}>{tr.return_pct}%</td>
                            <td className="mono">{tr.exit_reason}</td>
                            <td>{tr.regime_at_entry}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </div>
            </div>
          )}
        </div>
      )}

      {tab === 'compare' && (
        <div>
          <div className="card">
            <h3 className="card-title">Side-by-Side Strategy Comparison</h3>
            <form onSubmit={(e) => void handleCompareSubmit(e)}>
              <div style={{ display: 'flex', flexWrap: 'wrap', gap: 12, marginBottom: 14 }}>
                {strategyChoices.map((s) => (
                  <label key={s.code} className="checkbox-row">
                    <input
                      type="checkbox"
                      checked={compareCodes.includes(s.code)}
                      onChange={() => toggleCompareCode(s.code)}
                    />
                    <span>{s.label}</span>
                  </label>
                ))}
              </div>
              <button type="submit" className="btn btn-primary" disabled={busy || compareCodes.length === 0}>
                Compare Selected Strategies ({compareCodes.length})
              </button>
            </form>
          </div>

          {cmpResult && (
            <div className="card">
              <h3 className="card-title">
                Comparison Results ({cmpResult.start_date} to {cmpResult.end_date})
              </h3>
              <div className="table-wrap">
                <table>
                  <thead>
                    <tr>
                      <th>Strategy</th>
                      <th>Category</th>
                      <th>Return %</th>
                      <th>CAGR %</th>
                      <th>Max DD %</th>
                      <th>Sharpe</th>
                      <th>Sortino</th>
                      <th>Win Rate</th>
                      <th>Profit Factor</th>
                      <th>Trades</th>
                      <th>Costs</th>
                      <th>Sufficiency</th>
                    </tr>
                  </thead>
                  <tbody>
                    {cmpResult.items.map((item) => (
                      <tr key={item.strategy_code}>
                        <td>
                          <strong>{item.strategy_code}</strong>
                          <div className="muted" style={{ fontSize: 11 }}>{item.strategy_name}</div>
                        </td>
                        <td><span className="badge badge-paper">{item.strategy_category}</span></td>
                        <td className={`num ${Number(item.total_return_pct) >= 0 ? 'positive' : 'negative'}`}>
                          {item.total_return_pct}%
                        </td>
                        <td className="num">{item.cagr_pct !== null ? `${item.cagr_pct}%` : 'N/A'}</td>
                        <td className="num negative">{item.max_drawdown_pct}%</td>
                        <td className="num">{item.sharpe_ratio ?? 'N/A'}</td>
                        <td className="num">{item.sortino_ratio ?? 'N/A'}</td>
                        <td className="num">{item.win_rate_pct !== null ? `${item.win_rate_pct}%` : 'N/A'}</td>
                        <td className="num">{item.profit_factor ?? 'N/A'}</td>
                        <td className="num">{item.trade_count}</td>
                        <td className="num">₹ {item.total_costs}</td>
                        <td><span className="badge badge-muted">{item.sample_sufficiency}</span></td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </div>
      )}

      {tab === 'walk-forward' && (
        <div>
          <div className="card">
            <h3 className="card-title">Chronological Walk-Forward Out-of-Sample Validation</h3>
            <p className="muted" style={{ marginTop: 0, fontSize: 13 }}>
              Parameter selection runs strictly inside each Train slice; frozen winners are evaluated on subsequent embargoed Out-of-Sample folds without future leakage.
            </p>
            <form onSubmit={(e) => void handleWalkForwardSubmit(e)}>
              <div className="form-grid">
                <div className="field">
                  <label htmlFor="wf-strategy">Strategy</label>
                  <select
                    id="wf-strategy"
                    value={strategyCode}
                    onChange={(e) => setStrategyCode(e.target.value)}
                  >
                    {strategyChoices.map((s) => (
                      <option key={s.code} value={s.code}>
                        {s.label}
                      </option>
                    ))}
                  </select>
                </div>
                <div className="field">
                  <label htmlFor="wf-splits">Number of Splits (2–8)</label>
                  <input id="wf-splits" value={wfSplits} onChange={(e) => setWfSplits(e.target.value)} />
                </div>
                <div className="field">
                  <label htmlFor="wf-ratio">Train Ratio (0.40–0.85)</label>
                  <input id="wf-ratio" value={wfTrainRatio} onChange={(e) => setWfTrainRatio(e.target.value)} />
                </div>
                <div className="field">
                  <label htmlFor="wf-embargo">Embargo Gap Bars</label>
                  <input id="wf-embargo" value={wfEmbargo} onChange={(e) => setWfEmbargo(e.target.value)} />
                </div>
              </div>
              <button type="submit" className="btn btn-primary" disabled={busy}>
                Run Walk-Forward Validation
              </button>
            </form>
          </div>

          {wfResult && (
            <div>
              {wfResult.overfitting_warning && (
                <div className="banner banner-warn">
                  <strong>Validation Notice:</strong> {wfResult.overfitting_warning}
                </div>
              )}

              <div className="kpi-grid">
                <div className="kpi-card">
                  <div className="kpi-label">OOS Combined Return</div>
                  <div className={`kpi-value num ${Number(wfResult.oos_combined_return_pct) >= 0 ? 'positive' : 'negative'}`}>
                    {wfResult.oos_combined_return_pct}%
                  </div>
                </div>
                <div className="kpi-card">
                  <div className="kpi-label">Avg In-Sample vs OOS</div>
                  <div className="kpi-value num">
                    {wfResult.avg_is_return_pct}% vs {wfResult.avg_oos_return_pct}%
                  </div>
                </div>
                <div className="kpi-card">
                  <div className="kpi-label">Degradation Ratio</div>
                  <div className="kpi-value num">{wfResult.degradation_ratio ?? 'N/A'}</div>
                </div>
                <div className="kpi-card">
                  <div className="kpi-label">Sample Sufficiency</div>
                  <div className="kpi-value">{wfResult.sample_sufficiency}</div>
                </div>
              </div>

              <div className="card">
                <h3 className="card-title">Fold-by-Fold Out-of-Sample Breakdown</h3>
                <div className="table-wrap">
                  <table>
                    <thead>
                      <tr>
                        <th>Fold</th>
                        <th>Train Window</th>
                        <th>Test Window (OOS)</th>
                        <th>Chosen Params (Train)</th>
                        <th>IS Return (Trades)</th>
                        <th>OOS Return (Trades)</th>
                        <th>OOS Sharpe</th>
                        <th>OOS Max DD</th>
                      </tr>
                    </thead>
                    <tbody>
                      {wfResult.folds.map((f) => (
                        <tr key={f.fold_index}>
                          <td className="num"><strong>#{f.fold_index}</strong></td>
                          <td className="mono" style={{ fontSize: 12 }}>{f.train_start} → {f.train_end} ({f.train_bars}b)</td>
                          <td className="mono" style={{ fontSize: 12 }}>{f.test_start} → {f.test_end} ({f.test_bars}b)</td>
                          <td className="mono" style={{ fontSize: 12 }}>{JSON.stringify(f.chosen_params)}</td>
                          <td className="num">{f.is_total_return_pct}% ({f.is_trades})</td>
                          <td className={`num ${Number(f.oos_total_return_pct) >= 0 ? 'positive' : 'negative'}`}>
                            {f.oos_total_return_pct}% ({f.oos_trades})
                          </td>
                          <td className="num">{f.oos_sharpe_ratio ?? 'N/A'}</td>
                          <td className="num negative">{f.oos_max_drawdown_pct}%</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            </div>
          )}
        </div>
      )}

      {tab === 'history' && (
        <div>
          <div className="card">
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 10, marginBottom: 12 }}>
              <h3 className="card-title" style={{ margin: 0 }}>
                Persisted Research Runs ({filteredRuns.length})
              </h3>
              <select
                aria-label="Filter research runs by type"
                className="control-select"
                value={historyFilter}
                onChange={(e) => setHistoryFilter(e.target.value)}
              >
                <option value="all">All Run Types</option>
                <option value="backtest">Backtests</option>
                <option value="walk_forward">Walk-Forward</option>
                <option value="comparison">Comparisons</option>
                <option value="scanner">Scanner Snapshots</option>
              </select>
            </div>

            {filteredRuns.length === 0 ? (
              <p className="muted" style={{ margin: 0 }}>
                No persisted research runs yet. Run a scan, backtest, walk-forward, or strategy comparison.
              </p>
            ) : (
              <div className="table-wrap">
                <table>
                  <thead>
                    <tr>
                      <th>Time (UTC)</th>
                      <th>Type</th>
                      <th>Strategy</th>
                      <th>Scope</th>
                      <th>Window</th>
                      <th>Return %</th>
                      <th>Max DD %</th>
                      <th>Sharpe</th>
                      <th>Count</th>
                      <th>Sufficiency</th>
                      <th>Inspect</th>
                    </tr>
                  </thead>
                  <tbody>
                    {filteredRuns.map((run) => (
                      <tr key={run.id}>
                        <td className="mono" style={{ fontSize: 12 }}>{run.created_at.slice(0, 19).replace('T', ' ')}</td>
                        <td className="mono">{run.run_type}</td>
                        <td className="mono"><strong>{run.strategy_code}</strong></td>
                        <td><span className="badge badge-muted">{run.universe_mode}</span></td>
                        <td className="mono" style={{ fontSize: 12 }}>{run.start_date ?? '—'} → {run.end_date ?? '—'}</td>
                        <td className="num">{run.total_return_pct !== null ? `${run.total_return_pct}%` : '—'}</td>
                        <td className="num">{run.max_drawdown_pct !== null ? `${run.max_drawdown_pct}%` : '—'}</td>
                        <td className="num">{run.sharpe_ratio ?? '—'}</td>
                        <td className="num">{run.trade_count}</td>
                        <td><span className="badge badge-muted">{run.sample_sufficiency}</span></td>
                        <td>
                          <button
                            type="button"
                            className="btn btn-secondary"
                            onClick={() =>
                              void (async () => {
                                setInspectedRun(await onLoadRunDetail(run.id));
                              })()
                            }
                          >
                            View Payload
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>

          {inspectedRun && (
            <div className="card">
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 10 }}>
                <h3 className="card-title" style={{ margin: 0 }}>
                  Research Run Detail — {inspectedRun.run_type} ({inspectedRun.strategy_code})
                </h3>
                <button
                  type="button"
                  className="btn btn-secondary"
                  onClick={() => setInspectedRun(null)}
                >
                  Close
                </button>
              </div>
              <p className="muted" style={{ fontSize: 12, marginTop: 0 }}>
                Symbols: <span className="mono">{inspectedRun.symbols_json}</span> · Parameters: <span className="mono">{inspectedRun.parameters_json}</span>
              </p>
              <pre
                style={{
                  margin: 0,
                  padding: 12,
                  borderRadius: 6,
                  background: 'var(--bg-subtle)',
                  border: '1px solid var(--border-subtle)',
                  maxHeight: 280,
                  overflow: 'auto',
                  fontSize: 12,
                }}
              >
                {inspectedRun.summary_json}
              </pre>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
