"""Persistent Asia/Kolkata daily risk-session management and daily P&L accounting."""

from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.money import money, price
from app.market_data.calendar import (
    CalendarCoverageError,
    CalendarMode,
    ExchangeCalendarPort,
    INDIAN_EQUITY_EXCHANGES,
    MARKET_TZ,
    SyntheticCalendarIsolationError,
    normalize_exchange_code,
)
from app.market_data.quality import parse_timestamp
from app.models.tables import (
    Account,
    DailyRiskPositionBaseline,
    DailyRiskSession,
    Execution,
    Instrument,
    JournalEntry,
    Order,
    Position,
    PositionCorporateAction,
)
from app.services.accounts import get_account_with_limits
from app.services.audit import record_audit
from app.services.calendar_registry import (
    PinnedExchangeCalendar,
    resolve_exchange_calendar,
    resolve_pinned_real_calendar,
)
from app.services.market_data import resolve_candles_as_bars, resolve_latest_bar


def _normalize_as_of(as_of: datetime | None) -> datetime:
    if as_of is None:
        return datetime.now(timezone.utc)
    if as_of.tzinfo is None or as_of.utcoffset() is None:
        raise ValueError("as_of timestamp must be timezone-aware")
    return as_of.astimezone(timezone.utc)


def kolkata_session_date(as_of: datetime | None = None) -> date:
    """Resolve the explicit Asia/Kolkata market-session calendar date."""
    return _normalize_as_of(as_of).astimezone(MARKET_TZ).date()


def is_kolkata_trading_day(
    session_date: date,
    *,
    session: Session | None = None,
    exchange: str | None = None,
    calendar_version_seq: int | None = None,
    calendar_port: ExchangeCalendarPort | None = None,
) -> bool:
    """Resolve exchange trading-day status via pinned registry or isolated SAMPLE adapter."""
    if exchange is None:
        raise CalendarCoverageError(
            "Real-exchange trading-day verification requires an explicit exchange ('NSE', 'BSE', or 'SAMPLE') "
            "and verified registry coverage; refusing unverified weekday fallback.",
            session_date=session_date,
            calendar_mode=CalendarMode.VERIFIED_REGISTRY,
        )
    binding = resolve_exchange_calendar(
        session,
        exchange=exchange,
        calendar_version_seq=calendar_version_seq,
        calendar_port=calendar_port,
    )
    return binding.calendar.is_trading_day(
        binding.exchange,
        session_date,
        version_seq=binding.version_seq,
    )


def _resolve_daily_risk_calendar_state(
    session: Session,
    *,
    account: Account,
    open_positions: list[Position],
    session_date: date,
    exchange: str | None = None,
    calendar_version_seq: int | None = None,
    calendar_port: ExchangeCalendarPort | None = None,
) -> tuple[PinnedExchangeCalendar, bool]:
    """Pin one calendar version and verify session_date cleanly for all relevant exchanges."""
    pos_exchanges: set[str] = set()
    for pos in open_positions:
        inst = session.get(Instrument, pos.instrument_id)
        if inst is not None:
            pos_exchanges.add(normalize_exchange_code(inst.exchange))

    if exchange is not None:
        target_exch = normalize_exchange_code(exchange)
        real_exchanges = sorted(
            {ex for ex in ({target_exch} | pos_exchanges) if ex in INDIAN_EQUITY_EXCHANGES}
        )
        if target_exch == "SAMPLE" and real_exchanges:
            raise SyntheticCalendarIsolationError(
                f"Account '{account.name}' holds real open positions ({', '.join(real_exchanges)}); "
                f"refusing SAMPLE calendar check to prevent synthetic/real leakage.",
                exchange="SAMPLE",
                session_date=session_date,
                calendar_mode=CalendarMode.SYNTHETIC_SAMPLE,
            )
        if not real_exchanges:
            binding = resolve_exchange_calendar(
                session,
                exchange="SAMPLE",
                calendar_version_seq=calendar_version_seq,
                calendar_port=calendar_port,
            )
            is_open = binding.calendar.is_trading_day("SAMPLE", session_date)
            return binding, is_open
    else:
        real_exchanges = sorted(ex for ex in pos_exchanges if ex in INDIAN_EQUITY_EXCHANGES)
        if not real_exchanges:
            if account.account_type == "synthetic_demo" or pos_exchanges == {"SAMPLE"}:
                binding = resolve_exchange_calendar(
                    session,
                    exchange="SAMPLE",
                    calendar_version_seq=calendar_version_seq,
                    calendar_port=calendar_port,
                )
                is_open = binding.calendar.is_trading_day("SAMPLE", session_date)
                return binding, is_open

            hist_exchs = {
                normalize_exchange_code(ex)
                for ex in session.scalars(
                    select(Instrument.exchange)
                    .join(Order, Order.instrument_id == Instrument.id)
                    .where(Order.account_id == account.id)
                ).all()
            }
            if hist_exchs == {"SAMPLE"}:
                binding = resolve_exchange_calendar(
                    session,
                    exchange="SAMPLE",
                    calendar_version_seq=calendar_version_seq,
                    calendar_port=calendar_port,
                )
                is_open = binding.calendar.is_trading_day("SAMPLE", session_date)
                return binding, is_open
            real_exchanges = sorted(ex for ex in hist_exchs if ex in INDIAN_EQUITY_EXCHANGES) or ["NSE"]

    pinned = (
        resolve_exchange_calendar(
            session,
            exchange=real_exchanges[0],
            calendar_version_seq=calendar_version_seq,
            calendar_port=calendar_port,
        )
        if len(real_exchanges) == 1
        else resolve_pinned_real_calendar(
            session,
            calendar_version_seq=calendar_version_seq,
            calendar_port=calendar_port,
        )
    )
    open_flags = [
        pinned.calendar.is_trading_day(exch, session_date, version_seq=pinned.version_seq)
        for exch in real_exchanges
    ]
    return pinned, any(open_flags)


def kolkata_session_utc_bounds(session_date: date) -> tuple[datetime, datetime]:
    """Return half-open [start_utc, next_day_start_utc) bounds for an Asia/Kolkata calendar date."""
    start_ist = datetime(
        session_date.year, session_date.month, session_date.day, 0, 0, 0, tzinfo=MARKET_TZ
    )
    end_ist = start_ist + timedelta(days=1)
    return start_ist.astimezone(timezone.utc), end_ist.astimezone(timezone.utc)


def _resolve_pre_session_mark_price(
    session: Session,
    *,
    instrument_id: str,
    session_date: date,
    fallback_price: Decimal,
) -> Decimal:
    inst = session.get(Instrument, instrument_id)
    if inst is not None:
        resolved = resolve_candles_as_bars(session, instrument=inst, timeframe="1d")
        for bar in reversed(resolved.bars):
            bar_day = parse_timestamp(bar.bar_time).astimezone(MARKET_TZ).date()
            if bar_day < session_date:
                return price(bar.close)
    return price(fallback_price)


def _resolve_current_marks(
    session: Session,
    *,
    open_positions: list[Position],
    mark_prices: dict[str, Decimal] | None = None,
) -> dict[str, Decimal]:
    marks: dict[str, Decimal] = {}
    provided = mark_prices or {}
    for pos in open_positions:
        if pos.instrument_id in provided:
            marks[pos.instrument_id] = price(provided[pos.instrument_id])
            continue
        if pos.instrument_id in marks:
            continue
        inst = session.get(Instrument, pos.instrument_id)
        if inst is not None:
            latest = resolve_latest_bar(session, instrument=inst)
            if latest is not None:
                marks[pos.instrument_id] = price(latest.close)
                continue
        marks[pos.instrument_id] = price(pos.average_price)
    return marks


def _classify_risk_status(
    *,
    kill_switch: bool,
    cumulative_drawdown_fraction: Decimal,
    max_drawdown_fraction: Decimal,
    daily_loss: Decimal,
    daily_loss_limit: Decimal,
) -> str:
    if kill_switch:
        return "kill_switch_engaged"
    if cumulative_drawdown_fraction >= max_drawdown_fraction:
        return "max_drawdown_breached"
    if daily_loss >= daily_loss_limit:
        return "daily_loss_breached"
    return "within_limits"


def _resolve_sell_position(
    session: Session,
    *,
    account_id: str,
    order: Order,
    fill_time_utc: datetime,
    positions_by_id: dict[str, Position],
    exit_order_to_pos_id: dict[str, str],
) -> Position | None:
    if order.id in exit_order_to_pos_id:
        return positions_by_id.get(exit_order_to_pos_id[order.id])
    for pos in positions_by_id.values():
        if pos.exit_order_id == order.id:
            return pos
    candidates = [
        pos
        for pos in positions_by_id.values()
        if pos.account_id == account_id
        and pos.instrument_id == order.instrument_id
        and pos.strategy_code == order.strategy_code
        and pos.opened_at <= fill_time_utc
        and (pos.closed_at is None or pos.closed_at >= fill_time_utc)
    ]
    if candidates:
        candidates.sort(key=lambda p: p.opened_at, reverse=True)
        return candidates[0]
    return session.scalar(
        select(Position)
        .where(
            Position.account_id == account_id,
            Position.instrument_id == order.instrument_id,
            Position.strategy_code == order.strategy_code,
        )
        .order_by(Position.opened_at.desc())
    )


def recalculate_daily_risk_session(
    session: Session,
    *,
    risk_session: DailyRiskSession,
    as_of: datetime | None = None,
    mark_prices: dict[str, Decimal] | None = None,
) -> DailyRiskSession:
    """Recompute daily P&L, trading costs, drawdown, and risk status without altering session baseline."""
    resolved_as_of = _normalize_as_of(as_of)
    account, limit_row = get_account_with_limits(session, risk_session.account_id)

    start_eq = money(risk_session.session_start_equity, allow_negative=False)
    if start_eq <= Decimal("0.00"):
        raise ValueError(
            f"Corrupted daily risk baseline: session_start_equity={start_eq} must be positive."
        )
    start_cash = money(risk_session.session_start_cash, allow_negative=False)
    if start_cash < Decimal("0.00"):
        raise ValueError(
            f"Corrupted daily risk baseline: session_start_cash={start_cash} cannot be negative."
        )

    all_positions = list(
        session.scalars(select(Position).where(Position.account_id == account.id)).all()
    )
    positions_by_id = {p.id: p for p in all_positions}
    open_positions = [p for p in all_positions if p.status == "open"]

    baselines = list(
        session.scalars(
            select(DailyRiskPositionBaseline).where(
                DailyRiskPositionBaseline.session_id == risk_session.id
            )
        ).all()
    )
    baseline_by_pos = {b.position_id: b for b in baselines}

    # Account for split/bonus adjustments hitting on this session_date so carried-position
    # daily opening reference price stays economically continuous with start_market_value.
    today_ca_rows = list(
        session.scalars(
            select(PositionCorporateAction).where(
                PositionCorporateAction.account_id == account.id,
                PositionCorporateAction.ex_date == risk_session.session_date,
            )
        ).all()
    )
    today_factor_by_pos: dict[str, Decimal] = {}
    for row in today_ca_rows:
        today_factor_by_pos[row.position_id] = (
            today_factor_by_pos.get(row.position_id, Decimal("1")) * row.share_factor
        )

    eff_ref_by_pos: dict[str, Decimal] = {}
    for pos_id, base in baseline_by_pos.items():
        factor = today_factor_by_pos.get(pos_id, Decimal("1"))
        if factor > Decimal("0") and factor != Decimal("1"):
            eff_ref_by_pos[pos_id] = base.start_market_value / (
                Decimal(base.start_quantity) * factor
            )
        else:
            eff_ref_by_pos[pos_id] = base.start_mark_price

    start_utc, end_utc = kolkata_session_utc_bounds(risk_session.session_date)

    today_orders = list(
        session.scalars(
            select(Order).where(
                Order.account_id == account.id,
                Order.submitted_at >= start_utc,
                Order.submitted_at < end_utc,
            )
        ).all()
    )
    orders_count = len(today_orders)

    today_exec_rows = list(
        session.execute(
            select(Execution, Order)
            .join(Order, Execution.order_id == Order.id)
            .where(
                Order.account_id == account.id,
                Execution.filled_at >= start_utc,
                Execution.filled_at < end_utc,
            )
            .order_by(Execution.filled_at.asc())
        ).all()
    )

    journal_links = list(
        session.execute(
            select(JournalEntry.exit_order_id, JournalEntry.position_id).where(
                JournalEntry.account_id == account.id,
                JournalEntry.exit_order_id.is_not(None),
            )
        ).all()
    )
    exit_order_to_pos_id = {
        str(exit_oid): str(pos_id) for exit_oid, pos_id in journal_links if exit_oid
    }

    trading_costs = Decimal("0.00")
    daily_realized = Decimal("0.00")

    for ex, order in today_exec_rows:
        trading_costs = money(trading_costs + money(ex.fees, allow_negative=False), allow_negative=False)
        if order.side == "sell":
            pos = _resolve_sell_position(
                session,
                account_id=account.id,
                order=order,
                fill_time_utc=ex.filled_at,
                positions_by_id=positions_by_id,
                exit_order_to_pos_id=exit_order_to_pos_id,
            )
            if pos is not None and pos.id in eff_ref_by_pos:
                ref_px = eff_ref_by_pos[pos.id]
            elif pos is not None:
                ref_px = pos.average_price
            else:
                ref_px = ex.price
            daily_realized = money(daily_realized + (ex.price - ref_px) * Decimal(ex.quantity))

    marks = _resolve_current_marks(
        session,
        open_positions=open_positions,
        mark_prices=mark_prices,
    )
    open_mv = Decimal("0.00")
    daily_unrealized = Decimal("0.00")

    for pos in open_positions:
        mark = marks[pos.instrument_id]
        open_mv = money(open_mv + mark * Decimal(pos.quantity), allow_negative=False)
        ref_px = eff_ref_by_pos.get(pos.id, pos.average_price)
        daily_unrealized = money(daily_unrealized + (mark - ref_px) * Decimal(pos.quantity))

    cash_val = money(account.cash, allow_negative=False)
    current_equity = money(cash_val + open_mv, allow_negative=False)
    peak_equity = max(
        money(account.peak_equity, allow_negative=False),
        current_equity,
        money(account.initial_cash, allow_negative=False),
    )
    if peak_equity > money(account.peak_equity, allow_negative=False):
        account.peak_equity = peak_equity

    daily_net_pnl = money(daily_realized + daily_unrealized - trading_costs)
    daily_loss = (
        money(-daily_net_pnl, allow_negative=False)
        if daily_net_pnl < Decimal("0.00")
        else Decimal("0.00")
    )
    daily_limit = max(
        Decimal("0.01"),
        money(start_eq * limit_row.max_daily_loss_fraction, allow_negative=False),
    )
    daily_dd_pct = ((daily_loss / start_eq) * Decimal("100")).quantize(Decimal("0.01"))
    cum_dd_frac = (
        (peak_equity - current_equity) / peak_equity
        if peak_equity > Decimal("0.00")
        else Decimal("0")
    )
    cum_dd_pct = (max(Decimal("0"), cum_dd_frac) * Decimal("100")).quantize(Decimal("0.01"))

    risk_status = _classify_risk_status(
        kill_switch=bool(limit_row.kill_switch),
        cumulative_drawdown_fraction=max(Decimal("0"), cum_dd_frac),
        max_drawdown_fraction=limit_row.max_drawdown_fraction,
        daily_loss=daily_loss,
        daily_loss_limit=daily_limit,
    )

    risk_session.current_equity = current_equity
    risk_session.peak_equity_snapshot = peak_equity
    risk_session.realized_pnl = daily_realized
    risk_session.unrealized_pnl = daily_unrealized
    risk_session.trading_costs = trading_costs
    risk_session.daily_net_pnl = daily_net_pnl
    risk_session.daily_loss = daily_loss
    risk_session.daily_loss_limit = daily_limit
    risk_session.daily_drawdown_pct = daily_dd_pct
    risk_session.cumulative_drawdown_pct = cum_dd_pct
    risk_session.risk_status = risk_status
    risk_session.orders_count = orders_count
    risk_session.last_calculated_at = resolved_as_of
    session.flush()
    return risk_session


def ensure_daily_risk_session(
    session: Session,
    *,
    account_id: str,
    as_of: datetime | None = None,
    mark_prices: dict[str, Decimal] | None = None,
    strict_baseline: bool = False,
    refresh_existing: bool = True,
    exchange: str | None = None,
    calendar_version_seq: int | None = None,
    calendar_port: ExchangeCalendarPort | None = None,
) -> DailyRiskSession:
    """Get or idempotently initialize the Asia/Kolkata daily risk session for an account.

    Repeated calls on the same Asia/Kolkata date never overwrite `session_start_equity`,
    `session_start_cash`, or `initialized_at`. Real-exchange dates fail closed unless backed
    by complete verified calendar coverage for the pinned registry version.
    """
    resolved_as_of = _normalize_as_of(as_of)
    session_date = kolkata_session_date(resolved_as_of)
    account, limit_row = get_account_with_limits(session, account_id)

    open_positions = list(
        session.scalars(
            select(Position).where(
                Position.account_id == account.id,
                Position.status == "open",
            )
        ).all()
    )

    existing = session.scalar(
        select(DailyRiskSession).where(
            DailyRiskSession.account_id == account.id,
            DailyRiskSession.session_date == session_date,
        )
    )

    pinned_seq = calendar_version_seq
    if (
        pinned_seq is None
        and existing is not None
        and existing.calendar_mode == CalendarMode.VERIFIED_REGISTRY.value
        and existing.calendar_version_seq is not None
    ):
        pinned_seq = existing.calendar_version_seq

    calendar_binding, is_open_trading_day = _resolve_daily_risk_calendar_state(
        session,
        account=account,
        open_positions=open_positions,
        session_date=session_date,
        exchange=exchange,
        calendar_version_seq=pinned_seq,
        calendar_port=calendar_port,
    )

    if existing is not None:
        if existing.session_start_equity <= Decimal("0.00"):
            raise ValueError(
                f"Corrupted daily risk session baseline for account '{account.name}' on {session_date.isoformat()}."
            )
        if refresh_existing:
            return recalculate_daily_risk_session(
                session,
                risk_session=existing,
                as_of=resolved_as_of,
                mark_prices=mark_prices,
            )
        return existing

    if strict_baseline:
        raise LookupError(
            f"Daily risk session baseline missing for account '{account.name}' on {session_date.isoformat()} (Asia/Kolkata)."
        )

    cash_val = money(account.cash, allow_negative=False)

    today_ca_rows = list(
        session.scalars(
            select(PositionCorporateAction).where(
                PositionCorporateAction.account_id == account.id,
                PositionCorporateAction.ex_date == session_date,
            )
        ).all()
    )
    today_factor_by_pos: dict[str, Decimal] = {}
    for ca_row in today_ca_rows:
        today_factor_by_pos[ca_row.position_id] = (
            today_factor_by_pos.get(ca_row.position_id, Decimal("1")) * ca_row.share_factor
        )

    baseline_drafts: list[tuple[Position, Decimal, Decimal]] = []
    open_mv_start = Decimal("0.00")
    for pos in open_positions:
        if pos.quantity <= 0:
            raise ValueError(f"Invalid open position quantity={pos.quantity} on {pos.id}")
        raw_mark = _resolve_pre_session_mark_price(
            session,
            instrument_id=pos.instrument_id,
            session_date=session_date,
            fallback_price=pos.average_price,
        )
        factor = today_factor_by_pos.get(pos.id, Decimal("1"))
        eff_mark = price(raw_mark / factor) if factor > Decimal("0") and factor != Decimal("1") else raw_mark
        if eff_mark <= Decimal("0.0000"):
            raise ValueError(f"Invalid opening mark price={eff_mark} on position {pos.id}")
        mv = money(eff_mark * Decimal(pos.quantity), allow_negative=False)
        open_mv_start = money(open_mv_start + mv, allow_negative=False)
        baseline_drafts.append((pos, eff_mark, mv))

    start_equity = money(cash_val + open_mv_start, allow_negative=False)
    if start_equity <= Decimal("0.00"):
        raise ValueError(
            f"Cannot initialize daily risk session with non-positive equity={start_equity}."
        )
    daily_limit = max(
        Decimal("0.01"),
        money(start_equity * limit_row.max_daily_loss_fraction, allow_negative=False),
    )
    peak_snap = max(
        money(account.peak_equity, allow_negative=False),
        start_equity,
        money(account.initial_cash, allow_negative=False),
    )
    if peak_snap > money(account.peak_equity, allow_negative=False):
        account.peak_equity = peak_snap

    cum_dd_frac = (peak_snap - start_equity) / peak_snap if peak_snap > Decimal("0.00") else Decimal("0")
    cum_dd_pct = (max(Decimal("0"), cum_dd_frac) * Decimal("100")).quantize(Decimal("0.01"))
    risk_status = _classify_risk_status(
        kill_switch=bool(limit_row.kill_switch),
        cumulative_drawdown_fraction=max(Decimal("0"), cum_dd_frac),
        max_drawdown_fraction=limit_row.max_drawdown_fraction,
        daily_loss=Decimal("0.00"),
        daily_loss_limit=daily_limit,
    )

    risk_session = DailyRiskSession(
        account_id=account.id,
        session_date=session_date,
        session_timezone="Asia/Kolkata",
        is_trading_day=1 if is_open_trading_day else 0,
        session_start_equity=start_equity,
        session_start_cash=cash_val,
        current_equity=start_equity,
        peak_equity_snapshot=peak_snap,
        realized_pnl=Decimal("0.00"),
        unrealized_pnl=Decimal("0.00"),
        trading_costs=Decimal("0.00"),
        daily_net_pnl=Decimal("0.00"),
        daily_loss=Decimal("0.00"),
        daily_loss_limit=daily_limit,
        daily_drawdown_pct=Decimal("0.00"),
        cumulative_drawdown_pct=cum_dd_pct,
        risk_status=risk_status,
        orders_count=0,
        calendar_version_seq=calendar_binding.version_seq,
        calendar_version_tag=calendar_binding.version_tag,
        calendar_mode=calendar_binding.calendar_mode,
        initialized_at=resolved_as_of,
        last_calculated_at=resolved_as_of,
    )
    session.add(risk_session)
    session.flush()

    for pos, eff_mark, mv in baseline_drafts:
        session.add(
            DailyRiskPositionBaseline(
                session_id=risk_session.id,
                position_id=pos.id,
                instrument_id=pos.instrument_id,
                start_quantity=pos.quantity,
                start_mark_price=eff_mark,
                start_market_value=mv,
                created_at=resolved_as_of,
            )
        )
    session.flush()

    record_audit(
        session,
        actor="daily_risk_service",
        action="daily_risk_session_initialized",
        detail=(
            f"Initialized Asia/Kolkata risk session {session_date.isoformat()} "
            f"for account '{account.name}': start_equity={start_equity}, daily_limit={daily_limit}, "
            f"is_trading_day={bool(risk_session.is_trading_day)}."
        ),
        account_id=account.id,
    )

    if mark_prices:
        return recalculate_daily_risk_session(
            session,
            risk_session=risk_session,
            as_of=resolved_as_of,
            mark_prices=mark_prices,
        )
    return risk_session


def get_current_daily_risk_session(
    session: Session,
    *,
    account_id: str,
    as_of: datetime | None = None,
    mark_prices: dict[str, Decimal] | None = None,
    initialize_if_missing: bool = True,
    exchange: str | None = None,
    calendar_version_seq: int | None = None,
    calendar_port: ExchangeCalendarPort | None = None,
) -> DailyRiskSession:
    """Return the active Asia/Kolkata daily risk session, recalculating current equity and daily loss."""
    return ensure_daily_risk_session(
        session,
        account_id=account_id,
        as_of=as_of,
        mark_prices=mark_prices,
        strict_baseline=not initialize_if_missing,
        refresh_existing=True,
        exchange=exchange,
        calendar_version_seq=calendar_version_seq,
        calendar_port=calendar_port,
    )


def list_daily_risk_sessions(
    session: Session,
    *,
    account_id: str,
    limit: int = 30,
) -> list[DailyRiskSession]:
    """List persisted Asia/Kolkata daily risk sessions ordered newest first."""
    get_account_with_limits(session, account_id)
    return list(
        session.scalars(
            select(DailyRiskSession)
            .where(DailyRiskSession.account_id == account_id)
            .order_by(DailyRiskSession.session_date.desc(), DailyRiskSession.initialized_at.desc())
            .limit(limit)
        ).all()
    )
