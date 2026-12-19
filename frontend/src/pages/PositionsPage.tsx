import type { Instrument, PositionItem } from '../types';

interface PositionsPageProps {
  positions: PositionItem[];
  instruments: Instrument[];
  busy: boolean;
  onClosePosition: (positionId: string) => Promise<void>;
  onReconcileCorporateActions?: () => Promise<void>;
}

export function PositionsPage({
  positions,
  instruments,
  busy,
  onClosePosition,
  onReconcileCorporateActions,
}: PositionsPageProps) {
  const symbolFor = (instId: string) => {
    const inst = instruments.find((i) => i.id === instId);
    return inst ? `${inst.symbol}@${inst.exchange}` : instId;
  };

  return (
    <div>
      <div className="page-header">
        <div>
          <h2 className="page-title">Positions</h2>
          <p className="page-desc">
            Open and closed paper positions with entry/exit order provenance, stops, corporate-action continuity, and realized P&amp;L.
          </p>
        </div>
        {onReconcileCorporateActions && (
          <button
            type="button"
            className="btn btn-secondary"
            disabled={busy}
            onClick={() => void onReconcileCorporateActions()}
          >
            Reconcile Corporate Actions
          </button>
        )}
      </div>

      <div className="card">
        {positions.length === 0 ? (
          <p className="muted" style={{ margin: 0 }}>No positions recorded for this account yet.</p>
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Instrument</th>
                  <th>Strategy</th>
                  <th>Status</th>
                  <th>Qty / Frac Entitlement</th>
                  <th>Avg Entry</th>
                  <th>Stop Price</th>
                  <th>Realized P&L</th>
                  <th>Opened (UTC)</th>
                  <th>Closed (UTC)</th>
                  <th>Action</th>
                </tr>
              </thead>
              <tbody>
                {positions.map((pos) => (
                  <tr key={pos.id}>
                    <td><strong>{symbolFor(pos.instrument_id)}</strong></td>
                    <td className="mono">{pos.strategy_code}</td>
                    <td>
                      <span className={`badge ${pos.status === 'open' ? 'badge-ok' : 'badge-muted'}`}>
                        {pos.status}
                      </span>
                    </td>
                    <td className="num">
                      {pos.quantity}
                      {pos.original_quantity != null && pos.original_quantity !== pos.quantity && (
                        <div className="muted" style={{ fontSize: 11 }}>
                          Orig {pos.original_quantity} @ ₹{pos.original_average_price ?? pos.average_price}
                        </div>
                      )}
                      {pos.fractional_entitlement && Number(pos.fractional_entitlement) > 0 && (
                        <div style={{ marginTop: 2 }}>
                          <span className="badge badge-warn num">
                            +{pos.fractional_entitlement} frac (no cash-in-lieu)
                          </span>
                        </div>
                      )}
                    </td>
                    <td className="num">{pos.average_price}</td>
                    <td className="num">{pos.stop_price}</td>
                    <td className={`num ${Number(pos.realized_pnl) >= 0 ? 'positive' : 'negative'}`}>
                      ₹ {pos.realized_pnl}
                    </td>
                    <td className="mono" style={{ fontSize: 12 }}>{pos.opened_at}</td>
                    <td className="mono" style={{ fontSize: 12 }}>{pos.closed_at ?? '—'}</td>
                    <td>
                      {pos.status === 'open' ? (
                        <button
                          type="button"
                          className="btn btn-primary"
                          disabled={busy}
                          onClick={() => void onClosePosition(pos.id)}
                        >
                          Close Position
                        </button>
                      ) : (
                        <span className="muted-faint">Closed</span>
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
