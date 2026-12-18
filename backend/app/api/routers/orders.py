"""Paper order submission and execution endpoints."""

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_db_session, require_api_auth
from app.api.schemas import (
    ExecutionResponse,
    OrderCreateRequest,
    OrderExecuteRequest,
    OrderResponse,
    OrderWithExecutionsResponse,
)
from app.models.tables import Execution, Order
from app.services import execute_paper_order, submit_paper_order

router = APIRouter(
    prefix="/api/v1/orders",
    tags=["orders"],
    dependencies=[Depends(require_api_auth)],
)


@router.get("", response_model=list[OrderResponse])
def list_orders(
    account_id: str | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    session: Session = Depends(get_db_session),
) -> list[OrderResponse]:
    stmt = select(Order).order_by(Order.submitted_at.desc()).limit(limit)
    if account_id is not None:
        stmt = stmt.where(Order.account_id == account_id)
    rows = list(session.scalars(stmt).all())
    return [OrderResponse.model_validate(row) for row in rows]


@router.post("", response_model=OrderResponse, status_code=status.HTTP_201_CREATED)
def submit_order(
    payload: OrderCreateRequest,
    session: Session = Depends(get_db_session),
) -> OrderResponse:
    order = submit_paper_order(
        session,
        account_id=payload.account_id,
        instrument_id=payload.instrument_id,
        side=payload.side,
        order_type=payload.order_type,
        requested_quantity=payload.requested_quantity,
        signal_id=payload.signal_id,
        risk_decision_id=payload.risk_decision_id,
        strategy_code=payload.strategy_code,
        timeframe=payload.timeframe,
        limit_price=payload.limit_price,
        stop_price=payload.stop_price,
        idempotency_key=payload.idempotency_key,
    )
    return OrderResponse.model_validate(order)


@router.post("/{order_id}/execute", response_model=OrderWithExecutionsResponse)
def execute_order(
    order_id: str,
    payload: OrderExecuteRequest | None = None,
    session: Session = Depends(get_db_session),
) -> OrderWithExecutionsResponse:
    req = payload or OrderExecuteRequest()
    order = execute_paper_order(
        session,
        order_id=order_id,
        fill_price=req.fill_price,
        exit_reason=req.exit_reason,
    )
    execs = list(
        session.scalars(
            select(Execution)
            .where(Execution.order_id == order.id)
            .order_by(Execution.filled_at.asc())
        ).all()
    )
    return OrderWithExecutionsResponse(
        order=OrderResponse.model_validate(order),
        executions=[ExecutionResponse.model_validate(e) for e in execs],
    )
