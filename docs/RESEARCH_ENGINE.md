# Quantitative Research Engine & Multi-Stock Intelligence (Phase 4F)

This document specifies the causal research engine, multi-stock scanner, walk-forward validation, and honest performance analytics implemented under `backend/app/research/`, `backend/app/services/research.py`, and `backend/app/api/routers/research.py`.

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
3. **Provenance Separation & Non-Fabrication:**
   - `MultiStockScanFilters.provenance_mode` defaults to `'real_only'`, keeping `LQDEMO@SAMPLE` excluded unless `include_sample=True` or `'all'`/`'synthetic_sample'` is explicitly requested.
   - Nullable `instruments.market_cap` is never fabricated; when a market-cap filter is applied and an instrument lacks stored market cap, it is excluded honestly and counted in `excluded_missing_market_cap`.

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

## 5. Safety Boundaries

- `research_runs` and all research endpoints are strictly read-only/simulated with respect to paper accounts, orders, positions, and cash balances.
- `live_order_routing_enabled()` remains permanently `False`; paper-only DB constraints (`is_paper = 1`) remain enforced.
