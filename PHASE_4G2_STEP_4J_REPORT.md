# PHASE 4G-2 — STEP 4J AUDIT REPORT
## BSE 2023–2025 Manifest Readiness, 2026 Partial-Coverage Constraints, CAS 1.0 Cohort Architecture & Consumer Impact

**Repository:** `C:/Users/Lenovo/legendquant-ai` (Antigravity Workspace Only)  
**Branch:** `master`  
**Git HEAD:** `1be69cb2cfe2f27311a18389514757b1bb90aa92`  
**Audit Date (`IST`):** `2026-12-20`  
**Audit Mode:** Strictly **READ-ONLY** (Zero source, test, manifest, DB, migration, or Git mutations; no Step 4K work started)  

---

## 1. Executive Summary

Step 4J audited the calendar codebase, existing NSE `2023–2025` candidate manifests, persistence/migration rules, Step 4I BSE `2023–2026` & NSE `2026` primary evidence, CAS 1.0 security-cohort intraday requirements, and all backend consumers.

### Core Verified Verdicts

| Audit Track | Verdict | Key Verified Determinations |
|---|---|---|
| **BSE 2023–2025 Candidate Ingestion** | **`FEASIBLE NOW (0 BLOCKERS)`** | Existing schema (`CANDIDATE_MANIFEST_REQUIRED_KEYS`, `OfficialDocumentFormat.HTML = "html"`, `bseindia.com` host suffix check, supersession DAG, `load_candidate_manifest_bundle`, `ingest_candidate_manifest`) already supports BSE `2023`, `2024`, and `2025` **inactive** candidate creation & ingestion without code changes. All `68` downloaded BSE notices in scratch passed HTTP `200` and SHA-256 verification. |
| **NSE & BSE 2026 Activation / Full Certification** | **`BLOCKED UNTIL >= 2027-01-01`** | `2026-12-21..2026-12-31` (`11` days) remain unelapsed on `2026-12-20`. Existing validator (`evaluate_official_calendar_bundle`, `L1000`) forbids `COMPLETE` unless `eff_start == Jan 01` and `eff_end == Dec 31`, `load_candidate_manifest_bundle` (`L1868-1877`) hardcodes `COMPLETE` / `allow_partial_publication=False`, `VersionedExchangeCalendar` (`L841`) rejects all queries in `PARTIAL` years, and `_assert_version_activatable` (`L988-1007`) forbids activating any snapshot containing non-complete rows. |
| **CAS 1.0 (`2026-08-03..2026-12-06`) Security-Cohort Split** | **`BLOCKED WITHOUT ADDITIVE SCHEMA EXTENSION`** | Current schema permits one override per `(version_seq, exchange, session_date)` (`uq_cvo_ver_exch_date`), stores no security-cohort column on `exchange_session_windows`, and `_validate_session_windows` (`calendar.py:L317-326`) rejects overlapping `NORMAL` windows (`09:15–15:15` vs `09:15–15:30`). Daily (`1d`) consumers are unaffected; intraday consumers during `2026-08-03..2026-12-06` require cohort-aware modeling (`schema v1.1` + additive migration `0008`). |
| **Runtime Fail-Closed Posture** | **`PRESERVED / DO NOT ACTIVATE v6`** | Registry `v1` stays active (`NSE` unverified, `BSE` partial); `v6` stays inactive (`nse-cm-2023-2025-consolidated-v1`); live trading remains disabled (`live_order_routing_enabled() == False`). |

---

## 2. Actual Files Inspected

### 2.1 Application Code, Migrations, Manifests & Reports
- Domain & port contract: [calendar.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/market_data/calendar.py) (`1,503` lines)
- Calendar registry persistence & activation guard: [calendar_registry.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/services/calendar_registry.py) (`1,598` lines)
- Official calendar ingestion & manifest validator: [calendar_ingestion.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/services/calendar_ingestion.py) (`2,041` lines)
- ORM models & immutability listeners: [tables.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/models/tables.py) (`L750-1054`)
- DB immutability triggers & session engine: [calendar_triggers.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/database/calendar_triggers.py) (`140` lines), [session.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/database/session.py) (`93` lines)
- Alembic migration & `v1` seed: [0007_phase4g2_calendar_registry.py](file:///C:/Users/Lenovo/legendquant-ai/backend/alembic/versions/0007_phase4g2_calendar_registry.py) (`L1-700`)
- Candidate manifests & package index: [\_\_init\_\_.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/market_data/calendars/__init__.py), [nse_2023_candidate_manifest.json](file:///C:/Users/Lenovo/legendquant-ai/backend/app/market_data/calendars/nse_2023_candidate_manifest.json) (`1,226` lines), [nse_2024_candidate_manifest.json](file:///C:/Users/Lenovo/legendquant-ai/backend/app/market_data/calendars/nse_2024_candidate_manifest.json) (`1,760` lines), [nse_2025_candidate_manifest.json](file:///C:/Users/Lenovo/legendquant-ai/backend/app/market_data/calendars/nse_2025_candidate_manifest.json) (`1,123` lines)
- API & error handlers: [main.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/main.py) (`L140-230`), [calendar.py (router)](file:///C:/Users/Lenovo/legendquant-ai/backend/app/api/routers/calendar.py) (`251` lines), [research.py (router)](file:///C:/Users/Lenovo/legendquant-ai/backend/app/api/routers/research.py) (`308` lines), [market_data.py (router)](file:///C:/Users/Lenovo/legendquant-ai/backend/app/api/routers/market_data.py) (`L140-268`), [schemas.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/api/schemas.py) (`L450-620`, `L880-1272`)
- Backend consumers & guards: [market_data.py (service)](file:///C:/Users/Lenovo/legendquant-ai/backend/app/services/market_data.py) (`L125-270`, `L660-785`, `L970-1189`), [daily_risk.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/services/daily_risk.py) (`L45-190`), [scanner.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/research/scanner.py) (`L1-420`, `L580-700`), [research.py (service)](file:///C:/Users/Lenovo/legendquant-ai/backend/app/services/research.py) (`L75-609`), [engine.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/research/engine.py) (`L1-120`, `L470-820`), [paper_execution.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/services/paper_execution.py) (`1,136` lines), [paper_workflow.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/services/paper_workflow.py) (`L115-260`), [indicators.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/strategies/indicators.py) (`L630-734`), [providers.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/market_data/providers.py) (`L830-860`, `L1205-1235`), [sample.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/market_data/sample.py) (`96` lines), [exceptions.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/services/exceptions.py) (`59` lines), [live_disabled.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/execution/live_disabled.py) (`15` lines)
- Calendar tests inspected: [test_calendar_domain.py](file:///C:/Users/Lenovo/legendquant-ai/backend/tests/test_calendar_domain.py), [test_calendar_ingestion.py](file:///C:/Users/Lenovo/legendquant-ai/backend/tests/test_calendar_ingestion.py), [test_calendar_api.py](file:///C:/Users/Lenovo/legendquant-ai/backend/tests/test_calendar_api.py) (`L1-200`), [test_calendar_consumer_integration.py](file:///C:/Users/Lenovo/legendquant-ai/backend/tests/test_calendar_consumer_integration.py) (`L1-200`, `L800-996`), [test_calendar_nse_candidates.py](file:///C:/Users/Lenovo/legendquant-ai/backend/tests/test_calendar_nse_candidates.py) (`L1-200`), [test_calendar_nse_step4d_verification.py](file:///C:/Users/Lenovo/legendquant-ai/backend/tests/test_calendar_nse_step4d_verification.py) (`L1-120`), [test_calendar_nse_step4g_consolidation.py](file:///C:/Users/Lenovo/legendquant-ai/backend/tests/test_calendar_nse_step4g_consolidation.py), [calendar_test_helpers.py](file:///C:/Users/Lenovo/legendquant-ai/backend/tests/calendar_test_helpers.py) (`L1-120`)
- Prior reports & repository config: [PHASE_4G2_STEP_4H_REPORT.md](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_STEP_4H_REPORT.md), [PHASE_4G2_STEP_4I_REPORT.md](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_STEP_4I_REPORT.md), [.gitignore](file:///C:/Users/Lenovo/legendquant-ai/.gitignore)

### 2.2 Scratch Step 4I Evidence Files Verified
- `scratch/official_docs_step4i/bse_notices_summary.json` (`143,956` B; all `68` BSE notices verified `disp_status == 200` and `0` HTML/PDF SHA-256 mismatches against files on disk)
- `scratch/official_docs_step4i/bse_compact_2023.txt` (`570` lines), `bse_compact_2024.txt` (`1,020` lines), `bse_compact_2025.txt` (`745` lines), `bse_compact_2026.txt` (`478` lines)

---

## 3. Manifest Schema Audit

### 3.1 Verified Facts (`calendar_ingestion.py`, `calendar.py`, `calendar_registry.py`, `tables.py`)
1. **Top-Level Keys (`CANDIDATE_MANIFEST_REQUIRED_KEYS`, `calendar_ingestion.py:L117-134`):**
   - Required (`14` keys): `schema_version`, `version_tag`, `exchange`, `segment`, `calendar_year`, `timezone` (enforced `"Asia/Kolkata"` at `L1736`), `candidate_status` (blocks `"active"`, `"published"`, `"promoted"` at `L1742`), `official_source_documents`, `trading_holidays`, `special_trading_sessions`, `modified_holidays`, `superseded_sources`, `completeness_assessment`, `unresolved_evidence`.
   - Convention keys in existing `nse_2023`/`2024`/`2025` manifests: `verified_by`, `verified_at`, `baseline_market_timings_ist`, `weekend_holidays`, `notes`.
2. **Format & Origin Validation (`L76-114`, `L280-320`):**
   - `OfficialDocumentFormat` supports `{"pdf", "zip", "html", "json", "csv", "text"}`.
   - `OFFICIAL_EXCHANGE_HOST_SUFFIXES` allows `"nseindia.com"` for `NSE` and `"bseindia.com"` for `BSE`.
   - Verified BSE historical notices (`2022–2025`, `beta.bseindia.com/markets/MarketInfo/DispNewNoticesCirculars.aspx?page=<id>`, `document_format="html"`) satisfy both URL host validation and format enum without code changes.
3. **Summary Cross-Checks (`_cross_check_manifest_summaries`, `L1606-1689`):**
   - `trading_holidays[*].date` must match **exact** resolved `SessionType.CLOSED_HOLIDAY` dates (weekday closed holidays). **Weekend closed holidays (`SessionType.WEEKEND_CLOSED`) belong in `weekend_holidays`**, not `trading_holidays`, or cross-check raises `calendar_manifest_mismatch`.
   - `special_trading_sessions[*].date` must match `{SessionType.SPECIAL_WEEKEND, SessionType.MUHURAT}`.
   - `modified_holidays[*]` asserts `(date, effective_is_open, effective_session_type)` against resolved overrides.
   - `superseded_sources[*].circular_id` must match `{d.circular_id for d in docs if d.classification == DocumentClassification.SUPERSEDED}` and every wholly superseded circular must be named in some active document's `supersedes_circular_ids` (else orphan error in `evaluate_official_calendar_bundle`, `L968-970`).
4. **Hard Constraints in DB & Domain Models:**
   - `exchange_session_windows.session_site` (`tables.py:L899`): `session_site IS NULL OR session_site IN ('PR', 'DR')`.
   - `DomainExchangeSessionOverride` (`calendar.py:L327`): verified open sessions (`is_open=True, verification_status='verified'`) **must contain at least one `SessionWindowType.NORMAL` window**, and `normal` windows cannot overlap (`L317-326`).
   - `compute_calendar_manifest_sha256` (`calendar_registry.py:L140-290`): deterministic canonical hash over sorted normalized `coverage` + `overrides` + `windows`.
5. **Existing Candidate Loading & Domain Health Check (Verified by Live Execution):**
   - Executed `.\.venv\Scripts\pytest.exe backend\tests\test_calendar_domain.py -v --tb=short`: **`10 passed in 2.69s`**.
   - Executed in-memory `load_candidate_manifest_bundle` on all 3 checked-in NSE manifests (`nse_2023/2024/2025`): all 3 parsed cleanly with status `complete`:
     - `NSE 2023`: `nse-cm-2023-candidate-v2`, `5` docs, `30` overrides, `manifest_sha256 = cbde44ff66ef304258aee804d8072d30cd8549672db6dc01b3a0d46ae5719ebb`
     - `NSE 2024`: `nse-cm-2024-candidate-v1`, `17` docs, `32` overrides, `manifest_sha256 = 9f3386e242e55446faf8d6c2e878c441f73f2c10e846bc2f057c1aebc4aac87f`
     - `NSE 2025`: `nse-cm-2025-candidate-v1`, `6` docs, `26` overrides, `manifest_sha256 = 49a180d5ac1eba72b7116cfbdd6d1e837782f1914a8a0edd8481b7957ca57689`

---

## 4. BSE 2023–2025 Feasibility Matrix

**Verified Result:** BSE `2023`, `2024`, and `2025` Equity calendars are **100% feasible for candidate manifest creation and inactive registry ingestion using the unmodified codebase**, based on Step 4I primary HTML artifacts verified on scratch disk (`68/68` HTTP `200`, `0` SHA-256 mismatches).

| Year & Target Tag | Annual Schedule & Full-Year Proof | Closed Weekdays & Weekends | Special & Muhurat Sessions | Supersessions, Deferrals & Multi-Segment Caveats | Feasibility Verdict |
|---|---|---|---|---|---|
| **BSE 2023**<br>(`bse-eq-2023-candidate-v1`) | `20221208-31` (`2022-12-08`, `General/Trading`, `127,093` B, `f1faa1...`) + negative archive proof (`2022-12-01..2023-12-31`) | **`15`** closed weekdays (`Jun 28` replaced by `Jun 29` via `20230627-2` & `20230627-4`); **`3`** weekend closed (`Feb 18, Apr 22, Jul 29`) | **`2023-11-12` Sun Muhurat** (`20231027-40`, `18:15–19:15`, supersedes `20221208-31` on Nov 12); weekday normal DR/PR (`20230429-3` `May 02–05` DR, `20231223-1` `Dec 26–27` DR, `20231228-1` `Dec 28` PR); corroborating (`20221219-12`, `20221221-1`, `20230927-65`, `20230110-20`) | `20230627-2` must set `supersedes_circular_ids=["20221208-31"]`, emit `2023-06-28` (`normal`, `is_open=True`, explicit `NORMAL` `09:15–15:30` window) and `2023-06-29` (`closed_holiday`, `is_open=False`); `20230627-4` has `records=[]`. Do **not** apply `20231228-1` `"onwards"` to Dec 29–31; map `2023-05-06` PR mock (`20230429-3`) as `weekend_closed`. | **READY NOW** (no code changes needed) |
| **BSE 2024**<br>(`bse-eq-2024-candidate-v1`) | `20231212-40` (`2023-12-12`, `General/Trading`, `160,005` B, `f3ca77...`) + negative archive proof (`2024-01-01..2024-12-31`) | **`16`** closed weekdays (`14` base minus `Nov 01` + `2024-01-22` [`20240119-39`], `2024-05-20` [`20240408-25`], `2024-11-20` [`20241108-19` + `20241113-31`]); **`5`** weekend closed (`Apr 14, Apr 21, Sep 07, Oct 12, Nov 02`) | **`2024-01-20` Sat PR** (`20240119-37`, `09:15–15:30`); **`2024-03-02` Sat PR->DR** (`20240214-20` + corroborating `20240302-3`, `09:15–10:00` PR + `11:30–12:30` DR; `20240214-31` mock shift); **`2024-05-18` Sat PR->DR** (`20240507-18`); **`2024-11-01` Fri Muhurat** (`20241019-1`, `18:00–19:00`); weekday DR (`20240416-1` `Apr 16`, `20240417-2` `Apr 18` PR, `20240613-6` `Jun 18–19` DR, `20241218-54` `Dec 23–24` DR) | (1) `20231228-43` & `20240424-5` must have `classification="superseded"`, `records=[]`, listed in `superseded_sources`, and be superseded by `20240119-37` & `20240426-3`. (2) **Multi-segment trap:** `20240417-2` (`Apr 17`) & `20240613-6` (`Jun 17`) evening sessions apply **only to Commodity/EGR** while Equity was closed (`Ram Navami`, `Bakri Id`) — records MUST scope to Equity dates (`2024-04-18` PR, `2024-06-18..19` DR) only! (3) `20240302-3` uses `records=[]` (matching `NSE/MSD/60942` pattern) to avoid duplicate date collision with `20240214-20`. (4) `20240119-37` requires explicit `09:15–15:30` PR windows. | **READY NOW** (careful multi-segment scoping required during authoring) |
| **BSE 2025**<br>(`bse-eq-2025-candidate-v1`) | `20241213-30` (`2024-12-13`, `General/Trading`, `104,056` B, `0a2489...`) + negative archive proof (`2025-01-01..2025-12-31`) | **`13`** closed weekdays; **`4`** weekend closed (`Jan 26, Apr 06, Jun 07, Jul 06`) | **`2025-02-01` Sat Union Budget** (`20241223-12`, `09:15–15:30`, no `T+0`); **`2025-10-21` Tue Muhurat** (`20250922-21`, `13:45–14:45`); weekday DR (`20250618-1` `Jun 18–20`, `20251226-1` `Dec 26–30`); corroborating mocks/settlement/interoperable (`20241224-39`, `20241231-65`, `20250329-1/2`, `20250904-56`, `20251009-7`, `20251121-69`, `20251213-1/2`) | `20250922-21` (`supersedes 20241213-30`) replaces `Oct 21` `unverified_window` placeholder. `20250329-1/2` and `20251213-1/2` were Saturday non-live mocks/drills (do not misclassify as Equity outages or open sessions). | **READY NOW** (no code changes needed) |

**Assumptions vs Facts on Provenance Paths:** All BSE HTML files and SHA-256 digests (`disp_sha256` & `DispNewNoticesCirculars.aspx?page=...` URLs) exist today in `scratch/official_docs_step4i/`. In `load_candidate_manifest_bundle`, JSON manifests store `source_sha256` + `source_url`; raw byte re-hashing (`actual_sha == source_sha256`) executes only when callers pass `raw_artifacts_by_circular_id` or `raw_artifacts_by_sha256`. Requiring raw artifacts during Step 4K verification scripts is recommended (do not bloat the Git repo unless explicitly requested).

---

## 5. NSE / BSE 2026 Partial-Coverage Analysis

### 5.1 Verified Code Behavior
1. **Why 2026 Cannot Be `COMPLETE` on `2026-12-20`:**
   - Days `2026-12-21..2026-12-31` (`11` days, incl. scheduled Dec 25 holiday) are in the future relative to `2026-12-20`. Prospective exchange outages or emergency circulars cannot be ruled out.
2. **Exact Code Restrictions Across Three Layers:**
   - **Ingestion Validator (`calendar_ingestion.py:L1000-1035`):** `evaluate_official_calendar_bundle` appends a blocking reason whenever `eff_start != date(year, 1, 1)` or `eff_end != date(year, 12, 31)`. Thus `[2026-01-01, 2026-12-20]` is classified **`CoverageStatus.PARTIAL`**. It persists ONLY if called via `ingest_official_calendar_bundle(..., allow_partial_publication=True, activate=False)`.
   - **Manifest Loader (`calendar_ingestion.py:L1865-1884`):** `load_candidate_manifest_bundle` hardcodes `intended_status_by_exchange_year={(exch, year): CoverageStatus.COMPLETE}` and `allow_partial_publication=False` — unconditionally rejecting any 2026 partial manifest JSON today.
   - **Activation Guard (`calendar_registry.py:L972-1035`):** `_assert_version_activatable` rejects activating any version containing ANY row where `coverage_status != CoverageStatus.COMPLETE` (`L988-1007`).
   - **Domain Resolution Mismatch (`calendar.py:L841-879`):** Look at `VersionedExchangeCalendar.resolve_session_with_metadata`:
     - Lines `L854-868` ALREADY enforce an intra-year horizon cliff (`UnverifiedCalendarHorizonError` when `session_date > year_cov.coverage_end_date`) for `COMPLETE` rows with `coverage_end_date < Dec 31` (explicitly unit-tested in [test_calendar_domain.py](file:///C:/Users/Lenovo/legendquant-ai/backend/tests/test_calendar_domain.py#L480-L529) using `end_date=date(2026, 12, 25)`!).
     - However, line `L841` rejects **every** non-`UNVERIFIED_WINDOW` date in a `CoverageStatus.PARTIAL` year unconditionally (`CalendarCoverageError`), even dates inside `[coverage_start_date, coverage_end_date]` (`2026-01-01..2026-12-20`)!
     - **Minor edge case (`calendar.py:L795-816`):** Overrides with `SessionType.UNVERIFIED_WINDOW` (e.g., BSE `2026-11-08` in `v1`) return BEFORE `year_cov` checks when `require_verified_windows=False`. Runtime callers (`is_trading_day`, `validate_series_calendar`, `paper_execution`) pass `require_verified_windows=True` so they fail closed with `SessionWindowUnverifiedError`.

### 5.2 Safe Representation Options for 2026
- **Recommended Option (Conservative, Zero Policy Change Today):** Keep `NSE 2026` (`unverified`) and `BSE 2026` (`partial`) non-complete until **`>= 2027-01-01`**, then complete year-end circular verification (`2026-12-21..2026-12-31`), ingest complete `2026` (with CAS 1.0 schema extension if intraday accuracy in Aug–Dec 2026 is required), and promote cleanly.
- **Alternative Future Option (If Same-Year Backtesting Through `2026-12-20` Is Needed Before `2027-01-01`):** Introduce a distinct verified sub-annual mode (e.g., `VERIFIED_THRU_DATE` or explicit partial-horizon opt-in on `resolve_session` where `coverage_status == PARTIAL` AND `coverage_start_date..coverage_end_date` is backed by complete circulars + verified retrieval horizon), permitting queries strictly inside `[2026-01-01, 2026-12-20]` while still raising **`UnverifiedCalendarHorizonError`** for `>= 2026-12-21` and blocking global live/runtime activation on future dates! *(Must NEVER spoof `coverage_end_date = 2026-12-31` or fabricate completeness.)*

---

## 6. CAS 1.0 Security-Cohort Intraday Representation & Safe Future Architecture Proposal

### 6.1 Verified Problem Statement (From Step 4I Official Circulars + Code Inspection)
From **`2026-08-03` through `2026-12-06`** (`CAS 1.0`, under SEBI Circular `I/2765/2026`, `NSE/CMTR/74466`, `BSE 20260801-1`):
- All NSE CM & BSE Equity stocks opened together at `09:15:00 IST`.
- **CAS-eligible F&O stocks** (`~208` securities per `NSE/CMTR/77355` FAQ #38) closed Continuous Trading (`NORMAL`) at **`15:15:00 IST`** and entered Closing Auction (`15:15:00–15:35:00 IST`).
- **Non-CAS Equity stocks** continued `NORMAL` trading until **`15:30:00 IST`** (`Closing` `15:30–15:40`/`15:50`).
- **Post-Close** ran `15:50:00–16:00:00 IST` (shifted from `15:40–16:00`).
- Crucially, **`2026-11-08` Muhurat** ALSO ran under this CAS 1.0 cohort split (`14:20–15:15` CAS vs `14:20–15:30` Non-CAS; `CMTR/76941`, `BSE 20261019-9`).
- Additionally, effective **`2026-09-07`** Pre-Open order entry changed to `09:00–09:05` (both) + `09:05–09:10*` (limit) + `09:10–09:12` matching (and non-commodity ETFs were excluded from Pre-Open per `NSE/CMTR/76101`), while effective **`2026-12-07`** (`CAS 2.0`) Continuous Trading returned to `09:15–15:30` for all stocks (`BSE` & `CDSL` exempt from CAS on BSE per `20261117-35` §1 unless BCI).

**Why Current Code Cannot Represent CAS 1.0 Safely:**
1. `CalendarVersionOverride` unique constraint `uq_cvo_ver_exch_date` (`tables.py:L917`) allows only **one** `ExchangeSessionOverride` per `(version_seq, exchange, session_date)`.
2. `CalendarSessionWindow` (`tables.py:L883-910`) has **no cohort / security-group discriminator**.
3. `_validate_session_windows` (`calendar.py:L317-326`) rejects overlapping `SessionWindowType.NORMAL` intervals (`09:15–15:15` and `09:15–15:30`).
4. `VersionedExchangeCalendar.resolve_session_with_metadata` (`calendar.py:L932-940`) falls back to static `09:15–15:30` (`NSE_BSE_SESSION_OPEN`/`CLOSE`) whenever a date has no override, ignoring 2026 multi-regime baseline shifts.

### 6.2 Recommended Additive Architecture Proposal (Zero Breaking Changes; Strict Causal Fidelity)

> **Design Principle:** Separate **daily session existence (`is_open` — uniform across cohorts)** from **intraday cohort window resolution**, without altering `v1–v6` manifest hashes or existing callers.

1. **Additive DB Schema Extension (Future Migration `0008+`, Preserving Immutable Tables):**
   - **Add `exchange_session_regimes` (or date-range default profiles inside a version):**
     Stores baseline window profiles for `(version_seq, exchange, regime_code, effective_from, effective_to, security_cohort)` with circular provenance (`circular_id`, `source_url`, `source_sha256`), avoiding creating 100+ redundant daily rows per year for unchanged regime weekdays (`2026-08-03..2026-12-06`). Enforce `BEFORE UPDATE` / `BEFORE DELETE` immutability triggers identically to `0007`.
   - **Add optional `security_cohort` on `exchange_session_windows` (via additive nullable column or companion cohort-override mapping):**
     - `NULL` (or `'ALL'`) applies identically to all Equity securities (preserving `100%` compatibility with `v1–v6`!).
     - Values such as `'CAS_1_0_FO'`, `'NON_CAS'`, `'NON_COMMODITY_ETF'` allow a single special date (notably `2026-11-08` Muhurat) to carry cohort-specific `normal` windows (`14:20–15:15` vs `14:20–15:30`) while relaxing `_validate_session_windows` overlap check strictly **within each distinct `security_cohort`** (`uq_esw_override_seq` stays valid because `window_seq` increments cleanly across cohort windows).
   - **Add `exchange_security_cohort_memberships` (Effective-Dated Anti-Lookahead Registry):**
     Maps `(version_seq, exchange, symbol, security_cohort, valid_from, valid_to, circular_id, source_sha256)` so resolving historical intraday bars on `2026-09-10` uses **point-in-time CAS membership valid on `2026-09-10`** (never leaking later quarterly F&O inclusions/exclusions backward).
2. **Preserve `compute_calendar_manifest_sha256` Determinism for `v1–v6`:**
   - When computing manifest hashes, include regime/cohort structures **only if non-empty**, and omit `"security_cohort"` from window dicts whenever `security_cohort is None`. This guarantees existing `v1–v6` stored hashes (`bffd5d74...` through `276c4017...`) remain **bit-for-bit identical**.
3. **Backward-Compatible Domain & Consumer Resolution Semantics (`ExchangeCalendarPort`):**
   - Extend `resolve_session` and `is_timestamp_in_session` with optional keyword-only `symbol: str | None = None, security_cohort: str | None = None`.
   - **Daily (`timeframe in {"1d", "1w"}`) & `is_trading_day(...)`:** Unaffected — all CAS and Non-CAS cohorts opened/closed on identical dates. Zero disruption to daily scanners, daily backtests, or daily risk sessions.
   - **Intraday (`timeframe not in {"1d", "1w"}`) on CAS 1.0 dates (`2026-08-03..2026-12-06`):**
     - If `symbol` or `security_cohort` is supplied -> resolve cohort point-in-time and validate against that cohort's exact `normal` close (`15:15` vs `15:30`, and fail closed if an unlisted/unknown cohort symbol lacks membership data when ambiguous).
     - If `symbol` & `security_cohort` are `None`: timestamps in `[09:15, 15:15]` are unambiguously open for all Equity cohorts; timestamps in `(15:15, 15:30]` **MUST fail closed** (raise `SessionWindowUnverifiedError` / cohort-required `CalendarDomainError`) instead of silently assuming `15:30`!
   - **Note on Existing Callers:** Almost every intraday caller already holds the symbol (`validate_series_calendar` reads `bar.symbol`; `ingest_bars`, `ingest_from_provider`, `paper_execution`, `scanner`, and `research` all hold `Instrument.symbol`!), requiring only plumbing `symbol=inst.symbol` cleanly into `is_timestamp_in_session`.

---

## 7. Affected Consumers

Every consumer verified in Section 2 behaves as follows under: (a) current active `v1`, (b) adding BSE `2023–2025` as inactive candidate, and (c) future 2026 / CAS 1.0 resolution:

| Consumer Module & Functions | Current Behavior (`v1` Active) | Impact of BSE 2023–2025 Candidate | Impact of 2026 Partial / CAS 1.0 |
|---|---|---|---|
| **Market Data Ingestion & Validation**<br>[market_data.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/services/market_data.py) (`validate_series_calendar`, `ingest_bars`, `ingest_from_provider`) | NSE/BSE fail closed (`CalendarCoverageError`). `SAMPLE` works via `SyntheticSampleCalendarAdapter`. | Once pinned via `calendar_version_seq`, BSE `2023–2025` CSV/provider ingestion validates holidays, swaps, `Mar 02`/`May 18` gaps, and Muhurats identically to NSE `2023–2025`. | For `2026-08-03..2026-12-06` intraday bars (`!= 1d, 1w`), `validate_series_calendar` calls `is_timestamp_in_session` (`L195`) without passing `bar.symbol`; will need `symbol=bar_list[0].symbol` for CAS 1.0 `15:15–15:30` distinction. |
| **Coverage Summary Dashboard**<br>[market_data.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/services/market_data.py) (`get_data_coverage`, `L671`) | Fails closed with `CalendarCoverageError` whenever **any** non-`SAMPLE` `1d` instrument has stored candles (`L741-764`). Empty real instruments + `SAMPLE` succeeds. | Allows coverage computation on `BSE 2023–2025` candles when explicitly pinned via `calendar_version_seq`. | Any single stored `2026` NSE/BSE `1d` candle fails the whole `/api/v1/market-data/coverage` call if `2026` remains non-complete under active snapshot. |
| **Multi-Stock Research Scanner**<br>[scanner.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/research/scanner.py) (`scan_market_universe`) | `real_only` fails closed (`v1`) unless `include_sample` + `synthetic_sample` is scoped (`L249`). Pins `ResearchRun` provenance. | Pinned scans (`calendar_version_seq`) work across NSE + BSE `2023–2025`. | HTTP `POST /api/v1/research/scanner` omits `calendar_version_seq`, so HTTP scans cannot select inactive candidates while `v1` stays active (`MAJOR-02`). Daily (`1d`) scanner unaffected by CAS 1.0 intraday split. |
| **Research Backtest / Walk-Forward / Compare**<br>[research.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/services/research.py) & [engine.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/research/engine.py) | `_resolve_universe_bars` validates bars once up front; `resolve_research_run_calendar` pins historical runs; `engine.py` uses pre-validated bar dates (`CAGR` uses `calendar_days / 365.25`). | Enables historical dual-exchange NSE + BSE `2023–2025` backtests via Python `calendar_version_seq`. | Same HTTP `calendar_version_seq` omission on `/backtest`, `/walk-forward`, `/compare`; intraday backtests (`< 1d`) on Aug–Dec 2026 will need symbol-level CAS 1.0 window validation. |
| **Daily Risk Engine**<br>[daily_risk.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/services/daily_risk.py) (`ensure_daily_risk_session`, `is_kolkata_trading_day`) | Defaults `exchange=None -> ['NSE']` when non-demo account has no history (`L151`); defaults `as_of=None -> now` (`2026-12-20`); fails closed (`CalendarCoverageError`). | Adding BSE `2023–2025` enables historical BSE date tests (`as_of=2023..2025`) when pinned; does **not** unblock live `2026-12-20` paper sessions because 2026 remains non-complete. | Daily risk uses `is_trading_day` (`date`-level only), so CAS 1.0 `15:15` vs `15:30` does not change daily trading-day booleans. |
| **Paper Execution Lifecycle**<br>[paper_execution.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/services/paper_execution.py) & [paper_workflow.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/services/paper_workflow.py) | `evaluate_entry_risk_for_account`, `submit_paper_order`, `execute_paper_order`, `close_open_position` pin calendar seq on `Order`/`Execution`/`JournalEntry`/`RiskDecision`. Propagates `CalendarDomainError` uncaught (`L620`). | Enables historical BSE `2023–2025` test flows when pinned (`submitted_at`/`fill_time` inside `2023–2025`). Default `as_of=now` (`2026-12-20`) stays fail-closed. | `_validate_trading_session_for_order_or_fill` (`L472`) lacks `symbol` parameter today; intraday orders/fills during `2026-08-03..2026-12-06` should pass `inst.symbol` once CAS 1.0 is implemented. |
| **Indicators & Broker Providers**<br>[indicators.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/strategies/indicators.py) & [providers.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/market_data/providers.py) | `filter_bars_by_session_calendar` & `align_benchmark_date_indices` fail closed cleanly with zero look-ahead. Broker adapters hardcode `to_dt` `15:30` (`L844`, `L1222`). | Works transparently for BSE `2023–2025` daily & Muhurat/DR windows once pinned. | `filter_bars_by_session_calendar` (`L676`) should pass `symbol=bar.symbol` when `tf not in {"1d", "1w"}`; `providers.py` `15:30` end-time misses Muhurat evening bars and includes `15:15–15:30` CAS closing auction timestamps before calendar filtering. |
| **Read-Only Calendar API & Error Handler**<br>[calendar.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/api/routers/calendar.py), [main.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/main.py) | Read-only `GET /status`, `GET /versions`, `GET /versions/{version_seq}`. `_build_exchange_summaries` handles mixed `complete` + `partial` years (`max_verified_year=2025`, `max_partial_year=2026`). | Cleanly displays BSE `2023–2025` `complete` + `2026` `partial` once consolidated into an inactive candidate version! | All calendar domain errors map cleanly (`400`, `404`, `409`, `422`, `503` redacted). |

---

## 8. Backward-Compatibility Analysis

1. **Alembic `0007` Schema & `v1–v6` Immutability:** Zero retroactive changes to `0007`, `v1`, `v2`, `v3`, `v4`, `v5`, or `v6`. Adding BSE `2023–2025` candidates only creates new monotonic versions (`version_seq >= 7`) linking/reusing `NSE` or `BSE` rows cleanly via `calendar_version_overrides`.
2. **Existing Manifests & Hashes:** Keeping canonical serialization in `compute_calendar_manifest_sha256` unchanged when cohort metadata is `None` preserves `v1–v6` stored `manifest_sha256` values and keeps `nse_2023_candidate_manifest.json`, `nse_2024_candidate_manifest.json`, and `nse_2025_candidate_manifest.json` `100%` valid under schema `"1.0"`.
3. **`SAMPLE` Synthetic Workflows:** Isolated in `SyntheticSampleCalendarAdapter`; continues working with zero real-registry dependencies (`load_sample_bars`, `run_paper_trading_workflow` on sample fixtures).
4. **Public Python Interfaces:** All consumer functions keep optional `calendar_version_seq: int | None = None, calendar_port: ExchangeCalendarPort | None = None`. Adding optional keyword `symbol: str | None = None` / `security_cohort: str | None = None` to `ExchangeCalendarPort` preserves existing call sites while tightening CAS 1.0 intraday accuracy.

---

## 9. Fail-Closed Safety Assessment

- **Active Registry Protection (`v1`):** Active pointer (`version_seq = 1`) keeps `NSE` unverified (`2024–2026`) and `BSE` partial (`2023–2026`), failing closed across all live runtime consumers (`422 CalendarCoverageError`).
- **Consolidated `v6` Protection:** `v6` remains inactive (`_assert_version_activatable` raises `CalendarCoverageError` because of `BSE:2023..2026:partial` and `NSE:2026:unverified`).
- **Unverified Future Horizon (`2026-12-21..2026-12-31` and `2027+`):** All `2027+` queries fail closed (`UnverifiedCalendarHorizonError` / `CalendarCoverageError`). Future dates MUST NOT use weekday fallback.
- **No Auto-Activation Route:** Zero write/activate endpoints exist on `/api/v1/calendar/*` (`test_calendar_api.py` enforces OpenAPI `GET`-only invariant).
- **Live Trading Guard:** `live_order_routing_enabled()` returns `False`.

---

## 10. Classified Findings (`BLOCKER` / `MAJOR` / `MINOR` / `INFORMATIONAL`)

| Severity | ID | Scope | Verified Evidence & Root Cause | Required Disposition |
|---|---|---|---|---|
| **BLOCKER** | **`BLK-01`** | **2026 Whole-Year Certification Before `2027-01-01`** | `2026-12-21..2026-12-31` (`11` days) have not elapsed (`2026-12-20`). `evaluate_official_calendar_bundle` (`L1000`) & `load_candidate_manifest_bundle` (`L1868-1877`) forbid `COMPLETE` when `coverage_end_date != Dec 31`; `_assert_version_activatable` blocks partial promotion. | **Do NOT mark 2026 `COMPLETE` before `2027-01-01`.** Either re-verify year-end after `2026-12-31`, or build an explicit sub-annual horizon-gated mode. |
| **BLOCKER** | **`BLK-02`** | **CAS 1.0 Cohort Split Representation** | `2026-08-03..2026-12-06` (`~208` F&O stocks `15:15` close vs Non-CAS `15:30` close, incl. `2026-11-08` Muhurat). Violates `uq_cvo_ver_exch_date` + lacks column on `exchange_session_windows` + rejected by `_validate_session_windows` overlap check (`calendar.py:L317-326`). | Required **before certifying 2026 intraday coverage**: additive migration `0008` for regimes, cohort windows, & point-in-time cohort memberships. |
| **BLOCKER** | **`BLK-03`** | **Mixed Complete + Partial Snapshot Activation & Partial-Year Queries** | `_assert_version_activatable` (`L988-1007`) rejects activating any snapshot containing `NSE 2026=unverified` or `BSE 2026=partial`; `resolve_session_with_metadata` (`L841`) rejects ALL non-`UNVERIFIED_WINDOW` queries in `PARTIAL` years even inside `[start, end]`. | Resolve policy before any global activation step (`NSE+BSE 2026` completion or formally approved scoped activation policy). *(Zero blockers for inactive BSE `2023–2025` ingestion!)* |
| **MAJOR** | **`MAJ-01`** | **Domain vs Ingestion Divergence on Sub-Annual End Dates** | `calendar.py:L854-868` & `test_calendar_domain.py:L480-529` support `end_date < Dec 31` (`2026-12-25`) raising `UnverifiedCalendarHorizonError`, while `calendar_ingestion.py:L1000` rejects any `eff_end < Dec 31` for `COMPLETE`. | Align ingestion/domain contract if sub-annual verified horizons are ever desired. |
| **MAJOR** | **`MAJ-02`** | **HTTP Research Routes Do Not Accept `calendar_version_seq`** | [schemas.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/api/schemas.py) (`MultiStockScanRequest`, `ResearchBacktestRequest`, `WalkForwardRequest`, `StrategyComparisonRequest`) & [research.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/api/routers/research.py) omit `calendar_version_seq`, forcing HTTP callers onto active `v1`. | Add optional `calendar_version_seq: int | None` (default `None` -> active) when UI/API needs pinned candidate research (`2023–2025`). |
| **MAJOR** | **`MAJ-03`** | **Raw Primary Artifacts Live Outside Git Repo** | All `68` BSE notices & `28` NSE files exist hash-verified in `scratch/`; repo JSON manifests hold checksums without raw bytes unless `raw_artifacts_by_*` is passed to `load_candidate_manifest_bundle`. | Keep passing `raw_artifacts_by_circular_id`/`sha256` in ingestion/verification scripts (or establish sanctioned immutable archive path). |
| **MINOR** | **`MIN-01`** | **`UNVERIFIED_WINDOW` Bypasses `year_cov` Check When `require_verified_windows=False`** | `calendar.py:L795-816` returns early on `UNVERIFIED_WINDOW` before checking `year_cov.coverage_status`; safe in all strict consumers (`require_verified_windows=True`) but inconsistent on direct non-strict `resolve_session`. | Check or annotate `year_cov.coverage_status` even on `UNVERIFIED_WINDOW` early return. |
| **MINOR** | **`MIN-02`** | **Hardcoded `15:30` End-of-Day Strings in Broker Fetchers** | `KiteConnectProvider` (`providers.py:L844`) and `AngelOneSmartAPIProvider` (`providers.py:L1222`) hardcode `15:30` `to_dt`, missing evening Muhurats (`18:00–19:15`) and fetching `15:15–15:30` CAS closing auction bars before validation. | Query `ExchangeCalendarPort` windows (or `19:30`/`16:00` fetch bounds filtered downstream) in future provider enhancements. |
| **MINOR** | **`MIN-03`** | **BSE 2023–2025 Authoring Edge Cases** | `20240417-2` (`Apr 17`) & `20240613-6` (`Jun 17`) are Commodity/EGR-only evenings on Equity holidays; `20231228-43` & `20240424-5` must be `superseded` (`records=[]`); `weekend_closed` stays in `weekend_holidays`; open weekday/DR records need non-empty `NORMAL` windows. | Enforce exact authoring checklist + independent parity & source-to-manifest tests during Step 4K. |
| **MINOR** | **`MIN-04`** | **Static `09:15–15:30` Weekday Baseline Ignores 2026 Regimes** | `calendar.py:L932-940` synthesizes one `09:15–15:30` `normal` window for every unoverridden weekday (omitting 2026 Pre-Open `09:00–09:10*` and `15:50–16:00` Post-Close shifts). | Address alongside `BLK-02` via `exchange_session_regimes` before 2026 publication. |
| **INFO** | **`INF-01`** | **Canonical Hash Stability Constraint** | `v1–v6` `manifest_sha256` hashes depend on exact JSON keys in `compute_calendar_manifest_sha256` (`calendar_registry.py:L140-290`). | Preserve identical canonical serialization whenever cohort/regime fields are absent/`None`. |
| **INFO** | **`INF-02`** | **BSE vs NSE 2023–2025 Daily Schedule Parity** | Cross-exchange audit confirms `100%` daily open/closed & special-session alignment (`246`/`249`/`249` open days for `2023`/`2024`/`2025`), with clean exchange-specific DR dates. | Use cross-exchange daily parity as an independent invariant test in BSE candidate verification. |
| **INFO** | **`INF-03`** | **Verified Healthy Baseline** | `test_calendar_domain.py` (`10 passed in 2.69s`) and all 3 NSE candidate manifests passed `load_candidate_manifest_bundle` during Step 4J. | Baseline healthy for subsequent planned step. |

---

## 11. Recommended Next Implementation Phase (`Step 4K`)

1. **Recommended Immediate Safe Track — `Step 4K-A`: BSE `2023–2025` Candidate Manifests + Dual-Exchange Consolidated Inactive Candidate (`Zero Schema Changes Needed`):**
   - Author & independently verify `bse_2023_candidate_manifest.json`, `bse_2024_candidate_manifest.json`, and `bse_2025_candidate_manifest.json` using the hashed Step 4I HTML notices (explicitly avoiding multi-segment `Apr 17`/`Jun 17` traps and preserving `20231228-43`/`20240424-5` supersessions).
   - Ingest BSE `2023`, `2024`, `2025` as inactive candidate versions (`v7`, `v8`, `v9`), then layer onto `v6` (`replace_base_exchange_years=True`, `activate=False`) to produce an inactive consolidated `NSE+BSE 2023–2025 COMPLETE` candidate (`v10`, preserving `v1` active & `2026` non-complete fail-closed).
2. **Deferred Separate Track — `Step 4K-B` / Post-`2026-12-31`: `2026` Verification & CAS 1.0 Schema Extension (`Migration 0008`):**
   - Implement `BLK-02` (`exchange_session_regimes`, cohort-scoped `exchange_session_windows`, point-in-time `exchange_security_cohort_memberships`), `symbol` propagation in intraday consumers, and post-`2026-12-31` primary sweep for `2026-12-21..2026-12-31` before considering global registry activation.

---

## 12. Read-Only Stop-Condition Proof

Step 4J stops strictly prior to Step 4K with **zero mutations** outside creating [PHASE_4G2_STEP_4J_REPORT.md](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_STEP_4J_REPORT.md). Exact post-report verification checks (Git HEAD/branch/status, active `v1`, inactive `v6`, DB `integrity_check` / `foreign_key_check`, `lqdemo_daily.csv` SHA-256, and `live_order_routing_enabled() == False`) are executed after writing this report and recorded in the Step 4J execution summary.
