# LegendQuant AI — Independent Open-Source Research Quality Audit

**Audit Target:**
- [LEGENDQUANT_OPEN_SOURCE_COMPONENT_REGISTRY.md](file:///C:/Users/Lenovo/legendquant-ai/LEGENDQUANT_OPEN_SOURCE_COMPONENT_REGISTRY.md)
- [LEGENDQUANT_OPEN_SOURCE_RESEARCH_REPORT.md](file:///C:/Users/Lenovo/legendquant-ai/LEGENDQUANT_OPEN_SOURCE_RESEARCH_REPORT.md)
- [LEGENDQUANT_INTEGRATION_ROADMAP.md](file:///C:/Users/Lenovo/legendquant-ai/LEGENDQUANT_INTEGRATION_ROADMAP.md)

**Repository Baseline Inspected:** `master` at commit `bee3a63` (`phase4g1b-risk-performance`); locked backend runtime in [requirements.lock](file:///C:/Users/Lenovo/legendquant-ai/backend/requirements.lock) (`Python 3.13.17` per project baseline, `numpy==2.5.5`, `pandas==3.1.2`, `pydantic==2.14.4`, `SQLAlchemy==2.1.10`, `alembic==1.20.1`, `httpx==0.29.0`, `websockets==17.4`, `tzdata==2026.6`).

**Verification Sources:** Direct inspection of repository source files, PyPI JSON API metadata/wheels, and raw GitHub manifests/CI matrices/calendar implementations as of `2026-12-19`.

---

## 1. Executive Verdict

**CONDITIONAL PASS WITH REQUIRED CORRECTIONS (NOT READY FOR DIRECT PACKAGE ADOPTION AS WRITTEN).**

The three documents establish strong foundational guardrails: all 34 repositories share consistent default-branch HEAD SHAs between Master Matrix and Detailed Cards, all 11 **Class D** bans (`polakowo/vectorbt` Commons Clause, `dcajasn/Riskfolio-Lib` transitive `vectorbt`, `kernc/backtesting.py` `AGPL-3.0`, `mementum/backtrader` `GPL-3.0+`, unofficial Indian scrapers, etc.) are factually justified, and separating `Decimal` order/risk accounting from external `float64` engines aligns with [engine.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/research/engine.py).

However, an independent source audit uncovers **material overclassifications, unverified runtime/CI claims, missed transitive licenses, critical NSE/BSE calendar flaws (including a 12-day-away `2027-01-01` holiday cliff), and a structural roadmap flaw**:

1. **Four of the five Class A approvals lack full compatibility or maturity proof** (`ml4t/diagnostic`, `rsheftel/pandas_market_calendars`, `unionai-oss/pandera`, and `skfolio/skfolio` under LegendQuant's `pandas==3.1.2` + `numpy==2.5.5` + `Decimal`/dynamic-universe constraints); only `scikit-learn` merits unqualified Class A standing (conditional on banning untrusted `pickle`/`joblib` loads).
2. **`ml4t/diagnostic` (`v0.2.1`, 61 GitHub stars)** has unreleased `0.3.0` churn on `main`, relies on **`arch>=7.2.0` (`NCSA` license, undisclosed in all 3 docs)** plus `polars`, `pyarrow`, `scipy>=1.17.0`, and `statsmodels`, and has **zero CI coverage on `pandas==3.1.2`**.
3. **The proposed NSE/BSE calendar stack expires on `2026-12-25` (`2027+` holidays are empty)**, disagrees internally (`BSEExchangeCalendar` marks Diwali Muhurat days closed while `NSEExchangeCalendar` marks them open), omits Saturday live/Budget sessions in `nse.py`, uses `ZoneInfo("Asia/Calcutta")` vs LegendQuant's `"Asia/Kolkata"`, and emits `pandas 3.1` deprecation warnings.
4. **Phases `4G-3` (survivorship-free universe) and `4G-4` (PIT fundamentals for CAN SLIM) assume data feeds that no audited Class A/B/C/broker source provides** (`zerodha`, `upstox`, `angel_one`, `zipline-reloaded`, `Lean`, and `edgartools` do NOT supply historical Indian delistings, corporate actions, or Ind-AS/SEBI filings).

---

## 2. Critical Errors and Unsupported Claims

| # | Defect / Unsupported Claim | Document & Location | Verified Primary Evidence |
| :--- | :--- | :--- | :--- |
| **E1** | **`pandas-ta-classic` `0.9.0` tag vs `main` HEAD conflation** | `REPORT.md` L91, `ROADMAP.md` L105 claim `0.9.0` *"explicitly requires `numpy>=2.4.6` & `pandas>=3.1.0`"* | PyPI `pandas-ta-classic==0.9.0` and `https://github.com/xgboosted/pandas-ta-classic/blob/0.9.0/pyproject.toml` declare **`numpy>=2.0.0`, `pandas>=2.0.0`**. Only unreleased `main` (`a9ca8b1737f53885da8b8c4e5705c695c7907a00`) bumped those bounds to `numpy>=2.4.6`, `pandas>=3.1.0`. |
| **E2** | **`ml4t/diagnostic` promoted to Class A without `pip`/CI proof & missing `arch` (`NCSA`) disclosure** | `REGISTRY.md` Matrix #3 / Card F.1, `REPORT.md` L19/L90, `ROADMAP.md` L86 | `https://github.com/ml4t/diagnostic` (`61` stars) PyPI release is `v0.2.1` (`166b2a8c`), yet `main` (`9e94401a`, `src/ml4t/diagnostic/__init__.py`) already sets **`__version__ = "0.3.0"`** while `ml4t/backtest/.github/workflows/ci.yml` pins **`0.1.4`**. CI (`ci.yml`) tests **`pandas==2.3.3` and `3.0.6`** (not `3.1.2`). `pyproject.toml` forces `arch>=7.2.0` (`NCSA` license, `0` mentions across all 3 docs), `polars>=1.36.1`, `pyarrow>=14.0.0`, `scipy>=1.17.0` (`ROADMAP.md` L86 explicitly admits `scipy>=1.17.0` is not yet validated in `.venv`), and Windows Viz CI requires a custom crash-cleanup suite (`windows-pdf-lifecycle`). |
| **E3** | **`pandas_market_calendars` claimed ready for NSE & BSE with minor weekend Muhurat override** | `REGISTRY.md` Matrix #1 / Card B.1, `REPORT.md` L16/L68/L72, `ROADMAP.md` L45 | `https://github.com/rsheftel/pandas_market_calendars` (`v5.7.2`, `4d7203ee`): (a) `holidays/nse.py` and `calendars/bse.py` both **end `2026-12-25` (`0` holidays for `2027+`)**; (b) `calendars/bse.py` contradicts `calendars/nse.py` by listing `2024-11-01` and `2025-10-21` in `BSEClosedDay` with **zero** Muhurat/special opens/closes; (c) `nse.py` lacks Saturday special-session weekmasks (`2024-01-20`, `2025-02-01`) present in `exchange_calendars` `XBOM`; (d) both return `ZoneInfo("Asia/Calcutta")`, not `Asia/Kolkata`. |
| **E4** | **`pandera` claimed verified for `pandas==3.1.2`** | `REGISTRY.md` Card C.1 / Matrix #2, `ROADMAP.md` L47/L113 | `https://github.com/unionai-oss/pandera/.github/workflows/ci-tests.yml` (L271, L333, L409 at `4f955173`) tests **`pandas` `2.3.3` and `3.0.0` only** — `pandas==3.1.2` is untested in upstream CI. |
| **E5** | **`skfolio` Card claims "BSD 3-Clause License across core dependencies"** | `REGISTRY.md` Card H.1, `REPORT.md` L94 | Per `https://github.com/skfolio/skfolio/blob/main/pyproject.toml` (`fbd426f8`) and PyPI JSON: `cvxpy-base==1.9.4` and `clarabel==0.11.1` are **`Apache-2.0`**, forced core dep `plotly>=6.0.0` is **`MIT`**, and `scipy==1.18.1` wheels bundle `OpenBLAS` (`BSD-3`), `libgfortran`/`libgcc` (`GPL-3.0-or-later WITH GCC-exception-3.1`), and `libquadmath` (`LGPL-2.1-or-later`). All are commercially usable without copyleft contagion via GCC Exception, but they are not "all BSD-3-Clause". |
| **E6** | **`exchange_calendars` `XBOM` entry count overstated** | `REPORT.md` L69 (`49 BSE entries (2024-2026)`) | `https://github.com/gerrymanoim/exchange_calendars/blob/master/exchange_calendars/exchange_calendar_xbom.py` (`eb6e13db`) contains **`47` closed holiday dates** in 2024–2026 (`precomputed_bse_holidays`), plus 2 `special_weekmasks` week tuples (`2024-01-20` and `2025-02-01` Saturday sessions), misses `2026-01-15` Maharashtra Municipal Elections, and erroneously marks Diwali days closed. |
| **E7** | **`OpenBB` canonical org redirect & SPDX mismatch omitted in summary tables** | `REGISTRY.md` Matrix #20, `REPORT.md` L82 | `https://api.github.com/repos/OpenBB-finance/OpenBB` redirects (repo `323048702`) to **`https://github.com/openbq-org/OpenBB`**, where GitHub API reports `license.spdx_id: "NOASSERTION"` (while `openbb_platform/pyproject.toml` & PyPI `openbb==5.0.0` declare `Apache-2.0`). Card C.6 notes the redirect; Matrix #20 and `REPORT.md` L82 do not. |
| **E8** | **`mementum/backtrader` version identifier inconsistency** | `REGISTRY.md` Matrix #25 (`1.9.74.123`) vs `REPORT.md` L47 (`1.9.78.123`) | `1.9.74.123` (`dcb4c1a5`) is the latest GitHub release tag; `1.9.78.123` exists only inside source code at untagged HEAD `b853d7c9`. Card A.3 explains both; summary tables differ. |
| **E9** | **`ROADMAP.md` treats `Phase 4G-1B` as pending prerequisite to `4G-2`** | `ROADMAP.md` L18, L28–39 (`P1B --> P2`) | `git log` confirms commit `bee3a63` (tag `phase4g1b-risk-performance`) **already completed `Phase 4G-1B`** in the Antigravity repository (`Phase 4G-1B` row in L13 acknowledges completion, contradicting flowchart L18 gating `P2` on `P1B`). |

---

## 3. Repository Classification Corrections

**Original Breakdown:** `5` Class A, `10` Class B, `8` Class C, `11` Class D (`34` total).
**Corrected Audit Breakdown:** **`1` Class A, `12` Class B, `10` Class C, `11` Class D (`34` total).**

| Repository | Original | Corrected | Technical & Evidence-Based Justification |
| :--- | :---: | :---: | :--- |
| `ml4t/diagnostic` (`v0.2.1`, `9e94401a`) | **A** | **B** | Pre-1.0 (`61` stars), `0.2.1` PyPI vs `0.3.0` on `main`, untested on `pandas==3.1.2` in CI (`2.3.3`/`3.0.6` only), pulls `arch>=7.2.0` (`NCSA`), `polars>=1.36.1`, `pyarrow`, `scipy>=1.17.0`, `statsmodels`. Confined to isolated sandbox proof first (`Future` / `4G-4`). |
| `rsheftel/pandas_market_calendars` (`v5.7.2`, `4d7203ee`) | **A** | **B** | Valid NSE historical holidays (`1996–2026`), but **hard stops at `2026-12-25`**, lacks Saturday special sessions (`2024-01-20`, `2025-02-01`) and weekend Muhurat (`2023-11-12`), BSE calendar falsely closes Diwali (`2024-11-01`, `2025-10-21`), returns `Asia/Calcutta`, emits `pandas 3.1` `.weekday` warnings. Must sit **behind** a mandatory local circular/session override layer (`ExchangeCalendarPort`). |
| `unionai-oss/pandera` (`v0.37.1`, `4f955173`) | **A** | **B** | Strong candidate, but upstream CI (`ci-tests.yml`) tests `pandas 2.3.3` & `3.0.0` only—not LegendQuant's `pandas==3.1.2`. Downgrade until isolated `.venv` tests pass on `3.1.2` + `numpy==2.5.5` (with `[pandas]` extra only). |
| `skfolio/skfolio` (`v1.17.11`, `fbd426f8`) | **A** | **B** | Strong optimizer & Windows Py3.13 CI (`ci.yml`), but forces `plotly>=6.0.0`, `cvxpy-base`, `clarabel`, `scipy>=1.15.2` into backend deps, and assumes dense `(n_obs, n_assets)` `float64` return matrices that risk survivorship/CA leakage unless wrapped with dynamic-universe masking and `Decimal` risk quantization. |
| `zerodha/pykiteconnect` (`v5.2.2`, `2f67c46e`) | **B** | **C** | `setup.py` pins 2019-era **`autobahn[twisted]==19.11.2`** (`pyOpenSSL`, `service_identity`, `Twisted`, `six`, Py `3.5–3.7` classifiers, `ci.yml` 404). LegendQuant [providers.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/market_data/providers.py) already uses clean `httpx`; keep as schema reference only. |
| `upstox/upstox-python` (`v2.32.0`, `0516eb00`) | **B** | **C** | PyPI `upstox-python-sdk==2.32.0` ships **0 wheels (sdist only)** and `setup.py` pulls **`uuid==1.30`** (`license: "UNKNOWN"`, 2007 Python 2 backport) + `six>=1.10`. Use existing `httpx==0.29.0` + `websockets==17.4` if streaming is ever approved. |

---

## 4. License and Data-Rights Risks

### A. Software & Transitive Dependency License Findings
1. **Unreported `NCSA` License (`ml4t/diagnostic` -> `arch==9.0.0`):** PyPI metadata confirms `arch` (`requires_dist` of `ml4t-diagnostic==0.2.1`) uses the **University of Illinois/NCSA Open Source License**. It is permissive (GPLv2-incompatible attribution), yet missing from all 3 audit docs' license allowlists (`ROADMAP.md` L114 lists only `MIT`, `BSD-*`, `Apache-2.0`, `ISC`).
2. **Unlicensed Transitive Dependency (`upstox-python-sdk` -> `uuid==1.30`):** PyPI `uuid==1.30` carries **`license: "UNKNOWN"`** and predates stdlib integration, failing strict transitive license gates.
3. **Null PyPI `license` Fields (`bse==3.3.4`, `TA-Lib==0.8.4`, `optuna==5.1.0`):** Relying purely on PyPI JSON `info.license` instead of reading `pyproject.toml` classifiers / GitHub `LICENSE` misses `BennyThadikaran/BseIndiaApi`'s **`GPL-3.0`** copyleft requirement.
4. **Clarification on `scipy` / `skfolio` Binaries:** `scipy==1.18.1` wheels bundle `libgfortran`/`libgcc` (`GPL-3.0-or-later WITH GCC-exception-3.1`) and `libquadmath` (`LGPL-2.1-or-later`), which permit commercial application usage under standard dynamic-wheel packaging, alongside `Apache-2.0` (`cvxpy-base`, `clarabel`) and `MIT` (`plotly`).

### B. Software License vs. Indian Market-Data Rights (Critical Separation)
Even where a broker SDK carries an **MIT software license** (`pykiteconnect`, `upstox-python`), **MIT covers only Python client code—NOT historical/live NSE & BSE market-data rights:**

| Data Category | Broker REST APIs (`Kite` / `Upstox` / `Angel One`) | Public Exchange Scrapers (`jugaad-data` / `BseIndiaApi` / `yfinance`) | Required Lawful Path for LegendQuant |
| :--- | :--- | :--- | :--- |
| **Historical OHLCV** | Personal-use retail terms (`Kite Connect` historical excludes free tier, `INR 500/mo` personal plan per [MARKET_DATA_PROVIDERS.md](file:///C:/Users/Lenovo/legendquant-ai/docs/MARKET_DATA_PROVIDERS.md); `Upstox v3` daily from 2000, intraday from 2022; active tickers only). Commercial redistribution/SaaS requires institutional exchange feeds (`NSE` / `BSE`). | Banned (**Class D**): `yfinance` Yahoo ToS personal-use only; NSE/BSE scrapers breach ToS and break on Akamai/403. | Keep local/personal `httpx` broker keys strictly single-user non-redistributed; ingest user-supplied licensed vendor/official UDiFF Bhavcopy CSVs (`historical_csv`). |
| **Corporate Actions (Splits/Bonuses/Dividends)** | **NOT PROVIDED** (`BaseMarketDataProvider` returns `[]` unless CSV). | Unofficial / fragile / `GPL-3.0` (`BseIndiaApi`). | Licensed NSE/BSE corporate-action vendor CSV or manual verified circular ingestion. |
| **Delisted / Renamed Equity Universe (Survivorship-Free `4G-3`)** | **NOT PROVIDED** (brokers drop delisted/merged tokens). | `yfinance` misses delisted tickers; `aswinv90` repo Non-Commercial + scraped. | **Unresolved prerequisite:** Requires purchased NSE/BSE historical vendor dataset (e.g., authorized exchange vendor) before `4G-3` can operate on real markets. |
| **Point-in-Time Fundamentals & Institutional Holdings (`4G-4` CAN SLIM)** | **NOT PROVIDED.** | No audited open-source repo sources lawful Indian Ind-AS XBRL / SEBI SHP history (`edgartools` = US SEC EDGAR only). | **Unresolved prerequisite:** Requires authorized BSE/NSE XBRL filing ingestion pipeline or licensed fundamental vendor; until then, O'Neil CAN SLIM (`EPS`/`Sales`/`Institutional Sponsorship`) remains fail-closed on missing fundamentals. |

---

## 5. Compatibility Risks (`Python 3.13.17`, `NumPy 2.5.5`, `Pandas 3.1.2`, Windows)

Target runtime ([requirements.lock](file:///C:/Users/Lenovo/legendquant-ai/backend/requirements.lock)): `Python 3.13.17`, `numpy==2.5.5`, `pandas==3.1.2`, `pydantic==2.14.4`, `SQLAlchemy==2.1.10`, `alembic==1.20.1`.

1. **Untested `pandas==3.1.2` Exposure (`pandera`, `ml4t/diagnostic`, calendars):**
   - `pandera==0.37.1` CI matrix (`unionai-oss/pandera/.github/workflows/ci-tests.yml` at `4f955173`) ends at `pandas==3.0.0`.
   - `ml4t-diagnostic==0.2.1` CI (`ml4t/diagnostic/.github/workflows/ci.yml` at `9e94401a`) pins `pandas==2.3.3` and `3.0.6`.
   - `pandas_market_calendars` & `exchange_calendars==4.13.4` emit `DeprecationWarning` on `pandas 3.1` (`DatetimeIndex.weekday` / `Series.dt.weekday` / `Series.values`, observed in `ml4t/backtest` `pyproject.toml` `filterwarnings`).
2. **`PyPortfolioOpt==1.6.0` Constraining Pins:** `PyPortfolio/PyPortfolioOpt/pyproject.toml` (`a6638d2e`) pins **`numpy<3.0.0`** and **`scikit-base<0.14.0`** (max `0.13.1` caps `requires_python <3.15`, while `scikit-base` upstream is at `1.2.2`; PyPI `PyPortfolioOpt 1.6.0` omits `Requires-Python`).
3. **`pandas-ta-classic` Optional `numba` Pin:** `[performance]` extra requires `numba>=0.68.1`, which caps **`numpy<2.6,>=1.22`** (passes `2.5.5` currently, blocks future `numpy 2.6+` upgrades).
4. **Heavy Unisolated Dependencies:** Installing `skfolio` + `ml4t/diagnostic` directly into core backend `.venv` drags **`polars`, `pyarrow`, `scipy`, `cvxpy-base`, `clarabel`, `plotly`, `statsmodels`, `arch`, `scikit-learn`, `exchange-calendars`, `pandas_market_calendars`** into an API server whose core fast paths use pure stdlib `Decimal` + `SQLAlchemy` + `FastAPI`.
5. **Broker SDK Windows Py3.13 Build Risk:** `upstox-python-sdk==2.32.0` has zero wheels (sdist build + pulls legacy `uuid==1.30`); `kiteconnect==5.2.2` drags `Twisted` + pinned `autobahn==19.11.2` + `pywin32` with Py `3.5–3.7` classifiers.

### NSE/BSE Calendar Defects Verified in Source
Checking [calendar.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/market_data/calendar.py) against `rsheftel/pandas_market_calendars` (`nse.py`, `holidays/nse.py`, `bse.py` at `4d7203ee`) and `gerrymanoim/exchange_calendars` (`exchange_calendar_xbom.py` at `eb6e13db`):
- **Existing LegendQuant `KNOWN_NSE_BSE_HOLIDAYS`** falsely marks Muhurat days (`2024-11-01`, `2025-10-21`) closed and omits 11+ 2026 circular holidays (`2026-01-15`, `2026-03-03`, `2026-03-26`, `2026-03-31`, `2026-04-03`, `2026-04-14`, `2026-05-28`, `2026-06-26`, `2026-09-14`, `2026-10-20`, `2026-11-10`, `2026-11-24`).
- **`pandas_market_calendars` `NSEExchangeCalendar`** fixes 2024–2026 weekdays + weekday Muhurat (`2024-11-01` `18:00–19:00`, `2025-10-21` `13:45–14:45` IST), **BUT**: (1) expires completely after **`2026-12-25`** (`0` holidays defined for `2027+` — critical within 12 days); (2) omits Saturday live/Budget sessions (`2024-01-20`, `2024-03-02`, `2024-05-18`, `2025-02-01`) due to missing `special_weekmasks`; (3) cannot represent weekend Muhurat sessions (`2023-11-12` Sunday); (4) **`BSEExchangeCalendar`** marks `2024-11-01` & `2025-10-21` closed with zero Muhurat hours; (5) uses `ZoneInfo("Asia/Calcutta")`, requiring `.key`/alias normalization to LegendQuant's `Asia/Kolkata`.
- **Required Design:** Treat `pandas_market_calendars` (`NSE` only, ignoring `bse.py`) purely as a 1996–2026 seed behind `ExchangeCalendarPort`, backed by a persistent/versioned **LegendQuant Exchange Session Override Registry** (supporting Saturday special sessions, weekend Muhurat sessions, custom intraday outages, and a **fail-closed warning/guard past `max_verified_year` (`2026`)**).

### `skfolio` & `ml4t/diagnostic` Financial/Causal Integration Risks
Inspected `skfolio/src/skfolio/model_selection/_combinatorial.py` & `_walk_forward.py`, `ml4t/diagnostic/src/ml4t/diagnostic/splitters/combinatorial.py` & `evaluation/validated_cv.py`, and LegendQuant [engine.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/research/engine.py):
1. **No `float64` In Ledger / Risk Paths:** Both `skfolio` and `ml4t/diagnostic` compute in binary `float64`. They MUST NEVER compute share quantities, cash, transaction costs (`CostSchedule`), slippage (`_slip_px`), stop/target continuity (`compute_position_continuity`), daily baselines, or P&L. `skfolio` may ONLY return normalized weights `w_i in [0, 1]`, quantized into `Decimal` (`sum(w) <= Decimal("1")`) and routed through LegendQuant's `ROUND_FLOOR` sizing + Risk Engine (`approve_long_entry`).
2. **Dense-Panel Survivorship & CA Look-Ahead Leakage (`skfolio`):** `skfolio.WalkForward` and `skfolio.CombinatorialPurgedCV` expect dense rectangular `(n_samples, n_assets)` matrices. Feeding a full-history panel or `dropna()` intersection silently deletes IPOs/delisted equities (survivorship bias) and leaks post-fold corporate actions if `adjust_bars_for_corporate_actions` is not re-computed strictly at `as_of_date = train_end_d` before each fold.
3. **Causality Violation If `CombinatorialPurgedCV` Replaces Chronological Simulation:** In `CombinatorialPurgedCV` (where training groups can chronologically follow test groups), running stateful path-dependent strategy/risk simulations (high-water drawdown, open positions carried across ex-dates, next-open pending orders) breaks time causality. Keep [engine.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/research/engine.py) `run_walk_forward_validation` strictly chronological (`train <= train_end_d` + `embargo_bars` + unseen OOS `test_start_d..test_end_d`); restrict `CombinatorialCV` (`ml4t/diagnostic`) solely to **stateless cross-sectional feature/signal predictability (`IC` with `groups=symbol`, `label_horizon`, `embargo_size`)**.

---

## 6. Roadmap Corrections

Re-sequence [LEGENDQUANT_INTEGRATION_ROADMAP.md](file:///C:/Users/Lenovo/legendquant-ai/LEGENDQUANT_INTEGRATION_ROADMAP.md) to eliminate deadlocks and match repository reality:

1. **Mark `Phase 4G-1B` Completed in Antigravity (`bee3a63`, `phase4g1b-risk-performance`):** Remove `P1B --> P2` implementation gating in `ROADMAP.md`; classify `ml4t/backtest` / `empyrical-reloaded` strictly as optional offline `[dev]` parity checks.
2. **Insert Mandatory `Phase 4G-2` Step 0 — `2027` Holiday Seed & Calendar Override Registry + Isolated `.venv` Sandbox:** Before installing any dependency, update `calendar.py` / `ExchangeCalendarPort` with `2026–2027` NSE/BSE holidays & Saturday/Muhurat special sessions, and prove `pandera[pandas]`, `pandas_market_calendars`, and `skfolio` install and pass tests on Windows Python `3.13.17 + numpy==2.5.5 + pandas==3.1.2`.
3. **Insert Mandatory `Data Acquisition & Licensing Gate` (`Phase 4G-2B`) BEFORE `Phase 4G-3` and `Phase 4G-4`:**
   - Block `4G-3` (survivorship-free backtesting) and `4G-4` (real-market O'Neil CAN SLIM / factor IC) until a **lawful commercial/licensed source** for NSE/BSE delisted histories, corporate actions, and point-in-time quarterly financials/institutional shareholding is documented and procured—or explicitly scope `4G-3`/`4G-4` to **synthetic + user-supplied vendor CSV schemas (`provenance="licensed_vendor_csv"`)** with strict fail-closed missing-data semantics.
4. **Remove Broker SDKs (`pykiteconnect`, `upstox-python`) from `4G-2`/`4G-3` Runtime Scope:** Retain clean `httpx` REST adapters in [providers.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/market_data/providers.py).
5. **Defer `ml4t/diagnostic` to Isolated Optional Research (`4G-4` / `Future ML` Sandbox Only):** Require separate `requirements-research.txt` and `pip` + license allowlist audit (accounting for `arch`'s `NCSA` license) before any integration.

---

## 7. Approved Candidates

- **Runtime Approved (`Class A`, subject to lockfile smoke check + JSON-only serialization):**
  - `scikit-learn/scikit-learn` (`1.10.0`, `BSD-3-Clause`) — Covariance shrinkage (`LedoitWolf`, `OAS`), `TimeSeriesSplit`, train-only ML pipelines (`cp313-win_amd64` wheel; never load untrusted `pickle`/`joblib` models).
- **Reference-Only Blueprints (`10` `Class C` — Zero Runtime Dependencies):**
  - Architecture/Schema Blueprints: `QuantConnect/Lean` (`18355` / `v2.4.0.1`, `Apache-2.0`), `stefan-jansen/zipline-reloaded` (`3.2.2`, `Apache-2.0`), `dgunning/edgartools` (`v6.7.0`, `MIT`), `pmorissette/bt` (`v1.4.1`, `MIT`), `microsoft/qlib` (`v0.9.8`, `MIT` — offline sandbox only; keep `trusted=False` due to serialization CVEs), `nautechsystems/nautilus_trader` (`v2.0.0rc11`, `LGPL-3.0`), `ranaroussi/quantstats` (`v0.0.86`, `Apache-2.0`), `openbq-org/OpenBB` (`openbb-v5.0.0`, `Apache-2.0` per `openbb_platform/pyproject.toml`), plus **downgraded** broker WebSocket references `zerodha/pykiteconnect` (`v5.2.2`, `MIT`) and `upstox/upstox-python` (`v2.32.0`, `MIT`).

---

## 8. Rejected Candidates

All **`11` Class D** repositories remain strictly prohibited:
- `polakowo/vectorbt` (`v1.2.2` — Commons Clause non-commercial restriction)
- `mementum/backtrader` (`1.9.74.123` / `1.9.78.123` — `GPL-3.0+`, dormant since 2023)
- `dcajasn/Riskfolio-Lib` (`7.4.1` — `BSD-3-Clause` core, but hard-requires `vectorbt>=0.28.0` Commons Clause)
- `kernc/backtesting.py` (`0.6.6` — `AGPL-3.0` network copyleft)
- `angel-one/smartapi-python` (`1.5.5` — no `LICENSE` file in repository)
- `ranaroussi/yfinance` (`1.9.0` — Yahoo ToS personal-use only, silent adjustment/missing delistings)
- `jugaad-py/jugaad-data` (`0.37.4` — non-OSI `YOLO` license + unofficial NSE scraping)
- `BennyThadikaran/BseIndiaApi` (`v3.3.4` — `GPL-3.0` + unofficial BSE scraping)
- `pparesh25/NSE_BSE_Downloader` (`v1.2.1` — `GPL-3.0` GUI app; UDiFF Bhavcopy column layout note only)
- `aswinv90/indian-market-historical-data` (no tag — Non-Commercial Personal license + `yfinance`/scraped data)
- `bukosabino/ta` (`0.11.0` — dormant functional code since 2023, legacy `distutils.core`)

---

## 9. Candidates Requiring Further Proof

All **`12` Class B** candidates require isolated Windows `Python 3.13.17 + numpy==2.5.5 + pandas==3.1.2` sandbox validation before adding to any lockfile:
1. **Calendar (`4G-2` Sandbox Gate):** `rsheftel/pandas_market_calendars` (`v5.7.2`, `MIT`) + transitive `gerrymanoim/exchange_calendars` (`4.13.4`, `Apache-2.0`) — prove `pandas==3.1.2` deprecation tolerance and implement LegendQuant override registry covering `2027+` holidays, Saturday sessions, weekend Muhurat, BSE fixes, and `Asia/Calcutta` -> `Asia/Kolkata` normalization.
2. **Validation (`4G-2` Sandbox Gate):** `unionai-oss/pandera` (`v0.37.1`, `MIT`) — install `[pandas]` extra only; verify full Pandera OHLCV schema tests against `Python 3.13.17 + numpy==2.5.5 + pandas==3.1.2 + pydantic==2.14.4`.
3. **Allocation (`4G-3` Sandbox Gate):** `skfolio/skfolio` (`v1.17.11`, `BSD-3-Clause`, pulls `cvxpy-base`/`clarabel`/`scipy`/`plotly`) and `PyPortfolio/PyPortfolioOpt` (`v1.6.0`, `MIT`, verify `scikit-base<0.14.0` + `numpy<3.0.0` solve cleanly on Py3.13 or drop in favor of `skfolio`). Prove dynamic-universe masking, per-fold CA cutoff, and `Decimal` quantization conservation (`ROUND_FLOOR` + Risk Engine limits).
4. **Diagnostics & Factors (`4G-4` / `Future` Separate Sandbox Only):** `ml4t/diagnostic` (`v0.2.1` PyPI / `0.3.0` `main`, `MIT` core + `arch` `NCSA`) and `stefan-jansen/alphalens-reloaded` (`0.5.1`, `Apache-2.0`) — verify `ml4t-diagnostic` installation cleanly on `pandas==3.1.2`, update license allowlist explicitly for `arch` (`NCSA`), freeze DSR/PBO API against `0.2.1` vs `0.3.0` drift, and never install `[viz]` PDF stack (`kaleido`/Windows lifecycle fragility) in FastAPI backend.
5. **Dev-Only Parity & Future Screening (`[dev]` / Separate Sandbox Only):** `TA-Lib/ta-lib-python` (`v0.8.4`), `xgboosted/pandas-ta-classic` (`0.9.0` base only, never `[backtest]`), `ml4t/backtest` (`v0.2.2`, never `[comparison]`), `stefan-jansen/empyrical-reloaded` (`0.7.3`), and `optuna/optuna` (`v5.1.0`, Future ML train-folds only).

---

## 10. Exact Recommended Next Actions

1. **Create an Isolated Verification Sandbox (Do Not Modify Active `.venv` Yet):** Create a temporary throwaway virtualenv matching [requirements.lock](file:///C:/Users/Lenovo/legendquant-ai/backend/requirements.lock) (`Python 3.13.17`, `numpy==2.5.5`, `pandas==3.1.2`, `pydantic==2.14.4`) and run resolver + smoke suites for `pandera[pandas]`, `pandas_market_calendars`, `skfolio`, and (separately) `ml4t-diagnostic` while logging the resolved dependency tree and SPDX licenses (`arch` `NCSA`, `plotly`, `cvxpy-base`, `clarabel`, `scipy`).
2. **Urgently Build LegendQuant's Indian Exchange Session Registry Before `2027-01-01` (`4G-2` Step 1):** Implement `ExchangeCalendarPort` + explicit NSE/BSE `custom_holidays` and `custom_sessions` override store covering `2026–2027+` circulars, Saturday special sessions, and Muhurat sessions, with fail-closed warnings past `max_verified_year`.
3. **Require Commercial/Data-Source Sign-Off Before Approving `4G-3` & `4G-4`:** Decide whether `4G-3` / `4G-4` target (a) purchased historical Indian equities + delistings + CA + XBRL fundamental vendor feeds, or (b) schema-ready vendor CSV import adapters + strict fail-closed missing-data handling without external scraping.
4. **Update the Three Planning Documents (Separately When Authorized):** Apply Sections 2, 3, and 6 corrections (`E1`–`E9`, Class A->B/C updates, `NCSA` allowlist note, `Phase 4G-1B` completed status, `2027` holiday remediation, and `Phase 4G-2B` data-rights gate) before starting any `4G-2` implementation.
