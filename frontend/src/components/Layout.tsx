import type { ReactNode } from 'react';
import type { ResolvedTheme } from '../theme';
import type { Account, PageId } from '../types';

const NAV_ITEMS: Array<{ id: PageId; label: string }> = [
  { id: 'dashboard', label: 'Dashboard' },
  { id: 'portfolio', label: 'Portfolio' },
  { id: 'positions', label: 'Positions' },
  { id: 'orders', label: 'Orders' },
  { id: 'trades', label: 'Trades' },
  { id: 'strategies', label: 'Strategy Library' },
  { id: 'scanner', label: 'Market Scanner' },
  { id: 'data-manager', label: 'Data Manager' },
  { id: 'research', label: 'Quant Research' },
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
  resolvedTheme: ResolvedTheme;
  onToggleTheme: () => void;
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
  resolvedTheme,
  onToggleTheme,
  children,
}: LayoutProps) {
  const selectedAccount = accounts.find((a) => a.id === selectedAccountId);
  const isDark = resolvedTheme === 'dark';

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
            <label htmlFor="active-account-select" className="topbar-label">
              Account:
            </label>
            <select
              id="active-account-select"
              className="control-select"
              value={selectedAccountId}
              onChange={(e) => onSelectAccount(e.target.value)}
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
            <button
              type="button"
              className="btn btn-secondary theme-toggle"
              aria-label={isDark ? 'Switch to Light Mode' : 'Switch to Dark Mode'}
              aria-pressed={isDark}
              onClick={onToggleTheme}
            >
              {isDark ? (
                <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                  <circle cx="12" cy="12" r="4" />
                  <path d="M12 2v2M12 20v2M4.93 4.93l1.41 1.41M17.66 17.66l1.41 1.41M2 12h2M20 12h2M6.34 17.66l-1.41 1.41M19.07 4.93l-1.41 1.41" />
                </svg>
              ) : (
                <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                  <path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z" />
                </svg>
              )}
              <span>{isDark ? 'Dark Mode' : 'Light Mode'}</span>
            </button>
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
