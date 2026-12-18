import type { Instrument, OrderItem } from '../types';

interface OrdersPageProps {
  orders: OrderItem[];
  instruments: Instrument[];
  busy: boolean;
  onExecuteOrder: (orderId: string) => Promise<void>;
}

export function OrdersPage({ orders, instruments, busy, onExecuteOrder }: OrdersPageProps) {
  const symbolFor = (instId: string) => {
    const inst = instruments.find((i) => i.id === instId);
    return inst ? `${inst.symbol}@${inst.exchange}` : instId;
  };

  return (
    <div>
      <div className="page-header">
        <div>
          <h2 className="page-title">Orders</h2>
          <p className="page-desc">
            Persisted paper orders with risk-decision links, idempotency keys, and execution triggers.
          </p>
        </div>
      </div>

      <div className="card">
        {orders.length === 0 ? (
          <p style={{ margin: 0, color: '#475569' }}>No paper orders submitted for this account yet.</p>
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Instrument</th>
                  <th>Side</th>
                  <th>Type</th>
                  <th>Req / Fill</th>
                  <th>Limit / Stop</th>
                  <th>Status</th>
                  <th>Reason</th>
                  <th>Submitted (UTC)</th>
                  <th>Action</th>
                </tr>
              </thead>
              <tbody>
                {orders.map((ord) => (
                  <tr key={ord.id}>
                    <td><strong>{symbolFor(ord.instrument_id)}</strong></td>
                    <td>
                      <span className={`badge ${ord.side === 'buy' ? 'badge-ok' : 'badge-warn'}`}>
                        {ord.side}
                      </span>
                    </td>
                    <td className="mono">{ord.order_type}</td>
                    <td className="num">{ord.filled_quantity} / {ord.requested_quantity}</td>
                    <td className="num">{ord.limit_price ?? ord.stop_price ?? '—'}</td>
                    <td>
                      <span className={`badge ${ord.status === 'filled' ? 'badge-ok' : ord.status === 'rejected' ? 'badge-bad' : 'badge-muted'}`}>
                        {ord.status}
                      </span>
                    </td>
                    <td>{ord.reason}</td>
                    <td className="mono" style={{ fontSize: 12 }}>{ord.submitted_at}</td>
                    <td>
                      {ord.status === 'pending' || ord.status === 'partial' ? (
                        <button
                          type="button"
                          className="btn btn-primary"
                          disabled={busy}
                          onClick={() => void onExecuteOrder(ord.id)}
                        >
                          Execute Fill
                        </button>
                      ) : (
                        <span style={{ color: '#64748b' }}>—</span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
