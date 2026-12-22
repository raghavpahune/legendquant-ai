export type PageId =
  | 'dashboard'
  | 'portfolio'
  | 'positions'
  | 'orders'
  | 'trades'
  | 'strategies'
  | 'scanner'
  | 'data-manager'
  | 'research'
  | 'risk'
  | 'paper'
  | 'backtesting'
  | 'settings';

export interface HealthResponse {
  status: string;
  live_trading_enabled: boolean;
}

export interface HealthDetailsResponse extends HealthResponse {
  database_dialect: string;
  auth_configured: boolean;
  rate_limit_per_minute: number;
}

export interface Account {
  id: string;
  name: string;
  account_type: 'synthetic_demo' | 'user_paper' | string;
  currency: string;
  initial_cash: string;
  cash: string;
  peak_equity: string;
  is_paper: number;
  created_at: string;
  updated_at: string;
}

export interface RiskLimit {
  id: string;
  account_id: string;
  risk_fraction: string;
  stop_fraction: string;
  max_daily_loss_fraction: string;
  max_drawdown_fraction: string;
  max_open_positions: number;
  max_orders_per_run: number;
  kill_switch: number;
  updated_at: string;
}

export interface AccountWithLimits {
  account: Account;
  risk_limits: RiskLimit;
}

export interface Instrument {
  id: string;
  symbol: string;
  exchange: string;
  name: string;
  currency: string;
  is_sample: number;
  provenance: string;
  sector?: string | null;
  isin?: string | null;
  lot_size?: number;
  market_cap?: string | null;
  created_at: string;
}

export interface ProviderCapability {
  name: string;
  display_name: string;
  exchanges: string[];
  supports_daily: boolean;
  supports_intraday: boolean;
  supported_timeframes: string[];
  supports_corporate_actions: boolean;
  pricing_summary: string;
  rate_limit_summary: string;
  historical_coverage_summary: string;
  requires_credentials: boolean;
  license_notes: string;
}

export interface ProviderStatusItem {
  provider: string;
  configured: boolean;
  healthy: boolean;
  status: 'healthy' | 'unconfigured' | 'degraded' | 'unreachable' | string;
  latency_ms: number | null;
  message: string;
  checked_at: string;
  capabilities: ProviderCapability;
  last_status: string | null;
  last_success_at: string | null;
  last_error_at: string | null;
  last_error_message: string | null;
  recent_success_count: number;
  recent_failure_count: number;
}

export interface InstrumentMappingItem {
  id: string;
  instrument_id: string;
  provider: string;
  exchange: string;
  provider_symbol: string;
  provider_token: string | null;
  created_at: string;
  updated_at: string;
}

export interface CorporateActionItem {
  id: string;
  instrument_id: string;
  action_type: string;
  ex_date: string;
  ratio_numerator: string | null;
  ratio_denominator: string | null;
  cash_amount: string | null;
  source: string;
  notes: string;
  created_at: string;
}

export interface HistoricalIngestPayload {
  provider: 'historical_csv' | 'kite_connect' | 'upstox' | 'angel_one' | 'mock';
  symbol: string;
  exchange?: string | null;
  timeframe?: string;
  start_date?: string | null;
  end_date?: string | null;
  provider_symbol?: string | null;
  provider_token?: string | null;
  csv_path?: string | null;
  corporate_actions_path?: string | null;
  isin?: string | null;
  sector?: string | null;
  allow_missing_sessions?: boolean;
  prevent_duplicate_range?: boolean;
}

export interface HistoricalIngestResult {
  provider: string;
  provenance: string;
  status: string;
  instrument: Instrument;
  mapping: InstrumentMappingItem | null;
  candles_fetched: number;
  candles_inserted: number;
  candles_skipped_duplicate: number;
  total_candles: number;
  corporate_actions_inserted: number;
  missing_sessions: string[];
  warnings: string[];
  log_id: string;
}

export interface IngestionLogItem {
  id: string;
  provider: string;
  instrument_id: string | null;
  symbol: string;
  exchange: string;
  timeframe: string;
  provenance: string;
  status: 'success' | 'partial' | 'rejected' | 'failed' | string;
  bars_fetched: number;
  bars_inserted: number;
  bars_skipped_duplicate: number;
  missing_sessions_count: number;
  invalid_bars_count: number;
  error_message: string;
  created_at: string;
}

export interface InstrumentCoverageItem {
  instrument_id: string;
  symbol: string;
  exchange: string;
  name: string;
  provenance: string;
  is_sample: boolean;
  sector: string | null;
  isin: string | null;
  timeframe: string;
  candle_count: number;
  earliest_bar_time: string | null;
  latest_bar_time: string | null;
  sources: string[];
  mapped_providers: string[];
  missing_sessions_count: number;
  missing_sessions: string[];
  duplicate_records_count: number;
  invalid_ohlcv_count: number;
  corporate_actions_count: number;
  earliest_action_date: string | null;
  latest_action_date: string | null;
  last_ingested_at: string | null;
  last_ingestion_status: string | null;
  calendar_version_seq?: number | null;
  calendar_version_tag?: string | null;
  calendar_mode?: string;
  is_active_calendar?: boolean | null;
}

export type AdjustmentMode = 'unadjusted' | 'split_bonus' | 'split_bonus_dividend';

export interface Candle {
  id: string;
  instrument_id: string;
  timeframe: string;
  bar_time: string;
  open: string;
  high: string;
  low: string;
  close: string;
  volume: number;
  source: string;
  quality_status: string;
  is_adjusted?: boolean;
  adjustment_mode?: AdjustmentMode | string;
}

export interface SampleIngestResponse {
  instrument: Instrument;
  candles_ingested: number;
  total_candles: number;
}

export interface InstrumentScanItem {
  instrument_id: string;
  symbol: string;
  exchange: string;
  provenance: string;
  is_sample: boolean;
  timeframe: string;
  bar_count: number;
  latest_bar_time: string | null;
  latest_close: string | null;
  sma_value: string | null;
  latest_volume: number | null;
  avg_volume: string | null;
  bullish_signal: boolean;
  exit_signal: boolean;
  data_issues: string[];
  calendar_version_seq?: number | null;
  calendar_version_tag?: string | null;
  calendar_mode?: string;
  is_active_calendar?: boolean | null;
}

export interface StrategyDefinition {
  id: string;
  code: string;
  name: string;
  category: string;
  origin: string;
  status: string;
  summary: string;
  created_at: string;
}

export interface LegendStatus {
  code: string;
  status: string;
}

export interface SignalItem {
  id: string;
  strategy_id: string;
  instrument_id: string;
  timeframe: string;
  bar_time: string;
  direction: string;
  explanation: string;
  probability: string | null;
  created_at: string;
}

export interface RiskDecision {
  id: string;
  account_id: string;
  signal_id: string | null;
  verdict: string;
  reason: string;
  quantity: number;
  potential_loss: string;
  created_at: string;
}

export interface RiskEvaluation {
  decision: RiskDecision;
  approved: boolean;
  reference_price: string;
  stop_price: string;
  risk_budget: string;
}

export interface DailyRiskSession {
  id: string;
  account_id: string;
  session_date: string;
  session_timezone: string;
  is_trading_day: number;
  session_start_equity: string;
  session_start_cash: string;
  current_equity: string;
  peak_equity_snapshot: string;
  realized_pnl: string;
  unrealized_pnl: string;
  trading_costs: string;
  daily_net_pnl: string;
  daily_loss: string;
  daily_loss_limit: string;
  daily_drawdown_pct: string;
  cumulative_drawdown_pct: string;
  risk_status:
    | 'within_limits'
    | 'daily_loss_breached'
    | 'max_drawdown_breached'
    | 'kill_switch_engaged'
    | string;
  orders_count: number;
  initialized_at: string;
  last_calculated_at: string;
}

export interface OrderItem {
  id: string;
  account_id: string;
  instrument_id: string;
  signal_id: string | null;
  risk_decision_id: string | null;
  strategy_code: string;
  timeframe: string;
  signal_time: string | null;
  side: string;
  order_type: string;
  requested_quantity: number;
  filled_quantity: number;
  limit_price: string | null;
  stop_price: string | null;
  status: string;
  reason: string;
  idempotency_key: string | null;
  submitted_at: string;
}

export interface ExecutionItem {
  id: string;
  order_id: string;
  quantity: number;
  price: string;
  fees: string;
  slippage: string;
  filled_at: string;
}

export interface OrderWithExecutions {
  order: OrderItem;
  executions: ExecutionItem[];
}

export interface PositionCorporateActionItem {
  id: string;
  account_id: string;
  position_id: string;
  corporate_action_id: string;
  action_type: string;
  ex_date: string;
  share_factor: string;
  fractional_delta: string;
  before_quantity: number;
  after_quantity: number;
  before_average_price: string;
  after_average_price: string;
  before_stop_price: string;
  after_stop_price: string;
  before_target_price: string | null;
  after_target_price: string | null;
  before_fractional_entitlement: string;
  after_fractional_entitlement: string;
  notes: string;
  applied_at: string;
}

export interface PositionReconcileResponse {
  account_id: string;
  applied_count: number;
  adjustments: PositionCorporateActionItem[];
}

export interface PositionItem {
  id: string;
  account_id: string;
  instrument_id: string;
  strategy_code: string;
  entry_order_id: string | null;
  exit_order_id: string | null;
  side: string;
  quantity: number;
  average_price: string;
  stop_price: string;
  target_price: string | null;
  original_quantity?: number | null;
  original_average_price?: string | null;
  original_stop_price?: string | null;
  original_target_price?: string | null;
  fractional_entitlement?: string;
  status: string;
  opened_at: string;
  closed_at: string | null;
  realized_pnl: string;
}

export interface PortfolioSummary {
  account_id: string;
  account_name: string;
  account_type: string;
  initial_cash: string;
  cash: string;
  peak_equity: string;
  open_positions_count: number;
  unrealized_pnl: string;
  realized_pnl: string;
  total_equity: string;
  live_trading_enabled: boolean;
}

export interface JournalEntry {
  id: string;
  account_id: string;
  position_id: string;
  entry_order_id: string | null;
  exit_order_id: string | null;
  strategy_code: string;
  symbol: string;
  exchange: string;
  signal_time: string;
  entry_time: string;
  entry_price: string;
  exit_time: string;
  exit_price: string;
  quantity: number;
  stop_price: string;
  fees: string;
  slippage: string;
  gross_pnl: string;
  net_pnl: string;
  exit_reason: string;
  explanation: string;
  fee_schedule: string;
  model_version: string | null;
  data_source: string;
  created_at: string;
}

export interface AuditLogItem {
  id: string;
  account_id: string | null;
  actor: string;
  action: string;
  detail: string;
  created_at: string;
}

export interface SimTrade {
  signal_time: string;
  entry_time: string;
  entry_price: string;
  exit_time: string;
  exit_price: string;
  quantity: number;
  stop_price: string;
  fees: string;
  slippage: string;
  gross_pnl: string;
  net_pnl: string;
  exit_reason: string;
  explanation: string;
  fee_schedule: string;
}

export interface SimOrder {
  side: string;
  order_type: string;
  requested_quantity: number;
  filled_quantity: number;
  status: string;
  reason: string;
  limit_price: string | null;
  stop_price: string | null;
  signal_time: string;
  fill_price: string | null;
  fill_time: string | null;
  fees: string;
  slippage: string;
}

export interface SimRiskEvent {
  signal_time: string;
  verdict: string;
  reason: string;
  quantity: number;
  potential_loss: string;
}

export interface BacktestRunResult {
  strategy_code: string;
  source_label: string;
  bars_evaluated: number;
  ending_cash: string;
  available_cash: string;
  total_equity: string;
  peak_equity: string;
  realized_pnl: string;
  unrealized_pnl: string;
  open_quantity: number;
  open_position_count: number;
  entry_order_count: number;
  exit_order_count: number;
  rejected_order_count: number;
  expired_order_count: number;
  partial_order_count: number;
  total_fees: string;
  total_slippage: string;
  data_issues: string[];
  adjustment_mode?: AdjustmentMode | string;
  warnings?: string[];
  trades: SimTrade[];
  orders: SimOrder[];
  risk_events: SimRiskEvent[];
}

export interface PaperRunSummary {
  account_id: string;
  account_name: string;
  candles_ingested: number;
  signals_created: number;
  risk_decisions_created: number;
  orders_created: number;
  executions_created: number;
  journal_entries_created: number;
  skipped_duplicate_signals: number;
  ending_cash: string;
  peak_equity: string;
  realized_pnl: string;
  open_positions: number;
}

export interface ResearchStrategyItem {
  code: string;
  name: string;
  version: string;
  research_category: string;
  origin: string;
  classification: string;
  status: string;
  required_bars: number;
  required_indicators: string[];
  published_methodology: string;
  algorithmic_interpretation: string;
  required_data: string[];
  configurable_parameters: Record<string, Record<string, string>>;
  entry_conditions_summary: string;
  exit_conditions_summary: string;
  risk_rules_summary: string;
  stop_loss_logic: string;
  risk_profile: string;
  known_limitations: string[];
  live_trading_enabled: boolean;
  latest_run_id: string | null;
  latest_total_return_pct: string | null;
  latest_sharpe_ratio: string | null;
  latest_max_drawdown_pct: string | null;
  latest_trade_count: number | null;
  latest_sample_sufficiency: string | null;
  latest_evaluated_at: string | null;
}

export interface MultiStockScanPayload {
  timeframe?: string;
  exchanges?: string[];
  sectors?: string[];
  provenance_mode?: 'real_only' | 'all' | 'historical_import' | 'broker_feed' | 'synthetic_sample';
  include_sample?: boolean;
  benchmark_instrument_id?: string | null;
  min_price?: string | null;
  max_price?: string | null;
  min_volume?: number | null;
  min_market_cap?: string | null;
  max_market_cap?: string | null;
  min_rsi?: string | null;
  max_rsi?: string | null;
  trend_condition?: 'any' | 'uptrend' | 'downtrend' | 'consolidating' | 'stage2';
  setup_type?: 'any' | 'breakout' | 'pullback';
  min_score?: number;
  sort_by?: 'score' | 'rs_return' | 'relative_volume' | 'change_pct' | 'close';
  adjustment_mode?: AdjustmentMode;
  save_history?: boolean;
  calendar_version_seq?: number | null;
}

export interface ScoreComponent {
  factor: string;
  points: number;
  max_points: number;
  status: string;
  detail: string;
}

export interface MultiStockScanItem {
  rank: number;
  instrument_id: string;
  symbol: string;
  exchange: string;
  name: string;
  sector: string | null;
  isin: string | null;
  market_cap: string | null;
  provenance: string;
  is_sample: boolean;
  timeframe: string;
  bar_count: number;
  earliest_bar_date: string | null;
  latest_bar_date: string | null;
  latest_close: string | null;
  change_pct: string | null;
  latest_volume: number | null;
  avg_volume_20: string | null;
  relative_volume: string | null;
  sma_20: string | null;
  sma_50: string | null;
  sma_150: string | null;
  sma_200: string | null;
  rsi_14: string | null;
  atr_14: string | null;
  roc_63: string | null;
  pct_above_52w_low: string | null;
  pct_from_52w_high: string | null;
  weighted_rs_return: string | null;
  universe_rs_rank: string | null;
  benchmark_excess_return: string | null;
  trend_state: string;
  breakout_detected: boolean;
  pullback_detected: boolean;
  score: number;
  max_available_score: number;
  score_reasons: ScoreComponent[];
  data_issues: string[];
  adjustment_mode?: AdjustmentMode | string;
  adjusted_action_count?: number;
}

export interface MultiStockScanSummary {
  run_id: string | null;
  scanned_instruments: number;
  matched_instruments: number;
  excluded_missing_market_cap: number;
  excluded_empty_series: number;
  timeframe: string;
  benchmark_symbol: string | null;
  results: MultiStockScanItem[];
  adjustment_mode?: AdjustmentMode | string;
  warnings?: string[];
  calendar_version_seq?: number | null;
  calendar_version_tag?: string | null;
  calendar_mode?: string;
  is_active_calendar?: boolean | null;
}

export interface EquityPoint {
  bar_date: string;
  equity: string;
  cash: string;
  drawdown_pct: string;
  benchmark_equity: string | null;
  regime: string;
}

export interface RegimeStats {
  regime: string;
  bars_count: number;
  segment_return_pct: string;
  avg_bar_return_pct: string;
  trade_count: number;
  win_rate_pct: string | null;
}

export interface PerformanceMetrics {
  total_return_pct: string;
  cagr_pct: string | null;
  max_drawdown_pct: string;
  win_rate_pct: string | null;
  profit_factor: string | null;
  avg_win: string | null;
  avg_loss: string | null;
  expectancy: string | null;
  sharpe_ratio: string | null;
  sortino_ratio: string | null;
  avg_holding_days: string | null;
  trade_count: number;
  open_positions_count: number;
  total_fees: string;
  total_slippage: string;
  benchmark_total_return_pct: string | null;
  benchmark_cagr_pct: string | null;
  excess_return_pct: string | null;
  sample_sufficiency: string;
  sufficiency_notes: string[];
}

export interface ResearchTrade {
  symbol: string;
  strategy_code: string;
  signal_time: string;
  entry_time: string;
  entry_price: string;
  exit_time: string;
  exit_price: string;
  quantity: number;
  holding_days: number;
  fees: string;
  slippage: string;
  gross_pnl: string;
  net_pnl: string;
  return_pct: string;
  exit_reason: string;
  regime_at_entry: string;
}

export interface ResearchBacktestPayload {
  strategy_code: string;
  instrument_ids?: string[];
  benchmark_instrument_id?: string | null;
  timeframe?: string;
  include_sample?: boolean;
  start_date?: string | null;
  end_date?: string | null;
  initial_cash?: string;
  fee_bps?: string;
  slippage_bps?: string;
  volume_participation?: string;
  max_positions?: number;
  adjustment_mode?: AdjustmentMode;
  calendar_version_seq?: number | null;
}

export interface ResearchAppliedAction {
  symbol: string;
  action_id: string;
  action_type: string;
  ex_date: string;
  share_factor: string;
  price_factor: string;
  cash_amount: string | null;
  source: string;
  bars_affected: number;
  notes: string;
}

export interface PositionContinuityEvent {
  symbol: string;
  ex_date: string;
  action_type: string;
  before_quantity: number;
  after_quantity: number;
  fractional_entitlement: string;
  before_average_price: string;
  after_average_price: string;
  before_stop_price: string;
  after_stop_price: string;
  before_target_price: string | null;
  after_target_price: string | null;
  notes: string;
}

export interface ResearchBacktestResult {
  run_id: string;
  strategy_code: string;
  strategy_name: string;
  strategy_category: string;
  symbols: string[];
  provenance_by_symbol: Record<string, string>;
  timeframe: string;
  start_date: string;
  end_date: string;
  initial_cash: string;
  ending_cash: string;
  ending_equity: string;
  bars_evaluated: number;
  fee_bps: string;
  slippage_bps: string;
  metrics: PerformanceMetrics;
  regime_breakdown: RegimeStats[];
  equity_curve: EquityPoint[];
  trades: ResearchTrade[];
  skipped_symbols: string[];
  warnings: string[];
  adjustment_mode?: AdjustmentMode | string;
  applied_corporate_actions?: ResearchAppliedAction[];
  position_adjustments?: PositionContinuityEvent[];
  calendar_version_seq?: number | null;
  calendar_version_tag?: string | null;
  calendar_mode?: string;
  is_active_calendar?: boolean | null;
}

export interface WalkForwardPayload {
  strategy_code: string;
  instrument_ids?: string[];
  benchmark_instrument_id?: string | null;
  timeframe?: string;
  include_sample?: boolean;
  n_splits?: number;
  train_ratio?: string;
  embargo_bars?: number;
  initial_cash?: string;
  fee_bps?: string;
  slippage_bps?: string;
  volume_participation?: string;
  max_positions?: number;
  adjustment_mode?: AdjustmentMode;
  calendar_version_seq?: number | null;
}

export interface WalkForwardFold {
  fold_index: number;
  train_start: string;
  train_end: string;
  test_start: string;
  test_end: string;
  train_bars: number;
  test_bars: number;
  chosen_params: Record<string, string>;
  is_total_return_pct: string;
  is_sharpe_ratio: string | null;
  is_trades: number;
  oos_total_return_pct: string;
  oos_sharpe_ratio: string | null;
  oos_max_drawdown_pct: string;
  oos_trades: number;
}

export interface WalkForwardResult {
  run_id: string;
  strategy_code: string;
  strategy_name: string;
  symbols: string[];
  n_splits: number;
  train_ratio: string;
  embargo_bars: number;
  folds: WalkForwardFold[];
  oos_combined_return_pct: string;
  avg_is_return_pct: string;
  avg_oos_return_pct: string;
  degradation_ratio: string | null;
  overfitting_warning: string | null;
  sample_sufficiency: string;
  warnings: string[];
  adjustment_mode?: AdjustmentMode | string;
  calendar_version_seq?: number | null;
  calendar_version_tag?: string | null;
  calendar_mode?: string;
  is_active_calendar?: boolean | null;
}

export interface StrategyComparisonPayload {
  strategy_codes: string[];
  instrument_ids?: string[];
  benchmark_instrument_id?: string | null;
  timeframe?: string;
  include_sample?: boolean;
  start_date?: string | null;
  end_date?: string | null;
  initial_cash?: string;
  fee_bps?: string;
  slippage_bps?: string;
  volume_participation?: string;
  max_positions?: number;
  adjustment_mode?: AdjustmentMode;
  calendar_version_seq?: number | null;
}

export interface StrategyComparisonItem {
  strategy_code: string;
  strategy_name: string;
  strategy_category: string;
  total_return_pct: string;
  cagr_pct: string | null;
  max_drawdown_pct: string;
  sharpe_ratio: string | null;
  sortino_ratio: string | null;
  win_rate_pct: string | null;
  profit_factor: string | null;
  trade_count: number;
  total_costs: string;
  excess_return_pct: string | null;
  sample_sufficiency: string;
}

export interface StrategyComparisonResult {
  run_id: string;
  symbols: string[];
  timeframe: string;
  start_date: string;
  end_date: string;
  benchmark_symbol: string | null;
  items: StrategyComparisonItem[];
  warnings: string[];
  adjustment_mode?: AdjustmentMode | string;
  calendar_version_seq?: number | null;
  calendar_version_tag?: string | null;
  calendar_mode?: string;
  is_active_calendar?: boolean | null;
}

export interface ResearchRunSummary {
  id: string;
  run_type: string;
  strategy_code: string;
  strategy_category: string;
  universe_mode: string;
  symbols_json: string;
  benchmark_symbol: string | null;
  timeframe: string;
  start_date: string | null;
  end_date: string | null;
  initial_cash: string;
  fee_bps: string;
  slippage_bps: string;
  parameters_json: string;
  status: string;
  sample_sufficiency: string;
  total_return_pct: string | null;
  cagr_pct: string | null;
  max_drawdown_pct: string | null;
  sharpe_ratio: string | null;
  sortino_ratio: string | null;
  win_rate_pct: string | null;
  profit_factor: string | null;
  trade_count: number;
  calendar_version_seq?: number | null;
  calendar_version_tag?: string | null;
  calendar_mode?: string;
  is_active_calendar?: boolean | null;
  created_at: string;
}

export interface ResearchRunDetail extends ResearchRunSummary {
  summary_json: string;
}
