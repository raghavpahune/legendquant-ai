"""Central approval for a new long entry.

Configured fractions are account settings. They are not a universal safe level.

Daily loss formula:
    daily_net_pnl = daily_realized_pnl + daily_unrealized_pnl - daily_trading_costs
    daily_loss = max(0, -daily_net_pnl)
    daily_limit = daily_start_equity * max_daily_loss_fraction

Where `daily_start_equity` resets at each Asia/Kolkata calendar date boundary to the
account's total equity (cash plus mark-to-market open position value), while the
account's `peak_equity` high-water mark is preserved across session boundaries so
cumulative drawdown never resets when a new trading day starts.
"""

from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import date, timezone
from decimal import Decimal

from app.core.money import fee_cash, floor_units, money, price, to_decimal
from app.execution.costs import CostSchedule
from app.market_data.quality import parse_timestamp


def make_signal_id(
    strategy_code: str,
    symbol: str,
    exchange: str,
    timeframe: str,
    bar_time: str,
) -> str:
    """Create a stable canonical identity for a signal across timezone representations."""
    utc_time = parse_timestamp(bar_time).astimezone(timezone.utc).isoformat()
    return "|".join(
        [
            strategy_code.strip(),
            symbol.strip().upper(),
            exchange.strip().upper(),
            timeframe.strip(),
            utc_time,
        ]
    )


def make_order_id(signal_id: str, side: str) -> str:
    """Create a deterministic order submission identity tied to a signal and side."""
    return f"{signal_id}|{side.strip().lower()}"


@dataclass(frozen=True)
class RiskLimits:
    risk_fraction: Decimal
    stop_fraction: Decimal
    max_daily_loss_fraction: Decimal
    max_drawdown_fraction: Decimal
    max_open_positions: int
    max_orders_per_run: int
    kill_switch: bool

    def __post_init__(self) -> None:
        risk_f = to_decimal(self.risk_fraction, name="risk_fraction")
        stop_f = to_decimal(self.stop_fraction, name="stop_fraction")
        daily_f = to_decimal(self.max_daily_loss_fraction, name="max_daily_loss_fraction")
        dd_f = to_decimal(self.max_drawdown_fraction, name="max_drawdown_fraction")

        if not (Decimal("0") < risk_f <= Decimal("1")):
            raise ValueError(f"risk_fraction must be in (0, 1], got {risk_f}")
        if not (Decimal("0") < stop_f < Decimal("1")):
            raise ValueError(f"stop_fraction must be in (0, 1), got {stop_f}")
        if not (Decimal("0") < daily_f <= Decimal("1")):
            raise ValueError(f"max_daily_loss_fraction must be in (0, 1], got {daily_f}")
        if not (Decimal("0") < dd_f <= Decimal("1")):
            raise ValueError(f"max_drawdown_fraction must be in (0, 1], got {dd_f}")
        if isinstance(self.max_open_positions, bool) or self.max_open_positions < 1:
            raise ValueError("max_open_positions must be an integer >= 1")
        if isinstance(self.max_orders_per_run, bool) or self.max_orders_per_run < 1:
            raise ValueError("max_orders_per_run must be an integer >= 1")
        if not isinstance(self.kill_switch, bool):
            raise TypeError("kill_switch must be a boolean")

    @classmethod
    def demo_defaults(cls) -> "RiskLimits":
        return cls(
            risk_fraction=Decimal("0.01"),
            stop_fraction=Decimal("0.02"),
            max_daily_loss_fraction=Decimal("0.02"),
            max_drawdown_fraction=Decimal("0.10"),
            max_open_positions=3,
            max_orders_per_run=10,
            kill_switch=False,
        )


@dataclass
class RiskState:
    """Persistent risk tracking for an account or simulation run."""

    initial_cash: Decimal
    peak_equity: Decimal
    session_date: date | None = None
    session_start_equity: Decimal = Decimal("0.00")
    daily_realized_pnl: Decimal = Decimal("0.00")
    daily_unrealized_pnl: Decimal = Decimal("0.00")
    daily_costs: Decimal = Decimal("0.00")
    seen_signals: set[str] = field(default_factory=set)
    submitted_orders: set[str] = field(default_factory=set)

    @classmethod
    def for_initial_cash(
        cls,
        initial_cash: Decimal,
        *,
        seen_signals: Iterable[str] | None = None,
        submitted_orders: Iterable[str] | None = None,
    ) -> "RiskState":
        init = money(initial_cash, allow_negative=False)
        if init <= 0:
            raise ValueError(f"initial_cash must be positive, got {init}")
        return cls(
            initial_cash=init,
            peak_equity=init,
            session_start_equity=init,
            seen_signals=set(seen_signals or ()),
            submitted_orders=set(submitted_orders or ()),
        )

    def sync_bar(self, bar_time: str, current_equity: Decimal) -> None:
        """Reset daily P&L baseline on Asia/Kolkata date change; keep high-water mark."""
        eq = money(current_equity)
        bar_date = parse_timestamp(bar_time).date()
        if self.session_date is None or bar_date != self.session_date:
            self.session_date = bar_date
            self.session_start_equity = eq
            self.daily_realized_pnl = Decimal("0.00")
            self.daily_unrealized_pnl = Decimal("0.00")
            self.daily_costs = Decimal("0.00")
        if eq > self.peak_equity:
            self.peak_equity = eq

    def record_equity(self, current_equity: Decimal) -> None:
        eq = money(current_equity)
        if eq > self.peak_equity:
            self.peak_equity = eq


@dataclass(frozen=True)
class EntryApproval:
    approved: bool
    reason: str
    quantity: int
    reference_price: Decimal
    stop_price: Decimal
    potential_loss: Decimal
    risk_budget: Decimal


def approve_long_entry(
    *,
    signal_close: Decimal,
    cash: Decimal,
    equity: Decimal,
    initial_cash: Decimal,
    realized_pnl: Decimal = Decimal("0.00"),
    open_positions: int = 0,
    orders_sent: int = 0,
    data_ok: bool = True,
    duplicate: bool = False,
    limits: RiskLimits,
    costs: CostSchedule,
    peak_equity: Decimal | None = None,
    daily_start_equity: Decimal | None = None,
    unrealized_pnl: Decimal = Decimal("0.00"),
    trading_costs: Decimal = Decimal("0.00"),
    duplicate_bar: bool = False,
    duplicate_signal: bool = False,
    duplicate_order: bool = False,
    requested_quantity: int | None = None,
) -> EntryApproval:
    init_cash = to_decimal(initial_cash, name="initial_cash")
    if init_cash <= 0:
        raise ValueError(f"initial_cash must be positive, got {init_cash}")

    slip_bps = to_decimal(costs.slippage_bps, name="slippage_bps")
    fee_bps = to_decimal(costs.fee_bps, name="fee_bps")
    if slip_bps < 0:
        raise ValueError(f"slippage_bps cannot be negative, got {slip_bps}")
    if fee_bps < 0:
        raise ValueError(f"fee_bps cannot be negative, got {fee_bps}")

    cash_val = to_decimal(cash, name="cash")
    equity_val = to_decimal(equity, name="equity")
    sig_close = to_decimal(signal_close, name="signal_close")
    daily_realized = to_decimal(realized_pnl, name="realized_pnl")
    daily_unrealized = to_decimal(unrealized_pnl, name="unrealized_pnl")
    daily_cost_val = to_decimal(trading_costs, name="trading_costs")
    if daily_cost_val < 0:
        raise ValueError(f"trading_costs cannot be negative, got {daily_cost_val}")

    if isinstance(open_positions, bool) or open_positions < 0:
        raise ValueError("open_positions must be an integer >= 0")
    if isinstance(orders_sent, bool) or orders_sent < 0:
        raise ValueError("orders_sent must be an integer >= 0")
    if requested_quantity is not None and isinstance(requested_quantity, bool):
        raise TypeError("requested_quantity must be an integer or None")

    budget = money(init_cash * limits.risk_fraction, allow_negative=False)

    if sig_close <= 0:
        return EntryApproval(
            approved=False,
            reason="entry price must be positive",
            quantity=0,
            reference_price=Decimal("0.0000"),
            stop_price=Decimal("0.0000"),
            potential_loss=Decimal("0.00"),
            risk_budget=budget,
        )

    reference = price(sig_close * (Decimal(1) + slip_bps / Decimal("10000")))
    stop = price(reference * (Decimal(1) - limits.stop_fraction))
    distance = reference - stop

    if requested_quantity is not None:
        quantity = requested_quantity if requested_quantity > 0 else 0
    else:
        quantity = floor_units(budget, distance) if distance > 0 else 0

    potential = money(distance * Decimal(quantity)) if quantity > 0 and distance > 0 else Decimal("0.00")
    planned_cost = Decimal("0.00")
    if quantity > 0:
        planned_notional = money(reference * Decimal(quantity), allow_negative=False)
        planned_cost = planned_notional + fee_cash(planned_notional, fee_bps)

    peak_candidate = (
        to_decimal(peak_equity, name="peak_equity") if peak_equity is not None else init_cash
    )
    peak = max(init_cash, equity_val, peak_candidate)
    drawdown = (peak - equity_val) / peak if peak > 0 else Decimal("0")

    daily_baseline = (
        to_decimal(daily_start_equity, name="daily_start_equity")
        if daily_start_equity is not None
        else init_cash
    )
    if daily_baseline <= 0:
        raise ValueError(f"daily_start_equity must be positive, got {daily_baseline}")

    daily_net_pnl = daily_realized + daily_unrealized - daily_cost_val
    daily_loss = -daily_net_pnl if daily_net_pnl < 0 else Decimal("0.00")
    daily_limit = daily_baseline * limits.max_daily_loss_fraction

    reason = "approved"
    approved = True
    if limits.kill_switch:
        approved, reason = False, "kill switch is engaged"
    elif not data_ok:
        approved, reason = False, "data quality blocked a new entry"
    elif duplicate_bar:
        approved, reason = False, "duplicate bar detected for this timestamp"
    elif duplicate_signal or duplicate:
        approved, reason = False, "duplicate signal already has an entry evaluation"
    elif duplicate_order:
        approved, reason = False, "duplicate order submission blocked"
    elif open_positions >= limits.max_open_positions:
        approved, reason = False, "maximum open positions reached"
    elif orders_sent >= limits.max_orders_per_run:
        approved, reason = False, "maximum order count reached"
    elif daily_loss >= daily_limit:
        approved, reason = False, "maximum daily loss reached"
    elif drawdown >= limits.max_drawdown_fraction:
        approved, reason = False, "maximum drawdown reached"
    elif requested_quantity is not None and requested_quantity <= 0:
        approved, reason = False, "quantity must be positive"
    elif distance <= 0 or stop >= reference:
        approved, reason = False, "invalid stop-loss: stop must be below entry"
    elif quantity < 1:
        approved, reason = False, "position size rounded to zero"
    elif potential > budget:
        approved, reason = False, "potential loss exceeds the risk budget"
    elif planned_cost > cash_val:
        approved, reason = False, "buying power cannot fund the planned entry"

    if not approved:
        quantity = 0
        potential = Decimal("0.00")

    return EntryApproval(
        approved=approved,
        reason=reason,
        quantity=quantity,
        reference_price=reference,
        stop_price=stop,
        potential_loss=potential,
        risk_budget=budget,
    )
