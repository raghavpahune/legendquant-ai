# PHASE 4G-2 — AUD-MAJ-03 READ-ONLY SCOPE REVIEW

**Project:** LegendQuant AI  
**Repository:** `C:\Users\Lenovo\legendquant-ai`  
**Branch:** `master`  
**Baseline HEAD:** `1be69cb2cfe2f27311a18389514757b1bb90aa92`  
**Review Mode:** Strictly Read-Only Scope Investigation (zero code, test, DB, CSV, config, or Git mutations)  
**Prerequisite Status:** `AUD-MAJ-01` (**CLOSED — PASS**), `AUD-MAJ-02` (**CLOSED — PASS**)

---

## 1. Executive Summary

`AUD-MAJ-03` identifies an incomplete-plumbing and contract gap between LegendQuant AI's backend services and its HTTP research / market-data API endpoints:

1. **Service-layer pinning already exists; HTTP contracts block or ignore it:** Backend services (`execute_and_persist_scan`, `execute_and_persist_backtest`, `execute_and_persist_walk_forward`, `execute_and_persist_comparison`, `scan_market_universe`, `get_data_coverage`, and `scan_instruments`) already accept `calendar_version_seq: int | None = None` and enforce fail-closed calendar resolution. However, the HTTP request schemas ([MultiStockScanRequest](file:///C:/Users/Lenovo/legendquant-ai/backend/app/api/schemas.py#L801-L826), `ResearchBacktestRequest`, `WalkForwardRequest`, `StrategyComparisonRequest`, `MarketScanRequest`) inherit `StrictModel(extra="forbid")`, rejecting `calendar_version_seq` with Pydantic `422 extra_forbidden`, while [get_market_data_coverage](file:///C:/Users/Lenovo/legendquant-ai/backend/app/api/routers/market_data.py#L182-L186) ignores `?calendar_version_seq=` completely.
2. **Immediate `POST` research responses strip calendar provenance:** [MultiStockScanSummaryResponse](file:///C:/Users/Lenovo/legendquant-ai/backend/app/api/schemas.py) returns `calendar_version_seq`, `calendar_version_tag`, and `calendar_mode`, yet omits `is_active_calendar`. `ResearchBacktestResponse`, `WalkForwardResponse`, and `StrategyComparisonResponse` (and their underlying dataclasses `ResearchBacktestResult`, `WalkForwardResult`, `StrategyComparisonResult`) omit all calendar provenance fields, forcing callers to make a follow-up `GET /api/v1/research/runs` call just to verify which calendar evaluated the run.
3. **Market-data diagnostic endpoints and active-vs-candidate safeguards remain incomplete:** `InstrumentCoverageResponse` / `InstrumentCoverageSummary` and `InstrumentScanResponse` / `InstrumentScanItem` lack calendar provenance fields. Crucially, probing revealed two edge-case traps: (a) `get_data_coverage` and `scan_instruments` resolve the real calendar lazily inside their instrument loop, so an unknown `calendar_version_seq=999999` silently returns `200` on a `SAMPLE`-only or empty DB instead of `404 calendar_version_not_found`; and (b) `POST /api/v1/market-data/scan` is shared by both [MarketScannerPage.tsx](file:///C:/Users/Lenovo/legendquant-ai/frontend/src/pages/MarketScannerPage.tsx) and [PaperTradingPage.tsx](file:///C:/Users/Lenovo/legendquant-ai/frontend/src/pages/PaperTradingPage.tsx) in [App.tsx](file:///C:/Users/Lenovo/legendquant-ai/frontend/src/App.tsx#L533-L655), creating an explicit authorization boundary decision before allowing candidate pinning there.
4. **Runtime execution safety remains intact:** Inspected runtime trading/risk/order/position/backtest routers (`signals.py`, `risk.py`, `orders.py`, `positions.py`, `portfolio.py`, `accounts.py`, `backtests.py`) expose zero `calendar_version_seq` overrides, `/api/v1/calendar/*` remains strictly `GET`-only, and `live_order_routing_enabled()` remains `False`.

**Verdict:** `READY FOR REMEDIATION AUTHORIZATION` (minimal additive API/service remediation with zero Alembic migrations).

---

## 2. Original Finding (`AUD-MAJ-03`)

Recorded verbatim in [PHASE_4G2_STEP_4J_INDEPENDENT_AUDIT.md](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_STEP_4J_INDEPENDENT_AUDIT.md#L144-L158) (extending/correcting `MAJ-02` in [PHASE_4G2_STEP_4J_REPORT.md](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_STEP_4J_REPORT.md#L195)):

> **`AUD-MAJ-03 (MAJOR) — Incomplete HTTP Pinning Audit: Research Response Schemas & /api/v1/market-data/* Uncovered`**

Three specific deficiencies were flagged:
1. **`ResearchBacktestResponse`, `WalkForwardResponse`, and `StrategyComparisonResponse` omit calendar provenance:** Even though `services/research.py` (`ResearchRun` persistence) saves `calendar_version_seq`, `calendar_version_tag`, and `calendar_mode` on `ResearchRun` (subsequently returned by `ResearchRunSummaryResponse` on `GET /api/v1/research/runs`), the immediate `POST` response schemas omit `calendar_version_seq`, `calendar_version_tag`, and `calendar_mode`.
2. **`/api/v1/market-data/*` coverage and scan endpoints lack pinning support:** `GET /api/v1/market-data/coverage` and `POST /api/v1/market-data/scan` (`routers/market_data.py:L180-268`) have no `calendar_version_seq` query or body parameter and remain locked to the active registry version (`v1`).
3. **Research-only candidate pinning vs runtime execution boundary and unknown/candidate semantics:** Step 4J `MAJ-02` did not explicitly separate safe research-only candidate pinning — validating unknown `version_seq` as `HTTP 404` and flagging outputs as unpromoted/candidate (`is_active_calendar=False`) when `version_seq != active_version_seq` — from runtime paper-trading and risk routes (`risk.py`, `orders.py`, `positions.py`), which must remain strictly bound to the active calendar registry.

**Original Required Corrective Action:** When exposing optional `calendar_version_seq` on HTTP research requests (`scanner`, `backtest`, `walk-forward`, `compare`, and optionally `GET /market-data/coverage?calendar_version_seq=`), populate `calendar_version_seq`, `calendar_version_tag`, `calendar_mode`, and `is_active_calendar` on all four immediate `POST` response models (`ResearchBacktestResponse`, `WalkForwardResponse`, `StrategyComparisonResponse`, `MultiStockScanSummaryResponse`), while keeping `risk`/`orders`/`positions` locked to the active registry.

---

## 3. Current Implementation & Path Analysis

### 3.1 Research HTTP Requests vs Backend Services

| Endpoint | Request Schema (`StrictModel`) | Accepts `calendar_version_seq`? | Router Passes `calendar_version_seq`? | Underlying Service Support | Immediate Response Model | Provenance Returned on `POST`? |
|---|---|---|---|---|---|---|
| `POST /api/v1/research/scanner` | `MultiStockScanRequest` | No (`extra="forbid"`) | No | `execute_and_persist_scan(..., calendar_version_seq)` & `scan_market_universe` already accept & return it | `MultiStockScanSummaryResponse` | Partial (`calendar_version_seq`, `calendar_version_tag`, `calendar_mode`; **missing `is_active_calendar`**) |
| `POST /api/v1/research/backtest` | `ResearchBacktestRequest` | No (`extra="forbid"`) | No | `execute_and_persist_backtest(..., calendar_version_seq)` resolves & persists on `ResearchRun`, returns `(ResearchBacktestResult, row.id)` | `ResearchBacktestResponse` | **None** (`ResearchBacktestResult` lacks calendar fields too) |
| `POST /api/v1/research/walk-forward` | `WalkForwardRequest` | No (`extra="forbid"`) | No | `execute_and_persist_walk_forward(..., calendar_version_seq)` resolves & persists on `ResearchRun`, returns `(WalkForwardResult, row.id)` | `WalkForwardResponse` | **None** (`WalkForwardResult` lacks calendar fields too) |
| `POST /api/v1/research/compare` | `StrategyComparisonRequest` | No (`extra="forbid"`) | No | `execute_and_persist_comparison(..., calendar_version_seq)` resolves & persists on `ResearchRun`, returns `(StrategyComparisonResult, row.id)` | `StrategyComparisonResponse` | **None** (`StrategyComparisonResult` lacks calendar fields too) |
| `GET /api/v1/research/runs` & `/runs/{id}` | Query params | N/A | N/A (read-only history) | Queries `ResearchRun` ORM table | `ResearchRunSummaryResponse` / `ResearchRunDetailResponse` | Yes (`calendar_version_seq`, `calendar_version_tag`, `calendar_mode`; no `is_active_calendar` field; `summary_json` lacks calendar fields) |

### 3.2 Market-Data Endpoints vs Backend Services

| Endpoint | Request / Query Input | Accepts `calendar_version_seq`? | Underlying Service Support | Immediate Response Model | Provenance Returned? |
|---|---|---|---|---|---|
| `GET /api/v1/market-data/coverage` | Query params (`None` currently) | **No** (FastAPI ignores `?calendar_version_seq=`) | `get_data_coverage(session, calendar_version_seq=..., calendar_port=...)` already exists in [market_data.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/services/market_data.py#L677-L760) | `list[InstrumentCoverageResponse]` (maps `InstrumentCoverageSummary`) | **None** |
| `POST /api/v1/market-data/scan` | `MarketScanRequest` (`timeframe` only, `StrictModel`) | **No** (`extra="forbid"`) | `scan_instruments(session, timeframe=..., calendar_version_seq=..., calendar_port=...)` already exists in [paper_execution.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/services/paper_execution.py#L108) | `list[InstrumentScanResponse]` (maps `InstrumentScanItem`) | **None** |

### 3.3 Runtime Execution, Risk, Calendar & Paper-Trading Boundary

Inspection across all routers under `backend/app/api/routers/` confirms strict isolation:
- **Zero pinning parameters exist on:** `accounts.py`, `backtests.py` (`POST /api/v1/backtests/run`, `POST /api/v1/paper-trading/run-sample`), `health.py`, `instruments.py`, `journal.py`, `orders.py`, `portfolio.py`, `positions.py`, `risk.py`, `signals.py`, `strategies.py`.
- **`calendar.py` (`GET`-only):** Exposes `/api/v1/calendar/status`, `/versions`, `/versions/{version_seq}` (`version_seq: int = Path(ge=1)`), computing `is_active=(active_seq == ver.version_seq)` dynamically against `get_calendar_registry_state(session)`.
- **Error mapping ([main.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/main.py#L145-L207)):** `_calendar_http_status(exc)` already maps `RegistryNoActiveVersionError` with `error_code == "calendar_version_not_found"` (raised by [get_calendar_version](file:///C:/Users/Lenovo/legendquant-ai/backend/app/services/calendar_registry.py#L443-L459)) to **HTTP `404`**, active-pointer missing to **HTTP `503`**, `SyntheticCalendarIsolationError` to **HTTP `400`**, and `UnverifiedCalendarHorizonError` / `SessionWindowUnverifiedError` / `CalendarCoverageError` to **HTTP `422`**, with structured JSON (`detail`, `error_code`, `exchange`, `session_date`, `year`, `version_seq`, `version_tag`, `coverage_status`, `calendar_mode`, `details`).

---

## 4. Reproduction / Verification Results (Disposable DB & Baseline Suite)

All empirical reproduction checks ran strictly read-only against the workspace: baseline tests ran on temp pytest DBs, and reproduction scripts ran in an external `tempfile.TemporaryDirectory()` upgraded via `alembic upgrade head` (`0007_phase4g2_calendar_registry`), seeding `RELIANCE@NSE` + `NIFTY50@NSE` (`247` valid 2024 daily bars matching an inactive `probe-cand-2024-v2` candidate `v2`) alongside ingested `LQDEMO@SAMPLE` (`26` sample bars), with active `v1` (`cal-v1-initial-unverified-seed`).

### 4.1 Baseline Regression Check

- Command: `.\.venv\Scripts\python.exe -m pytest backend\tests\test_calendar_api.py backend\tests\test_research_engine.py -q`
- Result: **`14 passed, 1 warning in 20.29s`** (exit code `0`).

### 4.2 Verified HTTP & Service Discrepancies (Observed Probe Results)

| Check / Scenario | Observed Result | Proof Significance |
|---|---|---|
| Default `v1` active: `POST /api/v1/research/{scanner,backtest,walk-forward,compare}` (`RELIANCE@NSE`) | All 4 return **`HTTP 422`**, `error_code="calendar_coverage_incomplete"`, `version_seq=1` | Confirms fail-closed default against unverified `v1`; cannot test `RELIANCE@NSE` over HTTP without promoting global registry |
| Default `v1` active: `GET /api/v1/market-data/coverage` & `POST /api/v1/market-data/scan` (when `RELIANCE@NSE` exists) | Both return **`HTTP 422`**, `error_code="calendar_coverage_incomplete"`, `version_seq=1` | Even when `LQDEMO@SAMPLE` is present, existence of real NSE candles causes `v1` to fail closed on `/market-data/{coverage,scan}` |
| HTTP attempt with `calendar_version_seq=2` on all 5 `POST` routes (`research/*`, `market-data/scan`) | All 5 return **`HTTP 422`**, `error_code=null`, Pydantic `"Extra inputs are not permitted"` (`extra_forbidden` on `["body", "calendar_version_seq"]`) | Confirms HTTP schemas forbid candidate pinning |
| HTTP attempt `GET /api/v1/market-data/coverage?calendar_version_seq=2` | Returns **`HTTP 422 calendar_coverage_incomplete`** against **`v1`** | FastAPI ignores unknown query parameter and still evaluates against active `v1` |
| Service-layer calls with `calendar_version_seq=2`: `execute_and_persist_{scan,backtest,walk_forward,comparison}`, `get_data_coverage`, `scan_instruments` | **All 6 succeed!** Scan returns `2` matched; DB `ResearchRun` rows persist `calendar_version_seq=2`, `calendar_version_tag="probe-cand-2024-v2"`, `calendar_mode="verified_registry"` | Proves core/service calendar logic already works; gap is purely schema/router plumbing + metadata return + edge guards |
| Service return dataclasses vs `ResearchRun` | `ResearchBacktestResult`, `WalkForwardResult`, `StrategyComparisonResult`, `InstrumentCoverageSummary`, `InstrumentScanItem` have **no** `calendar_version_*` or `is_active_calendar` attrs (`summary_json` also lacks them) | Immediate `POST` response models cannot populate provenance without adding fields to these dataclasses/responses |
| Unknown seq `999999` on `execute_and_persist_backtest(..., instrument_ids=[rel_id], calendar_version_seq=999999)` | Raises `CalendarDomainError` (`error_code="calendar_version_not_found"`, `calendar_mode="verified_registry"`, `version_seq=999999`) -> mapped to `404` | Existing `calendar_registry` error maps cleanly to `404` when real calendar resolution triggers |
| **Subtle Trap #1:** `get_data_coverage(s, calendar_version_seq=999999)` & `scan_instruments(s, calendar_version_seq=999999)` on a **`SAMPLE`-only DB** (zero real NSE/BSE instruments) | **Both silently succeed** (`succeeded:1`) instead of raising `calendar_version_not_found`! | Real calendar resolution is lazy inside the instrument loop; an empty or `SAMPLE`-only DB bypasses `get_calendar_version` validation |
| **Subtle Trap #2:** `SAMPLE` + `calendar_version_seq=2` across research modes | - `execute_and_persist_scan` (`provenance_mode="synthetic_sample"`) + `seq=2`: raises `400 synthetic_calendar_isolation_violation`<br>- `execute_and_persist_backtest` (`[sample_id]`, `include_sample=True`) + `seq=2`: raises `400 synthetic_calendar_isolation_violation`<br>- `execute_and_persist_backtest` (`[rel_id, sample_id]`, `include_sample=True`) + `seq=2`: **succeeds** (`['LQDEMO@SAMPLE', 'RELIANCE@NSE']`), attributing run to `v2 verified_registry` while validating `LQDEMO` under `SyntheticSampleCalendarAdapter` | Shows exact nuanced behavior for mixed `SAMPLE`+real vs pure `SAMPLE` when `calendar_version_seq` is supplied |

---

## 5. Root Cause Analysis

The root cause is **incomplete incremental wiring from Step 3A/3B & Step 4J**:
- Step 3A integrated `calendar_version_seq: int | None` and `calendar_port: ExchangeCalendarPort | None` deeply into the domain and service layer (`research.py`, `scanner.py`, `market_data.py`, `paper_execution.py`) and added `calendar_version_seq` / `calendar_version_tag` / `calendar_mode` columns onto `ResearchRun` (`0007_phase4g2_calendar_registry`) and `MultiStockScanSummary` / `ResearchRunSummaryResponse`.
- However, Step 3B focused on `/api/v1/calendar/*` read-only endpoints and active-only HTTP failure propagation. It added `MultiStockScanSummaryResponse` calendar provenance fields without adding `calendar_version_seq` inputs on `POST /research/*` or `GET /market-data/coverage`, without carrying calendar provenance (`calendar_version_seq`, `calendar_version_tag`, `calendar_mode`, `is_active_calendar`) through `ResearchBacktestResult` / `WalkForwardResult` / `StrategyComparisonResult` / `InstrumentCoverageSummary` / `InstrumentScanItem` to their HTTP responses, and without adding active-vs-candidate indicators (`is_active_calendar`, candidate warning) or eager `version_seq` existence validation on empty/`SAMPLE`-only loops.

---

## 6. Affected Files & Callers

### 6.1 Backend Schemas, Routers, Services & Research Dataclasses

- **[backend/app/api/schemas.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/api/schemas.py):**
  - Request schemas missing `calendar_version_seq: int | None = Field(default=None, ge=1)`: `MultiStockScanRequest` (`L801`), `ResearchBacktestRequest`, `WalkForwardRequest`, `StrategyComparisonRequest`, and (subject to Decision 1) `MarketScanRequest`.
  - Response schemas missing provenance and/or `is_active_calendar`: `MultiStockScanSummaryResponse` (missing `is_active_calendar`), `ResearchBacktestResponse`, `WalkForwardResponse`, `StrategyComparisonResponse`, `InstrumentCoverageResponse` (`L183`), `InstrumentScanResponse`.
  - History schema `ResearchRunSummaryResponse` (optional: dynamically add `is_active_calendar: bool | None = None` if desired; Decision 4).
- **[backend/app/api/routers/research.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/api/routers/research.py):** `run_multi_stock_scanner`, `run_quantitative_backtest`, `run_walk_forward`, `run_strategy_comparison`, `get_research_runs` / `get_research_run_detail`. Must pass `calendar_version_seq=req.calendar_version_seq` and populate response provenance + `is_active_calendar`.
- **[backend/app/api/routers/market_data.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/api/routers/market_data.py):** `get_market_data_coverage` (`L182-L186`) and (subject to Decision 1) `scan_market_instruments` (`L259-L268`).
- **[backend/app/research/engine.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/research/engine.py):** `ResearchBacktestResult` (`L141`), `WalkForwardResult` (`L187`), `StrategyComparisonResult` (`L224`) — add defaulted trailing fields `calendar_version_seq: int | None = None`, `calendar_version_tag: str | None = None`, `calendar_mode: str = "legacy_pre_0007"`, `is_active_calendar: bool | None = None`.
- **[backend/app/research/scanner.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/research/scanner.py):** `MultiStockScanSummary` (`L117`) & `scan_market_universe` (`L200-L700`) — compute `is_active_calendar` against active registry state and append candidate warning when inactive version pinned.
- **[backend/app/services/research.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/services/research.py):** `_resolve_universe_bars`, `execute_and_persist_scan`, `execute_and_persist_backtest`, `execute_and_persist_walk_forward`, `execute_and_persist_comparison` — populate `calendar_*` and `is_active_calendar` on returned dataclasses (`dataclasses.replace`), append explicit candidate-calendar notice in `warnings` when `version_seq != active_version_seq`, and handle empty-universe validation cleanly.
- **[backend/app/services/market_data.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/services/market_data.py):** `InstrumentCoverageSummary` (`L104-L130`) & `get_data_coverage` (`L677+`) — validate `calendar_version_seq` upfront (so unknown `seq` -> `404` even on `SAMPLE`-only/empty DB), avoid stamping real candidate `seq` onto `SAMPLE` items, and attach per-item `calendar_version_seq` / `calendar_version_tag` / `calendar_mode` / `is_active_calendar`.
- **[backend/app/services/paper_execution.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/services/paper_execution.py):** `InstrumentScanItem` (`L88-L103`) & `scan_instruments` (`L106+`) — matching provenance fields & upfront validation if `/market-data/scan` exposes pinning or provenance (Decision 1).

### 6.2 Frontend TypeScript & UI Callers

- **[frontend/src/types.ts](file:///C:/Users/Lenovo/legendquant-ai/frontend/src/types.ts):** Currently has **zero** `calendar_version_*` / `calendar_mode` / `is_active_calendar` fields on `InstrumentCoverageItem` (`L180`), `InstrumentScanItem` (`L230`), `MultiStockScanPayload` (`L579`), `MultiStockScanSummary` (`L650`), `ResearchBacktestPayload` (`L723`), `ResearchBacktestResult` (`L768`), `WalkForwardPayload`, `WalkForwardResult` (`L830`), `StrategyComparisonPayload`, `StrategyComparisonResult`, `ResearchRunSummary` (`L894`).
- **[frontend/src/api/client.ts](file:///C:/Users/Lenovo/legendquant-ai/frontend/src/api/client.ts):** `listDataCoverage()` (`L178`), `scanInstruments()` (`L234`), `runMultiStockScan()` (`L454`), `runResearchBacktest()` (`L461`), `runWalkForward()` (`L468`), `compareStrategies()` (`L475`).
- **[frontend/src/App.tsx](file:///C:/Users/Lenovo/legendquant-ai/frontend/src/App.tsx):**
  - `refreshDataManager` (`L150`) & `refreshAll` (`L226-L241`): invoke `client.listDataCoverage()` unconditionally inside `Promise.all(...)`. Important operational observation: if real NSE/BSE instruments exist in the DB while active registry is unverified `v1`, unpinned `GET /api/v1/market-data/coverage` fails `refreshAll` with `422` (`Promise.all` rejects).
  - `MarketScannerPage` (`L535`, `L540`) uses `scanInstruments()` & `runMultiStockScan()`; `QuantResearchPage` (`L565-L585`) uses `runResearchBacktest()`, `runWalkForward()`, `compareStrategies()`; **`PaperTradingPage` (`L653`) also invokes `client.scanInstruments()`**.

### 6.3 Existing Test Suites Touching Affected Routes

- [backend/tests/test_calendar_api.py](file:///C:/Users/Lenovo/legendquant-ai/backend/tests/test_calendar_api.py) (covers `/api/v1/calendar/*` and `/api/v1/research/scanner`)
- [backend/tests/test_research_engine.py](file:///C:/Users/Lenovo/legendquant-ai/backend/tests/test_research_engine.py) (covers all `/api/v1/research/*` routes)
- [backend/tests/test_corporate_actions_and_resolution.py](file:///C:/Users/Lenovo/legendquant-ai/backend/tests/test_corporate_actions_and_resolution.py) (`scanner`, `backtest`)
- [backend/tests/test_market_data_providers.py](file:///C:/Users/Lenovo/legendquant-ai/backend/tests/test_market_data_providers.py) (`GET /api/v1/market-data/coverage` at `L1051`)
- [backend/tests/test_api_workflow.py](file:///C:/Users/Lenovo/legendquant-ai/backend/tests/test_api_workflow.py) (`POST /api/v1/market-data/scan` at `L61`)

---

## 7. Severity & Risk Assessment

- **Classification:** **`MAJOR`** (`AUD-MAJ-03`, confirmed open and reproducible).
- **Functional & Research Integrity Risk:** Without HTTP pinning (`calendar_version_seq`) and `is_active_calendar` tagging on immediate responses, an operator/researcher cannot evaluate immutable historical candidates (e.g. `NSE+BSE 2023–2025` consolidated candidates while `2026` awaits year-end certification) via HTTP without dangerously promoting an incomplete candidate to global active state, nor can immediate HTTP `POST` callers verify from the response payload whether a result ran against active rules or an unpromoted candidate.
- **Safety / Guardrail Risks If Mis-Implemented:**
  1. **Candidate-vs-Active Confusion Risk:** If `POST /research/*` executes against candidate `v10` without surfacing `is_active_calendar=False` + an explicit warning, a caller could mistake candidate research output for live/active-certified behavior.
  2. **Paper-Trading Contamination Risk (`POST /api/v1/market-data/scan`):** Because `PaperTradingPage` (`App.tsx:L653`) calls `/api/v1/market-data/scan` alongside `MarketScannerPage`, exposing candidate `calendar_version_seq` on `/market-data/scan` without separating UI usage risks showing paper traders signals computed on unpromoted calendar candidates.
  3. **Silent `404` Bypass Risk:** Lazy resolution inside `get_data_coverage` / `scan_instruments` / empty research universes causes unknown `calendar_version_seq=999999` to silently return `200` on `SAMPLE`-only or empty DBs unless validated upfront.
  4. **SAMPLE Isolation Leakage Risk:** Pinning a real `calendar_version_seq` on a `SAMPLE`-only query must still raise `400 SyntheticCalendarIsolationError`, and mixed `SAMPLE` + real `NSE`/`BSE` responses (like `coverage` rows) must keep `SAMPLE` rows marked `calendar_mode="synthetic_sample", calendar_version_seq=None`.

---

## 8. Minimal Remediation Proposal

Small, strictly additive, zero-migration remediation aligned with existing architecture:

1. **Helper for Active Status & Upfront Validation (in `services/calendar_registry.py` or `services/research.py`):**
   - When `calendar_version_seq is not None`: call `get_calendar_version(session, calendar_version_seq)` upfront so missing/unknown seqs fail fast with `RegistryNoActiveVersionError(..., error_code="calendar_version_not_found")` -> **`HTTP 404`** regardless of empty/sample universe.
   - Determine `is_active_calendar: bool | None` against `get_calendar_registry_state(session)`:
     - `VERIFIED_REGISTRY` row/run: `True` if `version_seq == state.active_version_seq` else `False`.
     - `SYNTHETIC_SAMPLE` / no real calendar bound: `None` (or explicit convention — see Decision 3).
   - Whenever `is_active_calendar is False` (candidate pinning), prepend/append a clear warning into `warnings` stating: `"Evaluated using inactive candidate calendar version_seq=<seq> (<tag>); active registry remains version_seq=<active_seq> (<active_tag>). Not promoted for runtime paper trading."`
2. **Add Optional `calendar_version_seq` Input (with `ge=1` validation) to Authorized Endpoints:**
   - Research request models (`StrictModel`): `MultiStockScanRequest`, `ResearchBacktestRequest`, `WalkForwardRequest`, `StrategyComparisonRequest` -> add `calendar_version_seq: int | None = Field(default=None, ge=1)`.
   - `GET /api/v1/market-data/coverage` (`routers/market_data.py`) -> add `calendar_version_seq: int | None = Query(default=None, ge=1)` and pass to `get_data_coverage(session, calendar_version_seq=calendar_version_seq)` (subject to Decision 1).
   - `POST /api/v1/market-data/scan` -> **hold pending Decision 1** (default recommendation: keep bound strictly to active calendar since `PaperTradingPage` shares it, while adding read-only provenance fields to `InstrumentScanResponse`).
   - Do **not** touch `risk.py`, `orders.py`, `positions.py`, `signals.py`, `backtests.py`, `portfolio.py`, `accounts.py`, or `calendar.py`.
3. **Add Provenance + `is_active_calendar` to Immediate Dataclasses & Response Schemas:**
   - `MultiStockScanSummary` & `MultiStockScanSummaryResponse`: add `is_active_calendar: bool | None = None`.
   - `ResearchBacktestResult` & `ResearchBacktestResponse`, `WalkForwardResult` & `WalkForwardResponse`, `StrategyComparisonResult` & `StrategyComparisonResponse`: add `calendar_version_seq: int | None = None`, `calendar_version_tag: str | None = None`, `calendar_mode: str = "legacy_pre_0007"`, `is_active_calendar: bool | None = None`.
   - `InstrumentCoverageSummary` & `InstrumentCoverageResponse` (per Decision 1 & 2): add per-item `calendar_version_seq`, `calendar_version_tag`, `calendar_mode`, `is_active_calendar` directly on each array element (preserving JSON `list[...]` shape), keeping `LQDEMO@SAMPLE` as `calendar_mode="synthetic_sample", calendar_version_seq=None`.
   - `InstrumentScanItem` & `InstrumentScanResponse` (if enabled per Decision 1): same per-item additive fields.
4. **Preserve `SAMPLE` vs Real Isolation Rules:**
   - Pure `SAMPLE` queries with `calendar_version_seq != None` continue raising `400 SyntheticCalendarIsolationError`.
   - Mixed `coverage` queries (`GET /market-data/coverage?calendar_version_seq=2` where DB holds both `LQDEMO@SAMPLE` and `RELIANCE@NSE`) validate `version_seq=2` exists (`404` if missing), validate `RELIANCE@NSE` against `v2`, validate `LQDEMO@SAMPLE` against `SyntheticSampleCalendarAdapter`, and label each row accurately (Decision 2).
   - Mixed `research` queries (`include_sample=True` with both real and sample bars, or real-only) remain consistent with explicit policy in Decision 2.
5. **Frontend Types (Optional Additive Update — Decision 5):**
   - Optionally mirror the new optional backend fields (`calendar_version_seq?`, `calendar_version_tag?`, `calendar_mode?`, `is_active_calendar?`) in `frontend/src/types.ts` and `client.ts` without changing UI workflows unless requested.

---

## 9. Required Regression Tests

After authorization and implementation, the test suite (`backend/tests/test_calendar_api.py` and/or a dedicated `test_aud_maj03_http_pinning.py`, plus existing suites) must verify:

1. **Active Default Behavior Unchanged:** Without `calendar_version_seq`, all four `/api/v1/research/*` routes, `/api/v1/market-data/coverage`, `/api/v1/market-data/scan`, `/api/v1/backtests/run`, and `/api/v1/risk/*` use active `v1` and fail closed (`422 calendar_coverage_incomplete`) on real NSE/BSE bars.
2. **Candidate Pinning Across Research `POST` Routes (Active `v1` + Inactive `v2`):**
   - `POST /api/v1/research/scanner`, `/backtest`, `/walk-forward`, `/compare` with `"calendar_version_seq": 2` return `200 OK`.
   - All 4 immediate `POST` responses return `calendar_version_seq == 2`, `calendar_version_tag == <cand_tag>`, `calendar_mode == "verified_registry"`, `is_active_calendar is False`, and candidate warning text in `warnings`.
   - Persisted `ResearchRun` records and `GET /api/v1/research/runs` match `v2`, while DB `calendar_registry_state.active_version_seq` remains **`1`**.
3. **Active Version Pinning Parity:** Pinning `"calendar_version_seq": <active_seq>` on an active verified version sets `is_active_calendar is True` without adding an inactive-candidate warning.
4. **Invalid / Unknown / Out-of-Range `calendar_version_seq`:**
   - Unknown `calendar_version_seq=999999` -> **`HTTP 404`** (`error_code="calendar_version_not_found"`) across `/research/*` and `/market-data/coverage` (including on empty / `SAMPLE`-only DBs!).
   - Non-positive `calendar_version_seq=0` or `-1` -> **`HTTP 422`** validation failure.
5. **Unverified Candidate Still Fails Closed:** Pinning an inactive unverified/partial version (`e.g. NSE unverified` or `2027` horizon on `v2`) still fails closed with **`HTTP 422`** (`calendar_coverage_incomplete` / `unverified_calendar_horizon`).
6. **`SAMPLE` Isolation Invariants:**
   - `provenance_mode="synthetic_sample"` or `SAMPLE`-only universe + `calendar_version_seq=2` raises **`HTTP 400`** (`synthetic_calendar_isolation_violation`).
   - `SAMPLE` operations without `calendar_version_seq` continue returning `200 OK` (`calendar_mode="synthetic_sample"`, `calendar_version_seq=None`, `is_active_calendar=None` per Decision 3).
   - `GET /api/v1/market-data/coverage?calendar_version_seq=2` (if enabled per Decision 1/2) evaluates NSE/BSE rows under `v2` (`is_active_calendar=False`) while keeping `LQDEMO@SAMPLE` under `synthetic_sample` (`calendar_version_seq=None`).
7. **Runtime Trading Boundary Preservation:**
   - `POST /api/v1/risk/evaluate`, `GET /api/v1/risk/session/{id}`, `POST /api/v1/signals/generate`, `POST /api/v1/orders`, `POST /api/v1/positions/reconcile-corporate-actions`, `POST /api/v1/backtests/run` reject `calendar_version_seq` (`422 extra_forbidden` on `StrictModel` endpoints / ignored or forbidden) and stay bound to active `v1`.
   - `GET /api/v1/calendar/*` remains `GET`-only and `live_order_routing_enabled() is False`.
8. **Full Regression & Frontend Build:** Run complete `pytest`, existing `frontend` tests (`npm.cmd test`), and `npm.cmd run build` (only after authorized implementation, zero regressions on `test_api_workflow.py`, `test_market_data_providers.py`, `test_research_engine.py`, `test_corporate_actions_and_resolution.py`, `test_calendar_api.py`).

---

## 10. Compatibility & Safety Analysis

- **Zero Schema/Migration Changes:** `ResearchRun` (`0007_phase4g2_calendar_registry`) already stores `calendar_version_seq`, `calendar_version_tag`, and `calendar_mode`. Adding `is_active_calendar` only to API response DTOs (computed dynamically against `get_calendar_registry_state(session)`) preserves `alembic head = 0007_phase4g2_calendar_registry` and avoids altering historical `ResearchRun` semantics (note: dynamic check accurately reflects whether the calendar version is *currently* active!).
- **Backward Compatibility of Array Endpoints:** Because `GET /api/v1/market-data/coverage` and `POST /api/v1/market-data/scan` return JSON arrays (`list[...]`), adding optional/defaulted fields onto each item (`InstrumentCoverageResponse`, `InstrumentScanResponse`) keeps all existing array consumers (`App.tsx`, `DataManagerPage.tsx`, `test_market_data_providers.py`, `test_api_workflow.py`) 100% backward compatible, unlike wrapping responses in an object.
- **Dataclass Compatibility:** Trailing optional fields with defaults on `ResearchBacktestResult`, `WalkForwardResult`, `StrategyComparisonResult`, `InstrumentCoverageSummary`, and `InstrumentScanItem` preserve positional and keyword construction compatibility for all existing internal callers and tests (`test_research_engine.py`, etc.).
- **Paper-Trading & Live-Trading Safety:** No order routing, risk-limit bypass, or calendar promotion endpoint is introduced. Global active registry remains untouched by per-request research pinning (`TTL=0` DB read per request remains intact).
- **Theme Preservation:** Backend API scope change preserves the existing Light/Dark UI theme architecture without modification.

---

## 11. User Authorization Decisions

Please confirm the following design decisions before implementation of `AUD-MAJ-03` begins:

1. **Decision 1 — Scope of `/api/v1/market-data/*` Endpoints (`coverage` vs `scan`):**
   - **Recommended Option A:** Add optional `calendar_version_seq: int | None` query parameter + additive provenance fields to **`GET /api/v1/market-data/coverage`**, while **keeping `POST /api/v1/market-data/scan` pinned strictly to the active registry** (optionally returning read-only provenance fields on `InstrumentScanResponse`) because `PaperTradingPage` shares `/market-data/scan` with paper-trading workflows.
   - **Alternative Option B:** Enable optional `calendar_version_seq` on **both** `GET /api/v1/market-data/coverage` and `POST /api/v1/market-data/scan` (still keeping `/signals/generate`, `/risk/*`, `/orders/*`, `/positions/*`, `/backtests/run` strictly bound to active registry).
   - **Alternative Option C:** Limit `calendar_version_seq` strictly to `/api/v1/research/*` and leave `/api/v1/market-data/*` active-only (note: leaves part 2 of `AUD-MAJ-03` open for `coverage` diagnostics when `v1` is unverified).

2. **Decision 2 — `GET /api/v1/market-data/coverage?calendar_version_seq=...` Behavior on `SAMPLE`-Only or Mixed DBs:**
   - **Recommended Option A:** Validate `calendar_version_seq` exists upfront (`404` if missing even on `SAMPLE`-only/empty DBs), apply the pinned real calendar to `NSE`/`BSE` rows (`calendar_mode="verified_registry"`), apply `SyntheticSampleCalendarAdapter` to `LQDEMO@SAMPLE` rows (`calendar_mode="synthetic_sample"`, `calendar_version_seq=None`) — unless all non-sample rows are filtered/empty and `calendar_version_seq` is incompatible, OR keep per-row provenance explicit so mixed DB coverage works cleanly in Data Manager.
   - **Alternative Option B:** Also support an optional `?exchange=NSE|BSE|SAMPLE` filter on `/market-data/coverage`, rejecting `?exchange=SAMPLE&calendar_version_seq=<int>` with `400 SyntheticCalendarIsolationError` matching `/api/v1/calendar/status`.

3. **Decision 3 — `is_active_calendar` Value for `SYNTHETIC_SAMPLE` / Empty No-Real-Bar Responses:**
   - **Recommended Option A:** Type `is_active_calendar: bool | None = None`: `True` when `verified_registry` and `calendar_version_seq == active_version_seq`, `False` when `verified_registry` candidate (`!= active_version_seq`), and `None` for `synthetic_sample` or `legacy_pre_0007` runs (since `SAMPLE` never participates in real registry activation).
   - **Alternative Option B:** Strict `bool` (`False` for `synthetic_sample` / `legacy_pre_0007` / candidates, `True` only for active `verified_registry`).

4. **Decision 4 — `ResearchRunSummaryResponse` (`GET /api/v1/research/runs`) Inclusion:**
   - **Recommended Option A:** Also include dynamically computed `is_active_calendar: bool | None = None` on `ResearchRunSummaryResponse` (and `ResearchRunDetailResponse`) alongside the 4 immediate `POST` research responses so history views match immediate responses consistently (with zero DB schema change).
   - **Alternative Option B:** Add `is_active_calendar` only to the 4 immediate `POST` responses (and enabled `/market-data/*` responses) and keep `ResearchRunSummaryResponse` unchanged.

5. **Decision 5 — Frontend Scope (`frontend/src/types.ts` & UI):**
   - **Recommended Option A (API-First Thin Slice):** Update `frontend/src/types.ts` (and optionally `client.ts` optional params) with additive optional properties only if desired, keeping frontend UI components unchanged and deferring UI calendar-selector controls to a dedicated frontend task.
   - **Alternative Option B:** Backend-only (`backend/app/*` + tests only), touching zero files under `frontend/`.

---

## 12. Git & Workspace Integrity

Pre-report baseline captured immediately prior to creating this document:
- **Repository:** `C:\Users\Lenovo\legendquant-ai`
- **Branch:** `master`
- **HEAD:** `1be69cb2cfe2f27311a18389514757b1bb90aa92`
- **Remote:** `origin -> https://github.com/raghavpahune/legendquant-ai.git`
- **Tags (`9`, untouched):** `phase4a-baseline`, `phase4b-minervini`, `phase4b-verified`, `phase4c-oneil-weinstein`, `phase4d-market-data`, `phase4e-data-manager`, `phase4f-research-engine`, `phase4g1a-corporate-actions`, `phase4g1b-risk-performance`
- **Pre-report working tree:** `33` modified (` M`), `51` untracked (`-uall`; `45` collapsed entries without `-uall`), `27` ignored top-level entries (`14,306` files with `-uall`). Zero commits, stashes, resets, or cleanups executed.
- **Verified Pre-Report File Checksums (`SHA-256`):**
  - `data/legendquant.db`: `84F4C1DB08DF44FC1F03B9BB59EFDCFD344C4814BCE5179C015560739985E432`
  - `data/sample/lqdemo_daily.csv`: `F99F2CC0379740A42178CFA56464AD95D6F900AF83D5091A93831BFA63C53F09`
  - `backend/app/api/schemas.py`: `D08E37846529DC623F705C0975DF0AD5EE44E216C86E209D411A951EF3880BBE`
  - `backend/app/api/routers/research.py`: `BDFF192A51A76648BC7C7225D26B87A91A79A1DADEAC80AFE235E9A474D77291`
  - `backend/app/api/routers/market_data.py`: `C7DD87E3C5383454AE5077B0E460051F6CFDE18908B8A442834B5D45210AA798`
  - `backend/app/services/research.py`: `006E7173B8FD825875C3B12B1BE0D8716D1B95A5130387DE473754501259DD15`
  - `backend/app/services/market_data.py`: `7D6E51A19C636B1BB963D31F2AA6EA5D40E2C4BA3F250587B8F7AF5E1C3F352E`
  - `backend/app/services/paper_execution.py`: `9778447BD4CBFD52E1B88866F5B6848ECCC5D7096225DB2C403CEA01449862B0`
  - `backend/app/research/engine.py`: `A6A938CCC6A1338A83692991ECA27EC3CB909CB2E79796AC8D92500340502C95`
  - `backend/app/research/scanner.py`: `009D6AD2257288FE9A9C284D72CEBB459ED0D10F0862C94F34F6489BBD5747D1`

Post-report integrity verification (Git counts + DB/CSV/source SHA-256 unchanged; only this single new untracked report added) will be confirmed immediately after writing this file and included in the task completion response.

---

## 13. Final Scope Review Verdict

**`READY FOR REMEDIATION AUTHORIZATION`**
