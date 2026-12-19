# Stan Weinstein — Stage Analysis

Module: `backend/app/strategies/legends/weinstein.py`
Strategy Code: `weinstein`
Status: `IMPLEMENTED` (Paper research & simulation only; live trading permanently disabled)

---

## 1. Published Methodology

From Stan Weinstein's *Secrets for Profiting in Bull and Bear Markets*, stocks cycle through four technical stages centered on the **30-week moving average**:

- **Stage 1 (Basing):** Downward momentum ceases; the 30-week MA flattens while price builds a sideways consolidation base.
- **Stage 2 (Advancing):** Price breaks decisively above base resistance and the rising 30-week MA on strong volume expansion and positive Mansfield Relative Strength.
- **Stage 3 (Topping):** Following an advance, momentum slows and the 30-week MA flattens into distribution.
- **Stage 4 (Declining):** Price breaks below a downward-sloping 30-week MA into sustained downtrend.

---

## 2. Algorithmic Interpretation

Supports both daily (`bar_interval="1d"`, 30 weeks approximated via `150` bars) and native weekly (`bar_interval="1w"`, exact `30` bars) series using `Decimal` arithmetic:

- **Stage Classifier (`classify_weinstein_stage`):** Compares `close`, `MA(30w)[t]`, current slope `(MA[t] - MA[t-lookback]) / MA[t-lookback]`, and prior slope `(MA[t-lookback] - MA[t-2*lookback]) / MA[t-2*lookback]` against `flat_slope_tolerance` (`0.005`), deterministically labeling `STAGE_1_BASING`, `STAGE_2_ADVANCING`, `STAGE_3_TOPPING`, or `STAGE_4_DECLINING`.
- **Base & Breakout:** Verifies prior `base_lookback` (`50` daily / `10` weekly) consolidation box `(base_high - base_low) / base_low <= max_base_range_pct` (`35%`) and `close > base_high`.
- **Volume Expansion:** Checks `volume >= min_breakout_volume_multiplier` (`1.50x`) vs prior `volume_avg_period` average volume.
- **Mansfield Relative Strength (`mansfield_relative_strength`):** Aligns asset and benchmark closes by UTC timestamp / trading day (`rs_ratio = asset_close / bench_close`) and verifies `((rs_ratio[-1] / SMA(rs_ratio, rs_period)) - 1) * 100 >= min_mansfield_rs` (`0.00`), or peer `universe_rs_rank >= 70`. Missing RS data fails closed as `UNAVAILABLE_DATA` when `require_relative_strength=True`.

---

## 3. Required Data

- Daily mode (`bar_interval="1d"`): minimum `252` bars when `require_relative_strength=True` (`190` bars if RS opt-out selected).
- Weekly mode (`bar_interval="1w"`): minimum `52` weekly bars (`38` if RS opt-out selected).
- Aligned benchmark OHLCV series covering the same `rs_period` (`252` daily / `52` weekly) OR explicit `universe_rs_rank`.

---

## 4. Configurable Parameters (`WeinsteinParameters`)

| Parameter | Default | Description |
| :--- | :--- | :--- |
| `bar_interval` | `"1d"` | `"1d"` (`MA=150`, `RS=252`) or `"1w"` (`MA=30`, `RS=52`) |
| `flat_slope_tolerance` | `0.005` | Slope band (+/- 0.5%) separating Stage 1/3 vs Stage 2/4 |
| `max_base_range_pct` | `0.35` | Maximum prior base consolidation box height (35%) |
| `min_breakout_volume_multiplier` | `1.50` | Minimum Stage 2 breakout volume multiple |
| `min_mansfield_rs` | `0.00` | Minimum Mansfield Relative Strength percentage |
| `min_rs_rank` | `70` | Minimum peer RS rank when `universe_rs_rank` supplied |
| `require_relative_strength` | `True` | Fail closed when benchmark/RS data missing |
| `max_stop_fraction` | `0.10` | Maximum initial stop distance below entry close (10%) |

---

## 5. Entry Conditions

`BUY` triggers when all 7 rules pass: `close > MA(30w)`, positive upward `MA(30w)` slope, `STAGE_2_ADVANCING` classification, valid prior base range `<= 35%`, `close > prior_base_high`, breakout volume `>= 1.50x` average, and positive Mansfield RS (or RS rank >= `70`).

---

## 6. Exit Conditions

When `has_open_position=True`:
- `SELL` triggers on `close <= open_stop_price` (protective stop) OR transition to `STAGE_4_DECLINING` below the 30-week MA.
- Otherwise returns `HOLD`.

---

## 7. Stop-Loss Logic

Selects the tightest valid protective stop beneath entry close among `entry_close * (1 - max_stop_fraction)`, `MA(30w) * 0.99`, and `base_low * 0.995`, always bounded strictly below `entry_close` and within `max_stop_fraction` (`10%`). Position sizing remains governed by `backend/app/risk/engine.py`.

---

## 8. Risk Profile

- Medium-term stage trend-following strategy built to capture Stage 2 advances while sidestepping Stage 4 bear declines.
- Exhibits slower signal frequency and moderate lag during fast V-shaped bottoms or spike reversals.

---

## 9. Known Limitations

1. Consolidation base boundaries use quantitative rolling box height rather than discretionary support/resistance trendline drawing.
2. Daily bars (`1d`) approximate 30 weeks via 150 sessions without adjusting for partial holiday weeks unless native `1w` bars are supplied.
3. Sector stage breadth (Weinstein's industry-group Stage 2 confirmation) is omitted until multi-sector market-data infrastructure is built in Phases 4D–4E.
