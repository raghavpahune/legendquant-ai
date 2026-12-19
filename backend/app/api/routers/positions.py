"""Paper position listing and closure endpoints."""

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_db_session, require_api_auth
from app.api.schemas import (
    OrderResponse,
    PositionCloseRequest,
    PositionCorporateActionResponse,
    PositionReconcileRequest,
    PositionReconcileResponse,
    PositionResponse,
)
from app.models.tables import Position
from app.services import (
    close_open_position,
    list_position_corporate_actions,
    reconcile_account_positions_corporate_actions,
)

router = APIRouter(
    prefix="/api/v1/positions",
    tags=["positions"],
    dependencies=[Depends(require_api_auth)],
)


@router.get("", response_model=list[PositionResponse])
def list_positions(
    account_id: str | None = Query(default=None),
    status_filter: str | None = Query(default=None, alias="status"),
    limit: int = Query(default=100, ge=1, le=500),
    session: Session = Depends(get_db_session),
) -> list[PositionResponse]:
    stmt = select(Position).order_by(Position.opened_at.desc()).limit(limit)
    if account_id is not None:
        stmt = stmt.where(Position.account_id == account_id)
    if status_filter is not None:
        stmt = stmt.where(Position.status == status_filter)
    rows = list(session.scalars(stmt).all())
    return [PositionResponse.model_validate(row) for row in rows]


@router.post("/{position_id}/close", response_model=OrderResponse)
def close_position(
    position_id: str,
    payload: PositionCloseRequest | None = None,
    session: Session = Depends(get_db_session),
) -> OrderResponse:
    req = payload or PositionCloseRequest()
    sell_order = close_open_position(
        session,
        position_id=position_id,
        fill_price=req.fill_price,
        exit_reason=req.exit_reason,
    )
    return OrderResponse.model_validate(sell_order)


@router.get("/{position_id}/corporate-actions", response_model=list[PositionCorporateActionResponse])
def get_position_corporate_actions(
    position_id: str,
    session: Session = Depends(get_db_session),
) -> list[PositionCorporateActionResponse]:
    pos = session.get(Position, position_id)
    if pos is None:
        raise LookupError(f"Position not found: {position_id}")
    rows = list_position_corporate_actions(session, position_id=position_id)
    return [PositionCorporateActionResponse.model_validate(row) for row in rows]


@router.post("/reconcile-corporate-actions", response_model=PositionReconcileResponse)
def reconcile_positions_corporate_actions(
    payload: PositionReconcileRequest,
    session: Session = Depends(get_db_session),
) -> PositionReconcileResponse:
    applied = reconcile_account_positions_corporate_actions(
        session,
        account_id=payload.account_id,
        as_of_date=payload.as_of_date,
        actor="api_reconcile",
    )
    return PositionReconcileResponse(
        account_id=payload.account_id,
        applied_count=len(applied),
        adjustments=[PositionCorporateActionResponse.model_validate(r) for r in applied],
    )
