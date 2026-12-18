"""Instrument registry endpoints."""

from fastapi import APIRouter, Depends, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_db_session, require_api_auth
from app.api.schemas import InstrumentCreateRequest, InstrumentResponse
from app.models.tables import Instrument
from app.services import get_or_create_instrument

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
    )
    return InstrumentResponse.model_validate(inst)
