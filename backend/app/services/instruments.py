"""Instrument registry service with strict synthetic vs real provenance checks."""

from datetime import datetime, timezone
from decimal import Decimal
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.money import money
from app.models.tables import Instrument, InstrumentSymbolMapping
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
    sector: str | None = None,
    isin: str | None = None,
    lot_size: int = 1,
    market_cap: Decimal | None = None,
    allow_real_provenance_coexistence: bool = False,
) -> Instrument:
    clean_symbol = symbol.strip().upper()
    clean_exchange = exchange.strip().upper()
    if not clean_symbol or not clean_exchange:
        raise ValueError("symbol and exchange must be non-empty")
    if lot_size < 1:
        raise ValueError("lot_size must be at least 1")
    if provenance not in {"synthetic_sample", "historical_import", "broker_feed"}:
        raise ValueError(f"Unsupported provenance: {provenance!r}")
    if provenance == "synthetic_sample" and not is_sample:
        raise ProvenanceMismatchError("synthetic_sample provenance requires is_sample=True")
    if provenance != "synthetic_sample" and is_sample:
        raise ProvenanceMismatchError(
            f"Non-sample provenance '{provenance}' cannot set is_sample=True"
        )

    clean_sector = sector.strip() if isinstance(sector, str) and sector.strip() else None
    clean_isin = isin.strip().upper() if isinstance(isin, str) and isin.strip() else None
    clean_mcap = money(market_cap, allow_negative=False) if market_cap is not None else None

    existing = session.scalar(
        select(Instrument).where(
            Instrument.symbol == clean_symbol,
            Instrument.exchange == clean_exchange,
        )
    )
    expected_sample_flag = 1 if is_sample else 0
    if existing is not None:
        is_both_real = (
            allow_real_provenance_coexistence
            and existing.is_sample == 0
            and expected_sample_flag == 0
            and existing.provenance in {"historical_import", "broker_feed"}
            and provenance in {"historical_import", "broker_feed"}
        )
        if not is_both_real and (
            existing.provenance != provenance or existing.is_sample != expected_sample_flag
        ):
            raise ProvenanceMismatchError(
                f"Instrument {clean_symbol}@{clean_exchange} has provenance "
                f"'{existing.provenance}' (is_sample={existing.is_sample}), "
                f"refusing to mix with '{provenance}' (is_sample={expected_sample_flag})."
            )
        if clean_sector and not existing.sector:
            existing.sector = clean_sector
        if clean_isin and not existing.isin:
            existing.isin = clean_isin
        if lot_size > 1 and existing.lot_size == 1:
            existing.lot_size = lot_size
        if clean_mcap is not None and existing.market_cap is None:
            existing.market_cap = clean_mcap
        session.flush()
        return existing

    instrument = Instrument(
        symbol=clean_symbol,
        exchange=clean_exchange,
        name=(name or f"{clean_symbol} ({clean_exchange})").strip(),
        currency=currency.strip().upper() or "INR",
        is_sample=expected_sample_flag,
        provenance=provenance,
        sector=clean_sector,
        isin=clean_isin,
        lot_size=lot_size,
        market_cap=clean_mcap,
    )
    session.add(instrument)
    session.flush()
    return instrument


def register_instrument_mapping(
    session: Session,
    *,
    instrument: Instrument,
    provider: str,
    exchange: str,
    provider_symbol: str,
    provider_token: str | None = None,
) -> InstrumentSymbolMapping:
    """Register or update a provider-specific ticker/token mapping for an instrument."""
    clean_provider = provider.strip().lower()
    clean_exchange = exchange.strip().upper()
    clean_symbol = provider_symbol.strip().upper()
    clean_token = (
        provider_token.strip()
        if isinstance(provider_token, str) and provider_token.strip()
        else None
    )
    if not clean_provider or not clean_exchange or not clean_symbol:
        raise ValueError("provider, exchange, and provider_symbol must be non-empty")

    symbol_owner = session.scalar(
        select(InstrumentSymbolMapping).where(
            InstrumentSymbolMapping.provider == clean_provider,
            InstrumentSymbolMapping.exchange == clean_exchange,
            InstrumentSymbolMapping.provider_symbol == clean_symbol,
        )
    )
    if symbol_owner is not None and symbol_owner.instrument_id != instrument.id:
        raise ValueError(
            f"Provider symbol '{clean_provider}:{clean_exchange}:{clean_symbol}' "
            f"is already mapped to instrument '{symbol_owner.instrument_id}'."
        )

    existing = session.scalar(
        select(InstrumentSymbolMapping).where(
            InstrumentSymbolMapping.instrument_id == instrument.id,
            InstrumentSymbolMapping.provider == clean_provider,
        )
    )
    if existing is not None:
        existing.exchange = clean_exchange
        existing.provider_symbol = clean_symbol
        if clean_token is not None:
            existing.provider_token = clean_token
        existing.updated_at = datetime.now(timezone.utc)
        session.flush()
        return existing

    mapping = InstrumentSymbolMapping(
        instrument_id=instrument.id,
        provider=clean_provider,
        exchange=clean_exchange,
        provider_symbol=clean_symbol,
        provider_token=clean_token,
    )
    session.add(mapping)
    session.flush()
    return mapping


def list_instrument_mappings(
    session: Session,
    *,
    instrument_id: str | None = None,
    provider: str | None = None,
) -> list[InstrumentSymbolMapping]:
    stmt = select(InstrumentSymbolMapping)
    if instrument_id is not None:
        stmt = stmt.where(InstrumentSymbolMapping.instrument_id == instrument_id)
    if provider is not None:
        stmt = stmt.where(InstrumentSymbolMapping.provider == provider.strip().lower())
    stmt = stmt.order_by(
        InstrumentSymbolMapping.provider.asc(),
        InstrumentSymbolMapping.provider_symbol.asc(),
    )
    return list(session.scalars(stmt).all())
