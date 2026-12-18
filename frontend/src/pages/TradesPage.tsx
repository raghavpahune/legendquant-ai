import { Fragment, useState } from 'react';
import type { JournalEntry } from '../types';

interface TradesPageProps {
  journal: JournalEntry[];
}

export function TradesPage({ journal }: TradesPageProps) {
  const [expandedId, setExpandedId] = useState<string | null>(null);

  return (
    <div>
      <div className="page-header">
        <div>
          <h2 className="page-title">Trade Journal</h2>
          <p className="page-desc">
            Append-only completed paper trades with entry/exit provenance, synthetic fee schedules, and full audit explanations.
          </p>
        </div>
      </div>

      <div className="card">
        {journal.length === 0 ? (
          <p style={{ margin: 0, color: '#475569' }}>
            No completed journal entries for this account yet. Close an open position or run the sample workflow.
          </p>
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Symbol</th>
                  <th>Strategy</th>
                  <th>Qty</th>
                  <th>Entry Price</th>
                  <th>Exit Price</th>
                  <th>Fees / Slip</th>
                  <th>Gross P&L</th>
                  <th>Net P&L</th>
                  <th>Reason</th>
                  <th>Source</th>
                  <th>Audit</th>
                </tr>
              </thead>
              <tbody>
                {journal.map((entry) => (
                  <Fragment key={entry.id}>
                    <tr>
                      <td><strong>{entry.symbol}@{entry.exchange}</strong></td>
                      <td className="mono">{entry.strategy_code}</td>
                      <td className="num">{entry.quantity}</td>
                      <td className="num">{entry.entry_price}</td>
                      <td className="num">{entry.exit_price}</td>
                      <td className="num">{entry.fees} / {entry.slippage}</td>
                      <td className={`num ${Number(entry.gross_pnl) >= 0 ? 'positive' : 'negative'}`}>
                        ₹ {entry.gross_pnl}
                      </td>
                      <td className={`num ${Number(entry.net_pnl) >= 0 ? 'positive' : 'negative'}`}>
                        <strong>₹ {entry.net_pnl}</strong>
                      </td>
                      <td className="mono">{entry.exit_reason}</td>
                      <td>
                        <span className={`badge ${entry.data_source === 'sample_file' ? 'badge-demo' : 'badge-muted'}`}>
                          {entry.data_source}
                        </span>
                      </td>
                      <td>
                        <button
                          type="button"
                          className="btn btn-secondary"
                          onClick={() => setExpandedId(expandedId === entry.id ? null : entry.id)}
                        >
                          {expandedId === entry.id ? 'Hide' : 'Details'}
                        </button>
                      </td>
                    </tr>
                    {expandedId === entry.id && (
                      <tr>
                        <td colSpan={11} style={{ background: '#f8fafc' }}>
                          <div style={{ fontSize: 13 }}>
                            <div><strong>Signal (UTC):</strong> <span className="mono">{entry.signal_time}</span> · <strong>Entry:</strong> <span className="mono">{entry.entry_time}</span> · <strong>Exit:</strong> <span className="mono">{entry.exit_time}</span></div>
                            <div style={{ marginTop: 6 }}><strong>Explanation:</strong> {entry.explanation}</div>
                          </div>
                        </td>
                      </tr>
                    )}
                  </Fragment>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
