# PHASE 4G-2 — AUD-MAJ-03 NEW DEFECT INDEPENDENT RE-AUDIT (`NEW-MAJ03-01`)

**Project:** LegendQuant AI  
**Repository:** `C:\Users\Lenovo\legendquant-ai`  
**Branch:** `master`  
**Baseline HEAD:** `1be69cb2cfe2f27311a18389514757b1bb90aa92`  
**Audit Mode:** Targeted, Strictly Read-Only Independent Verification (zero code, test, DB, CSV, migration, or Git mutations)  
**Target Defect:** `NEW-MAJ03-01` (Minor) from [PHASE_4G2_AUD_MAJ_03_FINAL_INDEPENDENT_REAUDIT.md](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_AUD_MAJ_03_FINAL_INDEPENDENT_REAUDIT.md) (SHA-256 `245AE5533E53EACE1F57A96A6FC51DA9D3E2D8E98E9423E67DEC03B1B4357C44`)  
**Remediation Report Reviewed:** [PHASE_4G2_AUD_MAJ_03_NEW_DEFECT_REMEDIATION_REPORT.md](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_AUD_MAJ_03_NEW_DEFECT_REMEDIATION_REPORT.md) (SHA-256 `C5F68AE43B9792485FD4237F038BD7DDDE5DDF4F64DFC3B9B277915E7B883392`)

---

## Verdict: **PASS**

- **`NEW-MAJ03-01`:** **`CLOSED — PASS`**
- **Milestone Recommendation:** **Recommend closure of `AUD-MAJ-03`.** Previously closed components (`AUD-MAJ-01`, `AUD-MAJ-02`, `DEF-MAJ03-01`, `DEF-MAJ03-02`, frontend, OpenAPI schemas, migrations, and standalone calendar registry infrastructure) showed zero evidence of regression and were not unnecessarily reopened.

---

## 1. Source Inspection Findings

Inspected [`backend/app/services/research.py`](file:///C:/Users/Lenovo/legendquant-ai/backend/app/services/research.py) (`_resolve_universe_bars` [`L76-L271`](file:///C:/Users/Lenovo/legendquant-ai/backend/app/services/research.py#L76-L271) and callers `execute_and_persist_backtest` [`L357`](file:///C:/Users/Lenovo/legendquant-ai/backend/app/services/research.py#L357), `execute_and_persist_walk_forward` [`L453`](file:///C:/Users/Lenovo/legendquant-ai/backend/app/services/research.py#L453), and `execute_and_persist_comparison` [`L547`](file:///C:/Users/Lenovo/legendquant-ai/backend/app/services/research.py#L547)), [`backend/tests/test_aud_maj03_http_pinning.py`](file:///C:/Users/Lenovo/legendquant-ai/backend/tests/test_aud_maj03_http_pinning.py#L1049-L1402), and causal evaluation slicing in [`backend/app/research/engine.py`](file:///C:/Users/Lenovo/legendquant-ai/backend/app/research/engine.py):

1. **Upfront Validation Preserved Without Eager Provenance Poisoning:** Unknown `calendar_version_seq` still fails immediately via `validate_requested_calendar_version_seq(session, calendar_version_seq)` (`404 calendar_version_not_found`), and pure-`SAMPLE` scopes (`all_candidate_exchs == {"SAMPLE"}`) with an explicit `calendar_version_seq` still fail closed via `resolve_exchange_calendar(..., exchange="SAMPLE", calendar_version_seq=...)` (`400 synthetic_calendar_isolation_violation`).
2. **Evaluated-Bar-Driven Calendar Binding (`_binding_for`):** Inside `target_insts` (`L170-L176`) and `bench_inst` (`L206-L210`), `resolve_candles_as_bars(...)` runs first. Zero-candle candidate instruments are skipped (`if not resolved.bars: continue`) and empty benchmarks raise `ValueError` before `_binding_for(...)` is invoked. `real_evaluated` and `sample_evaluated` are set solely when actual non-empty NSE/BSE or `SAMPLE` bars are validated.
3. **Final Provenance Selection (`L236-L253`):** `real_evaluated` emits `verified_registry` metadata from `pinned_real`; otherwise `sample_evaluated` emits `cal_seq=None`, `cal_tag=None`, `cal_mode="synthetic_sample"`, causing `resolve_calendar_active_metadata(...)` to return `is_active_calendar=None` with no candidate-calendar warning.

---

## 2. Disposable-DB Reproduction Results

Reproduced independently inside an ephemeral `0007_phase4g2_calendar_registry`-upgraded SQLite DB containing `LQDEMO@SAMPLE` (`26` daily bars), `SMPLWF@SAMPLE` (`70` daily weekday bars), `ZERONSE@NSE` (`0` candles), and `ZEROBENCH@NSE` (`0` candles), testing both unpinned active `v1` (where NSE is unverified) and inactive verified candidate `v2` (`reaudit-cand-v2`):

| Path & Selection (`include_sample=True`) | HTTP Status | `symbols` Returned | `calendar_mode` / `seq` / `tag` / `is_active_calendar` | Candidate Warning |
|---|---|---|---|---|
| `POST /api/v1/research/backtest` (omitted `instrument_ids` & `[ZERONSE, LQDEMO]`, unpinned `v1` & `v2`) | `200` | `["LQDEMO@SAMPLE", "SMPLWF@SAMPLE"]` / `["LQDEMO@SAMPLE"]` | `"synthetic_sample"` / `null` / `null` / `null` | None |
| `POST /api/v1/research/compare` (omitted `instrument_ids` & `[ZERONSE, LQDEMO]`, unpinned `v1` & `v2`) | `200` | `["LQDEMO@SAMPLE", "SMPLWF@SAMPLE"]` / `["LQDEMO@SAMPLE"]` | `"synthetic_sample"` / `null` / `null` / `null` | None |
| `POST /api/v1/research/walk-forward` (`[ZERONSE, SMPLWF]`, `n_splits=2`, unpinned `v1` & `v2`) | `200` | `["SMPLWF@SAMPLE"]` | `"synthetic_sample"` / `null` / `null` / `null` | None |

---

## 3. Targeted Adversarial Test Results (Cases 1–10)

All 10 essential adversarial cases ran against isolated disposable databases via FastAPI `TestClient` (`exit code 0`):

| Case | Scenario Verified | Observed Behavior | Result |
|---|---|---|---|
| **1** | Zero-candle REAL (`ZERONSE@NSE`) + evaluated `SAMPLE` (`LQDEMO`/`SMPLWF`); plus `[ZERONSE]` only | Mixed zero-candle REAL + `SAMPLE` returns `200 synthetic_sample` with `seq`/`tag`/`is_active` all `null` and zero candidate warnings across all 3 endpoints; `[ZERONSE]` alone raises `400 No '1d' candles` | **PASS** |
| **2** | Zero-candle REAL benchmark (`ZEROBENCH@NSE`) + evaluated `SAMPLE` | Raises `400` (`no '1d' candles`) across `/backtest`, `/compare`, and `/walk-forward` without claiming calendar provenance or persisting a `ResearchRun` | **PASS** |
| **3** | Populated REAL benchmark (`NIFTY50@NSE`, 2024 bars) + evaluated `SAMPLE` (`SMPLWF`) | Unpinned `v1` and partial `v3` fail closed `422 calendar_coverage_incomplete`; verified `v2` returns `200 verified_registry` (`seq=2`, `is_active=False`, candidate warning) | **PASS** |
| **4** | Genuinely evaluated mixed REAL + `SAMPLE` (`[ZERONSE, RELIANCE, SMPLWF]`, `v2`) | Across all 3 endpoints returns `200`, `symbols=["RELIANCE@NSE", "SMPLWF@SAMPLE"]`, `verified_registry`, `seq=2`, `is_active_calendar=False`, candidate warning | **PASS** |
| **5** | REAL-only evaluation (`[RELIANCE]`, `v2`) | Returns `200`, `symbols=["RELIANCE@NSE"]`, `verified_registry`, `seq=2`, `is_active_calendar=False` | **PASS** |
| **6** | Unknown calendar sequence (`calendar_version_seq=999999`) | Retains upfront `404 calendar_version_not_found` across `/backtest`, `/compare`, and `/walk-forward` | **PASS** |
| **7** | Explicit `SAMPLE`-only calendar pin (`[LQDEMO]` and `[LQDEMO]` + `bench=SMPLWF` with `v2`) | Retains `400 synthetic_calendar_isolation_violation` across `/backtest`, `/compare`, and `/walk-forward` | **PASS** |
| **8** | Incomplete REAL calendar coverage (unpinned active `v1`, partial `v3`) | Both populated REAL equity (`RELIANCE`) and populated REAL benchmark (`NIFTY50` + `SAMPLE`) fail closed `422 calendar_coverage_incomplete` | **PASS** |
| **9** | Filters excluding instruments / bars (`timeframe="1d"` with `NSE5M@NSE` holding only `5m` bars; `include_sample=False`; `L171` benchmark deduplication `[NIFTY50, SMPLWF]` + `bench=NIFTY50`; scanner `sectors=["Sample"]`; `[start_date, end_date]` sub-window exclusion of `RELIANCE` trade window) | `NSE5M@NSE` (`5m`-only) excluded pre-binding -> `synthetic_sample`/`null`; `include_sample=False` evaluates `["NIFTY50@NSE", "RELIANCE@NSE"]`; `L171` dedup still validates `NIFTY50` benchmark -> `verified_registry`; scanner `sectors=["Sample"]` -> `synthetic_sample`; `[start_date, end_date]` loads/validates/precomputes `RELIANCE@NSE` into `symbols` and accurately stamps `verified_registry` | **PASS** |
| **10** | Persisted `ResearchRun` DB columns & `/api/v1/research/runs` dynamic activation parity | Verified DB rows for all `12` sample-only runs (`synthetic_sample`, `None`, `None`) and `5` real-evaluated runs (`verified_registry`, `seq=2`); activating `v2` updates `is_active_calendar` dynamically to `True` only on the `5` real-evaluated runs while sample runs remain `None` | **PASS** |

*Note on Case 9 `[start_date, end_date]` slicing:* Direct source inspection of [`backend/app/research/engine.py`](file:///C:/Users/Lenovo/legendquant-ai/backend/app/research/engine.py#L617-L735) confirms `clean_series` is fully validated, corporate-action adjusted, and passed to `strategy.precompute_series(...)` for every symbol resolved by `_resolve_universe_bars` (and included in `result.symbols`), while `[start_date, end_date]` filters simulation loop `active_dates`. Reporting `verified_registry` when non-empty REAL series enter `clean_series` is therefore honest and fail-closed.

---

## 4. Regression Suite Verification

Executed independently after inspecting the final code and tests (`0` edits made):

| Check | Exact Command | Observed Output | Exit Code |
|---|---|---|---|
| **Focused Research & `AUD-MAJ-03` Suite** | `.\.venv\Scripts\python.exe -m pytest backend\tests\test_aud_maj03_http_pinning.py backend\tests\test_research_engine.py -v` | **`14 passed, 0 failed, 0 skipped`** in `15.26s` (`7` in `test_aud_maj03_http_pinning.py` including `test_aud_maj03_new_maj03_01_zero_candle_real_instrument_provenance`, `7` in `test_research_engine.py`); `1` pre-existing `StarletteDeprecationWarning` | `0` |
| **Complete Backend Suite** | `.\.venv\Scripts\python.exe -m pytest` | **`224 passed, 0 failed, 0 skipped`** in `82.71s` (`0:01:22`) across all `33` test modules; `1` pre-existing `StarletteDeprecationWarning` | `0` |

---

## 5. Safety, Checksum Preservation & Earlier DB Command Failure Investigation

### 5.1 Safety & Protected Checksums
- **Live Trading:** `app.execution.live_disabled.live_order_routing_enabled()` verified **`False`**.
- **Production Database (`file:data/legendquant.db?mode=ro` read-only URI inspection):**
  - `alembic_version`: `('0007_phase4g2_calendar_registry',)` matching Alembic script head `0007_phase4g2_calendar_registry`.
  - `calendar_registry_state`: `(1, 1, 'alembic_0007_seed', '2026-12-20 07:30:00.000000', 'Initial migration 0007 seed (NSE unverified, BSE partial)')` — `v1` remains active.
  - `calendar_registry_versions`: `10` rows (`version_seq` `1`..`10`) intact.
- **Protected Checksums (`SHA-256`, unchanged pre- vs. post-audit):**
  - [`data/legendquant.db`](file:///C:/Users/Lenovo/legendquant-ai/data/legendquant.db): `84F4C1DB08DF44FC1F03B9BB59EFDCFD344C4814BCE5179C015560739985E432` (`1,388,544` bytes)
  - [`data/sample/lqdemo_daily.csv`](file:///C:/Users/Lenovo/legendquant-ai/data/sample/lqdemo_daily.csv): `F99F2CC0379740A42178CFA56464AD95D6F900AF83D5091A93831BFA63C53F09` (`2,227` bytes)
  - [`PHASE_4G2_AUD_MAJ_03_SCOPE_REVIEW.md`](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_AUD_MAJ_03_SCOPE_REVIEW.md): `7A1085FE3AF4BF7CC473A31E3F3902F700A9685463748EF24EE5B87A577974F9` (`39,260` bytes)
  - [`PHASE_4G2_AUD_MAJ_03_REMEDIATION_REPORT.md`](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_AUD_MAJ_03_REMEDIATION_REPORT.md): `67EE92ADD9FAA8D60C5D416C2FE64D648ADD7C47AD33E741530FFF61A65BBA6A` (`20,700` bytes)
  - [`PHASE_4G2_AUD_MAJ_03_INDEPENDENT_REAUDIT.md`](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_AUD_MAJ_03_INDEPENDENT_REAUDIT.md): `861EE0CC94811BB0F0C13AD32B73EE10FBFCF660923FA77F065B17BBC2C76709` (`27,830` bytes)
  - [`PHASE_4G2_AUD_MAJ_03_MINOR_REMEDIATION_REPORT.md`](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_AUD_MAJ_03_MINOR_REMEDIATION_REPORT.md): `9CFB73F5A4777987D2E68D989B0727DA543019DA4AB457C6DAA7E96E5D450096` (`9,575` bytes)
  - [`PHASE_4G2_AUD_MAJ_03_FINAL_INDEPENDENT_REAUDIT.md`](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_AUD_MAJ_03_FINAL_INDEPENDENT_REAUDIT.md): `245AE5533E53EACE1F57A96A6FC51DA9D3E2D8E98E9423E67DEC03B1B4357C44` (`16,701` bytes)
  - [`PHASE_4G2_AUD_MAJ_03_NEW_DEFECT_REMEDIATION_REPORT.md`](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_AUD_MAJ_03_NEW_DEFECT_REMEDIATION_REPORT.md): `C5F68AE43B9792485FD4237F038BD7DDDE5DDF4F64DFC3B9B277915E7B883392` (`16,278` bytes)
  - [`backend/app/services/research.py`](file:///C:/Users/Lenovo/legendquant-ai/backend/app/services/research.py): `FBEC2207B1CC2B13BD0D3F450F2B13B244B08012D67617F702D67E4942D03BBA` (`26,771` bytes)
  - [`backend/tests/test_aud_maj03_http_pinning.py`](file:///C:/Users/Lenovo/legendquant-ai/backend/tests/test_aud_maj03_http_pinning.py): `A65414D693C1F432A184989FE68CA3146F12C79FB49E94C6579072ECD565B88B` (`66,445` bytes)

### 5.2 Explanation of Earlier DB Inspection Command Exit-Code-1 Failures
Inspected the recorded execution transcript directly (`transcript.jsonl`, step indices `7612`–`7644`):
- **Primary pair referenced before report drafting:**
  1. **Step `7627` (`exit_code=1`):** Executed read-only SQL `SELECT version_seq, version_tag, is_active FROM calendar_registry_versions ORDER BY version_seq` on `data/legendquant.db`, failing at SQLite prepare time with `sqlite3.OperationalError: no such column: is_active` (active state is stored in `calendar_registry_state.active_version_seq`, not on `calendar_registry_versions`).
  2. **Step `7632` (`exit_code=1`):** Executed read-only SQL `SELECT version_seq, version_tag, is_candidate, promoted_at FROM calendar_registry_versions ORDER BY version_seq`, failing with `sqlite3.OperationalError: no such column: is_candidate`.
- **Two follow-up read-only misses immediately afterward (before `step 7644` succeeded):** Steps `7638` (`no such column: id` on `SELECT id, active_version_seq, updated_by, reason FROM calendar_registry_state`) and `7642` (`no such column: status` on `SELECT version_seq, version_tag, status, created_by FROM calendar_registry_versions`), plus `step 7619` (`ImportError: cannot import name 'get_active_calendar_version_summary'`) and `step 7623` (PowerShell quote-escaping `SyntaxError` before running any SQL).
- **Data Modification Assessment:** Every command opened `make_engine("sqlite:///data/legendquant.db").connect()` solely for `PRAGMA table_info(...)` and `SELECT ...` metadata reads with zero `INSERT`/`UPDATE`/`DELETE`/`DDL` statements; all `OperationalError` failures aborted at SQL compilation before reading or touching any table row. Byte-for-byte SHA-256 parity of [`data/legendquant.db`](file:///C:/Users/Lenovo/legendquant-ai/data/legendquant.db) (`84F4C1DB08DF44FC1F03B9BB59EFDCFD344C4814BCE5179C015560739985E432`) proves no database contents could have been or were modified.

---

## 6. Git State (Before vs. After) & Remaining Defects

- **Pre-Audit Git State:** Branch `master`, HEAD `1be69cb2cfe2f27311a18389514757b1bb90aa92`, `TOTAL=96`, `MOD=38`, `UNT=58`, `IGN_TOP=0`, `IGN_ALL=14309`.
- **Post-Audit Git State:** Branch `master`, HEAD `1be69cb2cfe2f27311a18389514757b1bb90aa92`, `MOD=38` (unchanged), `UNT=59` (`+1` solely for adding this single independent re-audit report); zero commits, tags, pushes, resets, stashes, or source/test edits.
- **Remaining Defects:** **None.** `NEW-MAJ03-01` is **`CLOSED — PASS`**, and **`AUD-MAJ-03`** is ready for closure.
