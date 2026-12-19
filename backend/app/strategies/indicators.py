"""Indicator math on decimals. Windows use only the bars passed in (zero look-ahead)."""

from collections.abc import Sequence
from decimal import Decimal

from app.core.money import to_decimal
from app.market_data.bars import Bar


def _as_decimal_series(values: Sequence[Decimal], *, name: str = "value") -> list[Decimal]:
    return [to_decimal(v, name=name) for v in values]


def simple_moving_average(values: Sequence[Decimal], period: int) -> Decimal | None:
    """Compute exact Decimal simple moving average over the trailing `period` items."""
    if period <= 0 or len(values) < period:
        return None
    window = _as_decimal_series(values[-period:], name="sma_value")
    return sum(window, Decimal("0")) / Decimal(period)


def simple_moving_average_series(
    values: Sequence[Decimal], period: int
) -> list[Decimal | None]:
    """Compute an O(N) sequence of trailing SMAs aligned one-to-one with `values`."""
    if period <= 0:
        return [None for _ in values]
    cleaned = _as_decimal_series(values, name="sma_value")
    out: list[Decimal | None] = [None] * len(cleaned)
    if len(cleaned) < period:
        return out

    running_sum = sum(cleaned[:period], Decimal("0"))
    divisor = Decimal(period)
    out[period - 1] = running_sum / divisor
    for idx in range(period, len(cleaned)):
        running_sum = running_sum + cleaned[idx] - cleaned[idx - period]
        out[idx] = running_sum / divisor
    return out


def exponential_moving_average(
    values: Sequence[Decimal], period: int
) -> Decimal | None:
    """Compute exact Decimal EMA seeded with the initial `period` SMA."""
    if period <= 0 or len(values) < period:
        return None
    cleaned = _as_decimal_series(values, name="ema_value")
    alpha = Decimal("2") / Decimal(period + 1)
    one_minus_alpha = Decimal("1") - alpha
    ema = sum(cleaned[:period], Decimal("0")) / Decimal(period)
    for item in cleaned[period:]:
        ema = (item * alpha) + (ema * one_minus_alpha)
    return ema


def rolling_high(values: Sequence[Decimal], period: int) -> Decimal | None:
    """Return the maximum finite Decimal in the trailing `period` items."""
    if period <= 0 or len(values) < period:
        return None
    return max(_as_decimal_series(values[-period:], name="high_value"))


def rolling_low(values: Sequence[Decimal], period: int) -> Decimal | None:
    """Return the minimum finite Decimal in the trailing `period` items."""
    if period <= 0 or len(values) < period:
        return None
    return min(_as_decimal_series(values[-period:], name="low_value"))


def percentage_return(start: Decimal, end: Decimal) -> Decimal | None:
    """Return `(end - start) / start` if `start > 0`, else `None`."""
    s = to_decimal(start, name="start_price")
    e = to_decimal(end, name="end_price")
    if s <= Decimal("0"):
        return None
    return (e - s) / s


def weighted_relative_strength_return(closes: Sequence[Decimal]) -> Decimal | None:
    """Compute IBD-style 4-quarter weighted performance return across trailing 252 bars.

    Weights: 40% trailing 63 bars (~3M) + 20% 126 bars (~6M) + 20% 189 bars (~9M)
    + 20% 252 bars (~12M). Returns None if fewer than 252 bars exist so long-horizon
    RS is never silently approximated from shorter windows.
    """
    if len(closes) < 252:
        return None
    cleaned = _as_decimal_series(closes[-252:], name="rs_close")
    end_close = cleaned[-1]
    horizons: tuple[tuple[int, Decimal], ...] = (
        (63, Decimal("0.4")),
        (126, Decimal("0.2")),
        (189, Decimal("0.2")),
        (252, Decimal("0.2")),
    )
    weighted = Decimal("0")
    for lookback, weight in horizons:
        start_close = cleaned[-lookback]
        ret = percentage_return(start_close, end_close)
        if ret is None:
            return None
        weighted += ret * weight
    return weighted


def compute_rs_percentile(
    target_return: Decimal, peer_returns: Sequence[Decimal]
) -> Decimal:
    """Rank `target_return` against `peer_returns` into an integer-scale percentile in [0, 99]."""
    target = to_decimal(target_return, name="target_return")
    cleaned_peers = _as_decimal_series(peer_returns, name="peer_return")
    if not cleaned_peers:
        raise ValueError("peer_returns must contain at least one finite return")
    beats_or_ties = sum(1 for r in cleaned_peers if r <= target)
    percentile = (Decimal(beats_or_ties) / Decimal(len(cleaned_peers))) * Decimal("99")
    return percentile.quantize(Decimal("0.01"))


def average_percentage_range(bars: Sequence[Bar], window: int) -> Decimal | None:
    """Compute average `(high - low) / close` percentage range over the trailing `window` bars."""
    if window <= 0 or len(bars) < window:
        return None
    total = Decimal("0")
    for bar in bars[-window:]:
        close_d = to_decimal(bar.close, name="close")
        if close_d <= Decimal("0"):
            return None
        high_d = to_decimal(bar.high, name="high")
        low_d = to_decimal(bar.low, name="low")
        total += (high_d - low_d) / close_d
    return total / Decimal(window)


def highest_high_prior(bars: Sequence[Bar], lookback: int) -> Decimal | None:
    """Return the highest `bar.high` across the `lookback` bars strictly before `bars[-1]`."""
    if lookback <= 0 or len(bars) < lookback + 1:
        return None
    prior_slice = bars[-(lookback + 1) : -1]
    return max(to_decimal(bar.high, name="high") for bar in prior_slice)


def lowest_low_prior(bars: Sequence[Bar], lookback: int) -> Decimal | None:
    """Return the lowest `bar.low` across the `lookback` bars strictly before `bars[-1]`."""
    if lookback <= 0 or len(bars) < lookback + 1:
        return None
    prior_slice = bars[-(lookback + 1) : -1]
    return min(to_decimal(bar.low, name="low") for bar in prior_slice)


def mansfield_relative_strength(
    asset_bars: Sequence[Bar],
    benchmark_bars: Sequence[Bar],
    *,
    period: int = 252,
) -> tuple[Decimal | None, Decimal | None]:
    """Compute Weinstein Mansfield Relative Strength over `period` aligned closes.

    Returns `(mansfield_rs_pct, latest_rs_ratio)` where:
    - `rs_ratio = asset_close / benchmark_close`
    - `mansfield_rs_pct = ((rs_ratio[-1] / SMA(rs_ratio, period)) - 1) * 100`
    Aligns bars by date/UTC instant when possible, falling back to chronological
    alignment only when both series have >= `period` bars and exact timestamp match
    produces >= `period` overlapping bars.
    """
    if period <= 0 or len(asset_bars) < period or len(benchmark_bars) < period:
        return None, None

    from datetime import timezone
    from app.market_data.quality import parse_timestamp

    bench_by_utc = {}
    for b in benchmark_bars:
        dt = parse_timestamp(b.bar_time).astimezone(timezone.utc)
        bench_by_utc[dt] = to_decimal(b.close, name="bench_close")

    ratios: list[Decimal] = []
    for a in asset_bars:
        dt = parse_timestamp(a.bar_time).astimezone(timezone.utc)
        b_close = bench_by_utc.get(dt)
        if b_close is not None and b_close > Decimal("0"):
            a_close = to_decimal(a.close, name="asset_close")
            if a_close > Decimal("0"):
                ratios.append(a_close / b_close)

    if len(ratios) < period:
        # Fallback to trailing date-day match if timestamps share IST/UTC day with different hh:mm
        bench_by_day = {}
        for b in benchmark_bars:
            day = parse_timestamp(b.bar_time).date()
            bench_by_day[day] = to_decimal(b.close, name="bench_close")
        ratios = []
        for a in asset_bars:
            day = parse_timestamp(a.bar_time).date()
            b_close = bench_by_day.get(day)
            if b_close is not None and b_close > Decimal("0"):
                a_close = to_decimal(a.close, name="asset_close")
                if a_close > Decimal("0"):
                    ratios.append(a_close / b_close)

    if len(ratios) < period:
        return None, None

    window = ratios[-period:]
    ma = sum(window, Decimal("0")) / Decimal(period)
    if ma <= Decimal("0"):
        return None, None
    latest_ratio = window[-1]
    mrs = ((latest_ratio / ma) - Decimal("1")) * Decimal("100")
    return mrs.quantize(Decimal("0.01")), latest_ratio.quantize(Decimal("0.0001"))


def rsi_wilder(values: Sequence[Decimal], period: int = 14) -> Decimal | None:
    """Compute causal Wilder Relative Strength Index in [0, 100] over exact Decimals."""
    if period <= 0 or len(values) < period + 1:
        return None
    cleaned = _as_decimal_series(values, name="rsi_close")
    gains: list[Decimal] = []
    losses: list[Decimal] = []
    for idx in range(1, period + 1):
        diff = cleaned[idx] - cleaned[idx - 1]
        gains.append(diff if diff > Decimal("0") else Decimal("0"))
        losses.append(-diff if diff < Decimal("0") else Decimal("0"))

    period_d = Decimal(period)
    avg_gain = sum(gains, Decimal("0")) / period_d
    avg_loss = sum(losses, Decimal("0")) / period_d
    one_minus_alpha = Decimal(period - 1)

    for idx in range(period + 1, len(cleaned)):
        diff = cleaned[idx] - cleaned[idx - 1]
        gain = diff if diff > Decimal("0") else Decimal("0")
        loss = -diff if diff < Decimal("0") else Decimal("0")
        avg_gain = ((avg_gain * one_minus_alpha) + gain) / period_d
        avg_loss = ((avg_loss * one_minus_alpha) + loss) / period_d

    if avg_loss == Decimal("0"):
        return Decimal("100.00") if avg_gain > Decimal("0") else Decimal("50.00")
    rs = avg_gain / avg_loss
    rsi = Decimal("100") - (Decimal("100") / (Decimal("1") + rs))
    return rsi.quantize(Decimal("0.01"))


def atr_decimal(bars: Sequence[Bar], period: int = 14) -> Decimal | None:
    """Compute Average True Range over the trailing `period` bars cleanly without floats."""
    if period <= 0 or len(bars) < period + 1:
        return None
    window = bars[-(period + 1) :]
    true_ranges: list[Decimal] = []
    for idx in range(1, len(window)):
        high_d = to_decimal(window[idx].high, name="atr_high")
        low_d = to_decimal(window[idx].low, name="atr_low")
        prev_close_d = to_decimal(window[idx - 1].close, name="atr_prev_close")
        tr = max(
            high_d - low_d,
            abs(high_d - prev_close_d),
            abs(low_d - prev_close_d),
        )
        true_ranges.append(tr)
    return (sum(true_ranges, Decimal("0")) / Decimal(period)).quantize(Decimal("0.0001"))


def bollinger_zscore(values: Sequence[Decimal], period: int = 20) -> Decimal | None:
    """Compute causal population Z-score `(close - SMA) / std` over trailing `period` closes."""
    if period <= 1 or len(values) < period:
        return None
    window = _as_decimal_series(values[-period:], name="bb_close")
    mean = sum(window, Decimal("0")) / Decimal(period)
    variance = sum(((x - mean) ** 2 for x in window), Decimal("0")) / Decimal(period)
    if variance <= Decimal("0"):
        return None
    std = variance.sqrt()
    if std <= Decimal("0"):
        return None
    z = (window[-1] - mean) / std
    return z.quantize(Decimal("0.0001"))


def relative_volume(bars: Sequence[Bar], period: int = 20) -> Decimal | None:
    """Compute `current_volume / avg(prior period volumes)` without including current volume in base."""
    if period <= 0 or len(bars) < period + 1:
        return None
    prior_vols = [Decimal(b.volume) for b in bars[-(period + 1) : -1]]
    avg_vol = sum(prior_vols, Decimal("0")) / Decimal(period)
    if avg_vol <= Decimal("0"):
        return None
    return (Decimal(bars[-1].volume) / avg_vol).quantize(Decimal("0.0001"))
