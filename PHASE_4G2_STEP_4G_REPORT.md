# PHASE 4G-2 STEP 4G — NSE MULTI-YEAR CALENDAR CONSOLIDATION & CANDIDATE VERIFICATION REPORT

**Repository:** `C:\Users\Lenovo\legendquant-ai`  
**Branch:** `master`  
**Git HEAD:** `1be69cb2cfe2f27311a18389514757b1bb90aa92` (`docs(research): finalize open-source component audit and integration roadmap` — zero staging, commits, tags, or pushes performed)  
**Alembic Revision:** `0007_phase4g2_calendar_registry (head)`  
**Active Runtime Registry:** `version_seq = 1` (`cal-v1-initial-unverified-seed`, **UNCHANGED**)  
**Consolidated Inactive Candidate Created:** `version_seq = 6` (`nse-cm-2023-2025-consolidated-v1`, **INACTIVE**)

---

## FINAL DECISION: **`PASS`**

All required NSE 2023 (`v5` corrected content), NSE 2024 (`v3` content), and NSE 2025 (`v4` content) Equity trading calendars have been atomically consolidated through the verified Step 4F-C ingestion service into a single immutable inactive candidate version **`version_seq = 6` (`nse-cm-2023-2025-consolidated-v1`, `parent_version_seq = 1`)**, preserving Registry `v1` as active, preserving historical `v1`–`v5` untouched, preserving all `BSE 2023–2026` partial coverage and `34` exact `BSE` `override_id` links from `v1`, and keeping `NSE 2026` unverified, `2027+` out-of-horizon fail-closed, `SAMPLE` isolated, and live trading disabled.

---

## 1. Pre-Flight Baseline

| Check | Observed Pre-Step-4G Baseline |
| :--- | :--- |
| Repository & Branch | `C:\Users\Lenovo\legendquant-ai` (`master`) |
| Git HEAD & Tags | `1be69cb2cfe2f27311a18389514757b1bb90aa92`; tags `phase4a-baseline` .. `phase4g1b-risk-performance` intact |
| Alembic Head | `0007_phase4g2_calendar_registry (head)` |
| Pre-Step-4G Live DB (`data/legendquant.db`) | `778,240` B, SHA-256 `2be6cbcb4bd007294df835f080aae6cb3b34f393917da9d902c4e1b1218f2b20` (`PRAGMA integrity_check = [('ok',)]`, `foreign_key_check = []`, `13` triggers active) |
| Pre-Step-4G Scratch Backup (`legendquant_step4g_pre_backup.db`) | `778,240` B, SHA-256 `2be6cbcb4bd007294df835f080aae6cb3b34f393917da9d902c4e1b1218f2b20` (byte-identical copy created prior to production write; `step4c`/`step4e` scratch backups also intact) |
| Frozen Sample CSV (`lqdemo_daily.csv`) | `2,227` B, SHA-256 `f99f2cc0379740a42178cfa56464ad95d6f900af83d5091a93831bfa63c53f09` |
| Active Registry Version | `version_seq = 1` (`cal-v1-initial-unverified-seed`, `bffd5d74d2dfd95c1c0228dace64aff25992469b1b7cdaa38379be40e48025d0`; `NSE=unverified 2024–2026`, `BSE=partial 2023–2026`) |
| Historical Candidates (`v2`–`v5`) | `v2` (`nse-cm-2023-candidate-v1`, `parent=1`, `ea6d5130...`); `v3` (`nse-cm-2024-candidate-v1`, `parent=1`, `9f3386e2...`); `v4` (`nse-cm-2025-candidate-v1`, `parent=1`, `49a180d5...`); `v5` (`nse-cm-2023-candidate-v2`, `parent=2`, `cbde44ff...`) — all inactive |
| Reports Inspected | [PHASE_4G2_STEP_4F_REPORT.md](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_STEP_4F_REPORT.md), [PHASE_4G2_STEP_4F_C_REPORT.md](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_STEP_4F_C_REPORT.md), [PHASE_4G2_STEP_4F_D_REPORT.md](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_STEP_4F_D_REPORT.md), [PHASE_4G2_STEP_4E_REPORT.md](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_STEP_4E_REPORT.md), [PHASE_4G2_STEP_4D_REPORT.md](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_STEP_4D_REPORT.md), [PHASE_4G2_STEP_4C_REPORT.md](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_STEP_4C_REPORT.md) |

---

## 2. Source Manifest & Primary Evidence Verification

All three version-controlled official manifests were loaded and cross-checked with `load_candidate_manifest_bundle(...)` against all `28` locally cached official NSE PDF/ZIP bytes (`28/28` matched declared `source_sha256`s; `verified_by='step4b_step4c_verification'`, `verified_at=2026-12-20T09:30:00Z`):

| Year | Manifest Path | Manifest JSON SHA-256 | Docs (Raw Matched) | Overrides | Canonical Manifest SHA-256 | Source Bundle SHA-256 |
| :---: | :--- | :--- | :---: | ---: | :--- | :--- |
| 2023 | [nse_2023_candidate_manifest.json](file:///C:/Users/Lenovo/legendquant-ai/backend/app/market_data/calendars/nse_2023_candidate_manifest.json) | `09e6966c80ad27faf27e574b0c0761392a7c602f2bf0e8fdd6e3cc9a87312e54` | `5` (`5/5`) | `30` | `cbde44ff66ef304258aee804d8072d30cd8549672db6dc01b3a0d46ae5719ebb` *(matches `v5`)* | `b7677f7cc411cbe499a3b933b27d0fc210bdd4cad0b151d93d044e64446063aa` |
| 2024 | [nse_2024_candidate_manifest.json](file:///C:/Users/Lenovo/legendquant-ai/backend/app/market_data/calendars/nse_2024_candidate_manifest.json) | `a20e3086f0c2503bc6841e5da5160045d1aa407d22433578bc2d4724b66defb7` | `17` (`17/17`) | `32` | `9f3386e242e55446faf8d6c2e878c441f73f2c10e846bc2f057c1aebc4aac87f` *(matches `v3`)* | `9ddb7aff8a1ea837c16ccdebee7f6ddda9768845689d60d20579fd6095749a1b` |
| 2025 | [nse_2025_candidate_manifest.json](file:///C:/Users/Lenovo/legendquant-ai/backend/app/market_data/calendars/nse_2025_candidate_manifest.json) | `b8d585772e56b12aca8886ef0bb55b6798af94ab3ded02624f1ce9da3af6042f` | `6` (`6/6`) | `26` | `49a180d5ac1eba72b7116cfbdd6d1e837782f1914a8a0edd8481b7957ca57689` *(matches `v4`)* | `fd2704f1ebfe7503527553c88ae14665a39b73cca553daf252e6f3613a23ea18` |

---

## 3. Consolidation Architecture & Parent Chain

Inspection of [calendar_ingestion.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/services/calendar_ingestion.py) confirmed `ingest_official_calendar_bundle` supports multi-year `(exchange, year)` `OfficialCalendarBundle` ingestion natively on top of `base_version_seq=1` with `replace_base_exchange_years=True`, avoiding unnecessary intermediate versions:

1. **Pre-Validation:** Each of the three official manifests (`2023`, `2024`, `2025`) was validated via `load_candidate_manifest_bundle(..., raw_artifacts_by_sha256=...)` (checking JSON schema, timezone `Asia/Kolkata`, `candidate_status`, raw PDF/ZIP byte SHA-256s, and summary cross-checks).
2. **Single Consolidated Bundle Assembly:** The `28` validated `OfficialSourceDocument` objects (`5 + 17 + 6`) were combined into one `OfficialCalendarBundle` (`version_tag="nse-cm-2023-2025-consolidated-v1"`, `intended_status_by_exchange_year={("NSE", 2023): COMPLETE, ("NSE", 2024): COMPLETE, ("NSE", 2025): COMPLETE}`, preserving attestation `verified_by="step4b_step4c_verification"`, `verified_at=2026-12-20T09:30:00Z`).
3. **Atomic Base-Layered Merge (`v1 -> v6`):** Called `ingest_official_calendar_bundle(..., base_version_seq=1, expected_active_version_seq=1, activate=False, allow_partial_publication=False, allow_test_fixtures=False, replace_base_exchange_years=True, dedupe_by_source_digest=True, created_by="step4g_nse_consolidation")`:
   - **Parent Lineage:** `version_seq = 6`, **`parent_version_seq = 1`** (`cal-v1-initial-unverified-seed`). Zero intermediate versions were needed or created.
   - **Exchange-Year Coverage Resolution:** Added `(NSE, 2023) = complete`; replaced `v1`'s `(NSE, 2024) = unverified` and `(NSE, 2025) = unverified` with `complete`; carried forward `(NSE, 2026) = unverified` and `(BSE, 2023..2026) = partial` unchanged from `v1` alongside all `34` BSE `override_id`s (`reused_links`).
   - **Historical Preservation:** Versions `v1`, `v2`, `v3`, `v4`, and `v5` were untouched; `Registry v1` remains active.

---

## 4. Temporary Database Rehearsal Results (Isolated Copy — Deleted After Check)

*Strictly isolated temporary rehearsal executed via `scratch/step4g_rehearsal.py` prior to any write to `data/legendquant.db`:*

- **Temp Copy Creation & Verification:** Copied `data/legendquant.db` (`shutil.copy2` after verifying no WAL/SHM sidecars) to `<TEMP>\lq_step4g_rehearsal_*\legendquant_rehearsal.db` (`778,240` B, SHA-256 `2be6cbcb4bd007294df835f080aae6cb3b34f393917da9d902c4e1b1218f2b20` — exact byte match).
- **Rehearsal Candidate Creation:** Created `v6` (`nse-cm-2023-2025-consolidated-v1`, `activated=False`, `idempotent_reuse=False`, `override_count=122`, `manifest_sha256=276c4017376964a719cd3df0379c9b3769c871e9584b25a215b317a821aad1c4`, `source_bundle_sha256=accf8bbae1c250b4ee54e16c539d7f73025a594f8e542f1595d32368fe2da9df`).
- **Rehearsal Parity & Adversarial Proofs:**
  - Verified exact canonical slice-hash parity against `v5` (`2023`), `v3` (`2024`), `v4` (`2025`) and exact `34/34` `override_id` + `coverage` match against `v1` (`BSE`).
  - Verified day-by-day resolution parity across all `1,096` days (`2023`: `246` open / `119` closed; `2024`: `249` open / `117` closed; `2025`: `249` open / `116` closed).
  - Verified audit payload (`base_version_seq=1`, `docs=28`, `assessments=3`, `carried_coverage_groups=["BSE:2023", "BSE:2024", "BSE:2025", "BSE:2026", "NSE:2026"]`).
  - Proved idempotency (same-tag retry & `dedupe_by_source_digest` alt-tag retry both returned `v6, idempotent_reuse=True`), rejection of tampered provenance (`CalendarConcurrencyError`), fail-closed `activate=True` rejection (`CalendarCoverageError`), atomic mid-transaction rollback (`RegistryUnavailableError`), clean stale-date drop (`2023-03-11` omitted on single-year replacement atop consolidated `v6`), and active SQLite immutability triggers (`13` blocking `UPDATE`/`DELETE`).
- **Cleanup & Isolation:** Deleted the entire temporary rehearsal directory (`exists=False`); verified live `data/legendquant.db` SHA-256 remained untouched at `2be6cbcb...2b20`.

---

## 5. Production Candidate Creation Details

*Executed on `data/legendquant.db` strictly after the temporary rehearsal passed:*

- **Creation Mode:** Atomic call to `ingest_official_calendar_bundle(..., base_version_seq=1, expected_active_version_seq=1, activate=False, allow_partial_publication=False, allow_test_fixtures=False, replace_base_exchange_years=True, dedupe_by_source_digest=True, created_by="step4g_nse_consolidation")`.
- **New Production Snapshot Summary:**
  - `version_seq`: **`6`**
  - `version_tag`: **`nse-cm-2023-2025-consolidated-v1`**
  - `parent_version_seq`: **`1`** (`cal-v1-initial-unverified-seed`)
  - `rollback_of_version_seq`: `NULL`
  - `activated`: **`False`** (`active_version_seq` stayed **`1`**)
  - `override_count`: **`122`** (`30` NSE 2023 + `32` NSE 2024 + `26` NSE 2025 + `34` carried BSE `v1`)
  - `window_count`: **`151`** (`134` NSE [`49` + `46` + `39`] + `17` carried BSE `v1`)
  - `coverage_count`: **`8`** (`NSE 2023..2025` `complete`, `NSE 2026` `unverified`, `BSE 2023..2026` `partial`)
  - `source_summary`: `"official_ingestion (28 docs)"`
  - `created_by`: `"step4g_nse_consolidation"`
- **Immediate Production Idempotency Check:** Re-invoking `ingest_official_calendar_bundle` with identical arguments returned `version_seq=6, idempotent_reuse=True, activated=False` without creating `v7`.

---

## 6. Final Consolidated Candidate Identity, Version & Tag

| Registry `version_seq` | `version_tag` | `parent_version_seq` | Status | Notes |
| ---: | :--- | ---: | :--- | :--- |
| `1` | `cal-v1-initial-unverified-seed` | `NULL` | **ACTIVE (Unchanged)** | `NSE` unverified (`2024–2026`), `BSE` partial (`2023–2026`) |
| `2` | `nse-cm-2023-candidate-v1` | `1` | Inactive (Preserved) | Original failed 2023 candidate (`2023-03-15` `DR`) |
| `3` | `nse-cm-2024-candidate-v1` | `1` | Inactive (Preserved) | Verified 2024 candidate (`32` overrides, `46` windows) |
| `4` | `nse-cm-2025-candidate-v1` | `1` | Inactive (Preserved) | Verified 2025 candidate (`26` overrides, `39` windows) |
| `5` | `nse-cm-2023-candidate-v2` | `2` | Inactive (Preserved) | Corrected 2023 candidate (`2023-03-15` `PR`, `30` overrides, `49` windows) |
| **`6`** | **`nse-cm-2023-2025-consolidated-v1`** | **`1`** | **Inactive (Consolidated)** | **NSE `2023–2025` complete + NSE `2026` unverified + BSE `2023–2026` partial** |

---

## 7. Manifest & Source-Bundle Hashes

- **`v6` Canonical `manifest_sha256`:** `276c4017376964a719cd3df0379c9b3769c871e9584b25a215b317a821aad1c4`
- **`v6` Canonical `source_bundle_sha256`:** `accf8bbae1c250b4ee54e16c539d7f73025a594f8e542f1595d32368fe2da9df`
- **Historical Version Hash Parity (`v1`–`v5` Unchanged):**
  - `v1`: `bffd5d74d2dfd95c1c0228dace64aff25992469b1b7cdaa38379be40e48025d0`
  - `v2`: `ea6d5130deedb11928989d8217e6995e22addd1cc0be6ca709a9cf947f93be60`
  - `v3`: `9f3386e242e55446faf8d6c2e878c441f73f2c10e846bc2f057c1aebc4aac87f`
  - `v4`: `49a180d5ac1eba72b7116cfbdd6d1e837782f1914a8a0edd8481b7957ca57689`
  - `v5`: `cbde44ff66ef304258aee804d8072d30cd8549672db6dc01b3a0d46ae5719ebb`

---

## 8. Year-by-Year Calendar Comparison (`data/legendquant.db` Production `v6`)

Direct day-by-day resolution across all `1,096` calendar dates (`2023-01-01` .. `2025-12-31`) plus per-year canonical slice hashing inside `load_calendar_snapshot(session, version_seq=6)`:

| NSE Year | Reference Snapshot | Days Checked | Open / Closed | Slice Canonical SHA-256 Match | Key Sessions Verified on `v6` |
| :---: | :--- | ---: | :---: | :---: | :--- |
| **2023** | `v5` (`nse-cm-2023-candidate-v2`) | `365` | `246` / `119` | **100% (`cbde44ff...`)** | `2023-03-15` 5 windows **`PR`** (`0` diffs); `03-13..14` `DR`; `06-28` open (`normal`) / `06-29` `closed_holiday`; `11-12` Sun Muhurat (`18:15–19:15 IST`); all `15` holidays |
| **2024** | `v3` (`nse-cm-2024-candidate-v1`) | `366` | `249` / `117` | **100% (`9f3386e2...`)** | `01-20` Sat regular `PR`; `01-22`, `05-20`, `11-20` ad-hoc closures; `03-02` & `05-18` split `PR->DR` sessions; `11-01` Fri Muhurat (`18:00–19:00`); all `16` holidays; `0` diffs vs `v3` |
| **2025** | `v4` (`nse-cm-2025-candidate-v1`) | `365` | `249` / `116` | **100% (`49a180d5...`)** | `02-01` Sat Union Budget (`09:15–15:30 IST`); `10-21` Tue Muhurat (`13:45–14:45 IST`); `03-10..13` & `09-18..19` `DR`; all `13` holidays; `0` diffs vs `v4` |
| **2026** | `v1` (`NSE:2026 = unverified`) | — | Fail-closed | Preserved | Raises `CalendarCoverageError` |

- **Date Uniqueness:** `SELECT exchange, session_date FROM calendar_version_overrides WHERE version_seq=6 GROUP BY exchange, session_date HAVING COUNT(*) > 1` returned **`[]`** (`0` duplicates across all `122` links).
- **Window Consistency:** All `134` NSE session windows and `17` BSE session windows pass domain validation (`SessionWindow` & `ResolvedExchangeSession`).

---

## 9. BSE Preservation Evidence

Direct SQLite & domain comparison of `v6` vs active `v1`:
- **`exchange_calendar_coverage` (`BSE`):** Identical `4` rows preserved verbatim from `v1`:
  - `('BSE', 2023, 'partial', '2023-11-12', '2023-11-12', None)`
  - `('BSE', 2024, 'partial', '2024-01-01', '2024-12-31', '20231212-40')`
  - `('BSE', 2025, 'partial', '2025-10-21', '2025-10-21', None)`
  - `('BSE', 2026, 'partial', '2026-01-01', '2026-12-31', '20251212-8')`
- **`calendar_version_overrides` (`BSE`):** All **`34/34`** `(session_date, override_id)` pairs in `v6` are **identical** to `v1` (`change_reason = 'Carried unchanged from base version 1'`, `supersedes_override_id = NULL`, pointing directly to `v1`'s immutable `exchange_session_overrides` rows and `17` `BSE` windows).
- **`CalendarSnapshot.coverage_by_exchange["BSE"]` and Normalized Overrides:** Exact equality between `v1` and `v6`.

---

## 10. Supersession & Audit-Log Verification

- **Circular-Level Document Supersession Within Consolidated `v6`:**
  - `2023`: `NSE/CMTR/57285` supersedes `NSE/CMTR/54757` (`2023-06-28` open, `2023-06-29` Bakri Id holiday); `NSE/CMTR/59124` supersedes `NSE/CMTR/54757` (`2023-11-12` Muhurat).
  - `2024`: `NSE/MSD/60340` supersedes withdrawn `NSE/MSD/59999`, `60300`, `60318`; `NSE/CMTR/60338`, `61518`, `64628`, `64960` amend/supersede `NSE/CMTR/59722`.
  - `2025`: `NSE/CMTR/70319` supersedes `NSE/CMTR/65587` (`2025-10-21` Muhurat).
- **Historical Row Supersessions Preserved:** `v5` (`nse-cm-2023-candidate-v2`) preserves all `30/30` `supersedes_override_id` links to `v2`. Because `base_version_seq = 1` contained zero pre-existing NSE override rows (`BSE` only), `v6` cleanly inserts fresh verified `exchange_session_overrides` for NSE `2023–2025` (`supersedes_override_id = NULL`) and links all `34` `BSE` overrides read-only (`Carried unchanged from base version 1`).
- **`v6` Audit Log Entry (`id = 89c78726-87be-49c0-bfcd-a394c4226d4b`):**
  - `action = "version_created"`, `actor = "step4g_nse_consolidation"`, `version_seq = 6`.
  - `payload_json` records: `base_version_seq = 1`, `carried_coverage_groups = ["BSE:2023", "BSE:2024", "BSE:2025", "BSE:2026", "NSE:2026"]`, `coverage_count = 8`, `override_count = 122`, `28` `documents`, `3` `assessments` (`NSE 2023`, `NSE 2024`, `NSE 2025` `complete`), `source_bundle_sha256 = accf8bbae1c250b4ee54e16c539d7f73025a594f8e542f1595d32368fe2da9df`, and `detail` confirms `(activated=False)`.
  - Zero `version_activated` or `version_rollback` audit records exist anywhere in `calendar_registry_audit_logs`.

---

## 11. Regression Test Results

| Suite | Exact Command | Exit Code | Result |
| :--- | :--- | :---: | :--- |
| Step 4G Focused Tests | `.\.venv\Scripts\pytest.exe backend\tests\test_calendar_nse_step4g_consolidation.py -v --tb=short` | `0` | **2 passed, 1 warning in 2.60s** (`0` failed, `0` skipped) |
| Combined 10-Module Calendar Suite (`step4g`, `step4fc`, `step4d`, `step4e`, `candidates`, `ingestion`, `registry`, `api`, `consumers`, `domain`) | `.\.venv\Scripts\pytest.exe backend\tests\test_calendar_nse_step4g_consolidation.py backend\tests\test_calendar_nse_step4fc_corrections.py backend\tests\test_calendar_nse_step4d_verification.py backend\tests\test_calendar_nse_step4e_correction.py backend\tests\test_calendar_nse_candidates.py backend\tests\test_calendar_ingestion.py backend\tests\test_calendar_registry.py backend\tests\test_calendar_api.py backend\tests\test_calendar_consumer_integration.py backend\tests\test_calendar_domain.py -v --tb=short` | `0` | **57 passed, 1 warning in 35.39s** (`0` failed, `0` skipped) |
| Complete Backend Regression Suite | `.\.venv\Scripts\pytest.exe backend\tests -v --tb=short` | `0` | **206 passed, 1 warning in 57.59s** (`0` failed, `0` skipped) |

*(Warning noted across suites: `StarletteDeprecationWarning` in `.venv\Lib\site-packages\fastapi\testclient.py:1` regarding `httpx`.)*

---

## 12. Database Integrity & Checksum Comparison

| Artifact / Check | Pre-Step-4G Baseline | Post-Step-4G Observed | Notes |
| :--- | :--- | :--- | :--- |
| `data/legendquant.db` Size & SHA-256 | `778,240` B (`2be6cbcb4bd007294df835f080aae6cb3b34f393917da9d902c4e1b1218f2b20`) | `954,368` B (`3022442a3a62c8da0093a30e8981f8e4fad1cb373e616225736eceb66f644870`) | Expected atomic append of immutable candidate `v6`; backup preserved at pre-Step-4G hash |
| `data/sample/lqdemo_daily.csv` | `2,227` B (`f99f2cc0379740a42178cfa56464ad95d6f900af83d5091a93831bfa63c53f09`) | `2,227` B (`f99f2cc0379740a42178cfa56464ad95d6f900af83d5091a93831bfa63c53f09`) | **Byte-identical / Unchanged** |
| SQLite `PRAGMA integrity_check` / `foreign_key_check` / Triggers | `[('ok',)]` / `[]` / `13` triggers | `[('ok',)]` / `[]` / `13` triggers | **Passed cleanly** |
| Active Registry Pointer | `active_version_seq = 1` (`alembic_0007_seed`) | `active_version_seq = 1` (`alembic_0007_seed`) | **Unchanged** |

---

## 13. Fail-Closed, API & Safety Verification

- **Active Runtime (`Registry v1`):** `GET /api/v1/calendar/status` returns `active_version_seq = 1`, `live_trading_enabled = false`; active `load_versioned_exchange_calendar` continues rejecting real `NSE` and `BSE` queries (`CalendarCoverageError`).
- **Consolidated Candidate (`v6`) API:** `GET /api/v1/calendar/versions` lists `[6, 5, 4, 3, 2, 1]`; `GET /api/v1/calendar/versions/6` returns `is_active = false`, `parent_version_seq = 1`, `live_trading_enabled = false`, `override_count = 122`, `NSE complete_years = [2023, 2024, 2025]`, `NSE unverified_years = [2026]`, `BSE partial_years = [2023, 2024, 2025, 2026]`.
- **Fail-Closed Unsupported Scope on `v6`:**
  - `NSE 2026` (`2026-01-15`, `2026-02-02`) -> `CalendarCoverageError` (`coverage_status='unverified'`).
  - `NSE 2027` (`2027-01-04`) -> `UnverifiedCalendarHorizonError`.
  - `BSE 2023–2027` (`2024-01-20`, `2026-02-02`, `2027-01-04`) -> `CalendarCoverageError` (`coverage_status='partial'`/`unverified`).
- **Synthetic `SAMPLE` & Live Execution Guards:** `SyntheticSampleCalendarAdapter().is_trading_day("SAMPLE", date(2026, 1, 15))` stays `True` in strict isolation; `live_order_routing_enabled()` returns `False`.

---

## 14. Git State & Changed-File Inventory

- **Git State:** `C:\Users\Lenovo\legendquant-ai` (`master`, HEAD `1be69cb2cfe2f27311a18389514757b1bb90aa92`), `git diff --cached --name-only` = empty, `git diff --check` = exit `0`, zero commits/tags/pushes created, GLM workspace untouched.
- **Step 4G Files Changed / Created:**
  1. [test_calendar_nse_step4fc_corrections.py](file:///C:/Users/Lenovo/legendquant-ai/backend/tests/test_calendar_nse_step4fc_corrections.py) (`26,458` B, SHA-256 `16b0983ea2554f0b935c13cab396aa6a54a1a7de1b39a73c324daefcb66ce2d2`) — Scoped historical `v1`–`v5` DB assertion query to `WHERE version_seq IN (1, 2, 3, 4, 5)` so historical `v1`–`v5` checks remain exact alongside appended consolidated candidate `v6`.
  2. [test_calendar_nse_step4g_consolidation.py](file:///C:/Users/Lenovo/legendquant-ai/backend/tests/test_calendar_nse_step4g_consolidation.py) (`19,374` B, SHA-256 `ad5840ff06e86311511e70658f799ca20b347edade6a0c25d49a5bd2542fcdcd`) — Dedicated isolated consolidation suite + live runtime DB `v1`–`v6` verification suite.
  3. [PHASE_4G2_STEP_4G_REPORT.md](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_STEP_4G_REPORT.md) — This Step 4G consolidation report.
- **Runtime Application Source Code:** Zero runtime modules modified in Step 4G; `calendar_ingestion.py` and `calendar_registry.py` remain unchanged from Step 4F-C/4F-D.

---

## 15. Remaining Risks, Limitations & Stop Boundary

1. **Candidate Status Only (Fail-Closed Runtime Active Until Explicit Promotion):** Registry `v1` remains active (`active_version_seq = 1`). Even if activation of `v6` were attempted today, `_assert_version_activatable` intentionally blocks activation (`CalendarCoverageError`) while `BSE 2023–2026` carries `partial` coverage and `NSE 2026` carries `unverified` coverage, pending official resolution of Step 4B NSE/BSE 2026 evidence gaps or an explicitly scoped activation/coverage policy decision.
2. **Storage Footprint per Candidate Snapshot:** Consolidated `v6` carries the `34` unchanged `BSE` rows via shared `override_id` references (`Carried unchanged from base version 1`), while inserting fresh immutable `exchange_session_overrides` rows for the `88` NSE `2023–2025` overrides against `base_version_seq=1` (`supersedes_override_id=None`, since `v1` held no NSE overrides).
3. **Carried Step 4D Circular Scope Limitations:** `NSE 2023–2025` reflects primary Equity / Capital Market circulars only; future `NSE 2026`, `2027+`, and full `BSE` annual evidence remain unverified/partial fail-closed.

---

**Explicit Stop Reached:** Consolidated candidate `version_seq = 6` (`nse-cm-2023-2025-consolidated-v1`) is created, verified, and **INACTIVE**. Stopped prior to any activation, publication, or Git commit/push awaiting explicit user approval.
