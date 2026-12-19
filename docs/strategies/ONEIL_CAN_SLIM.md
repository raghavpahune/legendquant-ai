# William O'Neil — CAN SLIM

Module: `backend/app/strategies/legends/oneil.py`
Strategy Code: `oneil`
Status: `IMPLEMENTED` (Paper research & simulation only; live trading permanently disabled)

---

## 1. Published Methodology

William O'Neil's CAN SLIM framework (*How to Make Money in Stocks*) targets high-growth market leaders combining fundamental acceleration and technical price/volume breakouts during confirmed market uptrends:

- **C — Current Quarterly Earnings:** Strong year-over-year quarterly EPS growth (typically >= +25%).
- **A — Annual Earnings Increases:** Strong annual EPS growth (typically >= +25%).
- **N — New Products / New Management / New Highs:** Strong quarterly revenue/sales growth plus stock breaking into new highs / above base pivots.
- **S — Supply and Demand:** Heavy institutional accumulation evidenced by breakout volume expansion above the 50-day average volume.
- **L — Leader or Laggard:** Strong Relative Strength leadership (RS >= 80) rather than lagging peers.
- **I — Institutional Sponsorship:** Meaningful, non-declining institutional ownership/sponsorship.
- **M — Market Direction:** Primary equity benchmark index in a confirmed uptrend above key moving averages.

---

## 2. Algorithmic Interpretation

`ONeilCanSlimStrategy` evaluates exact `Decimal` conditions causally:

- **C / A / N (Fundamentals) & I (Institutional Sponsorship):** Evaluated strictly from point-in-time `FundamentalSnapshot` inputs (`quarterly_eps_growth`, `annual_eps_growth`, `quarterly_sales_growth`, `institutional_holders_count`, `institutional_ownership_pct`, `institutional_holders_change`, `reported_at`). Missing fields fail closed with `RuleCheck(status="UNAVAILABLE_DATA", passed=False)` when `require_fundamental_data=True`. `reported_at` dated after the evaluated bar's `bar_time` triggers an immediate anti-lookahead validation block.
- **N (Price Breakout) & S (Volume):** Checks `close >= 52w_high * (1 - 0.15)`, `close > prior_10d_high`, and `volume >= 1.40 * prior_50d_avg_volume` (excluding the current bar from the baseline average).
- **L (Relative Strength):** Uses peer `universe_rs_rank >= 80` or causal 252-bar 4-quarter weighted return outperformance vs `benchmark_bars`. Fails closed (`UNAVAILABLE_DATA`) if missing when `require_relative_strength=True`.
- **M (Market Direction):** Verifies causal `benchmark_bars` (`>= 200` bars up to `bar_time`) satisfies `bench_close > bench_SMA(50)` AND `bench_close > bench_SMA(200)`. Fails closed (`UNAVAILABLE_DATA`) if benchmark data is absent when `require_market_direction=True`.

---

## 3. Required Data

- Minimum **252 chronological daily OHLCV bars** for the security.
- Aligned **benchmark OHLCV bars** (>= 200 for Market Direction, >= 252 when computing 1-year benchmark RS) OR peer `universe_rs_rank`.
- Point-in-time `FundamentalSnapshot` (EPS, sales growth, institutional holdings/change).

---

## 4. Configurable Parameters (`ONeilParameters`)

| Parameter | Default | Description |
| :--- | :--- | :--- |
| `min_quarterly_eps_growth` | `0.25` | C: Min YoY quarterly EPS growth (+25%) |
| `min_annual_eps_growth` | `0.25` | A: Min annual EPS growth (+25%) |
| `min_quarterly_sales_growth` | `0.25` | N: Min quarterly sales growth (+25%) |
| `max_pct_below_52w_high` | `0.15` | N: Max pullback from 52w high (15%) |
| `breakout_pivot_lookback` | `10` | Prior bars for pivot breakout resistance |
| `volume_avg_period` | `50` | S: Baseline volume SMA window |
| `min_volume_multiplier` | `1.40` | S: Required breakout volume surge multiple |
| `min_rs_rank` | `80` | L: Minimum peer RS percentile (`0..99`) |
| `min_institutional_holders` | `1` | I: Minimum institutional holders if provided |
| `min_institutional_ownership_pct` | `5.00` | I: Minimum institutional ownership % if provided |
| `require_positive_institutional_change` | `True` | I: Require non-negative sponsorship trend |
| `market_ma_short` / `market_ma_long` | `50` / `200` | M: Benchmark trend SMA windows |
| `require_fundamental_data` | `True` | Fail closed when C/A/N-sales/I missing |
| `require_relative_strength` | `True` | Fail closed when RS data missing |
| `require_market_direction` | `True` | Fail closed when benchmark trend missing |
| `max_stop_fraction` | `0.08` | Initial protective stop cap (8%) |
| `profit_target_fraction` | `0.20` | Optional sizing reference target (+20%) |

---

## 5. Entry Conditions

`BUY` is emitted when all 8 checks pass (`c_quarterly_eps_growth`, `a_annual_eps_growth`, `n_sales_growth`, `n_new_high_breakout`, `s_breakout_volume_surge`, `l_relative_strength_leader`, `i_institutional_sponsorship`, `m_market_direction_uptrend`), none report `UNAVAILABLE_DATA`, protective stop is strictly below entry close, and no duplicate signal exists.

---

## 6. Exit Conditions

When `has_open_position=True`:
- `SELL` triggers if `close <= open_stop_price` (protective stop) OR (`exit_below_sma_50=True` and `close < SMA(50)`).
- Otherwise returns `HOLD`.

---

## 7. Stop-Loss Logic

Initial stop uses `max(entry_close * (1 - max_stop_fraction), swing_low * 0.995)`, strictly capping initial risk per share at `<= max_stop_fraction` (default `8%`, consistent with O'Neil's 7%–8% loss-cutting rule). Order sizing and risk checks pass through `backend/app/risk/engine.py`.

---

## 8. Risk Profile

- High-momentum earnings breakout strategy.
- Vulnerable to failed breakouts, sudden earnings disappointments, and overnight gaps past initial stops.

---

## 9. Known Limitations

1. SQLite candle tables do not store point-in-time historical EPS, revenue, or institutional holdings feeds; callers must supply verified `FundamentalSnapshot` data or CAN SLIM fails closed as `UNAVAILABLE_DATA`.
2. Subjective base geometry (cup-with-handle depth/duration), 3-year EPS consistency, and market distribution-day counting are not implemented.
3. No historical profitability claims are made without out-of-sample multi-stock evidence (Milestones 5–6).
