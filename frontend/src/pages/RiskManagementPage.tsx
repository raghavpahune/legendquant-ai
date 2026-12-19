import { useEffect, useState, type FormEvent } from 'react';
import type { RiskDecision, RiskLimit } from '../types';

interface RiskManagementPageProps {
  accountId: string;
  riskLimits: RiskLimit | null;
  decisions: RiskDecision[];
  busy: boolean;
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

export function RiskManagementPage({
  accountId,
  riskLimits,
  decisions,
  busy,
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

  return (
    <div>
      <div className="page-header">
        <div>
          <h2 className="page-title">Risk Management</h2>
          <p className="page-desc">
            Configure per-account risk budgets, stop-loss fractions, drawdown ceilings, and the emergency kill switch.
          </p>
        </div>
      </div>

      {!accountId ? (
        <div className="card">Select a paper account to manage its risk limits.</div>
      ) : (
        <>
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
