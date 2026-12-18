"""Position lifecycle persistence service."""

from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.money import money, price
from app.market_data.quality import parse_timestamp
from app.models.tables import Order, Position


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
