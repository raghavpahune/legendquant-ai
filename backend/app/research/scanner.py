"""Multi-stock NSE/BSE research scanner with transparent scoring and zero synthetic substitution."""

from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.money import money, price, to_decimal
from app.market_data.bars import Bar
from app.market_data.calendar import (
    CalendarMode,
    ExchangeCalendarPort,
    INDIAN_EQUITY_EXCHANGES,
    MARKET_TZ,
    SyntheticSampleCalendarAdapter,
    normalize_exchange_code,
)
from app.market_data.corporate_actions import (
    AdjustmentMode,
    SUPPORTED_ADJUSTMENT_MODES,
    adjust_bars_for_corporate_actions,
    to_corporate_action_inputs,
)
from app.market_data.quality import parse_timestamp
from app.models.tables import Instrument
from app.strategies.indicators import (
    atr_decimal,
    compute_rs_percentile,
    highest_high_prior,
    percentage_return,
    relative_volume,
    rolling_high,
    rolling_low,
    rsi_wilder,
    simple_moving_average,
    weighted_relative_strength_return,
)


@dataclass(frozen=True)
class MultiStockScanFilters:
    timeframe: str = "1d"
    exchanges: tuple[str, ...] = ()
    sectors: tuple[str, ...] = ()
    provenance_mode: str = "real_only"  # real_only | all | historical_import | broker_feed | synthetic_sample
    include_sample: bool = False
    min_price: Decimal | None = None
    max_price: Decimal | None = None
    min_volume: int | None = None
    min_market_cap: Decimal | None = None
    max_market_cap: Decimal | None = None
    min_rsi: Decimal | None = None
    max_rsi: Decimal | None = None
    trend_condition: str = "any"  # any | uptrend | downtrend | consolidating | stage2
    setup_type: str = "any"  # any | breakout | pullback
    min_score: int = 0
    sort_by: str = "score"  # score | rs_return | relative_volume | change_pct | close
    adjustment_mode: AdjustmentMode = "split_bonus"


@dataclass(frozen=True)
class ScoreComponent:
    factor: str
    points: int
    max_points: int
    status: str  # PASS | FAIL | UNAVAILABLE_DATA
    detail: str


@dataclass(frozen=True)
class MultiStockScanResultItem:
    rank: int
    instrument_id: str
    symbol: str
    exchange: str
    name: str
    sector: str | None
    isin: str | None
    market_cap: Decimal | None
    provenance: str
    is_sample: bool
    timeframe: str
    bar_count: int
    earliest_bar_date: str | None
    latest_bar_date: str | None
    latest_close: Decimal | None
    change_pct: Decimal | None
    latest_volume: int | None
    avg_volume_20: Decimal | None
    relative_volume: Decimal | None
    sma_20: Decimal | None
    sma_50: Decimal | None
    sma_150: Decimal | None
    sma_200: Decimal | None
    rsi_14: Decimal | None
    atr_14: Decimal | None
    roc_63: Decimal | None
    pct_above_52w_low: Decimal | None
    pct_from_52w_high: Decimal | None
    weighted_rs_return: Decimal | None
    universe_rs_rank: Decimal | None
    benchmark_excess_return: Decimal | None
    trend_state: str
    breakout_detected: bool
    pullback_detected: bool
    score: int
    max_available_score: int
    score_reasons: list[ScoreComponent]
    data_issues: list[str]
    adjustment_mode: str = "split_bonus"
    adjusted_action_count: int = 0


@dataclass(frozen=True)
class MultiStockScanSummary:
    scanned_instruments: int
    matched_instruments: int
    excluded_missing_market_cap: int
    excluded_empty_series: int
    timeframe: str
    benchmark_symbol: str | None
    results: list[MultiStockScanResultItem]
    adjustment_mode: str = "split_bonus"
    warnings: list[str] = field(default_factory=list)
    calendar_version_seq: int | None = None
    calendar_version_tag: str | None = None
    calendar_mode: str = CalendarMode.LEGACY_PRE_0007.value
    is_active_calendar: bool | None = None


def _series_issues_for_instrument(
    session: Session,
    inst: Instrument,
    bars: list[Bar],
    *,
    timeframe: str,
    real_binding,
    sample_binding,
) -> list[str]:
    from app.services.market_data import validate_series_calendar

    exch = normalize_exchange_code(inst.exchange)
    binding = sample_binding if exch == "SAMPLE" else real_binding
    _b, issues, _missing = validate_series_calendar(
        session,
        bars,
        exchange=exch,
        timeframe=timeframe,
        calendar_binding=binding,
        check_missing_sessions=(timeframe == "1d"),
    )
    return issues


def _date_str(bar_time: str) -> str:
    return parse_timestamp(bar_time).astimezone(MARKET_TZ).date().isoformat()


def _detect_trend_state(
    *,
    bar_count: int,
    close: Decimal | None,
    sma_20: Decimal | None,
    sma_50: Decimal | None,
    sma_150: Decimal | None,
    sma_200: Decimal | None,
    rsi_14: Decimal | None,
) -> str:
    if close is None or bar_count < 50 or sma_50 is None:
        return "Insufficient History"
    if (
        sma_150 is not None
        and sma_200 is not None
        and close > sma_50 > sma_150 > sma_200
    ):
        return "Stage 2 Uptrend"
    if sma_200 is not None and close > sma_200 and (
        (rsi_14 is not None and rsi_14 <= Decimal("45")) or (sma_20 is not None and close < sma_20)
    ):
        return "Pullback in Uptrend"
    if close > sma_50 and (sma_200 is None or close > sma_200):
        return "Uptrend"
    if close < sma_50 and (sma_200 is None or close < sma_200):
        return "Downtrend"
    return "Consolidating"


def scan_market_universe(
    session: Session,
    *,
    filters: MultiStockScanFilters | None = None,
    benchmark_instrument_id: str | None = None,
    calendar_version_seq: int | None = None,
    calendar_port: ExchangeCalendarPort | None = None,
) -> MultiStockScanSummary:
    """Scan persisted instruments with transparent indicator calculation, filtering, and ranking.

    Missing history or missing market-cap fields stay `None` (`UNAVAILABLE_DATA`) and are
    never fabricated. Synthetic sample securities remain separated unless explicitly requested.
    Real NSE/BSE instruments validate against one pinned verified calendar version and fail
    closed when coverage is unverified, partial, or out of horizon.
    """
    flt = filters or MultiStockScanFilters()
    if flt.adjustment_mode not in SUPPORTED_ADJUSTMENT_MODES:
        raise ValueError(f"Unsupported adjustment_mode: {flt.adjustment_mode!r}")

    from app.services.calendar_registry import (
        PinnedExchangeCalendar,
        resolve_calendar_active_metadata,
        resolve_exchange_calendar,
        resolve_pinned_real_calendar,
        validate_requested_calendar_version_seq,
    )
    from app.services.market_data import list_corporate_actions, resolve_candles_as_bars

    exch_filter = {e.strip().upper() for e in flt.exchanges if e.strip()}
    sector_filter = {s.strip().lower() for s in flt.sectors if s.strip()}
    is_sample_only_scope = (
        exch_filter == {"SAMPLE"}
        or flt.provenance_mode == "synthetic_sample"
    )
    if calendar_version_seq is not None and calendar_port is None:
        validate_requested_calendar_version_seq(session, calendar_version_seq)

    pinned_real: PinnedExchangeCalendar | None = None
    sample_binding: PinnedExchangeCalendar | None = None
    real_evaluated = False
    sample_evaluated = False

    def _binding_for(exch_name: str, *, mark_evaluated: bool = True) -> PinnedExchangeCalendar:
        nonlocal pinned_real, sample_binding, real_evaluated, sample_evaluated
        clean = normalize_exchange_code(exch_name)
        if clean == "SAMPLE":
            if mark_evaluated:
                sample_evaluated = True
            if sample_binding is None:
                is_sample_only = (
                    exch_filter == {"SAMPLE"}
                    or flt.provenance_mode == "synthetic_sample"
                )
                sample_binding = resolve_exchange_calendar(
                    session,
                    exchange="SAMPLE",
                    calendar_version_seq=calendar_version_seq if is_sample_only else None,
                    calendar_port=(
                        calendar_port
                        if isinstance(calendar_port, SyntheticSampleCalendarAdapter)
                        else None
                    ),
                )
            return sample_binding
        if mark_evaluated:
            real_evaluated = True
        if pinned_real is None:
            pinned_real = resolve_pinned_real_calendar(
                session,
                calendar_version_seq=calendar_version_seq,
                calendar_port=calendar_port,
            )
        return pinned_real

    if calendar_version_seq is not None and is_sample_only_scope:
        _binding_for("SAMPLE", mark_evaluated=False)
    elif calendar_version_seq is not None and not is_sample_only_scope:
        _binding_for("NSE", mark_evaluated=False)
    elif exch_filter & INDIAN_EQUITY_EXCHANGES:
        _binding_for("NSE", mark_evaluated=False)

    scan_warnings: list[str] = []
    bench_bars: list[Bar] = []
    bench_symbol: str | None = None
    bench_rs_ret: Decimal | None = None
    if benchmark_instrument_id is not None:
        bench = session.get(Instrument, benchmark_instrument_id)
        if bench is None:
            raise LookupError(f"Benchmark instrument not found: {benchmark_instrument_id}")
        bench_symbol = f"{bench.symbol}@{bench.exchange}"
        resolved_bench = resolve_candles_as_bars(session, instrument=bench, timeframe=flt.timeframe)
        for w in resolved_bench.warnings:
            msg = f"{bench_symbol}: {w}"
            if msg not in scan_warnings:
                scan_warnings.append(msg)
        if resolved_bench.bars:
            bench_cal = _binding_for(bench.exchange)
            bench_issues = _series_issues_for_instrument(
                session,
                bench,
                resolved_bench.bars,
                timeframe=flt.timeframe,
                real_binding=bench_cal if bench.exchange != "SAMPLE" else None,
                sample_binding=bench_cal if bench.exchange == "SAMPLE" else None,
            )
            if bench_issues:
                for w in bench_issues:
                    msg = f"{bench_symbol}: {w}"
                    if msg not in scan_warnings:
                        scan_warnings.append(msg)
            bench_cas = to_corporate_action_inputs(
                list_corporate_actions(session, instrument_id=bench.id)
            )
            bench_adj = adjust_bars_for_corporate_actions(
                resolved_bench.bars,
                bench_cas,
                mode=flt.adjustment_mode,
            )
            bench_bars = bench_adj.adjusted_bars
            for w in bench_adj.warnings:
                msg = f"{bench_symbol}: {w}"
                if msg not in scan_warnings:
                    scan_warnings.append(msg)
            bench_rs_ret = weighted_relative_strength_return([b.close for b in bench_bars])

    instruments = list(
        session.scalars(
            select(Instrument).order_by(Instrument.is_sample.asc(), Instrument.symbol.asc())
        ).all()
    )

    candidate_bars: list[tuple[Instrument, list[Bar], list[str], int]] = []
    excluded_empty = 0
    for inst in instruments:
        if exch_filter and inst.exchange.upper() not in exch_filter:
            continue
        if sector_filter and (inst.sector or "").strip().lower() not in sector_filter:
            continue

        if flt.provenance_mode == "real_only" and not flt.include_sample:
            if inst.is_sample == 1:
                continue
        elif flt.provenance_mode in {"historical_import", "broker_feed", "synthetic_sample"}:
            if inst.provenance != flt.provenance_mode:
                continue
        elif not flt.include_sample and inst.is_sample == 1:
            continue

        resolved = resolve_candles_as_bars(session, instrument=inst, timeframe=flt.timeframe)
        if not resolved.bars:
            excluded_empty += 1
            continue
        inst_cal = _binding_for(inst.exchange)
        raw_issues = _series_issues_for_instrument(
            session,
            inst,
            resolved.bars,
            timeframe=flt.timeframe,
            real_binding=inst_cal if inst.exchange != "SAMPLE" else None,
            sample_binding=inst_cal if inst.exchange == "SAMPLE" else None,
        )
        inst_cas = to_corporate_action_inputs(list_corporate_actions(session, instrument_id=inst.id))
        adj_res = adjust_bars_for_corporate_actions(
            resolved.bars,
            inst_cas,
            mode=flt.adjustment_mode,
        )
        all_issues = raw_issues + resolved.warnings + adj_res.warnings
        for w in resolved.warnings + adj_res.warnings:
            msg = f"{inst.symbol}@{inst.exchange}: {w}"
            if msg not in scan_warnings:
                scan_warnings.append(msg)
        candidate_bars.append(
            (inst, adj_res.adjusted_bars, all_issues, len(adj_res.applied_actions))
        )

    # First pass computes peer 252-bar RS returns ONLY for eligible >=252-bar instruments
    peer_rs_by_id: dict[str, Decimal] = {}
    for inst, bars, _issues, _ca_count in candidate_bars:
        if len(bars) >= 252:
            rs_val = weighted_relative_strength_return([b.close for b in bars])
            if rs_val is not None:
                peer_rs_by_id[inst.id] = rs_val
    peer_returns_list = list(peer_rs_by_id.values())

    scored_items: list[MultiStockScanResultItem] = []
    excluded_mcap = 0

    for inst, bars, issues, adj_action_count in candidate_bars:
        closes = [b.close for b in bars]
        latest = bars[-1]
        latest_close = latest.close
        latest_vol = latest.volume

        # Numeric range filters (market cap never fabricated!)
        if flt.min_price is not None and latest_close < flt.min_price:
            continue
        if flt.max_price is not None and latest_close > flt.max_price:
            continue
        if flt.min_volume is not None and latest_vol < flt.min_volume:
            continue

        inst_mcap = money(inst.market_cap) if inst.market_cap is not None else None
        if flt.min_market_cap is not None or flt.max_market_cap is not None:
            if inst_mcap is None:
                excluded_mcap += 1
                continue
            if flt.min_market_cap is not None and inst_mcap < flt.min_market_cap:
                continue
            if flt.max_market_cap is not None and inst_mcap > flt.max_market_cap:
                continue

        sma_20 = simple_moving_average(closes, 20)
        sma_50 = simple_moving_average(closes, 50)
        sma_150 = simple_moving_average(closes, 150)
        sma_200 = simple_moving_average(closes, 200)
        rsi_14 = rsi_wilder(closes, 14)
        atr_14 = atr_decimal(bars, 14)
        rel_vol = relative_volume(bars, 20)

        avg_vol_20 = None
        if len(bars) >= 20:
            avg_v = simple_moving_average([Decimal(b.volume) for b in bars[-20:]], 20)
            if avg_v is not None:
                avg_vol_20 = avg_v.quantize(Decimal("0.01"))

        change_pct = None
        if len(closes) >= 2:
            ret_1d = percentage_return(closes[-2], closes[-1])
            if ret_1d is not None:
                change_pct = (ret_1d * Decimal("100")).quantize(Decimal("0.01"))

        roc_63 = None
        if len(closes) >= 64:
            r63 = percentage_return(closes[-64], closes[-1])
            if r63 is not None:
                roc_63 = (r63 * Decimal("100")).quantize(Decimal("0.01"))

        high_52w = rolling_high(closes, 252)
        low_52w = rolling_low(closes, 252)
        pct_above_low = None
        pct_from_high = None
        if low_52w is not None and low_52w > Decimal("0"):
            pct_above_low = (((latest_close - low_52w) / low_52w) * Decimal("100")).quantize(
                Decimal("0.01")
            )
        if high_52w is not None and high_52w > Decimal("0"):
            pct_from_high = (((high_52w - latest_close) / high_52w) * Decimal("100")).quantize(
                Decimal("0.01")
            )

        weighted_rs = peer_rs_by_id.get(inst.id)
        universe_rs_rank = (
            compute_rs_percentile(weighted_rs, peer_returns_list)
            if weighted_rs is not None and len(peer_returns_list) >= 2
            else None
        )
        bench_excess = (
            ((weighted_rs - bench_rs_ret) * Decimal("100")).quantize(Decimal("0.01"))
            if weighted_rs is not None and bench_rs_ret is not None
            else None
        )

        # RSI filters (fail closed if user requested RSI filter and insufficient history)
        if flt.min_rsi is not None:
            if rsi_14 is None or rsi_14 < flt.min_rsi:
                continue
        if flt.max_rsi is not None:
            if rsi_14 is None or rsi_14 > flt.max_rsi:
                continue

        trend_state = _detect_trend_state(
            bar_count=len(bars),
            close=latest_close,
            sma_20=price(sma_20) if sma_20 is not None else None,
            sma_50=price(sma_50) if sma_50 is not None else None,
            sma_150=price(sma_150) if sma_150 is not None else None,
            sma_200=price(sma_200) if sma_200 is not None else None,
            rsi_14=rsi_14,
        )

        prior_20_high = highest_high_prior(bars, 20)
        breakout_detected = bool(
            prior_20_high is not None
            and latest_close > prior_20_high
            and (rel_vol is None or rel_vol >= Decimal("1.30"))
        )
        pullback_detected = bool(
            len(bars) >= 50
            and (sma_200 is None or latest_close > sma_200)
            and (
                (rsi_14 is not None and rsi_14 <= Decimal("45"))
                or (sma_20 is not None and latest_close < sma_20)
            )
        )

        if flt.trend_condition == "uptrend" and trend_state not in {"Stage 2 Uptrend", "Uptrend"}:
            continue
        if flt.trend_condition == "stage2" and trend_state != "Stage 2 Uptrend":
            continue
        if flt.trend_condition == "downtrend" and trend_state != "Downtrend":
            continue
        if flt.trend_condition == "consolidating" and trend_state != "Consolidating":
            continue
        if flt.setup_type == "breakout" and not breakout_detected:
            continue
        if flt.setup_type == "pullback" and not pullback_detected:
            continue

        # Transparent deterministic scoring breakdown
        reasons: list[ScoreComponent] = []
        score = 0
        max_avail = 0

        # 1. Trend Alignment (25 pts)
        if sma_50 is not None and sma_200 is not None:
            max_avail += 25
            if latest_close > sma_50 > sma_200:
                score += 25
                reasons.append(
                    ScoreComponent("Trend Alignment", 25, 25, "PASS", f"Close ({latest_close}) > SMA50 > SMA200")
                )
            elif latest_close > sma_50:
                score += 12
                reasons.append(
                    ScoreComponent("Trend Alignment", 12, 25, "PASS", f"Close above SMA50 ({price(sma_50)}), partial alignment")
                )
            else:
                reasons.append(
                    ScoreComponent("Trend Alignment", 0, 25, "FAIL", f"Close ({latest_close}) below trend MAs")
                )
        else:
            reasons.append(
                ScoreComponent("Trend Alignment", 0, 25, "UNAVAILABLE_DATA", f"Need >=200 bars (got {len(bars)})")
            )

        # 2. Intermediate Momentum ROC(63) (20 pts)
        if roc_63 is not None:
            max_avail += 20
            if roc_63 >= Decimal("10"):
                score += 20
                reasons.append(ScoreComponent("63-Bar Momentum", 20, 20, "PASS", f"63d ROC = +{roc_63}%"))
            elif roc_63 > Decimal("0"):
                score += 10
                reasons.append(ScoreComponent("63-Bar Momentum", 10, 20, "PASS", f"63d ROC = +{roc_63}%"))
            else:
                reasons.append(ScoreComponent("63-Bar Momentum", 0, 20, "FAIL", f"63d ROC = {roc_63}% (negative)"))
        else:
            reasons.append(
                ScoreComponent("63-Bar Momentum", 0, 20, "UNAVAILABLE_DATA", f"Need >=64 bars (got {len(bars)})")
            )

        # 3. RSI(14) Constructive Zone (15 pts)
        if rsi_14 is not None:
            max_avail += 15
            if Decimal("50") <= rsi_14 <= Decimal("75"):
                score += 15
                reasons.append(ScoreComponent("RSI(14) Regime", 15, 15, "PASS", f"RSI(14)={rsi_14} in constructive trend band [50, 75]"))
            elif Decimal("35") <= rsi_14 < Decimal("50"):
                score += 8
                reasons.append(ScoreComponent("RSI(14) Regime", 8, 15, "PASS", f"RSI(14)={rsi_14} (pullback zone)"))
            else:
                reasons.append(ScoreComponent("RSI(14) Regime", 0, 15, "FAIL", f"RSI(14)={rsi_14} outside constructive band"))
        else:
            reasons.append(ScoreComponent("RSI(14) Regime", 0, 15, "UNAVAILABLE_DATA", "Need >=15 bars for RSI(14)"))

        # 4. Breakout / Setup Strength (20 pts)
        if prior_20_high is not None:
            max_avail += 20
            if breakout_detected:
                score += 20
                reasons.append(
                    ScoreComponent("Breakout Setup", 20, 20, "PASS", f"Close {latest_close} broke above 20d pivot {prior_20_high}")
                )
            elif pullback_detected:
                score += 12
                reasons.append(
                    ScoreComponent("Pullback Setup", 12, 20, "PASS", "Controlled pullback within primary uptrend")
                )
            else:
                reasons.append(
                    ScoreComponent("Breakout Setup", 0, 20, "FAIL", f"Below 20d pivot high {prior_20_high}")
                )
        else:
            reasons.append(ScoreComponent("Breakout Setup", 0, 20, "UNAVAILABLE_DATA", "Need >=21 bars for 20d pivot"))

        # 5. Relative Volume (10 pts)
        if rel_vol is not None:
            max_avail += 10
            if rel_vol >= Decimal("1.50"):
                score += 10
                reasons.append(ScoreComponent("Volume Surge", 10, 10, "PASS", f"RelVol={rel_vol}x >= 1.5x"))
            elif rel_vol >= Decimal("1.10"):
                score += 5
                reasons.append(ScoreComponent("Volume Surge", 5, 10, "PASS", f"RelVol={rel_vol}x above 20d baseline"))
            else:
                reasons.append(ScoreComponent("Volume Surge", 0, 10, "FAIL", f"RelVol={rel_vol}x below expansion"))
        else:
            reasons.append(ScoreComponent("Volume Surge", 0, 10, "UNAVAILABLE_DATA", "Need >=21 bars for volume baseline"))

        # 6. Relative Strength vs Peers / Benchmark (10 pts)
        if universe_rs_rank is not None or bench_excess is not None:
            max_avail += 10
            if (universe_rs_rank is not None and universe_rs_rank >= Decimal("70")) or (
                bench_excess is not None and bench_excess > Decimal("0")
            ):
                score += 10
                reasons.append(
                    ScoreComponent(
                        "Relative Strength",
                        10,
                        10,
                        "PASS",
                        f"RS rank={universe_rs_rank if universe_rs_rank is not None else 'N/A'}, "
                        f"bench excess={bench_excess if bench_excess is not None else 'N/A'}%",
                    )
                )
            else:
                reasons.append(
                    ScoreComponent(
                        "Relative Strength",
                        0,
                        10,
                        "FAIL",
                        f"RS rank={universe_rs_rank if universe_rs_rank is not None else 'N/A'}, "
                        f"bench excess={bench_excess if bench_excess is not None else 'N/A'}%",
                    )
                )
        else:
            reasons.append(
                ScoreComponent(
                    "Relative Strength",
                    0,
                    10,
                    "UNAVAILABLE_DATA",
                    "Requires >=252 bars plus >=2 peer series or benchmark",
                )
            )

        if score < flt.min_score:
            continue

        scored_items.append(
            MultiStockScanResultItem(
                rank=0,
                instrument_id=inst.id,
                symbol=inst.symbol,
                exchange=inst.exchange,
                name=inst.name,
                sector=inst.sector,
                isin=inst.isin,
                market_cap=inst_mcap,
                provenance=inst.provenance,
                is_sample=bool(inst.is_sample),
                timeframe=flt.timeframe,
                bar_count=len(bars),
                earliest_bar_date=_date_str(bars[0].bar_time),
                latest_bar_date=_date_str(latest.bar_time),
                latest_close=price(latest_close),
                change_pct=change_pct,
                latest_volume=latest_vol,
                avg_volume_20=avg_vol_20,
                relative_volume=rel_vol,
                sma_20=price(sma_20) if sma_20 is not None else None,
                sma_50=price(sma_50) if sma_50 is not None else None,
                sma_150=price(sma_150) if sma_150 is not None else None,
                sma_200=price(sma_200) if sma_200 is not None else None,
                rsi_14=rsi_14,
                atr_14=atr_14,
                roc_63=roc_63,
                pct_above_52w_low=pct_above_low,
                pct_from_52w_high=pct_from_high,
                weighted_rs_return=(weighted_rs * Decimal("100")).quantize(Decimal("0.01"))
                if weighted_rs is not None
                else None,
                universe_rs_rank=universe_rs_rank,
                benchmark_excess_return=bench_excess,
                trend_state=trend_state,
                breakout_detected=breakout_detected,
                pullback_detected=pullback_detected,
                score=score,
                max_available_score=max_avail,
                score_reasons=reasons,
                data_issues=issues,
                adjustment_mode=flt.adjustment_mode,
                adjusted_action_count=adj_action_count,
            )
        )

    def _sort_key(item: MultiStockScanResultItem) -> tuple:
        if flt.sort_by == "rs_return":
            return (item.weighted_rs_return is not None, item.weighted_rs_return or Decimal("-999999"), item.score)
        if flt.sort_by == "relative_volume":
            return (item.relative_volume is not None, item.relative_volume or Decimal("-999999"), item.score)
        if flt.sort_by == "change_pct":
            return (item.change_pct is not None, item.change_pct or Decimal("-999999"), item.score)
        if flt.sort_by == "close":
            return (item.latest_close is not None, item.latest_close or Decimal("0"), item.score)
        return (item.score, item.max_available_score, item.weighted_rs_return or Decimal("-999999"))

    scored_items.sort(key=_sort_key, reverse=True)
    ranked: list[MultiStockScanResultItem] = []
    for idx, item in enumerate(scored_items, start=1):
        ranked.append(
            MultiStockScanResultItem(
                **{**item.__dict__, "rank": idx}
            )
        )

    if real_evaluated and pinned_real is not None:
        cal_seq = pinned_real.version_seq
        cal_tag = pinned_real.version_tag
        cal_mode = pinned_real.calendar_mode
    elif sample_evaluated and sample_binding is not None:
        cal_seq = None
        cal_tag = None
        cal_mode = CalendarMode.SYNTHETIC_SAMPLE.value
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
    if cand_warn and cand_warn not in scan_warnings:
        scan_warnings.insert(0, cand_warn)

    return MultiStockScanSummary(
        scanned_instruments=len(candidate_bars),
        matched_instruments=len(ranked),
        excluded_missing_market_cap=excluded_mcap,
        excluded_empty_series=excluded_empty,
        timeframe=flt.timeframe,
        benchmark_symbol=bench_symbol,
        results=ranked,
        adjustment_mode=flt.adjustment_mode,
        warnings=scan_warnings,
        calendar_version_seq=cal_seq,
        calendar_version_tag=cal_tag,
        calendar_mode=cal_mode,
        is_active_calendar=is_active_cal,
    )
