# PHASE 4G-2 — AUD-MAJ-03 FINAL INDEPENDENT RE-AUDIT AFTER MINOR REMEDIATION

**Project:** LegendQuant AI  
**Repository:** `C:\Users\Lenovo\legendquant-ai`  
**Branch:** `master`  
**Baseline HEAD:** `1be69cb2cfe2f27311a18389514757b1bb90aa92`  
**Audit Mode:** Strictly Read-Only Independent Verification (zero code, test, DB, CSV, migration, or Git mutations)  
**Prior Audit:** [PHASE_4G2_AUD_MAJ_03_INDEPENDENT_REAUDIT.md](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_AUD_MAJ_03_INDEPENDENT_REAUDIT.md) (SHA-256 `861EE0CC94811BB0F0C13AD32B73EE10FBFCF660923FA77F065B17BBC2C76709`)  
**Remediation Report Verified:** [PHASE_4G2_AUD_MAJ_03_MINOR_REMEDIATION_REPORT.md](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_AUD_MAJ_03_MINOR_REMEDIATION_REPORT.md) (SHA-256 `9CFB73F5A4777987D2E68D989B0727DA543019DA4AB457C6DAA7E96E5D450096`)

---

## 1. Executive Verdict

**Final Verdict:** **`PASS WITH NON-BLOCKING FINDINGS`**

Both minor defects from the prior audit are verified **FIXED — PASS** with zero regressions across all 223 backend tests and all frontend checks (`tsc`, `16` Vitest tests, Vite build):
- **`DEF-MAJ03-01` (CLOSED — PASS):** `IngestionLogResponse`, `RiskDecisionResponse`, and `JournalEntryResponse` no longer expose `is_active_calendar` in OpenAPI schemas or live HTTP JSON responses, while all 8 intended calendar-aware research/market-data response models preserve it accurately.
- **`DEF-MAJ03-02` (CLOSED — PASS):** `scan_market_universe` ([backend/app/research/scanner.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/research/scanner.py)) tracks actual evaluated data (`real_evaluated` vs `sample_evaluated`) separately from upfront binding validation (`mark_evaluated=False`), ensuring empty DBs, `SAMPLE`-only DBs (`provenance_mode="all"`, `include_sample=True`, `calendar_version_seq=2`), zero-candle real instruments alongside `SAMPLE`, and fully filtered universes never invent real registry calendar provenance or candidate warnings. Unknown sequences still return `404`, pure `SAMPLE` real pins return `400`, and incomplete real evaluations fail closed `422`.

One **newly observed non-blocking sibling defect (`NEW-MAJ03-01`, `MINOR`)** was identified during Section 3 adversarial inspection outside [scanner.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/research/scanner.py): `_resolve_universe_bars` in [backend/app/services/research.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/services/research.py#L107-L240) still determines `active_cal` from `all_candidate_exchs` before skipping zero-candle instruments, causing `backtest`/`walk-forward`/`compare` (`include_sample=True`) to label a `LQDEMO@SAMPLE`-only bar result as `verified_registry` if a zero-candle real NSE/BSE instrument also exists in the DB or selected IDs. Left untouched per strictly read-only audit rules.

---

## 2. Independent Verification Methodology

All verification steps ran independently without reusing prior remediation test outputs:
1. **Direct Source & Schema Audit:** Inspected [backend/app/api/schemas.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/api/schemas.py) (`L180-275`, `L465-500`, `L660-700`, plus full `is_active_calendar` scan across all models) and [backend/app/research/scanner.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/research/scanner.py) (`L190-420`, `L680-734`), plus [backend/app/services/research.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/services/research.py) (`L107-240`) for sibling paths.
2. **Independent Disposable-DB Adversarial Probes:** Executed standalone Alembic (`0007`) SQLite probes testing OpenAPI schemas + live HTTP endpoints for `DEF-MAJ03-01`, scenarios A–G for `DEF-MAJ03-02`, and adversarial benchmark/filter/zero-candle edge cases (then removed the temporary scratch scripts cleanly).
3. **Independent Full Regression Execution:** Re-ran focused `AUD-MAJ-03` tests, the complete 223-item backend `pytest` suite, frontend TypeScript compiler check, Vitest suite, and Vite production build after all code/test state settled.
4. **Safety & Integrity Checks:** Verified read-only production DB revision/active state, protected file checksums, live-trading flag, migration inventory, and pre-/post-audit Git status counts.

---

## 3. Defect Verdicts

### 3.1 `DEF-MAJ03-01` — Unrelated Response Schemas (**`CLOSED — PASS`**)

Verified via direct inspection of [schemas.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/api/schemas.py), `/openapi.json` introspection, and live authenticated HTTP responses on an active-`v2` test DB:

| Schema / Endpoint | OpenAPI `"is_active_calendar" in properties` | Live HTTP Response Check (`status` & key presence) | Verdict |
|---|---|---|---|
| `IngestionLogResponse` (`GET /api/v1/market-data/ingestion-logs`) | **`False`** | `200 OK`; `calendar_mode="verified_registry"`, `"is_active_calendar" in item == False` | **PASS** |
| `RiskDecisionResponse` (`POST /api/v1/risk/evaluate`, `GET /api/v1/risk/decisions`) | **`False`** | `200 OK` (both); `"is_active_calendar" in decision == False` | **PASS** |
| `JournalEntryResponse` (`GET /api/v1/journal?account_id=...`) | **`False`** | `200 OK`; `"is_active_calendar" in entry == False` | **PASS** |
| Intended schemas (`InstrumentCoverageResponse`, `InstrumentScanResponse`, `MultiStockScanSummaryResponse`, `ResearchBacktestResponse`, `WalkForwardResponse`, `StrategyComparisonResponse`, `ResearchRunSummaryResponse`, `ResearchRunDetailResponse`) | **`True`** (all `8`) | Live `/market-data/coverage` and `/market-data/scan` `200 OK` confirm `"is_active_calendar" in item == True`; `/research/*` confirmed via regression tests | **PASS** |

Exact OpenAPI schema set exposing `is_active_calendar` (`8` models):
`InstrumentCoverageResponse`, `InstrumentScanResponse`, `MultiStockScanSummaryResponse`, `ResearchBacktestResponse`, `ResearchRunDetailResponse`, `ResearchRunSummaryResponse`, `StrategyComparisonResponse`, `WalkForwardResponse`.

### 3.2 `DEF-MAJ03-02` — `SAMPLE`-Only Scanner Provenance (**`CLOSED — PASS`**)

Verified via source inspection of `scan_market_universe` ([scanner.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/research/scanner.py#L229-L355) & `#L704-L734`) and disposable-DB HTTP probes across Scenarios A–G and adversarial filter/benchmark variants.

---

## 4. Exact Adversarial Scenarios & Observed Results

| Scenario / Probe | Setup & Exact Call (`POST /api/v1/research/scanner` unless noted) | Expected Behavior | Observed Result | Verdict |
|---|---|---|---|---|
| **A1. Empty DB Unknown `999999`** | Empty DB (`v1` active, `v2` inactive): `{"exchanges":["NSE"],"calendar_version_seq":999999}` | `404 calendar_version_not_found` | `status=404`, `error_code="calendar_version_not_found"` | **PASS** |
| **A2. Empty DB Valid `v2` (`NSE` / `all`)** | Empty DB: `{"exchanges":["NSE"],"calendar_version_seq":2}` and `{"provenance_mode":"all","include_sample":true,"calendar_version_seq":2}` | `200`, `matched=0`, `legacy_pre_0007`, `None`/`None`/`None`, `warnings=[]` | Both: `matched_instruments=0`, `calendar_mode="legacy_pre_0007"`, `seq=None`, `tag=None`, `is_active_calendar=None`, `warnings=[]` | **PASS** |
| **B1. `SAMPLE`-only DB + `all` + `v2`** | Only `LQDEMO@SAMPLE`: `{"provenance_mode":"all","include_sample":true,"calendar_version_seq":2,"save_history":true}` | `200`, `synthetic_sample`, `seq=None`, `tag=None`, `is_active=None`, no candidate warning | `200`, `scanned=1`, `matched=1`, `calendar_mode="synthetic_sample"`, `seq=None`, `tag=None`, `is_active_calendar=None`, `warnings=[]` | **PASS** |
| **B2. `SAMPLE`-only DB + `all` + `999999` / `1` / `3`** | Same DB: seq `999999` (unknown), `1` (unverified), `3` (partial) | `999999` -> `404`; `1` & `3` evaluate only `LQDEMO@SAMPLE` -> `200 synthetic_sample` | `999999` -> `404 calendar_version_not_found`; `1` & `3` -> `200 synthetic_sample` (`seq=None`, `is_active=None`) | **PASS** |
| **B3. `SAMPLE`-only Filtered Out (`0` eval)** | Only `LQDEMO`: `{"provenance_mode":"all","include_sample":true,"sectors":["NONEXISTENT"],"calendar_version_seq":2}` | `0` bars evaluated -> `legacy_pre_0007` | `scanned=0`, `matched=0`, `calendar_mode="legacy_pre_0007"`, `seq=None`, `is_active=None` | **PASS** |
| **C. Pure `SAMPLE` Pin Rejection** | `provenance_mode="synthetic_sample"`, `exchanges=["SAMPLE"]` (`include_sample=True` & `False`) + `calendar_version_seq=2` | `400 synthetic_calendar_isolation_violation` | All 3 returned `400`, `error_code="synthetic_calendar_isolation_violation"` | **PASS** |
| **D. Mixed `REAL` + `SAMPLE`** | `RELIANCE@NSE`+`NIFTY50`+`NOMCAP`+`LQDEMO` (`bench=NIFTY50`) with `v2` vs partial `v3`; plus `GET /market-data/coverage?calendar_version_seq=2` | Scanner `v2` -> `200 verified_registry` (`seq=2`, `is_active=False`, warning); `v3` -> `422`; coverage isolates `LQDEMO` as `synthetic_sample` | `v2` scanner `200` (`["LQDEMO","NIFTY50","NOMCAP","RELIANCE"]`, `verified_registry`, `seq=2`, `is_active=False`, candidate warning); `v3` -> `422 calendar_coverage_incomplete`; coverage: NSE rows `verified_registry`/`v2`/`False`, `ZERONSE`/`ZEROBENCH` `legacy_pre_0007`/`None`, `LQDEMO` `synthetic_sample`/`None`/`None`/`None` | **PASS** |
| **E1. `REAL`-only Normal & Incomplete** | `provenance_mode="real_only"` with `v2`, partial `v3`, omitted (`v1`) | `v2` -> `200 verified_registry seq=2 is_active=False`; `v3` & `v1` -> `422` | `v2` -> `200` (`matched=3`, `verified_registry`, `seq=2`, `is_active=False`); `v3` -> `422`; `v1` -> `422` | **PASS** |
| **E2. Adversarial Filter & Benchmark Paths (`scanner.py`)** | (a) `sectors=["Chemicals"]` (`0` real insts match sector, no bench) + `v2`; (b) `sectors=["Chemicals"]` + real `bench=NIFTY50` + `v2`; (c) `min_price="999999"` + `v2`; (d) `provenance_mode="synthetic_sample", include_sample=True, bench=NIFTY50` (omitted seq on `v1`) | (a) `0` bars -> `legacy_pre_0007`; (b) bench bars validated -> `verified_registry seq=2` + warning; (c) 3 stocks calendar-validated -> `verified_registry seq=2`; (d) real bench validated against `v1` -> `422` | (a) `scanned=0, matched=0, legacy_pre_0007, seq=None`; (b) `scanned=0, matched=0, verified_registry, seq=2, has_warn=True`; (c) `scanned=3, matched=0, verified_registry, seq=2`; (d) `422 calendar_coverage_incomplete` | **PASS** |
| **F. Zero-Candle Real Instruments (`scanner.py`)** | `ZERONSE` & `ZEROBENCH` (`0` candles each) + `LQDEMO`: `all`+`v2`, `real_only`+`v2`, `all`+`bench=ZEROBENCH`+`v2` | Real `0`-candle insts do NOT trigger `real_evaluated`; `all` -> `synthetic_sample` (`warnings=[]`), `real_only` -> `legacy_pre_0007` | All 3 clean: `all` -> `matched=1, synthetic_sample, None, None, None, warnings=[]`; `real_only` -> `matched=0, excluded_empty=2, legacy_pre_0007, seq=None`; `zero_bench+sample` -> `matched=1, synthetic_sample, seq=None` | **PASS** |
| **F-Sib. Sibling Probe (`research.py`)** | DB with `ZERONSE@NSE` (`0` candles) + `LQDEMO@SAMPLE`: `POST /research/backtest` (`include_sample=True` with `instrument_ids=[zero_id, sample_id]` + `v2`; and omitted `instrument_ids` under active `v1`) | Check whether `services/research.py` stamps real calendar without evaluating real bars | Returned `200`, `symbols=["LQDEMO@SAMPLE"]` yet `calendar_mode="verified_registry"` (`seq=2` / `seq=1`) -> logged as **`NEW-MAJ03-01` (Minor)** in Section 7 | **FINDING (Minor)** |
| **G. Research History (`GET /runs`, `/runs/{id}`)** | Persist Scenario B (`sample`) & Scenario D (`mixed v2`) runs, inspect DB columns, promote `v2` active, re-check summary & detail | `b_sample` stays `synthetic_sample`/`None` before & after promotion; `d_mixed` flips `False -> True` dynamically | DB rows: `b=("synthetic_sample", None, None)`, `d=("verified_registry", 2, tag)`; `v1` active: `b=None`, `d=False`; `v2` active: `b_summary=None`, `b_detail=None`, `b_mode="synthetic_sample"`, `d_summary=True`, `d_detail=True` | **PASS** |

---

## 5. Independent Regression Test & Build Results

All checks were freshly executed during this final audit (exit code `0` on every run):

| Check | Exact Command | Observed Output Summary | Warnings | Exit |
|---|---|---|---|---|
| Focused `AUD-MAJ-03` Suite | `.\.venv\Scripts\python.exe -m pytest backend\tests\test_aud_maj03_http_pinning.py -v` | **`6 passed, 0 failed, 0 skipped`** in `18.76s` | `1` (`StarletteDeprecationWarning`) | `0` |
| **Complete Backend Suite** | `.\.venv\Scripts\python.exe -m pytest` | **`223 passed, 0 failed, 0 skipped`** in `136.84s` (`0:02:16`) | `1` (`StarletteDeprecationWarning`) | `0` |
| Frontend TypeScript | `.\node_modules\.bin\tsc.cmd --noEmit` (in `frontend/`) | Passed (`0` errors) | `0` | `0` |
| Frontend Vitest | `npm.cmd test` (`vitest run`, in `frontend/`) | **`2` files, `16 passed, 0 failed, 0 skipped`** in `8.53s` | `0` | `0` |
| Frontend Production Build | `npm.cmd run build` (`tsc -b && vite build`, in `frontend/`) | Built `47` modules (`dist/index.html` `1.31 kB`, CSS `10.19 kB`, JS `358.60 kB`) in `1.66s` | `0` | `0` |

---

## 6. Safety, Protected Checksums & Git Integrity

- **Trading & Calendar Safety:**
  - `live_order_routing_enabled()` verified **`False`**.
  - Production database read-only URI inspection confirmed `alembic_version = "0007_phase4g2_calendar_registry"`, `calendar_registry_state.active_version_seq = 1`, and active `calendar_registry_versions = (1, "cal-v1-initial-unverified-seed")` (unmodified).
  - Alembic migration scripts unchanged (`0001`–`0007`, zero new migrations); zero synthetic fallback for REAL data.
  - Temporary scratch scripts cleanly deleted (`SCRATCH_EXISTS=False`).
- **Protected Checksum Comparison (`SHA-256`):**
  - [data/legendquant.db](file:///C:/Users/Lenovo/legendquant-ai/data/legendquant.db): `84F4C1DB08DF44FC1F03B9BB59EFDCFD344C4814BCE5179C015560739985E432` (**Unchanged** vs Scope Review, Remediation Report, Minor Remediation Report).
  - [data/sample/lqdemo_daily.csv](file:///C:/Users/Lenovo/legendquant-ai/data/sample/lqdemo_daily.csv): `F99F2CC0379740A42178CFA56464AD95D6F900AF83D5091A93831BFA63C53F09` (**Unchanged**).
  - [PHASE_4G2_AUD_MAJ_03_INDEPENDENT_REAUDIT.md](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_AUD_MAJ_03_INDEPENDENT_REAUDIT.md): `861EE0CC94811BB0F0C13AD32B73EE10FBFCF660923FA77F065B17BBC2C76709` (**Unchanged**).
  - [PHASE_4G2_AUD_MAJ_03_MINOR_REMEDIATION_REPORT.md](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_AUD_MAJ_03_MINOR_REMEDIATION_REPORT.md): `9CFB73F5A4777987D2E68D989B0727DA543019DA4AB457C6DAA7E96E5D450096` (**Unchanged**).
- **Git Inventory Comparison:**
  - **Pre-Audit State (`task-7473`):** Branch `master`, HEAD `1be69cb2cfe2f27311a18389514757b1bb90aa92`, `TOTAL = 94`, `MOD = 38`, `UNT = 56`, `IGN_TOP = 27`, `IGN_ALL = 14,309`.
  - **Post-Audit State:** Branch `master`, HEAD `1be69cb2cfe2f27311a18389514757b1bb90aa92`, `TOTAL = 95`, `MOD = 38` (unchanged), `UNT = 57` (`+1` solely adding this single final re-audit Markdown report), `IGN_TOP = 27`, `IGN_ALL = 14,309`; zero commits/pushes/tags/resets/stashes, all pre-existing dirty/untracked files preserved.

---

## 7. Newly Discovered Defect (Not Modified Per Audit Rules)

| ID | Severity | Location | Exact Evidence & Trigger | Disposition / Impact |
|---|---|---|---|---|
| **`NEW-MAJ03-01`** | **MINOR** | [backend/app/services/research.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/services/research.py#L107-L240) (`_resolve_universe_bars`) | While `scanner.py` (`DEF-MAJ03-02`) cleanly tracks evaluated bars, `_resolve_universe_bars` computes `has_real = bool(all_candidate_exchs & INDIAN_EQUITY_EXCHANGES)` BEFORE skipping zero-candle instruments (`if not resolved.bars: continue` at `L146`), and selects `active_cal = pinned_real or sample_binding` at `L213`. Verified on disposable DBs (`ZERONSE@NSE` with `0` candles + `LQDEMO@SAMPLE` with `26` candles): both `POST /api/v1/research/backtest` (`[zero_id, sample_id], v2`) and `POST /api/v1/research/{backtest,compare}` (`include_sample=True` with omitted IDs on active `v1`) evaluated only `symbols=["LQDEMO@SAMPLE"]` yet returned `calendar_mode="verified_registry"` (`seq=2` / `seq=1`, `is_active_calendar=False` / `True`). | **Non-blocking:** Outside `DEF-MAJ03-02`'s file scope (`scanner.py`); only triggers when zero-candle real instruments exist alongside `SAMPLE` with `include_sample=True`. Does NOT bypass calendar validation for any existing real bars (none exist), and `SAMPLE` bars still validate via `SyntheticSampleCalendarAdapter`. Future optional cleanup: determine final `active_cal` from instruments/benchmark that actually contributed bars (`real_evaluated` / `sample_evaluated`) just as `scanner.py` now does. |

---

## 8. Final Verdict

**`PASS WITH NON-BLOCKING FINDINGS`**
