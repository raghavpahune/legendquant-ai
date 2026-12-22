# Phase 4G-2 Step 3B Report — Calendar API Integration & HTTP Error Mapping

**Repository:** `C:\Users\Lenovo\legendquant-ai`  
**Branch:** `master`  
**HEAD Commit:** `1be69cb2cfe2f27311a18389514757b1bb90aa92` (`docs(research): finalize open-source component audit and integration roadmap`)  
**Phase Status:** Phase 4G-2 Step 3B Complete (Read-only Calendar API & Centralized HTTP Error Mapping; working tree intentionally uncommitted per Git restrictions)  

---

## 1. Routes Added & Response Schemas

Registered in [calendar.py](backend/app/api/routers/calendar.py) and mounted on the FastAPI app in [main.py](backend/app/main.py), protected fail-closed by `require_api_auth` (`Bearer` `API_TOKEN`):

| Method & Route | Auth | Query / Path Parameters | Response Schema | Semantics |
| --- | --- | --- | --- | --- |
| `GET /api/v1/calendar/status` | Required (`401`/`503`) | `exchange: str \| None` (optional `NSE` or `BSE`; rejects `SAMPLE` with `400`) | `CalendarStatusResponse` | Returns active `version_seq`, `version_tag`, `manifest_sha256`, `activated_by`, `activated_at`, `activation_reason`, `timezone="Asia/Kolkata"`, `calendar_mode="verified_registry"`, `live_trading_enabled=false`, `override_count`, and per-exchange summaries (`overall_status`, `max_verified_year`, `max_partial_year`, `verified_start_date`, `verified_end_date`, `complete_years`, `partial_years`, `unverified_years`, yearly `CalendarCoverageRecordResponse` provenance). Raises `503` if no active version is configured. |
| `GET /api/v1/calendar/versions` | Required (`401`/`503`) | `limit: int` (`1..200`, default `50`), `exchange: str \| None` | `list[CalendarVersionSummaryResponse]` | Lists immutable persisted calendar versions newest-first (`version_seq DESC`), exposing `is_active`, parent/rollback links, provenance (`created_by`, `source_summary`), and per-exchange horizon summaries. Returns `[]` cleanly when unseeded. |
| `GET /api/v1/calendar/versions/{version_seq}` | Required (`401`/`503`) | `version_seq: int` (`>= 1`, `422` otherwise), `exchange: str \| None` | `CalendarVersionDetailResponse` | Returns full read-only version metadata, exchange coverage summaries, and sorted `CalendarSessionOverrideResponse` records including `CalendarSessionWindowResponse` timings (`open_time_ist`, `close_time_ist`, `session_site`). Returns `404` for unknown `version_seq`. |

### Provenance Schema Exposure (Existing Responses)

Exposed `calendar_version_seq: int | None`, `calendar_version_tag: str | None`, and `calendar_mode: str` on persisted API response schemas in [schemas.py](backend/app/api/schemas.py) and [research.py](backend/app/api/routers/research.py):
- `RiskDecisionResponse`
- `DailyRiskSessionResponse`
- `OrderResponse`
- `ExecutionResponse`
- `JournalEntryResponse`
- `IngestionLogResponse`
- `ResearchRunSummaryResponse` (and `ResearchRunDetailResponse`)
- `MultiStockScanSummaryResponse`

### Read-Only Guarantee

Verified via OpenAPI (`/openapi.json`) and live route probes: zero `POST`, `PUT`, `PATCH`, or `DELETE` endpoints exist under `/api/v1/calendar/*`. Publication, activation, rollback, and editing remain excluded from HTTP API exposure.

---

## 2. Exception-to-HTTP-Status Mapping Table

Implemented via centralized exception handler `_handle_calendar_domain_error` and `_calendar_http_status` in [main.py](backend/app/main.py), covering the full `CalendarDomainError` hierarchy:

| Exception Class | Condition / `error_code` | HTTP Status | JSON Response Handling |
| --- | --- | --- | --- |
| `CalendarCoverageError` | `calendar_coverage_incomplete` (exchange `unverified`, `partial`, or unseeded year) | `422` | Structured payload (`detail`, `error_code`, `exchange`, `session_date`, `year`, `version_seq`, `version_tag`, `coverage_status`, `calendar_mode`, `details`) |
| `UnverifiedCalendarHorizonError` | `unverified_calendar_horizon` (date beyond `coverage_end_date`, e.g. `2027+`) | `422` | Preserves `details.coverage_end_date`, `year`, `exchange`, `version_seq`, `version_tag` |
| `SessionWindowUnverifiedError` | `session_window_unverified` (special/Muhurat override lacks verified windows) | `422` | Structured payload identifying `exchange`, `session_date`, `coverage_status`, `version_seq` |
| `RegistryNoActiveVersionError` | Missing active pointer (`calendar_no_active_version`) | `503` | Fails closed on unseeded/missing active registry state |
| `RegistryNoActiveVersionError` | Specific requested version missing (`calendar_version_not_found`) | `404` | Clean unknown-version resource response (`version_seq` echoed safely) |
| `RegistryUnavailableError` | DB/driver failure (`calendar_registry_unavailable`) | `503` | Logs redacted warning server-side; returns safe generic message `"Exchange calendar registry service is temporarily unavailable."` without leaking SQL, table names, or DSNs |
| `CalendarConcurrencyError` | Optimistic lock / competing write (`calendar_concurrency_conflict`) | `409` | Structured payload with expected vs. actual sequence metadata |
| `SyntheticCalendarIsolationError` | Mixing `SAMPLE` and `NSE`/`BSE` (`synthetic_calendar_isolation_violation`) | `400` | Matches `ProvenanceMismatchError` (`400 Bad Request`) |
| `CalendarDomainError` (base) | `calendar_immutability_violation` / other | `409` / `400` | Safe redacted payload preserving existing unrelated `ValueError` (`400`) and `LookupError` (`404`) handlers |

---

## 3. Files Changed During Step 3B

- **Created:**
  - [calendar.py](backend/app/api/routers/calendar.py) — Read-only `/api/v1/calendar/*` router
  - [test_calendar_api.py](backend/tests/test_calendar_api.py) — Focused Step 3B API, OpenAPI read-only, exception mapping, and secret-redaction tests
  - [PHASE_4G2_STEP_3B_REPORT.md](PHASE_4G2_STEP_3B_REPORT.md) — This report
- **Modified:**
  - [main.py](backend/app/main.py) — Centralized `CalendarDomainError` HTTP handler, `redact_text` + DB-URL sanitization, and `calendar.router` registration
  - [schemas.py](backend/app/api/schemas.py) — Calendar API schemas (`CalendarStatusResponse`, `CalendarVersionSummaryResponse`, `CalendarVersionDetailResponse`, coverage/override/window sub-schemas) + provenance fields on affected response schemas
  - [research.py](backend/app/api/routers/research.py) — Populates `calendar_version_seq`, `calendar_version_tag`, `calendar_mode` in `MultiStockScanSummaryResponse`
  - [calendar_registry.py](backend/app/services/calendar_registry.py) — Added `get_calendar_registry_state` and `error_code="calendar_version_not_found"` on missing explicit `version_seq`
  - [calendar.py](backend/app/market_data/calendar.py) — Set `error_code="calendar_version_not_found"` on missing explicit `target_seq` in `VersionedExchangeCalendar._select_snapshot`
  - [\_\_init\_\_.py](backend/app/services/__init__.py) — Re-exported `get_calendar_registry_state`

*Zero files in `frontend/` were modified.*

---

## 4. Test & Verification Results

- **Focused Step 3B Suite (`pytest backend\tests\test_calendar_api.py -v --tb=short`):** **`6 passed`**, `0 failed`, `0 skipped` (`5.44s`, 1 Starlette `httpx` deprecation warning).
- **Full Backend Regression Suite (`pytest backend\tests -v --tb=short`):** **`179 passed`**, `0 failed`, `0 skipped` (`39.68s`, 1 Starlette `httpx` deprecation warning).
- **Live DB Smoke Check (`data/legendquant.db` via in-process `TestClient`):**
  - `GET /api/v1/health`: `200` (`{'status': 'ok', 'live_trading_enabled': False}`)
  - `GET /api/v1/calendar/status`: `200` (`active_version_seq=1`, `active_version_tag='cal-v1-initial-unverified-seed'`, `BSE=('partial', None)`, `NSE=('unverified', None)`)
  - `GET /api/v1/calendar/versions`: `200` (`[(1, True)]`)
  - `GET /api/v1/calendar/versions/1`: `200` (`override_count=34`)
  - `GET /api/v1/calendar/versions/999`: `404` (`calendar_version_not_found`)
  - `GET /api/v1/calendar/status?exchange=SAMPLE`: `400` (`synthetic_calendar_isolation_violation`)

---

## 5. Database, Checksum & Security Audit

- **Alembic Current / Heads:** `0007_phase4g2_calendar_registry (head)` (matched cleanly).
- **SQLite Integrity (`data/legendquant.db`):**
  - `PRAGMA integrity_check`: `[('ok',)]`
  - `PRAGMA foreign_key_check`: `[]`
- **Frozen Sample Dataset (`data/sample/lqdemo_daily.csv`):**
  - SHA-256: `F99F2CC0379740A42178CFA56464AD95D6F900AF83D5091A93831BFA63C53F09` (unchanged).
- **Security & Fail-Closed Audit:**
  - Auth fail-closed (`503` when `API_TOKEN` empty, `401` on missing/wrong Bearer token) enforced on all `/api/v1/calendar/*` endpoints alongside security headers (`X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Cache-Control: no-store`, `Referrer-Policy: no-referrer`).
  - All error responses redact `database_url`, `api_token`, and configured provider secrets; `RegistryUnavailableError` masks raw driver/SQL internals cleanly.
  - Registry v1 verified horizon remains `None` (`max_verified_year=None`, `verified_start_date=None`, `verified_end_date=None`) for both `NSE` (`unverified`) and `BSE` (`partial`); downstream real `NSE`/`BSE` API calls fail closed with HTTP `422` (`calendar_coverage_incomplete` / `session_window_unverified`).
  - Static source audit across `backend/app/` confirms zero remaining unsafe weekday or `KNOWN_NSE_BSE_HOLIDAYS` runtime fallbacks in consumers; `live_trading_enabled` remains permanently `False`.

---

## 6. Remaining Blockers (Expected Under Registry v1)

Real `NSE` and `BSE` ingestion, historical coverage gap checks, scanners, research backtesting/walk-forward, daily risk sessions, and paper order submit/execute return HTTP `422` fail-closed against `data/legendquant.db` until verified official NSE/BSE annual and override circular versions are ingested in a subsequent authorized step. Isolated `SAMPLE` research and demo workflows remain functional (`200 OK`).

---

## 7. Exact Git State

- **Branch / HEAD:** `master` at `1be69cb2cfe2f27311a18389514757b1bb90aa92`
- **Staged / Commits / Tags / Push:** None staged, committed, tagged, or pushed.
- **Uncommitted Inventory (Steps 1A, 1B/2, 3A, 3B):** `30` modified tracked files (`22` app + `8` tests), `10` untracked files, `0` staged files:
  - **Modified app files (`22`):** `main.py`, `schemas.py`, `routers/research.py`, `database/session.py`, `market_data/__init__.py`, `market_data/calendar.py`, `models/__init__.py`, `models/tables.py`, `research/scanner.py`, `services/__init__.py`, `accounts.py`, `daily_risk.py`, `exceptions.py`, `executions.py`, `journal.py`, `market_data.py`, `orders.py`, `paper_execution.py`, `paper_workflow.py`, `research.py`, `risk_decisions.py`, `strategies/indicators.py`
  - **Modified test files (`8`):** `test_alembic_migrations.py`, `test_corporate_actions_and_resolution.py`, `test_daily_risk_persistence.py`, `test_market_data_providers.py`, `test_minervini_strategy.py`, `test_oneil_strategy.py`, `test_research_engine.py`, `test_weinstein_strategy.py`
  - **Untracked files (`10`):** `0007_phase4g2_calendar_registry.py`, `routers/calendar.py`, `calendar_triggers.py`, `calendar_registry.py`, `calendar_test_helpers.py`, `test_calendar_api.py`, `test_calendar_consumer_integration.py`, `test_calendar_domain.py`, `test_calendar_registry.py`, `PHASE_4G2_STEP_3B_REPORT.md`
