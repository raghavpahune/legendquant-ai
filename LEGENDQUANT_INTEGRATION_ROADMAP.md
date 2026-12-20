# LegendQuant AI — Open-Source Integration Roadmap

**Audit Baseline Date:** 2026-12-19 UTC (Revised per Independent Quality Audit)  
**Scope:** Implementation-independent phased integration plan (**1 Class A, 12 Class B, 10 Class C, 11 Class D**) across **Phase 4G-1B (COMPLETED in Antigravity), Phase 4G-2, Phase 4G-2B (Data Acquisition Gate), Phase 4G-3, Phase 4G-4, and Future Research / Quantitative ML Milestones**.  
**Important Policy Statement:** This roadmap is a planning artifact only. **No packages are installed, no code or migrations are applied, and live trading remains permanently disabled (`is_paper = 1`).** All future UI additions must preserve the unified Light/Dark CSS variable system without introducing hardcoded hex colors or parallel theme state.

---

## 1. Stream Alignment & Architecture Invariants

| Repository / Stream | Baseline State as of 2026-12-19 | How This Roadmap Applies |
| :--- | :--- | :--- |
| **Antigravity (`bee3a63`, `phase4g1b-risk-performance`, `master`)** | Phases **4A–4F**, **4G-1A**, and **4G-1B** (IST daily risk sessions + O(N) pure-`Decimal` optimization) are **COMPLETED and verified** without external dependencies. | Proceed directly to **Phase 4G-2 Prerequisites** (Calendar Override Registry + isolated sandbox check), followed by **4G-2 -> 4G-2B (Data Rights Gate) -> 4G-3 -> 4G-4 -> Future ML**; keep 4G-1B Class B tools solely as optional dev/QA parity oracles. |
| **GLM / Implementation-Independent Consumer** | Independent architecture adhering to pure-`Decimal` precision, IST market rules, and fail-closed paper safety. | Consume **4G-1B through Future ML** through vendor-neutral boundary protocols (`ExchangeCalendarPort`, `BatchValidationGate`, `AllocationOptimizerPort`, `FactorDiagnosticPort`, `WalkForwardCVPort`) without relying on Antigravity ORM internals. |

```mermaid
flowchart LR
    P1B["Phase 4G-1B [COMPLETED in Antigravity: bee3a63]\nOptional dev parity only (ml4t/backtest, empyrical)"]
    P2_PRE["Phase 4G-2 Prereqs\nPersistent/Versioned Override Registry (2026-12-25 cliff) & Windows 3.13/pandas 3.1.2 Sandbox"] --> P2["Phase 4G-2: Calendars & Batch Validation\n(pandas_market_calendars, pandera [Class B])"]
    P2 --> P2B["Phase 4G-2B: Data Acquisition & Licensing Gate\n(Lawful Delistings, CA & PIT Ind-AS / Fail-Closed)"]
    P2B --> P3["Phase 4G-3: Universe & Allocation\n(zipline/Lean blueprints, sklearn [Class A], skfolio [Class B])"]
    P2B --> P4["Phase 4G-4: PIT Fundamentals & Factors\n(edgartools/qlib blueprints, ml4t/diagnostic [Separate Research Env])"]
    P3 --> P5["Future ML & Purged/Combinatorial Research\n(CPCV stateless-only, DSR/PBO, Optuna gated)"]
    P4 --> P5
```

---

## 2. Phase-by-Phase Integration Plan

### Phase 4G-1B — Persistent Daily Risk & Research Performance Validation `[COMPLETED IN ANTIGRAVITY]`
- **Antigravity Status (`COMPLETE` — Commit `bee3a63` / Tag `phase4g1b-risk-performance`):** Native `Decimal` daily risk baseline persistence and O(N) causal indicator optimizations are **already implemented and verified**. **Phase 4G-2 has NO implementation blocker from Phase 4G-1B in Antigravity.**
- **Optional Verification / GLM Parity Role:** For cross-stream or independent parity testing only (`[dev]` extras, never core FastAPI runtime).

| Candidate | Class | License | Integration Boundary & Role | Verification Gate |
| :--- | :---: | :--- | :--- | :--- |
| **`ml4t/backtest`** (`v0.2.2`) | **B** | MIT | Optional `[dev]` parity harness cross-checking next-bar open fills, fee deduction, and stop ordering against native simulator (**install base package only; NEVER `[comparison]` extra**). | Fill streams & closed-trade counts match on deterministic single/multi-asset fixtures within `0.01` currency rounding tolerance. |
| **`stefan-jansen/empyrical-reloaded`** (`0.7.3`) | **B** | Apache-2.0 | Optional `[dev]` oracle verifying annualized Sharpe, Sortino, and max drawdown math against native `Decimal` performance metrics. | Documented agreement on sample periods `>= 30` bars without floating drift corrupting native outputs. |
| **`QuantConnect/Lean`** (`18355`) | **C** | Apache-2.0 | Study `EquityExchange`, `Cash`, and `Drawdown` state semantics as specification reference. | Specification traceability only; zero CLR dependency added. |

---

### Phase 4G-2 — NSE/BSE Exchange Calendars, Batch Ingestion & Corporate-Action Alignment
- **Mandatory Step 0 Prerequisites (Before Package Adoption):**
  1. **Persistent and Versioned LegendQuant Exchange Session Override Registry:** Implement durable storage (relational DB table or versioned Alembic-managed/signed manifest) behind `ExchangeCalendarPort` capturing version IDs, effective dates, and **official NSE/BSE circular provenance** to resolve **four verified upstream defects**: (a) **December 25, 2026 coverage cliff** (`0` holidays defined for `2027+` in both `pandas_market_calendars` and `exchange_calendars` — enforce `max_verified_year=2026` **fail-closed behavior** past 2026; **never invent 2027 holiday dates**, require verified official NSE/BSE circulars before extending `2027+`), (b) all four missing Saturday Budget/DR/live special sessions (`2024-01-20`, `2024-03-02`, `2024-05-18`, `2025-02-01`) in `nse.py`, (c) missing weekend Muhurat sessions (`2023-11-12`) excluded by Mon–Fri weekmasks, and (d) BSE `calendars/bse.py` Diwali falsely closed errors (`2024-11-01`, `2025-10-21`), plus `ZoneInfo("Asia/Calcutta")` -> `Asia/Kolkata` timezone normalization.
  2. **Isolated Sandbox Compatibility Proof:** Validate `pandas_market_calendars` and `pandera[pandas]` inside a throwaway Windows virtualenv pinned to **`Python 3.13.17` + `numpy==2.5.5` + `pandas==3.1.2` + `pydantic==2.14.4`** (checking `pandas 3.1` `.weekday` `DeprecationWarning` and schema execution, since Pandera CI tests `pandas <=3.0.0` only).

| Candidate | Class | License | Integration Boundary & Role | Critical Implementation Safeguards |
| :--- | :---: | :--- | :--- | :--- |
| **`rsheftel/pandas_market_calendars`** (`v5.7.2`) | **B** | MIT | Base calendar behind **`ExchangeCalendarPort`** providing NSE (`XNSE` `1996–2026`, `45` holidays in `2024–2026` ending `2026-12-25`, era open/close times, historical outages, weekday Muhurat sessions) and BSE. | Mandatory **persistent/versioned LegendQuant Override Registry** (durable circular-provenance storage) required for weekend Muhurat, all 4 Saturday sessions (`2024-01-20`, `2024-03-02`, `2024-05-18`, `2025-02-01`), BSE Diwali fixes, `Asia/Kolkata` normalization, and fail-closed `2027+` circular guard. |
| **`gerrymanoim/exchange_calendars`** (`4.13.4`) | **B** | Apache-2.0 | Transitive companion (`XBOM` `1997–2026`: **`47` closed holiday dates + `2` Saturday `special_weekmasks` week tuples** `2024-01-20`/`2025-02-01`; omits `2026-01-15`; zero `2027+` dates; lacks `XNSE`). | Never look up `"XNSE"` in `exchange_calendars` (raises `InvalidCalendarName`); route via `ExchangeCalendarPort` + overrides; validate under `pandas==3.1.2`. |
| **`unionai-oss/pandera`** (`v0.37.1`) | **B** | MIT | Schema validator behind **`BatchValidationGate`** for bulk CSV/Parquet imports (`high >= max(open, close)`, monotonic UTC timestamps, non-negative volume, lazy row error reports). | Install **`pandera[pandas]` only** (never `[frictionless]`/`[pyspark]`); require isolated `pandas==3.1.2` sandbox validation first; convert prices via string-to-`Decimal` before DB insert. |
| **`TA-Lib/ta-lib-python`** (`v0.8.4`) | **B** | BSD-2-Clause | Optional dev/research parity checker using PyPI static Windows Python 3.13 C wheels (`UNSTABLE_AUTO_PREC_*`). | Never feed `float64` TA-Lib outputs directly into risk sizing or ledger prices. |
| **`zerodha/pykiteconnect`** (`v5.2.2`) & **`upstox/upstox-python`** (`v2.32.0`) | **C** | MIT (SDK only; `uuid` `UNKNOWN` on Upstox) | **Deferred reference only — do NOT add to runtime.** Keep historical broker REST ingestion exclusively on clean `httpx` adapters. | `pykiteconnect` pulls `autobahn[twisted]==19.11.2` & Py `3.5–3.7` pins; `upstox-python-sdk==2.32.0` has `0` wheels (`sdist`-only) + **`uuid==1.30` (`license: "UNKNOWN"`)**. |
| **`QuantConnect/Lean`** / **`zipline-reloaded`** | **C** | Apache-2.0 | Reference CA split/dividend & UDiFF Bhavcopy (`2024-07-08`) CSV column mappings (`NSE_BSE_Downloader` schema note only). | Never bundle `zipline-reloaded` (`pandas<3.0`), `OpenBB` (`openbq-org/OpenBB`; `Apache-2.0` / GH API `NOASSERTION`), or GPL/unofficial scrapers (`jugaad-data`, `BseIndiaApi`, `yfinance`, `smartapi-python`, `indian-market-historical-data`). |

- **Phase 4G-2 Verification Gates:**
  1. Persistent/versioned Override Registry test suite: `1996–2026` NSE/BSE schedules with durable circular-provenance records, all four Saturday sessions (`2024-01-20`, `2024-03-02`, `2024-05-18`, `2025-02-01`), weekend Muhurat (`2023-11-12`), BSE Diwali corrections (`2024-11-01`, `2025-10-21`), `Asia/Kolkata` tz normalization, and **fail-closed rejection past `max_verified_year=2026` (zero invented 2027 dates)**.
  2. Sandbox compatibility report on Windows `Python 3.13.17 + pandas==3.1.2 + numpy==2.5.5 + pydantic==2.14.4` + Pandera malformed-OHLCV atomic rollback tests preserving `LQDEMO`.
  3. Benchmark index split/dividend alignment & missing-session audit tests.

---

### Phase 4G-2B — Data Acquisition & Market-Data Licensing Gate `[MANDATORY BEFORE 4G-3 / 4G-4]`
- **Software License vs. Data Usage Rights Rule:** Open-source MIT/Apache-2.0/BSD software licenses govern **client code only** and confer **zero rights** to Indian exchange market data, delisted-company records, corporate actions, or fundamental filings.
- **Personal Broker REST vs. Commercial Redistribution:** Single-user OAuth broker feeds (`Kite Connect`, `Upstox`, `Angel One`) exclude commercial multi-user redistribution and supply **active tickers only** — lacking historical delisted firms, survivorship-free index constituents, canonical split/bonus/dividend feeds, and PIT Ind-AS fundamentals.
- **Mandatory Gate Requirements Before Starting `4G-3` or `4G-4`:**
  1. Document and authorize lawful NSE/BSE vendor feeds (or explicit user-supplied licensed vendor CSV schemas with `provenance="licensed_vendor_csv"` and `commercial_redistribution_allowed` metadata) for: (a) historical delisted/merged equities & symbol-rename lineage, (b) split/bonus/dividend corporate actions, and (c) PIT Ind-AS financial statements & SEBI shareholding filings.
  2. Enforce **fail-closed `UNAVAILABLE_DATA`** across scanners, survivorship backtests (`4G-3`), and CAN SLIM / value fundamentals (`4G-4`) whenever licensed data is absent — **zero synthetic substitution, zero ToS scraping (`yfinance`/`jugaad-data`), zero invented metrics**.

---

### Phase 4G-3 — Survivorship-Free Historical Universes, Portfolio Allocation & Registry Consolidation
- **Core Prerequisite & Missing Gaps:** Requires **Phase 4G-2B** lawful delisting/CA data support; adds survivorship-free universe tracking, covariance/sector portfolio allocation, and dual strategy registry consolidation.

| Candidate | Class | License | Integration Boundary & Role | Critical Implementation Safeguards |
| :--- | :---: | :--- | :--- | :--- |
| **`scikit-learn/scikit-learn`** (`1.10.0`) | **A** | BSD-3-Clause (source; `scipy` compiled-wheel runtime notices) | **Sole Class A core library:** supplies Ledoit-Wolf / OAS covariance shrinkage (`LedoitWolf`, `OAS`) & `TimeSeriesSplit` utilities. | Ensure covariance estimation strictly slices trailing bars `<= as_of_date` per rebalance step; acknowledge `scipy>=1.12.0` binary wheel runtime notices (`OpenBLAS` `BSD-3`, `libgfortran`/`libgcc` `GCC-exception-3.1`, `libquadmath` `LGPL-2.1-or-later`); no untrusted `joblib`/`pickle` artifacts. |
| **`skfolio/skfolio`** (`v1.17.11`) | **B** | BSD-3-Clause (`Apache-2.0`/`MIT`/`SciPy` GCC-exc) | Portfolio optimizer behind **`AllocationOptimizerPort`**: provides HRP, HERC, NCO, MVO, CVaR/CDaR risk measures, sector/weight constraints, and **`WalkForward`**. | **Mandatory Class B controls:** (1) isolated `pandas==3.1.2` sandbox validation, (2) dense `(n_obs, n_assets)` **universe membership masking + delisting return injection**, (3) per-fold CA cutoff, (4) `Decimal` `ROUND_FLOOR` cash/share conservation prior to `approve_long_entry`, (5) **`CombinatorialPurgedCV` forbidden inside stateful drawdown loops**. |
| **`PyPortfolio/PyPortfolioOpt`** (`v1.6.0`) | **B** | MIT | Optional alternative if Black-Litterman or lightweight Frontier solvers are desired independently (`scikit-base<0.14.0`, `numpy<3.0.0`; PyPI omits `Requires-Python`). | Validate `3.13.17` resolution in sandbox; replace `float` `DiscreteAllocation` with exact `Decimal` order & risk approval layer. |
| **`stefan-jansen/zipline-reloaded`** (`3.2.2`) & **`QuantConnect/Lean`** (`18355`) | **C** | Apache-2.0 | **Schema Blueprints Only:** Adapt Zipline's `assets.py` `[start_date, end_date, first_traded, auto_close_date]` + `OwnershipPeriod` symbol-reuse mapping and LEAN's `Permtick` map files into relational migrations. | Do **not** `pip install zipline-reloaded` (incompatible `pandas<3.0` + Cython `.pyx` compilation); implement pure SQLAlchemy + additive Alembic migrations. |
| **`pmorissette/bt`** (`v1.4.1`) | **C** | MIT | Study hierarchical `Algo` tree composition pattern when unifying multi-strategy portfolio allocation & consolidating trading vs research strategy registries. | Reference pattern only; retain LegendQuant's next-open & intrabar stop-gap simulation semantics. |
| **`dcajasn/Riskfolio-Lib`** (`7.4.1`) | **D** | BSD-3 (pulls Commons Clause) | **DO NOT INSTALL.** Hard dependency on `vectorbt>=0.28.0` triggers Commons Clause restriction + C++ Eigen build complexity; rely on gated `skfolio` instead. | Enforce dependency allowlist check in CI blocking `vectorbt` and `riskfolio-lib`. |

- **Phase 4G-3 Verification Gates:**
  1. Synthetic delisted/merged equity test proving backtest liquidates or forces terminal settlement at `delist_date`/`auto_close_date` under dense-panel masking without vanishing from returns.
  2. Symbol rename / ticker reuse point-in-time resolution test (`as_of_date` resolves historical ticker lineage cleanly) + fail-closed `UNAVAILABLE_DATA` when 4G-2B universe history is absent.
  3. Portfolio allocation weight invariants (`sum(weights) <= 1`, `Decimal` `ROUND_FLOOR` conservation, finite checks, sector concentration caps respected, deterministic seeds).
  4. UI theme verification confirming all new portfolio allocation/risk panels render strictly with Light/Dark CSS variables.

---

### Phase 4G-4 — Point-in-Time Fundamentals & Cross-Sectional Factor Validation
- **Core Prerequisite & Missing Gaps:** Requires **Phase 4G-2B** lawful Ind-AS/SEBI PIT data access; replaces manual inline `FundamentalSnapshot` inputs with an auditable fundamental/shareholding store; validates factor predictive power statistically.

| Candidate | Class | License | Integration Boundary & Role | Critical Implementation Safeguards |
| :--- | :---: | :--- | :--- | :--- |
| **`dgunning/edgartools`** (`v6.7.0`) | **C** | MIT | **Architecture Blueprint:** Replicate standardized multi-period table extraction, discrete Q4 derivation, restatement provenance fixtures, `filed_at <= as_of` PIT filtering, and **`lxml>=6.1.3` XML XXE/DTD hardening** (`resolve_entities=False, no_network=True`) for Indian Ind-AS / BSE-NSE XBRL parsers. | Do **not** install for SEC feeds; build clean NSE/BSE authorized CSV & XBRL filing parsers using `edgartools` test-fixture discipline. |
| **`microsoft/qlib`** (`v0.9.8`) | **C** | MIT | **Reference Only (`qlib/data/pit.py`):** Mirror `<period_time, observe_time>` point-in-time collapse rules raising explicit errors on forward period access (`end_ws > 0`). | Never load Qlib `.bin` stores or legacy `pickle` artifacts inside the web API. |
| **`ml4t/diagnostic`** (`v0.2.1` PyPI / `0.3.0` main) | **B** | MIT (**pulls `arch` `NCSA`**) | Factor diagnostics behind **`FactorDiagnosticPort`** (**confined to separate optional research environment ONLY** — never core backend runtime): computes HAC IC (`analyze_signal`), quantile spreads, turnover, DSR, PBO, and FDR. | Disclose `arch>=7.2.0` (`NCSA` license) + `polars`/`pyarrow`/`scipy>=1.17.0`/`statsmodels`; pin exact release SHA/PyPI tag (`61` stars, pre-1.0); isolate from `[viz]` Windows PDF lifecycle; validate on `pandas==3.1.2` (`CI tests <=3.0.6`). |
| **`stefan-jansen/alphalens-reloaded`** (`0.5.1`) | **B** | Apache-2.0 | Optional compatibility fallback in isolated research env if standard Alphalens quantile tables are requested alongside `ml4t/diagnostic`. | Keep strictly in research env, never in core FastAPI `.venv`. |

- **Phase 4G-4 Verification Gates:**
  1. Strict PIT publication-lag regression tests confirming restated or post-period filings (`reported_at > bar_time`) are invisible to `oneil` and future value strategies (`buffett`, `graham`, `munger`, `lynch`, `greenblatt`).
  2. Fail-closed `UNAVAILABLE_DATA` verification whenever genuine institutional/EPS fields are absent (zero synthetic substitution).
  3. Separate-env `FactorDiagnosticPort` IC/quantile contract tests confirming causality on forward return horizons without contaminating core runtime dependencies.

---

### Future Research & Quantitative ML Milestones (Strictly Simulated / Paper-Only)
- **Core Capabilities Unlocked:** Non-overfitting parameter research, purged cross-validation, expanded exploratory technical features, and cross-sectional ML ranking inside strict offline/research boundaries.

| Candidate | Class | License | Integration Boundary & Role | Critical Implementation Safeguards |
| :--- | :---: | :--- | :--- | :--- |
| **`skfolio/skfolio`** (`CombinatorialPurgedCV`, `MultipleRandomizedCV`) | **B** | BSD-3-Clause (`Apache-2.0`/`MIT`/`SciPy` GCC-exc) | Upgrades purged/embargoed evaluation behind **`WalkForwardCVPort`** at **stateless rebalance boundaries only**. | Restrict non-chronological `CombinatorialPurgedCV` strictly to stateless cross-sectional/rebalance checks (never stateful equity/drawdown loops); enforce per-fold CA cutoffs & `Decimal` `ROUND_FLOOR`. |
| **`ml4t/diagnostic`** (`DSR`, `PBO`, `RAS`, `FDR`, `CombinatorialCV`) | **B** | MIT (**pulls `arch` `NCSA`**) | **Separate Optional Research Environment Only:** computes Deflated Sharpe Ratio (`nb_trials`), PBO, FDR, and stateless `CombinatorialCV` (`groups=symbol`). | Keep outside core FastAPI runtime (`NCSA` attribution + heavy deps + untrusted `[viz]` PDF issues); flag `overfitting_warning`; never claim profitability. |
| **`scikit-learn/scikit-learn`** (`1.10.0`) | **A** | BSD-3-Clause | **Sole Class A:** foundational cross-sectional feature scalers, regularizers (`Ridge`, `HistGradientBoosting`), fitted strictly inside train fold indices. | Zero `joblib`/`pickle` deserialization of untrusted external models; store model configs/parameters strictly as structured JSON. |
| **`optuna/optuna`** (`v5.1.0`) | **B** | MIT | Hyperparameter search (`TPE`, Pareto multi-objective, SQLAlchemy study log) operating strictly within train/inner-CV folds. | Enforce bounded `n_trials`; pass `study.trials_count` to isolated research DSR/PBO checks; never optimize against final holdout test dates. |
| **`xgboosted/pandas-ta-classic`** (`0.9.0` tag / `main`) | **B** | MIT | Pure-Python exploratory library (`0.9.0` declares `numpy>=2.0.0`, `pandas>=2.0.0`; unreleased `main` bumps to `numpy>=2.4.6`, `pandas>=3.1.0`; `[performance]` `numba>=0.68.1` caps `numpy<2.6`). | Audit each chosen indicator individually for zero look-ahead before graduating any rule into core `BaseStrategy`; validate in sandbox on `pandas==3.1.2`; never install `[backtest]` extra (pulls `vectorbt`, `backtesting`, `backtrader` `1.9.74.123` tag / `1.9.78.123` untagged HEAD). |
| **`microsoft/qlib`** (`v0.9.8`) | **C** | MIT | Optional isolated offline research sandbox (separate virtual env / Docker container only) for academic Alpha158 / LightGBM baselines. | Keep isolated from production FastAPI venv; keep `trusted=False` on artifact loaders; disable RL/PyTorch paths conflicting with `numpy>=2`. |

---

## 3. Dependency Hygiene & Installation Policy (For Future Implementation Phases)

When a future phase is explicitly approved for implementation:
1. **Three-Tier Environment Separation:**
   - **Core FastAPI Runtime (`backend/requirements.txt` / `requirements.lock`):** Minimal API, SQLAlchemy, Alembic, `Decimal` engine, and `httpx` broker REST adapters (zero Class B research/heavy libs).
   - **Conditional Analytics Group (`backend/requirements-research.txt`):** `pandas_market_calendars`, `pandera[pandas]`, `scikit-learn` (`Class A`), and `skfolio` (`Class B`) — installed **only after** passing the mandatory isolated sandbox compatibility gate.
   - **Separate Optional Diagnostic Virtualenv (`requirements-diagnostic-sandbox.txt`):** Confines **`ml4t/diagnostic`** (**`arch` `NCSA`** attribution-permissive license, `polars`, `pyarrow`, `scipy>=1.17.0`, `statsmodels`, no `[viz]` PDF stack) and optional `optuna`/`pandas-ta-classic` cleanly away from the FastAPI runtime.
2. **Mandatory Isolated Sandbox Compatibility Gate (Before Lockfile Changes):** Before adding any Class B candidate (`pandas_market_calendars`, `pandera`, `skfolio`, `PyPortfolioOpt`, `ml4t/diagnostic`), install and test it in a throwaway **Windows `Python 3.13.17` + `numpy==2.5.5` + `pandas==3.1.2` + `pydantic==2.14.4`** virtualenv reproducing exact production pins, verifying zero dependency conflicts, zero runtime import errors, and clean deprecation behavior.
3. **Transitive License & Metadata Gate:** Inspect resolved transitive wheels via PEP 639 `license_expression` / repository `LICENSE` files (never trusting null PyPI `license` fields). Allow purely permissive OSI source code (`MIT`, `BSD-*`, `Apache-2.0`, `ISC`; attribution-permissive `NCSA` permitted strictly in the isolated optional diagnostic env), while explicitly distinguishing GPL-covered Python/source code (banned) from separately licensed compiled runtime libraries inside prebuilt `scipy` wheels (`OpenBLAS` `BSD-3`, `libgfortran`/`libgcc` `GPL-3.0-or-later WITH GCC-exception-3.1`, `libquadmath` `LGPL-2.1-or-later` notices); reject `UNKNOWN` (`uuid==1.30`), `GPL-*`/`AGPL-*` source packages, `Commons Clause`, `YOLO`, `Non-Commercial`, missing `LICENSE`, and `[backtest]`/`[comparison]`/`[viz]` extras.
4. **Zero Core Coupling & Fail-Closed Safety:** Keep external libraries behind typed adapter boundaries (`ports`), preserve Light/Dark UI theme CSS consistency, require official exchange circulars before post-2026 calendar expansion, enforce **Phase 4G-2B** lawful market-data gates, and keep `live_order_routing_enabled() == False` permanently intact.
