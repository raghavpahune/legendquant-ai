"""Paper execution fill persistence service."""

from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy.orm import Session

from app.core.money import money, price
from app.market_data.quality import parse_timestamp
from app.models.tables import Execution, Order


def _normalize_utc(ts: datetime | str) -> datetime:
    if isinstance(ts, datetime):
        if ts.tzinfo is None:
            raise ValueError("filled_at must be timezone-aware")
        return ts.astimezone(timezone.utc)
    return parse_timestamp(ts).astimezone(timezone.utc)


def record_execution(
    session: Session,
    *,
    order: Order,
    quantity: int,
    fill_price: Decimal,
    fees: Decimal,
    slippage: Decimal,
    filled_at: datetime | str,
    reason: str | None = None,
) -> Execution:
    if quantity <= 0:
        raise ValueError(f"Execution quantity must be positive, got {quantity}")
    new_filled = order.filled_quantity + quantity
    if new_filled > order.requested_quantity:
        raise ValueError(
            f"Execution quantity {quantity} exceeds remaining order quantity "
            f"({order.requested_quantity - order.filled_quantity})"
        )

    exec_price = price(fill_price)
    if exec_price <= 0:
        raise ValueError(f"Execution price must be positive, got {exec_price}")
    exec_fees = money(fees, allow_negative=False)
    exec_slip = money(slippage, allow_negative=False)

    execution = Execution(
        order_id=order.id,
        quantity=quantity,
        price=exec_price,
        fees=exec_fees,
        slippage=exec_slip,
        filled_at=_normalize_utc(filled_at),
    )
    session.add(execution)

    order.filled_quantity = new_filled
    order.status = "filled" if new_filled == order.requested_quantity else "partial"
    if reason is not None:
        order.reason = reason.strip()

    session.flush()
    return execution
