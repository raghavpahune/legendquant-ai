"""Persistence-connected quantitative research scanner, backtest, walk-forward, and history services."""

from collections.abc import Sequence
from dataclasses import asdict, dataclass, replace
from datetime import date
from decimal import Decimal
import json

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.money import money, price
from app.market_data.bars import Bar
from app.market_data.calendar import (
    CalendarCoverageError,
    CalendarMode,
    ExchangeCalendarPort,
    INDIAN_EQUITY_EXCHANGES,
    SyntheticSampleCalendarAdapter,
    normalize_exchange_code,
)
from app.market_data.corporate_actions import (
    AdjustmentMode,
    CorporateActionInput,
    SUPPORTED_ADJUSTMENT_MODES,
    to_corporate_action_inputs,
)
from app.models.tables import Instrument, ResearchRun
from app.research.engine import (
    ResearchBacktestResult,
    StrategyComparisonResult,
    WalkForwardResult,
    compare_strategies,
    run_research_backtest,
    run_walk_forward_validation,
)
from app.research.scanner import (
    MultiStockScanFilters,
    MultiStockScanSummary,
    scan_market_universe,
)
from app.research.strategies import get_research_strategy
from app.risk.engine import RiskLimits
from app.services.calendar_registry import (
    CalendarSnapshotCache,
    DEFAULT_CALENDAR_SNAPSHOT_CACHE,
    PinnedExchangeCalendar,
    resolve_calendar_active_metadata,
    resolve_exchange_calendar,
    resolve_pinned_real_calendar,
    validate_requested_calendar_version_seq,
)
from app.services.market_data import (
    list_corporate_actions,
    resolve_candles_as_bars,
    validate_series_calendar,
)
from app.strategies.framework import FundamentalSnapshot


@dataclass(frozen=True)
class _ResolvedResearchUniverse:
    bars_by_symbol: dict[str, list[Bar]]
    provenance_by_symbol: dict[str, str]
    bench_bars: list[Bar] | None
    bench_symbol: str | None
    ca_by_symbol: dict[str, list[CorporateActionInput]]
    bench_cas: list[CorporateActionInput]
    source_warnings: list[str]
    calendar_version_seq: int | None
    calendar_version_tag: str | None
    calendar_mode: str
    is_active_calendar: bool | None


def _resolve_universe_bars(
    session: Session,
    *,
    instrument_ids: Sequence[str] | None,
    timeframe: str,
    include_sample: bool,
    benchmark_instrument_id: str | None,
    calendar_version_seq: int | None = None,
    calendar_port: ExchangeCalendarPort | None = None,
) -> _ResolvedResearchUniverse:
    if instrument_ids:
        target_insts: list[Instrument] = []
        for inst_id in instrument_ids:
            inst = session.get(Instrument, inst_id)
            if inst is None:
                raise LookupError(f"Instrument not found: {inst_id}")
            target_insts.append(inst)
    else:
        stmt = select(Instrument).order_by(Instrument.is_sample.asc(), Instrument.symbol.asc())
        if not include_sample:
            stmt = stmt.where(Instrument.is_sample == 0)
        target_insts = list(session.scalars(stmt).all())

    if calendar_version_seq is not None and calendar_port is None:
        validate_requested_calendar_version_seq(session, calendar_version_seq)

    if not target_insts:
        raise ValueError(
            "No eligible instruments found. Ingest NSE/BSE historical data or explicitly enable sample inclusion."
        )

    bench_inst: Instrument | None = None
    if benchmark_instrument_id is not None:
        bench_inst = session.get(Instrument, benchmark_instrument_id)
        if bench_inst is None:
            raise LookupError(f"Benchmark instrument not found: {benchmark_instrument_id}")

    all_candidate_exchs = {normalize_exchange_code(i.exchange) for i in target_insts}
    if bench_inst is not None:
        all_candidate_exchs.add(normalize_exchange_code(bench_inst.exchange))

    # Preserve fail-closed isolation when the caller requested ONLY synthetic SAMPLE scope
    # alongside an explicit real-registry calendar pin.
    if all_candidate_exchs == {"SAMPLE"} and calendar_version_seq is not None:
        resolve_exchange_calendar(
            session,
            exchange="SAMPLE",
            calendar_version_seq=calendar_version_seq,
            calendar_port=(
                calendar_port
                if isinstance(calendar_port, SyntheticSampleCalendarAdapter)
                else None
            ),
        )

    # Derive calendar bindings and provenance strictly from instruments/benchmarks whose bars
    # actually enter evaluation, never from un-populated zero-candle candidate records.
    pinned_real: PinnedExchangeCalendar | None = None
    sample_binding: PinnedExchangeCalendar | None = None
    real_evaluated = False
    sample_evaluated = False

    def _binding_for(exch: str) -> PinnedExchangeCalendar | None:
        nonlocal pinned_real, sample_binding, real_evaluated, sample_evaluated
        norm_exch = normalize_exchange_code(exch)
        if norm_exch == "SAMPLE":
            if sample_binding is None:
                sample_binding = resolve_exchange_calendar(
                    session,
                    exchange="SAMPLE",
                    calendar_version_seq=None,
                    calendar_port=(
                        calendar_port
                        if isinstance(calendar_port, SyntheticSampleCalendarAdapter)
                        else None
                    ),
                )
            sample_evaluated = True
            return sample_binding
        if norm_exch in INDIAN_EQUITY_EXCHANGES:
            if pinned_real is None:
                pinned_real = resolve_pinned_real_calendar(
                    session,
                    calendar_version_seq=calendar_version_seq,
                    calendar_port=calendar_port,
                )
            real_evaluated = True
            return pinned_real
        return None

    bars_by_symbol: dict[str, list[Bar]] = {}
    provenance_by_symbol: dict[str, str] = {}
    ca_by_symbol: dict[str, list[CorporateActionInput]] = {}
    source_warnings: list[str] = []

    for inst in target_insts:
        if benchmark_instrument_id and inst.id == benchmark_instrument_id and len(target_insts) > 1:
            continue
        resolved = resolve_candles_as_bars(session, instrument=inst, timeframe=timeframe)
        if not resolved.bars:
            continue
        inst_exch = normalize_exchange_code(inst.exchange)
        binding = _binding_for(inst_exch)
        _b, issues, _missing = validate_series_calendar(
            session,
            resolved.bars,
            exchange=inst_exch,
            timeframe=timeframe,
            calendar_binding=binding,
            check_missing_sessions=False,
        )
        non_session_warn = [i for i in issues if i.startswith("non_trading_session:") or i.startswith("out_of_session_intraday:")]
        if non_session_warn:
            raise ValueError(
                f"Instrument {inst.symbol}@{inst.exchange} has invalid exchange session timestamps: {'; '.join(non_session_warn)}"
            )
        key = f"{inst.symbol}@{inst.exchange}"
        bars_by_symbol[key] = resolved.bars
        provenance_by_symbol[key] = inst.provenance
        ca_by_symbol[key] = to_corporate_action_inputs(
            list_corporate_actions(session, instrument_id=inst.id)
        )
        for w in resolved.warnings:
            msg = f"{key}: {w}"
            if msg not in source_warnings:
                source_warnings.append(msg)

    if not bars_by_symbol:
        raise ValueError(f"No '{timeframe}' candles stored for the selected instruments.")

    bench_bars: list[Bar] | None = None
    bench_symbol: str | None = None
    bench_cas: list[CorporateActionInput] = []
    if bench_inst is not None:
        resolved_bench = resolve_candles_as_bars(session, instrument=bench_inst, timeframe=timeframe)
        if not resolved_bench.bars:
            raise ValueError(f"Benchmark instrument {bench_inst.symbol}@{bench_inst.exchange} has no '{timeframe}' candles.")
        b_exch = normalize_exchange_code(bench_inst.exchange)
        b_binding = _binding_for(b_exch)
        _b, b_issues, _missing = validate_series_calendar(
            session,
            resolved_bench.bars,
            exchange=b_exch,
            timeframe=timeframe,
            calendar_binding=b_binding,
            check_missing_sessions=False,
        )
        bad_b = [i for i in b_issues if i.startswith("non_trading_session:") or i.startswith("out_of_session_intraday:")]
        if bad_b:
            raise ValueError(
                f"Benchmark {bench_inst.symbol}@{bench_inst.exchange} has invalid session timestamps: {'; '.join(bad_b)}"
            )
        bench_symbol = f"{bench_inst.symbol}@{bench_inst.exchange}"
        bench_bars = resolved_bench.bars
        bench_cas = to_corporate_action_inputs(
            list_corporate_actions(session, instrument_id=bench_inst.id)
        )
        for w in resolved_bench.warnings:
            msg = f"{bench_symbol}: {w}"
            if msg not in source_warnings:
                source_warnings.append(msg)

    if real_evaluated and pinned_real is not None:
        cal_seq = pinned_real.version_seq
        cal_tag = pinned_real.version_tag
        cal_mode = pinned_real.calendar_mode
    elif sample_evaluated and sample_binding is not None:
        cal_seq = None
        cal_tag = None
        cal_mode = sample_binding.calendar_mode
    else:
        cal_seq = None
        cal_tag = None
        cal_mode = CalendarMode.LEGACY_PRE_0007.value
    is_active_cal, cand_warn = resolve_calendar_active_metadata(
        session,
        version_seq=cal_seq,
        version_tag=cal_tag,
        calendar_mode=cal_mode,
    )
    if cand_warn and cand_warn not in source_warnings:
        source_warnings.insert(0, cand_warn)

    return _ResolvedResearchUniverse(
        bars_by_symbol=bars_by_symbol,
        provenance_by_symbol=provenance_by_symbol,
        bench_bars=bench_bars,
        bench_symbol=bench_symbol,
        ca_by_symbol=ca_by_symbol,
        bench_cas=bench_cas,
        source_warnings=source_warnings,
        calendar_version_seq=cal_seq,
        calendar_version_tag=cal_tag,
        calendar_mode=cal_mode,
        is_active_calendar=is_active_cal,
    )


def resolve_research_run_calendar(
    session: Session,
    run_id: str,
    *,
    cache: CalendarSnapshotCache | None = DEFAULT_CALENDAR_SNAPSHOT_CACHE,
) -> PinnedExchangeCalendar:
    """Resolve the exact historical calendar version pinned on a persisted ResearchRun.

    Never silently substitutes the currently active registry version for a historical or
    pre-0007 ResearchRun.
    """
    row = get_research_run(session, run_id)
    if row.calendar_mode == CalendarMode.SYNTHETIC_SAMPLE.value:
        return resolve_exchange_calendar(session, exchange="SAMPLE")
    if row.calendar_mode != CalendarMode.VERIFIED_REGISTRY.value or row.calendar_version_seq is None:
        raise CalendarCoverageError(
            f"ResearchRun '{row.id}' has calendar_mode='{row.calendar_mode}' without a pinned verified "
            "calendar version; refusing to silently substitute active calendar version.",
            calendar_mode=row.calendar_mode,
        )
    return resolve_pinned_real_calendar(
        session,
        calendar_version_seq=row.calendar_version_seq,
        cache=cache,
    )


def execute_and_persist_scan(
    session: Session,
    *,
    filters: MultiStockScanFilters | None = None,
    benchmark_instrument_id: str | None = None,
    save_history: bool = True,
    calendar_version_seq: int | None = None,
    calendar_port: ExchangeCalendarPort | None = None,
) -> tuple[MultiStockScanSummary, str | None]:
    flt = filters or MultiStockScanFilters()
    summary = scan_market_universe(
        session,
        filters=flt,
        benchmark_instrument_id=benchmark_instrument_id,
        calendar_version_seq=calendar_version_seq,
        calendar_port=calendar_port,
    )
    run_id: str | None = None
    if save_history:
        symbols = [f"{r.symbol}@{r.exchange}" for r in summary.results[:50]]
        row = ResearchRun(
            run_type="scanner",
            strategy_code="multi_stock_scanner",
            strategy_category="Scanner",
            universe_mode=flt.provenance_mode,
            symbols_json=json.dumps(symbols),
            benchmark_symbol=summary.benchmark_symbol,
            timeframe=flt.timeframe,
            parameters_json=json.dumps(asdict(flt), default=str),
            status="completed",
            sample_sufficiency="SUFFICIENT" if summary.matched_instruments > 0 else "INSUFFICIENT_HISTORY",
            trade_count=summary.matched_instruments,
            calendar_version_seq=summary.calendar_version_seq,
            calendar_version_tag=summary.calendar_version_tag,
            calendar_mode=summary.calendar_mode,
            summary_json=json.dumps(
                {
                    "scanned_instruments": summary.scanned_instruments,
                    "matched_instruments": summary.matched_instruments,
                    "excluded_missing_market_cap": summary.excluded_missing_market_cap,
                    "adjustment_mode": summary.adjustment_mode,
                    "warnings": summary.warnings[:20],
                    "top_ranked": [
                        {"symbol": f"{r.symbol}@{r.exchange}", "score": r.score, "trend_state": r.trend_state}
                        for r in summary.results[:10]
                    ],
                },
                default=str,
            ),
        )
        session.add(row)
        session.flush()
        run_id = row.id
    return summary, run_id


def execute_and_persist_backtest(
    session: Session,
    *,
    strategy_code: str,
    instrument_ids: Sequence[str] | None = None,
    benchmark_instrument_id: str | None = None,
    timeframe: str = "1d",
    include_sample: bool = False,
    start_date: date | None = None,
    end_date: date | None = None,
    initial_cash: Decimal = Decimal("1000000"),
    fee_bps: Decimal = Decimal("5"),
    slippage_bps: Decimal = Decimal("5"),
    volume_participation: Decimal = Decimal("1.0"),
    max_positions: int = 5,
    limits: RiskLimits | None = None,
    fundamentals_by_symbol: dict[str, FundamentalSnapshot] | None = None,
    param_overrides: dict[str, object] | None = None,
    adjustment_mode: AdjustmentMode = "split_bonus",
    calendar_version_seq: int | None = None,
    calendar_port: ExchangeCalendarPort | None = None,
) -> tuple[ResearchBacktestResult, str]:
    if adjustment_mode not in SUPPORTED_ADJUSTMENT_MODES:
        raise ValueError(f"Unsupported adjustment_mode: {adjustment_mode!r}")
    u = _resolve_universe_bars(
        session,
        instrument_ids=instrument_ids,
        timeframe=timeframe,
        include_sample=include_sample,
        benchmark_instrument_id=benchmark_instrument_id,
        calendar_version_seq=calendar_version_seq,
        calendar_port=calendar_port,
    )
    result = run_research_backtest(
        strategy_code=strategy_code,
        bars_by_symbol=u.bars_by_symbol,
        benchmark_bars=u.bench_bars,
        fundamentals_by_symbol=fundamentals_by_symbol,
        param_overrides=param_overrides,
        start_date=start_date,
        end_date=end_date,
        initial_cash=initial_cash,
        limits=limits,
        fee_bps=fee_bps,
        slippage_bps=slippage_bps,
        volume_participation=volume_participation,
        max_positions=max_positions,
        provenance_by_symbol=u.provenance_by_symbol,
        corporate_actions_by_symbol=u.ca_by_symbol,
        benchmark_corporate_actions=u.bench_cas,
        adjustment_mode=adjustment_mode,
        source_warnings=u.source_warnings,
    )
    persisted_result = replace(
        result,
        calendar_version_seq=u.calendar_version_seq,
        calendar_version_tag=u.calendar_version_tag,
        calendar_mode=u.calendar_mode,
    )
    m = persisted_result.metrics
    params_payload = dict(param_overrides or {})
    params_payload["adjustment_mode"] = adjustment_mode
    row = ResearchRun(
        run_type="backtest",
        strategy_code=persisted_result.strategy_code,
        strategy_category=persisted_result.strategy_category,
        universe_mode="synthetic_included" if any("synthetic" in v for v in u.provenance_by_symbol.values()) else "real_only",
        symbols_json=json.dumps(persisted_result.symbols),
        benchmark_symbol=u.bench_symbol,
        timeframe=timeframe,
        start_date=persisted_result.start_date,
        end_date=persisted_result.end_date,
        initial_cash=money(persisted_result.initial_cash),
        fee_bps=price(persisted_result.fee_bps),
        slippage_bps=price(persisted_result.slippage_bps),
        parameters_json=json.dumps(params_payload, default=str),
        status="completed",
        sample_sufficiency=m.sample_sufficiency,
        total_return_pct=m.total_return_pct,
        cagr_pct=m.cagr_pct,
        max_drawdown_pct=m.max_drawdown_pct,
        sharpe_ratio=m.sharpe_ratio,
        sortino_ratio=m.sortino_ratio,
        win_rate_pct=m.win_rate_pct,
        profit_factor=m.profit_factor,
        trade_count=m.trade_count,
        calendar_version_seq=u.calendar_version_seq,
        calendar_version_tag=u.calendar_version_tag,
        calendar_mode=u.calendar_mode,
        summary_json=json.dumps(asdict(persisted_result), default=str),
    )
    session.add(row)
    session.flush()
    return replace(persisted_result, is_active_calendar=u.is_active_calendar), row.id


def execute_and_persist_walk_forward(
    session: Session,
    *,
    strategy_code: str,
    instrument_ids: Sequence[str] | None = None,
    benchmark_instrument_id: str | None = None,
    timeframe: str = "1d",
    include_sample: bool = False,
    n_splits: int = 3,
    train_ratio: Decimal = Decimal("0.70"),
    embargo_bars: int = 1,
    initial_cash: Decimal = Decimal("1000000"),
    fee_bps: Decimal = Decimal("5"),
    slippage_bps: Decimal = Decimal("5"),
    volume_participation: Decimal = Decimal("1.0"),
    max_positions: int = 5,
    param_candidates: Sequence[dict[str, object]] | None = None,
    fundamentals_by_symbol: dict[str, FundamentalSnapshot] | None = None,
    adjustment_mode: AdjustmentMode = "split_bonus",
    calendar_version_seq: int | None = None,
    calendar_port: ExchangeCalendarPort | None = None,
) -> tuple[WalkForwardResult, str]:
    if adjustment_mode not in SUPPORTED_ADJUSTMENT_MODES:
        raise ValueError(f"Unsupported adjustment_mode: {adjustment_mode!r}")
    u = _resolve_universe_bars(
        session,
        instrument_ids=instrument_ids,
        timeframe=timeframe,
        include_sample=include_sample,
        benchmark_instrument_id=benchmark_instrument_id,
        calendar_version_seq=calendar_version_seq,
        calendar_port=calendar_port,
    )
    wf = run_walk_forward_validation(
        strategy_code=strategy_code,
        bars_by_symbol=u.bars_by_symbol,
        benchmark_bars=u.bench_bars,
        fundamentals_by_symbol=fundamentals_by_symbol,
        param_candidates=param_candidates,
        n_splits=n_splits,
        train_ratio=train_ratio,
        embargo_bars=embargo_bars,
        initial_cash=initial_cash,
        fee_bps=fee_bps,
        slippage_bps=slippage_bps,
        volume_participation=volume_participation,
        max_positions=max_positions,
        corporate_actions_by_symbol=u.ca_by_symbol,
        benchmark_corporate_actions=u.bench_cas,
        adjustment_mode=adjustment_mode,
        source_warnings=u.source_warnings,
    )
    meta = get_research_strategy(strategy_code).metadata
    persisted_wf = replace(
        wf,
        calendar_version_seq=u.calendar_version_seq,
        calendar_version_tag=u.calendar_version_tag,
        calendar_mode=u.calendar_mode,
    )
    row = ResearchRun(
        run_type="walk_forward",
        strategy_code=persisted_wf.strategy_code,
        strategy_category=meta.research_category,
        universe_mode="synthetic_included" if any("synthetic" in v for v in u.provenance_by_symbol.values()) else "real_only",
        symbols_json=json.dumps(persisted_wf.symbols),
        benchmark_symbol=u.bench_symbol,
        timeframe=timeframe,
        start_date=persisted_wf.folds[0].train_start if persisted_wf.folds else None,
        end_date=persisted_wf.folds[-1].test_end if persisted_wf.folds else None,
        initial_cash=money(initial_cash),
        fee_bps=price(fee_bps),
        slippage_bps=price(slippage_bps),
        parameters_json=json.dumps(
            {
                "n_splits": n_splits,
                "train_ratio": str(train_ratio),
                "embargo_bars": embargo_bars,
                "adjustment_mode": adjustment_mode,
            }
        ),
        status="completed",
        sample_sufficiency=persisted_wf.sample_sufficiency,
        total_return_pct=persisted_wf.oos_combined_return_pct,
        trade_count=sum(f.oos_trades for f in persisted_wf.folds),
        calendar_version_seq=u.calendar_version_seq,
        calendar_version_tag=u.calendar_version_tag,
        calendar_mode=u.calendar_mode,
        summary_json=json.dumps(asdict(persisted_wf), default=str),
    )
    session.add(row)
    session.flush()
    return replace(persisted_wf, is_active_calendar=u.is_active_calendar), row.id


def execute_and_persist_comparison(
    session: Session,
    *,
    strategy_codes: Sequence[str],
    instrument_ids: Sequence[str] | None = None,
    benchmark_instrument_id: str | None = None,
    timeframe: str = "1d",
    include_sample: bool = False,
    start_date: date | None = None,
    end_date: date | None = None,
    initial_cash: Decimal = Decimal("1000000"),
    fee_bps: Decimal = Decimal("5"),
    slippage_bps: Decimal = Decimal("5"),
    volume_participation: Decimal = Decimal("1.0"),
    max_positions: int = 5,
    fundamentals_by_symbol: dict[str, FundamentalSnapshot] | None = None,
    adjustment_mode: AdjustmentMode = "split_bonus",
    calendar_version_seq: int | None = None,
    calendar_port: ExchangeCalendarPort | None = None,
) -> tuple[StrategyComparisonResult, str]:
    if adjustment_mode not in SUPPORTED_ADJUSTMENT_MODES:
        raise ValueError(f"Unsupported adjustment_mode: {adjustment_mode!r}")
    u = _resolve_universe_bars(
        session,
        instrument_ids=instrument_ids,
        timeframe=timeframe,
        include_sample=include_sample,
        benchmark_instrument_id=benchmark_instrument_id,
        calendar_version_seq=calendar_version_seq,
        calendar_port=calendar_port,
    )
    comp = compare_strategies(
        strategy_codes=strategy_codes,
        bars_by_symbol=u.bars_by_symbol,
        benchmark_bars=u.bench_bars,
        benchmark_symbol=u.bench_symbol,
        fundamentals_by_symbol=fundamentals_by_symbol,
        start_date=start_date,
        end_date=end_date,
        initial_cash=initial_cash,
        fee_bps=fee_bps,
        slippage_bps=slippage_bps,
        volume_participation=volume_participation,
        max_positions=max_positions,
        provenance_by_symbol=u.provenance_by_symbol,
        corporate_actions_by_symbol=u.ca_by_symbol,
        benchmark_corporate_actions=u.bench_cas,
        adjustment_mode=adjustment_mode,
        source_warnings=u.source_warnings,
    )
    persisted_comp = replace(
        comp,
        calendar_version_seq=u.calendar_version_seq,
        calendar_version_tag=u.calendar_version_tag,
        calendar_mode=u.calendar_mode,
    )
    leader = persisted_comp.items[0] if persisted_comp.items else None
    row = ResearchRun(
        run_type="comparison",
        strategy_code=",".join(c.strategy_code for c in persisted_comp.items)[:64],
        strategy_category="Multi-Strategy",
        universe_mode="synthetic_included" if any("synthetic" in v for v in u.provenance_by_symbol.values()) else "real_only",
        symbols_json=json.dumps(persisted_comp.symbols),
        benchmark_symbol=u.bench_symbol,
        timeframe=timeframe,
        start_date=persisted_comp.start_date,
        end_date=persisted_comp.end_date,
        initial_cash=money(initial_cash),
        fee_bps=price(fee_bps),
        slippage_bps=price(slippage_bps),
        parameters_json=json.dumps(
            {"strategy_codes": list(strategy_codes), "adjustment_mode": adjustment_mode}
        ),
        status="completed",
        sample_sufficiency=leader.sample_sufficiency if leader else "INSUFFICIENT_HISTORY",
        total_return_pct=leader.total_return_pct if leader else None,
        cagr_pct=leader.cagr_pct if leader else None,
        max_drawdown_pct=leader.max_drawdown_pct if leader else None,
        sharpe_ratio=leader.sharpe_ratio if leader else None,
        sortino_ratio=leader.sortino_ratio if leader else None,
        win_rate_pct=leader.win_rate_pct if leader else None,
        profit_factor=leader.profit_factor if leader else None,
        trade_count=leader.trade_count if leader else 0,
        calendar_version_seq=u.calendar_version_seq,
        calendar_version_tag=u.calendar_version_tag,
        calendar_mode=u.calendar_mode,
        summary_json=json.dumps(asdict(persisted_comp), default=str),
    )
    session.add(row)
    session.flush()
    return replace(persisted_comp, is_active_calendar=u.is_active_calendar), row.id


def list_research_runs(
    session: Session,
    *,
    run_type: str | None = None,
    strategy_code: str | None = None,
    limit: int = 50,
) -> list[ResearchRun]:
    stmt = select(ResearchRun)
    if run_type is not None:
        stmt = stmt.where(ResearchRun.run_type == run_type.strip().lower())
    if strategy_code is not None:
        stmt = stmt.where(ResearchRun.strategy_code == strategy_code.strip().lower())
    stmt = stmt.order_by(ResearchRun.created_at.desc()).limit(limit)
    return list(session.scalars(stmt).all())


def get_research_run(session: Session, run_id: str) -> ResearchRun:
    row = session.get(ResearchRun, run_id)
    if row is None:
        raise LookupError(f"Research run not found: {run_id}")
    return row


def list_strategy_historical_performance(session: Session) -> dict[str, ResearchRun]:
    """Return the latest persisted real/synthetic backtest run per strategy code cleanly."""
    rows = list(
        session.scalars(
            select(ResearchRun)
            .where(ResearchRun.run_type == "backtest", ResearchRun.status == "completed")
            .order_by(ResearchRun.created_at.desc())
        ).all()
    )
    latest_by_code: dict[str, ResearchRun] = {}
    for row in rows:
        if row.strategy_code not in latest_by_code:
            latest_by_code[row.strategy_code] = row
    return latest_by_code
