import type { ReactNode } from 'react';
import type { Account, PageId } from '../types';

const NAV_ITEMS: Array<{ id: PageId; label: string }> = [
  { id: 'dashboard', label: 'Dashboard' },
  { id: 'portfolio', label: 'Portfolio' },
  { id: 'positions', label: 'Positions' },
  { id: 'orders', label: 'Orders' },
  { id: 'trades', label: 'Trades' },
  { id: 'strategies', label: 'Strategy Library' },
  { id: 'scanner', label: 'Market Scanner' },
  { id: 'risk', label: 'Risk Management' },
  { id: 'paper', label: 'Paper Trading' },
  { id: 'backtesting', label: 'Backtesting' },
  { id: 'settings', label: 'Settings' },
];

interface LayoutProps {
  activePage: PageId;
  onSelectPage: (page: PageId) => void;
  accounts: Account[];
  selectedAccountId: string;
  onSelectAccount: (id: string) => void;
  isAuthenticated: boolean;
  liveTradingEnabled: boolean;
  children: ReactNode;
}

export function Layout({
  activePage,
  onSelectPage,
  accounts,
  selectedAccountId,
  onSelectAccount,
  isAuthenticated,
  liveTradingEnabled,
  children,
}: LayoutProps) {
  const selectedAccount = accounts.find((a) => a.id === selectedAccountId);

  return (
    <div className="app-shell">
      <nav className="sidebar" aria-label="Main navigation">
        <div className="brand">
          <h1 className="brand-title">LegendQuant AI</h1>
          <p className="brand-sub">Paper-Trading Research Desk</p>
        </div>
        <ul className="nav-list">
          {NAV_ITEMS.map((item) => (
            <li key={item.id}>
              <button
                type="button"
                className={`nav-btn ${activePage === item.id ? 'active' : ''}`}
                onClick={() => onSelectPage(item.id)}
              >
                {item.label}
              </button>
            </li>
          ))}
        </ul>
      </nav>

      <div className="main-area">
        <header className="topbar">
          <div className="topbar-group">
            <label htmlFor="active-account-select" style={{ fontSize: 13, fontWeight: 600 }}>
              Account:
            </label>
            <select
              id="active-account-select"
              value={selectedAccountId}
              onChange={(e) => onSelectAccount(e.target.value)}
              style={{
                padding: '6px 10px',
                border: '1px solid #dce2ec',
                borderRadius: 6,
                fontSize: 13,
              }}
            >
              {accounts.length === 0 ? (
                <option value="">No paper account loaded</option>
              ) : (
                accounts.map((acc) => (
                  <option key={acc.id} value={acc.id}>
                    {acc.name} ({acc.account_type === 'synthetic_demo' ? 'Synthetic Demo' : 'User Paper'})
                  </option>
                ))
              )}
            </select>
            {selectedAccount?.account_type === 'synthetic_demo' && (
              <span className="badge badge-demo">SYNTHETIC DEMO ACCOUNT</span>
            )}
          </div>

          <div className="topbar-group">
            <span className="badge badge-paper">
              {liveTradingEnabled ? 'LIVE WARNING' : 'PAPER ONLY · LIVE DISABLED'}
            </span>
            <span className={`badge ${isAuthenticated ? 'badge-ok' : 'badge-bad'}`}>
              {isAuthenticated ? 'API Token Active' : 'Auth Required'}
            </span>
          </div>
        </header>

        <main className="content">{children}</main>
      </div>
    </div>
  );
}
