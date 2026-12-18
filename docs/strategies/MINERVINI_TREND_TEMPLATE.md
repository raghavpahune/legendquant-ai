# Mark Minervini — Trend Template (SEPA Stage 2)

Module: `backend/app/strategies/legends/minervini.py`
Strategy Code: `minervini`
Status: `IMPLEMENTED` (Paper research & simulation only; live trading permanently disabled)

---

## 1. Published Methodology

From Mark Minervini's *Trade Like a Stock Market Wizard* and *Think & Trade Like a Champion*, stocks in a confirmed **Stage 2 Advancing Uptrend** must pass the 8-point Trend Template before any setup or entry is considered:

1. Current stock price is above both the 150-day and 200-day simple moving averages (SMAs).
2. The 150-day SMA is above the 200-day SMA.
3. The 200-day SMA has been trending upward for at least 1 month (often 4–5 months in prolonged leaders).
4. The 50-day SMA is above both the 150-day and 200-day SMAs.
5. Current stock price is above the 50-day SMA.
6. Current stock price is at least 30% above its 52-week low.
7. Current stock price is within 25% of its 52-week high.
8. Relative Strength (RS) rating is high versus the equity universe (commonly >= 70, ideally 80–90+).

Minervini separately looks for Volatility Contraction Patterns (VCP) and breakout volume surges for entry timing.

---

## 2. Algorithmic Interpretation

This module separates the core objective Trend Template checks from optional timing heuristics:

- **Moving Averages & Trend:** Exact `Decimal` SMAs (`50`, `150`, `200`) computed strictly causally on `bars[:eval_index + 1]`. Slope verifies `SMA(200)[t] > SMA(200)[t - sma_long_trend_lookback]` (default `20` trading bars ~ 1 month).
- **52-Week Envelope:** Trailing `252`-bar `rolling_low` and `rolling_high` verify `close >= low_52w * (1 + 0.30)` and `close >= high_52w * (1 - 0.25)`.
- **Relative Strength (No Fabricated Values):**
  - If an equity-universe percentile `universe_rs_rank` (`0..99`) is supplied, verifies `universe_rs_rank >= min_rs_rank` (`70`).
  - If causal `benchmark_bars` (`>= 252` bars up to current `bar_time`) are supplied, computes the 4-quarter weighted return (`0.4*R_63 + 0.2*R_126 + 0.2*R_189 + 0.2*R_252`) for asset vs benchmark and verifies excess return `>= min_benchmark_excess_return` (`0.00`).
  - When neither universe RS rank nor >=252 benchmark bars exist and `require_relative_strength=True` (default), the RS check **fails closed** with status `UNAVAILABLE_DATA` — missing RS data is never invented.
- **Separately Configurable Experimental Filters (Off by Default):**
  - `enable_vcp_filter`: Checks whether recent `vcp_recent_window` (5 bars) average `(high - low) / close` range narrowed by `<= vcp_contraction_ratio` (`0.75`) relative to the preceding `vcp_prior_window` (15 bars).
  - `enable_breakout_filter`: Checks whether `close` closes strictly above the prior `breakout_pivot_lookback` (10 bars) highest high while `volume >= 1.40 * prior_avg_volume(20)`.
  - Both filters are tagged `category="experimental_filter"` and are **not** attributed to Minervini as exact reproductions of subjective chart VCP analysis.

---

## 3. Required Data

- Minimum **252 chronological daily OHLCV bars** (`max(sma_long_period + sma_long_trend_lookback, rolling_52w_period)`).
- Plus **either**:
  - `universe_rs_rank` (`0..99` peer percentile at the bar timestamp), **or**
  - `benchmark_bars` covering >=252 bars up to the evaluation bar timestamp (when `require_relative_strength=True`).

---

## 4. Configurable Parameters (`MinerviniParameters`)

| Parameter | Default | Description |
| :--- | :--- | :--- |
| `sma_short_period` | `50` | Short trend SMA window |
| `sma_mid_period` | `150` | Medium trend SMA window |
| `sma_long_period` | `200` | Long trend SMA window |
| `sma_long_trend_lookback` | `20` | Bars used to verify upward `SMA(200)` slope |
| `rolling_52w_period` | `252` | Trailing window for 52-week high/low |
| `min_pct_above_52w_low` | `0.30` | Minimum gain above 52-week low (+30%) |
| `max_pct_below_52w_high` | `0.25` | Maximum pullback below 52-week high (-25%) |
| `min_rs_rank` | `70` | Minimum RS rank when `universe_rs_rank` is supplied |
| `min_benchmark_excess_return` | `0.00` | Minimum weighted return excess over benchmark |
| `require_relative_strength` | `True` | Fail closed when RS / benchmark data is missing |
| `max_stop_fraction` | `0.08` | Maximum initial stop distance below entry close |
| `swing_low_lookback` | `10` | Short-term structural low window for initial stop |
| `exit_below_sma_short` | `True` | Exit long position if daily close drops below `SMA(50)` |
| `enable_vcp_filter` | `False` | **[Experimental]** Range contraction filter |
| `enable_breakout_filter` | `False` | **[Experimental]** Pivot breakout + volume filter |

---

## 5. Entry Conditions

`BUY` is emitted when:
1. All 9 core Trend Template `RuleCheck` items pass (`price > SMA50`, `price > SMA150`, `price > SMA200`, `SMA50 > SMA150`, `SMA150 > SMA200`, rising `SMA200`, `>= +30%` from 52w low, within `25%` of 52w high, valid RS check passing).
2. Any explicitly enabled experimental filter passes.
3. Initial protective stop is strictly below entry close (`stop_price < entry_close`).
4. Signal identity is not a duplicate in `seen_signal_ids` / DB.

---

## 6. Exit Conditions

When `has_open_position=True`:
- `SELL` triggers if `close <= open_stop_price` (protective stop breached) OR (`exit_below_sma_short=True` and `close < SMA(50)`).
- Otherwise returns `HOLD`.

---

## 7. Stop-Loss Logic

Initial candidate stop uses `max(entry_close * (1 - max_stop_fraction), swing_low * 0.995)` so structural swing-low stops are respected when tight, while initial risk per share is strictly capped at `max_stop_fraction` (default `8%`). Actual order sizing and portfolio risk approval remain governed by `backend/app/risk/engine.py`.

---

## 8. Risk Profile

- Trend-following equity momentum system targeting Stage 2 leadership.
- Remains flat during Stage 1 bases, Stage 3 distributions, and Stage 4 downtrends.
- Exposed to overnight gap-downs past stops and whipsaws during choppy late-cycle markets.

---

## 9. Known Limitations

1. Requires at least 252 trading sessions; recent IPOs or incomplete CSV histories return `NO_SIGNAL` cleanly.
2. Full Minervini SEPA combines Trend Template with fundamental EPS/sales acceleration and subjective multi-leg VCP chart reading; Trend Template alone does **not** include fundamentals.
3. Single-stock evaluation without universe RS or benchmark data fails closed on RS unless `require_relative_strength=False` is explicitly chosen for isolated structural testing.
4. No historical backtest profitability claims are made without validated multi-stock out-of-sample evidence (Milestones 5–6).
