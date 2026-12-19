import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { App } from '../App';
import { LegendQuantClient } from '../api/client';
import { THEME_STORAGE_KEY } from '../theme';
import type { IngestionLogItem, InstrumentCoverageItem, ProviderStatusItem } from '../types';

const SAMPLE_PROVIDERS: ProviderStatusItem[] = [
  {
    provider: 'historical_csv',
    configured: true,
    healthy: true,
    status: 'healthy',
    latency_ms: 0,
    message: 'Historical CSV adapter ready.',
    checked_at: '2026-12-19T14:00:00Z',
    capabilities: {
      name: 'historical_csv',
      display_name: 'Licensed Historical CSV / Bhavcopy Import',
      exchanges: ['NSE', 'BSE'],
      supports_daily: true,
      supports_intraday: true,
      supported_timeframes: ['1d', '1w', '5m'],
      supports_corporate_actions: true,
      pricing_summary: 'Local CSV import.',
      rate_limit_summary: 'Local I/O (no HTTP rate limits).',
      historical_coverage_summary: 'Multi-year EOD & intraday CSV files.',
      requires_credentials: false,
      license_notes: 'Rejects sample_file rows.',
    },
    last_status: 'success',
    last_success_at: '2026-12-19T13:55:00Z',
    last_error_at: null,
    last_error_message: null,
    recent_success_count: 1,
    recent_failure_count: 0,
  },
  {
    provider: 'kite_connect',
    configured: false,
    healthy: false,
    status: 'unconfigured',
    latency_ms: null,
    message: 'KITE_API_KEY and KITE_ACCESS_TOKEN not configured.',
    checked_at: '2026-12-19T14:00:00Z',
    capabilities: {
      name: 'kite_connect',
      display_name: 'Zerodha Kite Connect v3',
      exchanges: ['NSE', 'BSE'],
      supports_daily: true,
      supports_intraday: true,
      supported_timeframes: ['1d', '1m', '5m'],
      supports_corporate_actions: false,
      pricing_summary: 'INR 500/month Connect add-on.',
      rate_limit_summary: '3 req/sec historical endpoint.',
      historical_coverage_summary: 'Multi-year chunked windows.',
      requires_credentials: true,
      license_notes: 'Requires KITE_API_KEY + KITE_ACCESS_TOKEN.',
    },
    last_status: 'failed',
    last_success_at: null,
    last_error_at: '2026-12-19T13:50:00Z',
    last_error_message: 'Kite Connect credentials missing (redacted).',
    recent_success_count: 0,
    recent_failure_count: 1,
  },
];

const SAMPLE_COVERAGE: InstrumentCoverageItem[] = [
  {
    instrument_id: 'inst-1',
    symbol: 'LQDEMO',
    exchange: 'SAMPLE',
    name: 'LQDEMO (SAMPLE)',
    provenance: 'synthetic_sample',
    is_sample: true,
    sector: null,
    isin: null,
    timeframe: '1d',
    candle_count: 26,
    earliest_bar_time: '2024-01-01T03:45:00Z',
    latest_bar_time: '2024-02-05T03:45:00Z',
    sources: ['sample_file'],
    mapped_providers: [],
    missing_sessions_count: 0,
    missing_sessions: [],
    duplicate_records_count: 0,
    invalid_ohlcv_count: 0,
    corporate_actions_count: 0,
    earliest_action_date: null,
    latest_action_date: null,
    last_ingested_at: null,
    last_ingestion_status: null,
  },
  {
    instrument_id: 'inst-tcs',
    symbol: 'TCS',
    exchange: 'NSE',
    name: 'TCS (NSE)',
    provenance: 'historical_import',
    is_sample: false,
    sector: 'Information Technology',
    isin: 'INE467B01029',
    timeframe: '1d',
    candle_count: 120,
    earliest_bar_time: '2024-01-01T03:45:00Z',
    latest_bar_time: '2024-06-28T03:45:00Z',
    sources: ['historical_csv'],
    mapped_providers: ['historical_csv'],
    missing_sessions_count: 2,
    missing_sessions: ['2024-03-11', '2024-05-20'],
    duplicate_records_count: 4,
    invalid_ohlcv_count: 0,
    corporate_actions_count: 1,
    earliest_action_date: '2024-01-25',
    latest_action_date: '2024-01-25',
    last_ingested_at: '2026-12-19T13:55:00Z',
    last_ingestion_status: 'partial',
  },
];

const SAMPLE_LOGS: IngestionLogItem[] = [
  {
    id: 'log-1',
    provider: 'historical_csv',
    instrument_id: 'inst-tcs',
    symbol: 'TCS',
    exchange: 'NSE',
    timeframe: '1d',
    provenance: 'historical_import',
    status: 'partial',
    bars_fetched: 124,
    bars_inserted: 120,
    bars_skipped_duplicate: 4,
    missing_sessions_count: 2,
    invalid_bars_count: 0,
    error_message: 'missing_exchange_sessions:2',
    created_at: '2026-12-19T13:55:00Z',
  },
  {
    id: 'log-2',
    provider: 'kite_connect',
    instrument_id: null,
    symbol: 'INFY',
    exchange: 'NSE',
    timeframe: '1d',
    provenance: 'broker_feed',
    status: 'failed',
    bars_fetched: 0,
    bars_inserted: 0,
    bars_skipped_duplicate: 0,
    missing_sessions_count: 0,
    invalid_bars_count: 0,
    error_message: 'Kite Connect credentials missing (KITE_API_KEY / KITE_ACCESS_TOKEN).',
    created_at: '2026-12-19T13:50:00Z',
  },
];

beforeEach(() => {
  window.localStorage.clear();
  document.documentElement.removeAttribute('data-theme');
  document.documentElement.removeAttribute('data-theme-preference');
});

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
  vi.spyOn(client, 'listProviders').mockResolvedValue(SAMPLE_PROVIDERS);
  vi.spyOn(client, 'listDataCoverage').mockResolvedValue(SAMPLE_COVERAGE);
  vi.spyOn(client, 'listIngestionLogs').mockResolvedValue(SAMPLE_LOGS);
  vi.spyOn(client, 'listCorporateActions').mockResolvedValue([
    {
      id: 'ca-1',
      instrument_id: 'inst-tcs',
      action_type: 'dividend',
      ex_date: '2024-01-25',
      ratio_numerator: null,
      ratio_denominator: null,
      cash_amount: '75.00',
      source: 'historical_csv',
      notes: 'Q3 Dividend',
      created_at: '2026-12-19T13:55:00Z',
    },
  ]);
  return client;
}

describe('App Navigation and Safety Badges', () => {
  it('shows fail-closed auth prompt when unauthenticated', () => {
    render(<App />);
    expect(screen.getByText(/API Authentication Required/i)).toBeInTheDocument();
    expect(screen.getByText(/PAPER ONLY · LIVE DISABLED/i)).toBeInTheDocument();
  });

  it('navigates across all 12 pages and displays synthetic demo warning', async () => {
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
      ['Data Manager', /Historical Data Manager & Provider Health/i],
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

  it('persists Light and Dark theme across remounts and respects system preference by default', async () => {
    const matchMediaDark = vi.fn().mockImplementation((query: string) => ({
      matches: query === '(prefers-color-scheme: dark)',
      media: query,
      addEventListener: vi.fn(),
      removeEventListener: vi.fn(),
    }));
    vi.stubGlobal('matchMedia', matchMediaDark);

    const client = createStubClient();
    const { unmount } = render(<App initialClient={client} initialToken="tok" />);
    await waitFor(() => {
      expect(screen.getByText(/SYNTHETIC DEMO ACCOUNT/i)).toBeInTheDocument();
    });
    expect(document.documentElement.dataset.theme).toBe('dark');
    expect(screen.getByRole('button', { name: /Switch to Light Mode/i })).toHaveAttribute(
      'aria-pressed',
      'true',
    );

    // Header toggle switches to Light Mode and persists in localStorage
    fireEvent.click(screen.getByRole('button', { name: /Switch to Light Mode/i }));
    expect(document.documentElement.dataset.theme).toBe('light');
    expect(window.localStorage.getItem(THEME_STORAGE_KEY)).toBe('light');
    unmount();

    // Even when OS still prefers dark, persisted user preference ('light') wins on restart
    render(<App initialClient={client} initialToken="tok" />);
    await waitFor(() => {
      expect(screen.getByText(/SYNTHETIC DEMO ACCOUNT/i)).toBeInTheDocument();
    });
    expect(document.documentElement.dataset.theme).toBe('light');

    // Settings selector switches explicitly to Dark Mode across all pages
    fireEvent.click(screen.getByRole('button', { name: 'Settings' }));
    fireEvent.change(screen.getByLabelText('Color Theme'), { target: { value: 'dark' } });
    expect(document.documentElement.dataset.theme).toBe('dark');
    expect(window.localStorage.getItem(THEME_STORAGE_KEY)).toBe('dark');
    expect(screen.getByText(/Active Theme: Dark/i)).toBeInTheDocument();
    vi.unstubAllGlobals();
  });

  it('supports Historical Ingestion, Duplicate Guard, Provider Health, and Coverage without leaking secrets', async () => {
    const client = createStubClient();
    const ingestSpy = vi.spyOn(client, 'ingestHistoricalData').mockResolvedValue({
      provider: 'historical_csv',
      provenance: 'historical_import',
      status: 'success',
      instrument: {
        id: 'inst-infy',
        symbol: 'INFY',
        exchange: 'NSE',
        name: 'INFY (NSE)',
        currency: 'INR',
        is_sample: 0,
        provenance: 'historical_import',
        created_at: '2026-12-19T14:00:00Z',
      },
      mapping: null,
      candles_fetched: 50,
      candles_inserted: 50,
      candles_skipped_duplicate: 0,
      total_candles: 50,
      corporate_actions_inserted: 1,
      missing_sessions: [],
      warnings: [],
      log_id: 'log-new',
    });

    render(<App initialClient={client} initialToken="tok" />);
    await waitFor(() => {
      expect(screen.getByText(/SYNTHETIC DEMO ACCOUNT/i)).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole('button', { name: 'Data Manager' }));
    expect(
      screen.getByRole('heading', { name: /Historical Data Manager & Provider Health/i }),
    ).toBeInTheDocument();

    // 1. Ingestion tab shows historical logs including partial and failed jobs
    expect(screen.getByText('missing_exchange_sessions:2')).toBeInTheDocument();
    expect(screen.getByText(/Kite Connect credentials missing/i)).toBeInTheDocument();

    // Duplicate overlap guard blocks overlapping TCS run before submitting
    fireEvent.change(screen.getByLabelText('Instrument Symbol'), { target: { value: 'TCS' } });
    fireEvent.click(screen.getByRole('button', { name: /Run Historical Ingestion/i }));
    await waitFor(() => {
      expect(screen.getByRole('alert')).toHaveTextContent(/Duplicate guard active/i);
    });
    expect(ingestSpy).not.toHaveBeenCalled();

    // Submitting new INFY CSV ingestion invokes backend service cleanly
    fireEvent.change(screen.getByLabelText('Instrument Symbol'), { target: { value: 'INFY' } });
    fireEvent.change(screen.getByLabelText(/CSV File Path/i), { target: { value: 'nse/INFY.csv' } });
    fireEvent.click(screen.getByRole('button', { name: /Run Historical Ingestion/i }));
    await waitFor(() => {
      expect(ingestSpy).toHaveBeenCalledTimes(1);
      expect(screen.getByText(/Last Ingestion \(SUCCESS · historical_csv\)/i)).toBeInTheDocument();
    });

    // 2. Provider Health tab displays configured state, rate limits, last success/error, zero secrets
    fireEvent.click(screen.getByRole('tab', { name: /Provider Health/i }));
    expect(screen.getByText('Zerodha Kite Connect v3')).toBeInTheDocument();
    expect(screen.getByText('Credentials Missing')).toBeInTheDocument();
    expect(screen.getByText(/3 req\/sec historical endpoint/i)).toBeInTheDocument();

    // 3. Data Coverage tab clearly separates synthetic LQDEMO from real TCS NSE data & inspects corporate actions
    fireEvent.click(screen.getByRole('tab', { name: /Data Coverage & Quality/i }));
    expect(screen.getByText('SYNTHETIC SAMPLE (NON-REAL)')).toBeInTheDocument();
    expect(screen.getByText('HISTORICAL IMPORT')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: '2 gaps' }));
    expect(screen.getByText('2024-03-11, 2024-05-20')).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: '1 actions' }));
    await waitFor(() => {
      expect(screen.getByText('Q3 Dividend')).toBeInTheDocument();
    });
  });
});
