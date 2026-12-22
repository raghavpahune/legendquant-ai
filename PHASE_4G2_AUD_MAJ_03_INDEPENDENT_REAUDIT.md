# PHASE 4G-2 — AUD-MAJ-03 INDEPENDENT IMPLEMENTATION RE-AUDIT

**Project:** LegendQuant AI  
**Repository:** `C:\Users\Lenovo\legendquant-ai`  
**Branch:** `master`  
**Baseline HEAD:** `1be69cb2cfe2f27311a18389514757b1bb90aa92`  
**Audit Mode:** Strictly Read-Only Independent Verification (zero code, test, DB, CSV, migration, or Git mutations)  
**Audited Artifacts:** [PHASE_4G2_AUD_MAJ_03_SCOPE_REVIEW.md](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_AUD_MAJ_03_SCOPE_REVIEW.md), [PHASE_4G2_AUD_MAJ_03_REMEDIATION_REPORT.md](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_AUD_MAJ_03_REMEDIATION_REPORT.md), live working tree, disposable SQLite databases, and full test/build suites.

---

## 1. Executive Verdict

**Verdict:** **`PASS WITH NON-BLOCKING FINDINGS`**

Independent source inspection, 13+ adversarial probes across disposable Alembic-upgraded SQLite databases, and full backend (`221 passed`) + frontend (`tsc` clean, `16 passed`, production build clean) regression runs confirm that all **five authorized `AUD-MAJ-03` design decisions** and all **runtime/trading safety invariants** were implemented accurately:
- Research `POST` endpoints (`/api/v1/research/{scanner,backtest,walk-forward,compare}`) accept optional `calendar_version_seq` (`>= 1`), forward it cleanly, fail closed on unknown (`404`) and incomplete/out-of-horizon (`422`) versions even on empty and `SAMPLE`-only DBs, and populate `calendar_version_seq`, `calendar_version_tag`, `calendar_mode`, dynamic `is_active_calendar`, and non-promotion candidate warnings on immediate responses.
- `GET /api/v1/market-data/coverage` validates `?calendar_version_seq=` upfront (`404` on unknown even when DB is empty or `SAMPLE`-only), evaluates `NSE`/`BSE` daily series against the requested calendar, and isolates `LQDEMO@SAMPLE` as `synthetic_sample` (`seq=None`, `tag=None`, `is_active_calendar=None`) in the original JSON array format.
- `POST /api/v1/market-data/scan`, `/backtests/run`, `/signals/generate`, `/risk/*`, `/orders/*`, and `/positions/*` reject `calendar_version_seq` (`422 extra_forbidden`) and stay bound strictly to the active calendar registry.
- `GET /api/v1/research/runs` and `GET /api/v1/research/runs/{id}` compute `is_active_calendar` dynamically across registry promotions (`False -> True -> False`) and handle missing/unavailable `calendar_registry_state` safely as `None`.

Two **non-blocking minor defects** were independently identified (`DEF-MAJ03-01`: unintended `is_active_calendar: bool | None = None` added to three unrelated `OrmResponse` models in `schemas.py`; `DEF-MAJ03-02`: `POST /research/scanner` under `provenance_mode="all"` + `include_sample=True` with real `calendar_version_seq` on a `SAMPLE`-only DB tags the response `verified_registry` instead of isolating like `backtest`). Neither defect weakens fail-closed calendar safety, runtime order/risk isolation, or the five authorized AUD-MAJ-03 paths.

---

## 2. Independent Inspection Methodology

Rather than accepting [PHASE_4G2_AUD_MAJ_03_REMEDIATION_REPORT.md](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_AUD_MAJ_03_REMEDIATION_REPORT.md) assertions at face value, the audit independently executed four verification passes:
1. **Source & Diff Inspection:** Read `git diff` on newly changed files (`engine.py`, `routers/market_data.py`, `frontend/src/{types.ts,api/client.ts,test/client.test.ts}`) and read full modified sections of [calendar_registry.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/services/calendar_registry.py), [research.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/services/research.py), [scanner.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/research/scanner.py), [market_data.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/services/market_data.py), [paper_execution.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/services/paper_execution.py), [routers/research.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/api/routers/research.py), [schemas.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/api/schemas.py), and [deps.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/api/deps.py); grepped every occurrence of `is_active_calendar` across the repository.
2. **Independent Adversarial Execution:** Ran standalone scripts against disposable `alembic upgrade head` (`0007_phase4g2_calendar_registry`) and `auto_create_schema=True` SQLite DBs in `tempfile.TemporaryDirectory()`, testing OpenAPI introspection, multi-version promotions (`v1 -> v2 -> v4`), incomplete candidate `v3`, dropped/unseeded `calendar_registry_state`, mixed `LQDEMO@SAMPLE` + `RELIANCE@NSE` + `TCS@NSE` (gapped) + `INTRANSE@5m` + `ZERONSE` (empty), and runtime route rejections. All temporary scripts were deleted afterward.
3. **Full Regression & Build Verification:** Executed the 6 targeted backend suites, complete 221-item `pytest` suite, TypeScript `tsc --noEmit`, Vitest suite (`16` tests), and Vite production build (`npm.cmd run build`).
4. **Git & Protected-File Integrity Verification:** Verified branch, HEAD, status counts (`M`, `??`, `!!`), and SHA-256 checksums before and after all audit runs.

---

## 3. Five-Decision Compliance Matrix

| Decision | Independent Finding | Evidence Verified | Verdict |
|---|---|---|---|
| **Decision 1 — Research Pinning vs `/market-data/scan`** | All 4 research `POST` routes accept optional `calendar_version_seq` (`>=1`), forward to services, return provenance + dynamic `is_active_calendar` + candidate warnings; `POST /market-data/scan` rejects `calendar_version_seq` (`422 extra_forbidden`), stays active-only, preserves `PaperTradingPage` safety, exposes read-only provenance. *(Note minor `DEF-MAJ03-02` for `provenance_mode="all"` scanner on `SAMPLE`-only DB.)* | Probes 1, 2, 5, 9, 13; `schemas.py`, `routers/research.py`, `scanner.py`, `paper_execution.py` | **Compliant** *(Minor obs in Section 12)* |
| **Decision 2 — Coverage Pinning & Isolation** | `GET /api/v1/market-data/coverage?calendar_version_seq=N` validates `N` upfront before looping (`404 calendar_version_not_found` on empty & `SAMPLE`-only DBs), evaluates real `1d` bars under `N`, preserves `LQDEMO@SAMPLE` as `synthetic_sample`/`seq=None`/`tag=None`/`is_active=None`, preserves JSON array shape. | Probes 3, 4, 7; `routers/market_data.py`, `services/market_data.py` | **Compliant** |
| **Decision 3 — Dynamic Active Status** | `resolve_calendar_active_metadata` returns `True` (active verified), `False` (inactive candidate + formatted warning naming candidate & active seq/tag + non-promotion text), `None` (`synthetic_sample`, `legacy_pre_0007`, missing/unavailable state). No stale `True`/`False` boolean stored in DB (`ResearchRun` columns or `summary_json`). | Probes 1, 8, 11, 13; `calendar_registry.py`, `services/research.py` | **Compliant** *(Side artifact `DEF-MAJ03-01` in Section 12)* |
| **Decision 4 — Research History Consistency** | `GET /api/v1/research/runs` and `/runs/{id}` compute `is_active_calendar` dynamically from current `get_active_calendar_version_seq_safe(session)`, agree cleanly, keep legacy/`SAMPLE` as `None`, add zero DB migrations/columns, do not mutate DB records. | Probes 8, 11; `routers/research.py`, `schemas.py` | **Compliant** |
| **Decision 5 — Frontend Scope** | `types.ts` adds optional provenance properties only; `client.ts` updates `listDataCoverage(calendarVersionSeq?)` only with `encodeURIComponent(String(calendarVersionSeq))`; `scanInstruments()` unchanged; existing callers backward-compatible; zero `.tsx` UI or Light/Dark theme files changed; `client.test.ts` adds unit test; `tsc`, `vitest`, `vite build` pass. | `git diff` on `frontend/src/*`; `task-7349` outputs | **Compliant** |

---

## 4. Adversarial Probe Results

All probes ran against disposable Alembic (`0007`) or unseeded temp SQLite DBs (zero production DB interaction):

| # | Adversarial Probe / Call | Expected Behavior | Actual Observed Result & Status/Provenance | Result |
|---|---|---|---|---|
| **1** | Unpinned vs candidate-pinned `POST /api/v1/research/{scanner,backtest,walk-forward,compare}` (`v1` active unverified, `v2` inactive complete) | Unpinned -> `422 calendar_coverage_incomplete`; pinned `v2` -> `200`, `seq=2`, `mode="verified_registry"`, `is_active=False`, warning naming `v2` & `v1` & non-promotion, global active remains `v1` | Unpinned: all 4 returned `422` (`calendar_coverage_incomplete`, `vseq=1`). Pinned `v2`: all 4 returned `200`, `seq=2`, `tag="audit-cand-2024-v2"`, `mode="verified_registry"`, `is_active_calendar=False`, warning index 0 matched verbatim (`version_seq=2`, `version_seq=1`, `not promoted for runtime paper trading`); `/calendar/status` stayed `active_version_seq=1` | **PASS** |
| **2** | Incomplete partial candidate `v3` (`PARTIAL` Jan–Jun 2024) on all 4 `/research/*` + `/market-data/coverage?calendar_version_seq=3` | Fail closed `422 calendar_coverage_incomplete` without active or synthetic fallback | All 5 requests returned `422`, `error_code="calendar_coverage_incomplete"` | **PASS** |
| **3** | Unknown `calendar_version_seq=999999` on completely **empty DB** (`coverage` + 4 `/research/*`) | `404 calendar_version_not_found` across all 5 endpoints | All 5 endpoints returned `404`, `error_code="calendar_version_not_found"` | **PASS** |
| **4** | Unknown `calendar_version_seq=999999` on **`SAMPLE`-only DB** (`LQDEMO@SAMPLE` only) | `404 calendar_version_not_found` across all 5 endpoints (no lazy bypass) | `coverage`, `scanner`, `backtest`, `walk-forward`, `compare` all returned `404`, `error_code="calendar_version_not_found"` | **PASS** |
| **5a** | Pure `SAMPLE` research (`provenance_mode="synthetic_sample"`, `exchanges=["SAMPLE"]`, `backtest/wf/compare` `[sample_id]`, omitted IDs `include_sample=True`) with real `seq=2` | Rejected with `400 synthetic_calendar_isolation_violation` | All 6 pure-`SAMPLE` calls returned `400`, `error_code="synthetic_calendar_isolation_violation"` | **PASS** |
| **5b** | Divergence check: `POST /research/scanner` `{"provenance_mode":"all","include_sample":true,"calendar_version_seq":2}` on `SAMPLE`-only DB (`0` real instruments) | Audit boundary probe vs `backtest` | Returned `200`, `matched=1`, `calendar_mode="verified_registry"`, `seq=2`, `is_active_calendar=False` (contrast `backtest` `400`) -> logged as `DEF-MAJ03-02` | **FINDING (Minor)** |
| **6** | Mixed `SAMPLE` + `REAL` research (`POST /research/backtest`, `[rel_id, sample_id]`, `include_sample=True`, `seq=2`) | `200 OK`, evaluates `RELIANCE@NSE` under `v2`, `LQDEMO@SAMPLE` under `SAMPLE` adapter, returns `seq=2`, `mode="verified_registry"`, `is_active=False`, warning | Returned `200`, `symbols=["LQDEMO@SAMPLE","RELIANCE@NSE"]`, `seq=2`, `mode="verified_registry"`, `is_active_calendar=False`, candidate warning present | **PASS** |
| **7** | Mixed `SAMPLE` + `REAL` coverage (`GET /market-data/coverage?calendar_version_seq=2` incl. `RELIANCE`, gapped `TCS` skipping `2024-02-15`, `INTRANSE 5m`, `ZERONSE 0 candles`, `LQDEMO@SAMPLE`) | Unpinned -> `422`; pinned -> `200` list: NSE `1d` evaluated under `v2` (`is_active=False`, `TCS` flags `"2024-02-15"`), `LQDEMO` keeps `synthetic_sample`/`None`/`None`/`None` | Unpinned `422 calendar_coverage_incomplete`; pinned `200`, `isinstance(list)=True`; `RELIANCE`/`NIFTY50`/`TCS` had `seq=2, mode="verified_registry", is_active=False` (`TCS` missing `["2024-02-15"]`); `LQDEMO` had `seq=None, tag=None, mode="synthetic_sample", is_active=None`; `INTRANSE(5m)` & `ZERONSE(0)` had `legacy_pre_0007`/`None` | **PASS** |
| **8** | Dynamic history across registry state transitions (`v1` active -> `v2` promoted -> `v4` promoted), checking `GET /research/runs`, `/runs/{id}`, and persisted `ResearchRun.summary_json` | `v2` run flips `False -> True -> False` in both list & detail; `SAMPLE` & `legacy_pre_0007` stay `None`; `summary_json` stores no `True`/`False` | Stage1 (`v1`): `v2` `False`/`False`, `SAMPLE` `None`, legacy `None`; Stage2 (`v2`): `v2` `True`/`True`; Stage3 (`v4`): `v2` `False`/`False`; DB `summary_json["is_active_calendar"]` was `None` | **PASS** |
| **9** | Candidate pinning attempted via `POST /api/v1/market-data/scan` (`{"timeframe":"1d","calendar_version_seq":2}`) + unpinned active checks | Pin rejected `422 extra_forbidden`; under active `v1` fails `422`; under active `v2` real rows `is_active=True`, `LQDEMO` `synthetic_sample`/`None` | Pin rejected `422` (`extra_forbidden`); under `v1` unpinned -> `422 calendar_coverage_incomplete`; under `v2` active -> `200` (`RELIANCE`/`NIFTY50`/`TCS` `seq=2, is_active=True`; `LQDEMO` `synthetic_sample`/`None`) | **PASS** |
| **10** | Candidate pinning attempted on `risk/evaluate`, `signals/generate`, `orders`, `positions/reconcile-corporate-actions`, `backtests/run` + OpenAPI schema & `live_order_routing_enabled` | All reject `calendar_version_seq` `422`, unpinned obey active `v1` (`422`), `/calendar/*` GET-only, live trading `False` | All 5 runtime pin attempts rejected `422`; unpinned `risk`/`signals`/`backtests` returned `422 calendar_coverage_incomplete` (`v1`); `/calendar/*` methods `["get"]`; OpenAPI `calendar_version_seq` strictly limited to `/research/*` & `GET /market-data/coverage`; live flags `False` | **PASS** |
| **11** | Missing/unavailable `calendar_registry_state`: (a) `DROP TABLE calendar_registry_state`, (b) empty unseeded `calendar_registry_state` table (`auto_create_schema=True`) | `GET /research/runs` & `/runs/{id}` return `200` with `is_active_calendar=None`; unpinned real routes fail closed `503` | Dropped state: `runs` & `/runs/{id}` returned `200`, `is_active_calendar=None`; unpinned `/research/backtest` returned `503 calendar_registry_unavailable`. Unseeded empty table: `runs` returned `200`, `is_active_calendar=None` | **PASS** |
| **12** | Invalid sequence values (`0`, `-1`, `"abc"`) on `GET /market-data/coverage` and `POST /research/backtest` | Rejected `422` by Pydantic / FastAPI validation | `0`, `-1`, and `"abc"` all returned `422` on both endpoints | **PASS** |
| **13** | Omitted `calendar_version_seq` on all 4 `/research/*`, `/market-data/{coverage,scan}`, `/backtests/run` (`v2` active or `SAMPLE`) | Exact backward-compatible `200 OK`; real runs report active `v2` (`is_active=True`, `0` candidate warnings) | All 4 research endpoints returned `200`, `seq=2`, `tag="audit-cand-2024-v2"`, `is_active=True`, `cand_warn_count=0`; `POST /backtests/run` default returned `200` | **PASS** |

---

## 5. Response Provenance Verification

Verified independently across OpenAPI schemas, dataclasses, and serialized JSON payloads:
- **Research dataclasses & `POST` schemas:** `MultiStockScanSummary` / `MultiStockScanSummaryResponse`, `ResearchBacktestResult` / `ResearchBacktestResponse`, `WalkForwardResult` / `WalkForwardResponse`, and `StrategyComparisonResult` / `StrategyComparisonResponse` all carry trailing defaulted `(calendar_version_seq, calendar_version_tag, calendar_mode, is_active_calendar)` preserving positional dataclass compatibility. Immediate `POST` JSON payloads expose all four fields consistently.
- **Candidate warnings:** [calendar_registry.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/services/calendar_registry.py#L878-L917) generates a single exact warning when `is_active_calendar is False`, inserted at index `0` in `scanner.py` (`L709-L710`) and `services/research.py` (`L222-L223`), deduplicated without loss via `dict.fromkeys` in `engine.py` and preserved within `summary.warnings[:20]` in `execute_and_persist_scan`. Zero candidate warnings appear when active version is evaluated.
- **Unintended `OrmResponse` Schema Side Effect (`DEF-MAJ03-01`):** `IngestionLogResponse`, `RiskDecisionResponse`, and `JournalEntryResponse` in [schemas.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/api/schemas.py) (`L262`, `L481`, `L690`) unexpectedly include `is_active_calendar: bool | None = None` (`CONFIRMED` via OpenAPI inspection & serialized `IngestionLogResponse` keys).

---

## 6. `SAMPLE` / `REAL` Isolation Results

- **Pure `SAMPLE` + Real Calendar Pin:** `POST /research/scanner` (`provenance_mode="synthetic_sample"` and `exchanges=["SAMPLE"]`), `/backtest`, `/walk-forward`, and `/compare` reject existing real `calendar_version_seq=2` with `400 synthetic_calendar_isolation_violation`, and reject missing `999999` with `404 calendar_version_not_found`.
- **Mixed Coverage (`GET /api/v1/market-data/coverage?calendar_version_seq=2`):** Real `NSE` `1d` instruments (`RELIANCE`, `NIFTY50`, `TCS`) evaluate against `v2` (`is_active_calendar=False`), while `LQDEMO@SAMPLE` evaluates via `SyntheticSampleCalendarAdapter` and retains `calendar_mode="synthetic_sample"`, `calendar_version_seq=None`, `calendar_version_tag=None`, and `is_active_calendar=None`.
- **Mixed Research (`include_sample=True` with Real + Sample IDs):** Evaluates real bars under pinned `v2`, isolates `LQDEMO@SAMPLE` onto `SyntheticSampleCalendarAdapter`, and labels the resulting run `verified_registry` / `v2` / `is_active_calendar=False` with candidate warning.
- **`POST /api/v1/market-data/scan`:** Active-only isolation confirmed (`RELIANCE` uses active real `v2` with `is_active_calendar=True`; `LQDEMO` retains `synthetic_sample`, `seq=None`, `tag=None`, `is_active_calendar=None`).

---

## 7. Dynamic History Verification

Verified directly in Probe 8 and Probe 11 against `GET /api/v1/research/runs` and `GET /api/v1/research/runs/{run_id}`:
1. Run executed against candidate `v2` while `v1` active persists `calendar_version_seq=2`, `calendar_version_tag="audit-cand-2024-v2"`, `calendar_mode="verified_registry"`, and `summary_json` has `is_active_calendar=None` (no stale boolean persisted).
2. Summary & detail history endpoints report `is_active_calendar=False` while `v1` is active, dynamically flip to `True` upon promoting `v2`, and flip back to `False` upon promoting `v4` — without mutating historical DB rows.
3. Historical `legacy_pre_0007` and `synthetic_sample` rows report `is_active_calendar=None` across every registry state transition.
4. Both unseeded empty `calendar_registry_state` and dropped `calendar_registry_state` table degrade safely on history queries (`200 OK`, `is_active_calendar=None`), while `resolve_pinned_real_calendar` / unpinned real research continues failing closed (`503`).

---

## 8. Frontend Compatibility

Verified independently via `git diff`, `tsc --noEmit`, `vitest`, and `vite build`:
- Modified files under `frontend/` are strictly limited to [frontend/src/types.ts](file:///C:/Users/Lenovo/legendquant-ai/frontend/src/types.ts), [frontend/src/api/client.ts](file:///C:/Users/Lenovo/legendquant-ai/frontend/src/api/client.ts), and [frontend/src/test/client.test.ts](file:///C:/Users/Lenovo/legendquant-ai/frontend/src/test/client.test.ts).
- All 11 updated TypeScript interfaces add only optional provenance fields (`calendar_version_seq?`, `calendar_version_tag?`, `calendar_mode?`, `is_active_calendar?`) matching backend JSON fields verbatim.
- `listDataCoverage(calendarVersionSeq?: number)` omits query params when `undefined`/`null` and uses `?calendar_version_seq=${encodeURIComponent(String(calendarVersionSeq))}` when supplied; `scanInstruments(timeframe = '1d')` cannot pass `calendar_version_seq`.
- Existing callers in `App.tsx`, `QuantResearchPage.tsx`, `MarketScannerPage.tsx`, `DataManagerPage.tsx`, and `PaperTradingPage.tsx`, plus Light/Dark theme persistence/switching (`App.test.tsx`), remain untouched and green.

---

## 9. Runtime Trading Safety

Independently confirmed:
- `live_order_routing_enabled()` returns `False`, and `GET /api/v1/health` returns `live_trading_enabled: false`.
- OpenAPI inspection confirms only `POST /api/v1/research/{scanner,backtest,walk-forward,compare}` and `GET /api/v1/market-data/coverage` expose `calendar_version_seq`.
- `POST /api/v1/market-data/scan`, `/backtests/run`, `/signals/generate`, `/risk/evaluate`, `/orders`, and `/positions/reconcile-corporate-actions` reject `calendar_version_seq` with `422 extra_forbidden` and enforce active-calendar validation.
- `/api/v1/calendar/*` exposes strictly `GET` routes; zero candidate promotion/activation endpoints exist.
- Real-calendar failures never fall back to synthetic or weekday calendars; Alembic head remains `0007_phase4g2_calendar_registry` (zero new migrations).

---

## 10. Full Regression Results

| Verification Check | Exact Command | Result | Warnings | Exit |
|---|---|---|---|---|
| Dedicated `AUD-MAJ-03` | `.\.venv\Scripts\python.exe -m pytest backend\tests\test_aud_maj03_http_pinning.py -q` | **`4 passed`** in `29.19s` | `1` (`StarletteDeprecationWarning`) | `0` |
| Calendar API | `.\.venv\Scripts\python.exe -m pytest backend\tests\test_calendar_api.py -q` | **`7 passed`** in `26.00s` | `1` (`StarletteDeprecationWarning`) | `0` |
| Research Engine | `.\.venv\Scripts\python.exe -m pytest backend\tests\test_research_engine.py -q` | **`7 passed`** in `13.84s` | `1` (`StarletteDeprecationWarning`) | `0` |
| Market-Data Providers | `.\.venv\Scripts\python.exe -m pytest backend\tests\test_market_data_providers.py -q` | **`12 passed`** in `13.74s` | `1` (`StarletteDeprecationWarning`) | `0` |
| API Workflow | `.\.venv\Scripts\python.exe -m pytest backend\tests\test_api_workflow.py -q` | **`1 passed`** in `6.41s` | `1` (`StarletteDeprecationWarning`) | `0` |
| Corporate Actions & Resolution | `.\.venv\Scripts\python.exe -m pytest backend\tests\test_corporate_actions_and_resolution.py -q` | **`10 passed`** in `15.08s` | `1` (`StarletteDeprecationWarning`) | `0` |
| **Complete Backend Suite** | `.\.venv\Scripts\python.exe -m pytest` | **`221 passed, 0 failed, 0 skipped`** in `228.79s` (`0:03:48`) | `1` (`StarletteDeprecationWarning`) | `0` |
| Frontend TypeScript | `.\node_modules\.bin\tsc.cmd --noEmit` (in `frontend/`) | Passed (`0` errors) | `0` | `0` |
| Frontend Vitest Suite | `npm.cmd test` (in `frontend/`) | **`2` files, `16 passed, 0 failed, 0 skipped`** in `16.79s` | `0` | `0` |
| Frontend Production Build | `npm.cmd run build` (in `frontend/`) | Built `47` modules (`dist/index.html`, CSS, JS) in `3.03s` | `0` | `0` |

---

## 11. Git and Protected-File Integrity

Captured prior to audit activity and verified against [PHASE_4G2_AUD_MAJ_03_SCOPE_REVIEW.md](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_AUD_MAJ_03_SCOPE_REVIEW.md) and [PHASE_4G2_AUD_MAJ_03_REMEDIATION_REPORT.md](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_AUD_MAJ_03_REMEDIATION_REPORT.md):
- **Branch / HEAD:** `master` @ `1be69cb2cfe2f27311a18389514757b1bb90aa92` (unchanged; zero commits, tags, pushes, stashes, resets, or cleanups).
- **Pre-Audit Git Counts:** `M = 38` (`33` pre-existing Phase 4G-2 files preserved + `5` newly tracked files modified by `AUD-MAJ-03`), `?? = 54` (`51` pre-existing untracked files + [PHASE_4G2_AUD_MAJ_03_SCOPE_REVIEW.md](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_AUD_MAJ_03_SCOPE_REVIEW.md) + [test_aud_maj03_http_pinning.py](file:///C:/Users/Lenovo/legendquant-ai/backend/tests/test_aud_maj03_http_pinning.py) + [PHASE_4G2_AUD_MAJ_03_REMEDIATION_REPORT.md](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_AUD_MAJ_03_REMEDIATION_REPORT.md)), `!! = 27` top-level ignored (`14,309` ignored files with `-uall`).
- **Pre-existing dirty tree attribution:** `26` of the `38` ` M` files (`backtests.py`, `session.py`, `simulator.py`, `main.py`, `calendar.py`, `tables.py`, etc.) and `51` pre-existing `??` files belong to prior Phase 4G-2 steps (`1A`–`4K-A` / `AUD-MAJ-01` / `AUD-MAJ-02`) and remained completely untouched by `AUD-MAJ-03`.
- **Protected Checksums Verified Identical Throughout:**
  - [data/legendquant.db](file:///C:/Users/Lenovo/legendquant-ai/data/legendquant.db): `84F4C1DB08DF44FC1F03B9BB59EFDCFD344C4814BCE5179C015560739985E432` (matches scope review & remediation baseline).
  - [data/sample/lqdemo_daily.csv](file:///C:/Users/Lenovo/legendquant-ai/data/sample/lqdemo_daily.csv): `F99F2CC0379740A42178CFA56464AD95D6F900AF83D5091A93831BFA63C53F09` (matches scope review & remediation baseline).
  - All 15 inspected source/test/doc files match the post-remediation SHA-256 baseline (`task-7302`).

*(Final post-report status count confirming only this single new audit report became `?? = 55` is verified immediately below after writing this file.)*

---

## 12. Confirmed Defects and Severity

| ID | Severity | Location | Exact Defect Evidence | Why Non-Blocking / Disposition |
|---|---|---|---|---|
| **`DEF-MAJ03-01`** | **MINOR** | [schemas.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/api/schemas.py) `IngestionLogResponse` (`L262`), `RiskDecisionResponse` (`L481`), `JournalEntryResponse` (`L690`) | Multi-occurrence `edit_file` replacement inserted `is_active_calendar: bool \| None = None` onto three unrelated `OrmResponse` schemas whose routers use `model_validate(row)` on DB models without an `is_active_calendar` column. Verified via OpenAPI schema inspection and `GET /api/v1/market-data/ingestion-logs` / `IngestionLogResponse` field serialization: these three routes always serialize `is_active_calendar: null` even when their records have `calendar_mode="verified_registry"` for an active calendar. | **Non-blocking:** Does not break tests, safety, or any `AUD-MAJ-03` endpoint (`research/*`, `coverage`, `scan`), which all compute `is_active_calendar` accurately. Recommend removing `is_active_calendar` from these three schemas in a tiny hygiene cleanup. |
| **`DEF-MAJ03-02`** | **MINOR** | [scanner.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/research/scanner.py#L222-L260) & `#L699-L724` | On a `SAMPLE`-only DB (zero real NSE/BSE instruments), `POST /api/v1/research/scanner` with `{"provenance_mode": "all", "include_sample": true, "calendar_version_seq": 2}` sees `is_sample_only_scope=False`, eagerly binds `pinned_real = v2`, scans only `LQDEMO@SAMPLE` via `SyntheticSampleCalendarAdapter`, and returns `200 OK` (`matched=1`) stamped with `calendar_mode="verified_registry"`, `calendar_version_seq=2`, `is_active_calendar=False` + candidate warning (unlike `backtest`/`walk-forward`/`compare`, which check `has_real` and reject `400`). | **Non-blocking:** Explicit `SAMPLE` filters (`provenance_mode="synthetic_sample"` and `exchanges=["SAMPLE"]`) properly reject `400`, and `SAMPLE` bars still validate via `SyntheticSampleCalendarAdapter`. Recommend aligning empty-real-universe handling if all-mode scanning on `SAMPLE`-only DBs should either isolate or tag `synthetic_sample`. |

---

## 13. Non-Blocking Observations

1. **`OBS-01` (Coverage/Scan Daily-Only Evaluation):** In [market_data.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/services/market_data.py#L769) and [paper_execution.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/services/paper_execution.py#L131-L157), real instruments holding only `5m` candles (`INTRANSE` in Probe 7/13) or `0` candles (`ZERONSE`) do not run daily missing-session/OHLC calendar checks and honestly report `calendar_mode="legacy_pre_0007"`, `calendar_version_seq=None`, `is_active_calendar=None` rather than falsely claiming verified session coverage.
2. **`OBS-02` (`ResearchRun.summary_json` Key Presence):** `ResearchRun.summary_json` serializes `"is_active_calendar": null` inside the JSON blob because `dataclasses.asdict()` serializes all dataclass fields (`is_active_calendar=None`). It never writes `True` or `False`, and history API responses always recompute top-level `is_active_calendar` live against active registry state.
3. **`OBS-03` (Pre-existing `App.tsx` Unpinned Coverage Refresh):** Unchanged by `AUD-MAJ-03` per Decision 5: `App.tsx` (`refreshAll`) calls `client.listDataCoverage()` without `calendarVersionSeq`, so UI refresh continues reflecting the active registry (`v1`).

---

## 14. Final Verdict

**`PASS WITH NON-BLOCKING FINDINGS`**
