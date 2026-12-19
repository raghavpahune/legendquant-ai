"""Strategy library, catalog metadata, evaluation, and legend status endpoints."""

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_db_session, require_api_auth
from app.api.schemas import (
    LegendStatusResponse,
    PositionSizingInputsResponse,
    RuleCheckResponse,
    StrategyCatalogItemResponse,
    StrategyEvaluateRequest,
    StrategyEvaluateResponse,
    StrategyResponse,
)
from app.models.tables import StrategyDefinition
from app.services import (
    ensure_sample_strategy,
    evaluate_strategy_for_instrument,
    seed_available_strategies,
)
from app.strategies.framework import FundamentalSnapshot
from app.strategies.legends import LEGEND_STATUS
from app.strategies.registry import list_strategy_metadata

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


@router.post("/seed-implemented", response_model=list[StrategyResponse])
def seed_implemented_strategies(
    session: Session = Depends(get_db_session),
) -> list[StrategyResponse]:
    rows = seed_available_strategies(session)
    return [StrategyResponse.model_validate(row) for row in rows]


@router.get("/catalog", response_model=list[StrategyCatalogItemResponse])
def get_strategy_catalog() -> list[StrategyCatalogItemResponse]:
    items = []
    for meta in list_strategy_metadata():
        items.append(
            StrategyCatalogItemResponse(
                code=meta.code,
                name=meta.name,
                version=meta.version,
                origin=meta.origin,
                classification=meta.classification.value,
                status=meta.status,
                required_bars=meta.required_bars,
                published_methodology=meta.published_methodology,
                algorithmic_interpretation=meta.algorithmic_interpretation,
                required_data=list(meta.required_data),
                configurable_parameters=meta.configurable_parameters,
                entry_conditions_summary=meta.entry_conditions_summary,
                exit_conditions_summary=meta.exit_conditions_summary,
                stop_loss_logic=meta.stop_loss_logic,
                risk_profile=meta.risk_profile,
                known_limitations=list(meta.known_limitations),
                live_trading_enabled=meta.live_trading_enabled,
            )
        )
    return items


@router.post("/evaluate", response_model=StrategyEvaluateResponse)
def evaluate_strategy_endpoint(
    payload: StrategyEvaluateRequest,
    session: Session = Depends(get_db_session),
) -> StrategyEvaluateResponse:
    fund = (
        FundamentalSnapshot(**payload.fundamentals.model_dump())
        if payload.fundamentals is not None
        else None
    )
    res = evaluate_strategy_for_instrument(
        session,
        instrument_id=payload.instrument_id,
        strategy_code=payload.strategy_code,
        timeframe=payload.timeframe,
        benchmark_instrument_id=payload.benchmark_instrument_id,
        fundamentals=fund,
        require_relative_strength=payload.require_relative_strength,
        require_fundamental_data=payload.require_fundamental_data,
        require_market_direction=payload.require_market_direction,
        enable_vcp_filter=payload.enable_vcp_filter,
        enable_breakout_filter=payload.enable_breakout_filter,
    )
    return StrategyEvaluateResponse(
        strategy_code=res.strategy_code,
        symbol=res.symbol,
        exchange=res.exchange,
        timeframe=res.timeframe,
        bar_time=res.bar_time,
        signal_id=res.signal_id,
        action=res.action.value,
        entry_conditions_met=res.entry_conditions_met,
        exit_conditions_met=res.exit_conditions_met,
        stop_loss_price=res.stop_loss_price,
        sizing_inputs=(
            PositionSizingInputsResponse(**res.sizing_inputs.__dict__)
            if res.sizing_inputs is not None
            else None
        ),
        confidence_score=res.confidence_score,
        explanation=res.explanation,
        data_issues=list(res.data_issues),
        is_duplicate=res.is_duplicate,
        indicators=res.indicators,
        rule_checks=[RuleCheckResponse(**c.__dict__) for c in res.rule_checks],
    )


@router.get("/legends", response_model=list[LegendStatusResponse])
def list_legend_statuses() -> list[LegendStatusResponse]:
    return [
        LegendStatusResponse(code=code, status=status_label)
        for code, status_label in sorted(LEGEND_STATUS.items())
    ]
