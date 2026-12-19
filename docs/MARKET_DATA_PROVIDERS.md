# NSE/BSE Market-Data Provider Architecture (`Phase 4D`)

This document describes the extensible market-data provider architecture implemented in `backend/app/market_data/`, its persistence layer (`backend/app/services/`), database tables (`backend/app/models/tables.py`, migration `0003_phase4d_market_data_providers`), FastAPI endpoints, and evaluated Indian equity data sources.

> **Strict Separation Rules:**
> - Providers ingest and normalize market data **only** (`live_trading_enabled == False`, zero order routing).
> - Failed or unconfigured providers **fail closed** (`ProviderNotConfiguredError` / `ProviderRateLimitError` / `ProviderRequestError`) and **never substitute synthetic data**.
> - `synthetic_sample` instruments (`LQDEMO@SAMPLE` backed by frozen `data/sample/lqdemo_daily.csv`) remain completely isolated from real/historical/mock `NSE`/`BSE` equities.

---

## 1. Provider Architecture Overview

- **Abstract Interface (`BaseMarketDataProvider` in `backend/app/market_data/providers.py`):**
  - `name` and static `ProviderCapabilities` metadata (supported exchanges, daily/intraday timeframes, corporate-action support, pricing, rate limits, coverage, license notes).
  - `is_configured()` -> environment-driven check (never hardcoded secrets).
  - `check_health()` -> `ProviderHealthStatus` (`healthy`, `unconfigured`, `degraded`, `unreachable`, latency).
  - `lookup_instrument(symbol, exchange)` -> `InstrumentMetadataRecord`.
  - `fetch_historical_bars(request: HistoricalFetchRequest)` -> `HistoricalFetchResult` containing Decimal OHLCV `Bar` records, optional `CorporateActionRecord` items, and metadata.
- **Resilience & Rate Limiting (`ProviderRateLimiter` + `HttpResilientProvider`):**
  - Thread-safe token/interval rate limiter tuned per provider limit (`KiteConnectProvider` = 3 req/s, `UpstoxProvider` = 50 req/s, `AngelOneSmartApiProvider` = 3 req/s).
  - Exponential backoff retries on transient HTTP 5xx, network/timeout errors, and rate-limit responses (HTTP 429 / HTTP 403 `"access rate"` / Angel One `errorcode == "AB1021"`).
  - Immediate fail-closed rejection on HTTP 401 authentication errors without futile retries.
- **Indian Exchange Calendar & Symbol Normalization (`backend/app/market_data/calendar.py`):**
  - `normalize_exchange_symbol`: normalizes `RELIANCE.NS`, `NSE:RELIANCE-EQ`, `500325.BO`, `BOM:500325`, rejecting exchange conflicts or unsupported exchanges.
  - `normalize_market_timestamp`: converts bare dates, NSE Bhavcopy `%d-%b-%Y` dates, naive IST broker strings, and UTC/offset timestamps into timezone-aware `Asia/Kolkata` ISO-8601 strings (stored as UTC `DateTime` in DB).
  - `is_indian_session_time`: verifies NSE/BSE equity intraday timestamps fall inside Monday–Friday `09:15–15:30 IST`.
  - `missing_exchange_sessions`: detects missing trading weekdays excluding documented `KNOWN_NSE_BSE_HOLIDAYS`.

---

## 2. Evaluated Providers: Capabilities, Pricing, Limits & Blockers

| Provider | Key Adapter / Endpoint | Supported Data & History | Official Pricing & Licensing | Documented Rate Limits | Current Repo Status & Access Blocker |
| --- | --- | --- | --- | --- | --- |
| **Licensed Historical CSV (`historical_csv`)** | `LicensedCsvMarketDataProvider` (local files inside `HISTORICAL_DATA_DIR`) | Daily & intraday OHLCV + CSV corporate actions (`split`, `dividend`, etc.) | Free locally; user responsible for underlying NSE/BSE/vendor CSV license | Local I/O (none) | **Working offline** (rejects path traversal & `sample_file` rows) |
| **Mock Provider (`mock`)** | `MockMarketDataProvider` (in-memory deterministic fixtures) | Daily & intraday OHLCV + corporate actions (`NSE`, `BSE`) | Free test-only adapter | Unlimited in-memory | **Working offline** (used in automated tests & deterministic verification) |
| **Zerodha Kite Connect (`kite_connect`)** | `GET /instruments/historical/{instrument_token}/{interval}` | `minute`..`60minute`, `day` across NSE & BSE | Personal free tier **excludes historical data**; requires paid **Connect Plan (INR 500/month per API key)** + developer terms | **3 req/sec** on historical endpoint (`HTTP 429` on excess) | **Implemented & verified via `httpx.MockTransport`**; live HTTP calls blocked until paid `KITE_API_KEY` + `KITE_ACCESS_TOKEN` are provisioned |
| **Upstox API v3 (`upstox`)** | `GET /v3/historical-candle/{instrumentKey}/{unit}/{interval}/{to}[/{from}]` (**v2 historical API deprecated**) | `days`/`weeks` since **Jan 2000** (1 decade/req); intraday (`1m`..`60m`) since **Jan 2022** | Included for Upstox account holders via OAuth (`UPSTOX_ACCESS_TOKEN`) | **50 req/sec, 500 req/min, 2000 req/30min** | **Implemented & verified via `httpx.MockTransport`**; live HTTP calls blocked until active OAuth `UPSTOX_ACCESS_TOKEN` is supplied |
| **Angel One SmartAPI (`angel_one`)** | `POST /rest/secure/angelbroking/historical/v1/getCandleData` | `ONE_DAY`, `1m`..`60m` across NSE & BSE via numeric `symboltoken` | Free for active Angel One trading accounts (`ANGEL_API_KEY`, `ANGEL_JWT_TOKEN` via TOTP login) | **3 req/sec, 180 req/min, 5000 req/hour** (throttles via `HTTP 403` / `AB1021`) | **Implemented & verified via `httpx.MockTransport`**; live HTTP calls blocked until active SmartAPI session credentials are configured |
| **Official NSE / BSE Institutional Data Services** | Direct exchange feeds vs authorized vendors (e.g., TrueData, Global Datafeeds) | Official exchange tick/EOD feeds; public BSE Bhavcopy archives | NSE non-display/enterprise feeds start around **₹20,00,000+/yr** (15-min delayed ~₹1,40,000/yr); BSE institutional feeds **₹5,00,000+/yr**; unauthorized scraping prohibited | Contract-defined per tier | **Architectural boundary documented**; users with licensed CSV/Bhavcopy files can ingest directly via `LicensedCsvMarketDataProvider` |

---

## 3. Environment Configuration & Secret Protection

Add optional variables to `.env` (see `.env.example`, never commit `.env`):

```env
HISTORICAL_DATA_DIR=
MARKET_DATA_TIMEOUT_SECONDS=10.0

KITE_API_KEY=
KITE_ACCESS_TOKEN=
UPSTOX_ACCESS_TOKEN=
ANGEL_API_KEY=
ANGEL_JWT_TOKEN=
```

- `Settings.sensitive_secrets()` registers every configured provider key/token with `configure_logging(...)` (`backend/app/core/logging.py`) and HTTP exception handlers (`backend/app/main.py`) so secrets never appear in logs, UI responses, or tracebacks.

---

## 4. Persistence Workflow & API Endpoints

Every historical ingestion request passes through `ingest_from_provider(...)` (`backend/app/services/market_data.py`):

```text
API Request -> normalize symbol/exchange -> resolve stored InstrumentSymbolMapping token (if any)
-> provider.fetch_historical_bars() -> [fail closed & log 'failed' row on error; 0 synthetic bars]
-> OHLCV/timestamp/intraday-session validation -> exchange holiday & missing-session check
-> idempotent Candle & CorporateAction DB persistence -> MarketDataIngestionLog ('success' | 'partial')
```

### Authenticated Endpoints (`/api/v1/...`, Bearer `API_TOKEN` required)

| Method & Path | Purpose |
| --- | --- |
| `GET /api/v1/market-data/providers` | Returns health (`healthy`/`unconfigured`/`unreachable`), recent success/error history (`last_success_at`, `last_error_at`), & capability matrix for all registered providers without leaking secrets. |
| `GET /api/v1/market-data/coverage` | Computes per-instrument historical date coverage, missing exchange sessions (excluding holidays), duplicate skips, invalid OHLCV counts, and corporate-action counts (`synthetic_sample` strictly isolated). |
| `POST /api/v1/market-data/ingest-historical` | Fetches, validates, and idempotently ingests historical bars & corporate actions for `NSE`/`BSE` equities. Supports `prevent_duplicate_range=true` overlap guard and `allow_missing_sessions=true`. |
| `GET /api/v1/market-data/ingestion-logs` | Lists persistent ingestion provenance, bar counts (`fetched`, `inserted`, `skipped_duplicate`), missing sessions, and errors (`filterable` by `provider`, `symbol`). |
| `GET /api/v1/instruments/{instrument_id}/mappings` | Lists provider symbol/token mappings (`provider_symbol`, `provider_token`) for an instrument. |
| `POST /api/v1/instruments/{instrument_id}/mappings` | Creates/updates a provider mapping and rejects cross-instrument symbol conflicts. |
| `GET /api/v1/instruments/{instrument_id}/corporate-actions` | Lists persisted corporate actions (dividends, splits, bonuses) for an instrument. |
| `GET /api/v1/market-data/candles` | Lists persisted raw candles (`resolved=false`), or deterministically resolved & optionally CA-adjusted bars (`resolved=true&adjustment_mode=unadjusted|split_bonus|split_bonus_dividend`). |

---

## 5. Deterministic Multi-Source Resolution (Phase 4G-1A)

- **Default Real Source Priority:** `("kite_connect", "upstox", "angel_one", "historical_csv", "mock")` (`DEFAULT_REAL_SOURCE_PRIORITY` in `backend/app/services/market_data.py`).
- **Session vs. Instant Bucketing:** Daily/weekly series (`1d`, `1w`) resolve by `Asia/Kolkata` local session date (`Kite Connect 00:00 IST` and `historical_csv 09:15 IST` collapse onto the same trading session without duplicate timestamps); intraday timeframes resolve by UTC instant.
- **Strict Provenance Isolation & Warnings:** Real instruments exclude `sample_file` rows (`excluded_provenance_violation`), while synthetic sample instruments accept only `sample_file`. Excluded overlapping sources and differing OHLCV snapshots emit explicit diagnostics in scanner, research, and execution paths.
