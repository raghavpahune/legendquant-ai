# PHASE 4G-2 — STEP 4J INDEPENDENT SOURCE-LEVEL AUDIT

**Repository:** `C:\Users\Lenovo\legendquant-ai` (Antigravity Workspace Only — Separate GLM workspace untouched)  
**Branch:** `master`  
**Git HEAD:** `1be69cb2cfe2f27311a18389514757b1bb90aa92`  
**Audited Deliverable:** [PHASE_4G2_STEP_4J_REPORT.md](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_STEP_4J_REPORT.md) (`41,329` B, SHA-256 `92047A8FFCFEBFCADF1310DA15496595C670475C8611B7889EC7C5A83B6573E2`)  
**Audit Date (`IST`):** `2026-12-21`  
**Audit Mode:** Strictly **READ-ONLY** (Zero source edits, zero manifest edits, zero DB/migration mutations, zero Git commits/tags/pushes; `Step 4K-A` NOT started)

---

## 1. Overall Audit Decision & Five Area Verdicts

**Overall Decision:** **`CONDITIONAL PASS`**

Step 4J ([PHASE_4G2_STEP_4J_REPORT.md](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_STEP_4J_REPORT.md)) accurately establishes the feasibility of **inactive BSE `2023–2025` candidate manifest authoring and ingestion** (`Step 4K-A`) and correctly blocks `2026` certification, `v6` activation, and unextended `CAS 1.0` intraday modeling. However, independent source verification and live read-only probes identified **three `MAJOR` findings** and **three `MINOR` findings** missed or under-scoped in Step 4J that must be resolved before any future registry activation, partial-year query relaxation, or HTTP candidate-pinning feature (`Step 4K-B` / `Migration 0008`).

### Five Required Audit Area Verdicts

| # | Audit Area | Verdict | Summary Rationale |
|---|---|---|---|
| **1** | **BSE 2023–2025 Manifest Readiness** (`Audit A`) | **`PASS WITH MINOR NOTES`** | All `68/68` BSE notices in scratch verified (`disp_status=200`, `0` HTML SHA mismatches, `13/13` 2026 PDFs hash-verified, `68/68` valid BSE URLs); schema/ingestion code supports BSE `2023–2025` inactive candidates (`bse-eq-2023/2024/2025-candidate-v1`) without code changes. Authoring must explicitly note unarchived `.zip`/gazette attachments (`AUD-MIN-02`), regular-timings baseline on `20240119-37`, and Step 4J's multi-segment/supersession constraints (`MIN-03`). |
| **2** | **NSE / BSE 2026 Partial-Year Safety** (`Audit B`) | **`CONDITIONAL PASS`** | Active `v1` and consolidated `v6` correctly reject normal `resolve_session` queries on `NSE 2026`, `BSE 2026`, and `2027+`; `2026-12-21..2026-12-31` remain unelapsed. **Condition (`AUD-MAJ-01`):** `calendar.py` has a real fail-open path where `is_timestamp_in_session(..., timeframe="1d"\|"1w")` returns `True` (`BSE 2024-11-01`) and `resolve_session_range` / `missing_trading_sessions` return `coverage_status="complete"` + trading dates (`BSE 2026-11-08`) under active `v1`. |
| **3** | **CAS 1.0 Architecture Proposal** (`Audit C`) | **`CONDITIONAL PASS`** | Correctly identifies `uq_cvo_ver_exch_date`, missing `security_cohort` discriminator, `_validate_session_windows` overlap rejection, static `09:15–15:30` baseline, and point-in-time F&O membership risk. **Condition (`AUD-MIN-03`):** Proposed `ResolvedExchangeSession` design misses pre-construction cohort filtering (causing `normal_windows`/`session_close_ist`/`is_split_session`/`is_timestamp_in_session` to leak `15:30`), `PRE_OPEN` ETF exclusions, unknown-symbol failure semantics, BSE scrip vs NSE symbol identity, and simpler daily-only / deferred-membership alternatives. |
| **4** | **HTTP Research Calendar Version Pinning** (`Audit D`) | **`CONDITIONAL PASS`** | Correctly flags `MAJ-02` (research HTTP requests omit `calendar_version_seq`, forcing HTTP callers onto active `v1`). **Condition (`AUD-MAJ-03`):** Audit missed that `ResearchBacktestResponse`, `WalkForwardResponse`, and `StrategyComparisonResponse` ALSO omit calendar version fields in immediate `POST` responses, `/api/v1/market-data/coverage` and `/api/v1/market-data/scan` lack version parameters, and pinned candidate HTTP runs require active-vs-candidate safeguards. |
| **5** | **Overall Step 4J Quality & Completeness** (`Audits A–F`) | **`CONDITIONAL PASS`** | Thorough report grounded in `39` re-verified passing calendar tests and accurate DB/hash telemetry, but missed one **MAJOR** consumer bypass (`POST /api/v1/backtests/run` executing unverified `NSE`/`BSE` bars silently under active `v1`, `AUD-MAJ-02`), under-reported `is_timestamp_in_session`/`resolve_session_range` (`AUD-MAJ-01`), missed HTTP research *response* schemas (`AUD-MAJ-03`), miscounted Section 5.1's enforcement layers (`AUD-MIN-01`), and omitted minor attachment/CAS details (`AUD-MIN-02`, `AUD-MIN-03`). |

**Authorization Guidance for `Step 4K-A`:** Authorized strictly for **inactive candidate authoring & ingestion only** (`BSE 2023–2025` candidates + inactive consolidated `NSE+BSE 2023–2025` candidate). **Do NOT** activate `v6` or any consolidated candidate, **do NOT** alter `v1` (`cal-v1-initial-unverified-seed`), **do NOT** certify `2026` as `COMPLETE`, **do NOT** mutate existing schemas/migrations (`0007`), and **do NOT** enable live trading.

---

## 2. Preflight & Repository Baseline Verification (`Audit F`)

Every integrity check executed directly against [data/legendquant.db](file:///C:/Users/Lenovo/legendquant-ai/data/legendquant.db) (`mode=ro`), [data/sample/lqdemo_daily.csv](file:///C:/Users/Lenovo/legendquant-ai/data/sample/lqdemo_daily.csv), Git state, and read-only pytest runs:

| Verification Check | Observed Baseline Value | Match Status |
|---|---|---|
| **Workspace / Branch / HEAD** | `C:\Users\Lenovo\legendquant-ai` / `master` / `1be69cb2cfe2f27311a18389514757b1bb90aa92` | Matches Step 4J |
| **`data/legendquant.db` Size & SHA-256** | `954,368` B / `3022442A3A62C8DA0093A30E8981F8E4FAD1CB373E616225736ECEB66F644870` | Unchanged |
| **SQLite `PRAGMA integrity_check` & `foreign_key_check`** | `[('ok',)]` / `[]` | Clean |
| **Alembic Head & Immutability Triggers** | `0007_phase4g2_calendar_registry` / `13` SQLite triggers | Clean |
| **`calendar_registry_state` Active Pointer** | `(singleton_id=1, active_version_seq=1, activated_by='alembic_0007_seed')` | `v1` Active |
| **Registry Versions (`v1..v6`)** | `v1` `cal-v1-initial-unverified-seed` (`bffd5d74...`), `v2` `nse-cm-2023-candidate-v1` (`ea6d5130...`), `v3` `nse-cm-2024-candidate-v1` (`9f3386e2...`), `v4` `nse-cm-2025-candidate-v1` (`49a180d5...`), `v5` `nse-cm-2023-candidate-v2` (`cbde44ff...`), `v6` `nse-cm-2023-2025-consolidated-v1` (`276c4017...`, inactive) | Exact match |
| **`v1` & `v6` Exchange Coverage Rows** | `v1`: `BSE 2023..2026 = partial`, `NSE 2024..2026 = unverified`; `v6`: `NSE 2023..2025 = complete`, `NSE 2026 = unverified`, `BSE 2023..2026 = partial` | Exact match |
| **`lqdemo_daily.csv` Size & SHA-256** | `2,227` B / `F99F2CC0379740A42178CFA56464AD95D6F900AF83D5091A93831BFA63C53F09` | Exact match |
| **`live_order_routing_enabled()`** | `False` | Disabled |

### Independent Read-Only Test Execution

All focused calendar test suites executed read-only during this audit (`0` failures, `0` skips, DB hash unchanged):
1. `test_calendar_domain.py` + `test_calendar_api.py`: **`16 passed`** (`6.76s`)
2. `test_calendar_consumer_integration.py` + `test_calendar_nse_step4g_consolidation.py`: **`9 passed`** (`5.70s`)
3. `test_calendar_ingestion.py` + `test_calendar_nse_candidates.py`: **`14 passed`** (`11.91s`)

---

## 3. Audit A — BSE 2023–2025 Evidence & Manifest Verification

### 3.1 Independent Scratch Evidence & Schema Checks
- **Scratch Location:** `C:\Users\Lenovo\.gemini\antigravity\brain\ff5712c5-68f1-4ee6-9c45-8bfc7deb05c6\scratch\official_docs_step4i\bse_notices\` (`149` files on disk: `68` `.html`, `68` `.txt`, `13` `.pdf`) + sibling index `bse_notices_summary.json` (`143,956` B, keys `['bse', 'nse']`, `68` BSE entries).
- **Automated Hash & URL Audit Results:**
  - `disp_status != 200`: `0` (`non_200 = []`)
  - Missing local HTML files: `0` (`missing_html = []`)
  - Recomputed `.html` SHA-256 vs `disp_sha256` mismatches: `0` (`bad_html_sha = []`)
  - `2026` PDF files in JSON & on disk: `13/13` verified (`bad_pdf = []`), covering 2026 notices including `20260801-1` (`71bade6a...`), `20261019-9` (`86e640df...`), and `20261117-35` (`8cb496c9...`)
  - Official URL validation via `_validate_source_url(url, exchange="BSE", is_test_fixture=False, allow_test_fixtures=False)` (`calendar_ingestion.py:L316-365`): `0` failures (`bad_url = []`, confirming `beta.bseindia.com` / `www.bseindia.com` satisfy `OFFICIAL_EXCHANGE_HOST_SUFFIXES["BSE"] = ("bseindia.com",)`).
- **Annual Notice Spot Verification & Existing NSE Baseline:**
  - Annual schedule HTMLs verified directly on disk: `20221208-31` (`2023`, `127,093` B, `f1faa1a6e17ef2ae...`), `20231212-40` (`2024`, `160,005` B, `f3ca7718db51cdef...`), `20241213-30` (`2025`, `104,056` B, `0a24893aefec8e28...`).
  - Existing checked-in NSE candidate manifests executed via `load_candidate_manifest_bundle`:
    - [nse_2023_candidate_manifest.json](file:///C:/Users/Lenovo/legendquant-ai/backend/app/market_data/calendars/nse_2023_candidate_manifest.json): `nse-cm-2023-candidate-v2`, `5` docs, `30` overrides, `manifest_sha256 = cbde44ff66ef304258aee804d8072d30cd8549672db6dc01b3a0d46ae5719ebb`
    - [nse_2024_candidate_manifest.json](file:///C:/Users/Lenovo/legendquant-ai/backend/app/market_data/calendars/nse_2024_candidate_manifest.json): `nse-cm-2024-candidate-v1`, `17` docs, `32` overrides, `manifest_sha256 = 9f3386e242e55446faf8d6c2e878c441f73f2c10e846bc2f057c1aebc4aac87f`
    - [nse_2025_candidate_manifest.json](file:///C:/Users/Lenovo/legendquant-ai/backend/app/market_data/calendars/nse_2025_candidate_manifest.json): `nse-cm-2025-candidate-v1`, `6` docs, `26` overrides, `manifest_sha256 = 49a180d5ac1eba72b7116cfbdd6d1e837782f1914a8a0edd8481b7957ca57689`
- **Confirmed Constraints & Nuances:** All four BSE authoring rules cited in Step 4J Sections 3.1 & 4 are source-accurate (`trading_holidays` vs `weekend_holidays` separation in `_cross_check_manifest_summaries` at `L1610-1689`, supersession linkage at `L968-970`, mandatory `NORMAL` window on open sessions at `calendar.py:L327-328`, `session_site IN ('PR','DR')` at `tables.py:L899`). Two omitted scratch nuances are captured in **`AUD-MIN-02`**.

---

## 4. Audit B — Partial-Year Fail-Closed Safeguards (`calendar.py`, `calendar_ingestion.py`, `calendar_registry.py`, `tables.py`)

### 4.1 Live Probe Results Against Active `v1` and Consolidated `v6` (`data/legendquant.db?mode=ro`)

| Probe Call | Target Exchange & Date | Observed Result | Expected Fail-Closed Behavior | Finding Ref |
|---|---|---|---|---|
| `cal1.resolve_session("BSE", date(2027, 1, 4))` | BSE `2027-01-04` (`v1`) | Raises `CalendarCoverageError` | Fails closed | Safe (`v1` has no `COMPLETE` years) |
| `cal6.resolve_session("NSE", date(2027, 1, 4))` | NSE `2027-01-04` (`v6`) | Raises `UnverifiedCalendarHorizonError` | Fails closed | Safe |
| `cal6.resolve_session("NSE", date(2026, 6, 15))` | NSE `2026-06-15` (`v6`) | Raises `CalendarCoverageError` | Fails closed | Safe |
| `cal1.is_timestamp_in_session("BSE", 2024-11-01 09:15 IST, timeframe="5m")` | BSE `2024-11-01` (`v1` `UNVERIFIED_WINDOW`) | Raises `SessionWindowUnverifiedError` | Fails closed | Safe for intraday (`!= 1d, 1w`) |
| `cal1.is_timestamp_in_session("BSE", 2024-11-01 09:15 IST, timeframe="1d")` | BSE `2024-11-01` (`v1` `UNVERIFIED_WINDOW`) | **Returned `True`** | Should fail closed (`CalendarCoverageError`) | **`AUD-MAJ-01`** |
| `cal1.resolve_session_range("BSE", 2026-11-08, 2026-11-08)` | BSE `2026-11-08` (`v1` `UNVERIFIED_WINDOW` in `PARTIAL` `2026`) | **Returned `range_cov="complete"`, `trading_dates=['2026-11-08']`, `sess0_cov="partial"`** | Should fail closed (`CalendarCoverageError`) | **`AUD-MAJ-01`** |
| `cal1.missing_trading_sessions("BSE", [2026-11-08], 2026-11-08, 2026-11-08)` | BSE `2026-11-08` (`v1`) | **Returned `[]`** | Should fail closed (`CalendarCoverageError`) | **`AUD-MAJ-01`** |

### 4.2 Clarification of Step 4J's "Three Layers" (`AUD-MIN-01`)
Step 4J Section 5.1 titles the subsection *"Across Three Layers"* (`L95`) while listing **4** bullets (`evaluate_official_calendar_bundle`, `load_candidate_manifest_bundle`, `_assert_version_activatable`, `resolve_session_with_metadata`). Source inspection confirms `load_candidate_manifest_bundle` (`calendar_ingestion.py:L1865-1884`) is merely an entry-point wrapper configuring `evaluate_official_calendar_bundle(..., allow_partial_publication=False)`. Meanwhile, the true underlying enforcement spans **4 distinct mechanisms**: (1) Domain/DB structural constraints (`tables.py:L970-978`, `calendar.py:L408-414`, `L599-620`), (2) Ingestion bundle completeness evaluator (`calendar_ingestion.py:L1000-1035`), (3) Registry activation gate (`calendar_registry.py:L972-1035`), and (4) Runtime domain resolution (`calendar.py:L841-879`).

---

## 5. Audit C & Audit D — CAS 1.0 Cohort Design & HTTP Version Pinning Review

- **CAS 1.0 Constraint Confirmed (`Audit C`):** Instantiating `ExchangeSessionOverride` with two `NORMAL` windows (`14:20–15:15` and `14:20–15:30` for `2026-11-08` Muhurat) raises `ValueError: Overlapping normal windows: 14:20:00-15:15:00 and 14:20:00-15:30:00` (`_validate_session_windows`, `calendar.py:L317-326`), alongside `uq_cvo_ver_exch_date` (`tables.py:L932`) and static fallback (`calendar.py:L932-940`). Step 4J accurately captures those three blockers.
- **Unaddressed Design Flaws (`AUD-MIN-03`):** Step 4J Section 6.2 assumes attaching `security_cohort` to `exchange_session_windows` and appending an optional `symbol`/`security_cohort` parameter suffices, but `ResolvedExchangeSession` (`calendar.py:L508-524`) and `ExchangeCalendarPort.is_timestamp_in_session` (`calendar.py:L719`) compute `normal_windows`, `session_close_ist`, `is_split_session`, and timestamp containment over *all* stored `NORMAL` windows unless cohort filtering executes **prior to** materializing `ResolvedExchangeSession`. Step 4J also leaves unknown symbols, `PRE_OPEN` non-commodity ETF exclusions (`2026-09-07`), BSE scrip vs NSE ticker resolution (`BSE`/`CDSL` CAS 2.0 exemption), and simpler deferred-membership / `1d`-first options unspecified.
- **HTTP Research Pinning Gap (`Audit D` / `AUD-MAJ-03`):** All 4 HTTP research POST routes ([research.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/api/routers/research.py#L105-L280)) omit `calendar_version_seq` in request schemas AND **`ResearchBacktestResponse`, `WalkForwardResponse`, and `StrategyComparisonResponse`** ([schemas.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/api/schemas.py#L1002-L1158)) also omit `calendar_version_seq`, `calendar_version_tag`, and `calendar_mode` despite `services/research.py` (`L388-390`, `L479-481`, `L561-563`) persisting them to `ResearchRun`. Further, `GET /api/v1/market-data/coverage` and `POST /api/v1/market-data/scan` ([market_data.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/api/routers/market_data.py#L180-L268)) lack candidate version selection.

---

## 6. Audit E — Consumer Inventory & Critical Bypass Finding

All calendar consumers were checked across `backend/app/services/`, `backend/app/research/`, `backend/app/execution/`, `backend/app/strategies/`, and `backend/app/api/routers/`:
- **Properly Fail-Closed Today:**
  - `services/market_data.py:L132-225` (`validate_series_calendar`) & `L670-769` (`get_data_coverage`)
  - `research/scanner.py:L185-260` (`scan_market_universe`)
  - `services/research.py:L100-247` (`_resolve_universe_bars`, `resolve_research_run_calendar`)
  - `services/daily_risk.py:L470-570` (`ensure_daily_risk_session`)
  - `services/paper_execution.py:L470-660` (`_validate_trading_session_for_order_or_fill`, `evaluate_entry_risk_for_account`) & `services/paper_workflow.py:L115-190`
  - `strategies/indicators.py:L655-734` (`filter_bars_by_session_calendar`, `align_benchmark_date_indices`)
  - `api/routers/calendar.py:L1-100` (read-only `GET` endpoints; zero mutation routes)
- **UNDETECTED BYPASS IN LEGACY BACKTEST ROUTE (`AUD-MAJ-02`):**
  `POST /api/v1/backtests/run` ([backtests.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/api/routers/backtests.py#L38-L95)) allows passing `instrument_id` for persisted `NSE`/`BSE` candles and invokes `simulate(bars, ...)` ([simulator.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/execution/paper/simulator.py#L160-L191)) **without calling `resolve_exchange_calendar` or `validate_series_calendar`**. `simulate()` instead calls `series_issues(bars, holidays=None)` -> `missing_weekdays` ([quality.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/market_data/quality.py#L109-L125)). Verified cleanly on SQLite `:memory:` with active `v1` (`NSE 2026 unverified`): `run_backtest(...)` on 4 real `NSE` June 2026 candles completed with `bars_evaluated=4`, `data_issues=[]`, `warnings=[]`.

---

## 7. Independent Audit Findings Register

Every independent finding raised against Step 4J includes all 8 required traceability fields:

### `AUD-MAJ-01` (`MAJOR`) — `ExchangeCalendarPort` Methods Fail Open on `UNVERIFIED_WINDOW` (`1d`/`1w`) & `PARTIAL`-Year Ranges
- **Original Step 4J Claim:** Section 5.1 (`MIN-01`, `L104-106`, `L200`) claims the `UNVERIFIED_WINDOW` early return before `year_cov` check applies only when `require_verified_windows=False` and *"is safe in all strict consumers (`require_verified_windows=True`) but inconsistent on direct non-strict `resolve_session`."*
- **Actual Source Evidence:** `ExchangeCalendarPort.is_timestamp_in_session` (`calendar.py:L698-719`) sets `require_windows = False` for `"1d"` and `"1w"` and passes `require_verified_windows=False` to `resolve_session`. Likewise, `VersionedExchangeCalendar.resolve_session_range` (`L966-983`) defaults `require_verified_windows=False` and hardcodes `coverage_status=CoverageStatus.COMPLETE` inside `_build_session_range_resolution` (`L1016-1053`), and `ExchangeCalendarPort.missing_trading_sessions` (`L680-696`) delegates to `resolve_session_range` without strict verification. Under active `v1`, `UNVERIFIED_WINDOW` overrides bypass `year_cov` (`L792-816`).
- **File Path + Line Numbers:** [calendar.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/market_data/calendar.py#L680-L719), [calendar.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/market_data/calendar.py#L792-L816), [calendar.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/market_data/calendar.py#L966-L983), [calendar.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/market_data/calendar.py#L1016-L1053); [PHASE_4G2_STEP_4J_REPORT.md](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_STEP_4J_REPORT.md#L104-L106).
- **Verification Method:** Live read-only probe against `data/legendquant.db?mode=ro` (`v1`): `cal1.is_timestamp_in_session("BSE", 2024-11-01 09:15 IST, timeframe="1d")` returned `True`; `cal1.resolve_session_range("BSE", 2026-11-08, 2026-11-08)` returned `coverage_status='complete'`, `trading_dates=['2026-11-08']`, `sess0.coverage_status='partial'`; `cal1.missing_trading_sessions("BSE", [2026-11-08], 2026-11-08, 2026-11-08)` returned `[]`.
- **Risk & Consequence:** Direct domain/port callers invoking `is_timestamp_in_session(..., timeframe="1d")`, `resolve_session_range`, or `missing_trading_sessions` on windows matching `UNVERIFIED_WINDOW` overrides inside `PARTIAL` years silently receive `True` / `COMPLETE` instead of `CalendarCoverageError`. *(Note: existing service callers like `validate_series_calendar` and `missing_exchange_sessions` avoid this only because they separately call `resolve_session(..., require_verified_windows=True)` or test 2-date ranges hitting non-overridden `PARTIAL` dates.)*
- **Required Corrective Action:** Enforce `year_cov` completeness before returning `UNVERIFIED_WINDOW` sessions (or reject non-complete years in `resolve_session_with_metadata` regardless of `require_verified_windows`), derive range `coverage_status` from resolved year coverage instead of hardcoding `CoverageStatus.COMPLETE` in `resolve_session_range`, and require `year_cov` fail-closed checks on `is_timestamp_in_session` and `missing_trading_sessions`.

### `AUD-MAJ-02` (`MAJOR`) — `POST /api/v1/backtests/run` Completely Bypasses `ExchangeCalendarPort` for Real `NSE`/`BSE` Instruments
- **Original Step 4J Claim:** Section 2 (`L55-68`) and Section 7 omit [backtests.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/api/routers/backtests.py) and [simulator.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/execution/paper/simulator.py), presenting all backend execution/backtesting paths as failing closed on active `v1` unverified real exchanges.
- **Actual Source Evidence:** In `run_backtest` ([backtests.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/api/routers/backtests.py#L40-L88)), when `req.instrument_id` is supplied, it resolves `Candle` rows via `resolve_candles_as_bars` and calls `simulate(bars, ...)` ([simulator.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/execution/paper/simulator.py#L160-L191)) without calling `resolve_exchange_calendar` or `validate_series_calendar`. `simulate()` validates timestamps solely with `series_issues(bars, holidays=holidays)` -> `missing_weekdays(times, holidays=None)` ([quality.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/market_data/quality.py#L109-L125)).
- **File Path + Line Numbers:** [backtests.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/api/routers/backtests.py#L38-L95); [simulator.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/execution/paper/simulator.py#L160-L191); [quality.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/market_data/quality.py#L109-L125).
- **Verification Method:** In-memory SQLite reproduction seeding `v1` active (`NSE 2026 = unverified`), real `NSE` instrument (`RELIANCE`, `is_sample=0`, `provenance='historical_import'`), and `4` `1d` candles in June 2026; calling `run_backtest(BacktestRunRequest(instrument_id=inst.id, timeframe='1d'), session=ms, ...)` succeeded with `source_label='RELIANCE@NSE (historical_csv, split_bonus)'`, `bars_evaluated=4`, `data_issues=[]`, `warnings=[]` instead of raising `CalendarCoverageError`.
- **Risk & Consequence:** Unverified real-market NSE/BSE backtests can run via HTTP `/api/v1/backtests/run` under active `v1`, silently falling back to static `weekday() < 5` gap logic and bypassing calendar immutability and provenance tracking.
- **Required Corrective Action:** Enforce `validate_series_calendar` via `resolve_exchange_calendar` inside `POST /api/v1/backtests/run` (using `SyntheticSampleCalendarAdapter` only when `inst.exchange == "SAMPLE"` or `req.instrument_id is None`) and include calendar provenance in `BacktestRunResponse` (or restrict `/api/v1/backtests/run` to `SAMPLE` and direct real backtests strictly through `/api/v1/research/backtest`).

### `AUD-MAJ-03` (`MAJOR`) — Incomplete HTTP Pinning Audit: Research `Response` Schemas & `/api/v1/market-data/*` Uncovered
- **Original Step 4J Claim:** Section 10 (`MAJ-02`, `L195`) identifies omitted `calendar_version_seq` on 4 research *request* models; Section 7 traces only `get_data_coverage` under market-data HTTP/service routes.
- **Actual Source Evidence:**
  1. `ResearchBacktestResponse` (`schemas.py:L1002-1026`), `WalkForwardResponse` (`L1063-1080`), and `StrategyComparisonResponse` (`L1119-1129`) ALSO omit `calendar_version_seq`, `calendar_version_tag`, and `calendar_mode`, even though `services/research.py` (`L388-390`, `L479-481`, `L561-563`) persists all three fields on `ResearchRun` (`ResearchRunSummaryResponse` exposes them only later via `GET /api/v1/research/runs`).
  2. `GET /api/v1/market-data/coverage` and `POST /api/v1/market-data/scan` ([market_data.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/api/routers/market_data.py#L180-L268)) have no `calendar_version_seq` query/body support and are locked onto active `v1`.
  3. Step 4J did not distinguish safe research-only candidate pinning (which should validate unknown seqs as `404` and tag outputs as candidate/unpromoted when `version_seq != active_version_seq`) from runtime paper trading/risk routes ([risk.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/api/routers/risk.py), [orders.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/api/routers/orders.py), [positions.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/api/routers/positions.py)), which must remain bound to the active registry version.
- **File Path + Line Numbers:** [schemas.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/api/schemas.py#L889-L893), [schemas.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/api/schemas.py#L1002-L1158); [research.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/api/routers/research.py#L105-L280); [market_data.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/api/routers/market_data.py#L180-L268); [research.py (service)](file:///C:/Users/Lenovo/legendquant-ai/backend/app/services/research.py#L388-L390), [L479-L481](file:///C:/Users/Lenovo/legendquant-ai/backend/app/services/research.py#L479-L481), [L561-L563](file:///C:/Users/Lenovo/legendquant-ai/backend/app/services/research.py#L561-L563).
- **Verification Method:** Direct inspection of Pydantic schemas, FastAPI routers, and `ResearchRun` persistence paths.
- **Risk & Consequence:** Immediate HTTP research responses lack calendar provenance (`Run` attribution invisible until querying `/runs`); exposing `calendar_version_seq` on research routes without response attribution and active-vs-candidate flagging would obscure whether results used an unpromoted candidate version.
- **Required Corrective Action:** When exposing optional `calendar_version_seq` on HTTP research requests (`scanner`, `backtest`, `walk-forward`, `compare`, and optionally `GET /market-data/coverage?calendar_version_seq=`), populate `calendar_version_seq`, `calendar_version_tag`, `calendar_mode`, and `is_active_calendar` on all four immediate `POST` response models (`ResearchBacktestResponse`, `WalkForwardResponse`, `StrategyComparisonResponse`, `MultiStockScanSummaryResponse`). Keep `risk`/`orders`/`positions` locked to the active registry.

### `AUD-MIN-01` (`MINOR`) — Step 4J Section 5.1 Heading `"Three Layers"` Disagrees With Listed Mechanisms & Actual 4-Safeguard Architecture
- **Original Step 4J Claim:** Section 5.1 item 2 says *"Exact Code Restrictions Across Three Layers:"* (`L95`) then lists 4 bullets (`evaluate_official_calendar_bundle`, `load_candidate_manifest_bundle`, `_assert_version_activatable`, `resolve_session_with_metadata`).
- **Actual Source Evidence:** `load_candidate_manifest_bundle` (`calendar_ingestion.py:L1865-1884`) is a convenience wrapper calling `evaluate_official_calendar_bundle(..., allow_partial_publication=False)`. Meanwhile, the real 4 independent safeguards are: (1) Domain/DB structural constraints (`tables.py:L970-978`, `calendar.py:L408-414`, `L599-620`), (2) Ingestion completeness evaluator (`calendar_ingestion.py:L1000-1035`), (3) Registry activation gate (`calendar_registry.py:L972-1035`), and (4) Domain session resolution (`calendar.py:L841-879`).
- **File Path + Line Numbers:** [PHASE_4G2_STEP_4J_REPORT.md](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_STEP_4J_REPORT.md#L95-L106); [calendar_ingestion.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/services/calendar_ingestion.py#L1000-L1035), [L1865-L1884](file:///C:/Users/Lenovo/legendquant-ai/backend/app/services/calendar_ingestion.py#L1865-L1884); [calendar_registry.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/services/calendar_registry.py#L972-L1035); [tables.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/models/tables.py#L970-L978).
- **Verification Method:** Call-graph trace across ingestion, registry, ORM, and domain code.
- **Risk & Consequence:** Minor documentation inconsistency between heading and bullet count; understates structural DB `CheckConstraint` (`ck_ecc_complete_attestation`) & domain dataclass invariants (`__post_init__`).
- **Required Corrective Action:** Refer cleanly to the **three procedural gates + DB/domain structural invariants** in future reports/specs.

### `AUD-MIN-02` (`MINOR`) — Unmentioned Scratch Evidence Nuances (Unarchived `.zip`/Gazette Attachments & Implicit `20240119-37` Clock Text)
- **Original Step 4J Claim:** Section 1 / Section 4 states all `68` downloaded BSE notices pass HTTP `200` and SHA-256 checks, making BSE `2023–2025` *"100% feasible... based on Step 4I primary HTML artifacts"* (`L89`).
- **Actual Source Evidence:** `68/68` HTML files + `13/13` 2026 PDFs match SHA-256 digests on scratch disk. However: (1) pre-2026 attachments referenced inside HTML bodies (`GazetteSearchaspx__2__230627_105509.pdf` in `20230627-2`, `Annexure_EQ.zip` in `20230429-3`, `20240613-6`, `20241218-54`, `20250618-1`, `20251226-1`, etc.) were **not archived** in `bse_notices/` (`0` `.zip` files and `0` pre-2026 `.pdf`s on disk; all holiday dates & session timings appear inline in HTML tables/bodies); (2) `20240119-37` (`2024-01-20` Sat PR, `1,279` chars) states *"regular timings"* without printing `09:15–15:30` inline.
- **File Path + Line Numbers:** [PHASE_4G2_STEP_4J_REPORT.md](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_STEP_4J_REPORT.md#L16-L23), [L79-L93](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_STEP_4J_REPORT.md#L79-L93); scratch files `bse_notices_summary.json` and `bse_notices/*.txt`.
- **Verification Method:** Disk inventory count + full SHA-256 verification + text inspection on `bse_notices/*.txt`.
- **Risk & Consequence:** Potential confusion during independent manifest review regarding why ZIP links inside DR notices are not hashed and where `2024-01-20` `09:15–15:30` clock bounds originate.
- **Required Corrective Action:** Record inline-HTML vs non-archived DR-ZIP provenance explicitly in BSE `2023–2025` manifest notes during `Step 4K-A`, and cite `20231212-40` regular Equity session baseline in `20240119-37` notes.

### `AUD-MIN-03` (`MINOR`) — CAS 1.0 Proposal Misses Pre-Construction Filtering on `ResolvedExchangeSession`, Edge Cases & Simpler Options
- **Original Step 4J Claim:** Section 6.2 proposes adding `exchange_session_regimes`, optional `security_cohort` on `exchange_session_windows`, and `exchange_security_cohort_memberships`, adding optional `symbol` / `security_cohort` to `resolve_session` and `is_timestamp_in_session` while noting daily consumers stay unaffected.
- **Actual Source Evidence:** `ResolvedExchangeSession` (`calendar.py:L508-L524`) computes `normal_windows`, `session_open_ist`, `session_close_ist`, and `is_split_session` unconditionally over `self.windows`, and `ExchangeCalendarPort.is_timestamp_in_session` (`L719`) runs `any(w.contains(...) for w in session.normal_windows)`. Storing multi-cohort `NORMAL` windows inside a shared `ResolvedExchangeSession` without cohort filtering *before* materialization causes `session_close_ist` (`max`) to report `15:30` for CAS F&O stocks and `is_split_session` (`len > 1`) to return `True`. Additionally, Step 4J omits: (a) how unknown/unmapped symbols behave under incomplete CAS membership coverage, (b) BSE numeric scrip codes vs NSE ticker symbols (`normalize_exchange_symbol` `L1354-1399`) for `BSE`/`CDSL` CAS 2.0 exemptions (`20261117-35`), (c) `PRE_OPEN` non-commodity ETF exclusions (`2026-09-07`), and (d) comparison against a simpler `1d`-only / deferred-membership interim option (keep schema `v1.0` for `1d` research and fail closed on `[2026-08-03..2026-12-06]` intraday timestamps until verified point-in-time F&O lists are licensed and archived).
- **File Path + Line Numbers:** [PHASE_4G2_STEP_4J_REPORT.md](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_STEP_4J_REPORT.md#L129-L175); [calendar.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/market_data/calendar.py#L300-L355), [L505-L545](file:///C:/Users/Lenovo/legendquant-ai/backend/app/market_data/calendar.py#L505-L545), [L698-L719](file:///C:/Users/Lenovo/legendquant-ai/backend/app/market_data/calendar.py#L698-L719), [L883-L907](file:///C:/Users/Lenovo/legendquant-ai/backend/app/market_data/calendar.py#L883-L907), [L1354-L1399](file:///C:/Users/Lenovo/legendquant-ai/backend/app/market_data/calendar.py#L1354-L1399).
- **Verification Method:** Reproduced `ValueError: Overlapping normal windows: 14:20:00-15:15:00 and 14:20:00-15:30:00` in `ExchangeSessionOverride`; inspected `ResolvedExchangeSession` and `normalize_exchange_symbol`.
- **Risk & Consequence:** Implementing Section 6.2 without pre-construction cohort filtering would fail open for `15:15–15:30` bars on F&O stocks and corrupt `is_split_session`, or build `exchange_security_cohort_memberships` ahead of legally archived point-in-time F&O eligibility datasets.
- **Required Corrective Action:** Require `ResolvedExchangeSession` to materialize strictly cohort-filtered windows (or fail closed with `SessionWindowUnverifiedError` in `(15:15, 15:30]` when symbol/cohort is missing/unverified), cover `PRE_OPEN` windows + NSE/BSE canonical instrument mapping, and compare the simpler `1d`-only/deferred-membership trade-off in any future `Migration 0008` design RFC.

---

## 8. Final Read-Only Stop-Condition Gate

This audit makes **zero** modifications to Python code, tests, manifests, SQLite tables, Alembic migrations, frozen fixtures, or Git history, activates **zero** registry versions (`v1` remains active, `v6` remains inactive), preserves `live_order_routing_enabled() == False`, and stops strictly before `Step 4K-A`. Final post-write Git/DB/checksum telemetry is appended to the audit response upon completion.
