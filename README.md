# LegendQuant AI

A paper-trading research and simulation platform built around exact `Decimal` financial arithmetic, deterministic OHLC simulation, and explicit risk controls.

> **Safety Notice:** Live broker routing is intentionally disabled (`backend/app/execution/live_disabled.py`). Sample data in `data/sample/lqdemo_daily.csv` is synthetic (`LQDEMO` on `SAMPLE`) and `DEMO_V1` fee/slippage assumptions are non-statutory placeholders.

---

## Current Repository Status (Phase 4G-1B)

- **Implemented & Verified:**
  - Decimal financial math (`backend/app/core/money.py`) rejecting binary floats, `NaN`, `Infinity`, and negative prices/fees.
  - Multi-secret & DB-credential log redaction (`backend/app/core/logging.py`) across `API_TOKEN`, `DATABASE_URL`, and broker credentials, plus fail-closed `API_TOKEN` config check (`backend/app/core/config.py`).
  - NSE/BSE Market-Data Provider Infrastructure (`backend/app/market_data/calendar.py`, `providers.py`, `docs/MARKET_DATA_PROVIDERS.md`):
    - OHLCV/timestamp quality validation (`quality.py`), frozen synthetic sample loader (`sample.py`), exchange calendar (`calendar.py`), `Asia/Kolkata` timestamp normalization, NSE/BSE symbol normalization, and holiday-aware session validation.
    - `LicensedCsvMarketDataProvider` (local historical & Bhavcopy CSV import with path-traversal protection and `sample_file` isolation) and deterministic `MockMarketDataProvider`.
    - Resilient rate-limited broker adapters (`KiteConnectProvider`, `UpstoxProvider` v3, `AngelOneSmartApiProvider`) failing closed when credentials are omitted.
    - Persistent instrument symbol mappings, corporate actions, nullable `market_cap`, and provider ingestion audit logs (`0004_phase4f_research_engine`).
  - Multi-Stock Intelligence & Quantitative Research Engine (`backend/app/research/`, `docs/RESEARCH_ENGINE.md`):
    - Multi-stock NSE/BSE scanner with transparent 0–100 scoring, explicit provenance filtering (`real_only` default), RSI(14), ATR(14), SMA 20/50/150/200, Relative Volume, RS Rank, breakout/pullback flags, and non-fabricated `market_cap`.
    - Categorized Strategy Research Library across all 7 categories (`Momentum`, `Trend Following`, `Mean Reversion`, `Breakout`, `Volume-Based`, `Fundamental`, `Multi-Factor`).
    - Causal multi-stock historical backtester, transaction-cost & slippage modeling, benchmark excess return, market-regime breakdown, chronological walk-forward validation with embargo gaps, side-by-side strategy comparison, sample-sufficiency suppression guards (`<90d` CAGR, `<30` observations Sharpe/Sortino), and persisted `research_runs` history (`16` DB tables at `0004_phase4f_research_engine`).
  - Causal Strategy Framework (`backend/app/strategies/framework.py`, `registry.py`), extended `Decimal` indicators & O(N) causal series (`indicators.py`), precomputed zero-copy backtest evaluation (`research/engine.py`), experimental `sample_sma_volume` baseline (`sample_sma.py`), three implemented investor strategies (`minervini`, `oneil`, `weinstein`), and research rules (`quant_momentum`, `quant_mean_reversion`, `quant_multifactor`).
  - Risk engine (`backend/app/risk/engine.py`) and persisted `Asia/Kolkata` daily risk baseline engine (`backend/app/services/daily_risk.py`, `0006_phase4g1b_daily_risk_sessions`, `docs/RISK_MANAGEMENT.md`) with high-water-mark drawdown, carried-position opening mark snapshots (`DailyRiskPositionBaseline`), fee inclusion without double-counting, and midnight transitions.
  - Paper-trading simulator (`backend/app/execution/paper/simulator.py`) with symmetric buy/sell liquidity participation limits, partial fills/exits, open-position & order/cost accounting, conservative intrabar stop-before-target ambiguity handling, and same-bar re-entry prevention.
  - Hardened SQLAlchemy models (`backend/app/models/tables.py`) using `Numeric` precision, `UTCDateTime`, paper-only check constraints, and account-scoped uniqueness (`docs/DATABASE_SCHEMA.md`).
  - Alembic migration system (`alembic.ini`, `backend/alembic/`, `docs/DATABASE_MIGRATIONS.md`) supporting SQLite batch migrations and PostgreSQL compatibility.
  - Atomic database persistence services (`backend/app/services/`, `docs/PERSISTENCE_ARCHITECTURE.md`) connecting sample data -> validation -> strategy -> risk -> orders -> executions -> positions -> trade journal -> audit logs.
  - FastAPI backend (`backend/app/main.py`, `backend/app/api/`) with fail-closed Bearer token auth (`503` when unset, `401` on invalid), sliding-window rate limiting, strict CORS allowlist, security headers, and sanitized error responses.
  - React + Vite + TypeScript frontend (`frontend/`) with all 13 views connected to FastAPI endpoints, full application-wide Light Mode & Dark Mode (system preference + persisted override across refreshes), Multi-Stock Scanner + Stock Research Detail, Categorized Strategy Library, Quantitative Research Engine (`Backtest & Performance Analytics`, `Strategy Comparison`, `Walk-Forward Validation`, `Research History`), Historical Data Manager, Provider Health Dashboard, Data Coverage & Quality Audit, and complete paper-trading workflow.
  - Automated backend `pytest` suite (`backend/tests/`), frontend Vitest suite (`frontend/src/test/`), and Chrome Playwright E2E workflow (`frontend/e2e/test_browser_workflow.py`).
- **Planned for Future Phases (Not Yet Implemented):**
  - `₹10` lakh daily capital deployment experiments & scheduled paper-desk automation (Phase 4G+)
  - Remaining 16 strategy research modules in `strategies/legends/`
  - Machine-learning / reinforcement-learning workflows
  - Live trading remains strictly disabled (`live_order_routing_enabled() == False`, `is_paper = 1`).

---

## Risk & Financial Calculation Rules

### Precision & Rounding (`backend/app/core/money.py`)
- Binary `float`, `bool`, `NaN`, `sNaN`, and `Infinity` inputs are rejected across all financial helpers.
- Prices (`price()`) require `>= 0` and round to `0.0001` (`ROUND_HALF_UP`).
- Cash/P&L (`money()`) round to `0.01` (`ROUND_HALF_UP`); non-negative balances/notional/fees enforce `>= 0`.
- Unit sizing (`floor_units()`) uses `ROUND_FLOOR` and returns `0` when budget or stop distance is `<= 0`.

### High-Water-Mark Drawdown (`backend/app/risk/engine.py`)
- `RiskState.peak_equity` starts at `initial_cash` and updates whenever account equity exceeds the prior peak.
- `peak_equity` **never resets** across trading days.
- `drawdown = (peak_equity - current_equity) / peak_equity`
- Entries are rejected when `drawdown >= max_drawdown_fraction`.

### Daily-Loss Calculation (`backend/app/risk/engine.py`)
- Daily baselines reset whenever the bar timestamp's `Asia/Kolkata` calendar date advances:
  - `session_start_equity` snapshots total account equity (cash + mark-to-market open positions) at the start of the new `Asia/Kolkata` trading date.
  - Any carried open position updates its daily mark reference (`day_mark_price`) to the prior session close so overnight gaps/moves belong to the new day without double-counting.
- Daily loss formula:
  ```text
  daily_net_pnl = daily_realized_pnl + daily_unrealized_pnl - daily_trading_costs
  daily_loss    = max(0, -daily_net_pnl)
  daily_limit   = daily_start_equity * max_daily_loss_fraction
  ```
- Entries are rejected when `daily_loss >= daily_limit`.

### Paper Simulator Execution Rules (`backend/app/execution/paper/simulator.py`)
- Signals are evaluated at bar close using an `O(PERIOD)` rolling window (zero look-ahead).
- Open-bar execution precedence: `stop_gap` (`open <= stop`) -> `target_gap` (`open >= target`) -> prior-bar scheduled exit (`sma_exit` or carried partial exit).
- Intrabar ambiguity assumption: OHLC bars do not record whether high or low occurred first; if a single candle touches both stop and target, the simulator conservatively executes the **protective stop first**.
- Both buys and sells are capped by `floor(bar.volume * volume_participation)`. Zero volume prevents execution on that bar; partial exits leave remaining shares open and scheduled to complete on subsequent bars.
- Any exit fill on a candle blocks same-bar re-entry.

---

## Security & Future FastAPI Auth Requirements

- **Fail-Closed Authentication (Phase 2 Requirement):** `Settings.api_token` defaults to `""` in `.env.example` so local offline CLI/test scripts can run without dummy tokens. When FastAPI endpoints are introduced, auth middleware/dependencies **must** call `settings.require_api_token()` (or deny all requests with HTTP 500/401 when `API_TOKEN` is unset) and use constant-time token comparison (`hmac.compare_digest`). Never bypass authentication when `api_token` is empty.
- **Secret Redaction (`backend/app/core/logging.py`):** `SecretFilter` and `RedactingFormatter` redact `API_TOKEN`, `DATABASE_URL` embedded credentials, `://user:password@` patterns, and sensitive broker env vars sequentially across both log messages and exception tracebacks.

---

## Startup & Verification (Windows PowerShell)

### 1. Backend API Server
Set `API_TOKEN` in `.env` (authentication fails closed with `503` if unset):

```powershell
# Run migrations
.\.venv\Scripts\alembic.exe upgrade head

# Start FastAPI locally (bound strictly to 127.0.0.1)
$env:PYTHONPATH = "C:\Users\Lenovo\legendquant-ai\backend"
$env:API_TOKEN = "replace-with-local-dev-token"
.\.venv\Scripts\uvicorn.exe app.main:app --host 127.0.0.1 --port 8000
```

### 2. Frontend Dashboard (`frontend/`)
```powershell
cd frontend
npm.cmd install
npm.cmd run dev
```
Open `http://127.0.0.1:5173` and enter the matching `API_TOKEN` when prompted.

### 3. Automated Tests & Production Build
```powershell
# Backend regression suite
.\.venv\Scripts\pytest.exe -v

# Frontend unit tests & build
cd frontend
npm.cmd test
npm.cmd run build

# Real Chrome E2E workflow (requires playwright + Chrome/Edge)
cd ..
python frontend\e2e\test_browser_workflow.py
```

For schema, migration, transaction, risk, and strategy documentation see:
- [`docs/DATABASE_SCHEMA.md`](docs/DATABASE_SCHEMA.md)
- [`docs/DATABASE_MIGRATIONS.md`](docs/DATABASE_MIGRATIONS.md)
- [`docs/PERSISTENCE_ARCHITECTURE.md`](docs/PERSISTENCE_ARCHITECTURE.md)
- [`docs/RISK_MANAGEMENT.md`](docs/RISK_MANAGEMENT.md)
- [`docs/MARKET_DATA_PROVIDERS.md`](docs/MARKET_DATA_PROVIDERS.md)
- [`docs/RESEARCH_ENGINE.md`](docs/RESEARCH_ENGINE.md)
- [`docs/TEST_RESULTS.md`](docs/TEST_RESULTS.md)
- [`docs/PHASE_4G_1B_REPORT.md`](docs/PHASE_4G_1B_REPORT.md)
- [`docs/STRATEGY_FRAMEWORK.md`](docs/STRATEGY_FRAMEWORK.md)
- [`docs/strategies/MINERVINI_TREND_TEMPLATE.md`](docs/strategies/MINERVINI_TREND_TEMPLATE.md)
- [`docs/strategies/ONEIL_CAN_SLIM.md`](docs/strategies/ONEIL_CAN_SLIM.md)
- [`docs/strategies/WEINSTEIN_STAGE_ANALYSIS.md`](docs/strategies/WEINSTEIN_STAGE_ANALYSIS.md)
