# LegendQuant AI — Complete Project Handoff Documentation

> **For Next Maintainer / Claude Code Agent:** Read this document completely before modifying code or database schemas, then verify current source files and tests directly. **Live broker order routing is permanently disabled (`live_order_routing_enabled() == False` and DB `is_paper = 1`).**

---

## A. Project Overview

- **Project Name & Version:** `LegendQuant AI` (`backend/app/__init__.py` `__version__ = "0.1.0"`, `frontend/package.json` `"version": "0.1.0"`).
- **Purpose & Problem Solved:** A quantitative equity research, multi-stock screening, causal backtesting, and paper-trading desk focused on Indian equities (`NSE` / `BSE`). It eliminates common systematic-research failures: floating-point rounding drift, look-ahead bias, silent mixing of synthetic fixtures with real exchange data, non-deterministic multi-source overlapping candles, phantom split/bonus price-gap stop-outs, and unauthenticated or fail-open local APIs.
- **Target Users:** Quantitative researchers, systematic Indian-market strategy developers, and QA engineers validating strategy rules, risk limits, corporate-action continuity, and execution bookkeeping.
- **Main Capabilities:**
  - Exact `Decimal` financial precision and input guards rejecting binary floats, `NaN`, and `Infinity`.
  - NSE/BSE market-data provider abstractions (`historical_csv`, `kite_connect`, `upstox`, `angel_one`, `mock`), `Asia/Kolkata` timezone normalization, OHLCV quality gates, and holiday-aware session checks.
  - Deterministic canonical candle resolution (`DEFAULT_REAL_SOURCE_PRIORITY`) and `Decimal` corporate-action engine (`split`, `bonus`, optional `dividend`) with raw OHLCV immutability and open-position continuity.
  - Causal strategy framework (`minervini`, `oneil`, `weinstein`, plus experimental research rules `sample_sma_volume`, `quant_momentum`, `quant_mean_reversion`, `quant_multifactor`).
  - Multi-stock NSE/BSE scanner (`0–100` transparent score decomposition), multi-stock portfolio backtester, chronological walk-forward validation with embargo gaps, side-by-side strategy comparison, and persisted research run history.
  - Atomic paper-trading ledger (`Account`, `RiskLimit`, `Signal`, `RiskDecision`, `Order`, `Execution`, `Position`, `PositionCorporateAction`, `JournalEntry`, `AuditLog`).
  - React + Vite single-page application across 13 views with persistent Light Mode / Dark Mode theming.

### Verified Technology Stack

| Layer | Technology / Package | Declared Floor (`requirements.txt` / `package.json`) | Verified Environment / Lock (`requirements.lock` / CLI) |
| :--- | :--- | :--- | :--- |
| Runtime (Backend) | Python | Python 3.11+ | `Python 3.13.17` |
| Web Framework | FastAPI / Uvicorn / Starlette | `fastapi>=0.115.6`, `uvicorn[standard]>=0.34.0` | `fastapi==0.168.3`, `uvicorn==0.58.0`, `starlette==1.11.0` |
| Validation & Config | Pydantic / pydantic-settings | `pydantic>=2.10.4`, `pydantic-settings>=2.7.0` | `pydantic==2.14.4`, `pydantic-settings==2.16.4` |
| Persistence & Migrations | SQLAlchemy / Alembic / psycopg | `sqlalchemy>=2.0.36`, `alembic>=1.14.0`, `psycopg[binary]>=3.2.3` | `SQLAlchemy==2.1.10`, `alembic==1.20.1`, `psycopg==3.3.10` |
| Data & HTTP Client | pandas / numpy / httpx / tzdata | `pandas>=2.2.3`, `numpy>=2.2.1`, `httpx>=0.28.1`, `tzdata>=2024.1` | `pandas==3.1.2`, `numpy==2.5.5`, `httpx==0.29.0`, `tzdata==2026.6` |
| Backend Testing | pytest | `pytest>=8.3.4` | `pytest==9.2.0` (`anyio==4.16.0`) |
| Database Engines | SQLite / PostgreSQL | Default SQLite (`data/legendquant.db`) | Optional local `postgres:16` (`docker-compose.yml`) |
| Runtime (Frontend) | Node.js / npm | Vite 6 toolchain | `Node v26.15.1`, `npm 11.21.3` |
| UI Framework | React / TypeScript / Vite | `react ^19.0.0`, `typescript ^5.7.3`, `vite ^6.1.0` | Built via `tsc -b && vite build` |
| Frontend Testing | Vitest / Testing Library / Playwright | `vitest ^5.1.2`, `@testing-library/react ^16.3.0`, `jsdom ^26.0.0` | Browser E2E via Python `playwright` (`frontend/e2e/test_browser_workflow.py`) |

---

## B. Architecture

```mermaid
flowchart TB
  UI["React + Vite Frontend (13 Views, ThemeContext Light/Dark)"] -->|"Bearer API_TOKEN via /api Vite Proxy"| Sec["SecurityAndRateLimitMiddleware + CORS Allowlist"]
  Sec -->|"Constant-Time Verify (503 if unset, 401 if invalid)"| Routers["FastAPI Routers (/api/v1/*)"]
  Routers --> Services["Service Layer (backend/app/services/*) + session_scope()"]

  Services --> MD["Market Data Pipeline (Providers -> quality.py -> resolve_candles_as_bars -> corporate_actions.py)"]
  Services --> Strat["Causal Strategy Engine (BaseStrategy, indicators.py, minervini, oneil, weinstein)"]
  Services --> Risk["Central Risk Engine (approve_long_entry, HWM Drawdown, Dedup IDs)"]
  Services --> Research["Research Engine & Scanner (scanner.py, engine.py, research/strategies.py)"]
  Services --> PaperExec["Paper Simulator & Execution (simulator.py, paper_execution.py, live_disabled.py)"]

  MD --> DB[("SQLite / PostgreSQL 16 (17 Tables, Alembic 0005)")]
  Strat --> DB
  Risk --> DB
  Research --> DB
  PaperExec --> DB
```

### Subsystem Architecture Details

- **Backend Architecture (`backend/app/`):** Layered FastAPI application constructed by `create_app()` in `backend/app/main.py`. API routers remain thin validation/serialization adapters (`schemas.py` with `StrictModel`) delegating business logic exclusively to `backend/app/services/`. Domain engines (`core/`, `market_data/`, `strategies/`, `risk/`, `execution/`, `research/`) are pure Python + `Decimal` modules testable without HTTP or FastAPI.
- **Frontend Architecture (`frontend/src/`):** React 19 SPA with client state in `App.tsx`, navigation rail (`Layout.tsx`) across 13 views (`dashboard`, `portfolio`, `positions`, `orders`, `trades`, `strategies`, `scanner`, `data-manager`, `research`, `risk`, `paper`, `backtesting`, `settings`), and two lightweight custom SVG chart components (`PriceChart.tsx`, `EquityChart.tsx`) requiring no external charting library.
- **Database Architecture (`backend/app/database/`, `backend/app/models/tables.py`):** 17 SQLAlchemy 2.0 ORM tables managed by Alembic (`backend/alembic/`). Custom `UTCDateTime` `TypeDecorator` stores/normalizes timezone-aware UTC timestamps; fixed-point `Numeric(18, 4)` (prices), `Numeric(18, 2)` (cash/fees/P&L), `Numeric(18, 6)` (entitlements/factors), and `Numeric(10, 6)` (fractions) prevent float imprecision. In SQLite, `session.py` sets `isolation_level = None` with explicit `BEGIN` and `PRAGMA foreign_keys=ON` so nested savepoints and rollbacks behave atomically inside `session_scope()`.
- **API Communication (`frontend/src/api/client.ts`, `frontend/vite.config.ts`):** `LegendQuantClient` keeps `API_TOKEN` in React memory only (never `localStorage` or cookies) and attaches `Authorization: Bearer <token>` on protected calls. During local dev, Vite (`127.0.0.1:5173`) proxies `/api` to `127.0.0.1:8000` and intercepts proxy connection failures to return actionable `502` JSON diagnostics rather than opaque empty 500s.
- **Authentication & Security (`backend/app/api/security.py`, `backend/app/api/deps.py`, `backend/app/core/logging.py`):**
  - Fail-closed auth: `verify_bearer_token()` returns `503` whenever `API_TOKEN` is unset/blank and `401` when missing or mismatched using `hmac.compare_digest`.
  - Middleware applies per-IP sliding-window rate limiting (`RATE_LIMIT_PER_MINUTE`, default `300`, `429` + `Retry-After`) and defensive headers (`nosniff`, `DENY`, `no-referrer`, `no-store`, `Permissions-Policy`).
  - Wildcard CORS (`*`) is forbidden (`ValueError` in `Settings.resolved_cors_origins()`). Allowed HTTP methods are restricted to `GET`, `POST`, `PUT`, `OPTIONS`.
  - `SecretFilter` and `RedactingFormatter` redact `API_TOKEN`, DB URL credentials, `://user:password@`, and all configured broker credentials sequentially across messages and tracebacks; FastAPI exception handlers also pass error details through `redact_text()`.
- **Data Ingestion & Processing (`backend/app/market_data/`, `backend/app/services/market_data.py`):** Providers implement `MarketDataProvider` (`providers.py`). Ingested bars pass `normalize_exchange_symbol`, `validate_ohlc` (rejecting `NaN`, `Infinity`, non-positive prices, broken high/low envelopes, negative volume), chronological & duplicate checks, and NSE/BSE session/holiday checks before idempotent `Candle` and `CorporateAction` insertion plus `MarketDataIngestionLog` persistence. Multi-source reads pass through `resolve_candles_as_bars()` (`DEFAULT_REAL_SOURCE_PRIORITY = ("kite_connect", "upstox", "angel_one", "historical_csv", "mock")`) and optionally `adjust_bars_for_corporate_actions()`.
- **Scanner & Research Engine (`backend/app/research/`):**
  - `scanner.py`: Computes `Decimal` indicators on resolved (and optionally CA-adjusted) series, evaluates transparent `0–100` composite scoring with itemized `ScoreComponent` reasons, enforces synthetic/real separation (`provenance_mode="real_only"` default), and leaves missing `market_cap` unfabricated.
  - `engine.py`: Runs strictly causal multi-stock simulations (`t` close signal -> `t+1` open execution bounded by `floor(volume * volume_participation)`), Step 0 open-position & pending-entry continuity across corporate-action ex-dates in `unadjusted` mode, conservative stop-before-target intrabar conflict resolution, same-bar re-entry blocking, regime breakdown, and embargoed chronological walk-forward validation.
- **Paper-Trading Execution Flow:**
  1. Select paper account (`Account`, `is_paper = 1`) with an active persisted Asia/Kolkata `DailyRiskSession`.
  2. Ingest/resolve market data (`Candle` via `resolve_candles_as_bars`).
  3. Generate signals via implemented strategy (`Signal`, deduplicated on `(strategy_id, instrument_id, timeframe, bar_time)`).
  4. Evaluate entry through `evaluate_entry_risk_for_account()` -> `approve_long_entry()` backed by persisted `DailyRiskSession` (`session_start_equity`, daily realized/unrealized P&L, `trading_costs`, persistent HWM `peak_equity`, `orders_count`) -> `RiskDecision`.
  5. Submit buy `Order` (DB check constraint requires non-null `risk_decision_id` on buys and `within_limits` risk session status) with `idempotency_key`.
  6. Execute `Order` -> snapshot pre-execution `DailyRiskSession` if crossing IST midnight -> `Execution` + cash debit + open `Position` -> update `peak_equity` & recalculate `DailyRiskSession`.
  7. Reconcile corporate actions across ex-dates (`apply_corporate_actions_to_position` -> `PositionCorporateAction` + `AuditLog`) and close/reduce via `close_open_position` -> `JournalEntry` + recalculate `DailyRiskSession`.
- **Light/Dark Theme (`frontend/src/theme.ts`, `frontend/src/styles.css`):** Single unified CSS custom-property system under `:root` / `:root[data-theme='light']` and `:root[data-theme='dark']` (`--bg-canvas`, `--bg-surface`, `--profit`, `--loss`, `--chart-*`, etc.). `THEME_STORAGE_KEY` (`"legendquant.theme"`) persists user choice (`"system" | "light" | "dark"`) in `localStorage` and falls back to `window.matchMedia('(prefers-color-scheme: dark)')`. Components must never introduce hardcoded hex colors or parallel theme systems.

---

## C. Repository Structure

| Path | Role & Key Contents | Read Before Modifying |
| :--- | :--- | :--- |
| `backend/app/main.py` | FastAPI factory `create_app()`, lifespan DB setup, CORS, rate-limit middleware, redacted exception handlers, 13 routers, `/docs` & `/redoc` | Always verify auth dependency wiring & error sanitization |
| `backend/app/core/config.py` | `Settings` (`BaseSettings`), fail-closed `require_api_token()`, `.env` loading, `sensitive_secrets()`, SQLite/PostgreSQL URL resolution | Never hardcode defaults for secrets |
| `backend/app/core/logging.py` | `SecretFilter`, `RedactingFormatter`, `redact_text()`, multi-secret sequential redaction | Check traceback & multi-secret test coverage |
| `backend/app/core/money.py` | `to_decimal()`, `price()` (`4dp`), `money()` (`2dp`), `fee_cash()`, `floor_units()` rejecting floats/`NaN`/`Infinity` | Preserves financial precision across all modules |
| `backend/app/database/` | `base.py` (`DeclarativeBase`), `session.py` (`make_engine`, `session_scope`, SQLite `BEGIN` & FK pragma) | Maintain transaction atomicity on SQLite & Postgres |
| `backend/app/models/tables.py` | All 19 SQLAlchemy ORM models, `UTCDateTime`, `Numeric` scales, check constraints, unique keys, indexes | Requires additive Alembic migration for changes |
| `backend/alembic/versions/` | Migrations `0001_initial_schema` through `0006_phase4g1b_daily_risk_sessions` (`render_as_batch=True` for SQLite) | Keep reversible `upgrade`/`downgrade`; never delete data |
| `backend/app/market_data/` | `bars.py` (`Bar`), `quality.py`, `calendar.py`, `sample.py` (frozen `LQDEMO` fixture), `providers.py` (CSV/Kite/Upstox/Angel/Mock adapters), `corporate_actions.py` | Maintain raw OHLCV immutability & causal `as_of_date` |
| `backend/app/strategies/` | `framework.py` (`BaseStrategy`, `_CausalBarPrefixView`), `indicators.py` (`Decimal` TA + O(N) causal series + Mansfield RS), `registry.py`, `sample_sma.py`, `legends/` (`minervini`, `oneil`, `weinstein` + 16 placeholders) | Prevent look-ahead bias; keep scalar & series helpers consistent |
| `backend/app/risk/engine.py` | `RiskLimits`, `RiskState`, `make_signal_id()`, `make_order_id()`, `approve_long_entry()` (HWM drawdown, `Asia/Kolkata` daily loss, parameter validation, dedup) | Paired with persisted `services/daily_risk.py` for DB accounts |
| `backend/app/execution/` | `live_disabled.py` (`live_order_routing_enabled() == False`), `costs.py` (`DEMO_V1`), `paper/simulator.py` (deterministic single-series paper loop) | Never enable live routing; keep stop-before-target assumption |
| `backend/app/research/` | `scanner.py` (`scan_market_universe`), `engine.py` (O(N) causal precompute backtest, walk-forward, comparison), `strategies.py` (7-category research library) | Keep `RESEARCH_STRATEGY_BUILDERS` causal & Decimal-based |
| `backend/app/services/` | Domain service modules: `accounts`, `audit`, `daily_risk`, `exceptions`, `executions`, `instruments`, `journal`, `market_data`, `orders`, `paper_execution`, `paper_workflow`, `portfolio`, `positions`, `research`, `risk_decisions`, `signals`, `strategies` | Business logic lives here, not in routers |
| `backend/app/api/` | `deps.py`, `security.py`, `schemas.py` (`StrictModel` request/response contracts), and 13 route modules under `routers/` | Keep response shapes typed & sanitized |
| `backend/tests/` | 22 pytest files (`149` tests passing cleanly) | Add deterministic, offline unit/integration/migration tests |
| `frontend/src/` | `App.tsx`, `api/client.ts`, `types.ts`, `theme.ts`, `styles.css`, `components/`, 13 pages in `pages/`, Vitest tests in `test/` | Preserve CSS theme vars & React memory-only token |
| `frontend/e2e/test_browser_workflow.py` | Standalone Playwright E2E runner booting Uvicorn + Vite + Chrome/Edge across full workflows | Re-run when changing auth, theme, or key UI flows |
| `data/sample/` | Frozen `lqdemo_daily.csv` synthetic sample (`LQDEMO@SAMPLE`) and `README.md` | **Do not modify frozen CSV hash** |
| `docs/` | Domain specs: `DATABASE_SCHEMA.md`, `DATABASE_MIGRATIONS.md`, `PERSISTENCE_ARCHITECTURE.md`, `MARKET_DATA_PROVIDERS.md`, `RESEARCH_ENGINE.md`, `RISK_MANAGEMENT.md`, `STRATEGY_FRAMEWORK.md`, `TEST_RESULTS.md`, `PHASE_4G_1B_REPORT.md`, and 3 strategy specs in `docs/strategies/` | Update docs whenever architecture or behavior changes |

---

## D. Features & Implementation Status

| Feature / Module | Description | Status | Relevant Source Paths | Known Limitations |
| :--- | :--- | :--- | :--- | :--- |
| Decimal Financial Arithmetic | `price`, `money`, `fee_cash`, `floor_units`, `to_decimal` | **IMPLEMENTED** | `backend/app/core/money.py` | None identified; binary floats/NaN/Inf rejected fail-closed |
| Secret Redaction & Auth Guard | Sequential log redaction + fail-closed `503`/`401` Bearer auth + rate limits + strict CORS | **IMPLEMENTED** | `backend/app/core/logging.py`, `backend/app/core/config.py`, `backend/app/api/security.py`, `backend/app/api/deps.py` | Per-IP rate limiter is in-process (single-worker); multi-worker deployment would need shared store |
| OHLCV Quality Validation | Rejects NaN, Inf, inverted high/low, non-positive prices, TZ offset duplicates | **IMPLEMENTED** | `backend/app/market_data/quality.py` | Depends on caller supplying holiday set for daily gap checks |
| NSE/BSE Exchange Calendar | Normalization + `Asia/Kolkata` session helpers + `KNOWN_NSE_BSE_HOLIDAYS` | **PARTIALLY IMPLEMENTED** | `backend/app/market_data/calendar.py` | Fixed 2024–2026 sample holiday set; lacks special Muhurat sessions, pre-2024 holidays, or auto-updating calendar |
| Broker Provider Adapters | `KiteConnectProvider`, `UpstoxProvider` (v3), `AngelOneSmartApiProvider` with rate-limiting/retries | **NEEDS VERIFICATION** | `backend/app/market_data/providers.py` | Verified under mocked HTTP tests only; live vendor API verification requires paid/active credentials not tested in CI |
| Historical CSV & Mock Ingestion | Local CSV & synthetic Mock provider with path-traversal block & provenance isolation | **IMPLEMENTED** | `backend/app/market_data/providers.py`, `backend/app/services/market_data.py` | CSV columns must match documented headers |
| Canonical Candle Resolution | Priority selection (`DEFAULT_REAL_SOURCE_PRIORITY`), `1d` IST session bucketing, synthetic quarantine, overlap warnings | **IMPLEMENTED** | `backend/app/services/market_data.py` | Intraday bucketing assumes exact UTC timestamp match after provider normalization |
| Corporate Actions & Position Continuity | `split`, `bonus`, optional `dividend` adjustment; immutable raw OHLCV; `PositionCorporateAction` audit & fractional carry | **PARTIALLY IMPLEMENTED** | `backend/app/market_data/corporate_actions.py`, `backend/app/services/positions.py`, `backend/app/research/engine.py` | `rights`, `merger`, and `other` emit manual-review warnings without automated math; reverse splits shrinking `< 1` share fail closed |
| Legend Strategies (3 Core) | `minervini` (SEPA Trend Template), `oneil` (CAN SLIM), `weinstein` (4-Stage + Mansfield RS) | **IMPLEMENTED** | `backend/app/strategies/legends/minervini.py`, `oneil.py`, `weinstein.py` | Fail closed when RS/benchmark or point-in-time `FundamentalSnapshot` data is absent |
| Experimental Strategies (4 Rules) | `sample_sma_volume`, `quant_momentum`, `quant_mean_reversion`, `quant_multifactor` | **EXPERIMENTAL** | `backend/app/strategies/sample_sma.py`, `backend/app/research/strategies.py` | Research/baseline rules; `sample_sma_volume` is explicitly fixture-only; none claim profitability |
| Remaining 16 Legend Strategies | `ryan`, `seykota`, `simons`, `tudor_jones`, `druckenmiller`, `dalio`, `buffett`, `munger`, `lynch`, `graham`, `greenblatt`, `bogle`, `pabrai`, `jhunjhunwala`, `kedia`, `veliyath` | **NOT IMPLEMENTED** | `backend/app/strategies/legends/__init__.py` | Explicit `NOT_IMPLEMENTED` registry entries raising `NotImplementedError` |
| Strategy Registry Architecture | Dual lookup: paper registry (`4` codes) vs research registry (`7` codes) | **PARTIALLY IMPLEMENTED** | `backend/app/strategies/registry.py`, `backend/app/research/strategies.py` | Split across two registries (`quant_*` exist only in `research/strategies.py`); consolidation queued for Phase 4G-3 |
| Multi-Stock Quantitative Scanner | Technical filters, `0–100` score reasons, CA adjustment mode, non-fabricated `market_cap` | **PARTIALLY IMPLEMENTED** | `backend/app/research/scanner.py`, `frontend/src/pages/MarketScannerPage.tsx` | No CSV export endpoint/download in UI yet; depends on user-ingested NSE/BSE universe data |
| Causal Backtester, Walk-Forward & Comparison | Multi-stock backtest, O(N) causal indicator precompute, embargoed walk-forward, CA adjustments, regime breakdown, `research_runs` persistence | **PARTIALLY IMPLEMENTED** | `backend/app/research/engine.py`, `backend/app/services/research.py` | Phase 4G-1B removed O(N^2) indicator/slicing bottlenecks; historical delisted constituent universe still missing (survivorship risk, Phase 4G-3) |
| Risk Engine & Daily Baseline Persistence | HWM drawdown, persisted `Asia/Kolkata` `DailyRiskSession` & `DailyRiskPositionBaseline`, dedup IDs, buy/sell DB ledger, fail-closed checks | **IMPLEMENTED** | `backend/app/risk/engine.py`, `backend/app/services/daily_risk.py`, `backend/app/services/paper_execution.py` | Single-account daily limits & drawdown persisted across restarts; portfolio sector/correlated concentration rules deferred to Phase 4G-3 |
| React UI Dashboard (13 Views + Theme) | Auth gate, Light/Dark theme persistence, all 13 operational & research pages | **IMPLEMENTED** | `frontend/src/` | Local/dev workstation UI; no multi-user auth/RBAC |
| Point-in-Time Fundamentals Pipeline | Automated historical quarterly EPS/sales/institutional ownership ingestion & DB storage | **NOT IMPLEMENTED** | `FundamentalSnapshot` dataclass (`framework.py`) | Fundamentals must currently be passed inline via API payload/test fixtures; planned Phase 4G-4 |
| Historical Survivorship-Free Universe | Delisting events, index historical membership snapshots | **NOT IMPLEMENTED** | — | Scanning/backtesting only covers currently loaded instruments; planned Phase 4G-3 |
| Live Order Routing & ₹10L Daily Experiment | Broker order submission, real money execution, automated ₹10L capital experiment, ML/RL | **NOT IMPLEMENTED** | `backend/app/execution/live_disabled.py` | Permanently disabled by policy (`live_order_routing_enabled() == False`, `is_paper = 1`) |

---

## E. Strategies & Research Engine

### Strategy Registries & Classifications

Two registries currently exist:
1. **`backend/app/strategies/registry.py` (`STRATEGY_REGISTRY`, 4 paper/trading strategies):** `sample_sma_volume`, `minervini`, `oneil`, `weinstein`. Exposed by `/api/v1/strategies/catalog`, signal generation (`/api/v1/signals/generate`), and paper trading.
2. **`backend/app/research/strategies.py` (`RESEARCH_STRATEGY_BUILDERS`, 7 research strategies across 7 categories):** Adds `quant_momentum` (`Momentum`), `quant_mean_reversion` (`Mean Reversion`), and `quant_multifactor` (`Multi-Factor`) alongside the 4 above (`minervini` = `Trend Following`, `weinstein` = `Breakout`, `oneil` = `Fundamental`, `sample_sma_volume` = `Volume-Based`).
3. **`backend/app/strategies/legends/__init__.py` (`LEGEND_STATUS`):** Tracks all 19 legendary investor modules (`3` `IMPLEMENTED`, `16` `NOT_IMPLEMENTED`).

### Implemented Strategy Logic & Constraints (`BaseStrategy`)

- **`minervini` (`MinerviniTrendTemplateStrategy`, >=252 bars):** Checks `close > SMA(50)`, `close > SMA(150)`, `close > SMA(200)`, `SMA(50) > SMA(150) > SMA(200)`, upward `SMA(200)` slope vs `t - 20`, `close >= 1.30 * low_52w`, `close >= 0.75 * high_52w`, plus RS (`universe_rs_rank >= 70` or causal 4-quarter weighted return >= benchmark). Fails closed (`UNAVAILABLE_DATA`) if RS/benchmark missing (`require_relative_strength=True`). Optional off-by-default VCP and breakout filters are tagged `experimental_filter`.
- **`oneil` (`ONeilCanSlimStrategy`, >=252 bars):** Requires audited point-in-time `FundamentalSnapshot` (`quarterly_eps_growth >= 0.25`, `annual_eps_growth >= 0.25`, `quarterly_sales_growth >= 0.25`, institutional sponsorship checks, `reported_at <= bar_time` anti-lookahead check), price within `15%` of 52w high breaking prior 10-day high, `volume >= 1.40 * prior_50d_avg_volume`, peer RS `>= 80` or benchmark RS outperformance, and benchmark `close > SMA(50)` & `SMA(200)`. Fails closed whenever fundamental or benchmark data is absent.
- **`weinstein` (`WeinsteinStageAnalysisStrategy`, >=252 daily or >=52 weekly bars):** Computes 30-week MA (`150` daily / `30` weekly), classifies `STAGE_1_BASING`, `STAGE_2_ADVANCING`, `STAGE_3_TOPPING`, `STAGE_4_DECLINING` using +/-`0.5%` slope band, checks prior consolidation box `<= 35%`, price breakout above base high, volume surge `>= 1.50x`, and causal Mansfield Relative Strength (`((RS / SMA(RS)) - 1) * 100 >= 0` or peer RS `>= 70`).
- **Experimental Quantitative Rules (`quant_momentum`, `quant_mean_reversion`, `quant_multifactor`, `sample_sma_volume`):** Built strictly with `Decimal` indicators and explicit stops (`quant_momentum`: `close > SMA(50)`, `ROC(63) >= 4%`, `ROC(126) >= 0%`, `50 <= RSI(14) <= 82`; `quant_mean_reversion`: `close > SMA(200)` and (`RSI(14) <= 40` or `Bollinger Z(20) <= -1.10`); `quant_multifactor`: >=`75/100` score across trend `30`, momentum `25`, volume `20`, RS `25`; `sample_sma_volume`: `10`-bar close/volume cross for fixture verification only).

### Scanner, Backtester, Walk-Forward & Known Limitations

- **Multi-Stock Scanner (`backend/app/research/scanner.py`):** Evaluates 6 transparent scoring buckets summing to `100` max points when sufficient history exists (`Trend Alignment /25`, `63-Bar Momentum ROC(63) /20`, `RSI(14) Regime /15`, `Breakout or Pullback Setup /20`, `Volume Surge RelVol(20) /10`, `Relative Strength /10`). Note: `docs/RESEARCH_ENGINE.md` previously summarized slightly different bucket weights in an older prose paragraph; actual code in `scanner.py` uses `25/20/15/20/10/10`.
- **Backtesting & Walk-Forward (`backend/app/research/engine.py`):**
  - Strictly causal bar loop: signals on bar `t` close queue next-open fills (`t+1`), bounded symmetrically by `volume_participation`, transaction `fee_bps`, and `slippage_bps`. Benchmark series slices strictly `<= cur_date`.
  - Corporate-action adjustment cutoff uses `causal_cutoff = end_date or active_dates[-1]`, preventing future post-split adjustments from leaking into historical walk-forward train slices (`ex_date > train_end_d` excluded during train optimization).
  - Analytics suppress `cagr_pct` when `< 90` calendar days and suppress `sharpe_ratio` / `sortino_ratio` when `< 30` observations; `sample_sufficiency` marks `< 60` bars (`INSUFFICIENT_HISTORY`) or `< 10` closed trades (`INSUFFICIENT_TRADES`).
  - **Known Limitations:** (1) Survivorship bias remains until delisted stocks and historical constituent dates are added in Phase 4G-3; (2) O'Neil fundamental backtests depend on caller-supplied `fundamentals_by_symbol` until Phase 4G-4 adds persistent PIT fundamentals; (3) Phase 4G-1B O(N) `precompute_series()` reduces multi-symbol latency by `67–94%` at a modest bounded per-run memory trade-off (`~5.1 MB` vs `2.0 MB` on 5x750).

---

## F. Database & Data Model

- **Engines & Connection:** Defaults to SQLite (`data/legendquant.db`, path configurable via `DATABASE_URL` in `.env`) with explicit SQLite `BEGIN` + `PRAGMA foreign_keys=ON` (`backend/app/database/session.py`). Compatible with PostgreSQL 16 (`docker-compose.yml` defines a local dev `postgres:16` service on `127.0.0.1:5432`).
- **Alembic Migrations (`alembic.ini`, `backend/alembic/versions/`):**
  1. `0001_initial_schema` — Baseline 12 tables (legacy string financial fields).
  2. `0002_phase2_financial_types_and_constraints` — Non-destructive conversion to `Numeric` decimals, `UTCDateTime`, paper-only check constraints, `peak_equity`, `orders.stop_price` + idempotency key, partial open-position index, `account_id`-scoped journal uniqueness.
  3. `0003_phase4d_market_data_providers` — Adds `instrument_symbol_mappings`, `corporate_actions`, `market_data_ingestion_logs`, and `instruments.sector`/`isin`/`lot_size`.
  4. `0004_phase4f_research_engine` — Adds `instruments.market_cap` and `research_runs`.
  5. `0005_phase4g1a_corporate_actions` — Adds `positions.original_*`, `fractional_entitlement`, and `position_corporate_actions`.
  6. `0006_phase4g1b_daily_risk_sessions` *(current `head`)* — Adds `daily_risk_sessions` (`uq_drs_account_session_date`) and `daily_risk_position_baselines` (`uq_drpb_session_position`).

### Complete 19-Table Inventory (`backend/app/models/tables.py`)

- **Reference & Market Data:** `instruments` (`(symbol, exchange)` unique, provenance & `is_sample` check), `instrument_symbol_mappings` (`(instrument_id, provider)` unique), `corporate_actions` (`(instrument_id, action_type, ex_date, source)` unique), `market_data_ingestion_logs`, `candles` (`(instrument_id, timeframe, bar_time, source)` unique, immutable raw OHLCV).
- **Strategies & Research:** `strategy_definitions` (`code` unique), `research_runs` (`run_type IN ('scanner', 'backtest', 'walk_forward', 'comparison')`).
- **Paper Accounts, Risk & Orders:** `accounts` (`ck_accounts_paper_only`: `is_paper = 1`, `account_type IN ('synthetic_demo', 'user_paper')`, `peak_equity >= initial_cash`), `risk_limits` (1:1 per account, `updated_at`), `daily_risk_sessions` (`(account_id, session_date)` unique IST baseline), `daily_risk_position_baselines` (`(session_id, position_id)` unique carried-position opening MTM), `signals` (`(strategy_id, instrument_id, timeframe, bar_time)` unique), `risk_decisions`, `orders` (`uq_order_account_idempotency`, `ck_orders_buy_requires_risk_decision`), `executions`.
- **Positions, Continuity & Ledger:** `positions` (partial unique open-position index `uq_positions_open_account_instrument_strategy`, state consistency checks, original + fractional entitlement fields), `position_corporate_actions` (`uq_pos_corp_action_once` idempotency), `journal_entries` (`(account_id, strategy_code, symbol, signal_time, exit_time)` unique), `audit_logs` (preserved across demo resets).

### Local Database Safety & Migration Precautions

- **Never delete `data/legendquant.db` to force migrations.** Back up first:
  ```powershell
  Copy-Item data\legendquant.db "data\legendquant.db.bak-$(Get-Date -Format yyyyMMdd-HHmmss)"
  ```
- Inspect revision with `.\.venv\Scripts\alembic.exe current`, then run `.\.venv\Scripts\alembic.exe upgrade head`. Never commit `*.db`, `.env`, or `.run/` backup artifacts (`.gitignore` already excludes them).

---

## G. API Documentation

Interactive Swagger (`/docs`), ReDoc (`/redoc`), and OpenAPI schema (`/openapi.json`) are enabled on the FastAPI app (`backend/app/main.py`). All protected routes require `Authorization: Bearer <API_TOKEN>` via `Depends(require_api_auth)`; request/response Pydantic models live in `backend/app/api/schemas.py`.

| Method | Route | Auth | Purpose | Request / Response Schema (`schemas.py`) |
| :--- | :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/health` | Public | Liveness & `live_trading_enabled` status check | `HealthResponse` |
| `GET` | `/api/v1/health/details` | Bearer | Authenticated DB connectivity (`SELECT 1`), dialect, rate-limit settings | `HealthDetailsResponse` |
| `GET` | `/api/v1/accounts` | Bearer | List paper & synthetic demo accounts | `list[AccountResponse]` |
| `POST` | `/api/v1/accounts` | Bearer | Create user paper account (`is_paper=1` enforced) | `AccountCreateRequest` / `AccountWithLimitsResponse` |
| `POST` | `/api/v1/accounts/demo/seed` | Bearer | Idempotently seed `synthetic_demo` account | `DemoSeedRequest` / `AccountWithLimitsResponse` |
| `POST` | `/api/v1/accounts/{account_id}/reset` | Bearer | Reset confirmed synthetic demo account (audit preserved) | `AccountResetRequest` / `AccountWithLimitsResponse` |
| `GET` | `/api/v1/instruments` | Bearer | List persisted instruments & provenance | `list[InstrumentResponse]` |
| `POST` | `/api/v1/instruments` | Bearer | Register NSE/BSE/SAMPLE instrument | `InstrumentCreateRequest` / `InstrumentResponse` |
| `GET` | `/api/v1/instruments/{instrument_id}/mappings` | Bearer | List provider symbol/token mappings | `list[InstrumentMappingResponse]` |
| `POST` | `/api/v1/instruments/{instrument_id}/mappings` | Bearer | Register/update provider mapping | `InstrumentMappingRequest` / `InstrumentMappingResponse` |
| `GET` | `/api/v1/instruments/{instrument_id}/corporate-actions` | Bearer | List persisted corporate actions for instrument | `list[CorporateActionResponse]` |
| `POST` | `/api/v1/market-data/ingest-sample` | Bearer | Ingest frozen `LQDEMO@SAMPLE` sample CSV | `SampleIngestResponse` |
| `GET` | `/api/v1/market-data/candles` | Bearer | List raw stored candles or resolved/CA-adjusted view (`resolved=true&adjustment_mode=...`) | `list[CandleResponse]` |
| `GET` | `/api/v1/market-data/providers` | Bearer | Provider config status, health, capabilities, recent log summary | `list[ProviderStatusResponse]` |
| `GET` | `/api/v1/market-data/coverage` | Bearer | Per-instrument session gaps, duplicates, invalid OHLCV, CA counts | `list[InstrumentCoverageResponse]` |
| `POST` | `/api/v1/market-data/ingest-historical` | Bearer | Fetch, validate & idempotently ingest NSE/BSE history | `HistoricalIngestRequest` / `HistoricalIngestResponse` |
| `GET` | `/api/v1/market-data/ingestion-logs` | Bearer | Query provider ingestion history | `list[IngestionLogResponse]` |
| `POST` | `/api/v1/market-data/scan` | Bearer | Legacy baseline `sample_sma_volume` scan across instruments | `MarketScanRequest` / `list[InstrumentScanResponse]` |
| `GET` | `/api/v1/strategies` | Bearer | List seeded DB strategy definitions | `list[StrategyResponse]` |
| `POST` | `/api/v1/strategies/seed-sample` | Bearer | Seed `sample_sma_volume` definition | `StrategyResponse` |
| `POST` | `/api/v1/strategies/seed-implemented` | Bearer | Seed all 4 implemented trading strategies | `list[StrategyResponse]` |
| `GET` | `/api/v1/strategies/catalog` | Bearer | Strategy metadata catalog (`minervini`, `oneil`, `weinstein`, `sample_sma_volume`) | `list[StrategyCatalogItemResponse]` |
| `POST` | `/api/v1/strategies/evaluate` | Bearer | Evaluate single strategy with optional `FundamentalSnapshot` | `StrategyEvaluateRequest` / `StrategyEvaluateResponse` |
| `GET` | `/api/v1/strategies/legends` | Bearer | Status map across all 19 legendary strategy codes | `list[LegendStatusResponse]` |
| `GET` | `/api/v1/signals` | Bearer | List persisted signals | `list[SignalResponse]` |
| `POST` | `/api/v1/signals/generate` | Bearer | Chronologically generate & persist strategy signals | `SignalGenerateRequest` / `list[SignalResponse]` |
| `GET` | `/api/v1/risk/limits/{account_id}` | Bearer | Read account risk limits | `RiskLimitResponse` |
| `PUT` | `/api/v1/risk/limits/{account_id}` | Bearer | Update account risk limits & kill switch | `RiskLimitsUpdateRequest` / `RiskLimitResponse` |
| `GET` | `/api/v1/risk/decisions` | Bearer | List persisted `RiskDecision` audit log | `list[RiskDecisionResponse]` |
| `POST` | `/api/v1/risk/evaluate` | Bearer | Evaluate candidate long entry via central Risk Engine & persisted IST baseline | `RiskEvaluateRequest` / `RiskEvaluationResponse` |
| `GET` | `/api/v1/risk/session/{account_id}` | Bearer | Get recalculated current `Asia/Kolkata` daily risk session baseline | `DailyRiskSessionResponse` |
| `GET` | `/api/v1/risk/sessions/{account_id}` | Bearer | List historical daily risk sessions for an account | `list[DailyRiskSessionResponse]` |
| `GET` | `/api/v1/orders` | Bearer | List paper orders | `list[OrderResponse]` |
| `POST` | `/api/v1/orders` | Bearer | Submit paper buy/sell order | `OrderCreateRequest` / `OrderResponse` |
| `POST` | `/api/v1/orders/{order_id}/execute` | Bearer | Simulate execution fill, update position, equity & journal | `OrderExecuteRequest` / `OrderWithExecutionsResponse` |
| `GET` | `/api/v1/positions` | Bearer | List paper positions with original/adjusted continuity fields | `list[PositionResponse]` |
| `POST` | `/api/v1/positions/{position_id}/close` | Bearer | Reconcile open CAs, sell & close position + write journal | `PositionCloseRequest` / `OrderResponse` |
| `GET` | `/api/v1/positions/{position_id}/corporate-actions` | Bearer | List CA continuity adjustments applied to a position | `list[PositionCorporateActionResponse]` |
| `POST` | `/api/v1/positions/reconcile-corporate-actions` | Bearer | Idempotently reconcile account open positions across CA ex-dates | `PositionReconcileRequest` / `PositionReconcileResponse` |
| `GET` | `/api/v1/portfolio/{account_id}` | Bearer | Portfolio cash, peak equity, realized/MTM unrealized P&L via resolved latest prices | `PortfolioSummaryResponse` |
| `GET` | `/api/v1/journal` | Bearer | List per-account closed trade journal entries | `list[JournalEntryResponse]` |
| `GET` | `/api/v1/audit-logs` | Bearer | List immutable audit events | `list[AuditLogResponse]` |
| `POST` | `/api/v1/backtests/run` | Bearer | Single-instrument simulator run with optional `adjustment_mode` | `BacktestRunRequest` / `BacktestRunResponse` |
| `POST` | `/api/v1/paper-trading/run-sample` | Bearer | Atomic sample paper-trading workflow run | `PaperWorkflowRunRequest` / `PaperRunSummaryResponse` |
| `GET` | `/api/v1/research/strategies` | Bearer | 7-category research library catalog + latest run metrics | `list[ResearchStrategyCatalogItemResponse]` |
| `POST` | `/api/v1/research/scanner` | Bearer | Run & optionally persist multi-stock NSE/BSE scan | `MultiStockScanRequest` / `MultiStockScanSummaryResponse` |
| `POST` | `/api/v1/research/backtest` | Bearer | Run & persist multi-stock causal research backtest | `ResearchBacktestRequest` / `ResearchBacktestResponse` |
| `POST` | `/api/v1/research/walk-forward` | Bearer | Run & persist embargoed walk-forward OOS validation | `WalkForwardRequest` / `WalkForwardResponse` |
| `POST` | `/api/v1/research/compare` | Bearer | Side-by-side multi-strategy backtest comparison | `StrategyComparisonRequest` / `StrategyComparisonResponse` |
| `GET` | `/api/v1/research/runs` | Bearer | List persisted quantitative research runs | `list[ResearchRunSummaryResponse]` |
| `GET` | `/api/v1/research/runs/{run_id}` | Bearer | Load full persisted `summary_json` payload for a run | `ResearchRunDetailResponse` |

---

## H. Installation & Development Setup (Windows PowerShell)

### Prerequisites
- Python `3.11+` (`3.13.17` verified)
- Node.js & npm (`v26.15.1` / `npm 11.21.3` verified; Vite 6 requires modern Node LTS+)
- Git
- Optional: Docker Desktop (only if running PostgreSQL 16 via `docker-compose.yml`), Chrome/Edge + Python `playwright` (for `frontend/e2e/test_browser_workflow.py`)

### 1. Clone, Virtual Environment & Dependencies
```powershell
git clone https://github.com/raghavpahune/legendquant-ai.git
cd legendquant-ai

# Create local Python virtual environment and install pinned or compatible packages
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\pip.exe install -r backend\requirements.lock

# Frontend dependencies
Set-Location frontend
npm.cmd install
Set-Location ..
```

### 2. Environment Configuration
Copy `.env.example` to `.env` and populate `API_TOKEN` with your own local random secret (never commit `.env` or reuse placeholder strings in shared environments):
```powershell
Copy-Item .env.example .env
```
Safe `.env.example` variable reference:
- `DATABASE_URL` — Leave blank for SQLite at `data/legendquant.db`, or supply local Postgres DSN (`postgresql+psycopg://user:pass@127.0.0.1:5432/legendquant`).
- `API_TOKEN` — Required non-empty secret token for `/api/v1/*` routes (`503` fail-closed if empty).
- `HOST` / `PORT` — Bind host (`127.0.0.1` default) and port (`8000` default).
- `HISTORICAL_DATA_DIR` — Optional local CSV directory (defaults to `data/historical`).
- `KITE_API_KEY`, `KITE_ACCESS_TOKEN`, `UPSTOX_ACCESS_TOKEN`, `ANGEL_API_KEY`, `ANGEL_JWT_TOKEN` — Optional broker market-data tokens (data-only; order routing disabled).

### 3. Database Initialization & Start Servers
```powershell
# Apply Alembic migrations to latest schema (0005)
.\.venv\Scripts\alembic.exe upgrade head

# Terminal 1: FastAPI backend (strictly localhost-bound; configure API_TOKEN in .env first)
$env:PYTHONPATH = "$PWD\backend"
.\.venv\Scripts\uvicorn.exe app.main:app --host 127.0.0.1 --port 8000

# Terminal 2: Vite frontend dev server (open http://127.0.0.1:5173)
Set-Location frontend
npm.cmd run dev
```

---

## I. Testing & Quality Assurance

Every check below was verified after **Phase 4G-1B** (details in [`docs/TEST_RESULTS.md`](docs/TEST_RESULTS.md)):

| Suite / Check | Exact Command (from Repo Root unless noted) | Verified Result (`Phase 4G-1B`) |
| :--- | :--- | :--- |
| Full Backend Regression | `.\.venv\Scripts\pytest.exe -v` | **149 passed, 0 failed, 0 skipped** (`34.61s`) |
| TypeScript Check | `Set-Location frontend ; npx.cmd tsc --noEmit` | **Exit 0** (0 errors) |
| Frontend Unit & UI Tests | `Set-Location frontend ; npm.cmd test -- --run` | **15 passed, 0 failed** (`client.test.ts`: 7, `App.test.tsx`: 8) |
| Frontend Production Build | `Set-Location frontend ; npm.cmd run build` | **Exit 0** (`dist/assets/index-Bbhi-ju5.js` in `1.74s`) |
| Real Browser E2E Workflow | `python frontend/e2e/test_browser_workflow.py` | **PASSED** (13 views, Daily Risk Baseline/History, Light/Dark persistence, auth gate, Scanner, Research, paper cycle) |
| Reproducible Benchmark | `.\.venv\Scripts\python.exe scripts/benchmark_research.py` | **-66.6% to -94.4%** latency improvement (`10x750`: `10.15s -> 1.04s`) with exact financial equivalence |

**Known Unverified Areas (`NEEDS VERIFICATION`):**
- Live HTTP calls against Zerodha Kite Connect, Upstox v3, and Angel One SmartAPI servers remain unverified without active vendor credentials; automated suite exercises HTTP adapters against deterministic mocks.
- Local Postgres 16 integration tests were not executed in this SQLite test run (models and Alembic SQL avoid SQLite-only types, though Postgres CI runs should still be verified before production DB cutover).

---

## J. GitHub & Version History

- **GitHub Repository:** `https://github.com/raghavpahune/legendquant-ai`
- **Default Branch:** `master`
- **Latest Checkpoint Tag:** `phase4g1b-risk-performance` (following `phase4g1a-corporate-actions`)

| Milestone Tag | Commit SHA | Summary |
| :--- | :--- | :--- |
| `phase4a-baseline` | `7bc0d60` | Baseline after Phases 1–3, SQLite atomicity, fail-closed auth & HTTP 500 fix |
| `phase4b-minervini` | `34ff5c6` | Causal Strategy Framework & Mark Minervini Trend Template |
| `phase4b-verified` | `843e1a0` | Swagger `/docs` restoration & 9-criteria Minervini verification |
| `phase4c-oneil-weinstein` | `e6f8104` | William O'Neil CAN SLIM & Stan Weinstein Stage Analysis |
| `phase4d-market-data` | `873e31a` | NSE/BSE market-data provider adapters, calendar, symbol mapping & Alembic `0003` |
| `phase4e-data-manager` | `ebdcc95` | Light/Dark theme system, Historical Data Manager, Provider Health & Data Coverage |
| `phase4f-research-engine` | `2abae18` | Multi-Stock Scanner, 7-category Research Engine, Walk-Forward & Alembic `0004` |
| `phase4g1a-corporate-actions` | `3048137` | Canonical candle source resolution, Decimal CA engine, position continuity & Alembic `0005` |
| `phase4g1b-risk-performance` | *Current HEAD* | Persisted `Asia/Kolkata` daily risk sessions (`0006`) + O(N) causal indicator & backtest optimization |

### Contributor Git Workflow
```powershell
git checkout master
git pull origin master
git checkout -b feat/phase4g-2-calendar-backfill
# Run full tests before committing; never force-push or rewrite master history
```

---

## K. Current Project Status

- **Verified Baseline Status:**
  - **Phase 4G-1A (`3048137`, `phase4g1a-corporate-actions`)** and **Phase 4G-1B (`phase4g1b-risk-performance`)** ARE **IMPLEMENTED, TESTED, AND VERIFIED** — evidenced by `0006_phase4g1b_daily_risk_sessions`, `backend/app/services/daily_risk.py`, `indicators.py` O(N) series + `precompute_series()`, `149` passing backend tests, `15` passing frontend tests, Vite production build, and Chrome E2E verification.
  - Resolved in Phase 4G-1B: (1) persisted `Asia/Kolkata` daily risk baselines (`DailyRiskSession`, `DailyRiskPositionBaseline`) across restarts and midnight transitions without P&L/fee double-counting; (2) O(N^2) slicing/recomputation bottlenecks in indicators & `research/engine.py`, plus the standalone `app.research` circular import.

- **Remaining Open Phase 4G Audit Gaps (Still Unresolved / Deferred to Phase 4G-2+):**
  1. **Limited Holiday Calendar (`calendar.py`):** Only a curated static set of 2024–2026 holidays is embedded.
  2. **Survivorship Bias & Delisting Absence:** No point-in-time index constituent history or delisted-equity records exist yet.
  3. **Point-in-Time Fundamental Ingestion Missing:** `oneil` requires inline `FundamentalSnapshot`; no automated audited earnings/sales/institutional DB loader exists.
  4. **16 Unimplemented Strategy Modules & Dual Registry:** 16 legend modules stay `NOT_IMPLEMENTED`; trading and research registries (`registry.py` vs `research/strategies.py`) remain separate.
  5. **Portfolio Sector & Concentration Risk Rules:** Single-account daily loss & HWM drawdown persist cleanly, while sector/correlated concentration rules remain deferred to Phase 4G-3.
  6. **Live Broker Feed Verification:** Kite, Upstox, and Angel One adapters lack real credential integration testing.

---

## L. Future Roadmap (Proposed Milestones — Not Implemented)

> **Important:** `Phase 4G-2` through `Phase 4G-4` and later strategy phases below are **PROPOSED ROADMAP ITEMS ONLY** and are **NOT IMPLEMENTED**. `Phase 4G-1B` (`phase4g1b-risk-performance`) has shipped.

- **Phase 4G-1A (Completed at `3048137`):** Canonical multi-source candle resolution, Decimal corporate-action engine (`split`/`bonus`/`dividend`), open-position continuity (`0005`).
- **Phase 4G-1B (Completed at `phase4g1b-risk-performance`):** Persisted `Asia/Kolkata` daily risk sessions & carried-position baselines (`0006`), plus O(N) causal indicator series & `precompute_series()` optimization (`67–94%` speedup).
- **Phase 4G-2 (Planned — Next Milestone):** Dynamic / complete NSE & BSE exchange calendar coverage, multi-chunk historical backfill orchestration, benchmark corporate-action alignment & missing-history UX analytics.
- **Phase 4G-3 (Planned):** Historical survivorship-free universe & delisting modeling, persisted DB sector/concentration/correlated-exposure risk rules, market-data-less fail-closed risk audits, and consolidation of trading (`STRATEGY_REGISTRY`) & research (`RESEARCH_STRATEGY_BUILDERS`) registries + scanner CSV export.
- **Phase 4G-4 (Planned):** Point-in-time fundamental data schema & ingestion pipeline (`reported_at` publication lag enforcement for `oneil`, future Buffett/Graham/Lynch/Munger value strategies).
- **Later Strategy & Experiment Expansion (Planned):** Gradual research & independent test suites for the remaining 16 legend modules, and eventual strictly paper-only scheduled ₹10L deployment experiments once data integrity and risk persistence gates pass.

---

## M. Important Development Rules

1. **Preserve Architecture:** Enhance existing services, Pydantic schemas, and React components rather than rewriting or parallel-implementing subsystems.
2. **Preserve Light/Dark Theme:** Use CSS custom properties in `frontend/src/styles.css` and `frontend/src/theme.ts`. Never introduce hardcoded hex colors or alternate theme state.
3. **Backward-Compatible Migrations:** All DB changes require additive, reversible Alembic migrations verified on both fresh and pre-populated SQLite databases. Never wipe rows to pass migrations.
4. **Decimal Precision Only:** Use `Decimal` helpers (`backend/app/core/money.py`) for prices, cash, shares, fees, ratios, and P&L. Never use Python binary `float` or silent coercion.
5. **Preserve Market-Data Provenance:** Maintain strict `synthetic_sample`, `historical_import`, and `broker_feed` separation; never substitute synthetic fixtures when real feeds fail.
6. **Prevent Look-Ahead Bias:** Strictly enforce `bar_date <= as_of_date`, next-open execution, embargo gaps, and future corporate-action cutoffs.
7. **Keep Synthetic & Real Data Separate:** Real NSE/BSE research and scans default to `real_only`; flag any sample inclusion visibly in UI and run logs.
8. **Keep Live Trading Disabled:** Never modify `live_order_routing_enabled()` (`False`), remove `is_paper = 1` DB constraints, or wire live broker order placement endpoints.
9. **Protect Credentials & Secrets:** Never log, hardcode, return to UI, or commit `.env`, API tokens, broker credentials, or database files (`data/*.db`).
10. **Tests Required for Every Change:** Add deterministic offline backend/frontend tests and run full regression (`pytest`, `tsc --noEmit`, `vitest`, `vite build`, E2E when UI flows change) before claiming success.
11. **Honest Performance Reporting:** Never present backtest outputs—especially synthetic fixtures or insufficient-trade samples—as proof of live profitability.

---

## N. Claude Code Handoff Instructions

When starting a new session on this codebase with Claude Code, execute the following checklist in order:

1. Clone `https://github.com/raghavpahune/legendquant-ai.git` (`master` branch) cleanly into a fresh workspace and copy `.env.example` to `.env` with a local `API_TOKEN`.
2. Read `PROJECT_HANDOFF.md` completely alongside `README.md` and relevant `docs/*.md` files.
3. Inspect recent Git state (`git log -n 10 --oneline --decorate`, `git tag`, `git status`) and Alembic head (`alembic current`).
4. Inspect the **actual Python and TypeScript source files** before trusting any prose comment or roadmap note.
5. Run the complete baseline checks before writing code:
   - `.\.venv\Scripts\pytest.exe -v`
   - `cd frontend ; npx.cmd tsc --noEmit ; npm.cmd test -- --run ; npm.cmd run build`
6. Check Section K/L (`Phase 4G-1B` onwards) and confirm with the user which milestone or fix is currently approved.
7. Propose a small, reviewable, single-milestone implementation plan **before** editing code or adding migrations. **Explicitly ask the user for approval before any destructive database operation, schema redesign, or cross-module architectural change.**
8. Implement incrementally without altering unrelated working subsystems.
9. Run full backend & frontend regression suites, TypeScript checks, production build, and browser E2E after edits.
10. Review `git diff` for leaked secrets, DB artifacts, hardcoded theme hex colors, or accidental live-trading changes; commit and push only verified changes to GitHub.
11. Update `PROJECT_HANDOFF.md`, `docs/*.md`, and `README.md` whenever database tables, endpoints, milestone status, or architecture change.
