"""End-to-end atomic paper-trading workflow connecting domain logic to SQLAlchemy persistence."""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, timezone
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.core.money import money
from app.database.session import session_scope
from app.execution.costs import DEMO_V1, CostSchedule
from app.execution.live_disabled import live_order_routing_enabled
from app.execution.paper.simulator import CompletedTrade, SimOrder, simulate
from app.market_data.bars import Bar
from app.market_data.calendar import ExchangeCalendarPort
from app.market_data.quality import parse_timestamp
from app.models.tables import Account, Order, Position, RiskDecision, Signal
from app.risk.engine import RiskLimits, make_signal_id
from app.services.accounts import (
    get_account_by_name,
    get_account_with_limits,
    get_or_create_demo_account,
)
from app.services.audit import record_audit
from app.services.calendar_registry import resolve_exchange_calendar
from app.services.exceptions import LiveAccountForbiddenError
from app.services.executions import record_execution
from app.services.journal import record_journal_entry
from app.services.market_data import ingest_bars, load_candles_as_bars
from app.services.orders import create_order
from app.services.portfolio import credit_from_sell, debit_for_buy, update_peak_equity
from app.services.positions import close_or_reduce_position, get_open_position, open_position
from app.services.risk_decisions import record_risk_decision, to_domain_limits
from app.services.signals import record_signal
from app.services.strategies import ensure_sample_strategy


@dataclass(frozen=True)
class PaperRunSummary:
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


def _existing_account_signal_ids(
    session: Session,
    *,
    account_id: str,
    strategy_id: str,
    strategy_code: str,
    instrument_id: str,
    symbol: str,
    exchange: str,
    timeframe: str,
) -> set[str]:
    rows = session.scalars(
        select(Signal.bar_time)
        .join(RiskDecision, RiskDecision.signal_id == Signal.id)
        .where(
            RiskDecision.account_id == account_id,
            Signal.strategy_id == strategy_id,
            Signal.instrument_id == instrument_id,
            Signal.timeframe == timeframe,
        )
    ).all()
    return {
        make_signal_id(
            strategy_code,
            symbol,
            exchange,
            timeframe,
            bt.astimezone(timezone.utc).isoformat(),
        )
        for bt in rows
    }


def _find_matching_trade(
    trades: list[CompletedTrade],
    sell_order: SimOrder,
    consumed_trade_indexes: set[int],
) -> CompletedTrade:
    for idx, trade in enumerate(trades):
        if idx in consumed_trade_indexes:
            continue
        if (
            trade.signal_time == sell_order.signal_time
            and trade.exit_time == sell_order.fill_time
            and trade.quantity == sell_order.filled_quantity
            and trade.exit_price == sell_order.fill_price
        ):
            consumed_trade_indexes.add(idx)
            return trade
    raise RuntimeError(f"No matching CompletedTrade found for sell order at {sell_order.fill_time}")


def run_paper_trading_workflow(
    session_factory: sessionmaker[Session],
    bars: list[Bar],
    *,
    account_name: str | None = None,
    initial_cash: Decimal = Decimal("1000000.00"),
    limits: RiskLimits | None = None,
    costs: CostSchedule = DEMO_V1,
    volume_participation: Decimal = Decimal("1.0"),
    target_fraction: Decimal | None = None,
    holidays: Iterable[date] | None = None,
    calendar_version_seq: int | None = None,
    calendar_port: ExchangeCalendarPort | None = None,
) -> PaperRunSummary:
    """Validate sample/market bars, simulate, and persist everything in one atomic transaction."""
    if live_order_routing_enabled():
        raise LiveAccountForbiddenError("Live order routing is prohibited.")

    with session_scope(session_factory) as session:
        instrument, ingested_candles = ingest_bars(
            session,
            bars,
            holidays=holidays,
            calendar_version_seq=calendar_version_seq,
            calendar_port=calendar_port,
        )
        calendar_binding = resolve_exchange_calendar(
            session,
            exchange=instrument.exchange,
            calendar_version_seq=calendar_version_seq,
            calendar_port=calendar_port,
        )
        strategy = ensure_sample_strategy(session)

        if account_name is None:
            account, limit_row = get_or_create_demo_account(
                session, initial_cash=initial_cash, limits=limits
            )
        else:
            found = get_account_by_name(session, account_name)
            if found is None:
                raise LookupError(f"Paper account not found: {account_name}")
            account, limit_row = get_account_with_limits(session, found.id)

        if account.is_paper != 1:
            raise LiveAccountForbiddenError("Cannot run workflow on non-paper account.")

        effective_limits = limits or to_domain_limits(limit_row)
        timeframe = bars[0].timeframe
        source = bars[0].source

        db_bars = load_candles_as_bars(
            session, instrument=instrument, timeframe=timeframe, source=source
        )

        seen_signals = _existing_account_signal_ids(
            session,
            account_id=account.id,
            strategy_id=strategy.id,
            strategy_code=strategy.code,
            instrument_id=instrument.id,
            symbol=instrument.symbol,
            exchange=instrument.exchange,
            timeframe=timeframe,
        )
        submitted_orders = {
            key
            for key in session.scalars(
                select(Order.idempotency_key).where(
                    Order.account_id == account.id,
                    Order.idempotency_key.is_not(None),
                )
            ).all()
            if key is not None
        }

        sim = simulate(
            db_bars,
            limits=effective_limits,
            costs=costs,
            initial_cash=money(account.cash, allow_negative=False),
            volume_participation=volume_participation,
            target_fraction=target_fraction,
            seen_signals=seen_signals,
            submitted_orders=submitted_orders,
            holidays=holidays,
        )

        signals_created = 0
        decisions_created = 0
        orders_created = 0
        executions_created = 0
        journals_created = 0
        skipped_duplicates = 0

        signal_by_time: dict[str, Signal] = {}
        decision_by_time: dict[str, RiskDecision] = {}

        for event in sim.risk_events:
            sig_utc = parse_timestamp(event.signal_time).astimezone(timezone.utc)
            sig_key = make_signal_id(
                strategy.code,
                instrument.symbol,
                instrument.exchange,
                timeframe,
                event.signal_time,
            )
            sig_row, was_created = record_signal(
                session,
                strategy_id=strategy.id,
                instrument_id=instrument.id,
                timeframe=timeframe,
                bar_time=sig_utc,
                direction="buy",
                explanation=f"SMA({timeframe}) bullish cross on {instrument.symbol}@{instrument.exchange}",
                allow_existing=True,
            )
            if was_created:
                signals_created += 1
            signal_by_time[event.signal_time] = sig_row

            if sig_key in seen_signals:
                skipped_duplicates += 1
                continue

            dec_row = record_risk_decision(
                session,
                account_id=account.id,
                signal_id=sig_row.id,
                verdict=event.verdict,
                reason=event.reason,
                quantity=event.quantity,
                potential_loss=Decimal(event.potential_loss),
                **calendar_binding.provenance_kwargs(),
            )
            decisions_created += 1
            decision_by_time[event.signal_time] = dec_row

        active_position: Position | None = get_open_position(
            session,
            account_id=account.id,
            instrument_id=instrument.id,
            strategy_code=strategy.code,
        )
        active_entry_order: Order | None = None
        consumed_trades: set[int] = set()
        sell_seq_by_signal: dict[str, int] = {}

        for sim_order in sim.orders:
            sig_row = signal_by_time.get(sim_order.signal_time)
            sig_utc = parse_timestamp(sim_order.signal_time).astimezone(timezone.utc)

            if sim_order.side == "buy":
                dec_row = decision_by_time.get(sim_order.signal_time)
                if dec_row is None:
                    raise RuntimeError(
                        f"Missing RiskDecision for buy order at {sim_order.signal_time}"
                    )
                idem_key = f"{strategy.code}|{instrument.symbol}|{instrument.exchange}|{timeframe}|{sig_utc.isoformat()}|buy"
                order_row = create_order(
                    session,
                    account_id=account.id,
                    instrument_id=instrument.id,
                    signal_id=sig_row.id if sig_row else None,
                    risk_decision_id=dec_row.id,
                    strategy_code=strategy.code,
                    timeframe=timeframe,
                    signal_time=sig_utc,
                    side="buy",
                    order_type=sim_order.order_type,
                    requested_quantity=sim_order.requested_quantity,
                    limit_price=Decimal(sim_order.limit_price) if sim_order.limit_price else None,
                    stop_price=Decimal(sim_order.stop_price) if sim_order.stop_price else None,
                    status=sim_order.status if sim_order.status in {"rejected", "expired"} else "pending",
                    reason=sim_order.reason,
                    idempotency_key=idem_key,
                    **calendar_binding.provenance_kwargs(),
                )
                orders_created += 1

                if sim_order.filled_quantity > 0 and sim_order.fill_price and sim_order.fill_time:
                    fill_p = Decimal(sim_order.fill_price)
                    fee_val = Decimal(sim_order.fees)
                    slip_val = Decimal(sim_order.slippage)
                    record_execution(
                        session,
                        order=order_row,
                        quantity=sim_order.filled_quantity,
                        fill_price=fill_p,
                        fees=fee_val,
                        slippage=slip_val,
                        filled_at=sim_order.fill_time,
                        reason=sim_order.reason,
                        **calendar_binding.provenance_kwargs(),
                    )
                    executions_created += 1

                    notional = money(fill_p * Decimal(sim_order.filled_quantity), allow_negative=False)
                    debit_for_buy(session, account, notional=notional, fee=fee_val)

                    stop_p = fill_p * (Decimal("1") - effective_limits.stop_fraction)
                    tgt_p = (
                        fill_p * (Decimal("1") + target_fraction)
                        if target_fraction is not None
                        else None
                    )
                    active_position = open_position(
                        session,
                        account_id=account.id,
                        instrument_id=instrument.id,
                        strategy_code=strategy.code,
                        entry_order=order_row,
                        side="long",
                        quantity=sim_order.filled_quantity,
                        average_price=fill_p,
                        stop_price=stop_p,
                        target_price=tgt_p,
                        opened_at=sim_order.fill_time,
                    )
                    active_entry_order = order_row

            elif sim_order.side == "sell":
                if active_position is None:
                    raise RuntimeError(
                        f"Sell order at {sim_order.fill_time} without active open position"
                    )
                seq = sell_seq_by_signal.get(sim_order.signal_time, 0) + 1
                sell_seq_by_signal[sim_order.signal_time] = seq
                idem_key = f"{strategy.code}|{instrument.symbol}|{instrument.exchange}|{timeframe}|{sig_utc.isoformat()}|sell|{seq}"

                sell_order = create_order(
                    session,
                    account_id=account.id,
                    instrument_id=instrument.id,
                    signal_id=sig_row.id if sig_row else None,
                    risk_decision_id=None,
                    strategy_code=strategy.code,
                    timeframe=timeframe,
                    signal_time=sig_utc,
                    side="sell",
                    order_type=sim_order.order_type,
                    requested_quantity=sim_order.requested_quantity,
                    limit_price=Decimal(sim_order.limit_price) if sim_order.limit_price else None,
                    stop_price=Decimal(sim_order.stop_price) if sim_order.stop_price else None,
                    status="pending",
                    reason=sim_order.reason,
                    idempotency_key=idem_key,
                    **calendar_binding.provenance_kwargs(),
                )
                orders_created += 1

                if sim_order.filled_quantity > 0 and sim_order.fill_price and sim_order.fill_time:
                    fill_p = Decimal(sim_order.fill_price)
                    fee_val = Decimal(sim_order.fees)
                    slip_val = Decimal(sim_order.slippage)
                    record_execution(
                        session,
                        order=sell_order,
                        quantity=sim_order.filled_quantity,
                        fill_price=fill_p,
                        fees=fee_val,
                        slippage=slip_val,
                        filled_at=sim_order.fill_time,
                        reason=sim_order.reason,
                        **calendar_binding.provenance_kwargs(),
                    )
                    executions_created += 1

                    matched_trade = _find_matching_trade(sim.trades, sim_order, consumed_trades)
                    exit_notional = money(
                        fill_p * Decimal(sim_order.filled_quantity), allow_negative=False
                    )
                    remaining_after = active_position.quantity - sim_order.filled_quantity
                    remaining_mtm = (
                        money(fill_p * Decimal(remaining_after), allow_negative=False)
                        if remaining_after > 0
                        else Decimal("0.00")
                    )
                    credit_from_sell(
                        session,
                        account,
                        notional=exit_notional,
                        fee=fee_val,
                        open_mtm=remaining_mtm,
                    )

                    pos_id = active_position.id
                    entry_ord_id = active_entry_order.id if active_entry_order else active_position.entry_order_id
                    updated_pos = close_or_reduce_position(
                        session,
                        position=active_position,
                        exit_order=sell_order,
                        exit_quantity=sim_order.filled_quantity,
                        net_realized_pnl=Decimal(matched_trade.net_pnl),
                        closed_at=sim_order.fill_time,
                    )
                    record_journal_entry(
                        session,
                        account_id=account.id,
                        position_id=pos_id,
                        entry_order_id=entry_ord_id,
                        exit_order_id=sell_order.id,
                        strategy_code=strategy.code,
                        symbol=instrument.symbol,
                        exchange=instrument.exchange,
                        signal_time=matched_trade.signal_time,
                        entry_time=matched_trade.entry_time,
                        entry_price=Decimal(matched_trade.entry_price),
                        exit_time=matched_trade.exit_time,
                        exit_price=Decimal(matched_trade.exit_price),
                        quantity=matched_trade.quantity,
                        stop_price=Decimal(matched_trade.stop_price),
                        fees=Decimal(matched_trade.fees),
                        slippage=Decimal(matched_trade.slippage),
                        gross_pnl=Decimal(matched_trade.gross_pnl),
                        net_pnl=Decimal(matched_trade.net_pnl),
                        exit_reason=matched_trade.exit_reason,
                        explanation=matched_trade.explanation,
                        fee_schedule=matched_trade.fee_schedule,
                        data_source=source,
                        **calendar_binding.provenance_kwargs(),
                    )
                    journals_created += 1

                    if updated_pos.status == "closed":
                        active_position = None
                        active_entry_order = None

        update_peak_equity(session, account, equity=sim.peak_equity)

        open_count = len(
            session.scalars(
                select(Position.id).where(
                    Position.account_id == account.id,
                    Position.status == "open",
                )
            ).all()
        )
        record_audit(
            session,
            actor="paper_workflow",
            action="paper_simulation_persisted",
            detail=(
                f"account={account.name} symbol={instrument.symbol}@{instrument.exchange} "
                f"candles={len(ingested_candles)} signals={signals_created} "
                f"orders={orders_created} executions={executions_created} "
                f"journals={journals_created} skipped_dup_signals={skipped_duplicates}"
            ),
            account_id=account.id,
        )

        return PaperRunSummary(
            account_id=account.id,
            account_name=account.name,
            candles_ingested=len(ingested_candles),
            signals_created=signals_created,
            risk_decisions_created=decisions_created,
            orders_created=orders_created,
            executions_created=executions_created,
            journal_entries_created=journals_created,
            skipped_duplicate_signals=skipped_duplicates,
            ending_cash=money(account.cash, allow_negative=False),
            peak_equity=money(account.peak_equity, allow_negative=False),
            realized_pnl=sim.realized_pnl,
            open_positions=open_count,
        )
