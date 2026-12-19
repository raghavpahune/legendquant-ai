# Quantitative Research Engine, Candle Resolution & Corporate Actions (Phase 4F–4G-1B)

This document specifies the deterministic candle source resolution, Decimal corporate-action adjustment engine, open-position continuity layer, O(N) causal indicator & research optimization layer, multi-stock scanner, and walk-forward validation under `backend/app/market_data/corporate_actions.py`, `backend/app/strategies/indicators.py`, `backend/app/strategies/framework.py`, `backend/app/services/market_data.py`, `backend/app/services/positions.py`, `backend/app/research/`, and `backend/app/api/routers/research.py`.

---

## 1. Anti-Bias & Anti-Leakage Architecture

1. **Strict Causal Bar Loops:**
   - Every signal at bar `t` evaluates indicators computed strictly from bars `[0 .. t]`.
   - Orders execute at the **next session open** (`t + 1`), bounded by symmetric liquidity participation (`floor(bar.volume * volume_participation)`), and never look ahead at bar `t` future highs/lows or exits.
   - When an OHLC candle crosses both protective stop and target intrabar, the conservative stop-before-target rule triggers first.
   - Same-bar re-entry after any exit fill is forbidden.
2. **Walk-Forward Train/Test Isolation & Embargo:**
   - `run_walk_forward_validation()` divides chronological bars into rolling folds separated by an explicit configurable `embargo_bars` gap between each fold's Train end and Out-of-Sample (OOS) Test start.
   - Parameter selection runs strictly inside each fold's Train window. Only the winning parameter configuration is frozen and evaluated on the embargoed OOS Test fold.
   - Combined OOS metrics, train-vs-OOS degradation ratio, and explicit overfitting warnings (`IS >> OOS` or insufficient trade count) are computed without ever tuning on test bars.
3. **Provenance Separation, Source Resolution & Non-Fabrication:**
   - `resolve_candles_as_bars()` produces one canonical chronological bar per trading session (`Asia/Kolkata` local date for `1d`/`1w`) or UTC instant (`intraday`) with deterministic real priority `kite_connect > upstox > angel_one > historical_csv > mock`.
   - Real instruments strictly block/quarantine `sample_file` rows (`excluded_provenance_violation`); synthetic sample instruments accept only `sample_file`. Excluded overlaps and conflicting OHLCV values are surfaced as explicit warnings rather than silently silently selecting unstable rows.
   - `MultiStockScanFilters.provenance_mode` defaults to `'real_only'`, keeping `LQDEMO@SAMPLE` excluded unless `include_sample=True` or `'all'`/`'synthetic_sample'` is explicitly requested.
   - Nullable `instruments.market_cap` is never fabricated; when a market-cap filter is applied and an instrument lacks stored market cap, it is excluded honestly and counted in `excluded_missing_market_cap`.
4. **Corporate Action Adjustment Formulas & Continuity (`Phase 4G-1A`):**
   - **Immutability:** Raw `candles` rows in DB and `raw_bars` stay immutable; adjusted research series are materialized separately by `adjust_bars_for_corporate_actions()` strictly for `bar_date < ex_date` when `ex_date <= causal_cutoff`. Pre-adjusted bars or repeated action IDs fail closed against double adjustment (`DoubleAdjustmentError`).
   - **Stock Splits (`action_type='split'`):** `share_factor = ratio_numerator / ratio_denominator`, `price_factor = 1 / share_factor`. (e.g., `2:1` -> `2x` volume / `0.5x` pre-ex OHLC).
   - **Bonus Issues (`action_type='bonus'`):** Indian exchange convention where `ratio_numerator` = free bonus shares per `ratio_denominator` held shares -> `share_factor = (held + bonus) / held`, `price_factor = 1 / share_factor` (e.g., `1:1` -> `2x`; `1:2` -> `1.5x`).
   - **Dividends (`action_type='dividend'`):** Applied only when `mode='split_bonus_dividend'` using `price_factor = (C_prev - cash_amount) / C_prev` against the immediately preceding raw close (volume factor `1`). In default `'split_bonus'` mode, dividends leave prices untouched and emit a disclosure warning.
   - **Open-Position Continuity:** Both DB paper positions (`apply_corporate_actions_to_position`, `PositionCorporateAction`) and `'unadjusted'` research simulations adjust open `quantity`, `average_price`, `stop_price`, and `target_price` before open-of-bar stop checks across crossed ex-dates, track unliquidated `fractional_entitlement` explicitly, and never invent cash-in-lieu credits.

---

## 2. Multi-Stock Scanner (`backend/app/research/scanner.py`)

- **Technical Features (Decimal):** `SMA(20)`, `SMA(50)`, `SMA(150)`, `SMA(200)`, `RSI(14)` Wilder, `ATR(14)`, `ROC(63)`, 20-day Relative Volume, 52-week high/low proximity, peer cross-sectional RS percentile rank, optional benchmark excess return, causal trend stage (`Stage 2 Uptrend`, `Uptrend`, `Consolidating`, `Downtrend`), 20-bar breakout flag, and pullback-in-uptrend flag.
- **Transparent 0–100 Composite Scoring:** Returns itemized `score_reasons` (`Trend Alignment` /30, `Momentum & RSI` /25, `Volume Confirmation` /20, `Relative Strength` /15, `Setup Timing` /10) alongside `max_available_score` reflecting how many evidence factors had sufficient historical bars.

---

## 3. Categorized Strategy Research Library (`backend/app/research/strategies.py`)

Covers all seven research categories:
- **Momentum:** `quant_momentum` (Cross-Horizon Momentum `63d + RSI`)
- **Trend Following:** `minervini` (Mark Minervini Trend Template)
- **Mean Reversion:** `quant_mean_reversion` (Uptrend Pullback `RSI + Bollinger Z-Score`)
- **Breakout:** `weinstein` (Stan Weinstein Stage Analysis)
- **Volume-Based:** `sample_sma_volume` (Experimental Baseline)
- **Fundamental:** `oneil` (William O'Neil CAN SLIM — fails closed without audited fundamental metrics)
- **Multi-Factor:** `quant_multifactor` (Trend + RS + Volume Composite)

Every entry exposes `entry_conditions_summary`, `exit_conditions_summary`, `risk_rules_summary`, `stop_loss_logic`, `required_indicators`, `known_limitations`, and attaches only the latest actually persisted `ResearchRun` performance (never fabricated).

---

## 4. Performance Analytics & Sample Sufficiency

- **Metrics:** `total_return_pct`, `cagr_pct` (suppressed `null` if `< 90` calendar days), `max_drawdown_pct`, `win_rate_pct`, `profit_factor`, `avg_win`, `avg_loss`, `expectancy`, `sharpe_ratio`, `sortino_ratio` (both suppressed `null` if `< 30` bar return observations), `avg_holding_days`, `trade_count`, `total_fees`, `total_slippage`, `benchmark_total_return_pct`, `excess_return_pct`, causal market-regime breakdown (`bull_trend`, `bear_trend`, `sideways_volatile`, `sideways_calm`), and `sample_sufficiency` (`INSUFFICIENT_HISTORY` | `INSUFFICIENT_TRADES` | `SUFFICIENT`).

---

## 5. Causal O(N) Optimization Architecture (`Phase 4G-1B`)

- **Causal Vector Indicator Series (`backend/app/strategies/indicators.py`):** All core technical indicators expose strictly causal `O(N)` series implementations alongside scalar helpers:
  - Rolling SMA (`simple_moving_average_series`), monotonic-deque rolling highs/lows (`rolling_high_series`, `rolling_low_series`, `highest_high_prior_series`, `lowest_low_prior_series`), Wilder RSI (`rsi_wilder_series`), Average True Range (`atr_decimal_series`), exact integer-scaled zero-variance Bollinger Z-score (`bollinger_zscore_series`), prior-window Relative Volume (`relative_volume_series`), O(1)-lookup IBD-style weighted RS (`weighted_relative_strength_return`, `weighted_relative_strength_return_series`), average percentage range (`average_percentage_range_series`), and two-pointer O(N + M) Mansfield RS (`mansfield_relative_strength_series`).
  - Bounded `@lru_cache(maxsize=16384)` ISO timestamp parsing (`_parse_utc_cached`) avoids unbounded cache growth and repeated datetime parsing.
- **Zero-Copy Causal Prefix View & Precomputation (`backend/app/strategies/framework.py`, `engine.py`):**
  - `_CausalBarPrefixView` wraps prevalidated `Sequence[Bar]` up to `eval_index` without list copying and raises `IndexError` if accessed beyond `eval_index`.
  - Every implemented strategy provides `precompute_series(bars, benchmark_bars, precomputed_benchmark=...)`, sharing precomputed benchmark arrays across all universe symbols in `run_research_backtest()` and indexing aligned benchmark dates in `O(1)` via two-pointer cursors while still computing cross-sectional peer RS (`universe_rs_rank`) and PIT fundamentals dynamically at runtime.
  - Walk-forward folds continue copying only `[0 .. train_end_d]` / `[0 .. test_end_d]` per fold to preserve mathematical data-leakage isolation while running ~4–18x faster depending on strategy complexity.

---

## 6. Safety Boundaries

- `research_runs` and all research endpoints are strictly read-only/simulated with respect to paper accounts, orders, positions, and cash balances.
- `live_order_routing_enabled()` remains permanently `False`; paper-only DB constraints (`is_paper = 1`) remain enforced.
