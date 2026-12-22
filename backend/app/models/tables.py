"""SQLAlchemy models for the paper-trading slice.

All financial quantities use SQLAlchemy `Numeric` (exact Decimal in Python), and all
timestamps use `UTCDateTime` (timezone-aware UTC in Python and PostgreSQL, canonical
UTC timestamps in SQLite). Planned Phase 3+ entities (users, backtests, live feeds,
ML runs) are documented in docs/DATABASE_SCHEMA.md and are not created prematurely.
"""

from datetime import date, datetime, timezone
from decimal import Decimal
from uuid import uuid4

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    TypeDecorator,
    UniqueConstraint,
    event,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base
from app.market_data.calendar import CalendarDomainError


def _id() -> str:
    return str(uuid4())


def _now() -> datetime:
    return datetime.now(timezone.utc)


class UTCDateTime(TypeDecorator):
    """Timezone-aware UTC DateTime that preserves UTC tzinfo across SQLite and PostgreSQL."""

    impl = DateTime(timezone=True)
    cache_ok = True

    def process_bind_param(self, value: datetime | str | None, dialect) -> datetime | None:
        if value is None:
            return None
        if isinstance(value, str):
            parsed = datetime.fromisoformat(value.strip())
            if parsed.tzinfo is None or parsed.utcoffset() is None:
                raise ValueError(f"UTCDateTime requires timezone-aware datetime, got {value!r}")
            return parsed.astimezone(timezone.utc)
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError(f"UTCDateTime requires timezone-aware datetime, got {value!r}")
        return value.astimezone(timezone.utc)

    def process_result_value(self, value: datetime | str | None, dialect) -> datetime | None:
        if value is None:
            return None
        if isinstance(value, str):
            parsed = datetime.fromisoformat(value)
            if parsed.tzinfo is None:
                return parsed.replace(tzinfo=timezone.utc)
            return parsed.astimezone(timezone.utc)
        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)


PRICE_NUMERIC = Numeric(18, 4, asdecimal=True)
MONEY_NUMERIC = Numeric(18, 2, asdecimal=True)
FRACTION_NUMERIC = Numeric(10, 6, asdecimal=True)
ENTITLEMENT_NUMERIC = Numeric(18, 6, asdecimal=True)


def _cal_provenance_constraints(prefix: str) -> tuple[CheckConstraint, CheckConstraint]:
    return (
        CheckConstraint(
            "calendar_mode IN ('verified_registry', 'synthetic_sample', 'legacy_pre_0007')",
            name=f"ck_{prefix}_cal_mode",
        ),
        CheckConstraint(
            "(calendar_mode != 'verified_registry') OR "
            "(calendar_version_seq IS NOT NULL AND calendar_version_tag IS NOT NULL)",
            name=f"ck_{prefix}_cal_ver",
        ),
    )


class Instrument(Base):
    __tablename__ = "instruments"
    __table_args__ = (
        UniqueConstraint("symbol", "exchange", name="uq_instrument_symbol_exchange"),
        CheckConstraint("is_sample IN (0, 1)", name="ck_instruments_is_sample"),
        CheckConstraint("lot_size >= 1", name="ck_instruments_lot_size_pos"),
        CheckConstraint("market_cap IS NULL OR market_cap >= 0", name="ck_instruments_market_cap_nonneg"),
        CheckConstraint(
            "provenance IN ('synthetic_sample', 'historical_import', 'broker_feed')",
            name="ck_instruments_provenance",
        ),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_id)
    symbol: Mapped[str] = mapped_column(String(32), nullable=False)
    exchange: Mapped[str] = mapped_column(String(16), nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    currency: Mapped[str] = mapped_column(String(8), nullable=False, default="INR")
    is_sample: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    provenance: Mapped[str] = mapped_column(String(32), nullable=False, default="synthetic_sample")
    sector: Mapped[str | None] = mapped_column(String(100), nullable=True)
    isin: Mapped[str | None] = mapped_column(String(20), nullable=True)
    lot_size: Mapped[int] = mapped_column(Integer, nullable=False, default=1, server_default="1")
    market_cap: Mapped[Decimal | None] = mapped_column(MONEY_NUMERIC, nullable=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False, default=_now)


class InstrumentSymbolMapping(Base):
    __tablename__ = "instrument_symbol_mappings"
    __table_args__ = (
        UniqueConstraint("instrument_id", "provider", name="uq_mapping_inst_provider"),
        UniqueConstraint("provider", "exchange", "provider_symbol", name="uq_mapping_provider_symbol"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_id)
    instrument_id: Mapped[str] = mapped_column(ForeignKey("instruments.id"), nullable=False, index=True)
    provider: Mapped[str] = mapped_column(String(32), nullable=False)
    exchange: Mapped[str] = mapped_column(String(16), nullable=False)
    provider_symbol: Mapped[str] = mapped_column(String(64), nullable=False)
    provider_token: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False, default=_now)
    updated_at: Mapped[datetime] = mapped_column(
        UTCDateTime(), nullable=False, default=_now, onupdate=_now
    )


class CorporateAction(Base):
    __tablename__ = "corporate_actions"
    __table_args__ = (
        UniqueConstraint(
            "instrument_id",
            "action_type",
            "ex_date",
            "source",
            name="uq_corporate_action_identity",
        ),
        CheckConstraint(
            "action_type IN ('dividend', 'split', 'bonus', 'rights', 'merger', 'other')",
            name="ck_corporate_actions_type",
        ),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_id)
    instrument_id: Mapped[str] = mapped_column(ForeignKey("instruments.id"), nullable=False, index=True)
    action_type: Mapped[str] = mapped_column(String(24), nullable=False)
    ex_date: Mapped[date] = mapped_column(Date, nullable=False)
    ratio_numerator: Mapped[Decimal | None] = mapped_column(PRICE_NUMERIC, nullable=True)
    ratio_denominator: Mapped[Decimal | None] = mapped_column(PRICE_NUMERIC, nullable=True)
    cash_amount: Mapped[Decimal | None] = mapped_column(MONEY_NUMERIC, nullable=True)
    source: Mapped[str] = mapped_column(String(64), nullable=False)
    notes: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False, default=_now)


class MarketDataIngestionLog(Base):
    __tablename__ = "market_data_ingestion_logs"
    __table_args__ = (
        CheckConstraint(
            "provenance IN ('synthetic_sample', 'historical_import', 'broker_feed')",
            name="ck_ingestion_logs_provenance",
        ),
        CheckConstraint(
            "status IN ('success', 'partial', 'rejected', 'failed')",
            name="ck_ingestion_logs_status",
        ),
        CheckConstraint("bars_fetched >= 0", name="ck_ingestion_logs_fetched_nonneg"),
        CheckConstraint("bars_inserted >= 0", name="ck_ingestion_logs_inserted_nonneg"),
        CheckConstraint("bars_skipped_duplicate >= 0", name="ck_ingestion_logs_dup_nonneg"),
        CheckConstraint("missing_sessions_count >= 0", name="ck_ingestion_logs_miss_nonneg"),
        CheckConstraint("invalid_bars_count >= 0", name="ck_ingestion_logs_inv_nonneg"),
        *_cal_provenance_constraints("mdl"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_id)
    provider: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    instrument_id: Mapped[str | None] = mapped_column(ForeignKey("instruments.id"), nullable=True, index=True)
    symbol: Mapped[str] = mapped_column(String(32), nullable=False)
    exchange: Mapped[str] = mapped_column(String(16), nullable=False)
    timeframe: Mapped[str] = mapped_column(String(8), nullable=False)
    provenance: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False)
    bars_fetched: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    bars_inserted: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    bars_skipped_duplicate: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    missing_sessions_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    invalid_bars_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    error_message: Mapped[str] = mapped_column(Text, nullable=False, default="")
    calendar_version_seq: Mapped[int | None] = mapped_column(
        ForeignKey("calendar_registry_versions.version_seq"), nullable=True
    )
    calendar_version_tag: Mapped[str | None] = mapped_column(String(64), nullable=True)
    calendar_mode: Mapped[str] = mapped_column(
        String(32), nullable=False, default="legacy_pre_0007", server_default="legacy_pre_0007"
    )
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False, default=_now)


class Candle(Base):
    __tablename__ = "candles"
    __table_args__ = (
        UniqueConstraint(
            "instrument_id",
            "timeframe",
            "bar_time",
            "source",
            name="uq_candle_identity",
        ),
        Index("ix_candles_lookup", "instrument_id", "timeframe", "bar_time"),
        CheckConstraint("open > 0 AND high > 0 AND low > 0 AND close > 0", name="ck_candles_positive_prices"),
        CheckConstraint("high >= low", name="ck_candles_high_ge_low"),
        CheckConstraint("volume >= 0", name="ck_candles_nonneg_volume"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_id)
    instrument_id: Mapped[str] = mapped_column(ForeignKey("instruments.id"), nullable=False, index=True)
    timeframe: Mapped[str] = mapped_column(String(8), nullable=False)
    bar_time: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False)
    open: Mapped[Decimal] = mapped_column(PRICE_NUMERIC, nullable=False)
    high: Mapped[Decimal] = mapped_column(PRICE_NUMERIC, nullable=False)
    low: Mapped[Decimal] = mapped_column(PRICE_NUMERIC, nullable=False)
    close: Mapped[Decimal] = mapped_column(PRICE_NUMERIC, nullable=False)
    volume: Mapped[int] = mapped_column(BigInteger, nullable=False)
    source: Mapped[str] = mapped_column(String(64), nullable=False)
    quality_status: Mapped[str] = mapped_column(String(32), nullable=False)
    ingested_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False, default=_now)


class StrategyDefinition(Base):
    __tablename__ = "strategy_definitions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_id)
    code: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    category: Mapped[str] = mapped_column(String(64), nullable=False)
    origin: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False, default=_now)


class Account(Base):
    __tablename__ = "accounts"
    __table_args__ = (
        CheckConstraint("is_paper = 1", name="ck_accounts_paper_only"),
        CheckConstraint("account_type IN ('synthetic_demo', 'user_paper')", name="ck_accounts_type"),
        CheckConstraint("initial_cash > 0", name="ck_accounts_initial_cash_pos"),
        CheckConstraint("cash >= 0", name="ck_accounts_cash_nonneg"),
        CheckConstraint("peak_equity >= initial_cash", name="ck_accounts_peak_ge_initial"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_id)
    name: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    account_type: Mapped[str] = mapped_column(String(32), nullable=False, default="user_paper")
    currency: Mapped[str] = mapped_column(String(8), nullable=False, default="INR")
    initial_cash: Mapped[Decimal] = mapped_column(MONEY_NUMERIC, nullable=False)
    cash: Mapped[Decimal] = mapped_column(MONEY_NUMERIC, nullable=False)
    peak_equity: Mapped[Decimal] = mapped_column(MONEY_NUMERIC, nullable=False)
    is_paper: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False, default=_now)
    updated_at: Mapped[datetime] = mapped_column(
        UTCDateTime(), nullable=False, default=_now, onupdate=_now
    )


class RiskLimit(Base):
    __tablename__ = "risk_limits"
    __table_args__ = (
        CheckConstraint("risk_fraction > 0 AND risk_fraction <= 1", name="ck_risk_limits_risk_frac"),
        CheckConstraint("stop_fraction > 0 AND stop_fraction < 1", name="ck_risk_limits_stop_frac"),
        CheckConstraint(
            "max_daily_loss_fraction > 0 AND max_daily_loss_fraction <= 1",
            name="ck_risk_limits_daily_frac",
        ),
        CheckConstraint(
            "max_drawdown_fraction > 0 AND max_drawdown_fraction <= 1",
            name="ck_risk_limits_dd_frac",
        ),
        CheckConstraint("max_open_positions >= 1", name="ck_risk_limits_max_pos"),
        CheckConstraint("max_orders_per_run >= 1", name="ck_risk_limits_max_orders"),
        CheckConstraint("kill_switch IN (0, 1)", name="ck_risk_limits_kill_switch"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_id)
    account_id: Mapped[str] = mapped_column(ForeignKey("accounts.id"), unique=True, nullable=False)
    risk_fraction: Mapped[Decimal] = mapped_column(FRACTION_NUMERIC, nullable=False)
    stop_fraction: Mapped[Decimal] = mapped_column(FRACTION_NUMERIC, nullable=False)
    max_daily_loss_fraction: Mapped[Decimal] = mapped_column(FRACTION_NUMERIC, nullable=False)
    max_drawdown_fraction: Mapped[Decimal] = mapped_column(FRACTION_NUMERIC, nullable=False)
    max_open_positions: Mapped[int] = mapped_column(Integer, nullable=False)
    max_orders_per_run: Mapped[int] = mapped_column(Integer, nullable=False)
    kill_switch: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    updated_at: Mapped[datetime] = mapped_column(
        UTCDateTime(), nullable=False, default=_now, onupdate=_now
    )


class Signal(Base):
    __tablename__ = "signals"
    __table_args__ = (
        UniqueConstraint(
            "strategy_id",
            "instrument_id",
            "timeframe",
            "bar_time",
            name="uq_signal_identity",
        ),
        CheckConstraint("direction IN ('buy', 'sell')", name="ck_signals_direction"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_id)
    strategy_id: Mapped[str] = mapped_column(ForeignKey("strategy_definitions.id"), nullable=False)
    instrument_id: Mapped[str] = mapped_column(ForeignKey("instruments.id"), nullable=False)
    timeframe: Mapped[str] = mapped_column(String(8), nullable=False, default="1d")
    bar_time: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False)
    direction: Mapped[str] = mapped_column(String(8), nullable=False)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    probability: Mapped[Decimal | None] = mapped_column(FRACTION_NUMERIC, nullable=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False, default=_now)


class RiskDecision(Base):
    __tablename__ = "risk_decisions"
    __table_args__ = (
        CheckConstraint("verdict IN ('approved', 'rejected')", name="ck_risk_decisions_verdict"),
        CheckConstraint("quantity >= 0", name="ck_risk_decisions_qty"),
        CheckConstraint("potential_loss >= 0", name="ck_risk_decisions_pot_loss"),
        *_cal_provenance_constraints("rdec"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_id)
    account_id: Mapped[str] = mapped_column(ForeignKey("accounts.id"), nullable=False, index=True)
    signal_id: Mapped[str | None] = mapped_column(ForeignKey("signals.id"), nullable=True, index=True)
    verdict: Mapped[str] = mapped_column(String(16), nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    potential_loss: Mapped[Decimal] = mapped_column(
        MONEY_NUMERIC, nullable=False, default=Decimal("0.00")
    )
    calendar_version_seq: Mapped[int | None] = mapped_column(
        ForeignKey("calendar_registry_versions.version_seq"), nullable=True
    )
    calendar_version_tag: Mapped[str | None] = mapped_column(String(64), nullable=True)
    calendar_mode: Mapped[str] = mapped_column(
        String(32), nullable=False, default="legacy_pre_0007", server_default="legacy_pre_0007"
    )
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False, default=_now)


class Order(Base):
    __tablename__ = "orders"
    __table_args__ = (
        UniqueConstraint("account_id", "idempotency_key", name="uq_order_account_idempotency"),
        CheckConstraint("side IN ('buy', 'sell')", name="ck_orders_side"),
        CheckConstraint(
            "order_type IN ('market', 'market_cap', 'limit', 'stop')",
            name="ck_orders_type",
        ),
        CheckConstraint(
            "status IN ('pending', 'filled', 'partial', 'rejected', 'expired', 'cancelled')",
            name="ck_orders_status",
        ),
        CheckConstraint("requested_quantity > 0", name="ck_orders_req_qty_pos"),
        CheckConstraint(
            "filled_quantity >= 0 AND filled_quantity <= requested_quantity",
            name="ck_orders_filled_qty_bounds",
        ),
        CheckConstraint(
            "side = 'sell' OR risk_decision_id IS NOT NULL",
            name="ck_orders_buy_requires_risk_decision",
        ),
        *_cal_provenance_constraints("ord"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_id)
    account_id: Mapped[str] = mapped_column(ForeignKey("accounts.id"), nullable=False, index=True)
    instrument_id: Mapped[str] = mapped_column(ForeignKey("instruments.id"), nullable=False, index=True)
    signal_id: Mapped[str | None] = mapped_column(ForeignKey("signals.id"), nullable=True, index=True)
    risk_decision_id: Mapped[str | None] = mapped_column(
        ForeignKey("risk_decisions.id"), nullable=True
    )
    strategy_code: Mapped[str] = mapped_column(String(64), nullable=False)
    timeframe: Mapped[str] = mapped_column(String(8), nullable=False, default="1d")
    signal_time: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    side: Mapped[str] = mapped_column(String(8), nullable=False)
    order_type: Mapped[str] = mapped_column(String(24), nullable=False)
    requested_quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    filled_quantity: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    limit_price: Mapped[Decimal | None] = mapped_column(PRICE_NUMERIC, nullable=True)
    stop_price: Mapped[Decimal | None] = mapped_column(PRICE_NUMERIC, nullable=True)
    status: Mapped[str] = mapped_column(String(24), nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False, default="")
    idempotency_key: Mapped[str | None] = mapped_column(String(160), nullable=True)
    calendar_version_seq: Mapped[int | None] = mapped_column(
        ForeignKey("calendar_registry_versions.version_seq"), nullable=True
    )
    calendar_version_tag: Mapped[str | None] = mapped_column(String(64), nullable=True)
    calendar_mode: Mapped[str] = mapped_column(
        String(32), nullable=False, default="legacy_pre_0007", server_default="legacy_pre_0007"
    )
    submitted_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False, default=_now)


class Execution(Base):
    __tablename__ = "executions"
    __table_args__ = (
        CheckConstraint("quantity > 0", name="ck_executions_qty_pos"),
        CheckConstraint("price > 0", name="ck_executions_price_pos"),
        CheckConstraint("fees >= 0", name="ck_executions_fees_nonneg"),
        CheckConstraint("slippage >= 0", name="ck_executions_slippage_nonneg"),
        *_cal_provenance_constraints("exec"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_id)
    order_id: Mapped[str] = mapped_column(ForeignKey("orders.id"), nullable=False, index=True)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    price: Mapped[Decimal] = mapped_column(PRICE_NUMERIC, nullable=False)
    fees: Mapped[Decimal] = mapped_column(MONEY_NUMERIC, nullable=False)
    slippage: Mapped[Decimal] = mapped_column(MONEY_NUMERIC, nullable=False)
    calendar_version_seq: Mapped[int | None] = mapped_column(
        ForeignKey("calendar_registry_versions.version_seq"), nullable=True
    )
    calendar_version_tag: Mapped[str | None] = mapped_column(String(64), nullable=True)
    calendar_mode: Mapped[str] = mapped_column(
        String(32), nullable=False, default="legacy_pre_0007", server_default="legacy_pre_0007"
    )
    filled_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False)


class Position(Base):
    __tablename__ = "positions"
    __table_args__ = (
        Index("ix_positions_account_status", "account_id", "status"),
        Index(
            "uq_positions_open_account_instrument_strategy",
            "account_id",
            "instrument_id",
            "strategy_code",
            unique=True,
            sqlite_where=text("status = 'open'"),
            postgresql_where=text("status = 'open'"),
        ),
        CheckConstraint("side IN ('long', 'buy')", name="ck_positions_side"),
        CheckConstraint("status IN ('open', 'closed')", name="ck_positions_status"),
        CheckConstraint("quantity >= 0", name="ck_positions_qty_nonneg"),
        CheckConstraint("average_price > 0", name="ck_positions_avg_price_pos"),
        CheckConstraint("stop_price > 0", name="ck_positions_stop_price_pos"),
        CheckConstraint(
            "(status = 'open' AND quantity > 0 AND closed_at IS NULL) "
            "OR (status = 'closed' AND quantity = 0 AND closed_at IS NOT NULL)",
            name="ck_positions_state_consistency",
        ),
        CheckConstraint("fractional_entitlement >= 0", name="ck_positions_frac_nonneg"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_id)
    account_id: Mapped[str] = mapped_column(ForeignKey("accounts.id"), nullable=False, index=True)
    instrument_id: Mapped[str] = mapped_column(ForeignKey("instruments.id"), nullable=False, index=True)
    strategy_code: Mapped[str] = mapped_column(String(64), nullable=False)
    entry_order_id: Mapped[str | None] = mapped_column(ForeignKey("orders.id"), nullable=True, index=True)
    exit_order_id: Mapped[str | None] = mapped_column(ForeignKey("orders.id"), nullable=True, index=True)
    side: Mapped[str] = mapped_column(String(8), nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    average_price: Mapped[Decimal] = mapped_column(PRICE_NUMERIC, nullable=False)
    stop_price: Mapped[Decimal] = mapped_column(PRICE_NUMERIC, nullable=False)
    target_price: Mapped[Decimal | None] = mapped_column(PRICE_NUMERIC, nullable=True)
    original_quantity: Mapped[int | None] = mapped_column(Integer, nullable=True)
    original_average_price: Mapped[Decimal | None] = mapped_column(PRICE_NUMERIC, nullable=True)
    original_stop_price: Mapped[Decimal | None] = mapped_column(PRICE_NUMERIC, nullable=True)
    original_target_price: Mapped[Decimal | None] = mapped_column(PRICE_NUMERIC, nullable=True)
    fractional_entitlement: Mapped[Decimal] = mapped_column(
        ENTITLEMENT_NUMERIC,
        nullable=False,
        default=Decimal("0.000000"),
        server_default="0.000000",
    )
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    opened_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False)
    closed_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    realized_pnl: Mapped[Decimal] = mapped_column(
        MONEY_NUMERIC, nullable=False, default=Decimal("0.00")
    )

    entry_order: Mapped[Order | None] = relationship("Order", foreign_keys=[entry_order_id])
    exit_order: Mapped[Order | None] = relationship("Order", foreign_keys=[exit_order_id])


class PositionCorporateAction(Base):
    __tablename__ = "position_corporate_actions"
    __table_args__ = (
        UniqueConstraint(
            "position_id",
            "corporate_action_id",
            name="uq_pos_corp_action_once",
        ),
        CheckConstraint("before_quantity > 0", name="ck_pos_ca_before_qty"),
        CheckConstraint("after_quantity > 0", name="ck_pos_ca_after_qty"),
        CheckConstraint("share_factor > 0", name="ck_pos_ca_factor_pos"),
        CheckConstraint("after_fractional_entitlement >= 0", name="ck_pos_ca_frac_nonneg"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_id)
    account_id: Mapped[str] = mapped_column(ForeignKey("accounts.id"), nullable=False, index=True)
    position_id: Mapped[str] = mapped_column(ForeignKey("positions.id"), nullable=False, index=True)
    corporate_action_id: Mapped[str] = mapped_column(
        ForeignKey("corporate_actions.id"), nullable=False, index=True
    )
    action_type: Mapped[str] = mapped_column(String(24), nullable=False)
    ex_date: Mapped[date] = mapped_column(Date, nullable=False)
    share_factor: Mapped[Decimal] = mapped_column(ENTITLEMENT_NUMERIC, nullable=False)
    fractional_delta: Mapped[Decimal] = mapped_column(ENTITLEMENT_NUMERIC, nullable=False)
    before_quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    after_quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    before_average_price: Mapped[Decimal] = mapped_column(PRICE_NUMERIC, nullable=False)
    after_average_price: Mapped[Decimal] = mapped_column(PRICE_NUMERIC, nullable=False)
    before_stop_price: Mapped[Decimal] = mapped_column(PRICE_NUMERIC, nullable=False)
    after_stop_price: Mapped[Decimal] = mapped_column(PRICE_NUMERIC, nullable=False)
    before_target_price: Mapped[Decimal | None] = mapped_column(PRICE_NUMERIC, nullable=True)
    after_target_price: Mapped[Decimal | None] = mapped_column(PRICE_NUMERIC, nullable=True)
    before_fractional_entitlement: Mapped[Decimal] = mapped_column(
        ENTITLEMENT_NUMERIC, nullable=False
    )
    after_fractional_entitlement: Mapped[Decimal] = mapped_column(
        ENTITLEMENT_NUMERIC, nullable=False
    )
    notes: Mapped[str] = mapped_column(Text, nullable=False, default="")
    applied_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False, default=_now)


class JournalEntry(Base):
    __tablename__ = "journal_entries"
    __table_args__ = (
        UniqueConstraint(
            "account_id",
            "strategy_code",
            "symbol",
            "signal_time",
            "exit_time",
            name="uq_journal_signal",
        ),
        CheckConstraint("quantity > 0", name="ck_journal_qty_pos"),
        CheckConstraint("fees >= 0", name="ck_journal_fees_nonneg"),
        CheckConstraint("slippage >= 0", name="ck_journal_slippage_nonneg"),
        *_cal_provenance_constraints("jrn"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_id)
    account_id: Mapped[str] = mapped_column(ForeignKey("accounts.id"), nullable=False, index=True)
    position_id: Mapped[str] = mapped_column(ForeignKey("positions.id"), nullable=False)
    entry_order_id: Mapped[str | None] = mapped_column(ForeignKey("orders.id"), nullable=True)
    exit_order_id: Mapped[str | None] = mapped_column(ForeignKey("orders.id"), nullable=True)
    strategy_code: Mapped[str] = mapped_column(String(64), nullable=False)
    symbol: Mapped[str] = mapped_column(String(32), nullable=False)
    exchange: Mapped[str] = mapped_column(String(16), nullable=False)
    signal_time: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False)
    entry_time: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False)
    entry_price: Mapped[Decimal] = mapped_column(PRICE_NUMERIC, nullable=False)
    exit_time: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False)
    exit_price: Mapped[Decimal] = mapped_column(PRICE_NUMERIC, nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    stop_price: Mapped[Decimal] = mapped_column(PRICE_NUMERIC, nullable=False)
    fees: Mapped[Decimal] = mapped_column(MONEY_NUMERIC, nullable=False)
    slippage: Mapped[Decimal] = mapped_column(MONEY_NUMERIC, nullable=False)
    gross_pnl: Mapped[Decimal] = mapped_column(MONEY_NUMERIC, nullable=False)
    net_pnl: Mapped[Decimal] = mapped_column(MONEY_NUMERIC, nullable=False)
    exit_reason: Mapped[str] = mapped_column(String(32), nullable=False)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    fee_schedule: Mapped[str] = mapped_column(String(32), nullable=False)
    model_version: Mapped[str | None] = mapped_column(String(64), nullable=True)
    data_source: Mapped[str] = mapped_column(String(64), nullable=False)
    calendar_version_seq: Mapped[int | None] = mapped_column(
        ForeignKey("calendar_registry_versions.version_seq"), nullable=True
    )
    calendar_version_tag: Mapped[str | None] = mapped_column(String(64), nullable=True)
    calendar_mode: Mapped[str] = mapped_column(
        String(32), nullable=False, default="legacy_pre_0007", server_default="legacy_pre_0007"
    )
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False, default=_now)


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_id)
    account_id: Mapped[str | None] = mapped_column(ForeignKey("accounts.id"), nullable=True, index=True)
    actor: Mapped[str] = mapped_column(String(64), nullable=False)
    action: Mapped[str] = mapped_column(String(64), nullable=False)
    detail: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False, default=_now)


class ResearchRun(Base):
    __tablename__ = "research_runs"
    __table_args__ = (
        CheckConstraint(
            "run_type IN ('scanner', 'backtest', 'walk_forward', 'comparison')",
            name="ck_research_runs_type",
        ),
        CheckConstraint("status IN ('completed', 'failed')", name="ck_research_runs_status"),
        CheckConstraint("initial_cash > 0", name="ck_research_runs_initial_cash_pos"),
        CheckConstraint("fee_bps >= 0 AND slippage_bps >= 0", name="ck_research_runs_costs_nonneg"),
        CheckConstraint("trade_count >= 0", name="ck_research_runs_trade_count_nonneg"),
        Index("ix_research_runs_type_created", "run_type", "created_at"),
        *_cal_provenance_constraints("rr"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_id)
    run_type: Mapped[str] = mapped_column(String(24), nullable=False)
    strategy_code: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    strategy_category: Mapped[str] = mapped_column(String(48), nullable=False, default="")
    universe_mode: Mapped[str] = mapped_column(String(32), nullable=False, default="real_only")
    symbols_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    benchmark_symbol: Mapped[str | None] = mapped_column(String(48), nullable=True)
    timeframe: Mapped[str] = mapped_column(String(8), nullable=False, default="1d")
    start_date: Mapped[str | None] = mapped_column(String(16), nullable=True)
    end_date: Mapped[str | None] = mapped_column(String(16), nullable=True)
    initial_cash: Mapped[Decimal] = mapped_column(MONEY_NUMERIC, nullable=False, default=Decimal("1000000.00"))
    fee_bps: Mapped[Decimal] = mapped_column(PRICE_NUMERIC, nullable=False, default=Decimal("5.0000"))
    slippage_bps: Mapped[Decimal] = mapped_column(PRICE_NUMERIC, nullable=False, default=Decimal("5.0000"))
    parameters_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="completed")
    sample_sufficiency: Mapped[str] = mapped_column(String(32), nullable=False, default="SUFFICIENT")
    total_return_pct: Mapped[Decimal | None] = mapped_column(MONEY_NUMERIC, nullable=True)
    cagr_pct: Mapped[Decimal | None] = mapped_column(MONEY_NUMERIC, nullable=True)
    max_drawdown_pct: Mapped[Decimal | None] = mapped_column(MONEY_NUMERIC, nullable=True)
    sharpe_ratio: Mapped[Decimal | None] = mapped_column(PRICE_NUMERIC, nullable=True)
    sortino_ratio: Mapped[Decimal | None] = mapped_column(PRICE_NUMERIC, nullable=True)
    win_rate_pct: Mapped[Decimal | None] = mapped_column(MONEY_NUMERIC, nullable=True)
    profit_factor: Mapped[Decimal | None] = mapped_column(PRICE_NUMERIC, nullable=True)
    trade_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    summary_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    calendar_version_seq: Mapped[int | None] = mapped_column(
        ForeignKey("calendar_registry_versions.version_seq"), nullable=True
    )
    calendar_version_tag: Mapped[str | None] = mapped_column(String(64), nullable=True)
    calendar_mode: Mapped[str] = mapped_column(
        String(32), nullable=False, default="legacy_pre_0007", server_default="legacy_pre_0007"
    )
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False, default=_now)


class DailyRiskSession(Base):
    """Persisted Asia/Kolkata daily risk-session baseline and rolling daily exposure state."""

    __tablename__ = "daily_risk_sessions"
    __table_args__ = (
        UniqueConstraint("account_id", "session_date", name="uq_drs_account_session_date"),
        Index("ix_drs_account_date", "account_id", "session_date"),
        CheckConstraint("is_trading_day IN (0, 1)", name="ck_drs_is_trading_day"),
        CheckConstraint("session_start_equity > 0", name="ck_drs_start_equity_pos"),
        CheckConstraint("session_start_cash >= 0", name="ck_drs_start_cash_nonneg"),
        CheckConstraint("current_equity >= 0", name="ck_drs_cur_equity_nonneg"),
        CheckConstraint("peak_equity_snapshot > 0", name="ck_drs_peak_pos"),
        CheckConstraint("trading_costs >= 0", name="ck_drs_costs_nonneg"),
        CheckConstraint("daily_loss >= 0", name="ck_drs_daily_loss_nonneg"),
        CheckConstraint("daily_loss_limit > 0", name="ck_drs_loss_limit_pos"),
        CheckConstraint("daily_drawdown_pct >= 0", name="ck_drs_daily_dd_nonneg"),
        CheckConstraint("cumulative_drawdown_pct >= 0", name="ck_drs_cum_dd_nonneg"),
        CheckConstraint(
            "risk_status IN ('within_limits', 'daily_loss_breached', 'max_drawdown_breached', 'kill_switch_engaged')",
            name="ck_drs_risk_status",
        ),
        CheckConstraint("orders_count >= 0", name="ck_drs_orders_nonneg"),
        *_cal_provenance_constraints("drs"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_id)
    account_id: Mapped[str] = mapped_column(ForeignKey("accounts.id"), nullable=False, index=True)
    session_date: Mapped[date] = mapped_column(Date, nullable=False)
    session_timezone: Mapped[str] = mapped_column(
        String(32), nullable=False, default="Asia/Kolkata", server_default="Asia/Kolkata"
    )
    is_trading_day: Mapped[int] = mapped_column(Integer, nullable=False, default=1, server_default="1")
    session_start_equity: Mapped[Decimal] = mapped_column(MONEY_NUMERIC, nullable=False)
    session_start_cash: Mapped[Decimal] = mapped_column(MONEY_NUMERIC, nullable=False)
    current_equity: Mapped[Decimal] = mapped_column(MONEY_NUMERIC, nullable=False)
    peak_equity_snapshot: Mapped[Decimal] = mapped_column(MONEY_NUMERIC, nullable=False)
    realized_pnl: Mapped[Decimal] = mapped_column(
        MONEY_NUMERIC, nullable=False, default=Decimal("0.00"), server_default="0.00"
    )
    unrealized_pnl: Mapped[Decimal] = mapped_column(
        MONEY_NUMERIC, nullable=False, default=Decimal("0.00"), server_default="0.00"
    )
    trading_costs: Mapped[Decimal] = mapped_column(
        MONEY_NUMERIC, nullable=False, default=Decimal("0.00"), server_default="0.00"
    )
    daily_net_pnl: Mapped[Decimal] = mapped_column(
        MONEY_NUMERIC, nullable=False, default=Decimal("0.00"), server_default="0.00"
    )
    daily_loss: Mapped[Decimal] = mapped_column(
        MONEY_NUMERIC, nullable=False, default=Decimal("0.00"), server_default="0.00"
    )
    daily_loss_limit: Mapped[Decimal] = mapped_column(MONEY_NUMERIC, nullable=False)
    daily_drawdown_pct: Mapped[Decimal] = mapped_column(
        MONEY_NUMERIC, nullable=False, default=Decimal("0.00"), server_default="0.00"
    )
    cumulative_drawdown_pct: Mapped[Decimal] = mapped_column(
        MONEY_NUMERIC, nullable=False, default=Decimal("0.00"), server_default="0.00"
    )
    risk_status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="within_limits", server_default="within_limits"
    )
    orders_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    calendar_version_seq: Mapped[int | None] = mapped_column(
        ForeignKey("calendar_registry_versions.version_seq"), nullable=True
    )
    calendar_version_tag: Mapped[str | None] = mapped_column(String(64), nullable=True)
    calendar_mode: Mapped[str] = mapped_column(
        String(32), nullable=False, default="legacy_pre_0007", server_default="legacy_pre_0007"
    )
    initialized_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False, default=_now)
    last_calculated_at: Mapped[datetime] = mapped_column(
        UTCDateTime(), nullable=False, default=_now, onupdate=_now
    )


class DailyRiskPositionBaseline(Base):
    """Per-position opening mark-to-market snapshot carried into an Asia/Kolkata risk session."""

    __tablename__ = "daily_risk_position_baselines"
    __table_args__ = (
        UniqueConstraint("session_id", "position_id", name="uq_drpb_session_position"),
        CheckConstraint("start_quantity > 0", name="ck_drpb_qty_pos"),
        CheckConstraint("start_mark_price > 0", name="ck_drpb_mark_pos"),
        CheckConstraint("start_market_value >= 0", name="ck_drpb_mv_nonneg"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_id)
    session_id: Mapped[str] = mapped_column(
        ForeignKey("daily_risk_sessions.id"), nullable=False, index=True
    )
    position_id: Mapped[str] = mapped_column(
        ForeignKey("positions.id"), nullable=False, index=True
    )
    instrument_id: Mapped[str] = mapped_column(ForeignKey("instruments.id"), nullable=False)
    start_quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    start_mark_price: Mapped[Decimal] = mapped_column(PRICE_NUMERIC, nullable=False)
    start_market_value: Mapped[Decimal] = mapped_column(MONEY_NUMERIC, nullable=False)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False, default=_now)


class CalendarRegistryVersion(Base):
    """Immutable version snapshot metadata for the persisted NSE/BSE exchange calendar registry."""

    __tablename__ = "calendar_registry_versions"
    __table_args__ = (
        CheckConstraint("version_seq >= 1", name="ck_crv_seq_pos"),
        CheckConstraint("length(manifest_sha256) = 64", name="ck_crv_manifest_sha256_len"),
        CheckConstraint(
            "parent_version_seq IS NULL OR parent_version_seq < version_seq",
            name="ck_crv_parent_lt_seq",
        ),
        CheckConstraint(
            "rollback_of_version_seq IS NULL OR rollback_of_version_seq < version_seq",
            name="ck_crv_rollback_lt_seq",
        ),
    )

    version_seq: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False)
    version_tag: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    manifest_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    parent_version_seq: Mapped[int | None] = mapped_column(
        ForeignKey("calendar_registry_versions.version_seq"), nullable=True
    )
    rollback_of_version_seq: Mapped[int | None] = mapped_column(
        ForeignKey("calendar_registry_versions.version_seq"), nullable=True
    )
    notes: Mapped[str] = mapped_column(Text, nullable=False, default="", server_default="")
    created_by: Mapped[str] = mapped_column(String(64), nullable=False)
    source_summary: Mapped[str] = mapped_column(
        String(256), nullable=False, default="", server_default=""
    )
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False, default=_now)


class CalendarRegistryState(Base):
    """Single-row active version pointer for cross-process calendar resolution."""

    __tablename__ = "calendar_registry_state"
    __table_args__ = (
        CheckConstraint("singleton_id = 1", name="ck_cal_state_singleton"),
    )

    singleton_id: Mapped[int] = mapped_column(
        Integer, primary_key=True, autoincrement=False, default=1, server_default="1"
    )
    active_version_seq: Mapped[int] = mapped_column(
        ForeignKey("calendar_registry_versions.version_seq"), nullable=False, index=True
    )
    activated_by: Mapped[str] = mapped_column(String(64), nullable=False)
    activated_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False, default=_now)
    activation_reason: Mapped[str] = mapped_column(
        Text, nullable=False, default="", server_default=""
    )


class CalendarSessionOverride(Base):
    """Immutable session override claim (closure, Muhurat, weekend special session, or unverified window)."""

    __tablename__ = "exchange_session_overrides"
    __table_args__ = (
        UniqueConstraint("id", "exchange", "session_date", name="uq_eso_id_exch_date"),
        Index("ix_eso_exch_date", "exchange", "session_date"),
        Index("ix_eso_ver_status", "verification_status", "exchange"),
        CheckConstraint("exchange IN ('NSE', 'BSE')", name="ck_eso_real_exchange"),
        CheckConstraint(
            "session_type IN ('normal', 'closed_holiday', 'weekend_closed', 'special_weekend', 'muhurat', 'unverified_window')",
            name="ck_eso_session_type",
        ),
        CheckConstraint("is_open IN (0, 1)", name="ck_eso_is_open"),
        CheckConstraint(
            "verification_status IN ('verified', 'unverified')",
            name="ck_eso_ver_status",
        ),
        CheckConstraint(
            "session_type != 'unverified_window' OR (is_open = 1 AND verification_status = 'unverified')",
            name="ck_eso_unverified_window_rule",
        ),
        CheckConstraint(
            "source_sha256 IS NULL OR length(source_sha256) = 64",
            name="ck_eso_sha256_len",
        ),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_id)
    introduced_in_version_seq: Mapped[int] = mapped_column(
        ForeignKey("calendar_registry_versions.version_seq"), nullable=False, index=True
    )
    exchange: Mapped[str] = mapped_column(String(16), nullable=False)
    session_date: Mapped[date] = mapped_column(Date, nullable=False)
    session_type: Mapped[str] = mapped_column(String(32), nullable=False)
    is_open: Mapped[int] = mapped_column(Integer, nullable=False)
    verification_status: Mapped[str] = mapped_column(String(16), nullable=False)
    circular_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    source_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    source_publication_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    source_sha256: Mapped[str | None] = mapped_column(String(64), nullable=True)
    evidence_notes: Mapped[str] = mapped_column(
        Text, nullable=False, default="", server_default=""
    )
    verified_by: Mapped[str | None] = mapped_column(String(64), nullable=True)
    verified_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    created_by: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False, default=_now)


class CalendarSessionWindow(Base):
    """Immutable Asia/Kolkata intraday session window linked to an exchange session override."""

    __tablename__ = "exchange_session_windows"
    __table_args__ = (
        ForeignKeyConstraint(
            ["override_id", "exchange", "session_date"],
            [
                "exchange_session_overrides.id",
                "exchange_session_overrides.exchange",
                "exchange_session_overrides.session_date",
            ],
            name="fk_esw_override_exch_date",
        ),
        UniqueConstraint("override_id", "window_seq", name="uq_esw_override_seq"),
        Index("ix_esw_exch_date", "exchange", "session_date"),
        CheckConstraint("exchange IN ('NSE', 'BSE')", name="ck_esw_real_exchange"),
        CheckConstraint("window_seq >= 1", name="ck_esw_seq_pos"),
        CheckConstraint(
            "window_type IN ('block_deal', 'pre_open', 'normal', 'closing', 'post_close')",
            name="ck_esw_window_type",
        ),
        CheckConstraint(
            "length(open_time_ist) = 8 AND length(close_time_ist) = 8 AND open_time_ist < close_time_ist",
            name="ck_esw_time_order",
        ),
        CheckConstraint(
            "session_site IS NULL OR session_site IN ('PR', 'DR')",
            name="ck_esw_site",
        ),
        CheckConstraint(
            "verification_status IN ('verified', 'unverified')",
            name="ck_esw_ver_status",
        ),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_id)
    override_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    introduced_in_version_seq: Mapped[int] = mapped_column(
        ForeignKey("calendar_registry_versions.version_seq"), nullable=False, index=True
    )
    exchange: Mapped[str] = mapped_column(String(16), nullable=False)
    session_date: Mapped[date] = mapped_column(Date, nullable=False)
    window_seq: Mapped[int] = mapped_column(Integer, nullable=False)
    window_type: Mapped[str] = mapped_column(String(24), nullable=False)
    open_time_ist: Mapped[str] = mapped_column(String(8), nullable=False)
    close_time_ist: Mapped[str] = mapped_column(String(8), nullable=False)
    session_site: Mapped[str | None] = mapped_column(String(16), nullable=True)
    verification_status: Mapped[str] = mapped_column(String(16), nullable=False)
    notes: Mapped[str] = mapped_column(Text, nullable=False, default="", server_default="")
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False, default=_now)


class CalendarVersionOverride(Base):
    """Immutable version-snapshot override membership and supersession lineage."""

    __tablename__ = "calendar_version_overrides"
    __table_args__ = (
        ForeignKeyConstraint(
            ["override_id", "exchange", "session_date"],
            [
                "exchange_session_overrides.id",
                "exchange_session_overrides.exchange",
                "exchange_session_overrides.session_date",
            ],
            name="fk_cvo_override_exch_date",
        ),
        UniqueConstraint("version_seq", "override_id", name="uq_cvo_ver_override"),
        UniqueConstraint("version_seq", "exchange", "session_date", name="uq_cvo_ver_exch_date"),
        Index("ix_cvo_ver_exch_date", "version_seq", "exchange", "session_date"),
        CheckConstraint("exchange IN ('NSE', 'BSE')", name="ck_cvo_real_exchange"),
        CheckConstraint(
            "supersedes_override_id IS NULL OR supersedes_override_id != override_id",
            name="ck_cvo_no_self_supersede",
        ),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_id)
    version_seq: Mapped[int] = mapped_column(
        ForeignKey("calendar_registry_versions.version_seq"), nullable=False, index=True
    )
    override_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    exchange: Mapped[str] = mapped_column(String(16), nullable=False)
    session_date: Mapped[date] = mapped_column(Date, nullable=False)
    supersedes_override_id: Mapped[str | None] = mapped_column(
        ForeignKey("exchange_session_overrides.id"), nullable=True
    )
    change_reason: Mapped[str] = mapped_column(
        Text, nullable=False, default="", server_default=""
    )
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False, default=_now)


class ExchangeCalendarCoverage(Base):
    """Immutable per-version, per-exchange, per-year coverage status and attestation."""

    __tablename__ = "exchange_calendar_coverage"
    __table_args__ = (
        UniqueConstraint("version_seq", "exchange", "year", name="uq_ecc_ver_exch_year"),
        Index("ix_ecc_ver_exch", "version_seq", "exchange"),
        CheckConstraint("exchange IN ('NSE', 'BSE')", name="ck_ecc_real_exchange"),
        CheckConstraint("year >= 1990 AND year <= 2100", name="ck_ecc_year_bounds"),
        CheckConstraint(
            "coverage_status IN ('unverified', 'partial', 'complete')",
            name="ck_ecc_status",
        ),
        CheckConstraint(
            "(coverage_start_date IS NULL AND coverage_end_date IS NULL) OR "
            "(coverage_start_date IS NOT NULL AND coverage_end_date IS NOT NULL AND coverage_start_date <= coverage_end_date)",
            name="ck_ecc_date_bounds",
        ),
        CheckConstraint(
            "annual_source_sha256 IS NULL OR length(annual_source_sha256) = 64",
            name="ck_ecc_sha256_len",
        ),
        CheckConstraint(
            "coverage_status != 'complete' OR ("
            "coverage_start_date IS NOT NULL AND coverage_end_date IS NOT NULL "
            "AND annual_circular_id IS NOT NULL AND length(annual_circular_id) > 0 "
            "AND annual_source_sha256 IS NOT NULL AND length(annual_source_sha256) = 64 "
            "AND verified_by IS NOT NULL AND length(verified_by) > 0 "
            "AND verified_at IS NOT NULL"
            ")",
            name="ck_ecc_complete_attestation",
        ),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_id)
    version_seq: Mapped[int] = mapped_column(
        ForeignKey("calendar_registry_versions.version_seq"), nullable=False, index=True
    )
    exchange: Mapped[str] = mapped_column(String(16), nullable=False)
    year: Mapped[int] = mapped_column(Integer, nullable=False)
    coverage_status: Mapped[str] = mapped_column(String(16), nullable=False)
    coverage_start_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    coverage_end_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    annual_circular_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    annual_source_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    annual_source_sha256: Mapped[str | None] = mapped_column(String(64), nullable=True)
    verified_by: Mapped[str | None] = mapped_column(String(64), nullable=True)
    verified_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    notes: Mapped[str] = mapped_column(Text, nullable=False, default="", server_default="")
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False, default=_now)


class CalendarRegistryAuditLog(Base):
    """Append-only audit trail of registry version creation, activation, rollback, and changes."""

    __tablename__ = "calendar_registry_audit_logs"
    __table_args__ = (
        Index("ix_cal_audit_created", "created_at"),
        CheckConstraint(
            "action IN ('version_created', 'version_activated', 'version_rollback', "
            "'override_recorded', 'coverage_updated', 'seed_initialized')",
            name="ck_cal_audit_action",
        ),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_id)
    version_seq: Mapped[int | None] = mapped_column(
        ForeignKey("calendar_registry_versions.version_seq"), nullable=True, index=True
    )
    actor: Mapped[str] = mapped_column(String(64), nullable=False)
    action: Mapped[str] = mapped_column(String(48), nullable=False)
    detail: Mapped[str] = mapped_column(Text, nullable=False)
    payload_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}", server_default="{}")
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False, default=_now)


def _reject_orm_update(_mapper, _connection, target) -> None:
    raise CalendarDomainError(
        f"ORM UPDATE forbidden on immutable calendar registry model {type(target).__name__}.",
        error_code="calendar_immutability_violation",
    )


def _reject_orm_delete(_mapper, _connection, target) -> None:
    raise CalendarDomainError(
        f"ORM DELETE forbidden on calendar registry model {type(target).__name__}.",
        error_code="calendar_immutability_violation",
    )


for _imm_cls in (
    CalendarRegistryVersion,
    CalendarSessionOverride,
    CalendarSessionWindow,
    CalendarVersionOverride,
    ExchangeCalendarCoverage,
    CalendarRegistryAuditLog,
):
    event.listen(_imm_cls, "before_update", _reject_orm_update)
    event.listen(_imm_cls, "before_delete", _reject_orm_delete)

event.listen(CalendarRegistryState, "before_delete", _reject_orm_delete)
