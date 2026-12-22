"""Pydantic v2 request and response schemas for the Paper-Trading API."""

from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


def _ensure_finite_decimal(value: Decimal) -> Decimal:
    if not value.is_finite():
        raise ValueError("Decimal value must be finite")
    return value


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class OrmResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# --- Health ---
class HealthResponse(BaseModel):
    status: str
    live_trading_enabled: bool


class HealthDetailsResponse(HealthResponse):
    database_dialect: str
    auth_configured: bool
    rate_limit_per_minute: int


# --- Accounts ---
class AccountCreateRequest(StrictModel):
    name: str = Field(min_length=1, max_length=100)
    initial_cash: Decimal = Field(gt=Decimal("0"))
    currency: str = Field(default="INR", min_length=1, max_length=8)
    is_paper: int = Field(default=1)

    @field_validator("initial_cash")
    @classmethod
    def _finite_cash(cls, v: Decimal) -> Decimal:
        return _ensure_finite_decimal(v)


class DemoSeedRequest(StrictModel):
    initial_cash: Decimal = Field(default=Decimal("1000000.00"), gt=Decimal("0"))


class AccountResetRequest(StrictModel):
    confirm_reset: bool = False
    initial_cash: Decimal | None = Field(default=None, gt=Decimal("0"))


class RiskLimitResponse(OrmResponse):
    id: str
    account_id: str
    risk_fraction: Decimal
    stop_fraction: Decimal
    max_daily_loss_fraction: Decimal
    max_drawdown_fraction: Decimal
    max_open_positions: int
    max_orders_per_run: int
    kill_switch: int
    updated_at: datetime


class AccountResponse(OrmResponse):
    id: str
    name: str
    account_type: str
    currency: str
    initial_cash: Decimal
    cash: Decimal
    peak_equity: Decimal
    is_paper: int
    created_at: datetime
    updated_at: datetime


class AccountWithLimitsResponse(BaseModel):
    account: AccountResponse
    risk_limits: RiskLimitResponse


# --- Instruments & Market Data ---
class InstrumentCreateRequest(StrictModel):
    symbol: str = Field(min_length=1, max_length=32)
    exchange: str = Field(min_length=1, max_length=16)
    name: str | None = Field(default=None, max_length=200)
    currency: str = Field(default="INR", min_length=1, max_length=8)
    is_sample: bool = True
    provenance: Literal["synthetic_sample", "historical_import", "broker_feed"] = "synthetic_sample"
    sector: str | None = Field(default=None, max_length=100)
    isin: str | None = Field(default=None, max_length=20)
    lot_size: int = Field(default=1, ge=1)
    market_cap: Decimal | None = Field(default=None, ge=Decimal("0"))


class InstrumentResponse(OrmResponse):
    id: str
    symbol: str
    exchange: str
    name: str
    currency: str
    is_sample: int
    provenance: str
    sector: str | None = None
    isin: str | None = None
    lot_size: int = 1
    market_cap: Decimal | None = None
    created_at: datetime


class InstrumentMappingCreateRequest(StrictModel):
    provider: Literal["historical_csv", "kite_connect", "upstox", "angel_one", "mock"]
    exchange: str = Field(min_length=1, max_length=16)
    provider_symbol: str = Field(min_length=1, max_length=64)
    provider_token: str | None = Field(default=None, max_length=64)


class InstrumentMappingResponse(OrmResponse):
    id: str
    instrument_id: str
    provider: str
    exchange: str
    provider_symbol: str
    provider_token: str | None
    created_at: datetime
    updated_at: datetime


class CorporateActionResponse(OrmResponse):
    id: str
    instrument_id: str
    action_type: str
    ex_date: date
    ratio_numerator: Decimal | None
    ratio_denominator: Decimal | None
    cash_amount: Decimal | None
    source: str
    notes: str
    created_at: datetime


class ProviderCapabilityResponse(BaseModel):
    name: str
    display_name: str
    exchanges: list[str]
    supports_daily: bool
    supports_intraday: bool
    supported_timeframes: list[str]
    supports_corporate_actions: bool
    pricing_summary: str
    rate_limit_summary: str
    historical_coverage_summary: str
    requires_credentials: bool
    license_notes: str


class ProviderStatusResponse(BaseModel):
    provider: str
    configured: bool
    healthy: bool
    status: str
    latency_ms: int | None
    message: str
    checked_at: str
    capabilities: ProviderCapabilityResponse
    last_status: str | None = None
    last_success_at: datetime | None = None
    last_error_at: datetime | None = None
    last_error_message: str | None = None
    recent_success_count: int = 0
    recent_failure_count: int = 0


class InstrumentCoverageResponse(BaseModel):
    instrument_id: str
    symbol: str
    exchange: str
    name: str
    provenance: str
    is_sample: bool
    sector: str | None
    isin: str | None
    timeframe: str
    candle_count: int
    earliest_bar_time: datetime | None
    latest_bar_time: datetime | None
    sources: list[str]
    mapped_providers: list[str]
    missing_sessions_count: int
    missing_sessions: list[str]
    duplicate_records_count: int
    invalid_ohlcv_count: int
    corporate_actions_count: int
    earliest_action_date: date | None
    latest_action_date: date | None
    last_ingested_at: datetime | None
    last_ingestion_status: str | None
    calendar_version_seq: int | None = None
    calendar_version_tag: str | None = None
    calendar_mode: str = "legacy_pre_0007"
    is_active_calendar: bool | None = None


class HistoricalIngestRequest(StrictModel):
    provider: Literal["historical_csv", "kite_connect", "upstox", "angel_one", "mock"]
    symbol: str = Field(min_length=1, max_length=48)
    exchange: str | None = Field(default=None, max_length=16)
    timeframe: str = Field(default="1d", min_length=1, max_length=8)
    start_date: date | None = None
    end_date: date | None = None
    provider_symbol: str | None = Field(default=None, max_length=64)
    provider_token: str | None = Field(default=None, max_length=64)
    csv_path: str | None = Field(default=None, max_length=260)
    corporate_actions_path: str | None = Field(default=None, max_length=260)
    isin: str | None = Field(default=None, max_length=20)
    sector: str | None = Field(default=None, max_length=100)
    allow_missing_sessions: bool = False
    prevent_duplicate_range: bool = False


class HistoricalIngestResponse(BaseModel):
    provider: str
    provenance: str
    status: str
    instrument: InstrumentResponse
    mapping: InstrumentMappingResponse | None
    candles_fetched: int
    candles_inserted: int
    candles_skipped_duplicate: int
    total_candles: int
    corporate_actions_inserted: int
    missing_sessions: list[str]
    warnings: list[str]
    log_id: str


class IngestionLogResponse(OrmResponse):
    id: str
    provider: str
    instrument_id: str | None
    symbol: str
    exchange: str
    timeframe: str
    provenance: str
    status: str
    bars_fetched: int
    bars_inserted: int
    bars_skipped_duplicate: int
    missing_sessions_count: int
    invalid_bars_count: int
    error_message: str
    calendar_version_seq: int | None = None
    calendar_version_tag: str | None = None
    calendar_mode: str = "legacy_pre_0007"
    created_at: datetime


class CandleResponse(OrmResponse):
    id: str
    instrument_id: str
    timeframe: str
    bar_time: datetime
    open: Decimal
    high: Decimal
    low: Decimal
    close: Decimal
    volume: int
    source: str
    quality_status: str
    is_adjusted: bool = False
    adjustment_mode: str = "unadjusted"


class SampleIngestResponse(BaseModel):
    instrument: InstrumentResponse
    candles_ingested: int
    total_candles: int


class MarketScanRequest(StrictModel):
    timeframe: str = Field(default="1d", min_length=1, max_length=8)


class InstrumentScanResponse(BaseModel):
    instrument_id: str
    symbol: str
    exchange: str
    provenance: str
    is_sample: bool
    timeframe: str
    bar_count: int
    latest_bar_time: str | None
    latest_close: Decimal | None
    sma_value: Decimal | None
    latest_volume: int | None
    avg_volume: Decimal | None
    bullish_signal: bool
    exit_signal: bool
    data_issues: list[str]
    calendar_version_seq: int | None = None
    calendar_version_tag: str | None = None
    calendar_mode: str = "legacy_pre_0007"
    is_active_calendar: bool | None = None


# --- Strategies ---
class StrategyResponse(OrmResponse):
    id: str
    code: str
    name: str
    category: str
    origin: str
    status: str
    summary: str
    created_at: datetime


class LegendStatusResponse(BaseModel):
    code: str
    status: str


class RuleCheckResponse(BaseModel):
    code: str
    description: str
    passed: bool
    observed: str
    threshold: str
    category: str
    status: str


class PositionSizingInputsResponse(BaseModel):
    suggested_entry_price: Decimal
    stop_loss_price: Decimal
    stop_fraction: Decimal
    risk_per_share: Decimal
    target_price: Decimal | None
    notes: str


class StrategyCatalogItemResponse(BaseModel):
    code: str
    name: str
    version: str
    origin: str
    classification: str
    status: str
    required_bars: int
    published_methodology: str
    algorithmic_interpretation: str
    required_data: list[str]
    configurable_parameters: dict[str, dict[str, str]]
    entry_conditions_summary: str
    exit_conditions_summary: str
    stop_loss_logic: str
    risk_profile: str
    known_limitations: list[str]
    live_trading_enabled: bool


class FundamentalSnapshotRequest(StrictModel):
    quarterly_eps_growth: Decimal | None = None
    annual_eps_growth: Decimal | None = None
    quarterly_sales_growth: Decimal | None = None
    institutional_holders_count: int | None = Field(default=None, ge=0)
    institutional_ownership_pct: Decimal | None = Field(
        default=None, ge=Decimal("0"), le=Decimal("100")
    )
    institutional_holders_change: int | None = None
    reported_at: str | None = None

    @field_validator(
        "quarterly_eps_growth",
        "annual_eps_growth",
        "quarterly_sales_growth",
        "institutional_ownership_pct",
    )
    @classmethod
    def _finite_decimal(cls, v: Decimal | None) -> Decimal | None:
        return _ensure_finite_decimal(v) if v is not None else None


class StrategyEvaluateRequest(StrictModel):
    instrument_id: str = Field(min_length=1)
    strategy_code: str = Field(default="minervini", min_length=1, max_length=64)
    timeframe: str = Field(default="1d", min_length=1, max_length=8)
    benchmark_instrument_id: str | None = None
    fundamentals: FundamentalSnapshotRequest | None = None
    require_relative_strength: bool = True
    require_fundamental_data: bool = True
    require_market_direction: bool = True
    enable_vcp_filter: bool = False
    enable_breakout_filter: bool = False


class StrategyEvaluateResponse(BaseModel):
    strategy_code: str
    symbol: str
    exchange: str
    timeframe: str
    bar_time: str
    signal_id: str
    action: str
    entry_conditions_met: bool
    exit_conditions_met: bool
    stop_loss_price: Decimal | None
    sizing_inputs: PositionSizingInputsResponse | None
    confidence_score: Decimal | None
    explanation: str
    data_issues: list[str]
    is_duplicate: bool
    indicators: dict[str, Decimal | int | str | None]
    rule_checks: list[RuleCheckResponse]


# --- Signals ---
class SignalGenerateRequest(StrictModel):
    instrument_id: str = Field(min_length=1)
    strategy_code: str = Field(default="sample_sma_volume", min_length=1, max_length=64)
    timeframe: str = Field(default="1d", min_length=1, max_length=8)
    benchmark_instrument_id: str | None = None
    fundamentals: FundamentalSnapshotRequest | None = None
    require_relative_strength: bool = True
    require_fundamental_data: bool = True
    require_market_direction: bool = True
    enable_vcp_filter: bool = False
    enable_breakout_filter: bool = False


class SignalResponse(OrmResponse):
    id: str
    strategy_id: str
    instrument_id: str
    timeframe: str
    bar_time: datetime
    direction: str
    explanation: str
    probability: Decimal | None
    created_at: datetime


# --- Risk ---
class RiskLimitsUpdateRequest(StrictModel):
    risk_fraction: Decimal = Field(gt=Decimal("0"), le=Decimal("1"))
    stop_fraction: Decimal = Field(gt=Decimal("0"), lt=Decimal("1"))
    max_daily_loss_fraction: Decimal = Field(gt=Decimal("0"), le=Decimal("1"))
    max_drawdown_fraction: Decimal = Field(gt=Decimal("0"), le=Decimal("1"))
    max_open_positions: int = Field(ge=1)
    max_orders_per_run: int = Field(ge=1)
    kill_switch: bool


class RiskEvaluateRequest(StrictModel):
    account_id: str = Field(min_length=1)
    instrument_id: str = Field(min_length=1)
    signal_id: str | None = None
    signal_close: Decimal | None = Field(default=None, gt=Decimal("0"))
    requested_quantity: int | None = None


class RiskDecisionResponse(OrmResponse):
    id: str
    account_id: str
    signal_id: str | None
    verdict: str
    reason: str
    quantity: int
    potential_loss: Decimal
    calendar_version_seq: int | None = None
    calendar_version_tag: str | None = None
    calendar_mode: str = "legacy_pre_0007"
    created_at: datetime


class RiskEvaluationResponse(BaseModel):
    decision: RiskDecisionResponse
    approved: bool
    reference_price: Decimal
    stop_price: Decimal
    risk_budget: Decimal


class DailyRiskSessionResponse(OrmResponse):
    id: str
    account_id: str
    session_date: date
    session_timezone: str
    is_trading_day: int
    session_start_equity: Decimal
    session_start_cash: Decimal
    current_equity: Decimal
    peak_equity_snapshot: Decimal
    realized_pnl: Decimal
    unrealized_pnl: Decimal
    trading_costs: Decimal
    daily_net_pnl: Decimal
    daily_loss: Decimal
    daily_loss_limit: Decimal
    daily_drawdown_pct: Decimal
    cumulative_drawdown_pct: Decimal
    risk_status: str
    orders_count: int
    calendar_version_seq: int | None = None
    calendar_version_tag: str | None = None
    calendar_mode: str = "legacy_pre_0007"
    initialized_at: datetime
    last_calculated_at: datetime


# --- Orders & Executions ---
class OrderCreateRequest(StrictModel):
    account_id: str = Field(min_length=1)
    instrument_id: str = Field(min_length=1)
    side: Literal["buy", "sell"]
    order_type: Literal["market", "market_cap", "limit", "stop"] = "market_cap"
    requested_quantity: int = Field(gt=0)
    signal_id: str | None = None
    risk_decision_id: str | None = None
    strategy_code: str | None = Field(default=None, min_length=1, max_length=64)
    timeframe: str = Field(default="1d", min_length=1, max_length=8)
    limit_price: Decimal | None = Field(default=None, gt=Decimal("0"))
    stop_price: Decimal | None = Field(default=None, gt=Decimal("0"))
    idempotency_key: str | None = Field(default=None, max_length=160)


class OrderExecuteRequest(StrictModel):
    fill_price: Decimal | None = Field(default=None, gt=Decimal("0"))
    exit_reason: str = Field(default="manual_exit", min_length=1, max_length=32)


class ExecutionResponse(OrmResponse):
    id: str
    order_id: str
    quantity: int
    price: Decimal
    fees: Decimal
    slippage: Decimal
    calendar_version_seq: int | None = None
    calendar_version_tag: str | None = None
    calendar_mode: str = "legacy_pre_0007"
    filled_at: datetime


class OrderResponse(OrmResponse):
    id: str
    account_id: str
    instrument_id: str
    signal_id: str | None
    risk_decision_id: str | None
    strategy_code: str
    timeframe: str
    signal_time: datetime | None
    side: str
    order_type: str
    requested_quantity: int
    filled_quantity: int
    limit_price: Decimal | None
    stop_price: Decimal | None
    status: str
    reason: str
    idempotency_key: str | None
    calendar_version_seq: int | None = None
    calendar_version_tag: str | None = None
    calendar_mode: str = "legacy_pre_0007"
    submitted_at: datetime


class OrderWithExecutionsResponse(BaseModel):
    order: OrderResponse
    executions: list[ExecutionResponse]


# --- Positions ---
class PositionCloseRequest(StrictModel):
    fill_price: Decimal | None = Field(default=None, gt=Decimal("0"))
    exit_reason: str = Field(default="manual_exit", min_length=1, max_length=32)


class PositionCorporateActionResponse(OrmResponse):
    id: str
    account_id: str
    position_id: str
    corporate_action_id: str
    action_type: str
    ex_date: date
    share_factor: Decimal
    fractional_delta: Decimal
    before_quantity: int
    after_quantity: int
    before_average_price: Decimal
    after_average_price: Decimal
    before_stop_price: Decimal
    after_stop_price: Decimal
    before_target_price: Decimal | None
    after_target_price: Decimal | None
    before_fractional_entitlement: Decimal
    after_fractional_entitlement: Decimal
    notes: str
    applied_at: datetime


class PositionReconcileRequest(StrictModel):
    account_id: str = Field(min_length=1)
    as_of_date: date | None = None


class PositionReconcileResponse(BaseModel):
    account_id: str
    applied_count: int
    adjustments: list[PositionCorporateActionResponse]


class PositionResponse(OrmResponse):
    id: str
    account_id: str
    instrument_id: str
    strategy_code: str
    entry_order_id: str | None
    exit_order_id: str | None
    side: str
    quantity: int
    average_price: Decimal
    stop_price: Decimal
    target_price: Decimal | None
    original_quantity: int | None = None
    original_average_price: Decimal | None = None
    original_stop_price: Decimal | None = None
    original_target_price: Decimal | None = None
    fractional_entitlement: Decimal = Decimal("0.000000")
    status: str
    opened_at: datetime
    closed_at: datetime | None
    realized_pnl: Decimal


# --- Portfolio ---
class PortfolioSummaryResponse(BaseModel):
    account_id: str
    account_name: str
    account_type: str
    initial_cash: Decimal
    cash: Decimal
    peak_equity: Decimal
    open_positions_count: int
    unrealized_pnl: Decimal
    realized_pnl: Decimal
    total_equity: Decimal
    live_trading_enabled: bool = False


# --- Journal & Audit ---
class JournalEntryResponse(OrmResponse):
    id: str
    account_id: str
    position_id: str
    entry_order_id: str | None
    exit_order_id: str | None
    strategy_code: str
    symbol: str
    exchange: str
    signal_time: datetime
    entry_time: datetime
    entry_price: Decimal
    exit_time: datetime
    exit_price: Decimal
    quantity: int
    stop_price: Decimal
    fees: Decimal
    slippage: Decimal
    gross_pnl: Decimal
    net_pnl: Decimal
    exit_reason: str
    explanation: str
    fee_schedule: str
    model_version: str | None
    data_source: str
    calendar_version_seq: int | None = None
    calendar_version_tag: str | None = None
    calendar_mode: str = "legacy_pre_0007"
    created_at: datetime


class AuditLogResponse(OrmResponse):
    id: str
    account_id: str | None
    actor: str
    action: str
    detail: str
    created_at: datetime


# --- Backtest & Paper Workflow ---
class BacktestRunRequest(StrictModel):
    instrument_id: str | None = None
    timeframe: str = Field(default="1d", min_length=1, max_length=8)
    initial_cash: Decimal = Field(default=Decimal("1000000.00"), gt=Decimal("0"))
    risk_fraction: Decimal = Field(default=Decimal("0.01"), gt=Decimal("0"), le=Decimal("1"))
    stop_fraction: Decimal = Field(default=Decimal("0.02"), gt=Decimal("0"), lt=Decimal("1"))
    max_daily_loss_fraction: Decimal = Field(default=Decimal("0.02"), gt=Decimal("0"), le=Decimal("1"))
    max_drawdown_fraction: Decimal = Field(default=Decimal("0.10"), gt=Decimal("0"), le=Decimal("1"))
    volume_participation: Decimal = Field(default=Decimal("1.0"), gt=Decimal("0"), le=Decimal("1"))
    target_fraction: Decimal | None = Field(default=None, gt=Decimal("0"))
    adjustment_mode: Literal["unadjusted", "split_bonus", "split_bonus_dividend"] = "split_bonus"


class SimTradeResponse(BaseModel):
    signal_time: str
    entry_time: str
    entry_price: str
    exit_time: str
    exit_price: str
    quantity: int
    stop_price: str
    fees: str
    slippage: str
    gross_pnl: str
    net_pnl: str
    exit_reason: str
    explanation: str
    fee_schedule: str


class SimOrderResponse(BaseModel):
    side: str
    order_type: str
    requested_quantity: int
    filled_quantity: int
    status: str
    reason: str
    limit_price: str | None
    stop_price: str | None
    signal_time: str
    fill_price: str | None
    fill_time: str | None
    fees: str
    slippage: str


class SimRiskEventResponse(BaseModel):
    signal_time: str
    verdict: str
    reason: str
    quantity: int
    potential_loss: str


class BacktestRunResponse(BaseModel):
    strategy_code: str
    source_label: str
    bars_evaluated: int
    ending_cash: Decimal
    available_cash: Decimal
    total_equity: Decimal
    peak_equity: Decimal
    realized_pnl: Decimal
    unrealized_pnl: Decimal
    open_quantity: int
    open_position_count: int
    entry_order_count: int
    exit_order_count: int
    rejected_order_count: int
    expired_order_count: int
    partial_order_count: int
    total_fees: Decimal
    total_slippage: Decimal
    data_issues: list[str]
    adjustment_mode: str = "split_bonus"
    warnings: list[str] = Field(default_factory=list)
    trades: list[SimTradeResponse]
    orders: list[SimOrderResponse]
    risk_events: list[SimRiskEventResponse]


class ResearchStrategyCatalogItemResponse(BaseModel):
    code: str
    name: str
    version: str
    research_category: str
    origin: str
    classification: str
    status: str
    required_bars: int
    required_indicators: list[str]
    published_methodology: str
    algorithmic_interpretation: str
    required_data: list[str]
    configurable_parameters: dict[str, dict[str, str]]
    entry_conditions_summary: str
    exit_conditions_summary: str
    risk_rules_summary: str
    stop_loss_logic: str
    risk_profile: str
    known_limitations: list[str]
    live_trading_enabled: bool
    latest_run_id: str | None = None
    latest_total_return_pct: Decimal | None = None
    latest_sharpe_ratio: Decimal | None = None
    latest_max_drawdown_pct: Decimal | None = None
    latest_trade_count: int | None = None
    latest_sample_sufficiency: str | None = None
    latest_evaluated_at: datetime | None = None


class MultiStockScanRequest(StrictModel):
    timeframe: str = Field(default="1d", min_length=1, max_length=8)
    exchanges: list[str] = Field(default_factory=list)
    sectors: list[str] = Field(default_factory=list)
    provenance_mode: Literal[
        "real_only", "all", "historical_import", "broker_feed", "synthetic_sample"
    ] = "real_only"
    include_sample: bool = False
    benchmark_instrument_id: str | None = None
    min_price: Decimal | None = Field(default=None, ge=Decimal("0"))
    max_price: Decimal | None = Field(default=None, ge=Decimal("0"))
    min_volume: int | None = Field(default=None, ge=0)
    min_market_cap: Decimal | None = Field(default=None, ge=Decimal("0"))
    max_market_cap: Decimal | None = Field(default=None, ge=Decimal("0"))
    min_rsi: Decimal | None = Field(default=None, ge=Decimal("0"), le=Decimal("100"))
    max_rsi: Decimal | None = Field(default=None, ge=Decimal("0"), le=Decimal("100"))
    trend_condition: Literal["any", "uptrend", "downtrend", "consolidating", "stage2"] = "any"
    setup_type: Literal["any", "breakout", "pullback"] = "any"
    min_score: int = Field(default=0, ge=0, le=100)
    sort_by: Literal["score", "rs_return", "relative_volume", "change_pct", "close"] = "score"
    adjustment_mode: Literal["unadjusted", "split_bonus", "split_bonus_dividend"] = "split_bonus"
    save_history: bool = False
    calendar_version_seq: int | None = Field(default=None, ge=1)


class ScoreComponentResponse(BaseModel):
    factor: str
    points: int
    max_points: int
    status: str
    detail: str


class MultiStockScanResultItemResponse(BaseModel):
    rank: int
    instrument_id: str
    symbol: str
    exchange: str
    name: str
    sector: str | None
    isin: str | None
    market_cap: Decimal | None
    provenance: str
    is_sample: bool
    timeframe: str
    bar_count: int
    earliest_bar_date: str | None
    latest_bar_date: str | None
    latest_close: Decimal | None
    change_pct: Decimal | None
    latest_volume: int | None
    avg_volume_20: Decimal | None
    relative_volume: Decimal | None
    sma_20: Decimal | None
    sma_50: Decimal | None
    sma_150: Decimal | None
    sma_200: Decimal | None
    rsi_14: Decimal | None
    atr_14: Decimal | None
    roc_63: Decimal | None
    pct_above_52w_low: Decimal | None
    pct_from_52w_high: Decimal | None
    weighted_rs_return: Decimal | None
    universe_rs_rank: Decimal | None
    benchmark_excess_return: Decimal | None
    trend_state: str
    breakout_detected: bool
    pullback_detected: bool
    score: int
    max_available_score: int
    score_reasons: list[ScoreComponentResponse]
    data_issues: list[str]
    adjustment_mode: str = "split_bonus"
    adjusted_action_count: int = 0


class MultiStockScanSummaryResponse(BaseModel):
    run_id: str | None = None
    scanned_instruments: int
    matched_instruments: int
    excluded_missing_market_cap: int
    excluded_empty_series: int
    timeframe: str
    benchmark_symbol: str | None
    results: list[MultiStockScanResultItemResponse]
    adjustment_mode: str = "split_bonus"
    warnings: list[str] = Field(default_factory=list)
    calendar_version_seq: int | None = None
    calendar_version_tag: str | None = None
    calendar_mode: str = "legacy_pre_0007"
    is_active_calendar: bool | None = None


class ResearchBacktestRequest(StrictModel):
    strategy_code: str = Field(min_length=1, max_length=64)
    instrument_ids: list[str] = Field(default_factory=list)
    benchmark_instrument_id: str | None = None
    timeframe: str = Field(default="1d", min_length=1, max_length=8)
    include_sample: bool = False
    start_date: date | None = None
    end_date: date | None = None
    initial_cash: Decimal = Field(default=Decimal("1000000.00"), gt=Decimal("0"))
    fee_bps: Decimal = Field(default=Decimal("5"), ge=Decimal("0"), le=Decimal("200"))
    slippage_bps: Decimal = Field(default=Decimal("5"), ge=Decimal("0"), le=Decimal("200"))
    volume_participation: Decimal = Field(default=Decimal("1.0"), gt=Decimal("0"), le=Decimal("1"))
    max_positions: int = Field(default=5, ge=1, le=50)
    adjustment_mode: Literal["unadjusted", "split_bonus", "split_bonus_dividend"] = "split_bonus"
    fundamentals_by_symbol: dict[str, FundamentalSnapshotRequest] = Field(default_factory=dict)
    calendar_version_seq: int | None = Field(default=None, ge=1)


class ResearchAppliedActionResponse(BaseModel):
    symbol: str
    action_id: str
    action_type: str
    ex_date: str
    share_factor: Decimal
    price_factor: Decimal
    cash_amount: Decimal | None
    source: str
    bars_affected: int
    notes: str


class PositionContinuityEventResponse(BaseModel):
    symbol: str
    ex_date: str
    action_type: str
    before_quantity: int
    after_quantity: int
    fractional_entitlement: Decimal
    before_average_price: Decimal
    after_average_price: Decimal
    before_stop_price: Decimal
    after_stop_price: Decimal
    before_target_price: Decimal | None
    after_target_price: Decimal | None
    notes: str


class ResearchTradeResponse(BaseModel):
    symbol: str
    strategy_code: str
    signal_time: str
    entry_time: str
    entry_price: Decimal
    exit_time: str
    exit_price: Decimal
    quantity: int
    holding_days: int
    fees: Decimal
    slippage: Decimal
    gross_pnl: Decimal
    net_pnl: Decimal
    return_pct: Decimal
    exit_reason: str
    regime_at_entry: str


class EquityPointResponse(BaseModel):
    bar_date: str
    equity: Decimal
    cash: Decimal
    drawdown_pct: Decimal
    benchmark_equity: Decimal | None
    regime: str


class RegimeStatsResponse(BaseModel):
    regime: str
    bars_count: int
    segment_return_pct: Decimal
    avg_bar_return_pct: Decimal
    trade_count: int
    win_rate_pct: Decimal | None


class PerformanceMetricsResponse(BaseModel):
    total_return_pct: Decimal
    cagr_pct: Decimal | None
    max_drawdown_pct: Decimal
    win_rate_pct: Decimal | None
    profit_factor: Decimal | None
    avg_win: Decimal | None
    avg_loss: Decimal | None
    expectancy: Decimal | None
    sharpe_ratio: Decimal | None
    sortino_ratio: Decimal | None
    avg_holding_days: Decimal | None
    trade_count: int
    open_positions_count: int
    total_fees: Decimal
    total_slippage: Decimal
    benchmark_total_return_pct: Decimal | None
    benchmark_cagr_pct: Decimal | None
    excess_return_pct: Decimal | None
    sample_sufficiency: str
    sufficiency_notes: list[str]


class ResearchBacktestResponse(BaseModel):
    run_id: str
    strategy_code: str
    strategy_name: str
    strategy_category: str
    symbols: list[str]
    provenance_by_symbol: dict[str, str]
    timeframe: str
    start_date: str
    end_date: str
    initial_cash: Decimal
    ending_cash: Decimal
    ending_equity: Decimal
    bars_evaluated: int
    fee_bps: Decimal
    slippage_bps: Decimal
    metrics: PerformanceMetricsResponse
    regime_breakdown: list[RegimeStatsResponse]
    equity_curve: list[EquityPointResponse]
    trades: list[ResearchTradeResponse]
    skipped_symbols: list[str]
    warnings: list[str]
    adjustment_mode: str = "split_bonus"
    applied_corporate_actions: list[ResearchAppliedActionResponse] = Field(default_factory=list)
    position_adjustments: list[PositionContinuityEventResponse] = Field(default_factory=list)
    calendar_version_seq: int | None = None
    calendar_version_tag: str | None = None
    calendar_mode: str = "legacy_pre_0007"
    is_active_calendar: bool | None = None


class WalkForwardRequest(StrictModel):
    strategy_code: str = Field(min_length=1, max_length=64)
    instrument_ids: list[str] = Field(default_factory=list)
    benchmark_instrument_id: str | None = None
    timeframe: str = Field(default="1d", min_length=1, max_length=8)
    include_sample: bool = False
    n_splits: int = Field(default=3, ge=2, le=8)
    train_ratio: Decimal = Field(default=Decimal("0.70"), ge=Decimal("0.40"), le=Decimal("0.85"))
    embargo_bars: int = Field(default=1, ge=0, le=20)
    initial_cash: Decimal = Field(default=Decimal("1000000.00"), gt=Decimal("0"))
    fee_bps: Decimal = Field(default=Decimal("5"), ge=Decimal("0"), le=Decimal("200"))
    slippage_bps: Decimal = Field(default=Decimal("5"), ge=Decimal("0"), le=Decimal("200"))
    volume_participation: Decimal = Field(default=Decimal("1.0"), gt=Decimal("0"), le=Decimal("1"))
    max_positions: int = Field(default=5, ge=1, le=50)
    adjustment_mode: Literal["unadjusted", "split_bonus", "split_bonus_dividend"] = "split_bonus"
    fundamentals_by_symbol: dict[str, FundamentalSnapshotRequest] = Field(default_factory=dict)
    calendar_version_seq: int | None = Field(default=None, ge=1)


class WalkForwardFoldResponse(BaseModel):
    fold_index: int
    train_start: str
    train_end: str
    test_start: str
    test_end: str
    train_bars: int
    test_bars: int
    chosen_params: dict[str, str]
    is_total_return_pct: Decimal
    is_sharpe_ratio: Decimal | None
    is_trades: int
    oos_total_return_pct: Decimal
    oos_sharpe_ratio: Decimal | None
    oos_max_drawdown_pct: Decimal
    oos_trades: int


class WalkForwardResponse(BaseModel):
    run_id: str
    strategy_code: str
    strategy_name: str
    symbols: list[str]
    n_splits: int
    train_ratio: Decimal
    embargo_bars: int
    folds: list[WalkForwardFoldResponse]
    oos_combined_return_pct: Decimal
    avg_is_return_pct: Decimal
    avg_oos_return_pct: Decimal
    degradation_ratio: Decimal | None
    overfitting_warning: str | None
    sample_sufficiency: str
    warnings: list[str]
    adjustment_mode: str = "split_bonus"
    calendar_version_seq: int | None = None
    calendar_version_tag: str | None = None
    calendar_mode: str = "legacy_pre_0007"
    is_active_calendar: bool | None = None


class StrategyComparisonRequest(StrictModel):
    strategy_codes: list[str] = Field(min_length=1, max_length=10)
    instrument_ids: list[str] = Field(default_factory=list)
    benchmark_instrument_id: str | None = None
    timeframe: str = Field(default="1d", min_length=1, max_length=8)
    include_sample: bool = False
    start_date: date | None = None
    end_date: date | None = None
    initial_cash: Decimal = Field(default=Decimal("1000000.00"), gt=Decimal("0"))
    fee_bps: Decimal = Field(default=Decimal("5"), ge=Decimal("0"), le=Decimal("200"))
    slippage_bps: Decimal = Field(default=Decimal("5"), ge=Decimal("0"), le=Decimal("200"))
    volume_participation: Decimal = Field(default=Decimal("1.0"), gt=Decimal("0"), le=Decimal("1"))
    max_positions: int = Field(default=5, ge=1, le=50)
    adjustment_mode: Literal["unadjusted", "split_bonus", "split_bonus_dividend"] = "split_bonus"
    fundamentals_by_symbol: dict[str, FundamentalSnapshotRequest] = Field(default_factory=dict)
    calendar_version_seq: int | None = Field(default=None, ge=1)


class StrategyComparisonItemResponse(BaseModel):
    strategy_code: str
    strategy_name: str
    strategy_category: str
    total_return_pct: Decimal
    cagr_pct: Decimal | None
    max_drawdown_pct: Decimal
    sharpe_ratio: Decimal | None
    sortino_ratio: Decimal | None
    win_rate_pct: Decimal | None
    profit_factor: Decimal | None
    trade_count: int
    total_costs: Decimal
    excess_return_pct: Decimal | None
    sample_sufficiency: str


class StrategyComparisonResponse(BaseModel):
    run_id: str
    symbols: list[str]
    timeframe: str
    start_date: str
    end_date: str
    benchmark_symbol: str | None
    items: list[StrategyComparisonItemResponse]
    warnings: list[str]
    adjustment_mode: str = "split_bonus"
    calendar_version_seq: int | None = None
    calendar_version_tag: str | None = None
    calendar_mode: str = "legacy_pre_0007"
    is_active_calendar: bool | None = None


class ResearchRunSummaryResponse(OrmResponse):
    id: str
    run_type: str
    strategy_code: str
    strategy_category: str
    universe_mode: str
    symbols_json: str
    benchmark_symbol: str | None
    timeframe: str
    start_date: str | None
    end_date: str | None
    initial_cash: Decimal
    fee_bps: Decimal
    slippage_bps: Decimal
    parameters_json: str
    status: str
    sample_sufficiency: str
    total_return_pct: Decimal | None
    cagr_pct: Decimal | None
    max_drawdown_pct: Decimal | None
    sharpe_ratio: Decimal | None
    sortino_ratio: Decimal | None
    win_rate_pct: Decimal | None
    profit_factor: Decimal | None
    trade_count: int
    calendar_version_seq: int | None = None
    calendar_version_tag: str | None = None
    calendar_mode: str = "legacy_pre_0007"
    is_active_calendar: bool | None = None
    created_at: datetime


class ResearchRunDetailResponse(ResearchRunSummaryResponse):
    summary_json: str


class PaperWorkflowRunRequest(StrictModel):
    account_name: str | None = None
    initial_cash: Decimal = Field(default=Decimal("1000000.00"), gt=Decimal("0"))
    volume_participation: Decimal = Field(default=Decimal("1.0"), gt=Decimal("0"), le=Decimal("1"))
    target_fraction: Decimal | None = Field(default=None, gt=Decimal("0"))
    adjustment_mode: Literal["unadjusted", "split_bonus", "split_bonus_dividend"] = "split_bonus"


class PaperRunSummaryResponse(BaseModel):
    account_id: str
    account_name: str
    candles_ingested: int
    signals_created: int
    risk_decisions_created: int
    orders_created: int
    executions_created: int
    journal_entries_created: int
    skipped_duplicate_signals: int
    ending_cash: Decimal
    peak_equity: Decimal
    realized_pnl: Decimal
    open_positions: int


# --- Exchange Calendar Registry (Read-Only) ---
class CalendarSessionWindowResponse(BaseModel):
    window_seq: int
    window_type: str
    open_time_ist: str
    close_time_ist: str
    session_site: str | None = None
    notes: str = ""


class CalendarSessionOverrideResponse(BaseModel):
    exchange: str
    session_date: date
    session_type: str
    is_open: bool
    verification_status: str
    circular_id: str | None = None
    source_url: str | None = None
    source_publication_date: date | None = None
    source_sha256: str | None = None
    notes: str = ""
    windows: list[CalendarSessionWindowResponse] = Field(default_factory=list)


class CalendarCoverageRecordResponse(BaseModel):
    exchange: str
    year: int
    coverage_status: Literal["unverified", "partial", "complete"]
    coverage_start_date: date | None = None
    coverage_end_date: date | None = None
    annual_circular_id: str | None = None
    annual_source_url: str | None = None
    annual_source_sha256: str | None = None
    verified_by: str | None = None
    verified_at: datetime | None = None
    notes: str = ""


class CalendarExchangeCoverageSummaryResponse(BaseModel):
    exchange: str
    overall_status: Literal["unverified", "partial", "complete"]
    max_verified_year: int | None = None
    max_partial_year: int | None = None
    verified_start_date: date | None = None
    verified_end_date: date | None = None
    complete_years: list[int] = Field(default_factory=list)
    partial_years: list[int] = Field(default_factory=list)
    unverified_years: list[int] = Field(default_factory=list)
    years: list[CalendarCoverageRecordResponse] = Field(default_factory=list)


class CalendarStatusResponse(BaseModel):
    active_version_seq: int
    active_version_tag: str
    manifest_sha256: str
    activated_by: str
    activated_at: datetime
    activation_reason: str
    timezone: str
    calendar_mode: str
    live_trading_enabled: bool = False
    override_count: int
    exchanges: list[CalendarExchangeCoverageSummaryResponse]


class CalendarVersionSummaryResponse(BaseModel):
    version_seq: int
    version_tag: str
    manifest_sha256: str
    parent_version_seq: int | None = None
    rollback_of_version_seq: int | None = None
    is_active: bool
    created_by: str
    source_summary: str
    notes: str
    created_at: datetime
    exchanges: list[CalendarExchangeCoverageSummaryResponse]


class CalendarVersionDetailResponse(CalendarVersionSummaryResponse):
    timezone: str
    calendar_mode: str
    live_trading_enabled: bool = False
    override_count: int
    overrides: list[CalendarSessionOverrideResponse] = Field(default_factory=list)
