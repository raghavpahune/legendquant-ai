import { useMemo, useState } from 'react';
import type { LegendStatus, ResearchStrategyItem, StrategyDefinition } from '../types';

const RESEARCH_CATEGORIES = [
  'All',
  'Momentum',
  'Trend Following',
  'Mean Reversion',
  'Breakout',
  'Volume-Based',
  'Fundamental',
  'Multi-Factor',
] as const;

interface StrategyLibraryPageProps {
  strategies: StrategyDefinition[];
  researchStrategies: ResearchStrategyItem[];
  legends: LegendStatus[];
  busy: boolean;
  onSeedSampleStrategy: () => Promise<void>;
}

export function StrategyLibraryPage({
  strategies,
  researchStrategies,
  legends,
  busy,
  onSeedSampleStrategy,
}: StrategyLibraryPageProps) {
  const [activeCategory, setActiveCategory] = useState<string>('All');
  const [expandedCode, setExpandedCode] = useState<string | null>(null);

  const filteredResearch = useMemo(() => {
    if (activeCategory === 'All') return researchStrategies;
    return researchStrategies.filter((s) => s.research_category === activeCategory);
  }, [researchStrategies, activeCategory]);

  return (
    <div>
      <div className="page-header">
        <div>
          <h2 className="page-title">Strategy Library</h2>
          <p className="page-desc">
            Categorized quantitative research strategies, explicit entry/exit/risk specifications, and honest implementation tracking of named investor modules.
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
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 10, marginBottom: 12 }}>
          <h3 className="card-title" style={{ margin: 0 }}>
            Quantitative Research Library by Category ({filteredResearch.length})
          </h3>
        </div>

        <div className="subtab-bar" role="tablist" aria-label="Filter strategies by category">
          {RESEARCH_CATEGORIES.map((cat) => (
            <button
              key={cat}
              type="button"
              role="tab"
              aria-selected={activeCategory === cat}
              className={`subtab-btn ${activeCategory === cat ? 'active' : ''}`}
              onClick={() => setActiveCategory(cat)}
            >
              {cat}
            </button>
          ))}
        </div>

        {filteredResearch.length === 0 ? (
          <p className="muted" style={{ margin: 0 }}>
            No strategies match this category filter yet.
          </p>
        ) : (
          <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
            {filteredResearch.map((strat) => {
              const isExpanded = expandedCode === strat.code;
              return (
                <section
                  key={strat.code}
                  style={{
                    border: '1px solid var(--border-subtle)',
                    borderRadius: 8,
                    padding: 14,
                    background: 'var(--bg-subtle)',
                  }}
                >
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', flexWrap: 'wrap', gap: 8 }}>
                    <div>
                      <div style={{ display: 'flex', gap: 8, alignItems: 'center', flexWrap: 'wrap' }}>
                        <strong style={{ fontSize: 15 }}>{strat.name}</strong>
                        <span className="badge badge-paper">{strat.research_category}</span>
                        <span className="badge badge-ok">{strat.status}</span>
                        <span className="mono muted" style={{ fontSize: 12 }}>{strat.code}</span>
                      </div>
                      <p className="muted" style={{ margin: '6px 0 0', fontSize: 13 }}>
                        <strong>Required Indicators ({strat.required_bars}+ bars):</strong>{' '}
                        {strat.required_indicators.join(', ')}
                      </p>
                    </div>
                    <div style={{ display: 'flex', gap: 8, alignItems: 'center' }}>
                      {strat.latest_run_id ? (
                        <span className="badge badge-muted num">
                          Last Backtest: {strat.latest_total_return_pct}% (Sharpe {strat.latest_sharpe_ratio ?? 'N/A'}, {strat.latest_sample_sufficiency})
                        </span>
                      ) : (
                        <span className="badge badge-warn">No verified backtest recorded yet</span>
                      )}
                      <button
                        type="button"
                        className="btn btn-secondary"
                        onClick={() => setExpandedCode(isExpanded ? null : strat.code)}
                      >
                        {isExpanded ? 'Hide Rules' : 'Inspect Rules'}
                      </button>
                    </div>
                  </div>

                  {isExpanded && (
                    <div style={{ marginTop: 12, paddingTop: 12, borderTop: '1px solid var(--border-subtle)', fontSize: 13, display: 'grid', gap: 6 }}>
                      <div><strong>Entry Conditions:</strong> {strat.entry_conditions_summary}</div>
                      <div><strong>Exit Conditions:</strong> {strat.exit_conditions_summary}</div>
                      <div><strong>Risk Rules &amp; Stop Logic:</strong> {strat.risk_rules_summary || strat.stop_loss_logic}</div>
                      <div><strong>Risk Profile:</strong> {strat.risk_profile}</div>
                      <div>
                        <strong>Known Limitations:</strong>
                        <ul style={{ margin: '4px 0 0', paddingLeft: 18 }}>
                          {strat.known_limitations.map((lim) => (
                            <li key={lim}>{lim}</li>
                          ))}
                        </ul>
                      </div>
                    </div>
                  )}
                </section>
              );
            })}
          </div>
        )}
      </div>

      <div className="card">
        <h3 className="card-title">Registered Strategies ({strategies.length})</h3>
        {strategies.length === 0 ? (
          <p className="muted" style={{ margin: 0 }}>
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
        <p className="muted" style={{ marginTop: 0, fontSize: 13 }}>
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
