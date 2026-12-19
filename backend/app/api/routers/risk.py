"""Risk limit management and risk evaluation endpoints."""

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_db_session, require_api_auth
from app.api.schemas import (
    DailyRiskSessionResponse,
    RiskDecisionResponse,
    RiskEvaluateRequest,
    RiskEvaluationResponse,
    RiskLimitResponse,
    RiskLimitsUpdateRequest,
)
from app.models.tables import RiskDecision
from app.risk.engine import RiskLimits
from app.services import (
    evaluate_entry_risk_for_account,
    get_account_with_limits,
    get_current_daily_risk_session,
    list_daily_risk_sessions,
    update_risk_limits,
)

router = APIRouter(
    prefix="/api/v1/risk",
    tags=["risk"],
    dependencies=[Depends(require_api_auth)],
)


@router.get("/limits/{account_id}", response_model=RiskLimitResponse)
def get_limits(
    account_id: str,
    session: Session = Depends(get_db_session),
) -> RiskLimitResponse:
    _account, limit_row = get_account_with_limits(session, account_id)
    return RiskLimitResponse.model_validate(limit_row)


@router.put("/limits/{account_id}", response_model=RiskLimitResponse)
def put_limits(
    account_id: str,
    payload: RiskLimitsUpdateRequest,
    session: Session = Depends(get_db_session),
) -> RiskLimitResponse:
    _account, current = get_account_with_limits(session, account_id)
    limits = RiskLimits(
        risk_fraction=payload.risk_fraction,
        stop_fraction=payload.stop_fraction,
        max_daily_loss_fraction=payload.max_daily_loss_fraction,
        max_drawdown_fraction=payload.max_drawdown_fraction,
        max_open_positions=payload.max_open_positions,
        max_orders_per_run=payload.max_orders_per_run,
        kill_switch=payload.kill_switch,
    )
    updated = update_risk_limits(
        session, account_id=current.account_id, limits=limits, actor="api_risk_update"
    )
    return RiskLimitResponse.model_validate(updated)


@router.get("/decisions", response_model=list[RiskDecisionResponse])
def list_decisions(
    account_id: str | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    session: Session = Depends(get_db_session),
) -> list[RiskDecisionResponse]:
    stmt = select(RiskDecision).order_by(RiskDecision.created_at.desc()).limit(limit)
    if account_id is not None:
        stmt = stmt.where(RiskDecision.account_id == account_id)
    rows = list(session.scalars(stmt).all())
    return [RiskDecisionResponse.model_validate(row) for row in rows]


@router.post("/evaluate", response_model=RiskEvaluationResponse)
def evaluate_risk(
    payload: RiskEvaluateRequest,
    session: Session = Depends(get_db_session),
) -> RiskEvaluationResponse:
    decision, approval = evaluate_entry_risk_for_account(
        session,
        account_id=payload.account_id,
        instrument_id=payload.instrument_id,
        signal_id=payload.signal_id,
        signal_close=payload.signal_close,
        requested_quantity=payload.requested_quantity,
    )
    return RiskEvaluationResponse(
        decision=RiskDecisionResponse.model_validate(decision),
        approved=approval.approved,
        reference_price=approval.reference_price,
        stop_price=approval.stop_price,
        risk_budget=approval.risk_budget,
    )


@router.get("/session/{account_id}", response_model=DailyRiskSessionResponse)
def get_daily_risk_session(
    account_id: str,
    initialize_if_missing: bool = Query(default=True),
    session: Session = Depends(get_db_session),
) -> DailyRiskSessionResponse:
    row = get_current_daily_risk_session(
        session,
        account_id=account_id,
        initialize_if_missing=initialize_if_missing,
    )
    return DailyRiskSessionResponse.model_validate(row)


@router.get("/sessions/{account_id}", response_model=list[DailyRiskSessionResponse])
def get_daily_risk_history(
    account_id: str,
    limit: int = Query(default=30, ge=1, le=365),
    session: Session = Depends(get_db_session),
) -> list[DailyRiskSessionResponse]:
    rows = list_daily_risk_sessions(session, account_id=account_id, limit=limit)
    return [DailyRiskSessionResponse.model_validate(row) for row in rows]
