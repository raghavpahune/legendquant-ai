"""Reusable quantitative strategy framework with causal anti-lookahead enforcement."""

from abc import ABC, abstractmethod
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import Decimal
from enum import Enum
from typing import Any

from app.core.money import price, to_decimal
from app.market_data.bars import Bar
from app.market_data.quality import (
    duplicate_timestamps,
    out_of_order,
    parse_timestamp,
    validate_ohlc,
)
from app.risk.engine import make_signal_id


class SignalAction(str, Enum):
    BUY = "BUY"
    SELL = "SELL"
    HOLD = "HOLD"
    NO_SIGNAL = "NO_SIGNAL"


class StrategyClassification(str, Enum):
    EXPERIMENTAL = "experimental"
    RESEARCH_IMPLEMENTED = "research_implemented"
    NOT_IMPLEMENTED = "not_implemented"


@dataclass(frozen=True)
class RuleCheck:
    code: str
    description: str
    passed: bool
    observed: str
    threshold: str
    category: str = "core_rule"  # core_rule | experimental_filter | data_validation | exit_rule
    status: str = "PASS"  # PASS | FAIL | UNAVAILABLE_DATA


@dataclass(frozen=True)
class StrategyMetadata:
    code: str
    name: str
    version: str
    origin: str
    classification: StrategyClassification
    status: str  # IMPLEMENTED | experimental | NOT_IMPLEMENTED
    required_bars: int
    published_methodology: str
    algorithmic_interpretation: str
    required_data: tuple[str, ...]
    configurable_parameters: dict[str, dict[str, str]]
    entry_conditions_summary: str
    exit_conditions_summary: str
    stop_loss_logic: str
    risk_profile: str
    known_limitations: tuple[str, ...]
    live_trading_enabled: bool = False
    research_category: str = "Trend Following"
    required_indicators: tuple[str, ...] = ()
    risk_rules_summary: str = ""


@dataclass(frozen=True)
class PositionSizingInputs:
    """Inputs handed to the central Risk Engine (never bypasses Risk Engine)."""

    suggested_entry_price: Decimal
    stop_loss_price: Decimal
    stop_fraction: Decimal
    risk_per_share: Decimal
    target_price: Decimal | None
    notes: str


@dataclass(frozen=True)
class FundamentalSnapshot:
    """Point-in-time fundamental and institutional sponsorship metrics for CAN SLIM.

    Missing values stay `None` and trigger fail-closed `UNAVAILABLE_DATA` checks
    rather than synthetic defaults. If `reported_at` is set, future filings after
    the evaluated price bar timestamp are rejected to prevent look-ahead bias.
    """

    quarterly_eps_growth: Decimal | None = None
    annual_eps_growth: Decimal | None = None
    quarterly_sales_growth: Decimal | None = None
    institutional_holders_count: int | None = None
    institutional_ownership_pct: Decimal | None = None
    institutional_holders_change: int | None = None
    reported_at: str | None = None


@dataclass(frozen=True)
class StrategyEvaluationInput:
    """Causal input container. Subclasses only see bars up to `eval_index`."""

    bars: Sequence[Bar]
    eval_index: int | None = None
    benchmark_bars: Sequence[Bar] | None = None
    universe_rs_rank: Decimal | None = None
    fundamentals: FundamentalSnapshot | None = None
    has_open_position: bool = False
    open_entry_price: Decimal | None = None
    open_stop_price: Decimal | None = None
    seen_signal_ids: frozenset[str] = field(default_factory=frozenset)
    prevalidated: bool = False
    precomputed_indicators: Mapping[str, Decimal | int | str | None] | None = None


class _CausalBarPrefixView(Sequence[Bar]):
    """Zero-copy read-only prefix view enforcing strict upper index bound `end_idx`."""

    __slots__ = ("_bars", "_end_idx")

    def __init__(self, bars: Sequence[Bar], end_idx: int) -> None:
        self._bars = bars
        self._end_idx = end_idx

    def __len__(self) -> int:
        return self._end_idx + 1

    def __getitem__(self, item):  # type: ignore[override]
        n = self._end_idx + 1
        if isinstance(item, slice):
            start, stop, step = item.indices(n)
            return self._bars[start:stop:step]
        idx = item + n if item < 0 else item
        if idx < 0 or idx >= n:
            raise IndexError("Causal bar prefix index out of range")
        return self._bars[idx]


@dataclass(frozen=True)
class StrategySignalResult:
    strategy_code: str
    symbol: str
    exchange: str
    timeframe: str
    bar_time: str
    signal_id: str
    action: SignalAction
    indicators: dict[str, Decimal | int | str | None]
    rule_checks: tuple[RuleCheck, ...]
    entry_conditions_met: bool
    exit_conditions_met: bool
    stop_loss_price: Decimal | None
    sizing_inputs: PositionSizingInputs | None
    confidence_score: Decimal | None
    explanation: str
    data_issues: tuple[str, ...]
    is_duplicate: bool
    metadata: StrategyMetadata


def _parse_utc(raw: str) -> datetime:
    return parse_timestamp(raw).astimezone(timezone.utc)


def _validate_bar_sequence(bars: Sequence[Bar], *, label: str) -> list[str]:
    if not bars:
        return [f"{label}: series is empty"]

    issues: list[str] = []
    symbols = {b.symbol.strip() for b in bars}
    exchanges = {b.exchange.strip() for b in bars}
    timeframes = {b.timeframe.strip() for b in bars}
    if "" in symbols or len(symbols) != 1:
        issues.append(f"{label}: inconsistent or empty symbol set ({sorted(symbols)})")
    if "" in exchanges or len(exchanges) != 1:
        issues.append(f"{label}: inconsistent or empty exchange set ({sorted(exchanges)})")
    if "" in timeframes or len(timeframes) != 1:
        issues.append(f"{label}: inconsistent or empty timeframe set ({sorted(timeframes)})")

    raw_times: list[str] = []
    for idx, bar in enumerate(bars):
        ohlc_status = validate_ohlc(bar.open, bar.high, bar.low, bar.close, bar.volume)
        if ohlc_status != "ok":
            issues.append(f"{label}[{idx}]: invalid OHLCV ({ohlc_status})")
            if len(issues) >= 10:
                break
        try:
            _parse_utc(bar.bar_time)
            raw_times.append(bar.bar_time)
        except ValueError as exc:
            issues.append(f"{label}[{idx}]: {exc}")
            if len(issues) >= 10:
                break

    if len(raw_times) == len(bars):
        dups = duplicate_timestamps(raw_times)
        if dups:
            issues.append(f"{label}: duplicate timestamps ({dups[:3]})")
        if out_of_order(raw_times):
            issues.append(f"{label}: timestamps are out of chronological order")
    return issues


def _causal_benchmark_slice(
    benchmark_bars: Sequence[Bar] | None, *, max_bar_time: datetime
) -> tuple[list[Bar], list[str]]:
    """Slice benchmark bars up to `max_bar_time` UTC and validate them without leaking future bars."""
    if not benchmark_bars:
        return [], []
    # Validate structural integrity only on benchmark bars up to or across causal prefix
    causal: list[Bar] = []
    issues: list[str] = []
    for idx, bar in enumerate(benchmark_bars):
        try:
            bar_dt = _parse_utc(bar.bar_time)
        except ValueError as exc:
            issues.append(f"benchmark[{idx}]: {exc}")
            return [], issues
        if bar_dt <= max_bar_time:
            causal.append(bar)
    if causal:
        issues.extend(_validate_bar_sequence(causal, label="benchmark"))
    return causal, issues


class BaseStrategy(ABC):
    """Template-method strategy base enforcing validation, causality, and explainability."""

    @property
    @abstractmethod
    def metadata(self) -> StrategyMetadata:
        """Return static documentation and requirements for this strategy."""

    def validate_inputs(
        self, eval_input: StrategyEvaluationInput
    ) -> tuple[Sequence[Bar], Sequence[Bar], list[str]]:
        bars = eval_input.bars
        if not bars:
            return [], [], ["input series is empty"]

        end_idx = len(bars) - 1 if eval_input.eval_index is None else eval_input.eval_index
        if isinstance(end_idx, bool) or not isinstance(end_idx, int):
            return [], [], ["eval_index must be an integer"]
        if end_idx < 0 or end_idx >= len(bars):
            return [], [], [f"eval_index {end_idx} out of bounds for {len(bars)} bars"]

        # Structural anti-lookahead slice: future bars after `end_idx` are strictly unreachable
        if eval_input.prevalidated:
            causal_bars: Sequence[Bar] = (
                bars if end_idx == len(bars) - 1 else _CausalBarPrefixView(bars, end_idx)
            )
            issues: list[str] = []
        else:
            causal_bars = list(bars[: end_idx + 1])
            issues = _validate_bar_sequence(causal_bars, label="bars")

        if eval_input.open_entry_price is not None:
            try:
                entry_dec = to_decimal(eval_input.open_entry_price, name="open_entry_price")
                if entry_dec <= Decimal("0"):
                    issues.append("open_entry_price must be positive")
            except (TypeError, ValueError) as exc:
                issues.append(str(exc))

        if eval_input.open_stop_price is not None:
            try:
                stop_dec = to_decimal(eval_input.open_stop_price, name="open_stop_price")
                if stop_dec <= Decimal("0"):
                    issues.append("open_stop_price must be positive")
            except (TypeError, ValueError) as exc:
                issues.append(str(exc))

        if eval_input.universe_rs_rank is not None:
            try:
                rs = to_decimal(eval_input.universe_rs_rank, name="universe_rs_rank")
                if not (Decimal("0") <= rs <= Decimal("99")):
                    issues.append(f"universe_rs_rank must be within [0, 99], got {rs}")
            except (TypeError, ValueError) as exc:
                issues.append(str(exc))

        if eval_input.fundamentals is not None:
            fund = eval_input.fundamentals
            for field_name, val in (
                ("quarterly_eps_growth", fund.quarterly_eps_growth),
                ("annual_eps_growth", fund.annual_eps_growth),
                ("quarterly_sales_growth", fund.quarterly_sales_growth),
            ):
                if val is not None:
                    try:
                        to_decimal(val, name=field_name)
                    except (TypeError, ValueError) as exc:
                        issues.append(str(exc))
            if fund.institutional_ownership_pct is not None:
                try:
                    pct = to_decimal(
                        fund.institutional_ownership_pct,
                        name="institutional_ownership_pct",
                    )
                    if not (Decimal("0") <= pct <= Decimal("100")):
                        issues.append(
                            f"institutional_ownership_pct must be within [0, 100], got {pct}"
                        )
                except (TypeError, ValueError) as exc:
                    issues.append(str(exc))
            if fund.institutional_holders_count is not None:
                if isinstance(fund.institutional_holders_count, bool) or not isinstance(
                    fund.institutional_holders_count, int
                ):
                    issues.append("institutional_holders_count must be an integer")
                elif fund.institutional_holders_count < 0:
                    issues.append("institutional_holders_count cannot be negative")
            if fund.institutional_holders_change is not None:
                if isinstance(fund.institutional_holders_change, bool) or not isinstance(
                    fund.institutional_holders_change, int
                ):
                    issues.append("institutional_holders_change must be an integer")
            if fund.reported_at is not None:
                try:
                    rep_utc = _parse_utc(fund.reported_at)
                    if not issues and rep_utc > _parse_utc(causal_bars[-1].bar_time):
                        issues.append(
                            "fundamental snapshot reported_at is after evaluated bar_time (look-ahead blocked)"
                        )
                except ValueError as exc:
                    issues.append(f"fundamentals.reported_at: {exc}")

        required = self.metadata.required_bars
        if len(causal_bars) < required:
            issues.append(
                f"insufficient historical data: require at least {required} bars, got {len(causal_bars)}"
            )

        causal_bench: Sequence[Bar] = []
        if not issues:
            if eval_input.prevalidated:
                causal_bench = eval_input.benchmark_bars or ()
            else:
                current_utc = _parse_utc(causal_bars[-1].bar_time)
                causal_bench, bench_issues = _causal_benchmark_slice(
                    eval_input.benchmark_bars, max_bar_time=current_utc
                )
                issues.extend(bench_issues)

        return causal_bars, causal_bench, issues

    def precompute_series(
        self,
        bars: Sequence[Bar],  # noqa: ARG002
        benchmark_bars: Sequence[Bar] = (),  # noqa: ARG002
        *,
        precomputed_benchmark: Mapping[str, Any] | None = None,  # noqa: ARG002
    ) -> list[dict[str, Decimal | int | str | None]]:
        """Optionally return O(N) causal indicator dicts aligned 1:1 with `bars`."""
        return []

    def apply_dynamic_eval_inputs(
        self,
        indicators: dict[str, Decimal | int | str | None],
        eval_input: StrategyEvaluationInput,
    ) -> dict[str, Decimal | int | str | None]:
        """Overlay bar-independent cross-sectional/fundamental runtime inputs onto precomputed indicators."""
        if eval_input.universe_rs_rank is not None:
            indicators["universe_rs_rank"] = eval_input.universe_rs_rank
            if "rs_mode" in indicators:
                indicators["rs_mode"] = "universe_rank"
        return indicators

    @abstractmethod
    def compute_indicators(
        self,
        bars: Sequence[Bar],
        benchmark_bars: Sequence[Bar],
        eval_input: StrategyEvaluationInput,
    ) -> dict[str, Decimal | int | str | None]:
        """Compute indicators solely from causal `bars` and `benchmark_bars`."""

    @abstractmethod
    def evaluate_entry(
        self,
        bars: Sequence[Bar],
        indicators: dict[str, Decimal | int | str | None],
        eval_input: StrategyEvaluationInput,
    ) -> tuple[bool, list[RuleCheck]]:
        """Evaluate entry rules and return `(passed, rule_checks)`."""

    @abstractmethod
    def evaluate_exit(
        self,
        bars: Sequence[Bar],
        indicators: dict[str, Decimal | int | str | None],
        eval_input: StrategyEvaluationInput,
    ) -> tuple[bool, list[RuleCheck]]:
        """Evaluate exit conditions for an existing open long position."""

    @abstractmethod
    def compute_stop_loss(
        self,
        bars: Sequence[Bar],
        indicators: dict[str, Decimal | int | str | None],
        eval_input: StrategyEvaluationInput,
    ) -> tuple[Decimal | None, Decimal | None, str]:
        """Return `(stop_price, target_price, notes)` for a candidate long entry."""

    def build_sizing_inputs(
        self,
        *,
        entry_price: Decimal,
        stop_price: Decimal | None,
        target_price: Decimal | None,
        notes: str,
    ) -> PositionSizingInputs | None:
        if stop_price is None or entry_price <= Decimal("0") or stop_price >= entry_price:
            return None
        clean_entry = price(entry_price)
        clean_stop = price(stop_price)
        risk_share = price(clean_entry - clean_stop)
        if risk_share <= Decimal("0"):
            return None
        stop_fraction = (risk_share / clean_entry).quantize(Decimal("0.000001"))
        return PositionSizingInputs(
            suggested_entry_price=clean_entry,
            stop_loss_price=clean_stop,
            stop_fraction=stop_fraction,
            risk_per_share=risk_share,
            target_price=price(target_price) if target_price is not None else None,
            notes=notes,
        )

    def format_explanation(
        self,
        action: SignalAction,
        checks: Sequence[RuleCheck],
        issues: Sequence[str],
    ) -> str:
        meta = self.metadata
        if issues:
            return f"{meta.code} {action.value}: blocked due to data/input checks: {'; '.join(issues)}"
        passed_count = sum(1 for c in checks if c.passed)
        total = len(checks)
        failed = [c.code for c in checks if not c.passed]
        if action == SignalAction.BUY:
            return f"{meta.code} BUY: all {total}/{total} entry criteria passed."
        if action == SignalAction.SELL:
            return f"{meta.code} SELL: exit condition triggered ({', '.join(c.code for c in checks if c.passed)})."
        if action == SignalAction.HOLD:
            return f"{meta.code} HOLD: open position remains valid ({passed_count}/{total} checks)."
        if failed:
            return f"{meta.code} NO_SIGNAL ({passed_count}/{total} passed; failed: {', '.join(failed)})."
        return f"{meta.code} NO_SIGNAL: entry criteria not met."

    def evaluate(self, eval_input: StrategyEvaluationInput) -> StrategySignalResult:
        meta = self.metadata
        causal_bars, causal_bench, issues = self.validate_inputs(eval_input)
        last_bar = causal_bars[-1] if causal_bars else None
        symbol = last_bar.symbol if last_bar else ""
        exchange = last_bar.exchange if last_bar else ""
        timeframe = last_bar.timeframe if last_bar else ""
        bar_time = last_bar.bar_time if last_bar else ""

        signal_id = ""
        if last_bar is not None and not issues:
            try:
                signal_id = make_signal_id(
                    meta.code, symbol, exchange, timeframe, bar_time
                )
            except ValueError as exc:
                issues.append(str(exc))

        if issues:
            checks = tuple(
                RuleCheck(
                    code="input_validation",
                    description="Causal OHLCV & minimum history validation",
                    passed=False,
                    observed=issue,
                    threshold="Valid non-empty chronological OHLCV bars",
                    category="data_validation",
                    status="FAIL",
                )
                for issue in issues
            )
            return StrategySignalResult(
                strategy_code=meta.code,
                symbol=symbol,
                exchange=exchange,
                timeframe=timeframe,
                bar_time=bar_time,
                signal_id=signal_id,
                action=SignalAction.NO_SIGNAL,
                indicators={},
                rule_checks=checks,
                entry_conditions_met=False,
                exit_conditions_met=False,
                stop_loss_price=None,
                sizing_inputs=None,
                confidence_score=None,
                explanation=self.format_explanation(SignalAction.NO_SIGNAL, checks, issues),
                data_issues=tuple(issues),
                is_duplicate=False,
                metadata=meta,
            )

        if signal_id in eval_input.seen_signal_ids:
            dup_check = RuleCheck(
                code="duplicate_signal_guard",
                description="Signal identity must not repeat for same strategy/instrument/timeframe/timestamp",
                passed=False,
                observed=signal_id,
                threshold="Unique signal identity",
                category="data_validation",
                status="FAIL",
            )
            return StrategySignalResult(
                strategy_code=meta.code,
                symbol=symbol,
                exchange=exchange,
                timeframe=timeframe,
                bar_time=bar_time,
                signal_id=signal_id,
                action=SignalAction.NO_SIGNAL,
                indicators={},
                rule_checks=(dup_check,),
                entry_conditions_met=False,
                exit_conditions_met=False,
                stop_loss_price=None,
                sizing_inputs=None,
                confidence_score=None,
                explanation=f"{meta.code} NO_SIGNAL: duplicate signal blocked ({signal_id}).",
                data_issues=(),
                is_duplicate=True,
                metadata=meta,
            )

        assert last_bar is not None
        if eval_input.precomputed_indicators is not None:
            indicators = self.apply_dynamic_eval_inputs(
                dict(eval_input.precomputed_indicators), eval_input
            )
        else:
            indicators = self.compute_indicators(causal_bars, causal_bench, eval_input)

        if eval_input.has_open_position:
            exit_met, exit_checks = self.evaluate_exit(causal_bars, indicators, eval_input)
            action = SignalAction.SELL if exit_met else SignalAction.HOLD
            return StrategySignalResult(
                strategy_code=meta.code,
                symbol=symbol,
                exchange=exchange,
                timeframe=timeframe,
                bar_time=bar_time,
                signal_id=signal_id,
                action=action,
                indicators=indicators,
                rule_checks=tuple(exit_checks),
                entry_conditions_met=False,
                exit_conditions_met=exit_met,
                stop_loss_price=eval_input.open_stop_price,
                sizing_inputs=None,
                confidence_score=None,
                explanation=self.format_explanation(action, exit_checks, ()),
                data_issues=(),
                is_duplicate=False,
                metadata=meta,
            )

        entry_met, entry_checks = self.evaluate_entry(causal_bars, indicators, eval_input)
        stop_price, target_price, stop_notes = self.compute_stop_loss(
            causal_bars, indicators, eval_input
        )
        sizing = (
            self.build_sizing_inputs(
                entry_price=last_bar.close,
                stop_price=stop_price,
                target_price=target_price,
                notes=stop_notes,
            )
            if entry_met
            else None
        )
        if entry_met and sizing is None:
            # Fail closed if valid protective stop-loss cannot be placed strictly below entry
            entry_met = False
            entry_checks.append(
                RuleCheck(
                    code="valid_protective_stop",
                    description="Stop-loss must be valid and strictly below entry price",
                    passed=False,
                    observed=str(stop_price),
                    threshold=f"< {last_bar.close}",
                    category="data_validation",
                    status="FAIL",
                )
            )

        action = SignalAction.BUY if entry_met else SignalAction.NO_SIGNAL
        core_checks = [c for c in entry_checks if c.category == "core_rule"]
        score_den = len(core_checks) if core_checks else len(entry_checks)
        score_num = sum(1 for c in (core_checks or entry_checks) if c.passed)
        confidence = (
            (Decimal(score_num) / Decimal(score_den)).quantize(Decimal("0.0001"))
            if score_den > 0
            else None
        )

        return StrategySignalResult(
            strategy_code=meta.code,
            symbol=symbol,
            exchange=exchange,
            timeframe=timeframe,
            bar_time=bar_time,
            signal_id=signal_id,
            action=action,
            indicators=indicators,
            rule_checks=tuple(entry_checks),
            entry_conditions_met=entry_met,
            exit_conditions_met=False,
            stop_loss_price=sizing.stop_loss_price if sizing else stop_price,
            sizing_inputs=sizing,
            confidence_score=confidence,
            explanation=self.format_explanation(action, entry_checks, ()),
            data_issues=(),
            is_duplicate=False,
            metadata=meta,
        )

    def evaluate_series(
        self,
        bars: Sequence[Bar],
        *,
        benchmark_bars: Sequence[Bar] | None = None,
        universe_rs_by_bar_time: dict[str, Decimal] | None = None,
        fundamentals: FundamentalSnapshot | None = None,
        fundamentals_by_bar_time: dict[str, FundamentalSnapshot] | None = None,
        track_positions: bool = True,
        start_index: int | None = None,
    ) -> list[StrategySignalResult]:
        """Run strict chronological bar-by-bar causal evaluation (no look-ahead)."""
        if not bars:
            return [self.evaluate(StrategyEvaluationInput(bars=bars))]

        first_idx = max(0, (self.metadata.required_bars - 1) if start_index is None else start_index)
        if first_idx >= len(bars):
            return [self.evaluate(StrategyEvaluationInput(bars=bars, eval_index=len(bars) - 1))]

        results: list[StrategySignalResult] = []
        seen_ids: set[str] = set()
        open_pos = False
        entry_px: Decimal | None = None
        stop_px: Decimal | None = None

        for idx in range(first_idx, len(bars)):
            bar = bars[idx]
            rs_rank = (
                universe_rs_by_bar_time.get(bar.bar_time)
                if universe_rs_by_bar_time
                else None
            )
            bar_fund = (
                fundamentals_by_bar_time.get(bar.bar_time, fundamentals)
                if fundamentals_by_bar_time
                else fundamentals
            )
            res = self.evaluate(
                StrategyEvaluationInput(
                    bars=bars,
                    eval_index=idx,
                    benchmark_bars=benchmark_bars,
                    universe_rs_rank=rs_rank,
                    fundamentals=bar_fund,
                    has_open_position=open_pos,
                    open_entry_price=entry_px,
                    open_stop_price=stop_px,
                    seen_signal_ids=frozenset(seen_ids),
                )
            )
            results.append(res)
            if res.action in (SignalAction.BUY, SignalAction.SELL) and res.signal_id:
                seen_ids.add(res.signal_id)
            if track_positions:
                if res.action == SignalAction.BUY and not open_pos:
                    open_pos = True
                    entry_px = bar.close
                    stop_px = res.stop_loss_price
                elif res.action == SignalAction.SELL and open_pos:
                    open_pos = False
                    entry_px = None
                    stop_px = None
        return results
