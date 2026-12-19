import type {
  AuditLogItem,
  JournalEntry,
  OrderItem,
  PaperRunSummary,
  PortfolioSummary,
  PositionItem,
} from '../types';

interface DashboardPageProps {
  portfolio: PortfolioSummary | null;
  positions: PositionItem[];
  orders: OrderItem[];
  journal: JournalEntry[];
  audits: AuditLogItem[];
  lastRun: PaperRunSummary | null;
  busy: boolean;
  onSeedDemoAndSample: () => Promise<void>;
  onRunSampleWorkflow: () => Promise<void>;
}

export function DashboardPage({
  portfolio,
  positions,
  orders,
  journal,
  audits,
  lastRun,
  busy,
  onSeedDemoAndSample,
  onRunSampleWorkflow,
}: DashboardPageProps) {
  const openPositions = positions.filter((p) => p.status === 'open');
  const netPnlNum = portfolio ? Number(portfolio.realized_pnl) : 0;

  return (
    <div>
      <div className="page-header">
        <div>
          <h2 className="page-title">Dashboard</h2>
          <p className="page-desc">
            Overview of persisted paper-account valuation, open positions, orders, journal records, and audit activity.
          </p>
        </div>
        <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
          <button
            type="button"
            className="btn btn-secondary"
            disabled={busy}
            onClick={() => void onSeedDemoAndSample()}
          >
            Seed Demo & Sample Data
          </button>
          <button
            type="button"
            className="btn btn-primary"
            disabled={busy}
            onClick={() => void onRunSampleWorkflow()}
          >
            Run Sample Paper Workflow
          </button>
        </div>
      </div>

      {portfolio?.account_type === 'synthetic_demo' && (
        <div className="banner banner-warn">
          <strong>Synthetic Demo Mode:</strong> Active account <code>{portfolio.account_name}</code> uses fictional fixture data (<code>LQDEMO@SAMPLE</code>) and synthetic <code>DEMO_V1</code> fees/slippage. Not real market prices or statutory charges.
        </div>
      )}

      {lastRun && (
        <div className="banner banner-ok">
          Persisted run on <strong>{lastRun.account_name}</strong>: ingested {lastRun.candles_ingested} candles, created {lastRun.signals_created} signals, {lastRun.orders_created} orders, {lastRun.executions_created} executions, {lastRun.journal_entries_created} journal entries (skipped {lastRun.skipped_duplicate_signals} duplicate signals).
        </div>
      )}

      {!portfolio ? (
        <div className="card">
          <p className="muted" style={{ margin: 0 }}>
            No paper account loaded yet. Seed the synthetic demo account or create a user paper account in Portfolio.
          </p>
        </div>
      ) : (
        <div className="kpi-grid">
          <div className="kpi-card">
            <div className="kpi-label">Total Equity</div>
            <div className="kpi-value num">₹ {portfolio.total_equity}</div>
          </div>
          <div className="kpi-card">
            <div className="kpi-label">Available Cash</div>
            <div className="kpi-value num">₹ {portfolio.cash}</div>
          </div>
          <div className="kpi-card">
            <div className="kpi-label">Peak Equity (HWM)</div>
            <div className="kpi-value num">₹ {portfolio.peak_equity}</div>
          </div>
          <div className="kpi-card">
            <div className="kpi-label">Realized P&L</div>
            <div className={`kpi-value num ${netPnlNum >= 0 ? 'positive' : 'negative'}`}>
              ₹ {portfolio.realized_pnl}
            </div>
          </div>
          <div className="kpi-card">
            <div className="kpi-label">Open Positions</div>
            <div className="kpi-value num">{openPositions.length}</div>
          </div>
        </div>
      )}

      <div className="kpi-grid">
        <div className="card">
          <h3 className="card-title">Activity Counts (Persisted)</h3>
          <p style={{ margin: '4px 0', fontSize: 14 }}>
            Orders recorded: <strong className="num">{orders.length}</strong>
          </p>
          <p style={{ margin: '4px 0', fontSize: 14 }}>
            Completed journal entries: <strong className="num">{journal.length}</strong>
          </p>
          <p style={{ margin: '4px 0', fontSize: 14 }}>
            Audit log entries: <strong className="num">{audits.length}</strong>
          </p>
        </div>

        <div className="card">
          <h3 className="card-title">Recent Audit Log</h3>
          {audits.length === 0 ? (
            <p className="muted" style={{ fontSize: 14, margin: 0 }}>No audit entries yet.</p>
          ) : (
            <ul style={{ margin: 0, paddingLeft: 18, fontSize: 13 }}>
              {audits.slice(-6).reverse().map((item) => (
                <li key={item.id} style={{ marginBottom: 6 }}>
                  <strong>{item.action}</strong> — {item.detail}
                </li>
              ))}
            </ul>
          )}
        </div>
      </div>
    </div>
  );
}
