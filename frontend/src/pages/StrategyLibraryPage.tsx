import type { LegendStatus, StrategyDefinition } from '../types';

interface StrategyLibraryPageProps {
  strategies: StrategyDefinition[];
  legends: LegendStatus[];
  busy: boolean;
  onSeedSampleStrategy: () => Promise<void>;
}

export function StrategyLibraryPage({
  strategies,
  legends,
  busy,
  onSeedSampleStrategy,
}: StrategyLibraryPageProps) {
  return (
    <div>
      <div className="page-header">
        <div>
          <h2 className="page-title">Strategy Library</h2>
          <p className="page-desc">
            Active experimental paper strategy definitions and transparent implementation status of named research modules.
          </p>
        </div>
        <button
          type="button"
          className="btn btn-primary"
          disabled={busy}
          onClick={() => void onSeedSampleStrategy()}
        >
          Seed Implemented Strategies
        </button>
      </div>

      <div className="card">
        <h3 className="card-title">Registered Strategies ({strategies.length})</h3>
        {strategies.length === 0 ? (
          <p style={{ margin: 0, color: '#475569' }}>
            No strategy registered in the database yet. Seed <code>sample_sma_volume</code> above.
          </p>
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Code</th>
                  <th>Name</th>
                  <th>Category</th>
                  <th>Status</th>
                  <th>Summary</th>
                </tr>
              </thead>
              <tbody>
                {strategies.map((s) => (
                  <tr key={s.id}>
                    <td className="mono"><strong>{s.code}</strong></td>
                    <td>{s.name}</td>
                    <td>{s.category}</td>
                    <td><span className="badge badge-demo">{s.status}</span></td>
                    <td>{s.summary}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      <div className="card">
        <h3 className="card-title">Named Investor Research Modules ({legends.length})</h3>
        <p style={{ marginTop: 0, fontSize: 13, color: '#475569' }}>
          Only modules marked IMPLEMENTED run signal generation (paper-only; never live orders). NOT_IMPLEMENTED modules remain disabled placeholders.
        </p>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Module Key</th>
                <th>Implementation Status</th>
              </tr>
            </thead>
            <tbody>
              {legends.map((item) => (
                <tr key={item.code}>
                  <td className="mono">{item.code}</td>
                  <td>
                    <span className={`badge ${item.status === 'IMPLEMENTED' ? 'badge-ok' : 'badge-muted'}`}>
                      {item.status}
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
