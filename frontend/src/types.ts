export type PageId =
  | 'dashboard'
  | 'portfolio'
  | 'positions'
  | 'orders'
  | 'trades'
  | 'strategies'
  | 'scanner'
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
  created_at: string;
}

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
