import { useState, type FormEvent } from 'react';
import type { ResolvedTheme, ThemePreference } from '../theme';
import type { HealthDetailsResponse, HealthResponse } from '../types';

interface SettingsPageProps {
  apiBaseUrl: string;
  apiToken: string;
  health: HealthResponse | null;
  healthDetails: HealthDetailsResponse | null;
  themePreference: ThemePreference;
  resolvedTheme: ResolvedTheme;
  onChangeThemePreference: (pref: ThemePreference) => void;
  onSaveConnection: (baseUrl: string, token: string) => Promise<void>;
}

export function SettingsPage({
  apiBaseUrl,
  apiToken,
  health,
  healthDetails,
  themePreference,
  resolvedTheme,
  onChangeThemePreference,
  onSaveConnection,
}: SettingsPageProps) {
  const [urlInput, setUrlInput] = useState(apiBaseUrl);
  const [tokenInput, setTokenInput] = useState(apiToken);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    await onSaveConnection(urlInput.trim(), tokenInput.trim());
  };

  return (
    <div>
      <div className="page-header">
        <div>
          <h2 className="page-title">Settings & Security</h2>
          <p className="page-desc">
            Configure local API connection, fail-closed Bearer token (held strictly in memory), and workspace appearance.
          </p>
        </div>
      </div>

      <div className="card">
        <h3 className="card-title">Appearance & Theme Preference</h3>
        <p className="muted" style={{ fontSize: 13, marginTop: 0 }}>
          Theme preference persists in browser storage across refreshes; System follows your OS color scheme when no explicit mode is selected.
        </p>
        <div className="form-grid" style={{ alignItems: 'end' }}>
          <div className="field">
            <label htmlFor="theme-preference-select">Color Theme</label>
            <select
              id="theme-preference-select"
              value={themePreference}
              onChange={(e) => onChangeThemePreference(e.target.value as ThemePreference)}
            >
              <option value="system">System Default</option>
              <option value="light">Light Mode</option>
              <option value="dark">Dark Mode</option>
            </select>
          </div>
          <div>
            <span className="badge badge-muted">
              Active Theme: {resolvedTheme === 'dark' ? 'Dark' : 'Light'}
            </span>
          </div>
        </div>
      </div>

      <div className="card">
        <h3 className="card-title">API Connection & Fail-Closed Auth</h3>
        <form onSubmit={(e) => void handleSubmit(e)}>
          <div className="form-grid">
            <div className="field">
              <label htmlFor="settings-url">API Base URL (blank uses Vite /api proxy)</label>
              <input
                id="settings-url"
                value={urlInput}
                onChange={(e) => setUrlInput(e.target.value)}
                placeholder="http://127.0.0.1:8000"
              />
            </div>
            <div className="field">
              <label htmlFor="settings-token">Bearer API Token</label>
              <input
                id="settings-token"
                type="password"
                value={tokenInput}
                onChange={(e) => setTokenInput(e.target.value)}
                placeholder="Enter server API_TOKEN"
              />
            </div>
          </div>
          <button type="submit" className="btn btn-primary">
            Apply & Connect
          </button>
        </form>
      </div>

      <div className="card">
        <h3 className="card-title">System Safety & Diagnostics</h3>
        <p style={{ margin: '4px 0', fontSize: 14 }}>
          Liveness Status: <strong>{health?.status ?? 'Unknown'}</strong>
        </p>
        <p style={{ margin: '4px 0', fontSize: 14 }}>
          Live Trading Routing:{' '}
          <strong className={health?.live_trading_enabled ? 'negative' : 'positive'}>
            {health?.live_trading_enabled ? 'ENABLED (UNSAFE)' : 'DISABLED (Paper-Only Guard Active)'}
          </strong>
        </p>
        {healthDetails && (
          <>
            <p style={{ margin: '4px 0', fontSize: 14 }}>
              Database Dialect: <code className="mono">{healthDetails.database_dialect}</code>
            </p>
            <p style={{ margin: '4px 0', fontSize: 14 }}>
              Server Auth Configured: <strong>{String(healthDetails.auth_configured)}</strong>
            </p>
            <p style={{ margin: '4px 0', fontSize: 14 }}>
              Rate Limit: <strong className="num">{healthDetails.rate_limit_per_minute} req/min</strong>
            </p>
          </>
        )}
      </div>
    </div>
  );
}
