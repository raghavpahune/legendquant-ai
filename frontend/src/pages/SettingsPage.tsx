import { useState, type FormEvent } from 'react';
import type { HealthDetailsResponse, HealthResponse } from '../types';

interface SettingsPageProps {
  apiBaseUrl: string;
  apiToken: string;
  health: HealthResponse | null;
  healthDetails: HealthDetailsResponse | null;
  onSaveConnection: (baseUrl: string, token: string) => Promise<void>;
}

export function SettingsPage({
  apiBaseUrl,
  apiToken,
  health,
  healthDetails,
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
            Configure local API connection and Bearer token (held strictly in memory, never written to localStorage).
          </p>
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
