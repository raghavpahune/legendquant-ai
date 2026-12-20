# LegendQuant AI — Open-Source Component Registry

**Audit Date:** 2026-12-19 UTC (Revised per Independent Quality Audit)  
**Scope:** Implementation-independent registry of 34 live-inspected open-source repositories evaluated for LegendQuant AI (`master`, baseline context `bee3a63`, Python `3.13.17`, `pandas 3.1.2`, `numpy 2.5.5`, `pydantic 2.14.4`).  
**Corrected Distribution:** **1 Class A, 12 Class B, 10 Class C, 11 Class D** (`34` total).  
**Compliance & Policy Guardrails:** Research and documentation only. No dependencies installed; no application code modified; live broker order routing remains permanently disabled (`is_paper = 1`); existing Light/Dark theme system preserved untouched.

---

## 1. Classification Rubric & Environment Constraints

### Classification Key
- **Class A — Strong Reuse Candidate:** Permissive OSI source license (`MIT`, `Apache-2.0`, `BSD-2/3-Clause`) across the Python package and its pure-Python/source dependencies (rejecting GPL-covered source packages, `AGPL`, `Commons Clause`, attribution-bearing licenses like `NCSA`, or ambiguous license metadata; note that prebuilt scientific wheels such as `scikit-learn`'s required `scipy>=1.12.0` dependency bundle separately licensed compiled runtime libraries — `OpenBLAS` `BSD-3-Clause`, `libgfortran`/`libgcc` `GPL-3.0-or-later WITH GCC-exception-3.1`, and `libquadmath` `LGPL-2.1-or-later` — which carry runtime attribution/notice requirements distinct from GPL source-code copyleft contagion), active maintenance in 2026, verified CI/runtime compatibility on Python 3.13 + NumPy 2.5.x / Pandas 3.1.x without data-coverage cliffs, clean architectural fit behind domain adapters, and high incremental value (`scikit-learn` only in this registry).
- **Class B — Conditional Candidate:** Permissive or attribution-permissive (`NCSA` for `arch` in isolated research envs) OSI license, requiring **mandatory gating** prior to adoption: isolated sandbox proof on `Python 3.13.17 + pandas==3.1.2 + numpy==2.5.5` where upstream CI pins `<=3.0.x`, domain override registries to cover upstream calendar cliffs/holidays, separate optional research virtualenvs, explicit `Decimal` `ROUND_FLOOR` conservation boundaries, or dense-panel survivorship/CA cutoff wrappers.
- **Class C — Research / Architecture Reference Only:** Valuable design specification, schema model, offline benchmark, or optional broker client SDK cleanly superseded for core REST ingestion by direct `httpx` adapters (to avoid heavyweight `.NET`/Rust runtimes, legacy Twisted/Python 3.7 dependency conflicts, `sdist`-only/`uuid` unknown-license wheels, or API surface bloat).
- **Class D — Reject:** Disqualified for platform integration due to restrictive/viral licensing (Commons Clause "Fair Code", AGPL-3.0, GPL-3.0+, non-OSI `YOLO`, Non-Commercial Personal License, missing `LICENSE` file, or transitive Commons Clause pull-in), dormant maintenance, or reliance on fragile/ToS-risk unofficial exchange scraping.

### Mandatory Implementation-Independent Integration Rules
Whether integrated into the **Antigravity** codebase (`bee3a63`+) or an alternate implementation stream (such as **GLM**):
1. **Fixed-Point Accounting Boundary:** No Class A or Class B library operating in IEEE-754 `float64` (`numpy`, `pandas`, `scipy`, `cvxpy`, `ta-lib`) may ever directly mutate cash balances, realized/unrealized P&L, order quantities, stop-loss prices, or DB ledger entries. Boundary adapters must convert validated scalar outputs back through explicit `Decimal` quantization (`ROUND_FLOOR` cash/share conservation prior to `approve_long_entry`) with finite checks (`NaN`/`Infinity` rejected fail-closed).
2. **Causal Anti-Lookahead & Sequential Integrity Boundary:** External vectorized engines or factor evaluators must receive time-sliced prefixes (`bar_time <= as_of`) or operate behind explicit embargo gaps (`ex_date > as_of` excluded; PIT `reported_at <= bar_time` enforced). Non-chronological resampling (`CombinatorialPurgedCV` / `CombinatorialCV`) must **never** drive path-dependent equity-curve or stateful daily drawdown engines.
3. **Provenance & Synthetic Isolation:** No data source (official or unofficial) may silently fall back to synthetic fixtures or mix adjusted/unadjusted OHLCV bars without explicit metadata tags.
4. **Live Trading Disabled & SDK Isolation:** Broker SDKs that bundle order-placement APIs (`pykiteconnect`, `upstox-python`) are **Class C** references deferred from core runtime scope; historical REST ingestion remains strictly on isolated read-only `httpx` facades (`live_disabled`).
5. **Software License vs. Market-Data Usage Rights Separation:** Open-source software licenses (MIT, Apache-2.0, BSD) govern **code only** and grant **zero rights** to NSE/BSE historical market data, delisted-company universes, corporate actions, or SEBI/Ind-AS filings. Personal single-user broker OAuth feeds do not permit multi-user commercial redistribution and omit delistings/PIT fundamentals. Phase 4G-3 and 4G-4 depend on a mandatory **Data Acquisition & Licensing Gate (`Phase 4G-2B`)** and must fail closed (`UNAVAILABLE_DATA`) without fabricating data or inventing post-2026 holidays.

---

## 2. Master Classification & Phase Mapping Matrix

> **Milestone Context:** In the Antigravity branch (`bee3a63`, `phase4g1b-risk-performance`), **Phase 4G-1B** (persisted IST daily risk sessions + pure-`Decimal` O(N) indicator optimization) has already shipped natively without new third-party dependencies. Component mappings to **Phase 4G-1B** below therefore apply as **validation/parity references** for Antigravity and as **direct build options** for any independent stream (e.g., GLM) implementing 4G-1B.

| # | Repository | Category | Latest Release / Tag | Verified Commit SHA (2026-12-19) | License | Class | Target Phase | Role / Disposition |
| :--- | :--- | :--- | :--- | :--- | :--- | :---: | :--- | :--- |
| 1 | `rsheftel/pandas_market_calendars` | Exchange Calendars | `v5.7.2` | `4d7203ee8f94345d74abd191eca4a066f4dd6d11` | MIT | **B** | 4G-2 | NSE/BSE base behind mandatory **persistent/versioned** Override Registry (`2026-12-25` cliff; 4 missing Sat sessions, weekend Muhurat & BSE Diwali fixes); `3.1.2` sandbox gate |
| 2 | `unionai-oss/pandera` | Ingestion & Validation | `v0.37.1` | `4f955173ef206b29de13b11301498a98ab7ee781` | MIT | **B** | 4G-2 | Declarative DataFrame schema & OHLCV gates; requires isolated `pandas==3.1.2` sandbox proof (CI tests `<=3.0.0`) |
| 3 | `ml4t/diagnostic` | Factor Research & WF/ML | `v0.2.1` (PyPI; `0.3.0` main) | `9e94401a8df000c4a6385bd7c794a5f6651f226b` | MIT (pulls `arch` NCSA) | **B** | 4G-4, Future (Research Env) | Confined to separate optional research env: IC/quantiles/DSR/PBO/FDR & CV; CI tests `pandas <=3.0.6` only |
| 4 | `skfolio/skfolio` | Portfolio Opt & Walk-Forward | `v1.17.11` | `fbd426f8b428ed7323be4921a704efdc071473be` | BSD-3-Clause (`Apache-2.0`/`MIT`/`SciPy` GCC-exc) | **B** | 4G-3, Future | MVO/HRP/HERC/NCO/CVaR + `WalkForward`/`CPCV` gated by survivorship mask, CA cutoff, Decimal rounding & sandbox check |
| 5 | `scikit-learn/scikit-learn` | Walk-Forward & Quant ML | `1.10.0` | `f1a7d9c526c9aef06718ec2269e55a8e10ea5c95` | BSD-3-Clause | **A** | 4G-3, Future | Sole Class A: `TimeSeriesSplit`, shrinkage covariance estimators, ML pipelines |
| 6 | `gerrymanoim/exchange_calendars` | Exchange Calendars | `4.13.4` | `eb6e13dbd430ab3dfc9770d19a419defa99b626f` | Apache-2.0 | **B** | 4G-2 | `XBOM` (BSE) & Saturday weekmask pattern (lacks `XNSE`; pulled via PMC) |
| 7 | `TA-Lib/ta-lib-python` | Core / Indicators | `v0.8.4` | `47f855c53b4174350a369e3bc4722f15a888ed29` | BSD-2-Clause | **B** | 4G-2, Future | Static Windows/Py3.13 C wheels; exploratory float64/oracle parity only |
| 8 | `xgboosted/pandas-ta-classic` | Indicators | `0.9.0` (tag) | `a9ca8b1737f53885da8b8c4e5705c695c7907a00` | MIT | **B** | Future | Pure-Python 300+ indicators: `0.9.0` (`numpy>=2.0.0`, `pandas>=2.0.0`) vs unreleased `main` (`numpy>=2.4.6`, `pandas>=3.1.0`); `[performance]` `numba` caps `numpy<2.6` |
| 9 | `stefan-jansen/alphalens-reloaded` | Factor Research | `0.5.1` | `a751d04527ca62f9f11e181652725496bf1cefbe` | Apache-2.0 | **B** | 4G-4 | Mature quantile/IC tearsheets (legacy; `ml4t/diagnostic` preferred) |
| 10 | `ml4t/backtest` | Backtesting & Execution | `v0.2.2` | `5b796f69eaf4e04164afa8e97ef04b558d7b0052` | MIT | **B** | 4G-1B, 4G-3 | Cross-engine execution parity oracle & fast exploratory Polars tests |
| 11 | `PyPortfolio/PyPortfolioOpt` | Portfolio Optimization | `v1.6.0` | `a6638d2e06dae6f444fd022cfd4b3c528902a85b` | MIT | **B** | 4G-3 | Clean Black-Litterman & EfficientFrontier (`skfolio` overlaps more broadly) |
| 12 | `stefan-jansen/empyrical-reloaded` | Risk Analytics | `0.7.3` | `b057c73e61a2f782786dd49fedfbe84c68a7a80d` | Apache-2.0 | **B** | 4G-1B, 4G-3 | Risk-metric parity checks (Sharpe/Sortino/Calmar/tail risk) |
| 13 | `optuna/optuna` | Walk-Forward & Quant ML | `v5.1.0` | `9fa7c90e431008144a828c90b4e09c5a347df06e` | MIT | **B** | Future | Train-only parameter search strictly gated by DSR/PBO overfitting checks |
| 14 | `zerodha/pykiteconnect` | Market-Data SDK | `v5.2.2` | `2f67c46ead6864425744abe5ec386979ee39c69f` | MIT (SDK only) | **C** | — | Superseded by `httpx` REST; pulls `autobahn[twisted]==19.11.2`; MIT SDK ≠ commercial market-data rights |
| 15 | `upstox/upstox-python` | Market-Data SDK | `v2.32.0` | `0516eb00c5081b6156ec75d762e49f0aa3305376` | MIT (SDK only; `uuid` UNKNOWN) | **C** | — | Superseded by `httpx` REST; `0` PyPI wheels (`sdist`-only) + `uuid==1.30`; V3 protobuf schema ref only |
| 16 | `microsoft/qlib` | Core / Quant ML | `v0.9.8` | `8a165037314818e6d6b93dc165841e5582063a74` | MIT | **C** | 4G-4, Future | Isolated offline ML sandbox & PIT `P` operator design pattern |
| 17 | `QuantConnect/Lean` | Core / Engine Reference | `18355` (`v2.4.0.1` rel) | `aac96bde548e0a0701dea1303ba5de56ec43834b` | Apache-2.0 | **C** | 4G-1B, 4G-2, 4G-3 | `.NET 10` spec reference: `Split`/`Dividend` decimals, map/factor files, India hours |
| 18 | `stefan-jansen/zipline-reloaded` | Universe & CA Reference | `3.2.2` | `bdf356fa8af4673a87fa9544d5e2040d826b78d8` | Apache-2.0 | **C** | 4G-2, 4G-3 | Schema blueprint (`[start_date, end_date]` ownership, `SQLiteAdjustmentWriter`); `<3.0` pandas blocker |
| 19 | `dgunning/edgartools` | PIT Fundamentals Reference | `v6.7.0` | `ed06deb98588aaa418d5ce8d5ce6aff87901dd0e` | MIT | **C** | 4G-4 | US SEC EDGAR only; reusable `filed <= as_of` PIT & restatement test pattern |
| 20 | `OpenBB-finance/OpenBB` (`openbq-org/OpenBB`) | Market-Data Platform | `openbb-v5.0.0` | `97d575ea360144bafb71e986040f27f9df5d6cef` | Apache-2.0 (`GH API: NOASSERTION`) | **C** | — | Heavy workspace/router stack duplicating LegendQuant API; lacks NSE/BSE feeds |
| 21 | `pmorissette/bt` | Portfolio Backtester | `v1.4.1` | `891501c86199a9979fddd324102993325159ffc8` | MIT | **C** | 4G-3 | Allocation-tree strategy composition prototype (`ffn`); non-OHLC-fill detail |
| 22 | `nautechsystems/nautilus_trader` | Execution Engine | `v2.0.0rc11` | `12245e880b28f78424d701d3775452bf8b463550` | LGPL-3.0 | **C** | — | High-frequency Rust architecture reference; excessive operational weight |
| 23 | `ranaroussi/quantstats` | Portfolio Analytics | `v0.0.86` | `d1a214fb906e76f974f45cdccf923b601c67a756` | Apache-2.0 | **C** | — | Offline notebook tearsheets only; hard `yfinance` dep & float64 discrepancies |
| 24 | `polakowo/vectorbt` | Core / Vectorized BT | `v1.2.2` | `16eae937db92ce990db544af5ac9434b1b1f4226` | Apache-2.0 + Commons Clause | **D** | — | Commercial-sale restriction ("Sell" banned); float64/Numba coupling |
| 25 | `mementum/backtrader` | Core / Event-Driven BT | `1.9.74.123` (tag) / `1.9.78.123` (HEAD source) | `b853d7c90b6721476eb5a5ea3135224e33db1f14` | GPL-3.0+ | **D** | — | Viral GPL-3.0+ license; dormant since Apr 2023; Py2/3 legacy metaclasses |
| 26 | `dcajasn/Riskfolio-Lib` | Portfolio Optimization | `7.4.1` (no git tag) | `344b899eb72e5636330647f08e3c5d88a8f71a84` | BSD-3-Clause (pulls `vectorbt`) | **D** | — | **Transitive trap:** declares hard dep `vectorbt>=0.28.0` (Commons Clause) + C++ build |
| 27 | `kernc/backtesting.py` | Backtesting Engine | `0.6.6` | `ca2e2611621e472542ba90f7243a1fa06a7d7108` | AGPL-3.0 | **D** | — | Viral network copyleft (AGPL-3.0); incompatible with web API backend |
| 28 | `angel-one/smartapi-python` | Market-Data SDK | `1.5.5` (no git tag) | `7f10dad8baad16c4c17d658818cfd574a90cbf53` | **Missing (`None`)** | **D** | — | No `LICENSE` file in repo; legacy deps; retain direct REST via `httpx` |
| 29 | `ranaroussi/yfinance` | Market Data Feed | `1.9.0` | `76a51077463d0d493fd11c6dfb5790d26c01f5c3` | Apache-2.0 | **D** | — | Yahoo ToS personal-use only; unofficial scraper; silent auto-adjust hazards |
| 30 | `jugaad-py/jugaad-data` | Indian Market Data | `0.37.4` (no git tag) | `0e8dc517201fd80ca542273f058fb56dfe04cab5` | Non-OSI (`YOLO`) | **D** | — | Non-standard `YOLO` license + brittle unofficial `nseindia.com` scraping |
| 31 | `BennyThadikaran/BseIndiaApi` | Indian Market Data | `v3.3.4` | `2a9645eaa6e8f4013892dadaab1da4ddf15bfcc8` | GPL-3.0 | **D** | — | GPL-3.0 copyleft + unofficial BSE website scraper |
| 32 | `pparesh25/NSE_BSE_Downloader` | Indian Market Data | `v1.2.1` | `1b0dcb011975edeaf5c5a3df6fd2044ad943c47c` | GPL-3.0 | **D** | — | GPL-3.0 + PySide6 GUI app (UDiFF Bhavcopy format reference only) |
| 33 | `aswinv90/indian-market-historical-data` | Historical Dataset | None | `47df9c738a19d0d4d71d63310afcc7b5fbc25125` | Non-Commercial Personal | **D** | — | Explicitly bans commercial/product redistribution; pulls `yfinance`/scraping |
| 34 | `bukosabino/ta` | Technical Indicators | `0.11.0` | `a890410710a6e483c9ba08da7f3dd5089e4b9dff` | MIT | **D** | — | Functional code untouched since Nov 2023; superseded by native/pandas-ta-classic |

---

## 3. Implementation-Independent Boundary Protocols

To keep Antigravity, GLM, or any future architecture decoupled from third-party internals, integrations must sit behind pure-domain `Protocol` / port contracts:

- **`ExchangeCalendarPort`**: `sessions_between(exchange: str, start: date, end: date) -> tuple[date, ...]`, `session_bounds_ist(exchange: str, session_date: date) -> tuple[datetime, datetime] | None`, and `max_verified_year` fail-closed guard (`2026`). Wraps `pandas_market_calendars` (`Class B`) behind the mandatory **persistent and versioned LegendQuant Exchange Session Override Registry** (durable DB/manifest storage recording circular version IDs and official NSE/BSE circular provenance) covering the `2026-12-25` cliff (circular verification only, never invented 2027 dates), all four Saturday sessions (`2024-01-20`, `2024-03-02`, `2024-05-18`, `2025-02-01`), weekend Muhurat (`2023-11-12`), BSE `bse.py` Diwali fixes (`2024-11-01`, `2025-10-21`), and `Asia/Calcutta` -> `Asia/Kolkata` normalization.
- **`BatchValidationGate`**: `validate_ohlcv_frame(df: pd.DataFrame, exchange: str) -> ValidationReport`. Uses `pandera` (`Class B`, gated by `pandas==3.1.2` sandbox validation) schema/monotonicity/range rules on batch imports before emitting immutable `Decimal` bars.
- **`FactorDiagnosticPort`**: `evaluate_factor(scores: pd.DataFrame, forward_prices: pd.DataFrame, horizon_days: tuple[int, ...]) -> FactorReport`. Runs strictly inside an **isolated optional research environment** (`ml4t/diagnostic`, `Class B`, pulling `arch` `NCSA`) without entering core FastAPI runtime or mutating strategy ledgers.
- **`AllocationOptimizerPort`**: `compute_target_weights(returns_matrix: pd.DataFrame, constraints: PortfolioConstraints) -> dict[str, Decimal]`. Runs `skfolio` / `PyPortfolioOpt` (`Class B`) estimators in `float64` behind dense-panel survivorship masking and per-fold CA cutoffs, normalizing outputs via `Decimal` `ROUND_FLOOR` cash/share conservation prior to central `approve_long_entry` risk checks.
- **`WalkForwardCVPort`**: `generate_purged_splits(dates: Sequence[date], embargo_bars: int, n_folds: int) -> list[SplitIndices]`. Maps chronological `skfolio.model_selection.WalkForward` (`Class B`) / `TimeSeriesSplit` (`scikit-learn`, `Class A`) onto exact bar timestamps; confines non-chronological `CombinatorialPurgedCV` / `CombinatorialCV` strictly to stateless factor/IC evaluation (`groups=symbol`).

---

## 4. Detailed Component Registry Cards

### A. Core 5 Quantitative Repositories Audited

#### A.1 `microsoft/qlib`
- **URL, Release/Tag & Commit SHA:** `https://github.com/microsoft/qlib` | Latest release `v0.9.8` (`2026-10-08`, tag `54355232463878d2eebb91fe0ee5fa7fa1f5976c`) | Verified `main` HEAD `8a165037314818e6d6b93dc165841e5582063a74` (`2026-12-07`, pushed `2026-12-09`) | Stars: `51,205`.
- **Classification & Target Phase:** **Class C (Research / Reference Only)** — **Phase 4G-4** (PIT reference pattern), **Future Research/ML** (isolated offline sandbox).
- **License & Commercial-Use:** **MIT License** (copyright Microsoft Corporation). Commercial use permitted; includes optional dependencies that may carry stricter constraints if enabled (`rl` extra).
- **Maintenance Status:** **Actively Maintained.** Active commits through Dec 2026 (`#2416`, `#2340`, `#2339`), automated R&D tooling (`RD-Agent` companion).
- **Technical Capabilities:** End-to-end AI quant pipeline: binary column-store `.bin` expression engine (`Alpha158`/`Alpha360`), `<period_time, observe_time>` PIT operator `P(ElemOperator)` in `qlib/data/pit.py` preventing negative future offsets (`end_ws > 0` raises `ValueError`), `mlflow` experiment recorder, LightGBM/PyTorch forecasting, and portfolio simulation (`Exchange` class using float32/float64 pandas/NumPy).
- **Dependency Requirements:** Heavy stack (`pyproject.toml`): `numpy`, `pandas>=1.1`, `mlflow<3.13`, `filelock>=3.16.0,<3.30`, `redis`, `pymongo`, `dill`, `lightgbm`, `gym`, `cvxpy`, `matplotlib`, `jupyter`, `pyarrow`, `pydantic-settings`, **Cython C++ extensions** (`qlib/data/_libs/rolling.pyx`, `expanding.pyx`). Classifiers explicitly declare up to Python `3.12` (Python 3.13/pandas 3.1 uncertified), and `[rl]` pins `numpy<2.0.0`.
- **Integration Complexity:** **High / Prohibitive** for core FastAPI runtime (demands `.bin` data conversion, C++ compilation, MongoDB/Redis/MLflow sidecars, float32 feature matrices).
- **Security Concerns:** Confirmed security advisories/fixes in Oct–Dec 2026 (`README.md`, `#2416`, `#2340`, `#2339`): `Recorder.load_object()` historically relied on unrestricted `pickle`/`dill` deserialization and YAML config arbitrary module execution, only recently guarded behind `RestrictedUnpickler` (`trusted=False` default). Never deserialize untrusted Qlib `.pkl` artifacts.
- **LegendQuant Overlap:** Multi-stock simulation (`research/engine.py`), indicator calculation, experiment persistence (`research_runs`), PIT contract boundary.
- **Missing Capability / Value:** Architectural blueprint for **Phase 4G-4** bitemporal PIT operators (`<period_time, observe_time>`) and **Future Quant ML** offline feature/model experimentation outside the transactional paper-trading core.

#### A.2 `polakowo/vectorbt`
- **URL, Release/Tag & Commit SHA:** `https://github.com/polakowo/vectorbt` | Latest release `v1.2.2` (`2026-11-28`) | Verified `master` HEAD `16eae937db92ce990db544af5ac9434b1b1f4226` | Stars: `10,227`.
- **Classification & Target Phase:** **Class D (Reject for Platform Integration)** — Formula reference only (e.g., DSR in `vectorbt/returns/metrics.py`).
- **License & Commercial-Use:** **Apache License 2.0 + Commons Clause License Condition v1.0 ("Fair Code")** (`LICENSE.md`). **Explicitly prohibits selling** or offering third-party SaaS/hosted/consulting products whose value derives substantially from VectorBT without a paid commercial VectorBT PRO license.
- **Maintenance Status:** **Actively Maintained** (`v1.2.2` pushed `2026-11-28`, optional `vectorbt-rust==1.2.2` kernel).
- **Technical Capabilities:** NumPy/Numba matrix-broadcasting backtester capable of sweeping large parameter grids, Plotly widgets, plus statistical overfitting helpers (`deflated_sharpe_ratio`, `approx_exp_max_sharpe`).
- **Dependency Requirements:** Python `>=3.11,<3.15`, `numpy>=2.4.6`, `pandas>=3.0.3,<4.0`, `scipy`, `numba>=0.66`, `plotly`, `scikit-learn`, `dill`, `requests`, `pytz`. Technically compatible with Python 3.13/pandas 3.1/numpy 2.5, **but legally blocked**.
- **Integration Complexity:** **Prohibitive (Legal) / Medium (Technical)** — float64 vectorized array assumptions diverge from LegendQuant's `Decimal` cash/slippage/CA continuity rules.
- **Security Concerns:** `dill` dependency; closed commercial upgrade funnel; Commons Clause risk voids commercial redistribution rights if compiled or imported inside backend services.
- **LegendQuant Overlap:** Multi-symbol backtesting and performance statistics.
- **Missing Capability / Value:** Overfitting/selection-bias statistics (DSR), which LegendQuant should obtain instead from MIT-licensed **`ml4t/diagnostic`** (Zero Commons Clause restriction).

#### A.3 `mementum/backtrader`
- **URL, Release/Tag & Commit SHA:** `https://github.com/mementum/backtrader` | Latest GitHub release tag `1.9.74.123` (`2019-05-30`); final untagged HEAD source commit `Version 1.9.78.123` (`2023-04-19`) | Verified `master` HEAD `b853d7c90b6721476eb5a5ea3135224e33db1f14` | Stars: `23,949`.
- **Classification & Target Phase:** **Class D (Reject)**.
- **License & Commercial-Use:** **GNU General Public License v3.0 or later (`GPL-3.0+`)** — strong copyleft license requiring derivative/combined backend distributions to be released under GPLv3+.
- **Maintenance Status:** **Dormant / Unmaintained.** No source commits since April 2023 (`pushed_at: 2024-08-19` metadata only); no PyPI modernization for Pandas 2/3 or Python 3.13.
- **Technical Capabilities:** Classic event-driven `Cerebro` bar-by-bar loop, broker fill simulator (`BackBroker`), analyzers (`DrawDown`).
- **Dependency Requirements:** Python 2/3-era `six`-like shims (`backtrader/utils/py3.py`), `matplotlib` plotting optional. Known friction under modern Python/Matplotlib/Pandas 3.x APIs.
- **Integration Complexity:** **High** (legacy metaclass `MetaParams` coupling, float64 internals).
- **Security Concerns:** Unpatched legacy dependency assumptions; no CI verification on Python 3.13+.
- **LegendQuant Overlap:** Event-driven paper simulation (`execution/paper/simulator.py`), position sizing, drawdown analyzer.
- **Missing Capability / Value:** None that aren't already better implemented natively in LegendQuant (`Decimal` + SQLAlchemy) or permissively in MIT `ml4t/backtest`.

#### A.4 `QuantConnect/Lean`
- **URL, Release/Tag & Commit SHA:** `https://github.com/QuantConnect/Lean` | Latest CI release tag `18355` (`2026-12-18`); latest semver tag `v2.4.0.1` | Verified `master` HEAD `aac96bde548e0a0701dea1303ba5de56ec43834b` | Stars: `23,093`.
- **Classification & Target Phase:** **Class C (Reference Architecture Only)** — **Phase 4G-1B, 4G-2, 4G-3**.
- **License & Commercial-Use:** **Apache License 2.0** (commercial-friendly; note separate broker plugins like `Lean.Brokerages.Zerodha` live in standalone repos).
- **Maintenance Status:** **Very Actively Maintained** (daily commits and numbered tags in Dec 2026).
- **Technical Capabilities:** Institutional event-driven engine written in **C# on `.NET 10.0`** (`TargetFramework: net10.0`) with Python.NET (`QuantConnect.pythonnet`) bridge. Verified files (`Common/Market.cs`, `Split.cs`, `Dividend.cs`, `LocalDiskFactorFileProvider.cs`, `LocalDiskMapFileProvider.cs`) use exact C# `decimal`, track `Permtick` identity transitions across ticker renames/delistings, separate raw prices from factor files, and include `Market.India` (`Equity-india-[*]` premarket `09:00–09:15`, regular `09:15–15:30`, postmarket `15:40–16:00`, plus 227 India holidays).
- **Dependency Requirements:** Full **.NET 10 SDK/CLR runtime**, `QuantConnect.pythonnet`, `MathNet.Numerics`, `NodaTime`, `QLNet`, Zip data storage layout. Heavy cross-language deployment mismatch for a pure Python 3.13 FastAPI app.
- **Integration Complexity:** **Prohibitive (Runtime Embedding) / Low (Pattern Extraction)**.
- **Security Concerns:** Note `Equity-india-[*]` in `market-hours-database.json` lists only ~5 static holidays/year (`2024–2026` had just 5–6 national holidays each vs ~15 actual NSE/BSE holidays!), omitting numerous SEBI/RBI state/festival closures and `timezone: null` at the entry level; do **not** treat LEAN's India holiday list as authoritative without NSE circulars!
- **LegendQuant Overlap:** `corporate_actions.py`, `market_data/calendar.py`, `research/engine.py`.
- **Missing Capability / Value:** Gold-standard **architecture blueprint** for **Phase 4G-3** `Permtick` ticker-history/delisting `MapFile` resolution and auxiliary factor storage.

#### A.5 `TA-Lib/ta-lib-python`
- **URL, Release/Tag & Commit SHA:** `https://github.com/TA-Lib/ta-lib-python` | Latest release `v0.8.4` (`2026-12-05`) | Verified `master` HEAD `47f855c53b4174350a369e3bc4722f15a888ed29` (`pushed_at: 2026-12-18`) | Stars: `12,551`.
- **Classification & Target Phase:** **Class B (Conditional Candidate)** — **Phase 4G-2 / Future Research Exploratory Parity**.
- **License & Commercial-Use:** **BSD 2-Clause License** (permissive; static/commercial redistribution allowed with copyright notice).
- **Maintenance Status:** **Actively Maintained.** Released `v0.8.4` in Dec 2026 with statically linked C library (`ta-lib` `0.8.4`) bundled directly inside binary wheels.
- **Technical Capabilities:** 200+ C-compiled technical indicators (`RSI`, `ATR`, `BBANDS`, `ADX`, `MACD`, 60+ CDL candlestick patterns), streaming 1-bar update API (`talib.stream`), and `UNSTABLE_AUTO_PREC_*` warmup calibration supporting NumPy, Pandas, and Polars inputs.
- **Dependency Requirements:** Python `>=3.9` (officially built/tested for Python `3.13` & `3.14` on **Windows x86_64/arm64**, Linux, macOS via `cibuildwheel`), requires only `numpy` (`2.x` compatible). Source builds verify `TA_LIB_C_SHA256` and invoke `cmake`.
- **Integration Complexity:** **Low** (binary PyPI wheels on Windows Python 3.13 require no compiler).
- **Security Concerns:** Native Cython/C extension boundary; handles arrays in `float64` (cannot compute exact `Decimal`, and `NaN` prefix semantics must be guarded before strategy evaluation).
- **LegendQuant Overlap:** `backend/app/strategies/indicators.py` (which already implements O(N) exact `Decimal` `SMA`, `RSI`, `ATR`, `Bollinger Z-score`, `Mansfield RS`, `rolling_high/low`).
- **Missing Capability / Value:** Fast `float64` parity oracle in unit/research benchmarks and broad candlestick/pattern indicator coverage for exploratory quantitative research (never replacing exact `Decimal` risk/order math).

---

### B. Domain 1 — NSE/BSE Exchange Calendars

#### B.1 `rsheftel/pandas_market_calendars`
- **URL, Release/Tag & Commit SHA:** `https://github.com/rsheftel/pandas_market_calendars` | Latest release `v5.7.2` (`2026-12-14`) | Verified `master` HEAD `4d7203ee8f94345d74abd191eca4a066f4dd6d11` (`pushed_at: 2026-12-17`) | Stars: `1,023`.
- **Classification & Target Phase:** **Class B (Conditional Candidate)** — **Phase 4G-2** (mandatory **persistent/versioned Override Registry** + sandbox gate prerequisite).
- **License & Commercial-Use:** **MIT License** (transitive dependency `exchange-calendars` is Apache-2.0; both permissive code licenses, conferring no market-data usage rights).
- **Maintenance Status:** **Very Actively Maintained.** Regular releases through Dec 2026 (`v5.7.0`–`v5.7.2`), `pandas 3.x` updates active.
- **Technical Capabilities:** Explicitly implements **`NSE` / `XNSE`** (`calendars/nse.py`, `holidays/nse.py`) with `1996–2026` historical NSE closed-day circulars (`45` holidays across `2024–2026` verified, ending **2026-12-25**), era-specific market hours (pre-2010 `09:55 IST` -> `09:15 IST`), special weekday **Muhurat** session overrides, historical outage annotations (`2021-02-24`), and **`BSE`** calendar (`calendars/bse.py`).
- **Dependency Requirements:** Python `>=3.10` (`3.13` targeted), `pandas>=2.3`, `exchange-calendars>=3.3`. **Isolated Sandbox Proof Required:** must be verified on Windows `Python 3.13.17 + pandas==3.1.2 + numpy==2.5.5` (noting pandas `3.1` `.weekday` `DeprecationWarning` potential) before `.venv` adoption.
- **Integration Complexity:** **Low–Medium.** Must sit behind `ExchangeCalendarPort` + the mandatory **persistent and versioned LegendQuant Exchange Session Override Registry** (durable DB/manifest storage recording immutable circular versions and official NSE/BSE circular provenance) normalizing `ZoneInfo("Asia/Calcutta")` -> `Asia/Kolkata` and failing closed past `max_verified_year` (`2026`) unless official NSE/BSE circulars are verified and persisted.
- **Security & Calendar Correctness Concerns:** Pure offline calendar definitions (no network requests). **Verified Calendar Gaps Requiring Mandatory Overrides:**
  1. **Dec 25, 2026 Coverage Cliff:** Both `pandas_market_calendars` and `exchange_calendars` define **zero 2027+ holidays**; never assume 2027 schedules are valid or invent 2027 holidays — fail closed past `max_verified_year` (`2026`) without official NSE/BSE circulars.
  2. **Saturday Special Sessions Missing in `nse.py`:** All four Saturday Budget/DR/live special sessions (**`2024-01-20`, `2024-03-02`, `2024-05-18`, `2025-02-01`**) are omitted due to the Mon–Fri weekmask.
  3. **Weekend Muhurat Sessions Excluded:** Sunday Diwali Muhurat (`2023-11-12`) cannot be represented without explicit override entries.
  4. **BSE Diwali Falsely Closed (`calendars/bse.py`):** `2024-11-01` and `2025-10-21` are excluded from `special_opens` / marked as closed holidays instead of Muhurat trading windows.
- **LegendQuant Overlap:** `backend/app/market_data/calendar.py` (`KNOWN_NSE_BSE_HOLIDAYS` limited static `2024–2026` sample set).
- **Missing Capability / Value:** 30-year (`1996–2026`) NSE exchange calendar, era open/close accuracy, and weekday Muhurat timing for **Phase 4G-2** missing-session & backfill verification.

#### B.2 `gerrymanoim/exchange_calendars`
- **URL, Release/Tag & Commit SHA:** `https://github.com/gerrymanoim/exchange_calendars` | Latest release `4.13.4` (`2026-11-29`) | Verified `master` HEAD `eb6e13dbd430ab3dfc9770d19a419defa99b626f` (`pushed_at: 2026-12-01`) | Stars: `700`.
- **Classification & Target Phase:** **Class B (Conditional Candidate)** — **Phase 4G-2**.
- **License & Commercial-Use:** **Apache License 2.0**.
- **Maintenance Status:** **Actively Maintained.** Released `4.13.4` Nov 2026 with `Pandas4Warning` fixes verified under `pandas 3.1`.
- **Technical Capabilities:** Fast binary-search UTC trading-minute index (`calendar_helpers.py`), provides **`XBOM`** (Bombay Stock Exchange, `1997–2026`, ending `2026-12-25`) using `PrecomputedExchangeCalendar` with **`47` closed holiday dates (`precomputed_bse_holidays` `2024–2026`)** plus **`2` Saturday `special_weekmasks` week tuples (`2024-01-20` and `2025-02-01`)** in `exchange_calendar_xbom.py` (omits `2026-01-15` Maharashtra Municipal Elections and exhibits Diwali anomalies; zero `2027+` holidays).
- **Dependency Requirements:** Python `>=3.10` (`3.13`, `pandas==3.1.1`, `numpy==2.5.5` verified in its `requirements.txt`), `tzdata`, `toolz`, `pyluach`, `korean_lunar_calendar`. Requires isolated `pandas==3.1.2` sandbox validation alongside `pandas_market_calendars`.
- **Integration Complexity:** **Low** (already installed transitively if `pandas_market_calendars` is adopted).
- **Security Concerns:** None (offline schedules). **Critical Gap:** Does **not** define `XNSE` (NSE calendar omitted directly), so `XBOM` alone cannot capture NSE-specific circulars/adhoc outages unless paired with `pandas_market_calendars`.
- **LegendQuant Overlap:** `backend/app/market_data/calendar.py`.
- **Missing Capability / Value:** `XBOM` Saturday special-session weekmask handling & fast intraday minute indexing if intraday NSE/BSE minutes are added in Phase 4G-2+.

---

### C. Domain 2 — Market-Data Ingestion, Validation & Provider SDKs

#### C.1 `unionai-oss/pandera`
- **URL, Release/Tag & Commit SHA:** `https://github.com/unionai-oss/pandera` | Latest release `v0.37.1` (`2026-12-17`) | Verified `main` HEAD `4f955173ef206b29de13b11301498a98ab7ee781` (`pushed_at: 2026-12-19`) | Stars: `4,569`.
- **Classification & Target Phase:** **Class B (Conditional Candidate)** — **Phase 4G-2** (after `pandas==3.1.2` sandbox validation).
- **License & Commercial-Use:** **MIT License**.
- **Maintenance Status:** **Very Actively Maintained** (frequent releases through Dec 2026, Python 3.13/3.14 support).
- **Technical Capabilities:** Declarative `DataFrameModel` / `DataFrameSchema` validation for Pandas & Polars: enforces required columns, monotonicity, uniqueness on `(symbol, timeframe, bar_time)`, finite value checks, `high >= max(open, close)` & `low <= min(open, close)` vectorized invariants, and row-level failure reports (`lazy=True`).
- **Dependency Requirements:** Lightweight core (`pydantic`, `packaging`, `typeguard`, `typing_inspect`) + `[pandas]` extra (`numpy>=1.24.4`, `pandas>=2.1.1`). **Verification Caveat:** upstream CI matrix tests `pandas 2.3.3` and `3.0.0` (not `3.1.2`); run isolated Windows `Python 3.13.17 + pandas==3.1.2 + numpy==2.5.5` validation before lockfile installation.
- **Integration Complexity:** **Low.** Validates bulk CSV/Parquet/backfill ingestion frames before rows enter `Decimal` conversion & DB persistence.
- **Security Concerns:** None (avoid optional `frictionless`/`pyspark` extras). Do not rely on Pandas `float64` coercion without validating string/Decimal representation first where sub-paise precision matters.
- **LegendQuant Overlap:** `backend/app/market_data/quality.py` (row-by-row checks).
- **Missing Capability / Value:** Vectorized bulk DataFrame validation with structured `failure_cases` error summaries during multi-thousand-row CSV/backfill ingestion (**Phase 4G-2**).

#### C.2 `zerodha/pykiteconnect`
- **URL, Release/Tag & Commit SHA:** `https://github.com/zerodha/pykiteconnect` | Latest release `v5.2.2` (`2026-09-15`) | Verified `master` HEAD `2f67c46ead6864425744abe5ec386979ee39c69f` | Stars: `1,349`.
- **Classification & Target Phase:** **Class C (Research / Architecture Reference Only)** — Deferred from runtime scope (REST stays on direct `httpx`).
- **License & Commercial-Use:** **MIT License** for the Python client code only. **Market-Data Rights Distinction:** Requires a paid Zerodha Kite Connect API subscription (`INR 500/month` personal/historical context verified in project docs) and single-user OAuth credentials; SDK access grants **no commercial redistribution rights**, no historical delisted-symbol universe, no canonical corporate-action adjustments, and no PIT fundamentals.
- **Maintenance Status:** **Maintained (Lightweight Packaging Gaps)** (`v5.2.2` Sep 2026, though `setup.py` retains Python `3.5–3.7` classifiers and `ci.yml` returns 404).
- **Technical Capabilities:** Official Kite Connect REST client + `KiteTicker` binary WebSocket streaming parser, plus live order APIs (must remain disabled).
- **Dependency Requirements:** Heavy legacy WebSocket stack in `setup.py`: **`autobahn[twisted]==19.11.2`**, `pyOpenSSL>=17.5.0`, `service_identity`, `six`, `requests`, `python-dateutil`. `autobahn[twisted]==19.11.2` introduces unacceptable Python 3.13 / Windows dependency conflict risk when REST is already clean.
- **Integration Complexity:** **Medium** (unnecessary dep conflicts for REST-only historical ingestion).
- **Security Concerns:** Exposes live `place_order`/`place_autoslice_order` methods on `KiteConnect` instance — violating fail-safe isolation if imported directly into execution services; handles `api_secret`/`access_token` requiring strict redaction.
- **LegendQuant Overlap:** `KiteConnectProvider` in `backend/app/market_data/providers.py` (already uses clean `httpx` REST calls without Twisted/live-order imports).
- **Missing Capability / Value:** Binary WebSocket packet decoder (`KiteTicker`) only if real-time streaming quotes are ever approved outside order routing.

#### C.3 `upstox/upstox-python`
- **URL, Release/Tag & Commit SHA:** `https://github.com/upstox/upstox-python` | Latest release `v2.32.0` (`2026-12-11`) | Verified `master` HEAD `0516eb00c5081b6156ec75d762e49f0aa3305376` | Stars: `193`.
- **Classification & Target Phase:** **Class C (Research / Architecture Reference Only)** — Deferred from runtime scope (REST stays on direct `httpx`; V3 protobuf schema reference only).
- **License & Commercial-Use:** **MIT License** for the Python SDK code only (**Warning:** PyPI `upstox-python-sdk==2.32.0` pulls **`uuid==1.30`** carrying PyPI **`license: "UNKNOWN"`**). **Market-Data Rights Distinction:** Requires active Upstox developer app & daily single-user OAuth access token; conveys **no commercial market-data redistribution rights**, no delisted history, no CA ledger, and no PIT fundamentals.
- **Maintenance Status:** **Actively Maintained** (`v2.32.0` Dec 2026 CAS 2.0/MarketDataFeedV3 updates).
- **Technical Capabilities:** Swagger-codegen Python REST wrapper + generated Protobuf `MarketDataFeedV3` WebSocket schema.
- **Dependency Requirements:** PyPI `upstox-python-sdk==2.32.0` distributes **0 binary wheels (`sdist`-only)** and depends on `urllib3`, `six>=1.10`, `certifi`, `python-dateutil`, `websocket-client`, `uuid==1.30` (`UNKNOWN` license, redundant vs stdlib `uuid`), `protobuf`.
- **Integration Complexity:** **Low–Medium.**
- **Security Concerns:** Bundles `OrderApiV3` / sandbox live-order endpoints; must never be exposed to strategy or execution paths while live trading is disabled.
- **LegendQuant Overlap:** `UpstoxProvider` in `backend/app/market_data/providers.py` (already calls Upstox v3 historical candle REST API via `httpx`).
- **Missing Capability / Value:** Pre-compiled `MarketDataFeedV3` protobuf bindings if live WebSocket market data streaming is added later.

#### C.4 `angel-one/smartapi-python`
- **URL, Release/Tag & Commit SHA:** `https://github.com/angel-one/smartapi-python` | No Git releases/tags (`setup.py` `version="1.5.5"`) | Verified `main` HEAD `7f10dad8baad16c4c17d658818cfd574a90cbf53` (`2025-05-27`) | Stars: `178`.
- **Classification & Target Phase:** **Class D (Reject SDK dependency)**.
- **License & Commercial-Use:** **MISSING (`None` / No `LICENSE` file in repository).** Absent an explicit license grant, redistribution/bundling carries default copyright ambiguity.
- **Maintenance Status:** **Slow / Stale** (no commits since May 2025; legacy `setup.py` classifiers up to Python 3.7).
- **Technical Capabilities:** REST + WebSocket client + TOTP login wrapper (`placeOrder` mixed alongside `getCandleData`).
- **Dependency Requirements:** Unpinned/legacy README mentions `pyotp`, `logzero`, `websocket-client`, `pycryptodome`, `six`.
- **Integration Complexity:** **Unjustified.**
- **Security Concerns:** Missing license grant + `logzero` unredacted logging hazard + hardcoded TOTP/PIN handshake flows if used directly.
- **LegendQuant Overlap:** `AngelOneSmartApiProvider` in `backend/app/market_data/providers.py` (already cleanly implements JWT + `httpx` historical REST without this SDK).
- **Missing Capability / Value:** None — direct `httpx` adapter is cleaner, safer, and avoids unlicensed third-party SDK code.

#### C.5 `ranaroussi/yfinance`
- **URL, Release/Tag & Commit SHA:** `https://github.com/ranaroussi/yfinance` | Latest release `1.9.0` (`2026-12-17`) | Verified `main` HEAD `76a51077463d0d493fd11c6dfb5790d26c01f5c3` (`pushed_at: 2026-12-19`) | Stars: `26,204`.
- **Classification & Target Phase:** **Class D (Reject for Canonical Market Data)**.
- **License & Commercial-Use:** **Apache-2.0** for code, **BUT README explicitly warns Yahoo Finance data API is unofficial and intended for personal/non-commercial use only** under Yahoo Terms of Use.
- **Maintenance Status:** **Very Actively Maintained** (`1.9.0` Dec 2026), constantly patching anti-bot endpoints (`curl_cffi>=0.17`).
- **Technical Capabilities:** Unofficial Yahoo `.NS`/`.BO` OHLCV, split/dividend series, basic snapshot fundamentals, auto-adjust by default (`auto_adjust=True`).
- **Dependency Requirements:** `beautifulsoup4`, `curl_cffi>=0.17`, `lxml`, `peewee`, `websockets`, `protobuf`, `pandas`, `numpy`.
- **Integration Complexity:** **Low** technically, **High** operationally/legally.
- **Security & Data Integrity Concerns:** Unofficial TLS-impersonation scraping (`curl_cffi`), frequent Yahoo endpoint breaks, undocumented historical split/dividend revisions silently rewriting past closes, missing delisted NSE/BSE symbols (severe survivorship bias), and personal-use-only ToS blocker.
- **LegendQuant Overlap:** `providers.py` (`HistoricalCsvProvider` / licensed broker feeds).
- **Missing Capability / Value:** None acceptable for production/canonical NSE-BSE records; reject to preserve provenance & Terms-of-Use compliance.

#### C.6 `OpenBB-finance/OpenBB` (`openbq-org/OpenBB`)
- **URL, Release/Tag & Commit SHA:** `https://github.com/OpenBB-finance/OpenBB` (canonical GitHub API redirect: `https://github.com/openbq-org/OpenBB`) | Latest release `openbb-v5.0.0` (`2026-09-30`) | Verified `develop` HEAD `97d575ea360144bafb71e986040f27f9df5d6cef` (`pushed_at: 2026-11-29`) | Stars: `76,576`.
- **Classification & Target Phase:** **Class C (Architecture Reference Only)**.
- **License & Commercial-Use:** **Apache License 2.0** (declared in `openbb_platform/pyproject.toml`, `LICENSE`, and PyPI `openbb==5.0.0`; **note:** GitHub repository API reports SPDX `NOASSERTION`, and enterprise "OpenBB Workspace" remains a separate commercial product).
- **Maintenance Status:** **Very Actively Maintained** (v5.0 release Sep 2026, active commits Nov 2026).
- **Technical Capabilities:** Heavy multi-provider Open Data Platform aggregating `openbb-core`, Flask/FastAPI API server (`openbb-platform-api`), CLI, MCP server, Fama-French/FRED/SEC/NASDAQ/TMX fetchers.
- **Dependency Requirements:** Massive monorepo dependency tree (`openbb-core`, `openbb-platform-api`, `openbb-charting[pywry]`, `openbb-sec`, `openbb-fred`, etc., Python `>=3.11.5`).
- **Integration Complexity:** **Prohibitive.** Duplicates LegendQuant's entire FastAPI router & provider registry layer with 20+ unwanted US/macro provider extensions and zero native Indian NSE/BSE broker OHLCV adapters.
- **Security Concerns:** Pulls an enormous third-party plugin surface into the web API process.
- **LegendQuant Overlap:** FastAPI platform shell, provider normalization registry, charting/UI data contract.
- **Missing Capability / Value:** Multi-provider response normalization (`OBBject`) design reference only.

#### C.7 `jugaad-py/jugaad-data`
- **URL, Release/Tag & Commit SHA:** `https://github.com/jugaad-py/jugaad-data` | No Git releases/tags (`pyproject.toml` `version="0.37.4"`) | Verified `master` HEAD `0e8dc517201fd80ca542273f058fb56dfe04cab5` (`2026-11-21`) | Stars: `612`.
- **Classification & Target Phase:** **Class D (Reject)**.
- **License & Commercial-Use:** **Non-OSI `YOLO` license** (`license = {text = "YOLO"}` in `pyproject.toml`) — unclear copyright/warranty/indemnification protection for commercial/production software.
- **Maintenance Status:** **Intermittently Maintained** (`0.37.4` Nov 2026).
- **Technical Capabilities:** Scrapes `nseindia.com` cookies/JSON endpoints for stock/index/F&O history, live quotes, Bhavcopy, RBI rates, AMFI NAVs.
- **Dependency Requirements:** `requests`, `click`, `appdirs`, `beautifulsoup4`, `lxml`, `brotli`.
- **Integration Complexity:** **Low**, **Unreliable**.
- **Security & ToS Concerns:** NSE India's website Terms of Use restrict automated scraping; protected behind Akamai/Cloudflare WAF causing HTTP `403` / session-cookie breakages without SLA; non-OSI license ambiguity.
- **LegendQuant Overlap:** `providers.py`.
- **Missing Capability / Value:** Must NOT be integrated; users wanting NSE Bhavcopy EOD data should export/acquire authorized exchange data and import via validated local CSV.

#### C.8 `BennyThadikaran/BseIndiaApi`
- **URL, Release/Tag & Commit SHA:** `https://github.com/BennyThadikaran/BseIndiaApi` | Latest release `v3.3.4` (`2026-10-17`) | Verified `main` HEAD `2a9645eaa6e8f4013892dadaab1da4ddf15bfcc8` | Stars: `93`.
- **Classification & Target Phase:** **Class D (Reject)**.
- **License & Commercial-Use:** **GNU General Public License v3.0 (`GPL-3.0`)** — viral copyleft incompatible with permissive/proprietary distribution.
- **Maintenance Status:** **Maintained** (`v3.3.4` Oct 2026).
- **Technical Capabilities:** Unofficial BSE website wrapper querying scrip codes, quotes, announcements, and corporate actions (`bse.actions()`).
- **Dependency Requirements:** `mthrottle>=0.0.1`, `requests>=2.31` (Python `>=3.8`, `3.13` classifier listed).
- **Integration Complexity:** **Low**.
- **Security & ToS Concerns:** GPL-3.0 viral contagion + unofficial BSE website endpoints prone to WAF blocks/schema breakage.
- **LegendQuant Overlap:** `providers.py`, corporate actions catalog ingestion.
- **Missing Capability / Value:** Rejected on GPL-3.0 + unofficial scraping grounds.

#### C.9 `pparesh25/NSE_BSE_Downloader`
- **URL, Release/Tag & Commit SHA:** `https://github.com/pparesh25/NSE_BSE_Downloader` | Latest release `v1.2.1` (`2026-09-16`) | Verified `main` HEAD `1b0dcb011975edeaf5c5a3df6fd2044ad943c47c` | Stars: `10`.
- **Classification & Target Phase:** **Class D (Reject codebase)** — NSE UDiFF era-schema note only.
- **License & Commercial-Use:** **GNU General Public License v3.0 (`GPL-3.0`)**.
- **Maintenance Status:** **Maintained** (`v1.2.1` Sep 2026).
- **Technical Capabilities:** Standalone **PySide6 desktop GUI application** downloading NSE/BSE Bhavcopy files, converting legacy vs post-July-2024 UDiFF formats, plus delivery volume & CA export.
- **Dependency Requirements:** Heavy desktop GUI stack (`PySide6>=6.6,<6.12`, `aiohttp`, `pandas<3`, `psutil`, `pyyaml`, `setproctitle`).
- **Integration Complexity:** **Prohibitive** (standalone Qt desktop app + GPL-3.0 + `pandas<3`).
- **Security & ToS Concerns:** GPL-3.0 copyleft; direct exchange web fetching subject to rate/ToS constraints.
- **LegendQuant Overlap:** `HistoricalCsvProvider`, CA normalization.
- **Missing Capability / Value:** Codebase rejected; domain observation on NSE's **2024-07-08 UDiFF Bhavcopy format shift** is useful solely as a CSV schema specification note if users import exported Bhavcopy CSVs.

#### C.10 `aswinv90/indian-market-historical-data`
- **URL, Release/Tag & Commit SHA:** `https://github.com/aswinv90/indian-market-historical-data` | No releases/tags | Verified `main` HEAD `47df9c738a19d0d4d71d63310afcc7b5fbc25125` (`2026-12-18`) | Stars: `13`.
- **Classification & Target Phase:** **Class D (Reject)**.
- **License & Commercial-Use:** **Custom Non-Commercial Research and Personal Use License (`LICENSE`)** — explicitly forbids *"incorporating into paid products or proprietary services, redistributing as part of a commercial offering, or operating commercial automated trading systems"*.
- **Maintenance Status:** **Automated Daily GitHub Actions Updates** (Dec 2026).
- **Technical Capabilities:** Git-hosted Parquet/CSV dumps covering 2,577 NSE stocks, 4,401 BSE stocks, indices, and 43,986 corporate actions.
- **Dependency Requirements:** Upstream fetchers pin `yfinance==1.8.0`, `curl_cffi==0.17.0`, `beautifulsoup4==4.15.0`, `pandas==3.1.2`.
- **Integration Complexity:** **Low** technically, **Blocked legally/provenance-wise**.
- **Security & Integrity Concerns:** Upstream relies on `yfinance` + web scraping rather than audited official exchange distribution licenses; no independent audit SLA on corporate-action completeness or survivorship accuracy; strict non-commercial license blocks platform bundling.
- **LegendQuant Overlap:** Historical market-data & corporate-action tables.
- **Missing Capability / Value:** Rejected — real exchange history in LegendQuant must come from user-supplied licensed CSVs or authorized broker feeds (`historical_csv`, `kite_connect`, `upstox`, `angel_one`).

---

### D. Domain 3 — Corporate Actions & Survivorship-Free Historical Universes

#### D.1 `stefan-jansen/zipline-reloaded`
- **URL, Release/Tag & Commit SHA:** `https://github.com/stefan-jansen/zipline-reloaded` | Latest release `3.2.2` (`2026-12-02`) | Verified `main` HEAD `bdf356fa8af4673a87fa9544d5e2040d826b78d8` (`pushed_at: 2026-12-14`) | Stars: `2,048`.
- **Classification & Target Phase:** **Class C (Architecture Reference Only)** — **Phase 4G-2 & 4G-3**.
- **License & Commercial-Use:** **Apache License 2.0**.
- **Maintenance Status:** **Maintained (Bug/Compat Mode).** Maintainer README explicitly advises evaluating successor **`ml4t/backtest`** for new projects.
- **Technical Capabilities:** Quantopian's mature backtesting/Pipeline architecture: **`assets.py`** models immutable equity lifetimes (`start_date`, `end_date`, `first_traded`, `auto_close_date`) plus **`OwnershipPeriod`** to prevent survivorship bias and symbol-reuse collisions; **`adjustments.py`** (`SQLiteAdjustmentWriter`/`Reader`) models `splits`, `dividends`, `mergers`, `stock_dividend_payouts`, and rolling window adjustment multipliers.
- **Dependency Requirements:** Explicitly caps **`pandas>=1.5.3,<3.0`** in `pyproject.toml` (incompatible with LegendQuant's `pandas==3.1.2`), builds **13 Cython extensions** (`setup.py`), requires `bcolz-zipline`, `tables`, `h5py`, `lru-dict`, `exchange-calendars`, `empyrical-reloaded`.
- **Integration Complexity:** **High / Blocked** (`pandas<3.0` conflict + `bcolz`/Cython runtime architecture).
- **Security Concerns:** Legacy `bcolz`/HDF5 binary format assumptions and `float64` pricing pipelines.
- **LegendQuant Overlap:** `corporate_actions.py`, `research/engine.py`, `Instrument` model (`models/tables.py`).
- **Missing Capability / Value:** Canonical SQL schema blueprint for **Phase 4G-3** (`asset_lifetimes` / `symbol_ownership_periods` + merger/delisting auto-close liquidation semantics) and reference verification of LegendQuant's `Decimal` corporate-action engine.

*(Also cross-reference **`QuantConnect/Lean`** (`Class C`, Section A.4) for `Permtick` map files, factor files, `Split.cs`, and `Dividend.cs`.)*

---

### E. Domain 4 — Point-in-Time Fundamentals

#### E.1 `dgunning/edgartools`
- **URL, Release/Tag & Commit SHA:** `https://github.com/dgunning/edgartools` | Latest release `v6.7.0` (`2026-12-17`) | Verified `main` HEAD `ed06deb98588aaa418d5ce8d5ce6aff87901dd0e` (`pushed_at: 2026-12-18`) | Stars: `2,984`.
- **Classification & Target Phase:** **Class C (Architecture Reference Only)** — **Phase 4G-4**.
- **License & Commercial-Use:** **MIT License**.
- **Maintenance Status:** **Very Actively Maintained** (`v6.7.0` Dec 2026).
- **Technical Capabilities:** US SEC EDGAR XBRL statement extraction, standardized income/balance/cashflow normalization, discrete Q4 derivation from annual 10-K minus Q1–Q3 10-Q, Form 13F institutional holdings parsing, and restatement fixture provenance tests with `filed` acceptance timestamps (`filed <= as_of`).
- **Dependency Requirements:** Python `>=3.11` (`3.13`), `httpx2>=2.13.1,<3`, `pandas>=2.2.2` (*note in `pyproject.toml`: `pandas 3 stays optional until 7.0`*), `lxml>=6.1.3`, `pyarrow`, `pyrate-limiter`, `truststore`.
- **Integration Complexity:** **Inapplicable directly** (US SEC EDGAR XBRL domain only; NSE/BSE use Ind-AS/MCA XBRL taxonomies & SEBI shareholding patterns).
- **Security Concerns:** Pulls `httpx2` fork alongside SEC HTTP cache; XML parsers (`lxml>=6.1.3`) explicitly disable DTD external entity loading (`XXE` mitigation pattern worth mirroring for future Indian XBRL parsers!).
- **LegendQuant Overlap:** `FundamentalSnapshot` dataclass in `backend/app/strategies/framework.py` and `oneil.py` `reported_at <= bar_time` guard.
- **Missing Capability / Value:** Gold-standard **Phase 4G-4 blueprint** for: (a) bitemporal `fiscal_period_end` vs `reported_at` publication gating, (b) restatement/revision fixture testing, (c) discrete Q4 arithmetic, and (d) safe `lxml>=6.1.3` XML/XBRL hardening when LegendQuant builds an Indian NSE/BSE filing ingestion parser.

*(Also cross-reference **`microsoft/qlib`** `qlib/data/pit.py` (`Class C`, Section A.1) for `<period_time, observe_time>` point-in-time collapse indexing.)*

---

### F. Domain 5 — Technical Indicators & Factor Research

#### F.1 `ml4t/diagnostic`
- **URL, Release/Tag & Commit SHA:** `https://github.com/ml4t/diagnostic` | Latest release `v0.2.1` on PyPI (`2026-11-13`, `166b2a8c`; `__version__ = "0.3.0"` on `main`, while `ml4t/backtest` CI pins `0.1.4`) | Verified `main` HEAD `9e94401a8df000c4a6385bd7c794a5f6651f226b` (`pushed_at: 2026-12-14`) | Stars: `61`.
- **Classification & Target Phase:** **Class B (Conditional Candidate — Separate Optional Research Environment Only)** — **Phase 4G-4 & Future Research/ML**.
- **License & Commercial-Use:** **MIT License** (copyright Stefan Jansen); **Transitive License Disclosure:** pulls **`arch>=7.2.0` (`arch==9.0.0`)** under the **University of Illinois / `NCSA` Open Source License** (attribution-permissive OSI license; requires attribution compliance and exclusion from strict MIT/Apache-only core backend lockfiles unless approved).
- **Maintenance Status:** **Actively Maintained (Pre-1.0, `61` Stars)** (Dec 2026 commits aligning Deflated Sharpe Ratio with Bailey–López de Prado updates; explicit successor to `alphalens-reloaded` & `empyrical-reloaded`).
- **Technical Capabilities:** Signal diagnostics (`analyze_signal` with HAC-adjusted Information Coefficient, quantile spreads, turnover, forward periods), **multiple-testing & overfitting guards** (Deflated Sharpe Ratio / DSR, Probability of Backtest Overfitting / PBO, Rademacher Anti-Serum / RAS, False Discovery Rate / FDR), and calendar-aware **`WalkForwardCV`** & **`CombinatorialCV`**.
- **Dependency Requirements:** Python `>=3.12,<3.16`, heavy core analytics stack (`polars>=1.36.1`, `pandas>=2.0.0`, `pyarrow>=14.0.0`, `numpy>=1.24.0`, `scipy>=1.17.0`, `scikit-learn>=1.3.0`, `statsmodels`, `pydantic>=2.13.4`, `pandas_market_calendars>=4.0.0`, **`arch>=7.2.0`**). **CI Compatibility Gap:** Upstream CI tests `pandas 2.3.3` and `3.0.6` — **untested on `pandas==3.1.2`**; note Windows `[viz]` PDF generation lifecycle test (`windows-pdf-lifecycle`).
- **Integration Complexity:** **Medium.** Must be confined to a **separate optional research virtualenv** (never installed in the core FastAPI production backend), communicating via `FactorDiagnosticPort` with quantized `Decimal` reporting outputs.
- **Security & Causality Concerns:** Confine `[viz]` / `jinja2` HTML/PDF exports out of API runtime (`windows-pdf-lifecycle` Windows PDF issues); **never** pass non-chronological `CombinatorialCV` splits into stateful path-dependent backtest/drawdown loops (`WalkForwardCV` or stateless `groups=symbol` IC only); pin immutable release SHA/PyPI tag rather than tracking unpinned `0.3.0` `main`.
- **LegendQuant Overlap:** Multi-strategy comparison & overfitting warnings (`research/engine.py`).
- **Missing Capability / Value:** Rigorous cross-sectional factor IC/decile validation for `oneil` / `quant_multifactor` (**Phase 4G-4** after PIT data gate) and formal **DSR / PBO multiple-testing anti-overfitting telemetry** (**Future Research/ML**).

#### F.2 `xgboosted/pandas-ta-classic`
- **URL, Release/Tag & Commit SHA:** `https://github.com/xgboosted/pandas-ta-classic` | Latest release `0.9.0` (`2026-10-28`) | Verified `main` HEAD `a9ca8b1737f53885da8b8c4e5705c695c7907a00` (`pushed_at: 2026-12-19`) | Stars: `505`.
- **Classification & Target Phase:** **Class B (Conditional Candidate)** — Future Research exploratory indicators.
- **License & Commercial-Use:** **MIT License** (clean continuation fork after original `twopirllc/pandas-ta` was archived/removed; note PyPI `license` metadata field returns `null` under PEP 639, requiring SPDX `license_expression` / repo `LICENSE` verification).
- **Maintenance Status:** **Very Actively Maintained** (commits Dec 19, 2026; native CI parity tests against `TA-Lib >= 0.8.3`).
- **Technical Capabilities:** 240 indicators + 62 native pure-Python candlestick patterns (`300` unique, no C compiler required), optional `numba` acceleration, zero dependency bloat in base install.
- **Dependency Requirements:** Python `>=3.11`; **Release vs. `main` Distinction:** PyPI/tag **`0.9.0`** declares `numpy>=2.0.0`, `pandas>=2.0.0` (only **unreleased `main`** `a9ca8b17` bumps bounds to `numpy>=2.4.6`, `pandas>=3.1.0`), and optional `[performance]` extra `numba>=0.68.1` caps **`numpy<2.6`**. Never install `[backtest]` extra (pulls `vectorbt`, `backtesting`, `backtrader`).
- **Integration Complexity:** **Low** (install base package only, never `[backtest]`; verify `pandas==3.1.2` in isolated sandbox first).
- **Security Concerns:** Lookahead audit required per indicator before production rules: verify specific indicators (e.g., certain peak/zigzag/centered oscillators) are strictly causal when called step-by-step. Operates in `float64`.
- **LegendQuant Overlap:** `backend/app/strategies/indicators.py` (`Decimal` causal core).
- **Missing Capability / Value:** Pure-Python 300-indicator research catalog (`CDL`, Ichimoku, Keltner, SuperTrend, OBV variants) for future legend strategies without C compilation issues.

#### F.3 `stefan-jansen/alphalens-reloaded`
- **URL, Release/Tag & Commit SHA:** `https://github.com/stefan-jansen/alphalens-reloaded` | Latest release `0.5.1` (`2026-10-26`) | Verified `main` HEAD `a751d04527ca62f9f11e181652725496bf1cefbe` (`pushed_at: 2026-12-15`) | Stars: `715`.
- **Classification & Target Phase:** **Class B (Conditional Candidate)** — Phase 4G-4 (superseded for new workflows by `ml4t/diagnostic`).
- **License & Commercial-Use:** **Apache License 2.0**.
- **Maintenance Status:** **Bug/Compat Maintenance Only** (`0.5.1`, Dec 2026 commits; README directs new development to `ml4t/diagnostic`).
- **Technical Capabilities:** Mature factor IC, quantile/decile returns, group-by-sector analysis, holiday-aware forward return alignment (`PR #74`).
- **Dependency Requirements:** Python `3.11–3.15`, `pandas >=1.5,<4.0`, `numpy >=1.26`, pulls `matplotlib`, `seaborn`, `statsmodels`, `IPython`, `empyrical-reloaded>=0.5.7`.
- **Integration Complexity:** **Low–Medium** (`IPython`/plotting heavy dependencies for a headless FastAPI server).
- **Security Concerns:** Heavy interactive notebook transitive graph (`IPython`).
- **LegendQuant Overlap:** Multi-factor scoring/research validation (`research/scanner.py`).
- **Missing Capability / Value:** Proven factor quantile/turnover sanity reference; pick `ml4t/diagnostic` over `alphalens-reloaded` for clean headless APIs unless legacy Alphalens tearsheets are specifically desired.

#### F.4 `bukosabino/ta`
- **URL, Release/Tag & Commit SHA:** `https://github.com/bukosabino/ta` | Latest release `0.11.0` (`2023-11-02`) | Verified `master` HEAD `a890410710a6e483c9ba08da7f3dd5089e4b9dff` (`2026-03-18` README only) | Stars: `5,286`.
- **Classification & Target Phase:** **Class D (Reject)**.
- **License & Commercial-Use:** **MIT License**.
- **Maintenance Status:** **Nearly Dormant.** Core indicator code untouched since Nov 2023; still lists Python 3.6–3.7 classifiers and `distutils.core`.
- **Technical Capabilities:** 43 basic Pandas/NumPy technical indicators (`ADX`, `ATR`, `Bollinger`, `OBV`, `RSI`, etc.).
- **Dependency Requirements:** `numpy`, `pandas` (`setup.py` still imports `distutils.core`, removed in stdlib Python 3.12+ unless `setuptools` shims it!).
- **Integration Complexity:** **Low** (superseded).
- **Security / Quality Concerns:** `distutils.core` import breaks raw PEP-517 builds without setuptools fallback; float64-only; 0 additions to what LegendQuant + `pandas-ta-classic` / `TA-Lib` already provide better.
- **LegendQuant Overlap:** Fully overlapped by `backend/app/strategies/indicators.py`.
- **Missing Capability / Value:** None.

---

### G. Domain 6 — Backtesting & Execution Simulation

#### G.1 `ml4t/backtest`
- **URL, Release/Tag & Commit SHA:** `https://github.com/ml4t/backtest` | Latest release `v0.2.2` (`2026-11-27`) | Verified `main` HEAD `5b796f69eaf4e04164afa8e97ef04b558d7b0052` (`pushed_at: 2026-12-16`) | Stars: `57`.
- **Classification & Target Phase:** **Class B (Conditional / Parity Oracle)** — **Phase 4G-1B / 4G-3**.
- **License & Commercial-Use:** **MIT License**.
- **Maintenance Status:** **Actively Maintained** (Dec 2026 commits covering cash mergers on adjusted prices, runtime optimization).
- **Technical Capabilities:** Event-driven backtester built for causal next-bar/same-bar fills, exit-first ordering, position stops/trailing stops, portfolio risk limits, and audited parity against Zipline, VectorBT, Backtrader, and LEAN.
- **Dependency Requirements:** Python `>=3.12` (`3.13`, `3.14`), `polars>=1.36.1`, `pandas>=2.3.3`, `numpy>=2.3.2`, `ml4t-specs`, `pandas-market-calendars>=5.4.0`. (Never install `[comparison]` extra in production — pulls `vectorbt` & `backtrader`).
- **Integration Complexity:** **Medium** (`Polars`/`float` engine vs LegendQuant's `Decimal` SQLAlchemy engine).
- **Security Concerns:** Keep strictly decoupled as an **optional dev/QA verification oracle** (`[dev]` / validation harness) rather than replacing LegendQuant's audited DB paper/research execution core. Note emerging maturity (`57` stars, v0.2.x).
- **LegendQuant Overlap:** `backend/app/research/engine.py` and `execution/paper/simulator.py`.
- **Missing Capability / Value:** Independent MIT-licensed second opinion for parity regression tests across fills, next-open execution, and commission assumptions (**Phase 4G-1B / 4G-3**).

#### G.2 `pmorissette/bt`
- **URL, Release/Tag & Commit SHA:** `https://github.com/pmorissette/bt` | Latest release `v1.4.1` (`2026-10-10`) | Verified `master` HEAD `891501c86199a9979fddd324102993325159ffc8` (`pushed_at: 2026-12-18`) | Stars: `3,059`.
- **Classification & Target Phase:** **Class C (Reference / Prototype Only)** — **Phase 4G-3**.
- **License & Commercial-Use:** **MIT License**.
- **Maintenance Status:** **Actively Maintained** (`v1.4.1` Oct 2026, Python `3.13` wheels built via `hatch-cython`).
- **Technical Capabilities:** Composable allocation tree (`Strategy` + `Algo` stack: `RunMonthly`, `SelectAll`, `WeighEqually`, `Rebalance`) backed by `ffn`.
- **Dependency Requirements:** `ffn>=1.1.2`, `pyprind`, `tqdm`, Cython-compiled `bt/core.pyx` (pre-built AMD64 Windows wheels shipped).
- **Integration Complexity:** **Medium** (daily close-price rebalance paradigm does not model OHLC intrabar stop-gaps or partial-volume fills natively).
- **Security Concerns:** Minimal; close-to-close execution simplifies away intraday risk.
- **LegendQuant Overlap:** Portfolio-level multi-strategy simulation.
- **Missing Capability / Value:** Clean composable **Algo-tree design pattern** for chaining multi-strategy allocation rules during future portfolio-of-strategies prototyping (**Phase 4G-3+**).

#### G.3 `nautechsystems/nautilus_trader`
- **URL, Release/Tag & Commit SHA:** `https://github.com/nautechsystems/nautilus_trader` | Latest release `v2.0.0rc11` (`2026-12-14`; `python/pyproject.toml` `2.0.0rc12`) | Verified `develop` HEAD `12245e880b28f78424d701d3775452bf8b463550` (`pushed_at: 2026-12-19`) | Stars: `32,457`.
- **Classification & Target Phase:** **Class C (Reference Architecture Only)**.
- **License & Commercial-Use:** **GNU Lesser General Public License v3.0 (`LGPL-3.0-only`)** — allows application use without full GPL source contagion *provided* library remains cleanly dynamically linked/unmodified and reverse-engineering rights aren't restricted, though modified forks require LGPL release.
- **Maintenance Status:** **Very Actively Maintained** (daily commits Dec 2026, Rust 1.100.1 + PyO3 `v2.0.0` release candidates).
- **Technical Capabilities:** Rust-native nanosecond deterministic event engine with `high-precision` 128-bit fixed-point arithmetic, L1/L2/L3 order-book micro-simulation, Redis/Postgres actors.
- **Dependency Requirements:** `requires-python = ">=3.13,<3.16"`, `dependencies = []` (compiled Rust `_libnautilus` PyO3 wheel via `maturin`, heavy system memory/Rust toolchain if compiling).
- **Integration Complexity:** **Prohibitive.** Built for HFT/crypto/futures order-book microstructure; zero native NSE/BSE equity or Indian corporate-action infrastructure.
- **Security Concerns:** Large compiled native binary surface; `v2.0.0` currently in release-candidate flux; LGPL-3.0 compliance review required if ever bundled.
- **LegendQuant Overlap:** Deterministic event-loop and fixed-point precision goals.
- **Missing Capability / Value:** Architectural reference on single-codebase deterministic message-bus & 128-bit fixed-point order modeling — overkill for daily/swing NSE-BSE research.

#### G.4 `kernc/backtesting.py`
- **URL, Release/Tag & Commit SHA:** `https://github.com/kernc/backtesting.py` | Latest release `0.6.6` (`2026-07-22`) | Verified `master` HEAD `ca2e2611621e472542ba90f7243a1fa06a7d7108` (`pushed_at: 2026-08-05`) | Stars: `9,432`.
- **Classification & Target Phase:** **Class D (Reject)**.
- **License & Commercial-Use:** **GNU Affero General Public License v3.0 (`AGPL-3.0`)** — triggers source-disclosure obligations across the **entire network-accessible server** (LegendQuant's FastAPI + React web app).
- **Maintenance Status:** **Maintained** (`0.6.6` Jul/Aug 2026).
- **Technical Capabilities:** Simple single-instrument OHLC backtester, Bokeh plots, grid optimizer.
- **Dependency Requirements:** `numpy`, `pandas`, `bokeh>=3.0`.
- **Integration Complexity:** **High** (single-asset only; cannot run multi-stock equity portfolios directly).
- **Security & Legal Concerns:** **AGPL-3.0 viral network clause** creates severe SaaS/enterprise licensing contamination; single-stock float64 engine offers less than LegendQuant already built.
- **LegendQuant Overlap:** `execution/paper/simulator.py`.
- **Missing Capability / Value:** None.

---

### H. Domain 7 — Portfolio Optimization & Risk Analytics

#### H.1 `skfolio/skfolio`
- **URL, Release/Tag & Commit SHA:** `https://github.com/skfolio/skfolio` | Latest release `v1.17.11` (`2026-12-18`) | Verified `main` HEAD `fbd426f8b428ed7323be4921a704efdc071473be` | Stars: `2,793`.
- **Classification & Target Phase:** **Class B (Conditional Candidate)** — **Phase 4G-3 & Future Research/ML** (after 4G-2B data gate, survivorship/CA wrapper & `3.1.2` sandbox validation).
- **License & Commercial-Use:** **BSD 3-Clause License**. **Accurate Transitive License Breakdown:** `cvxpy-base==1.9.4` and `clarabel==0.11.1` are **`Apache-2.0`**; `plotly>=6.0.0` is **`MIT`**; **`scipy==1.18.1` compiled wheels** bundle separately licensed runtime libraries: **`OpenBLAS` (`BSD-3-Clause`)**, **`libgfortran` / `libgcc` (`GPL-3.0-or-later WITH GCC-exception-3.1`)**, and **`libquadmath` (`LGPL-2.1-or-later`)** (zero GPL-licensed Python/source dependencies or Commons Clause traps, though these compiled-wheel runtime notices must be preserved accurately rather than claiming zero GPL-related notices exist).
- **Maintenance Status:** **Very Actively Maintained** (frequent Dec 2026 releases, `v1.17.11` Dec 18, 2026).
- **Technical Capabilities:** Unified `scikit-learn`-compatible estimators for Mean-Variance, Risk Budgeting, **Hierarchical Risk Parity (HRP)**, **HERC**, **Nested Clustered Optimization (NCO)**, Black-Litterman, shrinkage/denoised covariance, **CVaR / CDaR / EVaR** risk measures, sector/weight constraints, plus **`WalkForward`**, **`CombinatorialPurgedCV`** (`purged_size`, `embargo_size`), `MultipleRandomizedCV`, and `OnlineGridSearch`.
- **Dependency Requirements:** Python `>=3.10` (`3.13`, `3.14` certified), `numpy>=1.24.0`, `scipy>=1.15.2`, `pandas>=2.1.0`, `cvxpy-base>=1.6.0`, `clarabel>=0.10.0`, `scikit-learn>=1.6.0`, `plotly>=6.0.0`. Run isolated Windows `Python 3.13.17 + numpy==2.5.5 + pandas==3.1.2` sandbox validation before adopting.
- **Integration Complexity:** **Medium.** Plugs behind `AllocationOptimizerPort` and `WalkForwardCVPort`; requires explicit wrappers for LegendQuant domain safety:
  1. **Dense-Panel Survivorship Hazard:** `skfolio` expects aligned `(n_observations, n_assets)` arrays without missing/delisted entry/exit support unless explicit historical membership masks and delisting returns (`Phase 4G-2B` / `4G-3`) are applied.
  2. **Per-Fold Corporate-Action Cutoff:** Must supply causally adjusted return series per fold (`ex_date <= fold_end`) to prevent forward split/dividend leakage.
  3. **`CombinatorialPurgedCV` Causality Boundary:** Non-chronological combinatorial test paths must be restricted to stateless/rebalance-boundary allocation checks and **never** coupled directly to stateful path-dependent drawdown/cash simulations (`WalkForward` only for sequential backtests).
  4. **`Decimal` Risk Conservation:** Convert float64 weights via `Decimal` `ROUND_FLOOR` (preserving cash budget invariants) before central `approve_long_entry` risk checks.
- **Security Concerns:** Check solver convergence status (`status`) cleanly on singular covariance matrices, enforce deterministic `random_state`, and never auto-enable heavy `PySCIPOpt` dev solver in production.
- **LegendQuant Overlap:** Equal-cash/fixed-risk sizing (`risk/engine.py`), basic chronological walk-forward (`research/engine.py`).
- **Missing Capability / Value:** **Portfolio-level covariance/sector allocation (`HRP`/`HERC`/`CVaR`)** for **Phase 4G-3** AND **`CombinatorialPurgedCV` / multi-path anti-leakage cross-validation** for stateless **Future Research/ML**.

#### H.2 `PyPortfolio/PyPortfolioOpt` (formerly `robertmartin8/PyPortfolioOpt`)
- **URL, Release/Tag & Commit SHA:** `https://github.com/PyPortfolio/PyPortfolioOpt` | Latest release `v1.6.0` (`2026-02-26`) | Verified `main` HEAD `a6638d2e06dae6f444fd022cfd4b3c528902a85b` (`pushed_at: 2026-07-07`) | Stars: `6,242`.
- **Classification & Target Phase:** **Class B (Conditional Candidate)** — **Phase 4G-3**.
- **License & Commercial-Use:** **MIT License** (permissive; runtime SciPy GCC-exception / `OpenBLAS` wheel notices apply identically to scientific Python stacks).
- **Maintenance Status:** **Maintained (Moderate Cadence)** (`v1.6.0` Feb 2026, Jul 2026 doc fixes; slower than `skfolio`).
- **Technical Capabilities:** `EfficientFrontier`, `BlackLittermanModel`, `HRPOpt`, Ledoit-Wolf shrinkage covariance, sector mapper constraints (`add_sector_constraints`), discrete share post-allocation (`DiscreteAllocation`).
- **Dependency Requirements:** `cvxpy>=1.1.19`, `numpy>=1.26.0,<3.0.0`, `pandas>=1.0.0,<4.0.0`, `scikit-base<0.14.0` (max `0.13.1`, which caps `<3.15` vs upstream `scikit-base==1.2.2`), `scikit-learn>=0.24.1`, `scipy>=1.3.0`; **note:** PyPI omits `Requires-Python`, requiring isolated `3.13.17` resolution check.
- **Integration Complexity:** **Low**.
- **Security Concerns:** Check solver failures and never feed PyPortfolioOpt's `float` `DiscreteAllocation` directly into orders without running LegendQuant's exact `Decimal` risk budget & step-size checks (`floor_units`).
- **LegendQuant Overlap:** Overlaps strongly with `skfolio` (`Class B`).
- **Missing Capability / Value:** Clean fallback/reference implementation for **Black-Litterman & Efficient Frontier** if an implementation stream prefers lightweight `PyPortfolioOpt` APIs over `skfolio`.

#### H.3 `stefan-jansen/empyrical-reloaded`
- **URL, Release/Tag & Commit SHA:** `https://github.com/stefan-jansen/empyrical-reloaded` | Latest release `0.7.3` (`2026-11-16`) | Verified `main` HEAD `b057c73e61a2f782786dd49fedfbe84c68a7a80d` (`pushed_at: 2026-12-14`) | Stars: `140`.
- **Classification & Target Phase:** **Class B (Conditional Candidate)** — **Phase 4G-1B / 4G-3 parity checks**.
- **License & Commercial-Use:** **Apache License 2.0**.
- **Maintenance Status:** **Bug/Compat Maintenance Mode** (`0.7.3`, Dec 2026; upstream notes new feature work happens in `ml4t/diagnostic`).
- **Technical Capabilities:** Mature risk/return calculations: Sharpe, Sortino, Calmar, Omega, tail ratio, VaR/CVaR, alpha/beta, rolling metrics, GPD tail loss fitting.
- **Dependency Requirements:** Python `>=3.11` (`3.13`–`3.15`), `numpy>=1.26`, `pandas>=2.2.2`, `bottleneck>=1.3.0`, `scipy>=0.15.1`, `peewee<3.17.4`.
- **Integration Complexity:** **Low**.
- **Security Concerns:** Float64-only; pulls `peewee` even when ORM isn't needed; requires explicit annualization (`252`) & missing-return handling alignment when compared against LegendQuant's `PerformanceMetrics`.
- **LegendQuant Overlap:** `PerformanceMetrics` in `backend/app/research/engine.py`.
- **Missing Capability / Value:** Fast statistical unit-test oracle & additional tail-risk metrics (Omega, VaR, Capture Ratios) for Phase 4G-3 analytics extensions.

#### H.4 `dcajasn/Riskfolio-Lib`
- **URL, Release/Tag & Commit SHA:** `https://github.com/dcajasn/Riskfolio-Lib` | No Git tags (`setup.py` `VERSION = '7.4.1'`) | Verified `master` HEAD `344b899eb72e5636330647f08e3c5d88a8f71a84` (`2026-11-04`) | Stars: `4,678`.
- **Classification & Target Phase:** **Class D (Reject Runtime Package; Math Reference Only)**.
- **License & Commercial-Use:** Core repo is **BSD 3-Clause**, **HOWEVER `setup.py` / `requirements.txt` declare a hard runtime dependency on `vectorbt>=0.28.0`**, which carries the **Apache-2.0 + Commons Clause ("Fair Code") non-commercial sale restriction**!
- **Maintenance Status:** **Maintained** (`7.4.1`, Nov 2026).
- **Technical Capabilities:** 26+ convex risk measures (`CVaR`, `EVaR`, `RLVaR`, `CDaR`, `EDaR`), HRP/HERC/NCO, risk parity, factor risk budgeting.
- **Dependency Requirements:** Python `>=3.10` (`3.13` supported), `numpy`, `scipy>=1.16.1`, `pandas`, `clarabel`, `SCS`, `cvxpy`, `arch`, `astropy`, `xlsxwriter`, **`vectorbt>=0.28.0`**, AND compiles **C++ Eigen `pybind11` extensions** (`setup.py`).
- **Integration Complexity:** **High / Blocked** (Windows C++ Eigen build requirements on missing wheels + transitive Commons Clause contagion).
- **Security & Legal Concerns:** **Transitive license conflict (`vectorbt`)** blocks commercial/hosted product packaging; pulling `astropy`/`arch`/`xlsxwriter`/`vectorbt` bloats the server image needlessly when `skfolio` solves the same convex optimization scope under clean BSD-3-Clause deps.
- **LegendQuant Overlap:** Multi-asset risk optimization (`skfolio` preferred).
- **Missing Capability / Value:** Convex risk-measure formulations usable solely as academic/mathematical reference; **do not install** in LegendQuant.

#### H.5 `ranaroussi/quantstats`
- **URL, Release/Tag & Commit SHA:** `https://github.com/ranaroussi/quantstats` | Latest release `v0.0.86` (`2026-09-27`) | Verified `main` HEAD `d1a214fb906e76f974f45cdccf923b601c67a756` (`pushed_at: 2026-11-02`) | Stars: `8,072`.
- **Classification & Target Phase:** **Class C (Reference / Offline Notebook Tearsheets Only)**.
- **License & Commercial-Use:** **Apache License 2.0** (runtime pulls `yfinance` whose upstream Yahoo ToS covers personal use only!).
- **Maintenance Status:** **Maintained** (`v0.0.86` Sep/Nov 2026 fixing prior `rar()`/contamination bugs).
- **Technical Capabilities:** Performance ratios, Monte Carlo drawdown simulation, standalone HTML tearsheet generator (`reports.html()`).
- **Dependency Requirements:** `pandas>=2.0`, `numpy>=1.24`, `scipy>=1.11`, `matplotlib`, `seaborn`, **`yfinance>=0.2.40` (hard runtime dep)**, `tabulate`.
- **Integration Complexity:** **Medium** (redundant HTML plots; hard `yfinance` coupling).
- **Security & Integrity Concerns:** Hard runtime dependency on `yfinance` risks developer misuse of unofficial Yahoo feeds; historical statistical calculation quirks required repeated `v0.0.82–v0.0.86` hotfixes.
- **LegendQuant Overlap:** `PerformanceMetrics` & React `EquityChart.tsx`.
- **Missing Capability / Value:** Offline HTML tearsheet inspiration only; keep LegendQuant's deterministic `Decimal` analytics + `ml4t/diagnostic` / `empyrical-reloaded` parity checks.

---

### I. Domain 8 — Walk-Forward Testing, Statistical Validation & Quantitative ML

#### I.1 `scikit-learn/scikit-learn`
- **URL, Release/Tag & Commit SHA:** `https://github.com/scikit-learn/scikit-learn` | Latest release `1.10.0` (`2026-12-10`) | Verified `main` HEAD `f1a7d9c526c9aef06718ec2269e55a8e10ea5c95` (`pushed_at: 2026-12-19`) | Stars: `68,592`.
- **Classification & Target Phase:** **Class A (Strong Reuse Candidate)** — **Phase 4G-3 & Future Quant ML**.
- **License & Commercial-Use:** **BSD 3-Clause License** for `scikit-learn` source code; its core dependency **`scipy>=1.12.0`** ships prebuilt binary wheels bundling separately licensed runtime libraries (**`OpenBLAS` `BSD-3-Clause`**, **`libgfortran` / `libgcc` `GPL-3.0-or-later WITH GCC-exception-3.1`**, and **`libquadmath` `LGPL-2.1-or-later`**), which carry standard runtime wheel notices distinct from GPL-covered Python/source code.
- **Maintenance Status:** **Gold-Standard Active Maintenance** (`1.10.0` Dec 2026, Python `>=3.12`–`3.15`).
- **Technical Capabilities:** Ledoit-Wolf / OAS covariance shrinkage (`LedoitWolf`, `OAS`), `TimeSeriesSplit`, regularized cross-sectional factor estimators (`Ridge`, `HistGradientBoosting`), `Pipeline` anti-leakage fit/transform isolation, `narwhals` multi-dataframe support.
- **Dependency Requirements:** Python `>=3.12` (`3.13` prebuilt wheels), `numpy>=1.26.3`, **`scipy>=1.12.0`** (compiled wheel GCC-exception/LGPL runtime notices apply), `joblib>=1.4.0`, `narwhals>=2.0.1`, `threadpoolctl`. Core transitive dependency of `skfolio` and `ml4t/diagnostic`.
- **Integration Complexity:** **Low**.
- **Security Concerns:** Never deserialize external `.pkl`/`joblib` trained model artifacts (`pickle` code execution risk); train/fit strictly inside train folds (`Bar <= train_end`) to eliminate look-ahead scaling leakage.
- **LegendQuant Overlap:** Walk-forward modeling primitives.
- **Missing Capability / Value:** Leak-free scaling/covariance shrinkage for **Phase 4G-3** risk models (`skfolio`) and foundational cross-sectional **Quant ML** estimators.

#### I.2 `optuna/optuna`
- **URL, Release/Tag & Commit SHA:** `https://github.com/optuna/optuna` | Latest release `v5.1.0` (`2026-11-16`) | Verified `master` HEAD `9fa7c90e431008144a828c90b4e09c5a347df06e` (`pushed_at: 2026-12-11`) | Stars: `15,197`.
- **Classification & Target Phase:** **Class B (Conditional Candidate)** — **Future Quant ML** (strictly train-only optimization).
- **License & Commercial-Use:** **MIT License**.
- **Maintenance Status:** **Very Actively Maintained** (`v5.1.0` Nov 2026, Python `3.10–3.15`).
- **Technical Capabilities:** TPE Bayesian/multi-objective hyperparameter sampling, trial pruning, SQLAlchemy/Alembic study persistence matching LegendQuant's DB stack cleanly.
- **Dependency Requirements:** Lightweight core (`alembic>=1.5.0`, `sqlalchemy>=1.4.2`, `numpy`, `packaging`, `tqdm`, `colorlog`, `PyYAML`). Fits Python 3.13 + SQLAlchemy 2.1 + Alembic cleanly.
- **Integration Complexity:** **Low–Medium**.
- **Security & Methodology Concerns:** **Severe Backtest Overfitting Hazard** if pointed at out-of-sample or test splits! Optuna trials **must only evaluate training / inner-validation folds**, enforce trial budget bounds (`n_trials`), and feed total `nb_trials` directly into `ml4t/diagnostic`'s **Deflated Sharpe Ratio (DSR)** and **PBO** overfitting penalties. Avoid loading untrusted `PyYAML` configs.
- **LegendQuant Overlap:** Grid parameter search inside `run_walk_forward` (`backend/app/research/engine.py`).
- **Missing Capability / Value:** Multi-objective & efficient hyperparameter search over complex Future ML / multi-factor rules while tracking exact trial counts for multiple-testing corrections.

---

## 5. Summary Recommendation Snapshot

| Priority Tier | Candidate Packages | Purpose |
| :--- | :--- | :--- |
| **Adopt (Class A — 1)** | `scikit-learn` | Core time-series splits (`TimeSeriesSplit`), covariance shrinkage estimators, ML pipelines (`4G-3`, Future) |
| **Use Conditionally (Class B — 12)** | `pandas_market_calendars`, `pandera`, `skfolio`, `ml4t/diagnostic`, `exchange_calendars`, `TA-Lib/ta-lib-python`, `pandas-ta-classic`, `alphalens-reloaded`, `ml4t/backtest`, `PyPortfolioOpt`, `empyrical-reloaded`, `optuna` | Mandatory gating: persistent/versioned calendar Override Registry (`2026-12-25` cliff & fixes), `3.1.2` sandbox validation, isolated research env (`ml4t/diagnostic` / `arch` NCSA), `Decimal` & survivorship/CA wrappers |
| **Study / Deferred SDKs (Class C — 10)** | `pykiteconnect`, `upstox-python`, `QuantConnect/Lean`, `stefan-jansen/zipline-reloaded`, `dgunning/edgartools`, `microsoft/qlib`, `pmorissette/bt`, `nautechsystems/nautilus_trader`, `OpenBB (openbq-org/OpenBB)`, `quantstats` | Architectural patterns & deferred WebSocket SDKs (`httpx` REST preferred; avoids `autobahn`/sdist/`uuid` deps and `.NET`/Rust runtime coupling) |
| **Reject (Class D — 11)** | `polakowo/vectorbt`, `mementum/backtrader`, `dcajasn/Riskfolio-Lib`, `kernc/backtesting.py`, `angel-one/smartapi-python`, `ranaroussi/yfinance`, `jugaad-data`, `BseIndiaApi`, `NSE_BSE_Downloader`, `indian-market-historical-data`, `bukosabino/ta` | Commons Clause / AGPL / GPL / YOLO / missing / non-commercial licenses, transitive Commons Clause (`Riskfolio-Lib`), scraping ToS hazards, or dormancy |
