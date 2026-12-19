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
from app.market_data.corporate_actions import adjust_bars_for_corporate_actions, to_corporate_action_inputs
from app.market_data.sample import load_sample_bars
from app.models.tables import Instrument
from app.risk.engine import RiskLimits
from app.services import (
    list_corporate_actions,
    resolve_candles_as_bars,
    run_paper_trading_workflow,
)

router = APIRouter(
    prefix="/api/v1",
    tags=["backtests"],
    dependencies=[Depends(require_api_auth)],
)


@router.post("/backtests/run", response_model=BacktestRunResponse)
def run_backtest(
    payload: BacktestRunRequest | None = None,
    session: Session = Depends(get_db_session),
    settings: Settings = Depends(get_app_settings),
) -> BacktestRunResponse:
    req = payload or BacktestRunRequest()

    run_warnings: list[str] = []
    if req.instrument_id is not None:
        inst = session.get(Instrument, req.instrument_id)
        if inst is None:
            raise LookupError(f"Instrument not found: {req.instrument_id}")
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
    else:
        bars = load_sample_bars(settings.resolved_sample_csv())
        source_label = "LQDEMO@SAMPLE (synthetic sample fixture)"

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
