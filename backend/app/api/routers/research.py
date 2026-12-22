"""Phase 4F Quantitative Research Engine, Multi-Stock Scanner, Walk-Forward, and History endpoints."""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_db_session, require_api_auth
from app.api.schemas import (
    EquityPointResponse,
    MultiStockScanRequest,
    MultiStockScanResultItemResponse,
    MultiStockScanSummaryResponse,
    PerformanceMetricsResponse,
    PositionContinuityEventResponse,
    RegimeStatsResponse,
    ResearchAppliedActionResponse,
    ResearchBacktestRequest,
    ResearchBacktestResponse,
    ResearchRunDetailResponse,
    ResearchRunSummaryResponse,
    ResearchStrategyCatalogItemResponse,
    ResearchTradeResponse,
    ScoreComponentResponse,
    StrategyComparisonItemResponse,
    StrategyComparisonRequest,
    StrategyComparisonResponse,
    WalkForwardFoldResponse,
    WalkForwardRequest,
    WalkForwardResponse,
)
from app.research import MultiStockScanFilters, list_research_strategy_metadata
from app.services import (
    execute_and_persist_backtest,
    execute_and_persist_comparison,
    execute_and_persist_scan,
    execute_and_persist_walk_forward,
    get_active_calendar_version_seq_safe,
    get_research_run,
    list_research_runs,
    list_strategy_historical_performance,
    resolve_calendar_active_metadata,
)
from app.strategies.framework import FundamentalSnapshot

router = APIRouter(
    prefix="/api/v1/research",
    tags=["research"],
    dependencies=[Depends(require_api_auth)],
)


def _convert_fundamentals(
    raw: dict[str, object] | None,
) -> dict[str, FundamentalSnapshot] | None:
    if not raw:
        return None
    out: dict[str, FundamentalSnapshot] = {}
    for sym, snap in raw.items():
        if hasattr(snap, "model_dump"):
            out[sym] = FundamentalSnapshot(**snap.model_dump())
    return out


@router.get("/strategies", response_model=list[ResearchStrategyCatalogItemResponse])
def get_research_strategies_catalog(
    session: Session = Depends(get_db_session),
) -> list[ResearchStrategyCatalogItemResponse]:
    perf_map = list_strategy_historical_performance(session)
    out: list[ResearchStrategyCatalogItemResponse] = []
    for meta in list_research_strategy_metadata():
        latest = perf_map.get(meta.code)
        out.append(
            ResearchStrategyCatalogItemResponse(
                code=meta.code,
                name=meta.name,
                version=meta.version,
                research_category=meta.research_category,
                origin=meta.origin,
                classification=meta.classification.value,
                status=meta.status,
                required_bars=meta.required_bars,
                required_indicators=list(meta.required_indicators),
                published_methodology=meta.published_methodology,
                algorithmic_interpretation=meta.algorithmic_interpretation,
                required_data=list(meta.required_data),
                configurable_parameters=meta.configurable_parameters,
                entry_conditions_summary=meta.entry_conditions_summary,
                exit_conditions_summary=meta.exit_conditions_summary,
                risk_rules_summary=meta.risk_rules_summary,
                stop_loss_logic=meta.stop_loss_logic,
                risk_profile=meta.risk_profile,
                known_limitations=list(meta.known_limitations),
                live_trading_enabled=meta.live_trading_enabled,
                latest_run_id=latest.id if latest else None,
                latest_total_return_pct=latest.total_return_pct if latest else None,
                latest_sharpe_ratio=latest.sharpe_ratio if latest else None,
                latest_max_drawdown_pct=latest.max_drawdown_pct if latest else None,
                latest_trade_count=latest.trade_count if latest else None,
                latest_sample_sufficiency=latest.sample_sufficiency if latest else None,
                latest_evaluated_at=latest.created_at if latest else None,
            )
        )
    return out


@router.post("/scanner", response_model=MultiStockScanSummaryResponse)
def run_multi_stock_scanner(
    payload: MultiStockScanRequest | None = None,
    session: Session = Depends(get_db_session),
) -> MultiStockScanSummaryResponse:
    req = payload or MultiStockScanRequest()
    flt = MultiStockScanFilters(
        timeframe=req.timeframe,
        exchanges=tuple(req.exchanges),
        sectors=tuple(req.sectors),
        provenance_mode=req.provenance_mode,
        include_sample=req.include_sample,
        min_price=req.min_price,
        max_price=req.max_price,
        min_volume=req.min_volume,
        min_market_cap=req.min_market_cap,
        max_market_cap=req.max_market_cap,
        min_rsi=req.min_rsi,
        max_rsi=req.max_rsi,
        trend_condition=req.trend_condition,
        setup_type=req.setup_type,
        min_score=req.min_score,
        sort_by=req.sort_by,
        adjustment_mode=req.adjustment_mode,
    )
    summary, run_id = execute_and_persist_scan(
        session,
        filters=flt,
        benchmark_instrument_id=req.benchmark_instrument_id,
        save_history=req.save_history,
        calendar_version_seq=req.calendar_version_seq,
    )
    return MultiStockScanSummaryResponse(
        run_id=run_id,
        scanned_instruments=summary.scanned_instruments,
        matched_instruments=summary.matched_instruments,
        excluded_missing_market_cap=summary.excluded_missing_market_cap,
        excluded_empty_series=summary.excluded_empty_series,
        timeframe=summary.timeframe,
        benchmark_symbol=summary.benchmark_symbol,
        results=[
            MultiStockScanResultItemResponse(
                **{
                    **item.__dict__,
                    "score_reasons": [ScoreComponentResponse(**sr.__dict__) for sr in item.score_reasons],
                }
            )
            for item in summary.results
        ],
        adjustment_mode=summary.adjustment_mode,
        warnings=summary.warnings,
        calendar_version_seq=summary.calendar_version_seq,
        calendar_version_tag=summary.calendar_version_tag,
        calendar_mode=summary.calendar_mode,
        is_active_calendar=summary.is_active_calendar,
    )


@router.post("/backtest", response_model=ResearchBacktestResponse)
def run_quantitative_backtest(
    payload: ResearchBacktestRequest,
    session: Session = Depends(get_db_session),
) -> ResearchBacktestResponse:
    res, run_id = execute_and_persist_backtest(
        session,
        strategy_code=payload.strategy_code,
        instrument_ids=payload.instrument_ids or None,
        benchmark_instrument_id=payload.benchmark_instrument_id,
        timeframe=payload.timeframe,
        include_sample=payload.include_sample,
        start_date=payload.start_date,
        end_date=payload.end_date,
        initial_cash=payload.initial_cash,
        fee_bps=payload.fee_bps,
        slippage_bps=payload.slippage_bps,
        volume_participation=payload.volume_participation,
        max_positions=payload.max_positions,
        fundamentals_by_symbol=_convert_fundamentals(payload.fundamentals_by_symbol),
        adjustment_mode=payload.adjustment_mode,
        calendar_version_seq=payload.calendar_version_seq,
    )
    return ResearchBacktestResponse(
        run_id=run_id,
        strategy_code=res.strategy_code,
        strategy_name=res.strategy_name,
        strategy_category=res.strategy_category,
        symbols=res.symbols,
        provenance_by_symbol=res.provenance_by_symbol,
        timeframe=res.timeframe,
        start_date=res.start_date,
        end_date=res.end_date,
        initial_cash=res.initial_cash,
        ending_cash=res.ending_cash,
        ending_equity=res.ending_equity,
        bars_evaluated=res.bars_evaluated,
        fee_bps=res.fee_bps,
        slippage_bps=res.slippage_bps,
        metrics=PerformanceMetricsResponse(**res.metrics.__dict__),
        regime_breakdown=[RegimeStatsResponse(**r.__dict__) for r in res.regime_breakdown],
        equity_curve=[EquityPointResponse(**pt.__dict__) for pt in res.equity_curve],
        trades=[ResearchTradeResponse(**t.__dict__) for t in res.trades],
        skipped_symbols=res.skipped_symbols,
        warnings=res.warnings,
        adjustment_mode=res.adjustment_mode,
        applied_corporate_actions=[
            ResearchAppliedActionResponse(**a.__dict__) for a in res.applied_corporate_actions
        ],
        position_adjustments=[
            PositionContinuityEventResponse(**p.__dict__) for p in res.position_adjustments
        ],
        calendar_version_seq=res.calendar_version_seq,
        calendar_version_tag=res.calendar_version_tag,
        calendar_mode=res.calendar_mode,
        is_active_calendar=res.is_active_calendar,
    )


@router.post("/walk-forward", response_model=WalkForwardResponse)
def run_walk_forward(
    payload: WalkForwardRequest,
    session: Session = Depends(get_db_session),
) -> WalkForwardResponse:
    wf, run_id = execute_and_persist_walk_forward(
        session,
        strategy_code=payload.strategy_code,
        instrument_ids=payload.instrument_ids or None,
        benchmark_instrument_id=payload.benchmark_instrument_id,
        timeframe=payload.timeframe,
        include_sample=payload.include_sample,
        n_splits=payload.n_splits,
        train_ratio=payload.train_ratio,
        embargo_bars=payload.embargo_bars,
        initial_cash=payload.initial_cash,
        fee_bps=payload.fee_bps,
        slippage_bps=payload.slippage_bps,
        volume_participation=payload.volume_participation,
        max_positions=payload.max_positions,
        fundamentals_by_symbol=_convert_fundamentals(payload.fundamentals_by_symbol),
        adjustment_mode=payload.adjustment_mode,
        calendar_version_seq=payload.calendar_version_seq,
    )
    return WalkForwardResponse(
        run_id=run_id,
        strategy_code=wf.strategy_code,
        strategy_name=wf.strategy_name,
        symbols=wf.symbols,
        n_splits=wf.n_splits,
        train_ratio=wf.train_ratio,
        embargo_bars=wf.embargo_bars,
        folds=[WalkForwardFoldResponse(**f.__dict__) for f in wf.folds],
        oos_combined_return_pct=wf.oos_combined_return_pct,
        avg_is_return_pct=wf.avg_is_return_pct,
        avg_oos_return_pct=wf.avg_oos_return_pct,
        degradation_ratio=wf.degradation_ratio,
        overfitting_warning=wf.overfitting_warning,
        sample_sufficiency=wf.sample_sufficiency,
        warnings=wf.warnings,
        adjustment_mode=wf.adjustment_mode,
        calendar_version_seq=wf.calendar_version_seq,
        calendar_version_tag=wf.calendar_version_tag,
        calendar_mode=wf.calendar_mode,
        is_active_calendar=wf.is_active_calendar,
    )


@router.post("/compare", response_model=StrategyComparisonResponse)
def run_strategy_comparison(
    payload: StrategyComparisonRequest,
    session: Session = Depends(get_db_session),
) -> StrategyComparisonResponse:
    comp, run_id = execute_and_persist_comparison(
        session,
        strategy_codes=payload.strategy_codes,
        instrument_ids=payload.instrument_ids or None,
        benchmark_instrument_id=payload.benchmark_instrument_id,
        timeframe=payload.timeframe,
        include_sample=payload.include_sample,
        start_date=payload.start_date,
        end_date=payload.end_date,
        initial_cash=payload.initial_cash,
        fee_bps=payload.fee_bps,
        slippage_bps=payload.slippage_bps,
        volume_participation=payload.volume_participation,
        max_positions=payload.max_positions,
        fundamentals_by_symbol=_convert_fundamentals(payload.fundamentals_by_symbol),
        adjustment_mode=payload.adjustment_mode,
        calendar_version_seq=payload.calendar_version_seq,
    )
    return StrategyComparisonResponse(
        run_id=run_id,
        symbols=comp.symbols,
        timeframe=comp.timeframe,
        start_date=comp.start_date,
        end_date=comp.end_date,
        benchmark_symbol=comp.benchmark_symbol,
        items=[StrategyComparisonItemResponse(**item.__dict__) for item in comp.items],
        warnings=comp.warnings,
        adjustment_mode=comp.adjustment_mode,
        calendar_version_seq=comp.calendar_version_seq,
        calendar_version_tag=comp.calendar_version_tag,
        calendar_mode=comp.calendar_mode,
        is_active_calendar=comp.is_active_calendar,
    )


def _with_dynamic_active_calendar(
    session: Session,
    item: ResearchRunSummaryResponse | ResearchRunDetailResponse,
    *,
    active_version_seq: int | None,
):
    is_active_cal, _ = resolve_calendar_active_metadata(
        session,
        version_seq=item.calendar_version_seq,
        version_tag=item.calendar_version_tag,
        calendar_mode=item.calendar_mode,
        include_warning=False,
        active_version_seq=active_version_seq,
    )
    return item.model_copy(update={"is_active_calendar": is_active_cal})


@router.get("/runs", response_model=list[ResearchRunSummaryResponse])
def get_research_history(
    run_type: str | None = Query(default=None),
    strategy_code: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    session: Session = Depends(get_db_session),
) -> list[ResearchRunSummaryResponse]:
    rows = list_research_runs(session, run_type=run_type, strategy_code=strategy_code, limit=limit)
    active_seq = get_active_calendar_version_seq_safe(session)
    return [
        _with_dynamic_active_calendar(
            session,
            ResearchRunSummaryResponse.model_validate(row),
            active_version_seq=active_seq,
        )
        for row in rows
    ]


@router.get("/runs/{run_id}", response_model=ResearchRunDetailResponse)
def get_research_run_detail(
    run_id: str,
    session: Session = Depends(get_db_session),
) -> ResearchRunDetailResponse:
    row = get_research_run(session, run_id)
    active_seq = get_active_calendar_version_seq_safe(session)
    return _with_dynamic_active_calendar(
        session,
        ResearchRunDetailResponse.model_validate(row),
        active_version_seq=active_seq,
    )
