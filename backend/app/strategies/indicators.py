"""Indicator math on decimals. Windows use only the bars passed in (zero look-ahead)."""

from collections import deque
from collections.abc import Sequence
from datetime import date, datetime, timezone
from decimal import Decimal
from functools import lru_cache

from app.core.money import to_decimal
from app.market_data.bars import Bar
from app.market_data.calendar import MARKET_TZ, ExchangeCalendarPort, normalize_market_datetime
from app.market_data.quality import parse_timestamp


@lru_cache(maxsize=16384)
def _parse_utc_cached(bar_time: str) -> datetime:
    return parse_timestamp(bar_time).astimezone(timezone.utc)


def _as_decimal_series(values: Sequence[Decimal], *, name: str = "value") -> list[Decimal]:
    out: list[Decimal] = []
    append = out.append
    for v in values:
        if type(v) is Decimal and v.is_finite():
            append(v)
        else:
            append(to_decimal(v, name=name))
    return out


def _fast_dec(v: Decimal, *, name: str = "value") -> Decimal:
    if type(v) is Decimal and v.is_finite():
        return v
    return to_decimal(v, name=name)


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


def rolling_high_series(values: Sequence[Decimal], period: int) -> list[Decimal | None]:
    """Compute causal O(N) sequence of trailing `period`-bar maximums via monotonic deque."""
    cleaned = _as_decimal_series(values, name="high_value")
    n = len(cleaned)
    out: list[Decimal | None] = [None] * n
    if period <= 0 or n < period:
        return out
    dq: deque[int] = deque()
    for i, val in enumerate(cleaned):
        cutoff = i - period
        while dq and dq[0] <= cutoff:
            dq.popleft()
        while dq and cleaned[dq[-1]] <= val:
            dq.pop()
        dq.append(i)
        if i >= period - 1:
            out[i] = cleaned[dq[0]]
    return out


def rolling_low_series(values: Sequence[Decimal], period: int) -> list[Decimal | None]:
    """Compute causal O(N) sequence of trailing `period`-bar minimums via monotonic deque."""
    cleaned = _as_decimal_series(values, name="low_value")
    n = len(cleaned)
    out: list[Decimal | None] = [None] * n
    if period <= 0 or n < period:
        return out
    dq: deque[int] = deque()
    for i, val in enumerate(cleaned):
        cutoff = i - period
        while dq and dq[0] <= cutoff:
            dq.popleft()
        while dq and cleaned[dq[-1]] >= val:
            dq.pop()
        dq.append(i)
        if i >= period - 1:
            out[i] = cleaned[dq[0]]
    return out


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
    n = len(closes)
    if n < 252:
        return None
    end_close = _fast_dec(closes[-1], name="rs_close")
    horizons: tuple[tuple[int, Decimal], ...] = (
        (63, Decimal("0.4")),
        (126, Decimal("0.2")),
        (189, Decimal("0.2")),
        (252, Decimal("0.2")),
    )
    weighted = Decimal("0")
    for lookback, weight in horizons:
        start_close = _fast_dec(closes[n - lookback], name="rs_close")
        if start_close <= Decimal("0"):
            return None
        weighted += ((end_close - start_close) / start_close) * weight
    return weighted


def weighted_relative_strength_return_series(
    closes: Sequence[Decimal],
) -> list[Decimal | None]:
    """Compute causal O(N) sequence of 252-bar IBD-style weighted RS returns."""
    cleaned = _as_decimal_series(closes, name="rs_close")
    n = len(cleaned)
    out: list[Decimal | None] = [None] * n
    if n < 252:
        return out
    w63 = Decimal("0.4")
    w_other = Decimal("0.2")
    zero = Decimal("0")
    for i in range(251, n):
        end_c = cleaned[i]
        c63 = cleaned[i - 62]
        c126 = cleaned[i - 125]
        c189 = cleaned[i - 188]
        c252 = cleaned[i - 251]
        if c63 <= zero or c126 <= zero or c189 <= zero or c252 <= zero:
            out[i] = None
            continue
        out[i] = (
            ((end_c - c63) / c63) * w63
            + ((end_c - c126) / c126) * w_other
            + ((end_c - c189) / c189) * w_other
            + ((end_c - c252) / c252) * w_other
        )
    return out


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
    return min(_fast_dec(bar.low, name="low") for bar in prior_slice)


def highest_high_prior_series(bars: Sequence[Bar], lookback: int) -> list[Decimal | None]:
    """Compute causal O(N) sequence of `highest_high_prior` aligned with `bars`."""
    n = len(bars)
    if lookback <= 0 or n < lookback + 1:
        return [None] * n
    rh = rolling_high_series([_fast_dec(b.high, name="high") for b in bars], lookback)
    out: list[Decimal | None] = [None] * n
    for i in range(lookback, n):
        out[i] = rh[i - 1]
    return out


def lowest_low_prior_series(bars: Sequence[Bar], lookback: int) -> list[Decimal | None]:
    """Compute causal O(N) sequence of `lowest_low_prior` aligned with `bars`."""
    n = len(bars)
    if lookback <= 0 or n < lookback + 1:
        return [None] * n
    rl = rolling_low_series([_fast_dec(b.low, name="low") for b in bars], lookback)
    out: list[Decimal | None] = [None] * n
    for i in range(lookback, n):
        out[i] = rl[i - 1]
    return out


def average_percentage_range_series(bars: Sequence[Bar], window: int) -> list[Decimal | None]:
    """Compute causal O(N) sequence of trailing `window` average `(high - low) / close`."""
    n = len(bars)
    out: list[Decimal | None] = [None] * n
    if window <= 0 or n < window:
        return out
    ranges: list[Decimal | None] = [None] * n
    invalid_flags: list[int] = [0] * n
    zero = Decimal("0")
    for i, bar in enumerate(bars):
        c_d = _fast_dec(bar.close, name="close")
        h_d = _fast_dec(bar.high, name="high")
        l_d = _fast_dec(bar.low, name="low")
        if c_d <= zero:
            ranges[i] = zero
            invalid_flags[i] = 1
        else:
            ranges[i] = (h_d - l_d) / c_d
    running_sum = zero
    invalid_count = 0
    w_dec = Decimal(window)
    for i in range(n):
        r_i = ranges[i]
        assert r_i is not None
        running_sum += r_i
        invalid_count += invalid_flags[i]
        if i >= window:
            r_old = ranges[i - window]
            assert r_old is not None
            running_sum -= r_old
            invalid_count -= invalid_flags[i - window]
        if i >= window - 1 and invalid_count == 0:
            out[i] = running_sum / w_dec
    return out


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

    bench_by_utc: dict[datetime, Decimal] = {}
    for b in benchmark_bars:
        dt = _parse_utc_cached(b.bar_time)
        bench_by_utc[dt] = _fast_dec(b.close, name="bench_close")

    # Fast backward collection: only the trailing `period` overlapping pairs affect the result.
    ratios_rev: list[Decimal] = []
    zero = Decimal("0")
    for a in reversed(asset_bars):
        dt = _parse_utc_cached(a.bar_time)
        b_close = bench_by_utc.get(dt)
        if b_close is not None and b_close > zero:
            a_close = _fast_dec(a.close, name="asset_close")
            if a_close > zero:
                ratios_rev.append(a_close / b_close)
                if len(ratios_rev) == period:
                    break

    if len(ratios_rev) < period:
        # Fallback to trailing date-day match if timestamps share IST/UTC day with different hh:mm
        bench_by_day: dict[date, Decimal] = {}
        for b in benchmark_bars:
            day = _parse_utc_cached(b.bar_time).date()
            bench_by_day[day] = _fast_dec(b.close, name="bench_close")
        ratios_rev = []
        for a in reversed(asset_bars):
            day = _parse_utc_cached(a.bar_time).date()
            b_close = bench_by_day.get(day)
            if b_close is not None and b_close > zero:
                a_close = _fast_dec(a.close, name="asset_close")
                if a_close > zero:
                    ratios_rev.append(a_close / b_close)
                    if len(ratios_rev) == period:
                        break

    if len(ratios_rev) < period:
        return None, None

    ma = sum(ratios_rev, zero) / Decimal(period)
    if ma <= zero:
        return None, None
    latest_ratio = ratios_rev[0]
    mrs = ((latest_ratio / ma) - Decimal("1")) * Decimal("100")
    return mrs.quantize(Decimal("0.01")), latest_ratio.quantize(Decimal("0.0001"))


def mansfield_relative_strength_series(
    asset_bars: Sequence[Bar],
    benchmark_bars: Sequence[Bar],
    *,
    period: int = 252,
) -> list[tuple[Decimal | None, Decimal | None]]:
    """Compute causal O(N + M) sequence of `(mansfield_rs_pct, latest_rs_ratio)` aligned with `asset_bars`."""
    n = len(asset_bars)
    out: list[tuple[Decimal | None, Decimal | None]] = [(None, None)] * n
    if period <= 0 or n < period or len(benchmark_bars) < period:
        return out

    bench_parsed = [
        (
            _parse_utc_cached(b.bar_time),
            parse_timestamp(b.bar_time).date(),
            _fast_dec(b.close, name="bench_close"),
        )
        for b in benchmark_bars
    ]
    m = len(bench_parsed)
    b_ptr = 0
    causal_utc: dict[datetime, Decimal] = {}
    causal_day: dict[date, Decimal] = {}

    utc_ratios: list[Decimal] = []
    utc_sum = Decimal("0")
    day_ratios: list[Decimal] = []
    day_sum = Decimal("0")
    period_dec = Decimal(period)
    zero = Decimal("0")
    one = Decimal("1")
    hundred = Decimal("100")
    q2 = Decimal("0.01")
    q4 = Decimal("0.0001")

    for i, a in enumerate(asset_bars):
        a_dt = _parse_utc_cached(a.bar_time)
        a_day = parse_timestamp(a.bar_time).date()
        a_close = _fast_dec(a.close, name="asset_close")

        while b_ptr < m and (bench_parsed[b_ptr][0] <= a_dt or bench_parsed[b_ptr][1] <= a_day):
            b_dt, b_day, b_close = bench_parsed[b_ptr]
            causal_utc[b_dt] = b_close
            causal_day[b_day] = b_close
            b_ptr += 1

        b_utc_c = causal_utc.get(a_dt)
        if b_utc_c is not None and b_utc_c > zero and a_close > zero:
            ratio = a_close / b_utc_c
            utc_ratios.append(ratio)
            utc_sum += ratio
            if len(utc_ratios) > period:
                utc_sum -= utc_ratios[len(utc_ratios) - 1 - period]

        if b_ptr >= period and len(utc_ratios) >= period:
            latest_ratio = utc_ratios[-1]
            ma = utc_sum / period_dec
            if ma > zero:
                mrs = ((latest_ratio / ma) - one) * hundred
                out[i] = (mrs.quantize(q2), latest_ratio.quantize(q4))
            continue

        # Maintain day fallback only while fewer than `period` UTC overlaps exist
        b_day_c = causal_day.get(a_day)
        if b_day_c is not None and b_day_c > zero and a_close > zero:
            ratio_d = a_close / b_day_c
            day_ratios.append(ratio_d)
            day_sum += ratio_d
            if len(day_ratios) > period:
                day_sum -= day_ratios[len(day_ratios) - 1 - period]
        if b_ptr >= period and len(day_ratios) >= period:
            latest_ratio_d = day_ratios[-1]
            ma_d = day_sum / period_dec
            if ma_d > zero:
                mrs_d = ((latest_ratio_d / ma_d) - one) * hundred
                out[i] = (mrs_d.quantize(q2), latest_ratio_d.quantize(q4))

    return out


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


def rsi_wilder_series(values: Sequence[Decimal], period: int = 14) -> list[Decimal | None]:
    """Compute causal O(N) sequence of Wilder RSI values in [0, 100]."""
    cleaned = _as_decimal_series(values, name="rsi_close")
    n = len(cleaned)
    out: list[Decimal | None] = [None] * n
    if period <= 0 or n < period + 1:
        return out

    zero = Decimal("0")
    hundred = Decimal("100")
    one = Decimal("1")
    q2 = Decimal("0.01")
    period_d = Decimal(period)
    one_minus_alpha = Decimal(period - 1)

    gain_sum = zero
    loss_sum = zero
    for idx in range(1, period + 1):
        diff = cleaned[idx] - cleaned[idx - 1]
        if diff > zero:
            gain_sum += diff
        elif diff < zero:
            loss_sum += -diff

    avg_gain = gain_sum / period_d
    avg_loss = loss_sum / period_d

    def _rsi_from(ag: Decimal, al: Decimal) -> Decimal:
        if al == zero:
            return Decimal("100.00") if ag > zero else Decimal("50.00")
        rs = ag / al
        return (hundred - (hundred / (one + rs))).quantize(q2)

    out[period] = _rsi_from(avg_gain, avg_loss)
    for idx in range(period + 1, n):
        diff = cleaned[idx] - cleaned[idx - 1]
        gain = diff if diff > zero else zero
        loss = -diff if diff < zero else zero
        avg_gain = ((avg_gain * one_minus_alpha) + gain) / period_d
        avg_loss = ((avg_loss * one_minus_alpha) + loss) / period_d
        out[idx] = _rsi_from(avg_gain, avg_loss)
    return out


def atr_decimal_series(bars: Sequence[Bar], period: int = 14) -> list[Decimal | None]:
    """Compute causal O(N) sequence of `period`-bar Average True Range values."""
    n = len(bars)
    out: list[Decimal | None] = [None] * n
    if period <= 0 or n < period + 1:
        return out

    zero = Decimal("0")
    tr_values: list[Decimal] = [zero] * n
    prev_close = _fast_dec(bars[0].close, name="atr_prev_close")
    for idx in range(1, n):
        bar = bars[idx]
        high_d = _fast_dec(bar.high, name="atr_high")
        low_d = _fast_dec(bar.low, name="atr_low")
        close_d = _fast_dec(bar.close, name="atr_close")
        tr_values[idx] = max(high_d - low_d, abs(high_d - prev_close), abs(low_d - prev_close))
        prev_close = close_d

    running_tr = sum(tr_values[1 : period + 1], zero)
    period_d = Decimal(period)
    q4 = Decimal("0.0001")
    out[period] = (running_tr / period_d).quantize(q4)
    for idx in range(period + 1, n):
        running_tr = running_tr + tr_values[idx] - tr_values[idx - period]
        out[idx] = (running_tr / period_d).quantize(q4)
    return out


def bollinger_zscore_series(
    values: Sequence[Decimal], period: int = 20
) -> list[Decimal | None]:
    """Compute causal O(N) sequence of population Bollinger Z-scores."""
    cleaned = _as_decimal_series(values, name="bb_close")
    n = len(cleaned)
    out: list[Decimal | None] = [None] * n
    if period <= 1 or n < period:
        return out

    zero = Decimal("0")
    period_d = Decimal(period)
    q4 = Decimal("0.0001")
    sum_x = sum(cleaned[:period], zero)
    sum_x2 = sum((x * x for x in cleaned[:period]), zero)

    for i in range(period - 1, n):
        if i >= period:
            add_x = cleaned[i]
            drop_x = cleaned[i - period]
            sum_x += add_x - drop_x
            sum_x2 += (add_x * add_x) - (drop_x * drop_x)
        mean = sum_x / period_d
        num_var = (period_d * sum_x2) - (sum_x * sum_x)
        if num_var <= zero:
            continue
        variance = num_var / (period_d * period_d)
        std = variance.sqrt()
        if std <= zero:
            continue
        out[i] = ((cleaned[i] - mean) / std).quantize(q4)
    return out


def relative_volume_series(bars: Sequence[Bar], period: int = 20) -> list[Decimal | None]:
    """Compute causal O(N) sequence of relative volume against prior `period` bars."""
    n = len(bars)
    out: list[Decimal | None] = [None] * n
    if period <= 0 or n < period + 1:
        return out

    vols = [b.volume for b in bars]
    prior_sum = sum(vols[:period])
    period_d = Decimal(period)
    zero = Decimal("0")
    q4 = Decimal("0.0001")
    if prior_sum > 0:
        avg_vol = Decimal(prior_sum) / period_d
        if avg_vol > zero:
            out[period] = (Decimal(vols[period]) / avg_vol).quantize(q4)
    for i in range(period + 1, n):
        prior_sum += vols[i - 1] - vols[i - 1 - period]
        if prior_sum > 0:
            avg_vol = Decimal(prior_sum) / period_d
            if avg_vol > zero:
                out[i] = (Decimal(vols[i]) / avg_vol).quantize(q4)
    return out


def filter_bars_by_session_calendar(
    bars: Sequence[Bar],
    *,
    calendar_port: ExchangeCalendarPort,
    exchange: str | None = None,
    timeframe: str = "1d",
    calendar_version_seq: int | None = None,
) -> list[Bar]:
    """Causally filter bars to verified open exchange sessions with zero look-ahead.

    Inspects each bar in chronological sequence using only that bar's exchange/timestamp
    and pinned calendar snapshot. Raises Step 1A domain errors fail-closed on unverified
    coverage or unverified intraday session windows.
    """
    tf = timeframe.strip().lower()
    require_windows = tf not in {"1d", "1w"}
    out: list[Bar] = []
    for bar in bars:
        exch = exchange or bar.exchange
        if require_windows:
            if calendar_port.is_timestamp_in_session(
                exch,
                bar.bar_time,
                timeframe=tf,
                version_seq=calendar_version_seq,
            ):
                out.append(bar)
        else:
            ist_date = normalize_market_datetime(bar.bar_time).date()
            if calendar_port.is_trading_day(exch, ist_date, version_seq=calendar_version_seq):
                out.append(bar)
    return out


def align_benchmark_date_indices(
    asset_bars: Sequence[Bar],
    benchmark_bars: Sequence[Bar],
    *,
    calendar_port: ExchangeCalendarPort | None = None,
    asset_exchange: str | None = None,
    benchmark_exchange: str | None = None,
    calendar_version_seq: int | None = None,
) -> list[int]:
    """Two-pointer O(N + M) mapping from each asset bar index to latest causal benchmark index (`-1` if none)."""
    if not benchmark_bars:
        if calendar_port is not None:
            for bar in asset_bars:
                a_date = _parse_utc_cached(bar.bar_time).astimezone(MARKET_TZ).date()
                calendar_port.is_trading_day(
                    asset_exchange or bar.exchange,
                    a_date,
                    version_seq=calendar_version_seq,
                )
        return [-1] * len(asset_bars)

    bench_dates = [_parse_utc_cached(b.bar_time).astimezone(MARKET_TZ).date() for b in benchmark_bars]
    m = len(bench_dates)
    scan_ptr = -1
    last_valid_idx = -1
    out: list[int] = [-1] * len(asset_bars)
    for i, bar in enumerate(asset_bars):
        a_date = _parse_utc_cached(bar.bar_time).astimezone(MARKET_TZ).date()
        if calendar_port is not None:
            a_exch = asset_exchange or bar.exchange
            calendar_port.is_trading_day(a_exch, a_date, version_seq=calendar_version_seq)
        while scan_ptr + 1 < m and bench_dates[scan_ptr + 1] <= a_date:
            scan_ptr += 1
            if calendar_port is None:
                last_valid_idx = scan_ptr
            else:
                b_exch = benchmark_exchange or benchmark_bars[scan_ptr].exchange
                if calendar_port.is_trading_day(
                    b_exch,
                    bench_dates[scan_ptr],
                    version_seq=calendar_version_seq,
                ):
                    last_valid_idx = scan_ptr
        out[i] = last_valid_idx
    return out
