"""Paper-trading walk of one long-only sample strategy.

Execution rules, in strict chronological bar order using only data available at each bar:

1. Signals are evaluated at bar close using an O(PERIOD) rolling window (no lookahead).
2. Risk must approve an entry before an order is queued. A rejection emits no order.
3. An approved buy is a market order capped at the slippage-adjusted signal close.
   It attempts to fill at the next bar's open. If that open, after buy slippage,
   exceeds the price cap, the order is rejected.
4. Both entries and exits are bounded by `bar.volume * volume_participation`.
   Zero available volume prevents any fill on that bar; partial fills leave the
   unfilled buy remainder cancelled at the open, while partial exits keep remaining
   shares open and scheduled to finish exiting on subsequent bars.
5. Protective stop-loss is `fill * (1 - stop_fraction)`. Optional profit target is
   `fill * (1 + target_fraction)`.
6. Gap priority at the open:
   - If `bar.open <= stop_price`: `stop_gap` exits at `bar.open`.
   - Else if `target_price` configured and `bar.open >= target_price`: `target_gap` exits at `bar.open`.
   - Else if an exit was scheduled from the prior bar: executes at `bar.open`.
7. Conservative intrabar ambiguity rule:
   OHLC candles do not disclose whether high or low occurred first. If a candle crosses
   both `stop_price` (`bar.low <= stop_price`) and `target_price` (`bar.high >= target_price`),
   this simulator assumes the adversarial protective stop triggers before the target.
8. A close below SMA schedules `sma_exit` for the next bar's open unless already exited.
9. Same-bar re-entry is blocked whenever an exit fill occurs on a candle.
10. Pending orders remaining after the final bar expire explicitly (`status="expired"`).
    Open positions remaining after the final bar stay open and are marked to the last close.

The sample strategy is experimental. DEMO_V1 costs are synthetic.
"""

from collections import deque
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal, ROUND_FLOOR

from app.core.money import fee_cash, money, price, to_decimal
from app.execution.costs import DEMO_V1, CostSchedule
from app.market_data.bars import Bar
from app.market_data.quality import parse_timestamp, series_issues
from app.risk.engine import (
    EntryApproval,
    RiskLimits,
    RiskState,
    approve_long_entry,
    make_order_id,
    make_signal_id,
)
from app.strategies.sample_sma import PERIOD, STRATEGY_CODE, bullish_cross, close_below_average


def _slip(raw: Decimal, bps: Decimal, side: str) -> Decimal:
    sign = Decimal(1) if side == "buy" else Decimal(-1)
    return price(raw * (Decimal(1) + sign * bps / Decimal("10000")))


def _volume_cap(volume: int, participation: Decimal) -> int:
    if volume <= 0:
        return 0
    return int((Decimal(volume) * participation).to_integral_value(rounding=ROUND_FLOOR))


@dataclass
class SimOrder:
    side: str
    order_type: str
    requested_quantity: int
    filled_quantity: int
    status: str
    reason: str
    limit_price: str | None
    signal_time: str
    stop_price: str | None = None
    fill_price: str | None = None
    fill_time: str | None = None
    fees: str = "0.00"
    slippage: str = "0.00"


@dataclass
class RiskEvent:
    signal_time: str
    verdict: str
    reason: str
    quantity: int
    potential_loss: str


@dataclass
class CompletedTrade:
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


@dataclass
class OpenPosition:
    signal_time: str
    entry_time: str
    entry_price: Decimal
    approved_quantity: int
    initial_quantity: int
    quantity: int
    remaining_entry_notional: Decimal
    remaining_entry_fee: Decimal
    remaining_entry_slippage: Decimal
    stop_price: Decimal
    target_price: Decimal | None
    day_mark_price: Decimal


@dataclass
class SimulationResult:
    strategy_code: str
    trades: list[CompletedTrade] = field(default_factory=list)
    orders: list[SimOrder] = field(default_factory=list)
    risk_events: list[RiskEvent] = field(default_factory=list)
    ending_cash: Decimal = Decimal("0.00")
    available_cash: Decimal = Decimal("0.00")
    data_issues: list[str] = field(default_factory=list)
    open_quantity: int = 0
    open_position_count: int = 0
    average_entry_price: Decimal | None = None
    current_market_price: Decimal | None = None
    stop_loss_price: Decimal | None = None
    target_price: Decimal | None = None
    unrealized_pnl: Decimal = Decimal("0.00")
    realized_pnl: Decimal = Decimal("0.00")
    total_equity: Decimal = Decimal("0.00")
    peak_equity: Decimal = Decimal("0.00")
    entry_order_count: int = 0
    exit_order_count: int = 0
    rejected_order_count: int = 0
    expired_order_count: int = 0
    partial_order_count: int = 0
    total_fees: Decimal = Decimal("0.00")
    total_slippage: Decimal = Decimal("0.00")


def _affordable(cash: Decimal, fill: Decimal, fee_bps: Decimal) -> int:
    unit = fill * (Decimal(1) + fee_bps / Decimal("10000"))
    if unit <= 0 or cash <= 0:
        return 0
    return int((cash / unit).to_integral_value(rounding=ROUND_FLOOR))


def simulate(
    bars: list[Bar],
    *,
    limits: RiskLimits | None = None,
    costs: CostSchedule = DEMO_V1,
    initial_cash: Decimal = Decimal("1000000"),
    volume_participation: Decimal = Decimal("1.0"),
    target_fraction: Decimal | None = None,
    seen_signals: Iterable[str] | None = None,
    submitted_orders: Iterable[str] | None = None,
    holidays: Iterable[date] | None = None,
    check_missing_sessions: bool = True,
    extra_data_issues: Iterable[str] | None = None,
) -> SimulationResult:
    limits = limits or RiskLimits.demo_defaults()
    init_cash = money(initial_cash, allow_negative=False)
    if init_cash <= 0:
        raise ValueError(f"initial_cash must be positive, got {init_cash}")

    vol_part = to_decimal(volume_participation, name="volume_participation")
    if not (Decimal("0") < vol_part <= Decimal("1")):
        raise ValueError(f"volume_participation must be in (0, 1], got {vol_part}")

    target_frac: Decimal | None = None
    if target_fraction is not None:
        target_frac = to_decimal(target_fraction, name="target_fraction")
        if target_frac <= 0:
            raise ValueError(f"target_fraction must be positive, got {target_frac}")

    slip_bps = to_decimal(costs.slippage_bps, name="slippage_bps")
    fee_bps = to_decimal(costs.fee_bps, name="fee_bps")

    issues = series_issues(
        bars,
        holidays=holidays,
        check_missing_sessions=check_missing_sessions,
    )
    if extra_data_issues is not None:
        for raw_issue in extra_data_issues:
            issue = str(raw_issue).strip()
            if issue and issue not in issues:
                issues.append(issue)
    data_ok = not issues

    cash = init_cash
    realized = Decimal("0.00")
    total_fees = Decimal("0.00")
    total_slippage = Decimal("0.00")
    position: OpenPosition | None = None
    pending: EntryApproval | None = None
    pending_signal_time = ""
    pending_exit_reason: str | None = None
    orders_sent = 0
    last_close: Decimal | None = None

    risk_state = RiskState.for_initial_cash(
        init_cash,
        seen_signals=seen_signals,
        submitted_orders=submitted_orders,
    )
    window: deque[Bar] = deque(maxlen=PERIOD + 1)

    result = SimulationResult(
        strategy_code=STRATEGY_CODE,
        ending_cash=cash,
        available_cash=cash,
        total_equity=cash,
        peak_equity=init_cash,
        data_issues=issues,
    )

    def _record_order(order: SimOrder) -> None:
        nonlocal total_fees, total_slippage
        result.orders.append(order)
        if order.side == "buy":
            result.entry_order_count += 1
        elif order.side == "sell":
            result.exit_order_count += 1
        if order.status == "rejected":
            result.rejected_order_count += 1
        elif order.status == "expired":
            result.expired_order_count += 1
        elif order.status == "partial":
            result.partial_order_count += 1
        total_fees = money(total_fees + Decimal(order.fees))
        total_slippage = money(total_slippage + Decimal(order.slippage))

    def _attempt_close(bar: Bar, raw: Decimal, reason: str) -> bool:
        """Attempt full or partial exit bounded by bar volume participation.

        Returns True if at least 1 share exited on this bar.
        """
        nonlocal cash, realized, position, pending_exit_reason
        assert position is not None

        req_qty = position.quantity
        max_sell = _volume_cap(bar.volume, vol_part)
        fill_qty = min(req_qty, max_sell)

        if fill_qty < 1:
            pending_exit_reason = reason
            return False

        fill = _slip(raw, slip_bps, "sell")
        exit_notional = money(fill * Decimal(fill_qty), allow_negative=False)
        exit_fee = fee_cash(exit_notional, fee_bps)
        exit_slip = money(abs(fill - raw) * Decimal(fill_qty), allow_negative=False)

        if fill_qty == position.quantity:
            alloc_notional = position.remaining_entry_notional
            alloc_entry_fee = position.remaining_entry_fee
            alloc_entry_slip = position.remaining_entry_slippage
        else:
            ratio = Decimal(fill_qty) / Decimal(position.quantity)
            alloc_notional = money(position.remaining_entry_notional * ratio, allow_negative=False)
            alloc_entry_fee = money(position.remaining_entry_fee * ratio, allow_negative=False)
            alloc_entry_slip = money(position.remaining_entry_slippage * ratio, allow_negative=False)
            position.remaining_entry_notional -= alloc_notional
            position.remaining_entry_fee -= alloc_entry_fee
            position.remaining_entry_slippage -= alloc_entry_slip

        gross = exit_notional - alloc_notional
        fees = alloc_entry_fee + exit_fee
        net = gross - fees
        cash = money(cash + exit_notional - exit_fee)
        realized = money(realized + net)
        total_slip = money(alloc_entry_slip + exit_slip, allow_negative=False)

        today_price_pnl = money((fill - position.day_mark_price) * Decimal(fill_qty))
        risk_state.daily_realized_pnl = money(risk_state.daily_realized_pnl + today_price_pnl)
        risk_state.daily_costs = money(risk_state.daily_costs + exit_fee, allow_negative=False)

        partial_note = (
            f"filled {position.initial_quantity} shares, exited {fill_qty} shares"
            if fill_qty < position.initial_quantity or position.initial_quantity < position.approved_quantity
            else f"filled {fill_qty} shares"
        )
        explanation = (
            f"Experimental rule {STRATEGY_CODE}. Not a published investor system. "
            f"Aggregator mode is independent: one strategy ran, so there was no second opinion. "
            f"Signal {position.signal_time}: the close crossed above SMA({PERIOD}) and volume "
            f"exceeded its {PERIOD}-bar average. "
            f"Risk approved {position.approved_quantity} shares ({partial_note}) using "
            f"{limits.risk_fraction} of starting cash and a {limits.stop_fraction} stop from the fill. "
            f"Exit {reason} at {bar.bar_time}. "
            f"Costs use {costs.code}. {costs.note} "
            f"No probability is attached because this rule is not calibrated."
        )
        result.trades.append(
            CompletedTrade(
                signal_time=position.signal_time,
                entry_time=position.entry_time,
                entry_price=str(position.entry_price),
                exit_time=bar.bar_time,
                exit_price=str(fill),
                quantity=fill_qty,
                stop_price=str(position.stop_price),
                fees=str(fees),
                slippage=str(total_slip),
                gross_pnl=str(gross),
                net_pnl=str(net),
                exit_reason=reason,
                explanation=explanation,
                fee_schedule=costs.code,
            )
        )

        is_partial = fill_qty < req_qty
        order_type = "stop" if reason.startswith("stop") else ("limit" if reason.startswith("target") else "market")
        _record_order(
            SimOrder(
                side="sell",
                order_type=order_type,
                requested_quantity=req_qty,
                filled_quantity=fill_qty,
                status="partial" if is_partial else "filled",
                reason="partial exit; remaining shares stay open" if is_partial else reason,
                limit_price=str(position.target_price) if reason.startswith("target") and position.target_price is not None else None,
                stop_price=str(position.stop_price) if reason.startswith("stop") else None,
                signal_time=position.signal_time,
                fill_price=str(fill),
                fill_time=bar.bar_time,
                fees=str(exit_fee),
                slippage=str(exit_slip),
            )
        )

        position.quantity -= fill_qty
        if position.quantity == 0:
            position = None
            pending_exit_reason = None
        else:
            pending_exit_reason = reason
        return True

    for bar in bars:
        bar_finite = (
            bar.open.is_finite()
            and bar.high.is_finite()
            and bar.low.is_finite()
            and bar.close.is_finite()
        )
        if not bar_finite:
            continue

        window.append(bar)
        bar_capacity = _volume_cap(bar.volume, vol_part)
        mark_ref = last_close if last_close is not None else (position.entry_price if position else Decimal("0"))
        opening_mtm = money(mark_ref * Decimal(position.quantity)) if position is not None else Decimal("0.00")
        opening_equity = money(cash + opening_mtm)
        prev_session_date = risk_state.session_date
        try:
            risk_state.sync_bar(bar.bar_time, opening_equity)
        except ValueError:
            pass
        if position is not None and prev_session_date != risk_state.session_date and last_close is not None:
            position.day_mark_price = last_close

        exited_this_bar = False

        if position is not None:
            if bar.open <= position.stop_price:
                exited_this_bar = _attempt_close(bar, bar.open, "stop_gap")
            elif position.target_price is not None and bar.open >= position.target_price:
                exited_this_bar = _attempt_close(bar, bar.open, "target_gap")
            elif pending_exit_reason is not None:
                exited_this_bar = _attempt_close(bar, bar.open, pending_exit_reason)

        elif pending is not None and position is None:
            fill = _slip(bar.open, slip_bps, "buy")
            approval = pending
            if fill > approval.reference_price:
                _record_order(
                    SimOrder(
                        side="buy",
                        order_type="market_cap",
                        requested_quantity=approval.quantity,
                        filled_quantity=0,
                        status="rejected",
                        reason="next open was above the price cap set at the signal",
                        limit_price=str(approval.reference_price),
                        signal_time=pending_signal_time,
                    )
                )
            else:
                max_buy = bar_capacity
                room = _affordable(cash, fill, fee_bps)
                filled = min(approval.quantity, max_buy, room)
                if filled < 1:
                    _record_order(
                        SimOrder(
                            side="buy",
                            order_type="market_cap",
                            requested_quantity=approval.quantity,
                            filled_quantity=0,
                            status="rejected",
                            reason="the open could not fund or fill any shares",
                            limit_price=str(approval.reference_price),
                            signal_time=pending_signal_time,
                        )
                    )
                else:
                    bar_capacity = max(0, bar_capacity - filled)
                    notional = money(fill * Decimal(filled), allow_negative=False)
                    entry_fee = fee_cash(notional, fee_bps)
                    entry_slip = money(abs(fill - bar.open) * Decimal(filled), allow_negative=False)
                    cash = money(cash - notional - entry_fee)
                    risk_state.daily_costs = money(
                        risk_state.daily_costs + entry_fee, allow_negative=False
                    )
                    status = "filled" if filled == approval.quantity else "partial"
                    reason = "filled"
                    if filled < approval.quantity:
                        reason = "partial fill; unfilled remainder cancelled at the open"
                    _record_order(
                        SimOrder(
                            side="buy",
                            order_type="market_cap",
                            requested_quantity=approval.quantity,
                            filled_quantity=filled,
                            status=status,
                            reason=reason,
                            limit_price=str(approval.reference_price),
                            signal_time=pending_signal_time,
                            fill_price=str(fill),
                            fill_time=bar.bar_time,
                            fees=str(entry_fee),
                            slippage=str(entry_slip),
                        )
                    )
                    stop_p = price(fill * (Decimal(1) - limits.stop_fraction))
                    target_p = (
                        price(fill * (Decimal(1) + target_frac))
                        if target_frac is not None
                        else None
                    )
                    position = OpenPosition(
                        signal_time=pending_signal_time,
                        entry_time=bar.bar_time,
                        entry_price=fill,
                        approved_quantity=approval.quantity,
                        initial_quantity=filled,
                        quantity=filled,
                        remaining_entry_notional=notional,
                        remaining_entry_fee=entry_fee,
                        remaining_entry_slippage=entry_slip,
                        stop_price=stop_p,
                        target_price=target_p,
                        day_mark_price=fill,
                    )
            pending = None

        if position is not None and not exited_this_bar and bar_capacity > 0:
            stop_hit = bar.low <= position.stop_price
            target_hit = (
                position.target_price is not None and bar.high >= position.target_price
            )
            if stop_hit:
                # Conservative OHLC assumption: when stop and target are both touched on
                # one candle, stop-loss executes first because intrabar path is unknown.
                raw = bar.open if bar.open <= position.stop_price else position.stop_price
                reason = "stop_gap" if bar.open <= position.stop_price else "stop"
                exited_this_bar = _attempt_close(bar, raw, reason)
            elif target_hit and position.target_price is not None:
                raw = bar.open if bar.open >= position.target_price else position.target_price
                reason = "target_gap" if bar.open >= position.target_price else "target"
                exited_this_bar = _attempt_close(bar, raw, reason)

        last_close = bar.close if bar.close.is_finite() else last_close
        open_mtm = (
            money(bar.close * Decimal(position.quantity))
            if position is not None and bar.close.is_finite()
            else Decimal("0.00")
        )
        close_equity = money(cash + open_mtm)
        risk_state.record_equity(close_equity)
        risk_state.daily_unrealized_pnl = (
            money((bar.close - position.day_mark_price) * Decimal(position.quantity))
            if position is not None and bar.close.is_finite()
            else Decimal("0.00")
        )

        if position is not None and pending_exit_reason is None and close_below_average(window):
            pending_exit_reason = "sma_exit"
            continue

        if position is None and pending is None and not exited_this_bar and bullish_cross(window):
            try:
                signal_id = make_signal_id(
                    STRATEGY_CODE, bar.symbol, bar.exchange, bar.timeframe, bar.bar_time
                )
            except ValueError:
                signal_id = f"{STRATEGY_CODE}|{bar.symbol}|{bar.exchange}|{bar.timeframe}|{bar.bar_time}"
            order_id = make_order_id(signal_id, "buy")
            dup_signal = signal_id in risk_state.seen_signals
            dup_order = order_id in risk_state.submitted_orders
            risk_state.seen_signals.add(signal_id)

            approval = approve_long_entry(
                signal_close=bar.close,
                cash=cash,
                equity=close_equity,
                initial_cash=init_cash,
                realized_pnl=risk_state.daily_realized_pnl,
                unrealized_pnl=risk_state.daily_unrealized_pnl,
                trading_costs=risk_state.daily_costs,
                peak_equity=risk_state.peak_equity,
                daily_start_equity=risk_state.session_start_equity,
                open_positions=0,
                orders_sent=orders_sent,
                data_ok=data_ok,
                duplicate_signal=dup_signal,
                duplicate_order=dup_order,
                limits=limits,
                costs=costs,
            )
            result.risk_events.append(
                RiskEvent(
                    signal_time=bar.bar_time,
                    verdict="approved" if approval.approved else "rejected",
                    reason=approval.reason,
                    quantity=approval.quantity,
                    potential_loss=str(approval.potential_loss),
                )
            )
            if approval.approved:
                risk_state.submitted_orders.add(order_id)
                pending = approval
                pending_signal_time = bar.bar_time
                orders_sent += 1

    if pending is not None:
        _record_order(
            SimOrder(
                side="buy",
                order_type="market_cap",
                requested_quantity=pending.quantity,
                filled_quantity=0,
                status="expired",
                reason="no later bar was available to fill the order",
                limit_price=str(pending.reference_price),
                signal_time=pending_signal_time,
            )
        )

    result.ending_cash = cash
    result.available_cash = cash
    result.realized_pnl = realized
    result.total_fees = total_fees
    result.total_slippage = total_slippage
    result.peak_equity = risk_state.peak_equity
    result.current_market_price = price(last_close) if last_close is not None and last_close > 0 else None

    if position is not None and last_close is not None:
        mtm_value = money(last_close * Decimal(position.quantity))
        result.open_quantity = position.quantity
        result.open_position_count = 1
        result.average_entry_price = position.entry_price
        result.stop_loss_price = position.stop_price
        result.target_price = position.target_price
        result.unrealized_pnl = money(mtm_value - position.remaining_entry_notional)
        result.total_equity = money(cash + mtm_value)
    else:
        result.open_quantity = 0
        result.open_position_count = 0
        result.unrealized_pnl = Decimal("0.00")
        result.total_equity = cash

    return result
