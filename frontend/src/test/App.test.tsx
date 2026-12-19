import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';
import { App } from '../App';
import { LegendQuantClient } from '../api/client';

function createStubClient(): LegendQuantClient {
  const client = new LegendQuantClient('http://127.0.0.1:8000', 'tok');
  vi.spyOn(client, 'health').mockResolvedValue({ status: 'ok', live_trading_enabled: false });
  vi.spyOn(client, 'healthDetails').mockResolvedValue({
    status: 'ok',
    live_trading_enabled: false,
    database_dialect: 'sqlite',
    auth_configured: true,
    rate_limit_per_minute: 300,
  });
  vi.spyOn(client, 'listAccounts').mockResolvedValue([
    {
      id: 'acct-demo',
      name: 'demo_synthetic',
      account_type: 'synthetic_demo',
      currency: 'INR',
      initial_cash: '1000000.00',
      cash: '989260.67',
      peak_equity: '1000000.00',
      is_paper: 1,
      created_at: '2026-12-18T00:00:00Z',
      updated_at: '2026-12-18T00:00:00Z',
    },
  ]);
  vi.spyOn(client, 'listInstruments').mockResolvedValue([
    {
      id: 'inst-1',
      symbol: 'LQDEMO',
      exchange: 'SAMPLE',
      name: 'LQDEMO (SAMPLE)',
      currency: 'INR',
      is_sample: 1,
      provenance: 'synthetic_sample',
      created_at: '2026-12-18T00:00:00Z',
    },
  ]);
  vi.spyOn(client, 'listStrategies').mockResolvedValue([
    {
      id: 'strat-1',
      code: 'sample_sma_volume',
      name: 'Sample SMA and volume cross',
      category: 'experimental_trend',
      origin: 'internal_sample',
      status: 'experimental',
      summary: 'Experimental SMA rule',
      created_at: '2026-12-18T00:00:00Z',
    },
  ]);
  vi.spyOn(client, 'listLegends').mockResolvedValue([
    { code: 'minervini', status: 'IMPLEMENTED' },
    { code: 'oneil', status: 'IMPLEMENTED' },
    { code: 'weinstein', status: 'IMPLEMENTED' },
    { code: 'buffett', status: 'NOT_IMPLEMENTED' },
  ]);
  vi.spyOn(client, 'listSignals').mockResolvedValue([]);
  vi.spyOn(client, 'listCandles').mockResolvedValue([]);
  vi.spyOn(client, 'getPortfolio').mockResolvedValue({
    account_id: 'acct-demo',
    account_name: 'demo_synthetic',
    account_type: 'synthetic_demo',
    initial_cash: '1000000.00',
    cash: '989260.67',
    peak_equity: '1000000.00',
    open_positions_count: 0,
    unrealized_pnl: '0.00',
    realized_pnl: '-10739.33',
    total_equity: '989260.67',
    live_trading_enabled: false,
  });
  vi.spyOn(client, 'getRiskLimits').mockResolvedValue({
    id: 'rl-1',
    account_id: 'acct-demo',
    risk_fraction: '0.010000',
    stop_fraction: '0.020000',
    max_daily_loss_fraction: '0.020000',
    max_drawdown_fraction: '0.100000',
    max_open_positions: 3,
    max_orders_per_run: 10,
    kill_switch: 0,
    updated_at: '2026-12-18T00:00:00Z',
  });
  vi.spyOn(client, 'listRiskDecisions').mockResolvedValue([]);
  vi.spyOn(client, 'listPositions').mockResolvedValue([]);
  vi.spyOn(client, 'listOrders').mockResolvedValue([]);
  vi.spyOn(client, 'listJournal').mockResolvedValue([]);
  vi.spyOn(client, 'listAuditLogs').mockResolvedValue([]);
  return client;
}

describe('App Navigation and Safety Badges', () => {
  it('shows fail-closed auth prompt when unauthenticated', () => {
    render(<App />);
    expect(screen.getByText(/API Authentication Required/i)).toBeInTheDocument();
    expect(screen.getByText(/PAPER ONLY · LIVE DISABLED/i)).toBeInTheDocument();
  });

  it('navigates across all 11 pages and displays synthetic demo warning', async () => {
    const client = createStubClient();
    render(<App initialClient={client} initialToken="tok" />);

    await waitFor(() => {
      expect(screen.getByText(/SYNTHETIC DEMO ACCOUNT/i)).toBeInTheDocument();
      expect(screen.getAllByText(/989260\.67/).length).toBeGreaterThanOrEqual(2);
      expect(screen.getByText(/-10739\.33/)).toBeInTheDocument();
    });

    const navChecks: Array<[string, RegExp]> = [
      ['Portfolio', /Portfolio & Accounts/i],
      ['Positions', /^Positions$/i],
      ['Orders', /^Orders$/i],
      ['Trades', /^Trade Journal$/i],
      ['Strategy Library', /^Strategy Library$/i],
      ['Market Scanner', /^Market Scanner$/i],
      ['Risk Management', /^Risk Management$/i],
      ['Paper Trading', /^Paper Trading Workbench$/i],
      ['Backtesting', /^Backtesting$/i],
      ['Settings', /^Settings & Security$/i],
      ['Dashboard', /^Dashboard$/i],
    ];
    for (const [label, headingRegex] of navChecks) {
      fireEvent.click(screen.getByRole('button', { name: label }));
      expect(screen.getByRole('heading', { name: headingRegex })).toBeInTheDocument();
      if (label === 'Strategy Library') {
        expect(screen.getAllByText('IMPLEMENTED')).toHaveLength(3);
        expect(screen.getByText('NOT_IMPLEMENTED')).toBeInTheDocument();
      }
    }
  });

  it('reproduces empty 500 error during Authenticate Session and succeeds when backend responds', async () => {
    const empty500Fetch = vi.fn(async () => new Response('', { status: 500 }));
    vi.stubGlobal('fetch', empty500Fetch);

    const { unmount } = render(<App />);
    await waitFor(() => {
      expect(screen.getByRole('alert')).toHaveTextContent(/127\.0\.0\.1:8000/);
    });

    fireEvent.change(screen.getByLabelText('API Token'), {
      target: { value: '  LQ-LOCAL-DEV-2026-CHANGE-THIS  ' },
    });
    fireEvent.click(screen.getByRole('button', { name: /Authenticate Session/i }));

    await waitFor(() => {
      expect(screen.getByRole('alert')).toHaveTextContent(/HTTP 500/i);
    });
    expect(screen.getByText(/API Authentication Required/i)).toBeInTheDocument();
    unmount();

    // Now simulate live backend responding cleanly with trimmed bearer token
    const okFetch = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      if (url.endsWith('/api/v1/health')) {
        return new Response(JSON.stringify({ status: 'ok', live_trading_enabled: false }), {
          status: 200,
        });
      }
      const auth = (init?.headers as Record<string, string>)?.Authorization;
      if (auth !== 'Bearer LQ-LOCAL-DEV-2026-CHANGE-THIS') {
        return new Response(JSON.stringify({ detail: 'Invalid API token.' }), { status: 401 });
      }
      if (url.endsWith('/api/v1/health/details')) {
        return new Response(
          JSON.stringify({
            status: 'ok',
            live_trading_enabled: false,
            database_dialect: 'sqlite',
            auth_configured: true,
            rate_limit_per_minute: 300,
          }),
          { status: 200 },
        );
      }
      if (url.endsWith('/api/v1/accounts')) {
        return new Response(
          JSON.stringify([
            {
              id: 'acct-demo',
              name: 'demo_synthetic',
              account_type: 'synthetic_demo',
              currency: 'INR',
              initial_cash: '1000000.00',
              cash: '1000000.00',
              peak_equity: '1000000.00',
              is_paper: 1,
              created_at: '2026-12-18T00:00:00Z',
              updated_at: '2026-12-18T00:00:00Z',
            },
          ]),
          { status: 200 },
        );
      }
      if (url.endsWith('/api/v1/strategies/legends')) {
        return new Response(JSON.stringify([{ code: 'minervini', status: 'NOT_IMPLEMENTED' }]), {
          status: 200,
        });
      }
      if (url.includes('/portfolio')) {
        return new Response(
          JSON.stringify({
            account_id: 'acct-demo',
            account_name: 'demo_synthetic',
            account_type: 'synthetic_demo',
            initial_cash: '1000000.00',
            cash: '1000000.00',
            peak_equity: '1000000.00',
            open_positions_count: 0,
            unrealized_pnl: '0.00',
            realized_pnl: '0.00',
            total_equity: '1000000.00',
            live_trading_enabled: false,
          }),
          { status: 200 },
        );
      }
      if (url.includes('/risk/limits')) {
        return new Response(
          JSON.stringify({
            id: 'rl-1',
            account_id: 'acct-demo',
            risk_fraction: '0.01',
            stop_fraction: '0.02',
            max_daily_loss_fraction: '0.02',
            max_drawdown_fraction: '0.10',
            max_open_positions: 3,
            max_orders_per_run: 10,
            kill_switch: 0,
            updated_at: '2026-12-18T00:00:00Z',
          }),
          { status: 200 },
        );
      }
      return new Response(JSON.stringify([]), { status: 200 });
    });
    vi.stubGlobal('fetch', okFetch);

    render(<App />);
    fireEvent.change(screen.getByLabelText('API Token'), {
      target: { value: '  LQ-LOCAL-DEV-2026-CHANGE-THIS  ' },
    });
    fireEvent.click(screen.getByRole('button', { name: /Authenticate Session/i }));

    await waitFor(() => {
      expect(screen.getByRole('status')).toHaveTextContent('Authenticated with FastAPI backend.');
      expect(screen.queryByText(/API Authentication Required/i)).not.toBeInTheDocument();
      expect(screen.getByText(/SYNTHETIC DEMO ACCOUNT/i)).toBeInTheDocument();
    });
    vi.unstubAllGlobals();
  });
});
