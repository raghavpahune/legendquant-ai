"""Paper order persistence and duplicate-order protection service."""

from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.money import price
from app.execution.live_disabled import live_order_routing_enabled
from app.market_data.quality import parse_timestamp
from app.models.tables import Account, Order, RiskDecision
from app.services.calendar_registry import normalize_calendar_provenance
from app.services.exceptions import DuplicateOrderError, LiveAccountForbiddenError


def _normalize_optional_utc(ts: datetime | str | None) -> datetime | None:
    if ts is None:
        return None
    if isinstance(ts, datetime):
        if ts.tzinfo is None:
            raise ValueError("signal_time must be timezone-aware")
        return ts.astimezone(timezone.utc)
    return parse_timestamp(ts).astimezone(timezone.utc)


def create_order(
    session: Session,
    *,
    account_id: str,
    instrument_id: str,
    signal_id: str | None,
    risk_decision_id: str | None,
    strategy_code: str,
    timeframe: str = "1d",
    signal_time: datetime | str | None = None,
    side: str,
    order_type: str,
    requested_quantity: int,
    limit_price: Decimal | None = None,
    stop_price: Decimal | None = None,
    status: str = "pending",
    reason: str = "",
    idempotency_key: str | None = None,
    submitted_at: datetime | str | None = None,
    calendar_version_seq: int | None = None,
    calendar_version_tag: str | None = None,
    calendar_mode: str = "legacy_pre_0007",
) -> Order:
    if live_order_routing_enabled():
        raise LiveAccountForbiddenError("Live order routing must remain disabled.")

    account = session.get(Account, account_id)
    if account is None:
        raise LookupError(f"Account not found: {account_id}")
    if account.is_paper != 1:
        raise LiveAccountForbiddenError("Refusing order creation on non-paper account.")

    clean_side = side.strip().lower()
    if clean_side not in {"buy", "sell"}:
        raise ValueError(f"Invalid order side: {side!r}")

    if clean_side == "buy":
        if risk_decision_id is None:
            raise ValueError("Buy orders require an approved risk_decision_id")
        decision = session.get(RiskDecision, risk_decision_id)
        if decision is None or decision.verdict != "approved":
            raise ValueError("Buy orders require a RiskDecision with verdict='approved'")

    if requested_quantity <= 0:
        raise ValueError(f"requested_quantity must be positive, got {requested_quantity}")

    if idempotency_key is not None:
        existing = session.scalar(
            select(Order).where(
                Order.account_id == account_id,
                Order.idempotency_key == idempotency_key,
            )
        )
        if existing is not None:
            raise DuplicateOrderError(
                f"Duplicate order blocked for account={account_id}, key={idempotency_key}"
            )

    cal_seq, cal_tag, cal_mode = normalize_calendar_provenance(
        calendar_version_seq=calendar_version_seq,
        calendar_version_tag=calendar_version_tag,
        calendar_mode=calendar_mode,
    )

    order = Order(
        account_id=account_id,
        instrument_id=instrument_id,
        signal_id=signal_id,
        risk_decision_id=risk_decision_id,
        strategy_code=strategy_code.strip(),
        timeframe=timeframe.strip(),
        signal_time=_normalize_optional_utc(signal_time),
        side=clean_side,
        order_type=order_type.strip().lower(),
        requested_quantity=requested_quantity,
        filled_quantity=0,
        limit_price=price(limit_price) if limit_price is not None else None,
        stop_price=price(stop_price) if stop_price is not None else None,
        status=status.strip().lower(),
        reason=reason.strip(),
        idempotency_key=idempotency_key,
        calendar_version_seq=cal_seq,
        calendar_version_tag=cal_tag,
        calendar_mode=cal_mode,
        **(
            {"submitted_at": _normalize_optional_utc(submitted_at)}
            if submitted_at is not None
            else {}
        ),
    )
    try:
        with session.begin_nested():
            session.add(order)
            session.flush()
    except IntegrityError as exc:
        if idempotency_key is not None:
            raise DuplicateOrderError(
                f"Duplicate order blocked for account={account_id}, key={idempotency_key}"
            ) from exc
        raise
    return order


def update_order_status(
    session: Session,
    order: Order,
    *,
    status: str,
    filled_quantity: int | None = None,
    reason: str | None = None,
) -> Order:
    if filled_quantity is not None:
        if filled_quantity < 0 or filled_quantity > order.requested_quantity:
            raise ValueError(
                f"Invalid filled_quantity={filled_quantity} for requested={order.requested_quantity}"
            )
        order.filled_quantity = filled_quantity
    order.status = status.strip().lower()
    if reason is not None:
        order.reason = reason.strip()
    session.flush()
    return order
