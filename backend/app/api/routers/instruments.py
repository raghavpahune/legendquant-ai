"""Instrument registry endpoints."""

from fastapi import APIRouter, Depends, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_db_session, require_api_auth
from app.api.schemas import (
    CorporateActionResponse,
    InstrumentCreateRequest,
    InstrumentMappingCreateRequest,
    InstrumentMappingResponse,
    InstrumentResponse,
)
from app.models.tables import Instrument
from app.services import (
    get_or_create_instrument,
    list_corporate_actions,
    list_instrument_mappings,
    register_instrument_mapping,
)

router = APIRouter(
    prefix="/api/v1/instruments",
    tags=["instruments"],
    dependencies=[Depends(require_api_auth)],
)


@router.get("", response_model=list[InstrumentResponse])
def list_instruments(session: Session = Depends(get_db_session)) -> list[InstrumentResponse]:
    rows = list(session.scalars(select(Instrument).order_by(Instrument.symbol.asc())).all())
    return [InstrumentResponse.model_validate(row) for row in rows]


@router.post("", response_model=InstrumentResponse, status_code=status.HTTP_201_CREATED)
def register_instrument(
    payload: InstrumentCreateRequest,
    session: Session = Depends(get_db_session),
) -> InstrumentResponse:
    inst = get_or_create_instrument(
        session,
        symbol=payload.symbol,
        exchange=payload.exchange,
        name=payload.name,
        currency=payload.currency,
        is_sample=payload.is_sample,
        provenance=payload.provenance,
        sector=payload.sector,
        isin=payload.isin,
        lot_size=payload.lot_size,
        market_cap=payload.market_cap,
    )
    return InstrumentResponse.model_validate(inst)


@router.get("/{instrument_id}/mappings", response_model=list[InstrumentMappingResponse])
def get_instrument_mappings(
    instrument_id: str,
    session: Session = Depends(get_db_session),
) -> list[InstrumentMappingResponse]:
    if session.get(Instrument, instrument_id) is None:
        raise LookupError(f"Instrument not found: {instrument_id}")
    rows = list_instrument_mappings(session, instrument_id=instrument_id)
    return [InstrumentMappingResponse.model_validate(row) for row in rows]


@router.post(
    "/{instrument_id}/mappings",
    response_model=InstrumentMappingResponse,
    status_code=status.HTTP_201_CREATED,
)
def upsert_instrument_mapping(
    instrument_id: str,
    payload: InstrumentMappingCreateRequest,
    session: Session = Depends(get_db_session),
) -> InstrumentMappingResponse:
    instrument = session.get(Instrument, instrument_id)
    if instrument is None:
        raise LookupError(f"Instrument not found: {instrument_id}")
    mapping = register_instrument_mapping(
        session,
        instrument=instrument,
        provider=payload.provider,
        exchange=payload.exchange,
        provider_symbol=payload.provider_symbol,
        provider_token=payload.provider_token,
    )
    return InstrumentMappingResponse.model_validate(mapping)


@router.get(
    "/{instrument_id}/corporate-actions",
    response_model=list[CorporateActionResponse],
)
def get_instrument_corporate_actions(
    instrument_id: str,
    session: Session = Depends(get_db_session),
) -> list[CorporateActionResponse]:
    rows = list_corporate_actions(session, instrument_id=instrument_id)
    return [CorporateActionResponse.model_validate(row) for row in rows]
