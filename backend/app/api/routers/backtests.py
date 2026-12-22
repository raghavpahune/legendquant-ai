"""Backtest simulation and end-to-end sample workflow endpoints."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session, sessionmaker

from app.api.deps import (
    get_app_settings,
    get_db_session,
    get_session_factory,
    require_api_auth,
)
from app.api.schemas import (
    BacktestRunRequest,
    BacktestRunResponse,
    PaperRunSummaryResponse,
    PaperWorkflowRunRequest,
    SimOrderResponse,
    SimRiskEventResponse,
    SimTradeResponse,
)
from app.core.config import Settings
from app.execution.costs import DEMO_V1
from app.execution.paper.simulator import simulate
from app.market_data.bars import Bar
from app.market_data.calendar import (
    CalendarMode,
    ExchangeCalendarPort,
    SyntheticCalendarIsolationError,
    normalize_exchange_code,
)
from app.market_data.corporate_actions import adjust_bars_for_corporate_actions, to_corporate_action_inputs
from app.market_data.sample import load_sample_bars
from app.models.tables import Instrument
from app.risk.engine import RiskLimits
from app.services import (
    list_corporate_actions,
    resolve_candles_as_bars,
    run_paper_trading_workflow,
    validate_series_calendar,
)

router = APIRouter(
    prefix="/api/v1",
    tags=["backtests"],
    dependencies=[Depends(require_api_auth)],
)


def _validate_instrument_classification(inst: Instrument) -> str:
    """Validate instrument exchange identity and strictly isolate SAMPLE vs real flags."""
    try:
        inst_exchange = normalize_exchange_code(inst.exchange)
    except ValueError as exc:
        raise ValueError(
            f"Unsupported exchange for instrument {inst.symbol}: {inst.exchange!r}"
        ) from exc

    is_sample_inst = bool(inst.is_sample)
    if is_sample_inst != (inst_exchange == "SAMPLE"):
        raise SyntheticCalendarIsolationError(
            f"Instrument '{inst.symbol}@{inst.exchange}' has inconsistent "
            f"is_sample={inst.is_sample} classification.",
            exchange=inst_exchange,
            calendar_mode=(
                CalendarMode.SYNTHETIC_SAMPLE
                if is_sample_inst
                else CalendarMode.VERIFIED_REGISTRY
            ),
        )
    if (inst.provenance == "synthetic_sample") != (inst_exchange == "SAMPLE"):
        raise SyntheticCalendarIsolationError(
            f"Instrument '{inst.symbol}@{inst_exchange}' provenance '{inst.provenance}' "
            "conflicts with SAMPLE/real calendar isolation.",
            exchange=inst_exchange,
            calendar_mode=(
                CalendarMode.SYNTHETIC_SAMPLE
                if inst.provenance == "synthetic_sample"
                else CalendarMode.VERIFIED_REGISTRY
            ),
        )
    return inst_exchange


def _validate_bar_exchange_identity(
    bars: list[Bar],
    *,
    expected_exchange: str,
) -> None:
    """Ensure every bar entering calendar validation belongs to expected_exchange."""
    if not bars:
        raise ValueError("Cannot simulate backtest on an empty bar series.")
    for bar in bars:
        try:
            bar_exch = normalize_exchange_code(bar.exchange)
        except ValueError as exc:
            raise ValueError(
                f"Bar timestamp {bar.bar_time!r} carries unsupported exchange {bar.exchange!r}."
            ) from exc
        if bar_exch != expected_exchange:
            if "SAMPLE" in {bar_exch, expected_exchange}:
                raise SyntheticCalendarIsolationError(
                    f"Bar exchange '{bar_exch}' cannot be simulated under '{expected_exchange}' calendar.",
                    exchange=expected_exchange,
                    calendar_mode=(
                        CalendarMode.SYNTHETIC_SAMPLE
                        if bar_exch == "SAMPLE"
                        else CalendarMode.VERIFIED_REGISTRY
                    ),
                )
            raise ValueError(
                f"Bar exchange '{bar_exch}' disagrees with expected exchange '{expected_exchange}'."
            )


def execute_validated_backtest(
    session: Session,
    req: BacktestRunRequest,
    *,
    settings: Settings,
    calendar_version_seq: int | None = None,
    calendar_port: ExchangeCalendarPort | None = None,
) -> BacktestRunResponse:
    """Resolve backtest bars, enforce ExchangeCalendarPort validation, then run simulation."""
    run_warnings: list[str] = []
    if req.instrument_id is not None:
        inst = session.get(Instrument, req.instrument_id)
        if inst is None:
            raise LookupError(f"Instrument not found: {req.instrument_id}")
        cal_exchange = _validate_instrument_classification(inst)
        resolved = resolve_candles_as_bars(session, instrument=inst, timeframe=req.timeframe)
        if not resolved.bars:
            raise ValueError(f"No candles stored for instrument {inst.symbol} ({req.timeframe}).")
        cas = to_corporate_action_inputs(list_corporate_actions(session, instrument_id=inst.id))
        adj = adjust_bars_for_corporate_actions(
            resolved.bars,
            cas,
            mode=req.adjustment_mode,
        )
        bars = adj.adjusted_bars
        run_warnings.extend(resolved.warnings)
        run_warnings.extend(adj.warnings)
        src_desc = ",".join(resolved.selected_sources) or inst.provenance
        source_label = f"{inst.symbol}@{inst.exchange} ({src_desc}, {req.adjustment_mode})"
        cal_timeframe = req.timeframe.strip().lower()
    else:
        bars = load_sample_bars(settings.resolved_sample_csv())
        sample_tf = bars[0].timeframe.strip().lower() if bars else "1d"
        req_tf = req.timeframe.strip().lower()
        if req_tf != sample_tf:
            raise ValueError(
                f"Sample fixture LQDEMO@SAMPLE supports only timeframe '{sample_tf}', got {req.timeframe!r}."
            )
        source_label = "LQDEMO@SAMPLE (synthetic sample fixture)"
        cal_exchange = "SAMPLE"
        cal_timeframe = sample_tf

    _validate_bar_exchange_identity(bars, expected_exchange=cal_exchange)
    _binding, cal_issues, _missing = validate_series_calendar(
        session,
        bars,
        exchange=cal_exchange,
        timeframe=cal_timeframe,
        calendar_version_seq=calendar_version_seq,
        calendar_port=calendar_port,
        check_missing_sessions=(cal_timeframe == "1d"),
    )
    invalid_session_issues = [
        issue
        for issue in cal_issues
        if issue.startswith("non_trading_session:")
        or issue.startswith("out_of_session_intraday:")
    ]
    if invalid_session_issues:
        raise ValueError(
            f"Series failed exchange session validation ({cal_exchange}, {cal_timeframe}): "
            f"{'; '.join(invalid_session_issues)}"
        )

    limits = RiskLimits(
        risk_fraction=req.risk_fraction,
        stop_fraction=req.stop_fraction,
        max_daily_loss_fraction=req.max_daily_loss_fraction,
        max_drawdown_fraction=req.max_drawdown_fraction,
        max_open_positions=3,
        max_orders_per_run=10,
        kill_switch=False,
    )
    sim = simulate(
        bars,
        limits=limits,
        costs=DEMO_V1,
        initial_cash=req.initial_cash,
        volume_participation=req.volume_participation,
        target_fraction=req.target_fraction,
        check_missing_sessions=False,
        extra_data_issues=cal_issues,
    )
    return BacktestRunResponse(
        strategy_code=sim.strategy_code,
        source_label=source_label,
        bars_evaluated=len(bars),
        ending_cash=sim.ending_cash,
        available_cash=sim.available_cash,
        total_equity=sim.total_equity,
        peak_equity=sim.peak_equity,
        realized_pnl=sim.realized_pnl,
        unrealized_pnl=sim.unrealized_pnl,
        open_quantity=sim.open_quantity,
        open_position_count=sim.open_position_count,
        entry_order_count=sim.entry_order_count,
        exit_order_count=sim.exit_order_count,
        rejected_order_count=sim.rejected_order_count,
        expired_order_count=sim.expired_order_count,
        partial_order_count=sim.partial_order_count,
        total_fees=sim.total_fees,
        total_slippage=sim.total_slippage,
        data_issues=sim.data_issues,
        adjustment_mode=req.adjustment_mode,
        warnings=run_warnings,
        trades=[SimTradeResponse(**t.__dict__) for t in sim.trades],
        orders=[SimOrderResponse(**o.__dict__) for o in sim.orders],
        risk_events=[SimRiskEventResponse(**e.__dict__) for e in sim.risk_events],
    )


@router.post("/backtests/run", response_model=BacktestRunResponse)
def run_backtest(
    payload: BacktestRunRequest | None = None,
    session: Session = Depends(get_db_session),
    settings: Settings = Depends(get_app_settings),
) -> BacktestRunResponse:
    req = payload or BacktestRunRequest()
    return execute_validated_backtest(session, req, settings=settings)


@router.post("/paper-trading/run-sample", response_model=PaperRunSummaryResponse)
def run_sample_paper_workflow(
    payload: PaperWorkflowRunRequest | None = None,
    session_factory: sessionmaker[Session] = Depends(get_session_factory),
    settings: Settings = Depends(get_app_settings),
) -> PaperRunSummaryResponse:
    req = payload or PaperWorkflowRunRequest()
    bars = load_sample_bars(settings.resolved_sample_csv())
    summary = run_paper_trading_workflow(
        session_factory,
        bars,
        account_name=req.account_name,
        initial_cash=req.initial_cash,
        volume_participation=req.volume_participation,
        target_fraction=req.target_fraction,
    )
    return PaperRunSummaryResponse(**summary.__dict__)
