"""Instrument registry service with strict synthetic vs real provenance checks."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.tables import Instrument
from app.services.exceptions import ProvenanceMismatchError


def get_or_create_instrument(
    session: Session,
    *,
    symbol: str,
    exchange: str,
    name: str | None = None,
    currency: str = "INR",
    is_sample: bool = True,
    provenance: str = "synthetic_sample",
) -> Instrument:
    clean_symbol = symbol.strip().upper()
    clean_exchange = exchange.strip().upper()
    if not clean_symbol or not clean_exchange:
        raise ValueError("symbol and exchange must be non-empty")
    if provenance not in {"synthetic_sample", "historical_import", "broker_feed"}:
        raise ValueError(f"Unsupported provenance: {provenance!r}")
    if provenance == "synthetic_sample" and not is_sample:
        raise ProvenanceMismatchError("synthetic_sample provenance requires is_sample=True")
    if provenance != "synthetic_sample" and is_sample:
        raise ProvenanceMismatchError(
            f"Non-sample provenance '{provenance}' cannot set is_sample=True"
        )

    existing = session.scalar(
        select(Instrument).where(
            Instrument.symbol == clean_symbol,
            Instrument.exchange == clean_exchange,
        )
    )
    expected_sample_flag = 1 if is_sample else 0
    if existing is not None:
        if existing.provenance != provenance or existing.is_sample != expected_sample_flag:
            raise ProvenanceMismatchError(
                f"Instrument {clean_symbol}@{clean_exchange} has provenance "
                f"'{existing.provenance}' (is_sample={existing.is_sample}), "
                f"refusing to mix with '{provenance}' (is_sample={expected_sample_flag})."
            )
        return existing

    instrument = Instrument(
        symbol=clean_symbol,
        exchange=clean_exchange,
        name=(name or f"{clean_symbol} ({clean_exchange})").strip(),
        currency=currency.strip().upper() or "INR",
        is_sample=expected_sample_flag,
        provenance=provenance,
    )
    session.add(instrument)
    session.flush()
    return instrument
