import { useState, type FormEvent } from 'react';
import type { Account, PortfolioSummary } from '../types';

interface PortfolioPageProps {
  accounts: Account[];
  selectedAccountId: string;
  portfolio: PortfolioSummary | null;
  busy: boolean;
  onSelectAccount: (id: string) => void;
  onCreateAccount: (name: string, initialCash: string) => Promise<void>;
  onSeedDemo: () => Promise<void>;
  onResetDemo: (accountId: string, confirmReset: boolean) => Promise<void>;
}

export function PortfolioPage({
  accounts,
  selectedAccountId,
  portfolio,
  busy,
  onSelectAccount,
  onCreateAccount,
  onSeedDemo,
  onResetDemo,
}: PortfolioPageProps) {
  const [name, setName] = useState('');
  const [initialCash, setInitialCash] = useState('1000000.00');
  const [confirmReset, setConfirmReset] = useState(false);

  const selectedAccount = accounts.find((a) => a.id === selectedAccountId);

  const handleCreate = async (e: FormEvent) => {
    e.preventDefault();
    if (!name.trim()) return;
    await onCreateAccount(name.trim(), initialCash.trim());
    setName('');
  };

  return (
    <div>
      <div className="page-header">
        <div>
          <h2 className="page-title">Portfolio & Accounts</h2>
          <p className="page-desc">
            Manage isolated paper-trading accounts. Live accounts are blocked at both API and database levels.
          </p>
        </div>
        <button
          type="button"
          className="btn btn-secondary"
          disabled={busy}
          onClick={() => void onSeedDemo()}
        >
          Seed Synthetic Demo Account
        </button>
      </div>

      {portfolio && (
        <div className="kpi-grid">
          <div className="kpi-card">
            <div className="kpi-label">Initial Cash</div>
            <div className="kpi-value num">₹ {portfolio.initial_cash}</div>
          </div>
          <div className="kpi-card">
            <div className="kpi-label">Available Cash</div>
            <div className="kpi-value num">₹ {portfolio.cash}</div>
          </div>
          <div className="kpi-card">
            <div className="kpi-label">Unrealized P&L</div>
            <div className="kpi-value num">₹ {portfolio.unrealized_pnl}</div>
          </div>
          <div className="kpi-card">
            <div className="kpi-label">Realized P&L</div>
            <div className="kpi-value num">₹ {portfolio.realized_pnl}</div>
          </div>
          <div className="kpi-card">
            <div className="kpi-label">Total Equity</div>
            <div className="kpi-value num">₹ {portfolio.total_equity}</div>
          </div>
        </div>
      )}

      <div className="card">
        <h3 className="card-title">Create User Paper Account</h3>
        <form onSubmit={(e) => void handleCreate(e)}>
          <div className="form-grid">
            <div className="field">
              <label htmlFor="new-account-name">Account Name</label>
              <input
                id="new-account-name"
                type="text"
                value={name}
                onChange={(e) => setName(e.target.value)}
                placeholder="e.g. momentum_paper_desk"
                required
              />
            </div>
            <div className="field">
              <label htmlFor="new-account-cash">Initial Capital (INR)</label>
              <input
                id="new-account-cash"
                type="text"
                value={initialCash}
                onChange={(e) => setInitialCash(e.target.value)}
                required
              />
            </div>
          </div>
          <button type="submit" className="btn btn-primary" disabled={busy}>
            Create Paper Account
          </button>
        </form>
      </div>

      <div className="card">
        <h3 className="card-title">All Paper Accounts ({accounts.length})</h3>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Name</th>
                <th>Type</th>
                <th>Initial Cash</th>
                <th>Cash</th>
                <th>Peak Equity</th>
                <th>Mode</th>
                <th>Action</th>
              </tr>
            </thead>
            <tbody>
              {accounts.map((acc) => (
                <tr key={acc.id}>
                  <td><strong>{acc.name}</strong></td>
                  <td>
                    <span className={`badge ${acc.account_type === 'synthetic_demo' ? 'badge-demo' : 'badge-paper'}`}>
                      {acc.account_type}
                    </span>
                  </td>
                  <td className="num">₹ {acc.initial_cash}</td>
                  <td className="num">₹ {acc.cash}</td>
                  <td className="num">₹ {acc.peak_equity}</td>
                  <td>{acc.is_paper === 1 ? 'PAPER ONLY' : 'INVALID'}</td>
                  <td>
                    <button
                      type="button"
                      className="btn btn-secondary"
                      onClick={() => onSelectAccount(acc.id)}
                    >
                      {acc.id === selectedAccountId ? 'Selected' : 'Select'}
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {selectedAccount?.account_type === 'synthetic_demo' && (
        <div className="card">
          <h3 className="card-title">Reset Synthetic Demo Account</h3>
          <p className="muted" style={{ fontSize: 13, marginTop: 0 }}>
            Restricted strictly to <code>demo_synthetic</code>. User paper accounts cannot be reset here, and audit logs are always preserved.
          </p>
          <label style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 12, fontSize: 14 }}>
            <input
              type="checkbox"
              checked={confirmReset}
              onChange={(e) => setConfirmReset(e.target.checked)}
            />
            Confirm resetting synthetic demo balances, orders, positions, and demo journal
          </label>
          <button
            type="button"
            className="btn btn-danger"
            disabled={busy || !confirmReset}
            onClick={() => {
              void onResetDemo(selectedAccount.id, confirmReset).then(() => setConfirmReset(false));
            }}
          >
            Reset Synthetic Demo Account
          </button>
        </div>
      )}
    </div>
  );
}
