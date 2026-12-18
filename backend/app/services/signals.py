"""Signal persistence service with duplicate-signal protection."""

from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.money import to_decimal
from app.market_data.quality import parse_timestamp
from app.models.tables import Signal
from app.services.exceptions import DuplicateSignalError


def _normalize_utc(bar_time: datetime | str) -> datetime:
    if isinstance(bar_time, datetime):
        if bar_time.tzinfo is None:
            raise ValueError("bar_time must be timezone-aware")
        return bar_time.astimezone(timezone.utc)
    return parse_timestamp(bar_time).astimezone(timezone.utc)


def record_signal(
    session: Session,
    *,
    strategy_id: str,
    instrument_id: str,
    timeframe: str,
    bar_time: datetime | str,
    direction: str,
    explanation: str,
    probability: Decimal | None = None,
    allow_existing: bool = False,
) -> tuple[Signal, bool]:
    utc_time = _normalize_utc(bar_time)
    clean_dir = direction.strip().lower()
    if clean_dir not in {"buy", "sell"}:
        raise ValueError(f"Unsupported signal direction: {direction!r}")

    prob = to_decimal(probability, name="probability") if probability is not None else None
    existing = session.scalar(
        select(Signal).where(
            Signal.strategy_id == strategy_id,
            Signal.instrument_id == instrument_id,
            Signal.timeframe == timeframe.strip(),
            Signal.bar_time == utc_time,
        )
    )
    if existing is not None:
        if allow_existing:
            return existing, False
        raise DuplicateSignalError(
            f"Signal already exists for strategy={strategy_id}, instrument={instrument_id}, "
            f"timeframe={timeframe}, bar_time={utc_time.isoformat()}"
        )

    signal = Signal(
        strategy_id=strategy_id,
        instrument_id=instrument_id,
        timeframe=timeframe.strip(),
        bar_time=utc_time,
        direction=clean_dir,
        explanation=explanation.strip(),
        probability=prob,
    )
    try:
        with session.begin_nested():
            session.add(signal)
            session.flush()
    except IntegrityError as exc:
        if allow_existing:
            existing = session.scalar(
                select(Signal).where(
                    Signal.strategy_id == strategy_id,
                    Signal.instrument_id == instrument_id,
                    Signal.timeframe == timeframe.strip(),
                    Signal.bar_time == utc_time,
                )
            )
            if existing is not None:
                return existing, False
        raise DuplicateSignalError("Duplicate signal blocked by database constraint") from exc
    return signal, True
