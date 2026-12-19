"""Position lifecycle persistence service."""

from datetime import date, datetime, timezone
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.money import money, price
from app.market_data.calendar import MARKET_TZ
from app.market_data.corporate_actions import (
    compute_position_continuity,
    deduplicate_corporate_actions,
    to_corporate_action_inputs,
)
from app.market_data.quality import parse_timestamp
from app.models.tables import CorporateAction, Order, Position, PositionCorporateAction
from app.services.audit import record_audit


def _normalize_utc(ts: datetime | str) -> datetime:
    if isinstance(ts, datetime):
        if ts.tzinfo is None:
            raise ValueError("timestamp must be timezone-aware")
        return ts.astimezone(timezone.utc)
    return parse_timestamp(ts).astimezone(timezone.utc)


def get_open_position(
    session: Session,
    *,
    account_id: str,
    instrument_id: str,
    strategy_code: str,
) -> Position | None:
    return session.scalar(
        select(Position).where(
            Position.account_id == account_id,
            Position.instrument_id == instrument_id,
            Position.strategy_code == strategy_code.strip(),
            Position.status == "open",
        )
    )


def open_position(
    session: Session,
    *,
    account_id: str,
    instrument_id: str,
    strategy_code: str,
    entry_order: Order,
    side: str = "long",
    quantity: int,
    average_price: Decimal,
    stop_price: Decimal,
    target_price: Decimal | None = None,
    opened_at: datetime | str,
) -> Position:
    if quantity <= 0:
        raise ValueError(f"Open position quantity must be positive, got {quantity}")
    if entry_order.account_id != account_id:
        raise ValueError("entry_order belongs to a different account")

    avg = price(average_price)
    stop = price(stop_price)
    if avg <= 0 or stop <= 0:
        raise ValueError("average_price and stop_price must be positive")
    tgt = price(target_price) if target_price is not None else None

    position = Position(
        account_id=account_id,
        instrument_id=instrument_id,
        strategy_code=strategy_code.strip(),
        entry_order_id=entry_order.id,
        exit_order_id=None,
        side=side.strip().lower(),
        quantity=quantity,
        average_price=avg,
        stop_price=stop,
        target_price=tgt,
        original_quantity=quantity,
        original_average_price=avg,
        original_stop_price=stop,
        original_target_price=tgt,
        fractional_entitlement=Decimal("0.000000"),
        status="open",
        opened_at=_normalize_utc(opened_at),
        closed_at=None,
        realized_pnl=Decimal("0.00"),
    )
    session.add(position)
    session.flush()
    return position


def close_or_reduce_position(
    session: Session,
    *,
    position: Position,
    exit_order: Order,
    exit_quantity: int,
    net_realized_pnl: Decimal,
    closed_at: datetime | str,
) -> Position:
    if position.status != "open":
        raise ValueError(f"Cannot exit non-open position: {position.id}")
    if exit_order.account_id != position.account_id:
        raise ValueError("exit_order belongs to a different account")
    if exit_quantity <= 0 or exit_quantity > position.quantity:
        raise ValueError(
            f"Invalid exit_quantity={exit_quantity} for open quantity={position.quantity}"
        )

    position.realized_pnl = money(position.realized_pnl + money(net_realized_pnl))
    position.exit_order_id = exit_order.id
    position.quantity -= exit_quantity

    if position.quantity == 0:
        position.status = "closed"
        position.closed_at = _normalize_utc(closed_at)

    session.flush()
    return position


def list_position_corporate_actions(
    session: Session,
    *,
    position_id: str,
) -> list[PositionCorporateAction]:
    """Return all corporate action continuity adjustments recorded on a position."""
    return list(
        session.scalars(
            select(PositionCorporateAction)
            .where(PositionCorporateAction.position_id == position_id)
            .order_by(PositionCorporateAction.ex_date.asc(), PositionCorporateAction.applied_at.asc())
        ).all()
    )


def apply_corporate_actions_to_position(
    session: Session,
    *,
    position: Position,
    as_of_date: date | None = None,
    actor: str = "paper_engine",
) -> list[PositionCorporateAction]:
    """Idempotently apply split/bonus continuity across ex-dates for an open paper position.

    Never modifies `account.cash` or fabricates cash-in-lieu proceeds for fractional shares.
    Only actions with `opened_local_date < ex_date <= effective_as_of` are applied.
    """
    if position.status != "open" or position.quantity <= 0:
        return []

    effective_as_of = as_of_date or datetime.now(timezone.utc).astimezone(MARKET_TZ).date()
    open_local_date = _normalize_utc(position.opened_at).astimezone(MARKET_TZ).date()

    ca_rows = list(
        session.scalars(
            select(CorporateAction)
            .where(
                CorporateAction.instrument_id == position.instrument_id,
                CorporateAction.action_type.in_(("split", "bonus")),
                CorporateAction.ex_date > open_local_date,
                CorporateAction.ex_date <= effective_as_of,
            )
            .order_by(
                CorporateAction.ex_date.asc(),
                CorporateAction.action_type.asc(),
                CorporateAction.source.asc(),
                CorporateAction.id.asc(),
            )
        ).all()
    )
    if not ca_rows:
        return []

    deduped, _ = deduplicate_corporate_actions(to_corporate_action_inputs(ca_rows))
    if not deduped:
        return []

    existing_rows = list_position_corporate_actions(session, position_id=position.id)
    applied_ids = {row.corporate_action_id for row in existing_rows}
    applied_signatures = {(row.action_type.strip().lower(), row.ex_date) for row in existing_rows}

    if position.original_quantity is None:
        position.original_quantity = position.quantity
        position.original_average_price = position.average_price
        position.original_stop_price = position.stop_price
        position.original_target_price = position.target_price

    created: list[PositionCorporateAction] = []
    for act in deduped:
        sig = (act.action_type.strip().lower(), act.ex_date)
        if act.action_id in applied_ids or sig in applied_signatures:
            continue

        calc = compute_position_continuity(
            quantity=position.quantity,
            average_price=position.average_price,
            stop_price=position.stop_price,
            target_price=position.target_price,
            current_fractional_entitlement=position.fractional_entitlement,
            action=act,
        )

        position.quantity = calc.after_quantity
        position.average_price = calc.after_average_price
        position.stop_price = calc.after_stop_price
        position.target_price = calc.after_target_price
        position.fractional_entitlement = calc.after_fractional_entitlement

        record = PositionCorporateAction(
            account_id=position.account_id,
            position_id=position.id,
            corporate_action_id=act.action_id,
            action_type=calc.action_type,
            ex_date=calc.ex_date,
            share_factor=calc.share_factor,
            fractional_delta=calc.fractional_delta,
            before_quantity=calc.before_quantity,
            after_quantity=calc.after_quantity,
            before_average_price=calc.before_average_price,
            after_average_price=calc.after_average_price,
            before_stop_price=calc.before_stop_price,
            after_stop_price=calc.after_stop_price,
            before_target_price=calc.before_target_price,
            after_target_price=calc.after_target_price,
            before_fractional_entitlement=calc.before_fractional_entitlement,
            after_fractional_entitlement=calc.after_fractional_entitlement,
            notes=calc.notes,
        )
        session.add(record)
        session.flush()
        created.append(record)
        applied_ids.add(act.action_id)
        applied_signatures.add(sig)

        record_audit(
            session,
            actor=actor,
            action="position_corporate_action",
            detail=f"position={position.id} ca={act.action_id} {calc.notes}",
            account_id=position.account_id,
        )

    return created


def reconcile_account_positions_corporate_actions(
    session: Session,
    *,
    account_id: str,
    as_of_date: date | None = None,
    actor: str = "paper_engine",
) -> list[PositionCorporateAction]:
    """Reconcile all open paper positions for an account across eligible split/bonus ex-dates."""
    open_positions = list(
        session.scalars(
            select(Position)
            .where(Position.account_id == account_id, Position.status == "open")
            .order_by(Position.opened_at.asc())
        ).all()
    )
    all_applied: list[PositionCorporateAction] = []
    for pos in open_positions:
        all_applied.extend(
            apply_corporate_actions_to_position(
                session,
                position=pos,
                as_of_date=as_of_date,
                actor=actor,
            )
        )
    return all_applied
