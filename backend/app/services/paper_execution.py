"""Interactive paper-trading workflow services for scanning, signal generation, risk, and execution."""

from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.money import fee_cash, money, price, to_decimal
from app.execution.costs import DEMO_V1, CostSchedule
from app.execution.live_disabled import live_order_routing_enabled
from app.market_data.calendar import (
    CalendarMode,
    ExchangeCalendarPort,
    INDIAN_EQUITY_EXCHANGES,
    MARKET_TZ,
    SyntheticSampleCalendarAdapter,
    normalize_exchange_code,
)
from app.market_data.quality import parse_timestamp
from app.models.tables import (
    Account,
    Instrument,
    Order,
    Position,
    RiskDecision,
    Signal,
    StrategyDefinition,
)
from app.risk.engine import EntryApproval, RiskLimits, approve_long_entry, make_order_id, make_signal_id
from app.services.accounts import get_account_with_limits
from app.services.audit import record_audit
from app.services.calendar_registry import (
    PinnedExchangeCalendar,
    resolve_calendar_active_metadata,
    resolve_exchange_calendar,
    resolve_pinned_real_calendar,
)
from app.services.daily_risk import (
    ensure_daily_risk_session,
    recalculate_daily_risk_session,
)
from app.services.exceptions import DuplicateOrderError, LiveAccountForbiddenError
from app.services.executions import record_execution
from app.services.journal import record_journal_entry
from app.services.market_data import (
    load_candles_as_bars,
    resolve_candles_as_bars,
    resolve_latest_bar,
    validate_series_calendar,
)
from app.services.orders import create_order
from app.services.portfolio import credit_from_sell, debit_for_buy, get_portfolio_summary, update_peak_equity
from app.services.positions import (
    apply_corporate_actions_to_position,
    close_or_reduce_position,
    get_open_position,
    open_position,
)
from app.services.risk_decisions import record_risk_decision, to_domain_limits
from app.services.signals import record_signal
from app.services.strategies import ensure_sample_strategy, ensure_strategy_for_code
from app.strategies.framework import (
    FundamentalSnapshot,
    StrategyEvaluationInput,
    StrategySignalResult,
)
from app.strategies.indicators import simple_moving_average
from app.strategies.legends.minervini import (
    MinerviniParameters,
    STRATEGY_CODE as MINERVINI_CODE,
)
from app.strategies.legends.oneil import (
    ONeilParameters,
    STRATEGY_CODE as ONEIL_CODE,
)
from app.strategies.legends.weinstein import (
    STRATEGY_CODE as WEINSTEIN_CODE,
    WeinsteinParameters,
)
from app.strategies.registry import get_strategy, is_strategy_implemented
from app.strategies.sample_sma import PERIOD, STRATEGY_CODE, bullish_cross, close_below_average


@dataclass(frozen=True)
class InstrumentScanItem:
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
    calendar_mode: str = CalendarMode.LEGACY_PRE_0007.value
    is_active_calendar: bool | None = None


def scan_instruments(
    session: Session,
    *,
    timeframe: str = "1d",
    calendar_version_seq: int | None = None,
    calendar_port: ExchangeCalendarPort | None = None,
) -> list[InstrumentScanItem]:
    """Scan all persisted instruments against stored candles and the sample SMA/volume rule."""
    instruments = list(
        session.scalars(select(Instrument).order_by(Instrument.symbol.asc())).all()
    )
    results: list[InstrumentScanItem] = []
    pinned_real: PinnedExchangeCalendar | None = None
    sample_binding: PinnedExchangeCalendar | None = None

    for inst in instruments:
        clean_exch = normalize_exchange_code(inst.exchange)
        resolved = resolve_candles_as_bars(session, instrument=inst, timeframe=timeframe)
        bars = resolved.bars
        if not bars:
            results.append(
                InstrumentScanItem(
                    instrument_id=inst.id,
                    symbol=inst.symbol,
                    exchange=inst.exchange,
                    provenance=inst.provenance,
                    is_sample=bool(inst.is_sample),
                    timeframe=timeframe,
                    bar_count=0,
                    latest_bar_time=None,
                    latest_close=None,
                    sma_value=None,
                    latest_volume=None,
                    avg_volume=None,
                    bullish_signal=False,
                    exit_signal=False,
                    data_issues=["no persisted candles"] + resolved.warnings,
                    calendar_mode=(
                        CalendarMode.SYNTHETIC_SAMPLE.value
                        if clean_exch == "SAMPLE"
                        else CalendarMode.LEGACY_PRE_0007.value
                    ),
                )
            )
            continue

        if clean_exch == "SAMPLE":
            if sample_binding is None:
                sample_binding = resolve_exchange_calendar(
                    session,
                    exchange="SAMPLE",
                    calendar_port=(
                        calendar_port
                        if isinstance(calendar_port, SyntheticSampleCalendarAdapter)
                        else None
                    ),
                )
            active_cal = sample_binding
            row_cal_seq = None
            row_cal_tag = None
            row_cal_mode = CalendarMode.SYNTHETIC_SAMPLE.value
            row_is_active = None
        else:
            if pinned_real is None:
                pinned_real = resolve_pinned_real_calendar(
                    session,
                    calendar_version_seq=calendar_version_seq,
                    calendar_port=calendar_port,
                )
            active_cal = pinned_real
            row_cal_seq = active_cal.version_seq
            row_cal_tag = active_cal.version_tag
            row_cal_mode = active_cal.calendar_mode
            row_is_active, _ = resolve_calendar_active_metadata(
                session,
                version_seq=row_cal_seq,
                version_tag=row_cal_tag,
                calendar_mode=row_cal_mode,
                include_warning=False,
            )

        issues = (
            _series_issues_for_instrument(
                inst,
                bars,
                timeframe=timeframe,
                session=session,
                calendar_binding=active_cal,
            )
            + resolved.warnings
        )
        closes = [b.close for b in bars[-PERIOD:]]
        vols = [Decimal(b.volume) for b in bars[-PERIOD:]]
        sma_val = simple_moving_average(closes, PERIOD)
        avg_vol = simple_moving_average(vols, PERIOD)
        latest = bars[-1]
        results.append(
            InstrumentScanItem(
                instrument_id=inst.id,
                symbol=inst.symbol,
                exchange=inst.exchange,
                provenance=inst.provenance,
                is_sample=bool(inst.is_sample),
                timeframe=timeframe,
                bar_count=len(bars),
                latest_bar_time=latest.bar_time,
                latest_close=latest.close,
                sma_value=price(sma_val) if sma_val is not None else None,
                latest_volume=latest.volume,
                avg_volume=money(avg_vol) if avg_vol is not None else None,
                bullish_signal=bullish_cross(bars),
                exit_signal=close_below_average(bars),
                data_issues=issues,
                calendar_version_seq=row_cal_seq,
                calendar_version_tag=row_cal_tag,
                calendar_mode=row_cal_mode,
                is_active_calendar=row_is_active,
            )
        )
    return results


def _series_issues_for_instrument(
    inst: Instrument,
    bars: list,
    *,
    timeframe: str = "1d",
    session: Session | None = None,
    calendar_binding: PinnedExchangeCalendar | None = None,
    calendar_version_seq: int | None = None,
    calendar_port: ExchangeCalendarPort | None = None,
) -> list[str]:
    _binding, issues, _missing = validate_series_calendar(
        session,
        bars,
        exchange=inst.exchange,
        timeframe=timeframe,
        calendar_binding=calendar_binding,
        calendar_version_seq=calendar_version_seq,
        calendar_port=calendar_port,
        check_missing_sessions=(timeframe == "1d"),
    )
    return issues


def _resolve_benchmark_bars(
    session: Session,
    *,
    benchmark_instrument_id: str | None,
    timeframe: str,
    calendar_binding: PinnedExchangeCalendar | None = None,
    calendar_version_seq: int | None = None,
    calendar_port: ExchangeCalendarPort | None = None,
) -> list | None:
    if benchmark_instrument_id is None:
        return None
    bench = session.get(Instrument, benchmark_instrument_id)
    if bench is None:
        raise LookupError(f"Benchmark instrument not found: {benchmark_instrument_id}")
    bench_bars = load_candles_as_bars(session, instrument=bench, timeframe=timeframe)
    bench_exch = normalize_exchange_code(bench.exchange)
    bench_binding = calendar_binding
    if bench_binding is not None and bench_exch == "SAMPLE" and bench_binding.exchange != "SAMPLE":
        bench_binding = resolve_exchange_calendar(session, exchange="SAMPLE")
    bench_issues = _series_issues_for_instrument(
        bench,
        bench_bars,
        timeframe=timeframe,
        session=session,
        calendar_binding=bench_binding,
        calendar_version_seq=calendar_version_seq,
        calendar_port=calendar_port,
    )
    if bench_issues:
        raise ValueError(f"Invalid benchmark market-data series: {'; '.join(bench_issues)}")
    return bench_bars


def _build_strategy_for_code(
    strategy_code: str,
    *,
    timeframe: str,
    require_relative_strength: bool,
    require_fundamental_data: bool,
    require_market_direction: bool,
    enable_vcp_filter: bool,
    enable_breakout_filter: bool,
):
    key = strategy_code.strip().lower()
    if key == MINERVINI_CODE:
        return get_strategy(
            key,
            minervini_params=MinerviniParameters(
                require_relative_strength=require_relative_strength,
                enable_vcp_filter=enable_vcp_filter,
                enable_breakout_filter=enable_breakout_filter,
            ),
        )
    if key == ONEIL_CODE:
        return get_strategy(
            key,
            oneil_params=ONeilParameters(
                require_fundamental_data=require_fundamental_data,
                require_relative_strength=require_relative_strength,
                require_market_direction=require_market_direction,
            ),
        )
    if key == WEINSTEIN_CODE:
        return get_strategy(
            key,
            weinstein_params=WeinsteinParameters(
                bar_interval=timeframe,
                require_relative_strength=require_relative_strength,
            ),
        )
    return get_strategy(key)


def evaluate_strategy_for_instrument(
    session: Session,
    *,
    instrument_id: str,
    strategy_code: str = STRATEGY_CODE,
    timeframe: str = "1d",
    benchmark_instrument_id: str | None = None,
    fundamentals: FundamentalSnapshot | None = None,
    require_relative_strength: bool = True,
    require_fundamental_data: bool = True,
    require_market_direction: bool = True,
    enable_vcp_filter: bool = False,
    enable_breakout_filter: bool = False,
    calendar_version_seq: int | None = None,
    calendar_port: ExchangeCalendarPort | None = None,
) -> StrategySignalResult:
    """Evaluate the latest bar of persisted instrument candles using the strategy framework."""
    inst = session.get(Instrument, instrument_id)
    if inst is None:
        raise LookupError(f"Instrument not found: {instrument_id}")

    bars = load_candles_as_bars(session, instrument=inst, timeframe=timeframe)
    binding = resolve_exchange_calendar(
        session,
        exchange=inst.exchange,
        calendar_version_seq=calendar_version_seq if inst.exchange != "SAMPLE" else None,
        calendar_port=calendar_port,
    )
    if bars:
        issues = _series_issues_for_instrument(
            inst,
            bars,
            timeframe=timeframe,
            session=session,
            calendar_binding=binding,
        )
        session_bad = [i for i in issues if i.startswith("non_trading_session:") or i.startswith("out_of_session_intraday:")]
        if session_bad:
            raise ValueError(f"Cannot evaluate strategy on closed/out-of-session bars: {'; '.join(session_bad)}")
    bench_bars = _resolve_benchmark_bars(
        session,
        benchmark_instrument_id=benchmark_instrument_id,
        timeframe=timeframe,
        calendar_binding=(binding if inst.exchange != "SAMPLE" else None),
        calendar_version_seq=calendar_version_seq,
        calendar_port=calendar_port,
    )
    strat = _build_strategy_for_code(
        strategy_code,
        timeframe=timeframe,
        require_relative_strength=require_relative_strength,
        require_fundamental_data=require_fundamental_data,
        require_market_direction=require_market_direction,
        enable_vcp_filter=enable_vcp_filter,
        enable_breakout_filter=enable_breakout_filter,
    )
    return strat.evaluate(
        StrategyEvaluationInput(
            bars=bars,
            benchmark_bars=bench_bars,
            fundamentals=fundamentals,
        )
    )


def generate_signals_for_instrument(
    session: Session,
    *,
    instrument_id: str,
    strategy_code: str = STRATEGY_CODE,
    timeframe: str = "1d",
    benchmark_instrument_id: str | None = None,
    fundamentals: FundamentalSnapshot | None = None,
    require_relative_strength: bool = True,
    require_fundamental_data: bool = True,
    require_market_direction: bool = True,
    enable_vcp_filter: bool = False,
    enable_breakout_filter: bool = False,
    calendar_version_seq: int | None = None,
    calendar_port: ExchangeCalendarPort | None = None,
) -> list[Signal]:
    """Evaluate persisted candles chronologically and persist any newly detected buy signals."""
    key = strategy_code.strip().lower()
    if not is_strategy_implemented(key):
        raise ValueError(f"Strategy '{strategy_code}' is not implemented for live/paper signal generation.")

    inst = session.get(Instrument, instrument_id)
    if inst is None:
        raise LookupError(f"Instrument not found: {instrument_id}")

    bars = load_candles_as_bars(session, instrument=inst, timeframe=timeframe)
    binding = resolve_exchange_calendar(
        session,
        exchange=inst.exchange,
        calendar_version_seq=calendar_version_seq if inst.exchange != "SAMPLE" else None,
        calendar_port=calendar_port,
    )
    issues = _series_issues_for_instrument(
        inst,
        bars,
        timeframe=timeframe,
        session=session,
        calendar_binding=binding,
    )
    if issues:
        raise ValueError(f"Cannot generate signals on invalid series: {'; '.join(issues)}")

    if key == STRATEGY_CODE:
        strategy = ensure_sample_strategy(session)
        generated: list[Signal] = []
        for idx in range(PERIOD, len(bars)):
            window = bars[max(0, idx - PERIOD) : idx + 1]
            bar = bars[idx]
            if bullish_cross(window):
                sig, _created = record_signal(
                    session,
                    strategy_id=strategy.id,
                    instrument_id=inst.id,
                    timeframe=timeframe,
                    bar_time=bar.bar_time,
                    direction="buy",
                    explanation=(
                        f"Experimental {strategy.code}: close ({bar.close}) crossed above SMA({PERIOD}) "
                        f"with volume ({bar.volume}) above {PERIOD}-bar average."
                    ),
                    allow_existing=True,
                )
                generated.append(sig)
        return generated

    strategy = ensure_strategy_for_code(session, key)
    bench_bars = _resolve_benchmark_bars(
        session,
        benchmark_instrument_id=benchmark_instrument_id,
        timeframe=timeframe,
        calendar_binding=(binding if inst.exchange != "SAMPLE" else None),
        calendar_version_seq=calendar_version_seq,
        calendar_port=calendar_port,
    )
    strat = _build_strategy_for_code(
        key,
        timeframe=timeframe,
        require_relative_strength=require_relative_strength,
        require_fundamental_data=require_fundamental_data,
        require_market_direction=require_market_direction,
        enable_vcp_filter=enable_vcp_filter,
        enable_breakout_filter=enable_breakout_filter,
    )
    results = strat.evaluate_series(
        bars,
        benchmark_bars=bench_bars,
        fundamentals=fundamentals,
        track_positions=True,
    )
    generated = []
    for res in results:
        if res.action.value == "BUY":
            sig, _created = record_signal(
                session,
                strategy_id=strategy.id,
                instrument_id=inst.id,
                timeframe=timeframe,
                bar_time=res.bar_time,
                direction="buy",
                explanation=res.explanation,
                probability=res.confidence_score,
                allow_existing=True,
            )
            generated.append(sig)
    return generated


def _validate_trading_session_for_order_or_fill(
    binding: PinnedExchangeCalendar,
    *,
    exchange: str,
    timeframe: str,
    event_utc: datetime | None,
    action_label: str,
) -> None:
    exch = normalize_exchange_code(exchange)
    tf = timeframe.strip().lower()
    require_windows = tf not in {"1d", "1w"}
    if exch in INDIAN_EQUITY_EXCHANGES:
        target_utc = event_utc or datetime.now(timezone.utc)
        ist_dt = target_utc.astimezone(MARKET_TZ)
        resolved_sess = binding.calendar.resolve_session(
            exch,
            ist_dt.date(),
            version_seq=binding.version_seq,
            require_verified_windows=True,
        )
        if not resolved_sess.is_open:
            raise ValueError(
                f"Exchange {exch} is closed on {ist_dt.date().isoformat()} "
                f"({resolved_sess.session_type.value}); {action_label} rejected."
            )
        if require_windows and not binding.calendar.is_timestamp_in_session(
            exch,
            target_utc,
            timeframe=tf,
            version_seq=binding.version_seq,
        ):
            raise ValueError(
                f"Timestamp {ist_dt.isoformat()} is outside verified {exch} session windows; "
                f"{action_label} rejected."
            )
        return

    if event_utc is not None:
        ist_dt = event_utc.astimezone(MARKET_TZ)
        binding.calendar.resolve_session(
            "SAMPLE",
            ist_dt.date(),
            require_verified_windows=require_windows,
        )


def evaluate_entry_risk_for_account(
    session: Session,
    *,
    account_id: str,
    instrument_id: str,
    signal_id: str | None = None,
    signal_close: Decimal | None = None,
    requested_quantity: int | None = None,
    costs: CostSchedule = DEMO_V1,
    as_of: datetime | None = None,
    mark_prices: dict[str, Decimal] | None = None,
    strict_baseline: bool = False,
    calendar_version_seq: int | None = None,
    calendar_port: ExchangeCalendarPort | None = None,
) -> tuple[RiskDecision, EntryApproval]:
    """Run central Risk Engine evaluation against persisted account state and record RiskDecision."""
    account, limit_row = get_account_with_limits(session, account_id)
    if account.is_paper != 1:
        raise LiveAccountForbiddenError("Cannot evaluate risk on non-paper account.")

    inst = session.get(Instrument, instrument_id)
    if inst is None:
        raise LookupError(f"Instrument not found: {instrument_id}")

    calendar_binding = resolve_exchange_calendar(
        session,
        exchange=inst.exchange,
        calendar_version_seq=calendar_version_seq,
        calendar_port=calendar_port,
    )

    sig_row: Signal | None = None
    timeframe = "1d"
    sig_time_str: str | None = None
    if signal_id is not None:
        sig_row = session.get(Signal, signal_id)
        if sig_row is None:
            raise LookupError(f"Signal not found: {signal_id}")
        if sig_row.instrument_id != instrument_id:
            raise ValueError("Signal belongs to a different instrument.")
        if sig_row.direction != "buy":
            raise ValueError("Entry risk evaluation requires a buy signal.")
        timeframe = sig_row.timeframe
        sig_time_str = sig_row.bar_time.astimezone(timezone.utc).isoformat()

    resolved_series = resolve_candles_as_bars(session, instrument=inst, timeframe=timeframe)
    bars = resolved_series.bars
    data_issues = (
        _series_issues_for_instrument(
            inst,
            bars,
            timeframe=timeframe,
            session=session,
            calendar_binding=calendar_binding,
        )
        if bars
        else ["empty bar series"]
    )
    data_ok = not data_issues

    resolved_close: Decimal
    if signal_close is not None:
        resolved_close = to_decimal(signal_close, name="signal_close")
    elif sig_row is not None:
        sig_utc = sig_row.bar_time.astimezone(timezone.utc)
        matched_bar = next(
            (b for b in bars if parse_timestamp(b.bar_time).astimezone(timezone.utc) == sig_utc),
            None,
        )
        if matched_bar is not None:
            resolved_close = matched_bar.close
        elif bars:
            resolved_close = bars[-1].close
        else:
            raise ValueError("No candle price available for signal evaluation.")
    elif bars:
        resolved_close = bars[-1].close
    else:
        raise ValueError("No market data or signal_close provided for risk evaluation.")

    resolved_marks: dict[str, Decimal] = dict(mark_prices or {})
    if bars and inst.id not in resolved_marks:
        resolved_marks[inst.id] = bars[-1].close
    portfolio = get_portfolio_summary(session, account_id=account.id, mark_prices=resolved_marks)
    limits = to_domain_limits(limit_row)

    try:
        daily_session = ensure_daily_risk_session(
            session,
            account_id=account.id,
            as_of=as_of,
            mark_prices=resolved_marks or None,
            strict_baseline=strict_baseline,
            refresh_existing=True,
            exchange=inst.exchange,
            calendar_version_seq=calendar_binding.version_seq,
            calendar_port=calendar_binding.calendar,
        )
    except (LookupError, ValueError) as exc:
        budget = money(portfolio.cash * limits.risk_fraction, allow_negative=False)
        approval = EntryApproval(
            approved=False,
            reason=f"daily risk baseline unavailable: {exc}",
            quantity=0,
            reference_price=price(resolved_close),
            stop_price=price(resolved_close * (Decimal("1") - limits.stop_fraction)),
            potential_loss=Decimal("0.00"),
            risk_budget=budget,
        )
        decision = record_risk_decision(
            session,
            account_id=account.id,
            signal_id=sig_row.id if sig_row else None,
            approval=approval,
            **calendar_binding.provenance_kwargs(),
        )
        record_audit(
            session,
            actor="risk_service",
            action="risk_evaluated",
            detail=(
                f"account={account.name} instrument={inst.symbol} verdict={decision.verdict} "
                f"qty={decision.quantity} reason={decision.reason}"
            ),
            account_id=account.id,
        )
        return decision, approval

    duplicate_signal = False
    duplicate_order = False
    if sig_row is not None and sig_time_str is not None:
        prior_decisions = list(
            session.scalars(
                select(RiskDecision).where(
                    RiskDecision.account_id == account.id,
                    RiskDecision.signal_id == sig_row.id,
                    RiskDecision.verdict == "approved",
                )
            ).all()
        )
        duplicate_signal = len(prior_decisions) > 0
        strat_row = session.get(StrategyDefinition, sig_row.strategy_id)
        strat_code = strat_row.code if strat_row is not None else STRATEGY_CODE
        order_key = make_order_id(
            make_signal_id(strat_code, inst.symbol, inst.exchange, timeframe, sig_time_str),
            "buy",
        )
        existing_order = session.scalar(
            select(Order).where(
                Order.account_id == account.id,
                Order.idempotency_key == order_key,
            )
        )
        duplicate_order = existing_order is not None

    approval = approve_long_entry(
        signal_close=resolved_close,
        cash=portfolio.cash,
        equity=daily_session.current_equity,
        initial_cash=portfolio.initial_cash,
        peak_equity=max(portfolio.peak_equity, daily_session.peak_equity_snapshot),
        daily_start_equity=daily_session.session_start_equity,
        realized_pnl=daily_session.realized_pnl,
        unrealized_pnl=daily_session.unrealized_pnl,
        trading_costs=daily_session.trading_costs,
        open_positions=portfolio.open_positions_count,
        orders_sent=daily_session.orders_count,
        data_ok=data_ok,
        duplicate_signal=duplicate_signal,
        duplicate_order=duplicate_order,
        limits=limits,
        costs=costs,
        requested_quantity=requested_quantity,
    )

    decision = record_risk_decision(
        session,
        account_id=account.id,
        signal_id=sig_row.id if sig_row else None,
        approval=approval,
        **calendar_binding.provenance_kwargs(),
    )
    record_audit(
        session,
        actor="risk_service",
        action="risk_evaluated",
        detail=f"account={account.name} instrument={inst.symbol} verdict={decision.verdict} qty={decision.quantity} reason={decision.reason}",
        account_id=account.id,
    )
    return decision, approval


def submit_paper_order(
    session: Session,
    *,
    account_id: str,
    instrument_id: str,
    side: str,
    order_type: str,
    requested_quantity: int,
    signal_id: str | None = None,
    risk_decision_id: str | None = None,
    strategy_code: str | None = None,
    timeframe: str = "1d",
    limit_price: Decimal | None = None,
    stop_price: Decimal | None = None,
    idempotency_key: str | None = None,
    submitted_at: datetime | str | None = None,
    calendar_version_seq: int | None = None,
    calendar_port: ExchangeCalendarPort | None = None,
) -> Order:
    """Create a pending paper order linked to account, instrument, signal, and risk decision."""
    if live_order_routing_enabled():
        raise LiveAccountForbiddenError("Live order routing is prohibited.")

    inst = session.get(Instrument, instrument_id)
    if inst is None:
        raise LookupError(f"Instrument not found: {instrument_id}")

    calendar_binding = resolve_exchange_calendar(
        session,
        exchange=inst.exchange,
        calendar_version_seq=calendar_version_seq,
        calendar_port=calendar_port,
    )

    sub_ts: datetime | None = None
    if submitted_at is not None:
        sub_ts = (
            submitted_at.astimezone(timezone.utc)
            if isinstance(submitted_at, datetime)
            else parse_timestamp(submitted_at).astimezone(timezone.utc)
        )

    _validate_trading_session_for_order_or_fill(
        calendar_binding,
        exchange=inst.exchange,
        timeframe=timeframe,
        event_utc=sub_ts,
        action_label="paper order submission",
    )

    daily_session = ensure_daily_risk_session(
        session,
        account_id=account_id,
        as_of=sub_ts,
        refresh_existing=True,
        exchange=inst.exchange,
        calendar_version_seq=calendar_binding.version_seq,
        calendar_port=calendar_binding.calendar,
    )
    if side.strip().lower() == "buy" and daily_session.risk_status != "within_limits":
        raise ValueError(f"Daily risk session blocked new buy order: {daily_session.risk_status}")

    signal_time: datetime | None = None
    resolved_strategy = strategy_code.strip() if strategy_code else None
    if signal_id is not None:
        sig = session.get(Signal, signal_id)
        if sig is None:
            raise LookupError(f"Signal not found: {signal_id}")
        if sig.instrument_id != instrument_id:
            raise ValueError("Signal belongs to a different instrument.")
        signal_time = sig.bar_time
        sig_strat = session.get(StrategyDefinition, sig.strategy_id)
        if sig_strat is not None:
            if resolved_strategy is not None and resolved_strategy != sig_strat.code:
                raise ValueError(
                    f"Order strategy_code '{resolved_strategy}' does not match signal strategy '{sig_strat.code}'."
                )
            resolved_strategy = sig_strat.code

    if not resolved_strategy:
        resolved_strategy = STRATEGY_CODE

    order = create_order(
        session,
        account_id=account_id,
        instrument_id=instrument_id,
        signal_id=signal_id,
        risk_decision_id=risk_decision_id,
        strategy_code=resolved_strategy,
        timeframe=timeframe,
        signal_time=signal_time,
        side=side,
        order_type=order_type,
        requested_quantity=requested_quantity,
        limit_price=limit_price,
        stop_price=stop_price,
        status="pending",
        reason="submitted",
        idempotency_key=idempotency_key,
        submitted_at=sub_ts,
        **calendar_binding.provenance_kwargs(),
    )
    recalculate_daily_risk_session(
        session,
        risk_session=daily_session,
        as_of=sub_ts,
    )
    record_audit(
        session,
        actor="order_service",
        action="paper_order_submitted",
        detail=f"order={order.id} side={order.side} qty={order.requested_quantity} instrument={inst.symbol}",
        account_id=account_id,
    )
    return order


def execute_paper_order(
    session: Session,
    *,
    order_id: str,
    fill_price: Decimal | None = None,
    fill_time: datetime | str | None = None,
    exit_reason: str = "manual_exit",
    costs: CostSchedule = DEMO_V1,
    calendar_version_seq: int | None = None,
    calendar_port: ExchangeCalendarPort | None = None,
) -> Order:
    """Atomically execute a pending/partial paper order, updating cash, position, and journal."""
    if live_order_routing_enabled():
        raise LiveAccountForbiddenError("Live order routing is prohibited.")

    order = session.get(Order, order_id)
    if order is None:
        raise LookupError(f"Order not found: {order_id}")
    if order.status not in {"pending", "partial"}:
        raise ValueError(f"Order {order.id} cannot be executed from status '{order.status}'")

    account, limit_row = get_account_with_limits(session, order.account_id)
    if account.is_paper != 1:
        raise LiveAccountForbiddenError("Cannot execute order on non-paper account.")
    inst = session.get(Instrument, order.instrument_id)
    if inst is None:
        raise LookupError(f"Instrument not found: {order.instrument_id}")

    pinned_seq = calendar_version_seq
    if (
        pinned_seq is None
        and order.calendar_mode == CalendarMode.VERIFIED_REGISTRY.value
        and order.calendar_version_seq is not None
    ):
        pinned_seq = order.calendar_version_seq
    calendar_binding = resolve_exchange_calendar(
        session,
        exchange=inst.exchange,
        calendar_version_seq=pinned_seq,
        calendar_port=calendar_port,
    )

    if fill_time is None:
        exec_time = datetime.now(timezone.utc)
        explicit_exec_utc: datetime | None = None
    elif isinstance(fill_time, datetime):
        exec_time = fill_time.astimezone(timezone.utc)
        explicit_exec_utc = exec_time
    else:
        exec_time = parse_timestamp(fill_time).astimezone(timezone.utc)
        explicit_exec_utc = exec_time

    _validate_trading_session_for_order_or_fill(
        calendar_binding,
        exchange=inst.exchange,
        timeframe=order.timeframe,
        event_utc=explicit_exec_utc,
        action_label="paper order execution",
    )

    remaining_qty = order.requested_quantity - order.filled_quantity
    if remaining_qty <= 0:
        raise ValueError(f"Order {order.id} has no remaining quantity to fill")

    latest_bar = resolve_latest_bar(session, instrument=inst, timeframe=order.timeframe)
    if fill_price is not None:
        raw_price = price(to_decimal(fill_price, name="fill_price"))
    elif order.limit_price is not None:
        raw_price = price(order.limit_price)
    elif latest_bar is not None:
        raw_price = price(latest_bar.close)
    else:
        raise ValueError("No fill_price, limit_price, or market candle available for execution")

    slip_sign = Decimal(1) if order.side == "buy" else Decimal(-1)
    exec_price = price(raw_price * (Decimal(1) + slip_sign * costs.slippage_bps / Decimal("10000")))
    if order.side == "buy" and order.limit_price is not None and exec_price > order.limit_price:
        exec_price = price(order.limit_price)

    notional = money(exec_price * Decimal(remaining_qty), allow_negative=False)
    fees = fee_cash(notional, costs.fee_bps)
    slip_cost = money(abs(exec_price - raw_price) * Decimal(remaining_qty), allow_negative=False)

    # Snapshot opening session baseline BEFORE mutating cash, positions, or executions.
    daily_session = ensure_daily_risk_session(
        session,
        account_id=account.id,
        as_of=exec_time,
        refresh_existing=False,
        exchange=inst.exchange,
        calendar_version_seq=calendar_binding.version_seq,
        calendar_port=calendar_binding.calendar,
    )

    record_execution(
        session,
        order=order,
        quantity=remaining_qty,
        fill_price=exec_price,
        fees=fees,
        slippage=slip_cost,
        filled_at=exec_time,
        reason="filled",
        **calendar_binding.provenance_kwargs(),
    )

    if order.side == "buy":
        existing_pos = get_open_position(
            session,
            account_id=account.id,
            instrument_id=inst.id,
            strategy_code=order.strategy_code,
        )
        if existing_pos is not None:
            raise DuplicateOrderError(
                f"Account already has an open position for {inst.symbol} ({order.strategy_code})."
            )
        debit_for_buy(session, account, notional=notional, fee=fees)
        stop_p = (
            price(order.stop_price)
            if order.stop_price is not None
            else price(exec_price * (Decimal("1") - limit_row.stop_fraction))
        )
        open_position(
            session,
            account_id=account.id,
            instrument_id=inst.id,
            strategy_code=order.strategy_code,
            entry_order=order,
            side="long",
            quantity=remaining_qty,
            average_price=exec_price,
            stop_price=stop_p,
            opened_at=exec_time,
        )
    else:
        pos = get_open_position(
            session,
            account_id=account.id,
            instrument_id=inst.id,
            strategy_code=order.strategy_code,
        )
        if pos is None:
            raise ValueError(f"No open position to sell for {inst.symbol} ({order.strategy_code})")

        apply_corporate_actions_to_position(
            session,
            position=pos,
            as_of_date=exec_time.astimezone(MARKET_TZ).date(),
            actor="execution_service",
        )
        if remaining_qty > pos.quantity:
            raise ValueError(f"Sell quantity {remaining_qty} exceeds open position {pos.quantity}")

        entry_notional = money(pos.average_price * Decimal(remaining_qty), allow_negative=False)
        gross_pnl = money(notional - entry_notional)
        entry_fee = fee_cash(entry_notional, costs.fee_bps)
        total_fees = money(entry_fee + fees, allow_negative=False)
        net_pnl = money(gross_pnl - total_fees)
        remaining_after = pos.quantity - remaining_qty
        open_mtm = (
            money(exec_price * Decimal(remaining_after), allow_negative=False)
            if remaining_after > 0
            else Decimal("0.00")
        )
        credit_from_sell(session, account, notional=notional, fee=fees, open_mtm=open_mtm)
        close_or_reduce_position(
            session,
            position=pos,
            exit_order=order,
            exit_quantity=remaining_qty,
            net_realized_pnl=net_pnl,
            closed_at=exec_time,
        )
        sig_time = order.signal_time or pos.opened_at
        frac_note = (
            f" Unliquidated fractional entitlement retained: {pos.fractional_entitlement} shares (no cash-in-lieu fabricated)."
            if pos.fractional_entitlement > Decimal("0")
            else ""
        )
        record_journal_entry(
            session,
            account_id=account.id,
            position_id=pos.id,
            entry_order_id=pos.entry_order_id,
            exit_order_id=order.id,
            strategy_code=order.strategy_code,
            symbol=inst.symbol,
            exchange=inst.exchange,
            signal_time=sig_time,
            entry_time=pos.opened_at,
            entry_price=pos.average_price,
            exit_time=exec_time,
            exit_price=exec_price,
            quantity=remaining_qty,
            stop_price=pos.stop_price,
            fees=total_fees,
            slippage=slip_cost,
            gross_pnl=gross_pnl,
            net_pnl=net_pnl,
            exit_reason=exit_reason,
            explanation=(
                f"Interactive paper trade on {inst.symbol}@{inst.exchange} via {order.strategy_code}. "
                f"Exit reason: {exit_reason}. Costs: {costs.code}.{frac_note}"
            ),
            fee_schedule=costs.code,
            data_source=latest_bar.source if latest_bar else "sample_file",
            **calendar_binding.provenance_kwargs(),
        )

    summary = get_portfolio_summary(
        session, account_id=account.id, mark_prices={inst.id: exec_price}
    )
    update_peak_equity(session, account, equity=summary.total_equity)
    recalculate_daily_risk_session(
        session,
        risk_session=daily_session,
        as_of=exec_time,
        mark_prices={inst.id: exec_price},
    )
    record_audit(
        session,
        actor="execution_service",
        action="paper_order_executed",
        detail=f"order={order.id} side={order.side} qty={remaining_qty} fill={exec_price} fees={fees}",
        account_id=account.id,
    )
    return order


def close_open_position(
    session: Session,
    *,
    position_id: str,
    fill_price: Decimal | None = None,
    fill_time: datetime | str | None = None,
    exit_reason: str = "manual_exit",
    costs: CostSchedule = DEMO_V1,
    calendar_version_seq: int | None = None,
    calendar_port: ExchangeCalendarPort | None = None,
) -> Order:
    """Create and execute a paper sell order to close an open position atomically."""
    pos = session.get(Position, position_id)
    if pos is None:
        raise LookupError(f"Position not found: {position_id}")
    if pos.status != "open":
        raise ValueError(f"Position {pos.id} is already closed.")

    inst = session.get(Instrument, pos.instrument_id)
    if inst is None:
        raise LookupError(f"Instrument not found: {pos.instrument_id}")

    calendar_binding = resolve_exchange_calendar(
        session,
        exchange=inst.exchange,
        calendar_version_seq=calendar_version_seq,
        calendar_port=calendar_port,
    )

    explicit_utc: datetime | None = None
    if fill_time is not None:
        explicit_utc = (
            fill_time.astimezone(timezone.utc)
            if isinstance(fill_time, datetime)
            else parse_timestamp(fill_time).astimezone(timezone.utc)
        )

    _validate_trading_session_for_order_or_fill(
        calendar_binding,
        exchange=inst.exchange,
        timeframe="1d",
        event_utc=explicit_utc,
        action_label="position close",
    )

    effective_date = (explicit_utc or datetime.now(timezone.utc)).astimezone(MARKET_TZ).date()
    apply_corporate_actions_to_position(
        session,
        position=pos,
        as_of_date=effective_date,
        actor="paper_execution",
    )

    sell_order = create_order(
        session,
        account_id=pos.account_id,
        instrument_id=pos.instrument_id,
        signal_id=None,
        risk_decision_id=None,
        strategy_code=pos.strategy_code,
        timeframe="1d",
        signal_time=pos.opened_at,
        side="sell",
        order_type="market",
        requested_quantity=pos.quantity,
        status="pending",
        reason=exit_reason,
        submitted_at=explicit_utc,
        **calendar_binding.provenance_kwargs(),
    )
    return execute_paper_order(
        session,
        order_id=sell_order.id,
        fill_price=fill_price,
        fill_time=fill_time,
        exit_reason=exit_reason,
        costs=costs,
        calendar_version_seq=calendar_binding.version_seq,
        calendar_port=calendar_binding.calendar,
    )
