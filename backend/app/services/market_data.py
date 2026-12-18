"""Market-data ingestion and chronological candle retrieval service."""

from collections.abc import Iterable
from datetime import date, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.money import price
from app.market_data.bars import Bar
from app.market_data.quality import parse_timestamp, series_issues
from app.models.tables import Candle, Instrument
from app.services.exceptions import ProvenanceMismatchError
from app.services.instruments import get_or_create_instrument


def ingest_bars(
    session: Session,
    bars: list[Bar],
    *,
    instrument: Instrument | None = None,
    holidays: Iterable[date] | None = None,
    provenance: str | None = None,
) -> tuple[Instrument, list[Candle]]:
    """Validate and idempotently persist OHLCV bars as UTC Candles."""
    issues = series_issues(bars, holidays=holidays)
    if issues:
        raise ValueError(f"Market data failed validation: {'; '.join(issues)}")

    sample_bar = bars[0]
    sources = {b.source for b in bars}
    if len(sources) != 1:
        raise ValueError(f"Mixed sources in single ingestion batch: {sorted(sources)}")
    source = sample_bar.source

    is_sample = source == "sample_file"
    resolved_provenance = provenance or ("synthetic_sample" if is_sample else "historical_import")
    if is_sample and resolved_provenance != "synthetic_sample":
        raise ProvenanceMismatchError("sample_file bars require synthetic_sample provenance")
    if not is_sample and resolved_provenance == "synthetic_sample":
        raise ProvenanceMismatchError("Non-sample source bars cannot use synthetic_sample provenance")

    if instrument is None:
        instrument = get_or_create_instrument(
            session,
            symbol=sample_bar.symbol,
            exchange=sample_bar.exchange,
            is_sample=is_sample,
            provenance=resolved_provenance,
        )
    else:
        if instrument.provenance != resolved_provenance or instrument.is_sample != (1 if is_sample else 0):
            raise ProvenanceMismatchError(
                f"Instrument provenance '{instrument.provenance}' does not match '{resolved_provenance}'"
            )

    existing_times = set(
        session.scalars(
            select(Candle.bar_time).where(
                Candle.instrument_id == instrument.id,
                Candle.timeframe == sample_bar.timeframe,
                Candle.source == source,
            )
        ).all()
    )

    created: list[Candle] = []
    for bar in bars:
        utc_time = parse_timestamp(bar.bar_time).astimezone(timezone.utc)
        if utc_time in existing_times:
            continue
        candle = Candle(
            instrument_id=instrument.id,
            timeframe=bar.timeframe,
            bar_time=utc_time,
            open=price(bar.open),
            high=price(bar.high),
            low=price(bar.low),
            close=price(bar.close),
            volume=bar.volume,
            source=bar.source,
            quality_status=bar.quality_status,
        )
        session.add(candle)
        created.append(candle)
        existing_times.add(utc_time)

    session.flush()
    return instrument, created


def load_candles_as_bars(
    session: Session,
    *,
    instrument: Instrument,
    timeframe: str = "1d",
    source: str | None = None,
) -> list[Bar]:
    """Load persisted candles ordered chronologically in UTC as domain Bar objects."""
    stmt = (
        select(Candle)
        .where(
            Candle.instrument_id == instrument.id,
            Candle.timeframe == timeframe,
        )
        .order_by(Candle.bar_time.asc())
    )
    if source is not None:
        stmt = stmt.where(Candle.source == source)

    rows = list(session.scalars(stmt).all())
    return [
        Bar(
            symbol=instrument.symbol,
            exchange=instrument.exchange,
            timeframe=row.timeframe,
            bar_time=row.bar_time.astimezone(timezone.utc).isoformat(),
            open=price(row.open),
            high=price(row.high),
            low=price(row.low),
            close=price(row.close),
            volume=row.volume,
            source=row.source,
            quality_status=row.quality_status,
        )
        for row in rows
    ]
