"""Strategy library and legend status endpoints."""

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_db_session, require_api_auth
from app.api.schemas import LegendStatusResponse, StrategyResponse
from app.models.tables import StrategyDefinition
from app.services import ensure_sample_strategy
from app.strategies.legends import LEGEND_STATUS

router = APIRouter(
    prefix="/api/v1/strategies",
    tags=["strategies"],
    dependencies=[Depends(require_api_auth)],
)


@router.get("", response_model=list[StrategyResponse])
def list_strategies(session: Session = Depends(get_db_session)) -> list[StrategyResponse]:
    rows = list(
        session.scalars(select(StrategyDefinition).order_by(StrategyDefinition.code.asc())).all()
    )
    return [StrategyResponse.model_validate(row) for row in rows]


@router.post("/seed-sample", response_model=StrategyResponse)
def seed_sample_strategy(session: Session = Depends(get_db_session)) -> StrategyResponse:
    strategy = ensure_sample_strategy(session)
    return StrategyResponse.model_validate(strategy)


@router.get("/legends", response_model=list[LegendStatusResponse])
def list_legend_statuses() -> list[LegendStatusResponse]:
    return [
        LegendStatusResponse(code=code, status=status_label)
        for code, status_label in sorted(LEGEND_STATUS.items())
    ]
