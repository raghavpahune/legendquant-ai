# PHASE 4G-2 — AUD-MAJ-03 MINOR DEFECT REMEDIATION REPORT

**Project:** LegendQuant AI  
**Repository:** `C:\Users\Lenovo\legendquant-ai`  
**Branch:** `master`  
**Baseline HEAD:** `1be69cb2cfe2f27311a18389514757b1bb90aa92`  
**Audited Baseline Reference:** [PHASE_4G2_AUD_MAJ_03_INDEPENDENT_REAUDIT.md](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_AUD_MAJ_03_INDEPENDENT_REAUDIT.md) (SHA-256 `861EE0CC94811BB0F0C13AD32B73EE10FBFCF660923FA77F065B17BBC2C76709`)  
**Mode:** Narrowly Scoped Minor Remediation (only `DEF-MAJ03-01` and `DEF-MAJ03-02`; zero commits, pushes, tags, stashes, resets, or schema migrations)

---

## 1. Summary of Minor Defect Fixes

Implemented only the two confirmed minor findings from [PHASE_4G2_AUD_MAJ_03_INDEPENDENT_REAUDIT.md](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_AUD_MAJ_03_INDEPENDENT_REAUDIT.md):

1. **`DEF-MAJ03-01` — Unintended `is_active_calendar` field on unrelated `OrmResponse` models ([backend/app/api/schemas.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/api/schemas.py)):**
   - Removed `is_active_calendar: bool | None = None` from:
     - `IngestionLogResponse` (`L255-L263`)
     - `RiskDecisionResponse` (`L474-L482`)
     - `JournalEntryResponse` (`L680-L689`)
   - Preserved `is_active_calendar: bool | None = None` on all intended calendar-aware research and market-data schemas (`InstrumentCoverageResponse`, `InstrumentScanResponse`, `MultiStockScanSummaryResponse`, `ResearchBacktestResponse`, `WalkForwardResponse`, `StrategyComparisonResponse`, `ResearchRunSummaryResponse`, and `ResearchRunDetailResponse`).

2. **`DEF-MAJ03-02` — `SAMPLE`-only scanner provenance under `provenance_mode="all"` ([backend/app/research/scanner.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/research/scanner.py)):**
   - Updated `scan_market_universe` (`_binding_for(..., mark_evaluated=True)` plus `real_evaluated` and `sample_evaluated` tracking) so upfront validation and real-calendar resolution (`validate_requested_calendar_version_seq` + `_binding_for(..., mark_evaluated=False)`) never cause `SAMPLE`-only scans to inherit real registry calendar provenance.
   - Final summary provenance resolution now checks actual evaluated bar domains:
     - When real NSE/BSE bars (or real benchmark bars) are evaluated (`real_evaluated=True`): uses `pinned_real` (`calendar_mode="verified_registry"`, `calendar_version_seq`, `calendar_version_tag`, dynamic `is_active_calendar`, plus candidate warning if inactive).
     - When ONLY `SAMPLE` bars are evaluated (`sample_evaluated=True`, `real_evaluated=False` — including `provenance_mode="all"`, `include_sample=True`, `calendar_version_seq=2` on a `LQDEMO@SAMPLE`-only DB or DB whose real instruments hold `0` candles): returns `calendar_mode="synthetic_sample"`, `calendar_version_seq=None`, `calendar_version_tag=None`, `is_active_calendar=None`, and emits **no** real-calendar candidate warning.
     - When `0` bars are evaluated (`real_evaluated=False`, `sample_evaluated=False`, e.g., empty DB): returns `calendar_mode="legacy_pre_0007"`, `calendar_version_seq=None`, `calendar_version_tag=None`, `is_active_calendar=None`, and no candidate warning.
   - Upfront validation remains intact: unknown `calendar_version_seq` returns `404 calendar_version_not_found` on empty and `SAMPLE`-only DBs; pure `SAMPLE` scopes (`provenance_mode="synthetic_sample"`, `exchanges=["SAMPLE"]`) pinned to a real `version_seq` reject `400 synthetic_calendar_isolation_violation`; incomplete/partial versions (`v3`, `v1`) evaluated against real bars fail closed `422 calendar_coverage_incomplete`.

---

## 2. Exact Files Changed and Checksums

| File | Role of Change | Pre-Minor-Fix SHA-256 | Post-Minor-Fix SHA-256 |
|---|---|---|---|
| [backend/app/api/schemas.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/api/schemas.py) | `DEF-MAJ03-01`: Remove `is_active_calendar` from `IngestionLogResponse`, `RiskDecisionResponse`, `JournalEntryResponse` | `678A6C439DDA1587A80D7DDF3A0003245E60E5BE062B5B70781DB5E0B9463C6A` | `6A4DF15F7ED5FA4152230CDC84E7305273E71F075F44579A1D119A4B175AD63D` |
| [backend/app/research/scanner.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/research/scanner.py) | `DEF-MAJ03-02`: Separate upfront binding validation from evaluated-domain provenance (`real_evaluated` vs `sample_evaluated`); ensure `SAMPLE`-only outputs never carry real calendar provenance or candidate warning | `BE112175DA63954725F0CE341323808C9C3273AB9203CAD01BCCE458CB76D58C` | `5F8D9F326F6A50867B2BF174CAFCA8DE3468E12EF1D5E01C547E39EDB6C90ED9` |
| [backend/tests/test_aud_maj03_http_pinning.py](file:///C:/Users/Lenovo/legendquant-ai/backend/tests/test_aud_maj03_http_pinning.py) | Added `test_aud_maj03_def_maj03_01_unrelated_schemas_omit_is_active_calendar` and `test_aud_maj03_def_maj03_02_sample_only_scanner_provenance` | `D9826CBFFEA069076AA97FC099E338CB2F268C5FB115D457378CB7EC38299C2A` | `0DB74BC620C118A162BD060D80759D167FBDFA01658FC635442F647736D7FF73` |
| [PHASE_4G2_AUD_MAJ_03_MINOR_REMEDIATION_REPORT.md](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_AUD_MAJ_03_MINOR_REMEDIATION_REPORT.md) | This minor defect remediation report | *(new untracked)* | Verified below after creation |

No frontend, service, router, database model, migration, UI, or theme files were modified in this minor remediation.

---

## 3. Verification Results (All Executed After Final Edits)

### 3.1 Backend Tests

| Suite | Exact Command | Outcome | Warnings | Exit |
|---|---|---|---|---|
| Focused `AUD-MAJ-03` | `.\.venv\Scripts\python.exe -m pytest backend\tests\test_aud_maj03_http_pinning.py -v` | **`6 passed, 0 failed, 0 skipped`** in `47.02s` | `1` (`StarletteDeprecationWarning`) | `0` |
| **Complete Backend Suite** | `.\.venv\Scripts\python.exe -m pytest` | **`223 passed, 0 failed, 0 skipped`** in `315.17s` (`0:05:15`) | `1` (`StarletteDeprecationWarning`) | `0` |

Note on newly added focused coverage (`test_aud_maj03_http_pinning.py`):
- `test_aud_maj03_def_maj03_01_unrelated_schemas_omit_is_active_calendar`: verified both OpenAPI `properties` and live HTTP JSON payloads (`GET /api/v1/market-data/ingestion-logs`, `POST /api/v1/risk/evaluate`, `GET /api/v1/risk/decisions`, `GET /api/v1/journal?account_id=...`) omit `is_active_calendar`, while all 7 intended calendar-aware schemas (`8` Pydantic model entries including `ResearchRunDetailResponse`) retain it.
- `test_aud_maj03_def_maj03_02_sample_only_scanner_provenance`: verified empty DB (`404` unknown, `200 legacy_pre_0007` empty `NSE` scan), `LQDEMO@SAMPLE`-only DB (`404` unknown; `provenance_mode="all"` + `include_sample=True` + `v2` returns `synthetic_sample`, `seq=None`, `tag=None`, `is_active_calendar=None`, no candidate warning, persisted + history `ResearchRun` `None`), pure `SAMPLE` `400` isolation, empty real instrument (`ZERONSE`) + `LQDEMO`, mixed `RELIANCE@NSE` + `LQDEMO` (`200 verified_registry` on `v2`; `422 calendar_coverage_incomplete` on partial `v3`), `real_only` (`200` `v2`; `422` `v3`), and dynamic history promotion (`True` mixed vs `None` sample-only).

### 3.2 Frontend TypeScript, Vitest, and Production Build

Executed in `C:\Users\Lenovo\legendquant-ai\frontend`:

| Check | Exact Command | Outcome | Exit |
|---|---|---|---|
| TypeScript Check | `.\node_modules\.bin\tsc.cmd --noEmit` | Passed (`0` errors) | `0` |
| Vitest Suite | `npm.cmd test` (`vitest run`) | **`2` files, `16 passed, 0 failed, 0 skipped`** in `14.70s` | `0` |
| Production Build | `npm.cmd run build` (`tsc -b && vite build`) | Built `47` modules (`dist/index.html`, CSS, JS) in `4.10s` | `0` |

### 3.3 Safety & Protected-Asset Checksums

- **Live Trading Flag:** `live_order_routing_enabled()` = **`False`**.
- **Protected Checksums (`SHA-256`, unchanged before and after):**
  - [data/legendquant.db](file:///C:/Users/Lenovo/legendquant-ai/data/legendquant.db): `84F4C1DB08DF44FC1F03B9BB59EFDCFD344C4814BCE5179C015560739985E432` (**Unchanged**)
  - [data/sample/lqdemo_daily.csv](file:///C:/Users/Lenovo/legendquant-ai/data/sample/lqdemo_daily.csv): `F99F2CC0379740A42178CFA56464AD95D6F900AF83D5091A93831BFA63C53F09` (**Unchanged**)
  - [PHASE_4G2_AUD_MAJ_03_INDEPENDENT_REAUDIT.md](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_AUD_MAJ_03_INDEPENDENT_REAUDIT.md): `861EE0CC94811BB0F0C13AD32B73EE10FBFCF660923FA77F065B17BBC2C76709` (**Preserved**)

---

## 4. Git Inventory Comparison

- **Branch / HEAD:** `master` @ `1be69cb2cfe2f27311a18389514757b1bb90aa92` (unchanged; zero commits, tags, pushes, stashes, resets, or cleanups).
- **Pre-Minor-Fix Inventory (`task-7374`):** `TOTAL = 93` (`MOD = 38`, `UNT = 55`, `IGN_TOP = 27`, `IGN_ALL = 14,309`).
- **Post-Minor-Fix Inventory Prior to Report (`task-7456`):** `TOTAL = 93` (`MOD = 38`, `UNT = 55`, `IGN_TOP = 27`, `IGN_ALL = 14,309`). With this report added, untracked count increases solely by `1` (`UNT = 56`, `MOD = 38` unchanged).
- All pre-existing dirty/untracked Phase 4G-2 files remain completely preserved.

---

## 5. Remaining Limitations

1. **No Calendar Promotion Performed:** Active registry version remains `v1`; runtime trading/risk endpoints stay fail-closed for real NSE/BSE instruments until an eligible verified calendar is promoted under Step 4K / 2026 verification workflows.
2. **UI Workflows Unchanged:** Frontend components continue calling research/coverage APIs without explicit `calendar_version_seq` UI controls per `Decision 5`.
3. **Uncommitted Tree:** Per instructions, all changes remain uncommitted pending independent verification and subsequent Git reconciliation.
