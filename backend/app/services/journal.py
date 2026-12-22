"""Trade journal persistence and retrieval service."""

from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.money import money, price
from app.market_data.quality import parse_timestamp
from app.models.tables import JournalEntry
from app.services.calendar_registry import normalize_calendar_provenance


def _normalize_utc(ts: datetime | str) -> datetime:
    if isinstance(ts, datetime):
        if ts.tzinfo is None:
            raise ValueError("journal timestamp must be timezone-aware")
        return ts.astimezone(timezone.utc)
    return parse_timestamp(ts).astimezone(timezone.utc)


def record_journal_entry(
    session: Session,
    *,
    account_id: str,
    position_id: str,
    entry_order_id: str | None,
    exit_order_id: str | None,
    strategy_code: str,
    symbol: str,
    exchange: str,
    signal_time: datetime | str,
    entry_time: datetime | str,
    entry_price: Decimal,
    exit_time: datetime | str,
    exit_price: Decimal,
    quantity: int,
    stop_price: Decimal,
    fees: Decimal,
    slippage: Decimal,
    gross_pnl: Decimal,
    net_pnl: Decimal,
    exit_reason: str,
    explanation: str,
    fee_schedule: str,
    data_source: str,
    model_version: str | None = None,
    calendar_version_seq: int | None = None,
    calendar_version_tag: str | None = None,
    calendar_mode: str = "legacy_pre_0007",
) -> JournalEntry:
    cal_seq, cal_tag, cal_mode = normalize_calendar_provenance(
        calendar_version_seq=calendar_version_seq,
        calendar_version_tag=calendar_version_tag,
        calendar_mode=calendar_mode,
    )
    entry = JournalEntry(
        account_id=account_id,
        position_id=position_id,
        entry_order_id=entry_order_id,
        exit_order_id=exit_order_id,
        strategy_code=strategy_code.strip(),
        symbol=symbol.strip().upper(),
        exchange=exchange.strip().upper(),
        signal_time=_normalize_utc(signal_time),
        entry_time=_normalize_utc(entry_time),
        entry_price=price(entry_price),
        exit_time=_normalize_utc(exit_time),
        exit_price=price(exit_price),
        quantity=quantity,
        stop_price=price(stop_price),
        fees=money(fees, allow_negative=False),
        slippage=money(slippage, allow_negative=False),
        gross_pnl=money(gross_pnl),
        net_pnl=money(net_pnl),
        exit_reason=exit_reason.strip(),
        explanation=explanation.strip(),
        fee_schedule=fee_schedule.strip(),
        model_version=model_version,
        data_source=data_source.strip(),
        calendar_version_seq=cal_seq,
        calendar_version_tag=cal_tag,
        calendar_mode=cal_mode,
    )
    session.add(entry)
    session.flush()
    return entry


def list_journal_entries(
    session: Session,
    *,
    account_id: str,
    limit: int = 100,
) -> list[JournalEntry]:
    stmt = (
        select(JournalEntry)
        .where(JournalEntry.account_id == account_id)
        .order_by(JournalEntry.exit_time.desc())
        .limit(limit)
    )
    return list(session.scalars(stmt).all())
