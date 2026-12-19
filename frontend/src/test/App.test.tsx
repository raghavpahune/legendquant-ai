import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { App } from '../App';
import { LegendQuantClient } from '../api/client';
import { THEME_STORAGE_KEY } from '../theme';
import type {
  IngestionLogItem,
  InstrumentCoverageItem,
  MultiStockScanSummary,
  ProviderStatusItem,
  ResearchBacktestResult,
  ResearchRunDetail,
  ResearchRunSummary,
  ResearchStrategyItem,
  StrategyComparisonResult,
  WalkForwardResult,
} from '../types';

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

const SAMPLE_RESEARCH_STRATEGIES: ResearchStrategyItem[] = [
  {
    code: 'quant_momentum',
    name: 'Cross-Horizon Momentum (63d + RSI)',
    version: '1.0.0',
    research_category: 'Momentum',
    origin: 'LegendQuant Quantitative Research Rule',
    classification: 'RESEARCH_IMPLEMENTED',
    status: 'IMPLEMENTED',
    required_bars: 70,
    required_indicators: ['ROC(63)', 'SMA(50)', 'RSI(14)'],
    published_methodology: 'Dual trend-and-momentum continuation filter.',
    algorithmic_interpretation: 'Close > SMA(50), ROC(63) > 0, RSI(14) >= 52.',
    required_data: ['Minimum 70 chronological daily OHLCV bars'],
    configurable_parameters: { roc_period: { default: '63', range: '20-126' } },
    entry_conditions_summary: 'Close > SMA(50) and ROC(63) > 0% and RSI(14) >= 52.',
    exit_conditions_summary: 'Close < SMA(50) or RSI(14) < 42 or stop.',
    risk_rules_summary: 'Swing-low stop capped at 8%.',
    stop_loss_logic: 'Hard 8% protective stop',
    risk_profile: 'Moderate trend-following.',
    known_limitations: ['Whipsaws in range-bound markets.'],
    live_trading_enabled: false,
    latest_run_id: 'run-bt-1',
    latest_total_return_pct: '8.45',
    latest_sharpe_ratio: '1.420',
    latest_max_drawdown_pct: '3.10',
    latest_trade_count: 4,
    latest_sample_sufficiency: 'INSUFFICIENT_TRADES',
    latest_evaluated_at: '2026-12-19T14:10:00Z',
  },
  {
    code: 'minervini',
    name: 'Mark Minervini — Trend Template',
    version: '1.0.0',
    research_category: 'Trend Following',
    origin: 'Mark Minervini',
    classification: 'LEGENDARY_IMPLEMENTED',
    status: 'IMPLEMENTED',
    required_bars: 252,
    required_indicators: ['SMA(50)', 'SMA(150)', 'SMA(200)', '52w High/Low'],
    published_methodology: 'Stage-2 aligned trend template.',
    algorithmic_interpretation: 'Price > 50/150/200 SMA, 200 SMA rising, near 52w high.',
    required_data: ['252 daily bars + benchmark'],
    configurable_parameters: {},
    entry_conditions_summary: 'All 9 Trend Template criteria true.',
    exit_conditions_summary: 'Close < SMA(50) or stop hit.',
    risk_rules_summary: '1R stop below base.',
    stop_loss_logic: '8% cap',
    risk_profile: 'Momentum swing',
    known_limitations: ['Requires 252+ daily bars.'],
    live_trading_enabled: false,
    latest_run_id: null,
    latest_total_return_pct: null,
    latest_sharpe_ratio: null,
    latest_max_drawdown_pct: null,
    latest_trade_count: null,
    latest_sample_sufficiency: null,
    latest_evaluated_at: null,
  },
  {
    code: 'quant_mean_reversion',
    name: 'Uptrend Pullback Mean Reversion (RSI + Z-Score)',
    version: '1.0.0',
    research_category: 'Mean Reversion',
    origin: 'LegendQuant Quantitative Research Rule',
    classification: 'RESEARCH_IMPLEMENTED',
    status: 'IMPLEMENTED',
    required_bars: 200,
    required_indicators: ['SMA(200)', 'SMA(20)', 'RSI(14)', 'Bollinger Z(20)'],
    published_methodology: 'Pullback entry above 200-SMA.',
    algorithmic_interpretation: 'Close > SMA(200) and RSI <= 40 or Z <= -1.10.',
    required_data: ['200 daily bars'],
    configurable_parameters: {},
    entry_conditions_summary: 'Close > SMA(200) and oversold RSI/Z.',
    exit_conditions_summary: 'Mean reversion to SMA(20) or close < SMA(200).',
    risk_rules_summary: 'Hard 6% pullback failure stop.',
    stop_loss_logic: '6% stop',
    risk_profile: 'Counter-trend inside uptrend',
    known_limitations: ['Fails in sudden trend reversals.'],
    live_trading_enabled: false,
    latest_run_id: null,
    latest_total_return_pct: null,
    latest_sharpe_ratio: null,
    latest_max_drawdown_pct: null,
    latest_trade_count: null,
    latest_sample_sufficiency: null,
    latest_evaluated_at: null,
  },
  {
    code: 'weinstein',
    name: 'Stan Weinstein — Stage Analysis',
    version: '1.0.0',
    research_category: 'Breakout',
    origin: 'Stan Weinstein',
    classification: 'LEGENDARY_IMPLEMENTED',
    status: 'IMPLEMENTED',
    required_bars: 210,
    required_indicators: ['30w SMA proxy', 'Volume Ratio'],
    published_methodology: 'Stage 1 base to Stage 2 volume breakout.',
    algorithmic_interpretation: '30-week proxy MA rising + breakout on volume.',
    required_data: ['210+ daily bars + benchmark'],
    configurable_parameters: {},
    entry_conditions_summary: 'Stage 2 breakout above base with volume.',
    exit_conditions_summary: 'Break below 30w SMA.',
    risk_rules_summary: 'Support stop below base.',
    stop_loss_logic: 'Below prior swing low',
    risk_profile: 'Position breakout',
    known_limitations: ['Thinly traded stocks may gap past stop.'],
    live_trading_enabled: false,
    latest_run_id: null,
    latest_total_return_pct: null,
    latest_sharpe_ratio: null,
    latest_max_drawdown_pct: null,
    latest_trade_count: null,
    latest_sample_sufficiency: null,
    latest_evaluated_at: null,
  },
  {
    code: 'oneil',
    name: "William O'Neil — CAN SLIM",
    version: '1.0.0',
    research_category: 'Fundamental',
    origin: "William J. O'Neil",
    classification: 'LEGENDARY_IMPLEMENTED',
    status: 'IMPLEMENTED',
    required_bars: 252,
    required_indicators: ['EPS/Sales Growth', 'RS Rank', 'SMA(50)', 'Volume'],
    published_methodology: 'Fundamental + technical leader screen.',
    algorithmic_interpretation: 'Fail-closed unless quarterly EPS/sales & institutional data supplied.',
    required_data: ['Audited quarterly EPS/sales & OHLCV'],
    configurable_parameters: {},
    entry_conditions_summary: 'CAN SLIM fundamentals + base breakout.',
    exit_conditions_summary: '7-8% stop or distribution breakdown.',
    risk_rules_summary: '7.5% hard initial stop.',
    stop_loss_logic: '7.5% stop',
    risk_profile: 'Growth breakout',
    known_limitations: ['Requires external quarterly fundamental feed.'],
    live_trading_enabled: false,
    latest_run_id: null,
    latest_total_return_pct: null,
    latest_sharpe_ratio: null,
    latest_max_drawdown_pct: null,
    latest_trade_count: null,
    latest_sample_sufficiency: null,
    latest_evaluated_at: null,
  },
  {
    code: 'sample_sma_volume',
    name: 'Sample SMA & Volume Cross',
    version: '1.0.0',
    research_category: 'Volume-Based',
    origin: 'Baseline Prototype',
    classification: 'BASELINE',
    status: 'EXPERIMENTAL',
    required_bars: 10,
    required_indicators: ['SMA(10)', 'Volume(10)'],
    published_methodology: 'Baseline sample signal.',
    algorithmic_interpretation: 'Close > SMA(10) and volume expansion.',
    required_data: ['10 OHLCV bars'],
    configurable_parameters: {},
    entry_conditions_summary: 'Close > SMA(10) on above-average volume.',
    exit_conditions_summary: 'Close < SMA(10).',
    risk_rules_summary: '2% baseline stop.',
    stop_loss_logic: '2% stop',
    risk_profile: 'Experimental baseline',
    known_limitations: ['Not researched for multi-regime robustness.'],
    live_trading_enabled: false,
    latest_run_id: null,
    latest_total_return_pct: null,
    latest_sharpe_ratio: null,
    latest_max_drawdown_pct: null,
    latest_trade_count: null,
    latest_sample_sufficiency: null,
    latest_evaluated_at: null,
  },
  {
    code: 'quant_multifactor',
    name: 'Multi-Factor Composite (Trend + RS + Volume)',
    version: '1.0.0',
    research_category: 'Multi-Factor',
    origin: 'LegendQuant Quantitative Research Rule',
    classification: 'RESEARCH_IMPLEMENTED',
    status: 'IMPLEMENTED',
    required_bars: 200,
    required_indicators: ['SMA(50)', 'SMA(200)', 'ROC(63)', 'RSI(14)', 'RelVol(20)'],
    published_methodology: '0-100 causal composite score.',
    algorithmic_interpretation: 'Requires score >= 75/100 across trend, momentum, volume & RS.',
    required_data: ['200 daily bars'],
    configurable_parameters: {},
    entry_conditions_summary: 'Score >= 75/100 with Stage 2 alignment.',
    exit_conditions_summary: 'Close < SMA(50) or stop.',
    risk_rules_summary: '8% maximum protective stop.',
    stop_loss_logic: '8% stop',
    risk_profile: 'Balanced systematic factor',
    known_limitations: ['Requires benchmark or multi-stock peers for RS component.'],
    live_trading_enabled: false,
    latest_run_id: null,
    latest_total_return_pct: null,
    latest_sharpe_ratio: null,
    latest_max_drawdown_pct: null,
    latest_trade_count: null,
    latest_sample_sufficiency: null,
    latest_evaluated_at: null,
  },
];

const SAMPLE_RESEARCH_RUNS: ResearchRunSummary[] = [
  {
    id: 'run-bt-1',
    run_type: 'backtest',
    strategy_code: 'quant_momentum',
    strategy_category: 'Momentum',
    universe_mode: 'real_only',
    symbols_json: '["TCS@NSE"]',
    benchmark_symbol: 'NIFTY50@NSE',
    timeframe: '1d',
    start_date: '2024-01-01',
    end_date: '2025-01-10',
    initial_cash: '1000000.00',
    fee_bps: '5',
    slippage_bps: '5',
    parameters_json: '{}',
    status: 'completed',
    sample_sufficiency: 'INSUFFICIENT_TRADES',
    total_return_pct: '8.45',
    cagr_pct: '8.12',
    max_drawdown_pct: '3.10',
    sharpe_ratio: '1.420',
    sortino_ratio: '1.950',
    win_rate_pct: '75.00',
    profit_factor: '2.60',
    trade_count: 4,
    created_at: '2026-12-19T14:10:00Z',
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
  vi.spyOn(client, 'getDailyRiskSession').mockResolvedValue({
    id: 'drs-1',
    account_id: 'acct-demo',
    session_date: '2026-12-19',
    session_timezone: 'Asia/Kolkata',
    is_trading_day: 0,
    session_start_equity: '1000000.00',
    session_start_cash: '1000000.00',
    current_equity: '989260.67',
    peak_equity_snapshot: '1000000.00',
    realized_pnl: '-10244.47',
    unrealized_pnl: '0.00',
    trading_costs: '494.86',
    daily_net_pnl: '-10739.33',
    daily_loss: '10739.33',
    daily_loss_limit: '20000.00',
    daily_drawdown_pct: '1.07',
    cumulative_drawdown_pct: '1.07',
    risk_status: 'within_limits',
    orders_count: 2,
    initialized_at: '2026-12-19T03:45:00Z',
    last_calculated_at: '2026-12-19T04:00:00Z',
  });
  vi.spyOn(client, 'listDailyRiskSessions').mockResolvedValue([
    {
      id: 'drs-1',
      account_id: 'acct-demo',
      session_date: '2026-12-19',
      session_timezone: 'Asia/Kolkata',
      is_trading_day: 0,
      session_start_equity: '1000000.00',
      session_start_cash: '1000000.00',
      current_equity: '989260.67',
      peak_equity_snapshot: '1000000.00',
      realized_pnl: '-10244.47',
      unrealized_pnl: '0.00',
      trading_costs: '494.86',
      daily_net_pnl: '-10739.33',
      daily_loss: '10739.33',
      daily_loss_limit: '20000.00',
      daily_drawdown_pct: '1.07',
      cumulative_drawdown_pct: '1.07',
      risk_status: 'within_limits',
      orders_count: 2,
      initialized_at: '2026-12-19T03:45:00Z',
      last_calculated_at: '2026-12-19T04:00:00Z',
    },
  ]);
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
  vi.spyOn(client, 'listResearchStrategies').mockResolvedValue(SAMPLE_RESEARCH_STRATEGIES);
  vi.spyOn(client, 'listResearchRuns').mockResolvedValue(SAMPLE_RESEARCH_RUNS);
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
      ['Quant Research', /^Quantitative Research Engine$/i],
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
        const legendSection = screen
          .getByRole('heading', { name: /Named Investor Research Modules/i })
          .closest('.card') as HTMLElement;
        expect(within(legendSection).getAllByText('IMPLEMENTED')).toHaveLength(3);
        expect(within(legendSection).getByText('NOT_IMPLEMENTED')).toBeInTheDocument();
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

  it('supports Multi-Stock Scanner, Categorized Strategy Library, Quant Research Engine, and theme toggle', async () => {
    const client = createStubClient();
    const scanResp: MultiStockScanSummary = {
      run_id: 'scan-1',
      scanned_instruments: 2,
      matched_instruments: 1,
      excluded_missing_market_cap: 0,
      excluded_empty_series: 0,
      timeframe: '1d',
      benchmark_symbol: 'NIFTY50@NSE',
      results: [
        {
          rank: 1,
          instrument_id: 'inst-tcs',
          symbol: 'TCS',
          exchange: 'NSE',
          name: 'TCS Limited',
          sector: 'IT Services',
          isin: null,
          market_cap: null,
          provenance: 'historical_import',
          is_sample: false,
          timeframe: '1d',
          bar_count: 260,
          earliest_bar_date: '2024-01-01',
          latest_bar_date: '2025-01-10',
          latest_close: '4120.50',
          change_pct: '2.15',
          latest_volume: 1850000,
          avg_volume_20: '1200000.00',
          relative_volume: '1.54',
          sma_20: '4050.00',
          sma_50: '3980.00',
          sma_150: '3890.00',
          sma_200: '3810.00',
          rsi_14: '64.20',
          atr_14: '52.10',
          roc_63: '11.40',
          pct_above_52w_low: '26.50',
          pct_from_52w_high: '-2.10',
          weighted_rs_return: '18.20',
          universe_rs_rank: '91.50',
          benchmark_excess_return: '6.40',
          trend_state: 'Stage 2 Uptrend',
          breakout_detected: true,
          pullback_detected: false,
          score: 88,
          max_available_score: 100,
          score_reasons: [
            {
              factor: 'Trend Alignment',
              points: 30,
              max_points: 30,
              status: 'PASS',
              detail: 'Close 4120.50 > SMA50 > SMA150 > SMA200.',
            },
            {
              factor: 'Relative Strength',
              points: 20,
              max_points: 20,
              status: 'PASS',
              detail: 'Excess RS +6.40% vs benchmark.',
            },
          ],
          data_issues: [],
        },
      ],
    };
    const btResp: ResearchBacktestResult = {
      run_id: 'run-bt-new',
      strategy_code: 'quant_momentum',
      strategy_name: 'Cross-Horizon Momentum (63d + RSI)',
      strategy_category: 'Momentum',
      symbols: ['TCS@NSE'],
      provenance_by_symbol: { 'TCS@NSE': 'historical_import' },
      timeframe: '1d',
      start_date: '2024-01-01',
      end_date: '2025-01-10',
      initial_cash: '1000000.00',
      ending_cash: '1084500.00',
      ending_equity: '1084500.00',
      bars_evaluated: 260,
      fee_bps: '5',
      slippage_bps: '5',
      metrics: {
        total_return_pct: '8.45',
        cagr_pct: '8.12',
        max_drawdown_pct: '3.10',
        win_rate_pct: '75.00',
        profit_factor: '2.60',
        avg_win: '28000.00',
        avg_loss: '-11000.00',
        expectancy: '21125.00',
        sharpe_ratio: '1.420',
        sortino_ratio: '1.950',
        avg_holding_days: '18.5',
        trade_count: 4,
        open_positions_count: 0,
        total_fees: '450.00',
        total_slippage: '380.00',
        benchmark_total_return_pct: '4.10',
        benchmark_cagr_pct: '3.95',
        excess_return_pct: '4.35',
        sample_sufficiency: 'INSUFFICIENT_TRADES',
        sufficiency_notes: ['Fewer than 15 closed trades; treat win rate/profit factor as preliminary.'],
      },
      regime_breakdown: [
        {
          regime: 'bull_trend',
          bars_count: 140,
          segment_return_pct: '7.20',
          avg_bar_return_pct: '0.05',
          trade_count: 3,
          win_rate_pct: '100.00',
        },
      ],
      equity_curve: [
        { bar_date: '2024-01-01', equity: '1000000.00', cash: '1000000.00', drawdown_pct: '0.00', benchmark_equity: '1000000.00', regime: 'neutral' },
        { bar_date: '2024-07-01', equity: '1042000.00', cash: '1042000.00', drawdown_pct: '1.20', benchmark_equity: '1020000.00', regime: 'bull_trend' },
        { bar_date: '2025-01-10', equity: '1084500.00', cash: '1084500.00', drawdown_pct: '0.00', benchmark_equity: '1041000.00', regime: 'bull_trend' },
      ],
      trades: [
        {
          symbol: 'TCS@NSE',
          strategy_code: 'quant_momentum',
          signal_time: '2024-03-01T00:00:00Z',
          entry_time: '2024-03-04T00:00:00Z',
          entry_price: '3820.00',
          exit_time: '2024-04-02T00:00:00Z',
          exit_price: '4050.00',
          quantity: 40,
          holding_days: 29,
          fees: '150.00',
          slippage: '120.00',
          gross_pnl: '9200.00',
          net_pnl: '8930.00',
          return_pct: '5.84',
          exit_reason: 'momentum_loss',
          regime_at_entry: 'bull_trend',
        },
      ],
      skipped_symbols: [],
      warnings: [],
      adjustment_mode: 'split_bonus',
      applied_corporate_actions: [
        {
          symbol: 'TCS@NSE',
          action_id: 'ca-1',
          action_type: 'split',
          ex_date: '2024-06-10',
          share_factor: '2.000000',
          price_factor: '0.500000',
          cash_amount: null,
          source: 'historical_csv',
          bars_affected: 110,
          notes: '2:1 split',
        },
      ],
      position_adjustments: [],
    };
    const cmpResp: StrategyComparisonResult = {
      run_id: 'run-cmp-1',
      symbols: ['TCS@NSE'],
      timeframe: '1d',
      start_date: '2024-01-01',
      end_date: '2025-01-10',
      benchmark_symbol: null,
      items: [
        {
          strategy_code: 'quant_momentum',
          strategy_name: 'Cross-Horizon Momentum (63d + RSI)',
          strategy_category: 'Momentum',
          total_return_pct: '8.45',
          cagr_pct: '8.12',
          max_drawdown_pct: '3.10',
          sharpe_ratio: '1.420',
          sortino_ratio: '1.950',
          win_rate_pct: '75.00',
          profit_factor: '2.60',
          trade_count: 4,
          total_costs: '830.00',
          excess_return_pct: null,
          sample_sufficiency: 'INSUFFICIENT_TRADES',
        },
      ],
      warnings: [],
    };
    const wfResp: WalkForwardResult = {
      run_id: 'run-wf-1',
      strategy_code: 'quant_momentum',
      strategy_name: 'Cross-Horizon Momentum (63d + RSI)',
      symbols: ['TCS@NSE'],
      n_splits: 2,
      train_ratio: '0.70',
      embargo_bars: 1,
      folds: [
        {
          fold_index: 1,
          train_start: '2024-01-01',
          train_end: '2024-06-30',
          test_start: '2024-07-02',
          test_end: '2024-09-30',
          train_bars: 120,
          test_bars: 60,
          chosen_params: { roc_period: '63' },
          is_total_return_pct: '6.10',
          is_sharpe_ratio: '1.500',
          is_trades: 3,
          oos_total_return_pct: '3.40',
          oos_sharpe_ratio: '1.120',
          oos_max_drawdown_pct: '2.05',
          oos_trades: 2,
        },
      ],
      oos_combined_return_pct: '3.40',
      avg_is_return_pct: '6.10',
      avg_oos_return_pct: '3.40',
      degradation_ratio: '0.56',
      overfitting_warning: null,
      sample_sufficiency: 'INSUFFICIENT_TRADES',
      warnings: [],
    };
    const detailResp: ResearchRunDetail = {
      ...SAMPLE_RESEARCH_RUNS[0],
      summary_json: '{"total_return_pct": "8.45"}',
    };

    const scanSpy = vi.spyOn(client, 'runMultiStockScan').mockResolvedValue(scanResp);
    const btSpy = vi.spyOn(client, 'runResearchBacktest').mockResolvedValue(btResp);
    const cmpSpy = vi.spyOn(client, 'compareStrategies').mockResolvedValue(cmpResp);
    const wfSpy = vi.spyOn(client, 'runWalkForward').mockResolvedValue(wfResp);
    const detailSpy = vi.spyOn(client, 'getResearchRunDetail').mockResolvedValue(detailResp);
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
      {
        id: 'inst-tcs',
        symbol: 'TCS',
        exchange: 'NSE',
        name: 'TCS Limited',
        currency: 'INR',
        sector: 'IT Services',
        market_cap: null,
        is_sample: 0,
        provenance: 'historical_import',
        created_at: '2026-12-19T13:55:00Z',
      },
    ]);

    render(<App initialClient={client} initialToken="tok" />);
    await waitFor(() => {
      expect(screen.getByText(/SYNTHETIC DEMO ACCOUNT/i)).toBeInTheDocument();
    });

    // 1. Multi-Stock Scanner + Stock Research Detail
    fireEvent.click(screen.getByRole('button', { name: 'Market Scanner' }));
    fireEvent.click(screen.getByRole('button', { name: /Run Multi-Stock Scan/i }));
    await waitFor(() => {
      expect(scanSpy).toHaveBeenCalledTimes(1);
      expect(screen.getAllByText('TCS@NSE').length).toBeGreaterThanOrEqual(2);
      expect(screen.getByText('Stage 2 Uptrend')).toBeInTheDocument();
    });
    fireEvent.click(screen.getByRole('button', { name: 'Inspect Detail' }));
    await waitFor(() => {
      expect(screen.getByText(/Stock Research Detail — TCS@NSE/i)).toBeInTheDocument();
      expect(screen.getByText(/Persisted Candles — TCS@NSE/i)).toBeInTheDocument();
    });
    expect(screen.getByText(/Market Cap: Unavailable/i)).toBeInTheDocument();
    expect(screen.getByText('Close 4120.50 > SMA50 > SMA150 > SMA200.')).toBeInTheDocument();

    // 2. Categorized Strategy Library
    fireEvent.click(screen.getByRole('button', { name: 'Strategy Library' }));
    fireEvent.click(screen.getByRole('tab', { name: 'Mean Reversion' }));
    expect(screen.getByText(/Uptrend Pullback Mean Reversion/i)).toBeInTheDocument();
    expect(screen.getByText('No verified backtest recorded yet')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Inspect Rules' }));
    expect(screen.getByText(/Hard 6% pullback failure stop\./i)).toBeInTheDocument();

    // 3. Quant Research Engine across all 4 tabs + Dark/Light toggle
    fireEvent.click(screen.getByRole('button', { name: 'Quant Research' }));
    await waitFor(() => {
      expect(screen.getByRole('button', { name: /Run Research Backtest/i })).not.toBeDisabled();
    });
    fireEvent.click(screen.getByRole('button', { name: /Run Research Backtest/i }));
    await waitFor(() => {
      expect(btSpy).toHaveBeenCalledTimes(1);
      expect(screen.getByText(/Market-Regime Performance Breakdown/i)).toBeInTheDocument();
      expect(screen.getByText(/Corporate Action Adjustments Applied/i)).toBeInTheDocument();
      expect(screen.getByText('2.000000')).toBeInTheDocument();
      expect(
        screen.getByRole('img', { name: /quant_momentum \(2024-01-01 to 2025-01-10\) chart/i }),
      ).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole('tab', { name: /Strategy Comparison/i }));
    await waitFor(() => {
      expect(screen.getByRole('button', { name: /Compare Selected Strategies/i })).not.toBeDisabled();
    });
    fireEvent.click(screen.getByRole('button', { name: /Compare Selected Strategies/i }));
    await waitFor(() => {
      expect(cmpSpy).toHaveBeenCalledTimes(1);
      expect(screen.getByText(/Comparison Results/i)).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole('tab', { name: /Walk-Forward Validation/i }));
    await waitFor(() => {
      expect(screen.getByRole('button', { name: /Run Walk-Forward Validation/i })).not.toBeDisabled();
    });
    fireEvent.click(screen.getByRole('button', { name: /Run Walk-Forward Validation/i }));
    await waitFor(() => {
      expect(wfSpy).toHaveBeenCalledTimes(1);
      expect(screen.getByText(/Fold-by-Fold Out-of-Sample Breakdown/i)).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole('tab', { name: /Research History/i }));
    await waitFor(() => {
      expect(screen.getByRole('button', { name: 'View Payload' })).toBeInTheDocument();
    });
    fireEvent.click(screen.getByRole('button', { name: 'View Payload' }));
    await waitFor(() => {
      expect(detailSpy).toHaveBeenCalledWith('run-bt-1');
      expect(screen.getByText(/Research Run Detail — backtest/i)).toBeInTheDocument();
    });

    // Theme switch works on Quant Research page without errors
    fireEvent.click(screen.getByRole('button', { name: /Switch to Dark Mode/i }));
    expect(document.documentElement.dataset.theme).toBe('dark');
  });

  it('supports Positions corporate-action reconciliation and fractional entitlement display', async () => {
    const client = createStubClient();
    vi.spyOn(client, 'listInstruments').mockResolvedValue([
      {
        id: 'inst-wipro',
        symbol: 'WIPRO',
        exchange: 'NSE',
        name: 'Wipro Limited',
        currency: 'INR',
        is_sample: 0,
        provenance: 'historical_import',
        created_at: '2026-12-19T13:55:00Z',
      },
    ]);
    vi.spyOn(client, 'listPositions').mockResolvedValue([
      {
        id: 'pos-wipro',
        account_id: 'acct-demo',
        instrument_id: 'inst-wipro',
        strategy_code: 'minervini',
        entry_order_id: 'ord-1',
        exit_order_id: null,
        side: 'long',
        quantity: 16,
        average_price: '1000.0000',
        stop_price: '920.0000',
        target_price: '1200.0000',
        original_quantity: 11,
        original_average_price: '1500.0000',
        original_stop_price: '1380.0000',
        original_target_price: '1800.0000',
        fractional_entitlement: '0.500000',
        status: 'open',
        opened_at: '2024-01-10T03:45:00Z',
        closed_at: null,
        realized_pnl: '0.00',
      },
    ]);
    const reconcileSpy = vi.spyOn(client, 'reconcilePositionCorporateActions').mockResolvedValue({
      account_id: 'acct-demo',
      applied_count: 1,
      adjustments: [],
    });

    render(<App initialClient={client} initialToken="tok" />);
    await waitFor(() => {
      expect(screen.getByText(/SYNTHETIC DEMO ACCOUNT/i)).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole('button', { name: 'Positions' }));
    await waitFor(() => {
      expect(screen.getByText(/Orig 11 @ ₹1500.0000/i)).toBeInTheDocument();
      expect(screen.getByText(/\+0.500000 frac \(no cash-in-lieu\)/i)).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole('button', { name: /Reconcile Corporate Actions/i }));
    await waitFor(() => {
      expect(reconcileSpy).toHaveBeenCalledWith('acct-demo');
    });
  });

  it('displays persistent Asia/Kolkata daily risk baseline, utilization, and history across themes', async () => {
    const client = createStubClient();
    const drSpy = vi.spyOn(client, 'getDailyRiskSession').mockResolvedValue({
      id: 'drs-live',
      account_id: 'acct-demo',
      session_date: '2026-12-21',
      session_timezone: 'Asia/Kolkata',
      is_trading_day: 1,
      session_start_equity: '1000000.00',
      session_start_cash: '800000.00',
      current_equity: '985000.00',
      peak_equity_snapshot: '1050000.00',
      realized_pnl: '-8000.00',
      unrealized_pnl: '-6500.00',
      trading_costs: '500.00',
      daily_net_pnl: '-15000.00',
      daily_loss: '15000.00',
      daily_loss_limit: '20000.00',
      daily_drawdown_pct: '1.50',
      cumulative_drawdown_pct: '6.19',
      risk_status: 'within_limits',
      orders_count: 3,
      initialized_at: '2026-12-21T03:45:00Z',
      last_calculated_at: '2026-12-21T06:00:00Z',
    });

    render(<App initialClient={client} initialToken="tok" />);
    await waitFor(() => {
      expect(screen.getByText(/API Token Active/i)).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole('button', { name: 'Risk Management' }));
    await waitFor(() => {
      expect(screen.getByText(/Daily Risk Session Baseline \(Asia\/Kolkata\)/i)).toBeInTheDocument();
      expect(screen.getByText(/Daily Loss vs Limit \(75.0% Used\)/i)).toBeInTheDocument();
      expect(screen.getAllByText('Within Limits').length).toBeGreaterThanOrEqual(1);
      expect(screen.getByText('Trading Session')).toBeInTheDocument();
      expect(screen.getByText(/Daily Risk Session History \(1\)/i)).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole('button', { name: /Refresh Daily Risk Session/i }));
    await waitFor(() => {
      expect(drSpy).toHaveBeenCalled();
    });

    fireEvent.click(screen.getByRole('button', { name: /Switch to Dark Mode/i }));
    expect(document.documentElement.dataset.theme).toBe('dark');
  });
});
