import { useEffect, useState, type FormEvent } from 'react';
import type { DailyRiskSession, RiskDecision, RiskLimit } from '../types';

interface RiskManagementPageProps {
  accountId: string;
  riskLimits: RiskLimit | null;
  dailySession: DailyRiskSession | null;
  sessionHistory: DailyRiskSession[];
  decisions: RiskDecision[];
  busy: boolean;
  onRefreshDailyRisk: () => Promise<void>;
  onSaveLimits: (payload: {
    risk_fraction: string;
    stop_fraction: string;
    max_daily_loss_fraction: string;
    max_drawdown_fraction: string;
    max_open_positions: number;
    max_orders_per_run: number;
    kill_switch: boolean;
  }) => Promise<void>;
}

function statusBadgeClass(status: string): string {
  if (status === 'within_limits') return 'badge-ok';
  return 'badge-bad';
}

function statusLabel(status: string): string {
  if (status === 'within_limits') return 'Within Limits';
  if (status === 'daily_loss_breached') return 'Daily Loss Breached';
  if (status === 'max_drawdown_breached') return 'Max Drawdown Breached';
  if (status === 'kill_switch_engaged') return 'Kill Switch Engaged';
  return status;
}

export function RiskManagementPage({
  accountId,
  riskLimits,
  dailySession,
  sessionHistory,
  decisions,
  busy,
  onRefreshDailyRisk,
  onSaveLimits,
}: RiskManagementPageProps) {
  const [riskFraction, setRiskFraction] = useState('0.01');
  const [stopFraction, setStopFraction] = useState('0.02');
  const [dailyLoss, setDailyLoss] = useState('0.02');
  const [drawdown, setDrawdown] = useState('0.10');
  const [maxPositions, setMaxPositions] = useState(3);
  const [maxOrders, setMaxOrders] = useState(10);
  const [killSwitch, setKillSwitch] = useState(false);

  useEffect(() => {
    if (!riskLimits) return;
    setRiskFraction(String(riskLimits.risk_fraction));
    setStopFraction(String(riskLimits.stop_fraction));
    setDailyLoss(String(riskLimits.max_daily_loss_fraction));
    setDrawdown(String(riskLimits.max_drawdown_fraction));
    setMaxPositions(riskLimits.max_open_positions);
    setMaxOrders(riskLimits.max_orders_per_run);
    setKillSwitch(riskLimits.kill_switch === 1);
  }, [riskLimits]);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    await onSaveLimits({
      risk_fraction: riskFraction,
      stop_fraction: stopFraction,
      max_daily_loss_fraction: dailyLoss,
      max_drawdown_fraction: drawdown,
      max_open_positions: maxPositions,
      max_orders_per_run: maxOrders,
      kill_switch: killSwitch,
    });
  };

  const lossVal = dailySession ? Number(dailySession.daily_loss) : 0;
  const limitVal = dailySession ? Number(dailySession.daily_loss_limit) : 0;
  const utilizationPct =
    limitVal > 0 && Number.isFinite(lossVal)
      ? Math.min(100, Math.max(0, (lossVal / limitVal) * 100))
      : 0;
  const meterClass =
    utilizationPct >= 100
      ? 'risk-meter-bad'
      : utilizationPct >= 75
        ? 'risk-meter-warn'
        : 'risk-meter-ok';

  return (
    <div>
      <div className="page-header">
        <div>
          <h2 className="page-title">Risk Management</h2>
          <p className="page-desc">
            Persisted Asia/Kolkata daily risk baselines, real-time portfolio drawdown tracking, risk limits, and kill switch controls.
          </p>
        </div>
        {accountId && (
          <button
            type="button"
            className="btn btn-secondary"
            disabled={busy}
            onClick={() => void onRefreshDailyRisk()}
          >
            Refresh Daily Risk Session
          </button>
        )}
      </div>

      {!accountId ? (
        <div className="card">Select a paper account to manage its risk limits.</div>
      ) : (
        <>
          <div className="card">
            <div className="provider-card-header" style={{ marginBottom: 12 }}>
              <div>
                <h3 className="card-title" style={{ marginBottom: 4 }}>
                  Daily Risk Session Baseline ({dailySession?.session_timezone ?? 'Asia/Kolkata'})
                </h3>
                <p className="muted" style={{ margin: 0, fontSize: 13 }}>
                  Persisted opening equity anchors daily loss limits across server restarts and resets only at Asia/Kolkata midnight while preserving cumulative HWM drawdown.
                </p>
              </div>
              {dailySession && (
                <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', alignItems: 'center' }}>
                  <span className="badge badge-muted">{dailySession.session_date} IST</span>
                  <span className={`badge ${dailySession.is_trading_day === 1 ? 'badge-paper' : 'badge-warn'}`}>
                    {dailySession.is_trading_day === 1 ? 'Trading Session' : 'Non-Trading Day'}
                  </span>
                  <span className={`badge ${statusBadgeClass(dailySession.risk_status)}`}>
                    {statusLabel(dailySession.risk_status)}
                  </span>
                </div>
              )}
            </div>

            {!dailySession ? (
              <p className="muted" style={{ margin: 0 }}>
                No active Asia/Kolkata daily risk session persisted for this account yet.
              </p>
            ) : (
              <>
                <div className="kpi-grid" style={{ marginBottom: 12 }}>
                  <div className="kpi-card">
                    <div className="kpi-label">Session Start Equity (IST Baseline)</div>
                    <div className="kpi-value num">₹ {dailySession.session_start_equity}</div>
                    <div className="muted" style={{ fontSize: 12, marginTop: 4 }}>
                      Start Cash: ₹ {dailySession.session_start_cash}
                    </div>
                  </div>

                  <div className="kpi-card">
                    <div className="kpi-label">Current Portfolio Equity</div>
                    <div className="kpi-value num">₹ {dailySession.current_equity}</div>
                    <div className="muted" style={{ fontSize: 12, marginTop: 4 }}>
                      Peak Equity (HWM): ₹ {dailySession.peak_equity_snapshot}
                    </div>
                  </div>

                  <div className="kpi-card">
                    <div className="kpi-label">Daily Net P&L (After Costs)</div>
                    <div className="kpi-value num">₹ {dailySession.daily_net_pnl}</div>
                    <div className="muted" style={{ fontSize: 12, marginTop: 4 }}>
                      Realized: ₹ {dailySession.realized_pnl} | Unrealized: ₹ {dailySession.unrealized_pnl}
                    </div>
                  </div>

                  <div className="kpi-card">
                    <div className="kpi-label">Daily Trading Costs & Orders</div>
                    <div className="kpi-value num">₹ {dailySession.trading_costs}</div>
                    <div className="muted" style={{ fontSize: 12, marginTop: 4 }}>
                      Session Orders: {dailySession.orders_count}
                    </div>
                  </div>

                  <div className="kpi-card">
                    <div className="kpi-label">Daily Loss vs Limit ({utilizationPct.toFixed(1)}% Used)</div>
                    <div className="kpi-value num">
                      ₹ {dailySession.daily_loss} / ₹ {dailySession.daily_loss_limit}
                    </div>
                    <div className="risk-meter-track" aria-label="Daily loss limit utilization">
                      <div
                        className={`risk-meter-fill ${meterClass}`}
                        style={{ width: `${utilizationPct.toFixed(1)}%` }}
                      />
                    </div>
                  </div>

                  <div className="kpi-card">
                    <div className="kpi-label">Drawdown (Daily / Cumulative HWM)</div>
                    <div className="kpi-value num">
                      {dailySession.daily_drawdown_pct}% / {dailySession.cumulative_drawdown_pct}%
                    </div>
                    <div className="muted" style={{ fontSize: 12, marginTop: 4 }}>
                      Updated: {dailySession.last_calculated_at}
                    </div>
                  </div>
                </div>
              </>
            )}
          </div>

          <div className="card">
            <h3 className="card-title">Account Risk Limits</h3>
            <form onSubmit={(e) => void handleSubmit(e)}>
              <div className="form-grid">
                <div className="field">
                  <label htmlFor="risk-fraction">Risk Fraction (0..1]</label>
                  <input id="risk-fraction" value={riskFraction} onChange={(e) => setRiskFraction(e.target.value)} />
                </div>
                <div className="field">
                  <label htmlFor="stop-fraction">Stop Fraction (0..1)</label>
                  <input id="stop-fraction" value={stopFraction} onChange={(e) => setStopFraction(e.target.value)} />
                </div>
                <div className="field">
                  <label htmlFor="daily-loss">Max Daily Loss Fraction</label>
                  <input id="daily-loss" value={dailyLoss} onChange={(e) => setDailyLoss(e.target.value)} />
                </div>
                <div className="field">
                  <label htmlFor="max-dd">Max Drawdown Fraction</label>
                  <input id="max-dd" value={drawdown} onChange={(e) => setDrawdown(e.target.value)} />
                </div>
                <div className="field">
                  <label htmlFor="max-pos">Max Open Positions</label>
                  <input
                    id="max-pos"
                    type="number"
                    min={1}
                    value={maxPositions}
                    onChange={(e) => setMaxPositions(Number(e.target.value))}
                  />
                </div>
                <div className="field">
                  <label htmlFor="max-ord">Max Orders Per Run</label>
                  <input
                    id="max-ord"
                    type="number"
                    min={1}
                    value={maxOrders}
                    onChange={(e) => setMaxOrders(Number(e.target.value))}
                  />
                </div>
              </div>
              <label style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 14, fontSize: 14 }}>
                <input
                  type="checkbox"
                  checked={killSwitch}
                  onChange={(e) => setKillSwitch(e.target.checked)}
                />
                <strong>Engage Kill Switch</strong> (rejects all new entry orders)
              </label>
              <button type="submit" className="btn btn-primary" disabled={busy}>
                Save Risk Limits
              </button>
            </form>
          </div>

          <div className="card">
            <h3 className="card-title">Daily Risk Session History ({sessionHistory.length})</h3>
            {sessionHistory.length === 0 ? (
              <p className="muted" style={{ margin: 0 }}>No historical daily risk sessions recorded yet.</p>
            ) : (
              <div className="table-wrap">
                <table>
                  <thead>
                    <tr>
                      <th>Session Date (IST)</th>
                      <th>Type</th>
                      <th>Start Equity</th>
                      <th>Current Equity</th>
                      <th>Daily Net P&L</th>
                      <th>Trading Costs</th>
                      <th>Daily Loss / Limit</th>
                      <th>Cum. DD %</th>
                      <th>Orders</th>
                      <th>Status</th>
                    </tr>
                  </thead>
                  <tbody>
                    {sessionHistory.map((row) => (
                      <tr key={row.id}>
                        <td className="mono">{row.session_date}</td>
                        <td>
                          <span className={`badge ${row.is_trading_day === 1 ? 'badge-paper' : 'badge-warn'}`}>
                            {row.is_trading_day === 1 ? 'Trading' : 'Holiday/Wknd'}
                          </span>
                        </td>
                        <td className="num">₹ {row.session_start_equity}</td>
                        <td className="num">₹ {row.current_equity}</td>
                        <td className="num">₹ {row.daily_net_pnl}</td>
                        <td className="num">₹ {row.trading_costs}</td>
                        <td className="num">₹ {row.daily_loss} / ₹ {row.daily_loss_limit}</td>
                        <td className="num">{row.cumulative_drawdown_pct}%</td>
                        <td className="num">{row.orders_count}</td>
                        <td>
                          <span className={`badge ${statusBadgeClass(row.risk_status)}`}>
                            {statusLabel(row.risk_status)}
                          </span>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>

          <div className="card">
            <h3 className="card-title">Risk Decision History ({decisions.length})</h3>
            {decisions.length === 0 ? (
              <p className="muted" style={{ margin: 0 }}>No risk evaluations recorded for this account yet.</p>
            ) : (
              <div className="table-wrap">
                <table>
                  <thead>
                    <tr>
                      <th>Verdict</th>
                      <th>Reason</th>
                      <th>Approved Qty</th>
                      <th>Potential Loss</th>
                      <th>Timestamp (UTC)</th>
                    </tr>
                  </thead>
                  <tbody>
                    {decisions.map((d) => (
                      <tr key={d.id}>
                        <td>
                          <span className={`badge ${d.verdict === 'approved' ? 'badge-ok' : 'badge-bad'}`}>
                            {d.verdict}
                          </span>
                        </td>
                        <td>{d.reason}</td>
                        <td className="num">{d.quantity}</td>
                        <td className="num">₹ {d.potential_loss}</td>
                        <td className="mono" style={{ fontSize: 12 }}>{d.created_at}</td>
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
