"""Causal quantitative backtesting, walk-forward validation, regime analysis, and comparison."""

from bisect import bisect_right
from collections.abc import Sequence
from dataclasses import dataclass, field, replace
from datetime import date, datetime, timezone
from decimal import Decimal, ROUND_FLOOR
import math
from typing import Any

from app.core.money import fee_cash, money, price, to_decimal
from app.execution.costs import CostSchedule
from app.market_data.bars import Bar
from app.market_data.calendar import MARKET_TZ
from app.market_data.corporate_actions import (
    AdjustmentMode,
    CorporateActionInput,
    SUPPORTED_ADJUSTMENT_MODES,
    adjust_bars_for_corporate_actions,
    compute_action_factors,
    compute_position_continuity,
    deduplicate_corporate_actions,
    to_corporate_action_inputs,
)
from app.market_data.quality import parse_timestamp
from app.research.strategies import get_research_strategy
from app.risk.engine import RiskLimits, approve_long_entry, make_signal_id
from app.strategies.framework import (
    FundamentalSnapshot,
    SignalAction,
    StrategyEvaluationInput,
    _CausalBarPrefixView,
    _validate_bar_sequence,
)
from app.strategies.indicators import (
    _parse_utc_cached,
    compute_rs_percentile,
    simple_moving_average,
    simple_moving_average_series,
    weighted_relative_strength_return,
    weighted_relative_strength_return_series,
)


@dataclass(frozen=True)
class ResearchTrade:
    symbol: str
    strategy_code: str
    signal_time: str
    entry_time: str
    entry_price: Decimal
    exit_time: str
    exit_price: Decimal
    quantity: int
    holding_days: int
    fees: Decimal
    slippage: Decimal
    gross_pnl: Decimal
    net_pnl: Decimal
    return_pct: Decimal
    exit_reason: str
    regime_at_entry: str


@dataclass(frozen=True)
class EquityPoint:
    bar_date: str
    equity: Decimal
    cash: Decimal
    drawdown_pct: Decimal
    benchmark_equity: Decimal | None
    regime: str


@dataclass(frozen=True)
class RegimeStats:
    regime: str
    bars_count: int
    segment_return_pct: Decimal
    avg_bar_return_pct: Decimal
    trade_count: int
    win_rate_pct: Decimal | None


@dataclass(frozen=True)
class PerformanceMetrics:
    total_return_pct: Decimal
    cagr_pct: Decimal | None
    max_drawdown_pct: Decimal
    win_rate_pct: Decimal | None
    profit_factor: Decimal | None
    avg_win: Decimal | None
    avg_loss: Decimal | None
    expectancy: Decimal | None
    sharpe_ratio: Decimal | None
    sortino_ratio: Decimal | None
    avg_holding_days: Decimal | None
    trade_count: int
    open_positions_count: int
    total_fees: Decimal
    total_slippage: Decimal
    benchmark_total_return_pct: Decimal | None
    benchmark_cagr_pct: Decimal | None
    excess_return_pct: Decimal | None
    sample_sufficiency: str  # SUFFICIENT | INSUFFICIENT_TRADES | INSUFFICIENT_HISTORY
    sufficiency_notes: list[str]


@dataclass(frozen=True)
class ResearchAppliedAction:
    symbol: str
    action_id: str
    action_type: str
    ex_date: str
    share_factor: Decimal
    price_factor: Decimal
    cash_amount: Decimal | None
    source: str
    bars_affected: int
    notes: str


@dataclass(frozen=True)
class PositionContinuityEvent:
    symbol: str
    ex_date: str
    action_type: str
    before_quantity: int
    after_quantity: int
    fractional_entitlement: Decimal
    before_average_price: Decimal
    after_average_price: Decimal
    before_stop_price: Decimal
    after_stop_price: Decimal
    before_target_price: Decimal | None
    after_target_price: Decimal | None
    notes: str


@dataclass(frozen=True)
class ResearchBacktestResult:
    strategy_code: str
    strategy_name: str
    strategy_category: str
    symbols: list[str]
    provenance_by_symbol: dict[str, str]
    timeframe: str
    start_date: str
    end_date: str
    initial_cash: Decimal
    ending_cash: Decimal
    ending_equity: Decimal
    bars_evaluated: int
    fee_bps: Decimal
    slippage_bps: Decimal
    metrics: PerformanceMetrics
    regime_breakdown: list[RegimeStats]
    equity_curve: list[EquityPoint]
    trades: list[ResearchTrade]
    skipped_symbols: list[str]
    warnings: list[str]
    adjustment_mode: str = "split_bonus"
    applied_corporate_actions: list[ResearchAppliedAction] = field(default_factory=list)
    position_adjustments: list[PositionContinuityEvent] = field(default_factory=list)
    calendar_version_seq: int | None = None
    calendar_version_tag: str | None = None
    calendar_mode: str = "legacy_pre_0007"
    is_active_calendar: bool | None = None


@dataclass(frozen=True)
class WalkForwardFold:
    fold_index: int
    train_start: str
    train_end: str
    test_start: str
    test_end: str
    train_bars: int
    test_bars: int
    chosen_params: dict[str, str]
    is_total_return_pct: Decimal
    is_sharpe_ratio: Decimal | None
    is_trades: int
    oos_total_return_pct: Decimal
    oos_sharpe_ratio: Decimal | None
    oos_max_drawdown_pct: Decimal
    oos_trades: int


@dataclass(frozen=True)
class WalkForwardResult:
    strategy_code: str
    strategy_name: str
    symbols: list[str]
    n_splits: int
    train_ratio: Decimal
    embargo_bars: int
    folds: list[WalkForwardFold]
    oos_combined_return_pct: Decimal
    avg_is_return_pct: Decimal
    avg_oos_return_pct: Decimal
    degradation_ratio: Decimal | None
    overfitting_warning: str | None
    sample_sufficiency: str
    warnings: list[str]
    adjustment_mode: str = "split_bonus"
    calendar_version_seq: int | None = None
    calendar_version_tag: str | None = None
    calendar_mode: str = "legacy_pre_0007"
    is_active_calendar: bool | None = None


@dataclass(frozen=True)
class StrategyComparisonItem:
    strategy_code: str
    strategy_name: str
    strategy_category: str
    total_return_pct: Decimal
    cagr_pct: Decimal | None
    max_drawdown_pct: Decimal
    sharpe_ratio: Decimal | None
    sortino_ratio: Decimal | None
    win_rate_pct: Decimal | None
    profit_factor: Decimal | None
    trade_count: int
    total_costs: Decimal
    excess_return_pct: Decimal | None
    sample_sufficiency: str


@dataclass(frozen=True)
class StrategyComparisonResult:
    symbols: list[str]
    timeframe: str
    start_date: str
    end_date: str
    benchmark_symbol: str | None
    items: list[StrategyComparisonItem]
    warnings: list[str]
    adjustment_mode: str = "split_bonus"
    calendar_version_seq: int | None = None
    calendar_version_tag: str | None = None
    calendar_mode: str = "legacy_pre_0007"
    is_active_calendar: bool | None = None


@dataclass
class _SimPos:
    symbol: str
    signal_time: str
    entry_time: str
    entry_date: date
    entry_price: Decimal
    quantity: int
    remaining_notional: Decimal
    remaining_fee: Decimal
    remaining_slippage: Decimal
    stop_price: Decimal
    target_price: Decimal | None
    day_mark_price: Decimal
    regime_at_entry: str
    exit_scheduled: bool = False
    exit_reason: str | None = None
    fractional_entitlement: Decimal = Decimal("0.000000")
    applied_action_keys: set[tuple[str, date]] = field(default_factory=set)


@dataclass
class _PendingEntry:
    symbol: str
    signal_time: str
    signal_date: date
    limit_price: Decimal
    quantity: int
    stop_price: Decimal
    target_price: Decimal | None
    regime: str
    fractional_entitlement: Decimal = Decimal("0.000000")
    applied_action_keys: set[tuple[str, date]] = field(default_factory=set)


def _slip_px(raw: Decimal, bps: Decimal, side: str) -> Decimal:
    sign = Decimal("1") if side == "buy" else Decimal("-1")
    return price(raw * (Decimal("1") + sign * bps / Decimal("10000")))


def _vol_cap(volume: int, participation: Decimal) -> int:
    if volume <= 0:
        return 0
    return int((Decimal(volume) * participation).to_integral_value(rounding=ROUND_FLOOR))


def _bar_local_date(bar: Bar) -> date:
    return _parse_utc_cached(bar.bar_time).astimezone(MARKET_TZ).date()


def _precompute_causal_regime_series(bars: Sequence[Bar]) -> list[str]:
    """Compute strictly causal O(N) market regime labels matching `_causal_regime` bar-for-bar."""
    closes = [b.close for b in bars]
    n = len(closes)
    if n < 50:
        return ["Warmup"] * n
    sma50_s = simple_moving_average_series(closes, 50)
    out = ["Warmup"] * n
    zero = Decimal("0")
    bear_thresh = Decimal("-0.02")
    sqrt_252 = math.sqrt(252.0)
    for i in range(49, n):
        sma_50 = sma50_s[i]
        assert sma_50 is not None
        curr = closes[i]
        prev_20 = closes[i - 20]
        roc_20 = (curr - prev_20) / prev_20 if prev_20 > zero else zero
        returns = [
            float((closes[j] - closes[j - 1]) / closes[j - 1])
            for j in range(i - 19, i + 1)
            if closes[j - 1] > zero
        ]
        ann_vol = 0.0
        if len(returns) >= 10:
            mean_r = sum(returns) / len(returns)
            var = sum((r - mean_r) ** 2 for r in returns) / len(returns)
            ann_vol = math.sqrt(var) * sqrt_252
        if curr < sma_50 and roc_20 < bear_thresh:
            out[i] = "Bear / Downtrend"
        elif curr >= sma_50 and roc_20 > zero:
            out[i] = "Bull / High-Vol" if ann_vol > 0.22 else "Bull / Low-Vol"
        else:
            out[i] = "Sideways / Consolidating"
    return out


def _causal_regime(bench_closes: Sequence[Decimal]) -> str:
    """Strictly causal market regime using trailing <=50 bars of index closes."""
    if len(bench_closes) < 50:
        return "Warmup"
    sma_50 = simple_moving_average(bench_closes, 50)
    assert sma_50 is not None
    curr = bench_closes[-1]
    prev_20 = bench_closes[-21]
    roc_20 = (curr - prev_20) / prev_20 if prev_20 > Decimal("0") else Decimal("0")

    returns = []
    window = bench_closes[-21:]
    for i in range(1, len(window)):
        if window[i - 1] > Decimal("0"):
            returns.append(float((window[i] - window[i - 1]) / window[i - 1]))
    ann_vol = 0.0
    if len(returns) >= 10:
        mean_r = sum(returns) / len(returns)
        var = sum((r - mean_r) ** 2 for r in returns) / len(returns)
        ann_vol = math.sqrt(var) * math.sqrt(252.0)

    if curr < sma_50 and roc_20 < Decimal("-0.02"):
        return "Bear / Downtrend"
    if curr >= sma_50 and roc_20 > Decimal("0"):
        return "Bull / High-Vol" if ann_vol > 0.22 else "Bull / Low-Vol"
    return "Sideways / Consolidating"


def compute_performance_metrics(
    *,
    initial_cash: Decimal,
    ending_equity: Decimal,
    equity_curve: Sequence[EquityPoint],
    trades: Sequence[ResearchTrade],
    open_positions_count: int,
    total_fees: Decimal,
    total_slippage: Decimal,
    start_date: date,
    end_date: date,
) -> PerformanceMetrics:
    """Compute exact quantitative performance analytics with strict minimum-sample honesty."""
    init = money(initial_cash, allow_negative=False)
    end_eq = money(ending_equity, allow_negative=False)
    total_ret = (((end_eq - init) / init) * Decimal("100")).quantize(Decimal("0.01"))

    calendar_days = max(0, (end_date - start_date).days)
    notes: list[str] = []

    cagr_pct: Decimal | None = None
    if calendar_days >= 90 and init > Decimal("0") and end_eq > Decimal("0"):
        years = calendar_days / 365.25
        cagr_val = ((float(end_eq) / float(init)) ** (1.0 / years) - 1.0) * 100.0
        if math.isfinite(cagr_val):
            cagr_pct = Decimal(f"{cagr_val:.2f}")
    else:
        notes.append("Annualized CAGR suppressed (< 90 calendar days in sample window).")

    max_dd = (
        max((pt.drawdown_pct for pt in equity_curve), default=Decimal("0.00")).quantize(
            Decimal("0.01")
        )
    )

    trade_count = len(trades)
    if trade_count > 0:
        wins = [t for t in trades if t.net_pnl > Decimal("0")]
        losses = [t for t in trades if t.net_pnl <= Decimal("0")]
        win_rate = ((Decimal(len(wins)) / Decimal(trade_count)) * Decimal("100")).quantize(
            Decimal("0.01")
        )
        gross_win = sum((t.net_pnl for t in wins), Decimal("0"))
        gross_loss_abs = abs(sum((t.net_pnl for t in losses), Decimal("0")))
        profit_factor = (
            (gross_win / gross_loss_abs).quantize(Decimal("0.01"))
            if gross_loss_abs > Decimal("0")
            else None
        )
        avg_win = (gross_win / Decimal(len(wins))).quantize(Decimal("0.01")) if wins else None
        avg_loss = (
            (sum((t.net_pnl for t in losses), Decimal("0")) / Decimal(len(losses))).quantize(
                Decimal("0.01")
            )
            if losses
            else None
        )
        expectancy = (
            sum((t.net_pnl for t in trades), Decimal("0")) / Decimal(trade_count)
        ).quantize(Decimal("0.01"))
        avg_hold = (
            Decimal(sum(t.holding_days for t in trades)) / Decimal(trade_count)
        ).quantize(Decimal("0.01"))
    else:
        win_rate = None
        profit_factor = None
        avg_win = None
        avg_loss = None
        expectancy = None
        avg_hold = None

    # Daily / bar equity returns for Sharpe & Sortino (only when >= 30 return samples exist!)
    bar_returns: list[float] = []
    for idx in range(1, len(equity_curve)):
        prev_eq = float(equity_curve[idx - 1].equity)
        curr_eq = float(equity_curve[idx].equity)
        if prev_eq > 0:
            bar_returns.append((curr_eq - prev_eq) / prev_eq)

    sharpe: Decimal | None = None
    sortino: Decimal | None = None
    if len(bar_returns) >= 30:
        mean_r = sum(bar_returns) / len(bar_returns)
        var = sum((r - mean_r) ** 2 for r in bar_returns) / len(bar_returns)
        std = math.sqrt(var)
        if std > 1e-12:
            s_val = (mean_r / std) * math.sqrt(252.0)
            sharpe = Decimal(f"{s_val:.2f}")
        downside_sq = [min(0.0, r) ** 2 for r in bar_returns]
        down_dev = math.sqrt(sum(downside_sq) / len(bar_returns))
        if down_dev > 1e-12:
            so_val = (mean_r / down_dev) * math.sqrt(252.0)
            sortino = Decimal(f"{so_val:.2f}")
    else:
        notes.append("Sharpe/Sortino suppressed (require >= 30 return observations).")

    # Benchmark return & CAGR if benchmark aligned
    bench_ret: Decimal | None = None
    bench_cagr: Decimal | None = None
    excess_ret: Decimal | None = None
    bench_pts = [pt.benchmark_equity for pt in equity_curve if pt.benchmark_equity is not None]
    if len(bench_pts) >= 2 and bench_pts[0] and bench_pts[0] > Decimal("0") and bench_pts[-1]:
        b0 = bench_pts[0]
        b1 = bench_pts[-1]
        bench_ret = (((b1 - b0) / b0) * Decimal("100")).quantize(Decimal("0.01"))
        excess_ret = (total_ret - bench_ret).quantize(Decimal("0.01"))
        if calendar_days >= 90 and b1 > Decimal("0"):
            years = calendar_days / 365.25
            bc_val = ((float(b1) / float(b0)) ** (1.0 / years) - 1.0) * 100.0
            if math.isfinite(bc_val):
                bench_cagr = Decimal(f"{bc_val:.2f}")

    if len(equity_curve) < 60:
        sufficiency = "INSUFFICIENT_HISTORY"
        notes.append(f"Short evaluation window ({len(equity_curve)} bars < 60 recommended minimum).")
    elif trade_count < 10:
        sufficiency = "INSUFFICIENT_TRADES"
        notes.append(f"Low trade sample size ({trade_count} trades < 10 recommended minimum).")
    else:
        sufficiency = "SUFFICIENT"

    return PerformanceMetrics(
        total_return_pct=total_ret,
        cagr_pct=cagr_pct,
        max_drawdown_pct=max_dd,
        win_rate_pct=win_rate,
        profit_factor=profit_factor,
        avg_win=avg_win,
        avg_loss=avg_loss,
        expectancy=expectancy,
        sharpe_ratio=sharpe,
        sortino_ratio=sortino,
        avg_holding_days=avg_hold,
        trade_count=trade_count,
        open_positions_count=open_positions_count,
        total_fees=money(total_fees),
        total_slippage=money(total_slippage),
        benchmark_total_return_pct=bench_ret,
        benchmark_cagr_pct=bench_cagr,
        excess_return_pct=excess_ret,
        sample_sufficiency=sufficiency,
        sufficiency_notes=notes,
    )


def run_research_backtest(
    *,
    strategy_code: str,
    bars_by_symbol: dict[str, Sequence[Bar]],
    benchmark_bars: Sequence[Bar] | None = None,
    fundamentals_by_symbol: dict[str, FundamentalSnapshot] | None = None,
    param_overrides: dict[str, object] | None = None,
    start_date: date | None = None,
    end_date: date | None = None,
    initial_cash: Decimal = Decimal("1000000"),
    limits: RiskLimits | None = None,
    fee_bps: Decimal = Decimal("5"),
    slippage_bps: Decimal = Decimal("5"),
    volume_participation: Decimal = Decimal("1.0"),
    max_positions: int = 5,
    target_fraction: Decimal | None = None,
    provenance_by_symbol: dict[str, str] | None = None,
    corporate_actions_by_symbol: dict[str, Sequence[Any]] | None = None,
    benchmark_corporate_actions: Sequence[Any] | None = None,
    adjustment_mode: AdjustmentMode = "split_bonus",
    source_warnings: Sequence[str] = (),
) -> ResearchBacktestResult:
    """Execute a strict causal single/multi-stock historical research simulation."""
    if not bars_by_symbol:
        raise ValueError("bars_by_symbol must contain at least one instrument.")
    if adjustment_mode not in SUPPORTED_ADJUSTMENT_MODES:
        raise ValueError(f"Unsupported adjustment_mode: {adjustment_mode!r}")

    strategy = get_research_strategy(strategy_code, param_overrides=param_overrides)
    meta = strategy.metadata

    init_cash = money(initial_cash, allow_negative=False)
    if init_cash <= Decimal("0"):
        raise ValueError("initial_cash must be positive")
    vol_part = to_decimal(volume_participation, name="volume_participation")
    if not (Decimal("0") < vol_part <= Decimal("1")):
        raise ValueError("volume_participation must be in (0, 1]")
    fee_d = to_decimal(fee_bps, name="fee_bps")
    slip_d = to_decimal(slippage_bps, name="slippage_bps")
    if fee_d < 0 or slip_d < 0:
        raise ValueError("fee_bps and slippage_bps cannot be negative")

    base_limits = limits or RiskLimits(
        risk_fraction=Decimal("0.01"),
        stop_fraction=Decimal("0.08"),
        max_daily_loss_fraction=Decimal("0.05"),
        max_drawdown_fraction=Decimal("0.25"),
        max_open_positions=max_positions,
        max_orders_per_run=5000,
        kill_switch=False,
    )
    if base_limits.max_open_positions != max_positions:
        base_limits = RiskLimits(
            risk_fraction=base_limits.risk_fraction,
            stop_fraction=base_limits.stop_fraction,
            max_daily_loss_fraction=base_limits.max_daily_loss_fraction,
            max_drawdown_fraction=base_limits.max_drawdown_fraction,
            max_open_positions=max_positions,
            max_orders_per_run=max(base_limits.max_orders_per_run, 5000),
            kill_switch=base_limits.kill_switch,
        )

    costs = CostSchedule(
        code="RESEARCH_MODEL",
        slippage_bps=slip_d,
        fee_bps=fee_d,
        note="Configured quantitative simulation cost schedule.",
    )

    raw_series: dict[str, list[Bar]] = {}
    raw_dates_by_symbol: dict[str, list[date]] = {}
    skipped: list[str] = []
    warnings: list[str] = list(dict.fromkeys(source_warnings))

    for sym, raw_bars in sorted(bars_by_symbol.items()):
        bars_list = list(raw_bars)
        issues = _validate_bar_sequence(bars_list, label=sym)
        if issues:
            skipped.append(f"{sym}: {issues[0]}")
            continue
        raw_series[sym] = bars_list
        raw_dates_by_symbol[sym] = [_bar_local_date(b) for b in bars_list]

    if not raw_series:
        raise ValueError(f"All symbols failed data validation: {'; '.join(skipped)}")

    all_dates = sorted({d for ds in raw_dates_by_symbol.values() for d in ds})
    active_dates = [
        d
        for d in all_dates
        if (start_date is None or d >= start_date) and (end_date is None or d <= end_date)
    ]
    if not active_dates:
        raise ValueError("No trading sessions fall within the selected [start_date, end_date] range.")

    causal_cutoff = end_date if end_date is not None else active_dates[-1]

    clean_series: dict[str, list[Bar]] = {}
    dates_by_symbol: dict[str, list[date]] = {}
    applied_corporate_actions: list[ResearchAppliedAction] = []
    position_actions_by_symbol: dict[str, list[CorporateActionInput]] = {}

    for sym, bars_list in raw_series.items():
        raw_cas = to_corporate_action_inputs((corporate_actions_by_symbol or {}).get(sym, ()))
        adj_res = adjust_bars_for_corporate_actions(
            bars_list,
            raw_cas,
            mode=adjustment_mode,
            as_of_date=causal_cutoff,
        )
        clean_series[sym] = adj_res.adjusted_bars
        dates_by_symbol[sym] = raw_dates_by_symbol[sym]
        for rec in adj_res.applied_actions:
            applied_corporate_actions.append(
                ResearchAppliedAction(
                    symbol=sym,
                    action_id=rec.action_id,
                    action_type=rec.action_type,
                    ex_date=rec.ex_date.isoformat(),
                    share_factor=rec.share_factor,
                    price_factor=rec.price_factor,
                    cash_amount=rec.cash_amount,
                    source=rec.source,
                    bars_affected=rec.bars_affected,
                    notes=rec.notes,
                )
            )
        for w in adj_res.warnings:
            msg = f"{sym}: {w}"
            if msg not in warnings:
                warnings.append(msg)

        if raw_cas:
            deduped_cas, _ = deduplicate_corporate_actions(
                [a for a in raw_cas if a.action_type in {"split", "bonus"} and a.ex_date <= causal_cutoff]
            )
            if deduped_cas:
                position_actions_by_symbol[sym] = deduped_cas
                if adjustment_mode == "unadjusted":
                    msg = f"{sym}: unadjusted price mode active while open-position continuity adjusts shares/stops across ex-dates."
                    if msg not in warnings:
                        warnings.append(msg)

    bench_list: list[Bar] = []
    bench_dates: list[date] = []
    if benchmark_bars:
        raw_bench_list = list(benchmark_bars)
        b_issues = _validate_bar_sequence(raw_bench_list, label="benchmark")
        if b_issues:
            raise ValueError(f"Invalid benchmark series: {'; '.join(b_issues)}")
        bench_cas = to_corporate_action_inputs(benchmark_corporate_actions or ())
        bench_adj = adjust_bars_for_corporate_actions(
            raw_bench_list,
            bench_cas,
            mode=adjustment_mode,
            as_of_date=causal_cutoff,
        )
        bench_list = bench_adj.adjusted_bars
        bench_dates = [_bar_local_date(b) for b in bench_list]
        for w in bench_adj.warnings:
            msg = f"benchmark: {w}"
            if msg not in warnings:
                warnings.append(msg)

    sym_date_to_idx: dict[str, dict[date, int]] = {
        sym: {d: i for i, d in enumerate(ds)} for sym, ds in dates_by_symbol.items()
    }

    cash = init_cash
    peak_equity = init_cash
    total_fees = Decimal("0.00")
    total_slippage = Decimal("0.00")
    positions: dict[str, _SimPos] = {}
    pending_entries: dict[str, _PendingEntry] = {}
    trades: list[ResearchTrade] = []
    position_adjustments: list[PositionContinuityEvent] = []
    equity_curve: list[EquityPoint] = []
    seen_signals: set[str] = set()
    daily_loss_day: date | None = None
    daily_start_equity = init_cash
    daily_realized = Decimal("0.00")
    daily_costs = Decimal("0.00")
    daily_orders_sent = 0
    bench_start_close: Decimal | None = None

    timeframe = next(iter(clean_series.values()))[0].timeframe
    req_bars = meta.required_bars

    # Precompute strictly causal benchmark, regime, peer-RS, and strategy indicator series in O(N)
    if bench_list:
        bench_closes = [b.close for b in bench_list]
        bench_ctx: dict[str, Any] | None = {
            "closes": bench_closes,
            "wrs": weighted_relative_strength_return_series(bench_closes),
            "sma_cache": {},
        }
        bench_regimes = _precompute_causal_regime_series(bench_list)
        first_sym_dates: list[date] = []
        proxy_regimes: list[str] = []
    else:
        bench_ctx = None
        bench_regimes = []
        first_sym = next(iter(clean_series))
        first_sym_dates = dates_by_symbol[first_sym]
        proxy_regimes = _precompute_causal_regime_series(clean_series[first_sym])

    sym_wrs_series: dict[str, list[Decimal | None]] = (
        {
            sym: weighted_relative_strength_return_series([b.close for b in bars_list])
            for sym, bars_list in clean_series.items()
        }
        if len(clean_series) >= 3
        else {}
    )
    sym_precomputed: dict[str, list[dict[str, Decimal | int | str | None]]] = {
        sym: strategy.precompute_series(bars_list, bench_list, precomputed_benchmark=bench_ctx)
        for sym, bars_list in clean_series.items()
    }

    for cur_date in active_dates:
        if daily_loss_day != cur_date:
            # Snapshot beginning-of-day mark-to-market equity
            mtm_pos = Decimal("0.00")
            for sym, pos in positions.items():
                mtm_pos += Decimal(pos.quantity) * pos.day_mark_price
            daily_start_equity = max(Decimal("1.00"), money(cash + mtm_pos))
            daily_realized = Decimal("0.00")
            daily_costs = Decimal("0.00")
            daily_orders_sent = 0
            daily_loss_day = cur_date

        b_idx = bisect_right(bench_dates, cur_date) - 1 if bench_dates else -1
        if bench_list:
            cur_regime = bench_regimes[b_idx] if b_idx >= 0 else "Warmup"
        else:
            f_idx = bisect_right(first_sym_dates, cur_date) - 1
            cur_regime = proxy_regimes[f_idx] if f_idx >= 0 else "Warmup"

        exited_today: set[str] = set()

        # Step 0: Open-position & pending-entry continuity across corporate action ex-dates
        # (in adjusted price modes, historical pre-ex prices already sit on post-ex scale).
        if adjustment_mode == "unadjusted" and position_actions_by_symbol:
            for sym, pos in positions.items():
                for act in position_actions_by_symbol.get(sym, ()):
                    sig_key = (act.action_type, act.ex_date)
                    if pos.entry_date < act.ex_date <= cur_date and sig_key not in pos.applied_action_keys:
                        calc = compute_position_continuity(
                            quantity=pos.quantity,
                            average_price=pos.entry_price,
                            stop_price=pos.stop_price,
                            target_price=pos.target_price,
                            current_fractional_entitlement=pos.fractional_entitlement,
                            action=act,
                        )
                        p_fac, _, _ = compute_action_factors(act, mode="split_bonus")
                        pos.quantity = calc.after_quantity
                        pos.entry_price = calc.after_average_price
                        pos.stop_price = calc.after_stop_price
                        pos.target_price = calc.after_target_price
                        pos.fractional_entitlement = calc.after_fractional_entitlement
                        pos.day_mark_price = price(pos.day_mark_price * p_fac)
                        pos.applied_action_keys.add(sig_key)
                        position_adjustments.append(
                            PositionContinuityEvent(
                                symbol=sym,
                                ex_date=calc.ex_date.isoformat(),
                                action_type=calc.action_type,
                                before_quantity=calc.before_quantity,
                                after_quantity=calc.after_quantity,
                                fractional_entitlement=calc.after_fractional_entitlement,
                                before_average_price=calc.before_average_price,
                                after_average_price=calc.after_average_price,
                                before_stop_price=calc.before_stop_price,
                                after_stop_price=calc.after_stop_price,
                                before_target_price=calc.before_target_price,
                                after_target_price=calc.after_target_price,
                                notes=calc.notes,
                            )
                        )
            for sym, pend in pending_entries.items():
                for act in position_actions_by_symbol.get(sym, ()):
                    sig_key = (act.action_type, act.ex_date)
                    if pend.signal_date < act.ex_date <= cur_date and sig_key not in pend.applied_action_keys:
                        calc = compute_position_continuity(
                            quantity=pend.quantity,
                            average_price=pend.limit_price,
                            stop_price=pend.stop_price,
                            target_price=pend.target_price,
                            current_fractional_entitlement=pend.fractional_entitlement,
                            action=act,
                        )
                        pend.quantity = calc.after_quantity
                        pend.limit_price = calc.after_average_price
                        pend.stop_price = calc.after_stop_price
                        pend.target_price = calc.after_target_price
                        pend.fractional_entitlement = calc.after_fractional_entitlement
                        pend.applied_action_keys.add(sig_key)

        def _execute_sell_shares(
            sym: str, pos: _SimPos, bar: Bar, sell_qty: int, raw_px: Decimal, reason: str
        ) -> None:
            nonlocal cash, total_fees, total_slippage, daily_realized, daily_costs
            cap = _vol_cap(bar.volume, vol_part)
            fill_qty = min(sell_qty, pos.quantity, cap)
            if fill_qty <= 0:
                pos.exit_scheduled = True
                pos.exit_reason = reason
                return
            fill_px = _slip_px(raw_px, slip_d, "sell")
            notional = money(fill_px * Decimal(fill_qty), allow_negative=False)
            exit_fee = fee_cash(notional, fee_d)
            exit_slip = money(abs(raw_px - fill_px) * Decimal(fill_qty), allow_negative=False)
            cash += notional - exit_fee

            frac = Decimal(fill_qty) / Decimal(pos.quantity)
            alloc_notional = money(pos.remaining_notional * frac, allow_negative=False)
            alloc_entry_fee = money(pos.remaining_fee * frac, allow_negative=False)
            alloc_entry_slip = money(pos.remaining_slippage * frac, allow_negative=False)
            gross_pnl = money(notional - alloc_notional)
            net_pnl = money(gross_pnl - alloc_entry_fee - exit_fee)
            ret_pct = (
                ((net_pnl / (alloc_notional + alloc_entry_fee)) * Decimal("100")).quantize(
                    Decimal("0.01")
                )
                if alloc_notional > Decimal("0")
                else Decimal("0.00")
            )
            hold_days = max(1, (cur_date - pos.entry_date).days)

            trades.append(
                ResearchTrade(
                    symbol=sym,
                    strategy_code=strategy.metadata.code,
                    signal_time=pos.signal_time,
                    entry_time=pos.entry_time,
                    entry_price=pos.entry_price,
                    exit_time=bar.bar_time,
                    exit_price=fill_px,
                    quantity=fill_qty,
                    holding_days=hold_days,
                    fees=alloc_entry_fee + exit_fee,
                    slippage=alloc_entry_slip + exit_slip,
                    gross_pnl=gross_pnl,
                    net_pnl=net_pnl,
                    return_pct=ret_pct,
                    exit_reason=reason,
                    regime_at_entry=pos.regime_at_entry,
                )
            )
            total_fees += exit_fee
            total_slippage += exit_slip
            daily_costs += exit_fee
            daily_realized += net_pnl
            exited_today.add(sym)

            remaining_q = pos.quantity - fill_qty
            if remaining_q <= 0:
                del positions[sym]
            else:
                pos.quantity = remaining_q
                pos.remaining_notional -= alloc_notional
                pos.remaining_fee -= alloc_entry_fee
                pos.remaining_slippage -= alloc_entry_slip
                pos.exit_scheduled = True
                pos.exit_reason = reason

        # Step 1: Open-of-bar exits first (freeing cash & enforcing stop priority)
        for sym in list(positions.keys()):
            idx = sym_date_to_idx[sym].get(cur_date)
            if idx is None:
                continue
            bar = clean_series[sym][idx]
            pos = positions[sym]
            if bar.open <= pos.stop_price:
                _execute_sell_shares(sym, pos, bar, pos.quantity, bar.open, "stop_gap")
            elif pos.target_price is not None and bar.open >= pos.target_price:
                _execute_sell_shares(sym, pos, bar, pos.quantity, bar.open, "target_gap")
            elif pos.exit_scheduled:
                _execute_sell_shares(
                    sym, pos, bar, pos.quantity, bar.open, pos.exit_reason or "signal_exit"
                )

        # Step 2: Open-of-bar pending entries generated at previous close
        for sym in list(pending_entries.keys()):
            pend = pending_entries.pop(sym)
            idx = sym_date_to_idx[sym].get(cur_date)
            if idx is None or sym in positions or sym in exited_today:
                continue
            if len(positions) >= base_limits.max_open_positions:
                continue
            bar = clean_series[sym][idx]
            fill_px = _slip_px(bar.open, slip_d, "buy")
            if fill_px > pend.limit_price:
                continue
            unit_cost = fill_px * (Decimal("1") + fee_d / Decimal("10000"))
            affordable = int((cash / unit_cost).to_integral_value(rounding=ROUND_FLOOR)) if unit_cost > 0 else 0
            cap = _vol_cap(bar.volume, vol_part)
            fill_qty = min(pend.quantity, affordable, cap)
            if fill_qty <= 0:
                continue
            notional = money(fill_px * Decimal(fill_qty), allow_negative=False)
            entry_fee = fee_cash(notional, fee_d)
            entry_slip = money(abs(fill_px - bar.open) * Decimal(fill_qty), allow_negative=False)
            if notional + entry_fee > cash:
                continue
            cash -= notional + entry_fee
            total_fees += entry_fee
            total_slippage += entry_slip
            daily_costs += entry_fee

            # Keep stop fraction proportionate to actual fill price
            stop_frac = (pend.limit_price - pend.stop_price) / pend.limit_price if pend.limit_price > 0 else base_limits.stop_fraction
            actual_stop = price(fill_px * (Decimal("1") - max(Decimal("0.005"), stop_frac)))
            actual_target = (
                price(fill_px * (Decimal("1") + to_decimal(target_fraction)))
                if target_fraction is not None
                else (
                    price(fill_px * (Decimal("1") + ((pend.target_price - pend.limit_price) / pend.limit_price)))
                    if pend.target_price is not None and pend.limit_price > 0
                    else None
                )
            )
            positions[sym] = _SimPos(
                symbol=sym,
                signal_time=pend.signal_time,
                entry_time=bar.bar_time,
                entry_date=cur_date,
                entry_price=fill_px,
                quantity=fill_qty,
                remaining_notional=notional,
                remaining_fee=entry_fee,
                remaining_slippage=entry_slip,
                stop_price=actual_stop,
                target_price=actual_target,
                day_mark_price=bar.close,
                regime_at_entry=pend.regime,
            )

        # Step 3: Intrabar conservative stop-before-target check
        for sym in list(positions.keys()):
            if sym in exited_today:
                continue
            idx = sym_date_to_idx[sym].get(cur_date)
            if idx is None:
                continue
            bar = clean_series[sym][idx]
            pos = positions[sym]
            if bar.low <= pos.stop_price:
                _execute_sell_shares(sym, pos, bar, pos.quantity, pos.stop_price, "stop_intrabar")
            elif pos.target_price is not None and bar.high >= pos.target_price:
                _execute_sell_shares(sym, pos, bar, pos.quantity, pos.target_price, "target_hit")

        # Mark-to-market equity before close signal scan (needed for Risk Engine equity/unrealized)
        unrealized_total = Decimal("0.00")
        pos_market_value = Decimal("0.00")
        for sym, pos in positions.items():
            idx = sym_date_to_idx[sym].get(cur_date)
            mark = clean_series[sym][idx].close if idx is not None else pos.day_mark_price
            pos.day_mark_price = mark
            pos_market_value += money(Decimal(pos.quantity) * mark, allow_negative=False)
            unrealized_total += money((mark - pos.entry_price) * Decimal(pos.quantity))

        cur_equity = money(cash + pos_market_value, allow_negative=False)
        peak_equity = max(peak_equity, cur_equity)
        drawdown_pct = (
            (((peak_equity - cur_equity) / peak_equity) * Decimal("100")).quantize(Decimal("0.01"))
            if peak_equity > Decimal("0")
            else Decimal("0.00")
        )

        # Causal peer RS percentile strictly on bars <= cur_date
        peer_rs_map: dict[str, Decimal] = {}
        if len(clean_series) >= 3:
            raw_rs: dict[str, Decimal] = {}
            for sym in clean_series:
                s_idx = sym_date_to_idx[sym].get(cur_date)
                if s_idx is not None:
                    rs_v = sym_wrs_series[sym][s_idx]
                    if rs_v is not None:
                        raw_rs[sym] = rs_v
            if len(raw_rs) >= 2:
                all_r = list(raw_rs.values())
                for sym, val in raw_rs.items():
                    peer_rs_map[sym] = compute_rs_percentile(val, all_r)

        # Step 4: End-of-bar causal strategy signals queued for next trading day
        for sym, bars_list in clean_series.items():
            idx = sym_date_to_idx[sym].get(cur_date)
            if idx is None or idx + 1 < req_bars:
                continue
            bar = bars_list[idx]
            has_pos = sym in positions
            fund = fundamentals_by_symbol.get(sym) if fundamentals_by_symbol else None
            precomp_list = sym_precomputed.get(sym) or ()
            precomp_dict = (
                precomp_list[idx] if idx < len(precomp_list) and precomp_list[idx] else None
            )
            eval_res = strategy.evaluate(
                StrategyEvaluationInput(
                    bars=bars_list,
                    eval_index=idx,
                    benchmark_bars=(
                        ()
                        if precomp_dict is not None or b_idx < 0
                        else _CausalBarPrefixView(bench_list, b_idx)
                    ),
                    universe_rs_rank=peer_rs_map.get(sym),
                    fundamentals=fund,
                    has_open_position=has_pos,
                    open_entry_price=positions[sym].entry_price if has_pos else None,
                    open_stop_price=positions[sym].stop_price if has_pos else None,
                    seen_signal_ids=frozenset(seen_signals),
                    prevalidated=True,
                    precomputed_indicators=precomp_dict,
                )
            )
            if has_pos and eval_res.exit_conditions_met:
                pos = positions[sym]
                if not pos.exit_scheduled:
                    pos.exit_scheduled = True
                    pos.exit_reason = "strategy_exit"
            elif (
                not has_pos
                and sym not in exited_today
                and sym not in pending_entries
                and eval_res.action == SignalAction.BUY
                and eval_res.sizing_inputs is not None
            ):
                sig_id = make_signal_id(strategy.metadata.code, bar.symbol, bar.exchange, bar.timeframe, bar.bar_time)
                sizing = eval_res.sizing_inputs
                eff_limits = RiskLimits(
                    risk_fraction=base_limits.risk_fraction,
                    stop_fraction=sizing.stop_fraction,
                    max_daily_loss_fraction=base_limits.max_daily_loss_fraction,
                    max_drawdown_fraction=base_limits.max_drawdown_fraction,
                    max_open_positions=base_limits.max_open_positions,
                    max_orders_per_run=base_limits.max_orders_per_run,
                    kill_switch=base_limits.kill_switch,
                )
                approval = approve_long_entry(
                    signal_close=bar.close,
                    cash=cash,
                    equity=cur_equity,
                    initial_cash=init_cash,
                    realized_pnl=daily_realized,
                    open_positions=len(positions) + len(pending_entries),
                    orders_sent=daily_orders_sent,
                    data_ok=True,
                    duplicate=sig_id in seen_signals,
                    limits=eff_limits,
                    costs=costs,
                    peak_equity=peak_equity,
                    daily_start_equity=daily_start_equity,
                    unrealized_pnl=unrealized_total,
                    trading_costs=daily_costs,
                )
                seen_signals.add(sig_id)
                if approval.approved and approval.quantity > 0:
                    daily_orders_sent += 1
                    pending_entries[sym] = _PendingEntry(
                        symbol=sym,
                        signal_time=bar.bar_time,
                        signal_date=cur_date,
                        limit_price=approval.reference_price,
                        quantity=approval.quantity,
                        stop_price=sizing.stop_loss_price,
                        target_price=sizing.target_price,
                        regime=cur_regime,
                    )

        bench_eq: Decimal | None = None
        if b_idx >= 0:
            b_close = bench_list[b_idx].close
            if bench_start_close is None and b_close > Decimal("0"):
                bench_start_close = b_close
            if bench_start_close is not None and bench_start_close > Decimal("0"):
                bench_eq = money(init_cash * (b_close / bench_start_close), allow_negative=False)

        equity_curve.append(
            EquityPoint(
                bar_date=cur_date.isoformat(),
                equity=cur_equity,
                cash=money(cash),
                drawdown_pct=drawdown_pct,
                benchmark_equity=bench_eq,
                regime=cur_regime,
            )
        )

    final_equity = equity_curve[-1].equity
    metrics = compute_performance_metrics(
        initial_cash=init_cash,
        ending_equity=final_equity,
        equity_curve=equity_curve,
        trades=trades,
        open_positions_count=len(positions),
        total_fees=total_fees,
        total_slippage=total_slippage,
        start_date=active_dates[0],
        end_date=active_dates[-1],
    )

    # Regime breakdown using realized equity segment returns and trades entered in each regime
    regime_stats: list[RegimeStats] = []
    if equity_curve:
        reg_bars: dict[str, list[float]] = {}
        for i in range(1, len(equity_curve)):
            reg = equity_curve[i].regime
            prev_eq = float(equity_curve[i - 1].equity)
            cur_eq = float(equity_curve[i].equity)
            bar_r = ((cur_eq - prev_eq) / prev_eq) * 100.0 if prev_eq > 0 else 0.0
            reg_bars.setdefault(reg, []).append(bar_r)
        if not reg_bars and len(equity_curve) == 1:
            reg_bars[equity_curve[0].regime] = [0.0]

        for reg_name, rets in reg_bars.items():
            comp = 1.0
            for r in rets:
                comp *= 1.0 + (r / 100.0)
            seg_ret = (comp - 1.0) * 100.0
            avg_r = sum(rets) / len(rets) if rets else 0.0
            reg_trades = [t for t in trades if t.regime_at_entry == reg_name]
            win_r = (
                (Decimal(sum(1 for t in reg_trades if t.net_pnl > 0)) / Decimal(len(reg_trades)) * Decimal("100")).quantize(
                    Decimal("0.01")
                )
                if reg_trades
                else None
            )
            regime_stats.append(
                RegimeStats(
                    regime=reg_name,
                    bars_count=len(rets),
                    segment_return_pct=Decimal(f"{seg_ret:.2f}"),
                    avg_bar_return_pct=Decimal(f"{avg_r:.4f}"),
                    trade_count=len(reg_trades),
                    win_rate_pct=win_r,
                )
            )

    if any("synthetic" in p for p in (provenance_by_symbol or {}).values()):
        warnings.append("Synthetic sample dataset included; do not interpret as real market profitability.")
    if len(active_dates) < req_bars:
        warnings.append(
            f"Evaluation span has {len(active_dates)} active sessions whereas strategy requires {req_bars} warmup bars; signals await warmup."
        )

    return ResearchBacktestResult(
        strategy_code=meta.code,
        strategy_name=meta.name,
        strategy_category=meta.research_category,
        symbols=sorted(clean_series.keys()),
        provenance_by_symbol=provenance_by_symbol or {},
        timeframe=timeframe,
        start_date=active_dates[0].isoformat(),
        end_date=active_dates[-1].isoformat(),
        initial_cash=init_cash,
        ending_cash=money(cash),
        ending_equity=final_equity,
        bars_evaluated=len(active_dates),
        fee_bps=fee_d,
        slippage_bps=slip_d,
        metrics=metrics,
        regime_breakdown=regime_stats,
        equity_curve=equity_curve,
        trades=trades,
        skipped_symbols=skipped,
        warnings=warnings,
        adjustment_mode=adjustment_mode,
        applied_corporate_actions=applied_corporate_actions,
        position_adjustments=position_adjustments,
    )


def run_walk_forward_validation(
    *,
    strategy_code: str,
    bars_by_symbol: dict[str, Sequence[Bar]],
    benchmark_bars: Sequence[Bar] | None = None,
    fundamentals_by_symbol: dict[str, FundamentalSnapshot] | None = None,
    param_candidates: Sequence[dict[str, object]] | None = None,
    n_splits: int = 3,
    train_ratio: Decimal = Decimal("0.70"),
    embargo_bars: int = 1,
    initial_cash: Decimal = Decimal("1000000"),
    fee_bps: Decimal = Decimal("5"),
    slippage_bps: Decimal = Decimal("5"),
    volume_participation: Decimal = Decimal("1.0"),
    max_positions: int = 5,
    limits: RiskLimits | None = None,
    corporate_actions_by_symbol: dict[str, Sequence[Any]] | None = None,
    benchmark_corporate_actions: Sequence[Any] | None = None,
    adjustment_mode: AdjustmentMode = "split_bonus",
    source_warnings: Sequence[str] = (),
) -> WalkForwardResult:
    """Chronological walk-forward train/test splits with strict embargo and anti-leakage guarantees."""
    if n_splits < 2:
        raise ValueError("n_splits must be at least 2")
    tr_ratio = to_decimal(train_ratio, name="train_ratio")
    if not (Decimal("0.40") <= tr_ratio <= Decimal("0.85")):
        raise ValueError("train_ratio must be within [0.40, 0.85]")
    if embargo_bars < 0:
        raise ValueError("embargo_bars must be >= 0")

    strategy = get_research_strategy(strategy_code)
    req_warmup = strategy.metadata.required_bars

    all_dates = sorted(
        {_bar_local_date(b) for bars in bars_by_symbol.values() for b in bars}
    )
    if len(all_dates) < req_warmup + 40:
        raise ValueError(
            f"Walk-forward requires at least {req_warmup + 40} total dates across series, got {len(all_dates)}."
        )

    post_warmup_dates = all_dates[req_warmup - 1 :]
    fold_span = len(post_warmup_dates) // n_splits
    if fold_span < 15:
        raise ValueError(
            f"Insufficient post-warmup sessions ({len(post_warmup_dates)}) for {n_splits} walk-forward folds."
        )

    candidates: list[dict[str, object]] = (
        list(param_candidates)
        if param_candidates
        else [
            {},
            {"max_stop_fraction": Decimal("0.06")} if strategy_code != "sample_sma_volume" else {},
        ]
    )
    # Deduplicate empty dicts cleanly
    dedup_candidates: list[dict[str, object]] = []
    seen_cands: set[str] = set()
    for c in candidates:
        key = repr(sorted((k, str(v)) for k, v in c.items()))
        if key not in seen_cands:
            seen_cands.add(key)
            dedup_candidates.append(c)

    folds: list[WalkForwardFold] = []
    oos_equity_compound = Decimal("1.0")
    warnings: list[str] = list(dict.fromkeys(source_warnings))

    for split_idx in range(n_splits):
        seg_start = split_idx * fold_span
        seg_end = (split_idx + 1) * fold_span if split_idx < n_splits - 1 else len(post_warmup_dates)
        seg = post_warmup_dates[seg_start:seg_end]

        train_len = max(10, int(len(seg) * float(tr_ratio)))
        test_start_idx = train_len + embargo_bars
        if test_start_idx >= len(seg) - 5:
            warnings.append(f"Fold {split_idx + 1} skipped due to insufficient remaining test bars.")
            continue

        train_start_d = seg[0]
        train_end_d = seg[train_len - 1]
        test_start_d = seg[test_start_idx]
        test_end_d = seg[-1]

        # Strictly slice series up to `train_end_d` during parameter selection (zero test leakage!)
        train_only_bars: dict[str, list[Bar]] = {}
        for sym, raw_b in bars_by_symbol.items():
            train_only_bars[sym] = [b for b in raw_b if _bar_local_date(b) <= train_end_d]
        train_bench = (
            [b for b in benchmark_bars if _bar_local_date(b) <= train_end_d]
            if benchmark_bars
            else None
        )

        best_cand: dict[str, object] = dedup_candidates[0]
        best_res: ResearchBacktestResult | None = None
        best_score = Decimal("-999999")

        for cand in dedup_candidates:
            try:
                cand_res = run_research_backtest(
                    strategy_code=strategy_code,
                    bars_by_symbol=train_only_bars,
                    benchmark_bars=train_bench,
                    fundamentals_by_symbol=fundamentals_by_symbol,
                    param_overrides=cand or None,
                    start_date=train_start_d,
                    end_date=train_end_d,
                    initial_cash=initial_cash,
                    limits=limits,
                    fee_bps=fee_bps,
                    slippage_bps=slippage_bps,
                    volume_participation=volume_participation,
                    max_positions=max_positions,
                    corporate_actions_by_symbol=corporate_actions_by_symbol,
                    benchmark_corporate_actions=benchmark_corporate_actions,
                    adjustment_mode=adjustment_mode,
                )
            except Exception:  # noqa: BLE001
                continue
            score = cand_res.metrics.sharpe_ratio or cand_res.metrics.total_return_pct
            if best_res is None or score > best_score:
                best_score = score
                best_cand = cand
                best_res = cand_res

        if best_res is None:
            raise ValueError(f"All parameter candidates failed in train fold {split_idx + 1}.")

        # Evaluate frozen chosen params strictly on unseen OOS test fold (series capped at test_end_d)
        test_bars_capped: dict[str, list[Bar]] = {}
        for sym, raw_b in bars_by_symbol.items():
            test_bars_capped[sym] = [b for b in raw_b if _bar_local_date(b) <= test_end_d]
        test_bench = (
            [b for b in benchmark_bars if _bar_local_date(b) <= test_end_d]
            if benchmark_bars
            else None
        )

        oos_res = run_research_backtest(
            strategy_code=strategy_code,
            bars_by_symbol=test_bars_capped,
            benchmark_bars=test_bench,
            fundamentals_by_symbol=fundamentals_by_symbol,
            param_overrides=best_cand or None,
            start_date=test_start_d,
            end_date=test_end_d,
            initial_cash=initial_cash,
            limits=limits,
            fee_bps=fee_bps,
            slippage_bps=slippage_bps,
            volume_participation=volume_participation,
            max_positions=max_positions,
            corporate_actions_by_symbol=corporate_actions_by_symbol,
            benchmark_corporate_actions=benchmark_corporate_actions,
            adjustment_mode=adjustment_mode,
        )

        oos_equity_compound *= Decimal("1") + (oos_res.metrics.total_return_pct / Decimal("100"))
        folds.append(
            WalkForwardFold(
                fold_index=split_idx + 1,
                train_start=train_start_d.isoformat(),
                train_end=train_end_d.isoformat(),
                test_start=test_start_d.isoformat(),
                test_end=test_end_d.isoformat(),
                train_bars=best_res.bars_evaluated,
                test_bars=oos_res.bars_evaluated,
                chosen_params={k: str(v) for k, v in best_cand.items()} or {"default": "standard"},
                is_total_return_pct=best_res.metrics.total_return_pct,
                is_sharpe_ratio=best_res.metrics.sharpe_ratio,
                is_trades=best_res.metrics.trade_count,
                oos_total_return_pct=oos_res.metrics.total_return_pct,
                oos_sharpe_ratio=oos_res.metrics.sharpe_ratio,
                oos_max_drawdown_pct=oos_res.metrics.max_drawdown_pct,
                oos_trades=oos_res.metrics.trade_count,
            )
        )

    if not folds:
        raise ValueError("Walk-forward produced zero valid folds.")

    oos_combined_pct = ((oos_equity_compound - Decimal("1")) * Decimal("100")).quantize(
        Decimal("0.01")
    )
    avg_is = (
        sum((f.is_total_return_pct for f in folds), Decimal("0")) / Decimal(len(folds))
    ).quantize(Decimal("0.01"))
    avg_oos = (
        sum((f.oos_total_return_pct for f in folds), Decimal("0")) / Decimal(len(folds))
    ).quantize(Decimal("0.01"))
    degrad = (
        (avg_oos / avg_is).quantize(Decimal("0.02")) if avg_is > Decimal("0") else None
    )

    total_oos_trades = sum(f.oos_trades for f in folds)
    overfit_warn: str | None = None
    if avg_is > Decimal("2") and avg_oos <= Decimal("0"):
        overfit_warn = (
            f"Overfitting warning: positive average In-Sample return ({avg_is}%) reversed to "
            f"Out-of-Sample ({avg_oos}%)."
        )
    elif degrad is not None and degrad < Decimal("0.40"):
        overfit_warn = f"OOS return retention is low (degradation ratio={degrad}); inspect parameter sensitivity."
    elif total_oos_trades < 10:
        overfit_warn = f"Insufficient out-of-sample trade sample size ({total_oos_trades} trades)."

    sufficiency = "SUFFICIENT" if total_oos_trades >= 10 and len(folds) >= 2 else "INSUFFICIENT_TRADES"

    return WalkForwardResult(
        strategy_code=strategy.metadata.code,
        strategy_name=strategy.metadata.name,
        symbols=sorted(bars_by_symbol.keys()),
        n_splits=len(folds),
        train_ratio=tr_ratio,
        embargo_bars=embargo_bars,
        folds=folds,
        oos_combined_return_pct=oos_combined_pct,
        avg_is_return_pct=avg_is,
        avg_oos_return_pct=avg_oos,
        degradation_ratio=degrad,
        overfitting_warning=overfit_warn,
        sample_sufficiency=sufficiency,
        warnings=warnings,
        adjustment_mode=adjustment_mode,
    )


def compare_strategies(
    *,
    strategy_codes: Sequence[str],
    bars_by_symbol: dict[str, Sequence[Bar]],
    benchmark_bars: Sequence[Bar] | None = None,
    benchmark_symbol: str | None = None,
    fundamentals_by_symbol: dict[str, FundamentalSnapshot] | None = None,
    start_date: date | None = None,
    end_date: date | None = None,
    initial_cash: Decimal = Decimal("1000000"),
    fee_bps: Decimal = Decimal("5"),
    slippage_bps: Decimal = Decimal("5"),
    volume_participation: Decimal = Decimal("1.0"),
    max_positions: int = 5,
    limits: RiskLimits | None = None,
    provenance_by_symbol: dict[str, str] | None = None,
    corporate_actions_by_symbol: dict[str, Sequence[Any]] | None = None,
    benchmark_corporate_actions: Sequence[Any] | None = None,
    adjustment_mode: AdjustmentMode = "split_bonus",
    source_warnings: Sequence[str] = (),
) -> StrategyComparisonResult:
    """Evaluate multiple strategies side-by-side over identical universe, window, and cost settings."""
    if not strategy_codes:
        raise ValueError("Select at least one strategy code to compare.")

    items: list[StrategyComparisonItem] = []
    warnings: list[str] = list(dict.fromkeys(source_warnings))
    resolved_start = start_date.isoformat() if start_date else ""
    resolved_end = end_date.isoformat() if end_date else ""
    timeframe = next(iter(bars_by_symbol.values()))[0].timeframe if bars_by_symbol else "1d"

    for code in strategy_codes:
        res = run_research_backtest(
            strategy_code=code,
            bars_by_symbol=bars_by_symbol,
            benchmark_bars=benchmark_bars,
            fundamentals_by_symbol=fundamentals_by_symbol,
            start_date=start_date,
            end_date=end_date,
            initial_cash=initial_cash,
            fee_bps=fee_bps,
            slippage_bps=slippage_bps,
            volume_participation=volume_participation,
            max_positions=max_positions,
            limits=limits,
            provenance_by_symbol=provenance_by_symbol,
            corporate_actions_by_symbol=corporate_actions_by_symbol,
            benchmark_corporate_actions=benchmark_corporate_actions,
            adjustment_mode=adjustment_mode,
        )
        resolved_start = res.start_date
        resolved_end = res.end_date
        for w in res.warnings:
            if w not in warnings:
                warnings.append(w)
        items.append(
            StrategyComparisonItem(
                strategy_code=res.strategy_code,
                strategy_name=res.strategy_name,
                strategy_category=res.strategy_category,
                total_return_pct=res.metrics.total_return_pct,
                cagr_pct=res.metrics.cagr_pct,
                max_drawdown_pct=res.metrics.max_drawdown_pct,
                sharpe_ratio=res.metrics.sharpe_ratio,
                sortino_ratio=res.metrics.sortino_ratio,
                win_rate_pct=res.metrics.win_rate_pct,
                profit_factor=res.metrics.profit_factor,
                trade_count=res.metrics.trade_count,
                total_costs=money(res.metrics.total_fees + res.metrics.total_slippage),
                excess_return_pct=res.metrics.excess_return_pct,
                sample_sufficiency=res.metrics.sample_sufficiency,
            )
        )

    items.sort(
        key=lambda x: (x.sharpe_ratio is not None, x.sharpe_ratio or Decimal("-999"), x.total_return_pct),
        reverse=True,
    )

    return StrategyComparisonResult(
        symbols=sorted(bars_by_symbol.keys()),
        timeframe=timeframe,
        start_date=resolved_start,
        end_date=resolved_end,
        benchmark_symbol=benchmark_symbol,
        items=items,
        warnings=warnings,
        adjustment_mode=adjustment_mode,
    )
