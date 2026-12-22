# PHASE 4G-2 — AUD-MAJ-03 REMEDIATION REPORT

**Project:** LegendQuant AI  
**Repository:** `C:\Users\Lenovo\legendquant-ai`  
**Branch:** `master`  
**Baseline HEAD:** `1be69cb2cfe2f27311a18389514757b1bb90aa92`  
**Remote:** `origin -> https://github.com/raghavpahune/legendquant-ai.git`  
**Reference Scope Review:** [PHASE_4G2_AUD_MAJ_03_SCOPE_REVIEW.md](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_AUD_MAJ_03_SCOPE_REVIEW.md)  
**Mode:** Strictly Additive Remediation (no commits, tags, pushes, stashes, resets, or schema migrations)

---

## 1. Implementation Summary

All five authorized design decisions from `AUD-MAJ-03` have been implemented across backend services, HTTP API contracts, optional frontend TypeScript types/client parameters, and isolated regression tests:

1. **Research HTTP Request Pinning (`POST /api/v1/research/{scanner,backtest,walk-forward,compare}`):** Added optional `calendar_version_seq: int | None = Field(default=None, ge=1)` on all four `StrictModel` request schemas and passed it through the research router into the service layer (`execute_and_persist_scan`, `execute_and_persist_backtest`, `execute_and_persist_walk_forward`, `execute_and_persist_comparison`). Preserved fail-closed calendar coverage, horizon, session-window, and `SAMPLE` isolation checks.
2. **Immediate `POST` Provenance + Candidate Safeguards:** Added `calendar_version_seq`, `calendar_version_tag`, `calendar_mode`, and dynamically evaluated `is_active_calendar: bool | None = None` to `ResearchBacktestResult`, `WalkForwardResult`, `StrategyComparisonResult`, `MultiStockScanSummary` (`is_active_calendar`), and all four immediate `POST` Pydantic response schemas (`MultiStockScanSummaryResponse`, `ResearchBacktestResponse`, `WalkForwardResponse`, `StrategyComparisonResponse`). Inactive candidate evaluations emit an explicit warning naming the candidate `version_seq`/tag, current active `version_seq`/tag, and stating that candidate calendars are not promoted for runtime paper trading; active-version evaluations produce `is_active_calendar=True` with zero candidate warnings.
3. **Market-Data Coverage Pinning & Scan Safety (`Decision 1 & 2`):** Added optional query parameter `calendar_version_seq: int | None = Query(default=None, ge=1)` to `GET /api/v1/market-data/coverage`, validated requested `version_seq` upfront before iterating instruments (returning `404 calendar_version_not_found` even on empty and `SAMPLE`-only DBs), evaluated real `NSE`/`BSE` daily series against the pinned calendar, and preserved `synthetic_sample` (`calendar_version_seq=None`, `calendar_version_tag=None`, `is_active_calendar=None`) on `SAMPLE` rows in an unchanged JSON array (`list[InstrumentCoverageResponse]`). Kept `POST /api/v1/market-data/scan` strictly active-calendar-only (no request pinning parameter; `422 extra_forbidden` if supplied) while exposing read-only per-row calendar provenance on `InstrumentScanResponse`.
4. **Dynamic Research History Consistency (`Decision 3 & 4`):** Added dynamically calculated `is_active_calendar: bool | None = None` to `ResearchRunSummaryResponse` and `ResearchRunDetailResponse` (`GET /api/v1/research/runs` and `/runs/{id}`) with zero database migrations and without persisting stale active-status booleans into `ResearchRun.summary_json`.
5. **Frontend TypeScript Types & Tests (`Decision 5`):** Added optional provenance fields to [types.ts](file:///C:/Users/Lenovo/legendquant-ai/frontend/src/types.ts) and optional `calendarVersionSeq?: number` to `listDataCoverage` in [client.ts](file:///C:/Users/Lenovo/legendquant-ai/frontend/src/api/client.ts), leaving `scanInstruments`, UI components, workflows, and Light/Dark theme unchanged.

---

## 2. Changed Files and Exact Scope

### 2.1 Backend Application Files

- [backend/app/services/calendar_registry.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/services/calendar_registry.py): Added `validate_requested_calendar_version_seq`, `get_active_calendar_version_seq_safe`, and `resolve_calendar_active_metadata` (centralized `is_active_calendar` calculation and candidate warning formatting; safely handles `synthetic_sample`, `legacy_pre_0007`, and missing/unavailable `calendar_registry_state`).
- [backend/app/services/__init__.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/services/__init__.py): Exported `get_active_calendar_version_seq_safe`, `resolve_calendar_active_metadata`, and `validate_requested_calendar_version_seq`.
- [backend/app/research/engine.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/research/engine.py): Added trailing defaulted `calendar_version_seq`, `calendar_version_tag`, `calendar_mode`, and `is_active_calendar` fields on `ResearchBacktestResult`, `WalkForwardResult`, and `StrategyComparisonResult`.
- [backend/app/research/scanner.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/research/scanner.py): Added trailing `is_active_calendar` on `MultiStockScanSummary`; validated requested `calendar_version_seq` upfront (`404` on unknown even when empty), preserved eager `SAMPLE` isolation check (`400` on pure `SAMPLE` + real `version_seq`), resolved dynamic `is_active_calendar`, and inserted candidate warning when evaluating an inactive candidate.
- [backend/app/services/research.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/services/research.py): Added upfront `validate_requested_calendar_version_seq` before empty/SAMPLE universe rejection in `_resolve_universe_bars` (preserving `400` on existing `SAMPLE`-only + valid `version_seq` and `404` on missing `version_seq`), populated `calendar_*` on persisted `ResearchRun` `summary_json` without freezing `is_active_calendar`, and returned `is_active_calendar` on result dataclasses.
- [backend/app/services/market_data.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/services/market_data.py): Added trailing provenance fields on `InstrumentCoverageSummary`; added upfront `validate_requested_calendar_version_seq` check in `get_data_coverage`; populated independent per-row provenance keeping `SAMPLE` rows as `(calendar_version_seq=None, calendar_version_tag=None, calendar_mode="synthetic_sample", is_active_calendar=None)`.
- [backend/app/services/paper_execution.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/services/paper_execution.py): Added trailing provenance fields on `InstrumentScanItem`, fixed latent invalid `earliest_bar_time=None` constructor kwarg in the empty-bars branch, and populated active real vs `synthetic_sample` per-row provenance inside `scan_instruments`.
- [backend/app/api/schemas.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/api/schemas.py): Updated `InstrumentCoverageResponse`, `InstrumentScanResponse`, `MultiStockScanRequest`, `MultiStockScanSummaryResponse`, `ResearchBacktestRequest`, `ResearchBacktestResponse`, `WalkForwardRequest`, `WalkForwardResponse`, `StrategyComparisonRequest`, `StrategyComparisonResponse`, and `ResearchRunSummaryResponse` (inherited by `ResearchRunDetailResponse`).
- [backend/app/api/routers/research.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/api/routers/research.py): Forwarded `calendar_version_seq`, populated provenance + `is_active_calendar` on all four immediate `POST` responses, and dynamically attached `is_active_calendar` on `GET /api/v1/research/runs` and `GET /api/v1/research/runs/{run_id}`.
- [backend/app/api/routers/market_data.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/api/routers/market_data.py): Added `calendar_version_seq: int | None = Query(default=None, ge=1)` on `GET /api/v1/market-data/coverage` and forwarded it to `get_data_coverage`; kept `POST /api/v1/market-data/scan` strictly active-only.

### 2.2 Frontend Files

- [frontend/src/types.ts](file:///C:/Users/Lenovo/legendquant-ai/frontend/src/types.ts): Added optional `calendar_version_seq?`, `calendar_version_tag?`, `calendar_mode?`, and `is_active_calendar?` on `InstrumentCoverageItem`, `InstrumentScanItem`, `MultiStockScanPayload`, `MultiStockScanSummary`, `ResearchBacktestPayload`, `ResearchBacktestResult`, `WalkForwardPayload`, `WalkForwardResult`, `StrategyComparisonPayload`, `StrategyComparisonResult`, and `ResearchRunSummary` (`ResearchRunDetail` inherits).
- [frontend/src/api/client.ts](file:///C:/Users/Lenovo/legendquant-ai/frontend/src/api/client.ts): Added optional `calendarVersionSeq?: number` parameter on `listDataCoverage()`. Left `scanInstruments()` strictly unchanged.

### 2.3 Test & Report Files

- [backend/tests/test_aud_maj03_http_pinning.py](file:///C:/Users/Lenovo/legendquant-ai/backend/tests/test_aud_maj03_http_pinning.py) *(new untracked)*: Full Section 9A–9G regression suite covering candidate pinning, active parity, invalid/unknown versions across empty/`SAMPLE`-only/real DBs, mixed coverage provenance isolation, pure/mixed `SAMPLE` isolation, unverified/partial/horizon fail-closed behavior, runtime & `/market-data/scan` boundaries, and live-trading-disabled checks.
- [frontend/src/test/client.test.ts](file:///C:/Users/Lenovo/legendquant-ai/frontend/src/test/client.test.ts): Added unit test for `listDataCoverage()`, `listDataCoverage(2)`, `scanInstruments()`, and `runResearchBacktest({ ..., calendar_version_seq: 2 })`.
- [PHASE_4G2_AUD_MAJ_03_REMEDIATION_REPORT.md](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_AUD_MAJ_03_REMEDIATION_REPORT.md) *(this report)*.

---

## 3. API Contract Changes

| Endpoint | Input Change | Output Change | Runtime Boundary |
|---|---|---|---|
| `POST /api/v1/research/scanner` | Optional `calendar_version_seq: int \| None` (`ge=1`) | Added `is_active_calendar: bool \| None` (`calendar_version_*` already present) + candidate warning when inactive | Fail-closed; unknown -> `404`; `<=0` -> `422` |
| `POST /api/v1/research/backtest` | Optional `calendar_version_seq: int \| None` (`ge=1`) | Added `calendar_version_seq`, `calendar_version_tag`, `calendar_mode`, `is_active_calendar` + candidate warning when inactive | Preserves existing persistence & fails closed |
| `POST /api/v1/research/walk-forward` | Optional `calendar_version_seq: int \| None` (`ge=1`) | Added `calendar_version_seq`, `calendar_version_tag`, `calendar_mode`, `is_active_calendar` + candidate warning when inactive | Preserves existing persistence & fails closed |
| `POST /api/v1/research/compare` | Optional `calendar_version_seq: int \| None` (`ge=1`) | Added `calendar_version_seq`, `calendar_version_tag`, `calendar_mode`, `is_active_calendar` + candidate warning when inactive | Preserves existing persistence & fails closed |
| `GET /api/v1/research/runs` & `/runs/{id}` | Unchanged | Added dynamically computed `is_active_calendar: bool \| None` | Never alters DB rows; safe `None` on missing/unavailable registry state |
| `GET /api/v1/market-data/coverage` | Optional query `?calendar_version_seq=` (`ge=1`) | Additive per-item `calendar_version_*` + `is_active_calendar` (preserves JSON array shape) | Empty & `SAMPLE`-only DBs validate unknown seq -> `404` |
| `POST /api/v1/market-data/scan` | **None** (`calendar_version_seq` rejected `422 extra_forbidden`) | Additive per-item `calendar_version_*` + `is_active_calendar` | Strictly locked to active registry (shared with `PaperTradingPage`) |
| `/api/v1/risk/*`, `/signals/*`, `/orders/*`, `/positions/*`, `/backtests/run`, `/calendar/*` | **Unchanged** | **Unchanged** | Active-registry-only; `calendar/*` stays `GET`-only |

---

## 4. Provenance Behavior

- **Active `verified_registry` run/item:** `calendar_mode="verified_registry"`, `calendar_version_seq=<active_seq>`, `calendar_version_tag=<active_tag>`, `is_active_calendar=True`, zero candidate warnings.
- **Inactive candidate `verified_registry` research/coverage run:** `calendar_mode="verified_registry"`, `calendar_version_seq=<cand_seq>`, `calendar_version_tag=<cand_tag>`, `is_active_calendar=False`. Immediate research `POST` `warnings` (and persisted `ResearchRun.summary_json` warnings) contain:
  `"Candidate calendar version_seq=<cand_seq> (<cand_tag>) evaluated instead of active version_seq=<active_seq> (<active_tag>); candidate calendars are not promoted for runtime paper trading."`
- **`synthetic_sample` rows & runs:**
  - `/api/v1/market-data/coverage` & `/api/v1/market-data/scan`: `calendar_mode="synthetic_sample"`, `calendar_version_seq=None`, `calendar_version_tag=None`, `is_active_calendar=None`.
  - Research runs on `SAMPLE`-only without pinning: `calendar_mode="synthetic_sample"`, `calendar_version_seq=None`, `calendar_version_tag="synthetic-sample-v1"`, `is_active_calendar=None`.
- **`legacy_pre_0007` history / unevaluated empty rows / unavailable registry state:** `is_active_calendar=None`.
- **No stale `is_active_calendar` persistence:** `ResearchRun` ORM table gained no new columns, `ResearchRun.summary_json` stores `calendar_version_seq`/`tag`/`mode` without freezing `is_active_calendar` (`None` inside serialized JSON), and `GET /api/v1/research/runs` computes `is_active_calendar` live from `get_calendar_registry_state(session)`.

---

## 5. `SAMPLE` Isolation Verification

Verified in `test_aud_maj03_http_pinning.py`:
- Pure `SAMPLE` research (`provenance_mode="synthetic_sample"` or `[sample_id], include_sample=True`) with valid candidate `calendar_version_seq=2` rejects with **`HTTP 400`** (`synthetic_calendar_isolation_violation`).
- Pure `SAMPLE` research and `/market-data/{coverage,scan}` without pinning continue returning **`HTTP 200`** with `calendar_mode="synthetic_sample"` and `is_active_calendar=None`.
- Mixed `LQDEMO@SAMPLE` + `RELIANCE@NSE` on `GET /api/v1/market-data/coverage?calendar_version_seq=2` validates `RELIANCE` against `v2` (`is_active_calendar=False`) while strictly preserving `LQDEMO` as `calendar_mode="synthetic_sample"`, `calendar_version_seq=None`, `calendar_version_tag=None`, `is_active_calendar=None`.
- Mixed `LQDEMO@SAMPLE` + `RELIANCE@NSE` research with `include_sample=True, calendar_version_seq=2` evaluates `RELIANCE` under `v2` and `LQDEMO` under `SyntheticSampleCalendarAdapter`, tagging the run `verified_registry` / `v2` / `is_active_calendar=False` with the candidate warning.

---

## 6. Candidate-versus-Active Verification

Verified in `test_aud_maj03_http_pinning.py`:
- With active `v1` unverified and inactive verified candidate `v2`:
  - All 4 `/research/*` `POST` routes return `422 calendar_coverage_incomplete` (`v1`) when unpinned, and `200 OK` (`v2`, `is_active_calendar=False`, explicit candidate warning) when pinned to `v2`, while `/api/v1/calendar/status` remains `active_version_seq=1`.
  - Unknown `version_seq=999999` returns `404 calendar_version_not_found` across empty, `SAMPLE`-only, and populated DBs; `seq <= 0` returns `422`.
  - Unverified (`v1`) and partial (`v3`) candidates, as well as out-of-horizon `2027` data on `v2`, fail closed with `422` and zero synthetic/active fallback.
  - Dynamically promoting `v2` on an isolated test DB immediately updates `GET /api/v1/research/runs` `is_active_calendar` from `False` to `True`, and active runs omit candidate warnings.
  - `POST /api/v1/market-data/scan`, `/backtests/run`, `/signals/generate`, `/risk/evaluate`, `/orders`, and `/positions/reconcile-corporate-actions` reject `calendar_version_seq` (`422 extra_forbidden`) and fail closed against active `v1` even when `v2` exists.

---

## 7. Test Commands and Complete Results

All checks executed **after** final edits to backend and frontend code/tests:

| Scope | Exact Command | Result | Warnings | Exit |
|---|---|---|---|---|
| 1. Focused AUD-MAJ-03 | `.\.venv\Scripts\python.exe -m pytest backend\tests\test_aud_maj03_http_pinning.py -v` | **`4 passed`** in `14.32s` | `1` (`StarletteDeprecationWarning`) | `0` |
| 2. Calendar API | `.\.venv\Scripts\python.exe -m pytest backend\tests\test_calendar_api.py -q` | **`7 passed`** in `11.58s` | `1` (`StarletteDeprecationWarning`) | `0` |
| 3. Research Engine | `.\.venv\Scripts\python.exe -m pytest backend\tests\test_research_engine.py -q` | **`7 passed`** in `8.03s` | `1` (`StarletteDeprecationWarning`) | `0` |
| 4. Market-Data Providers | `.\.venv\Scripts\python.exe -m pytest backend\tests\test_market_data_providers.py -q` | **`12 passed`** in `8.79s` | `1` (`StarletteDeprecationWarning`) | `0` |
| 5. API Workflow | `.\.venv\Scripts\python.exe -m pytest backend\tests\test_api_workflow.py -q` | **`1 passed`** in `4.68s` | `1` (`StarletteDeprecationWarning`) | `0` |
| 6. Corporate Actions & Resolution | `.\.venv\Scripts\python.exe -m pytest backend\tests\test_corporate_actions_and_resolution.py -q` | **`10 passed`** in `12.01s` | `1` (`StarletteDeprecationWarning`) | `0` |
| 7. **Complete Backend Suite** | `.\.venv\Scripts\python.exe -m pytest` | **`221 passed, 0 failed, 0 skipped`** in `153.87s` (`0:02:33`) | `1` (`StarletteDeprecationWarning`) | `0` |

Safety invariant verified directly: `live_order_routing_enabled() == False`; OpenAPI `/api/v1/calendar/*` routes are `GET`-only.

---

## 8. Frontend Build & Test Results

Executed inside `C:\Users\Lenovo\legendquant-ai\frontend` after final TypeScript/client/test edits:

| Check | Exact Command | Result | Exit |
|---|---|---|---|
| TypeScript check | `.\node_modules\.bin\tsc.cmd --noEmit` | Passed (0 errors) | `0` |
| Vitest unit/UI tests | `npm.cmd test` (`vitest run`) | **2 test files, `16 passed`, 0 failed, 0 skipped** (`7.30s`; `client.test.ts` `8/8`, `App.test.tsx` `8/8`) | `0` |
| Production build | `npm.cmd run build` (`tsc -b && vite build`) | Built `47` modules -> `dist/index.html` (`1.31 kB`), `index-CeZgJqrv.css` (`10.19 kB`), `index-0Op-vYfb.js` (`358.60 kB`) in `1.66s` | `0` |

---

## 9. Database and Frozen CSV Checksum Comparison

Both protected files remain **byte-for-byte identical** before and after implementation (`Alembic` head unchanged at `0007_phase4g2_calendar_registry`, zero production DB writes or migrations):

| File | Pre-Implementation SHA-256 | Post-Implementation SHA-256 | Status |
|---|---|---|---|
| [data/legendquant.db](file:///C:/Users/Lenovo/legendquant-ai/data/legendquant.db) | `84F4C1DB08DF44FC1F03B9BB59EFDCFD344C4814BCE5179C015560739985E432` | `84F4C1DB08DF44FC1F03B9BB59EFDCFD344C4814BCE5179C015560739985E432` | **Unchanged** |
| [data/sample/lqdemo_daily.csv](file:///C:/Users/Lenovo/legendquant-ai/data/sample/lqdemo_daily.csv) | `F99F2CC0379740A42178CFA56464AD95D6F900AF83D5091A93831BFA63C53F09` | `F99F2CC0379740A42178CFA56464AD95D6F900AF83D5091A93831BFA63C53F09` | **Unchanged** |

---

## 10. Git Integrity Comparison

- **Branch / HEAD:** `master` @ `1be69cb2cfe2f27311a18389514757b1bb90aa92` (unchanged; zero commits, tags, pushes, stashes, resets, or cleanups).
- **Pre-Implementation Baseline:** `85` status entries (`33` ` M`, `52` `??` with `--untracked-files=all`).
- **Post-Implementation State (immediately prior to writing this report):** `91` status entries (`38` ` M`, `53` `??`), plus this report as the `54th` untracked file:
  - `+5` newly modified tracked files (`engine.py`, `routers/market_data.py`, `frontend/src/types.ts`, `frontend/src/api/client.ts`, `frontend/src/test/client.test.ts`).
  - `7` previously dirty tracked files scoped cleanly for `AUD-MAJ-03` (`schemas.py`, `routers/research.py`, `scanner.py`, `services/__init__.py`, `services/research.py`, `services/market_data.py`, `services/paper_execution.py`).
  - `1` previously untracked file updated for shared helpers (`services/calendar_registry.py`).
  - `2` new untracked files added (`backend/tests/test_aud_maj03_http_pinning.py`, `PHASE_4G2_AUD_MAJ_03_REMEDIATION_REPORT.md`).
  - All other pre-existing modified/untracked files (`26` prior ` M` files and `51` prior `??` files) preserved untouched.

---

## 11. Remaining Limitations

1. **No UI calendar-version selector added (`Decision 5`):** `App.tsx`, `DataManagerPage.tsx`, `MarketScannerPage.tsx`, and `QuantResearchPage.tsx` still call the API without `calendar_version_seq`. Until a candidate calendar (`v6`/`v10` etc.) is promoted to active OR a dedicated frontend UI change exposes candidate selection, `App.tsx`'s unpinned `refreshAll()` call to `listDataCoverage()` continues evaluating real instruments against the active registry (`v1`).
2. **Active registry (`v1`) intentionally remains unverified/partial:** No calendar activation occurred in this task; live/runtime paper workflows still fail closed on real NSE/BSE instruments until an eligible verified calendar snapshot is promoted under Step 4K/2026 verification policy.
3. **Uncommitted working tree:** Per task boundary, all `AUD-MAJ-03` changes remain uncommitted on `master` alongside prior Phase 4G-2 work pending user reconciliation.

---

## 12. Final Verdict

**`IMPLEMENTATION COMPLETE — TESTS PASS`**
