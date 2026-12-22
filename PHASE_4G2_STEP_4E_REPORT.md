# PHASE 4G-2 STEP 4E — NSE 2023 CANDIDATE CORRECTION & IMMUTABLE `v5` INGESTION REPORT

**Repository:** `C:\Users\Lenovo\legendquant-ai`  
**Branch:** `master`  
**Git HEAD:** `1be69cb2cfe2f27311a18389514757b1bb90aa92` (`docs(research): finalize open-source component audit and integration roadmap` — zero staging, commits, tags, or pushes performed)  
**Alembic Revision:** `0007_phase4g2_calendar_registry (head)`  
**Active Runtime Registry:** `version_seq = 1` (`cal-v1-initial-unverified-seed`, **UNCHANGED**)  
**Step 4E Outcome:** **COMPLETE — `nse_2023_candidate_manifest.json` updated to `nse-cm-2023-candidate-v2` (`2023-03-15` -> `PR`), immutable `v5` (`parent_version_seq = 2`, inactive) ingested and verified, historical `v2`/`v3`/`v4` and active `v1` preserved untouched.**

---

## 1. Mandatory Baseline State (Pre-Step-4E)

| Check / Artifact | Observed Pre-Step-4E State |
| :--- | :--- |
| Repository & Branch | `C:\Users\Lenovo\legendquant-ai` (`master`) |
| Git HEAD | `1be69cb2cfe2f27311a18389514757b1bb90aa92` |
| Alembic Current | `0007_phase4g2_calendar_registry (head)` |
| SQLite Integrity & FK | `PRAGMA integrity_check = [('ok',)]`; `PRAGMA foreign_key_check = []`; `13` immutability triggers active |
| Pre-Step-4E DB (`data/legendquant.db`) | `720,896` B, SHA-256 `f0f4d1bcf572aeb706a9536718f660d9f92f9027f2d77db4c7b0b1b0eaf2295b` |
| Pre-Step-4E DB Backup (Scratch) | `legendquant_step4e_pre_backup.db` (`720,896` B, SHA-256 `7025087b3b0736ddb657c45f6be294c7287005c8fe0e0c4768e350e4be614380`) |
| Pre-Step-4C DB Backup (Scratch) | `legendquant_step4c_pre_backup.db` (`573,440` B, SHA-256 `6cf25520a1d30159206666d2364cc1073feb1bc75cc3f162459d64e8b33667e4`, preserved intact) |
| Active `Registry v1` | `version_seq = 1`, `cal-v1-initial-unverified-seed`, manifest SHA-256 `bffd5d74d2dfd95c1c0228dace64aff25992469b1b7cdaa38379be40e48025d0` |
| Baseline `v2` / `v3` / `v4` Manifest Hashes | `v2`: `ea6d5130deedb11928989d8217e6995e22addd1cc0be6ca709a9cf947f93be60`; `v3`: `9f3386e242e55446faf8d6c2e878c441f73f2c10e846bc2f057c1aebc4aac87f`; `v4`: `49a180d5ac1eba72b7116cfbdd6d1e837782f1914a8a0edd8481b7957ca57689` |
| Frozen Dataset (`data/sample/lqdemo_daily.csv`) | `2,227` B, SHA-256 `f99f2cc0379740a42178cfa56464ad95d6f900af83d5091a93831bfa63c53f09` |
| Live Trading Guard | Permanently disabled (`live_trading_enabled = false`) |

---

## 2. Official Source Evidence (`NSE/CMTR/55911`)

Direct PDF inspection (`page_image` + `page_text`) of primary circular `NSE_CMTR_55911_pdf.pdf` (`150,113` B, SHA-256 `48be9e2530751f57fb6707f996eae9ad12af92c0c44a0be7ef38f1b33e452a98`, `Download Ref No: NSE/CMTR/55911`, `Circular Ref. No: 32/2023`, `Date: March 09, 2023`, `Department: CAPITAL MARKET SEGMENT`, URL `https://nsearchives.nseindia.com/content/circulars/CMTR55911.pdf`):

- **Page 1 Schedule Table:**
  - `March 11, 2023` | `Mock Trading` | `Disaster Recovery (DR)` | `Annexure 1, 2 & 3`
  - `March 13, 2023` | `Live Trading` | `Disaster Recovery (DR)` | `As per normal market timings`
  - `March 14, 2023` | `Live Trading` | `Disaster Recovery (DR)` | `As per normal market timings`
  - **`March 15, 2023`** | **`Live Trading`** | **`Primary site`** | **`As per normal market timings`**
- **Page 2 Corroboration:** Lease-line Extranet DR connections run strictly `March 11, 2023 to March 14, 2023`, with Connect2NSE/Extranet maintenance finishing `08:00 AM` on Wednesday `March 15, 2023` prior to the `08:45 AM` normal-schedule start.
- **Unchanged Scope:** `2023-03-11` (`weekend_closed`), `2023-03-13` (`DR`), `2023-03-14` (`DR`), and all 5 session time windows on `2023-03-15` remain unchanged.

---

## 3. Exact Corrected Records & Documentation Updates

### 3.1 `nse_2023_candidate_manifest.json` (`NSE/CMTR/55911` -> `2023-03-15`)

- `version_tag`: `"nse-cm-2023-candidate-v1"` -> `"nse-cm-2023-candidate-v2"`
- `notes`: updated top-level summary string to reference corrected `v2` (`2023-03-15` classified `Primary site PR per NSE/CMTR/55911`).
- `2023-03-15` session record (`session_type="normal"`, `is_open=True`, `verification_status="verified"`):
  - Window 1 (`block_deal`, `08:45:00`–`09:00:00`): `session_site` `"DR"` -> **`"PR"`**
  - Window 2 (`pre_open`, `09:00:00`–`09:08:00`): `session_site` `"DR"` -> **`"PR"`**
  - Window 3 (`normal`, `09:15:00`–`15:30:00`): `session_site` `"DR"` -> **`"PR"`**
  - Window 4 (`block_deal`, `14:05:00`–`14:20:00`): `session_site` `"DR"` -> **`"PR"`**
  - Window 5 (`post_close`, `15:40:00`–`16:00:00`): `session_site` `"DR"` -> **`"PR"`**
  - Record `notes`: `"Live trading from DR site as per normal market timings (2023-03-15)"` -> `"Live trading from Primary site (PR) as per normal market timings (2023-03-15)"`
- All 15 holidays, Bakri Id modification (`2023-06-28` -> `2023-06-29`), Muhurat (`2023-11-12`), `2023-03-11`/`13`/`14`, `NSE/CMTR/58291` DR dates, official source hashes (`bytes` and `source_sha256`), and publication/retrieval dates remained untouched.

### 3.2 `backend/app/services/calendar_ingestion.py` (Minimal Wrapper Parameter Forwarding)

- Exposed `replace_base_exchange_years: bool = False` on `ingest_candidate_manifest(...)` forwarding directly to `ingest_official_calendar_bundle(..., replace_base_exchange_years=replace_base_exchange_years)` so full single-year candidate revisions can link `base_version_seq=2` -> `parent_version_seq=2` without bypassing conflict/immutability guards (`default=False` preserves all existing callers).

### 3.3 Documentation Typo & Addendum Fixes

- [PHASE_4G2_STEP_4C_REPORT.md](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_STEP_4C_REPORT.md) (§4.2 table, `NSE/CMTR/61302`): corrected prose typo `Sat mock 2024-03-30` to **`Sat mock 2024-03-23`** with transparent inline correction note; `nse_2024_candidate_manifest.json` and database `v3` were left byte-for-byte unchanged (`2024-03-23` was already accurate in both).
- [PHASE_4G2_STEP_4D_REPORT.md](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_STEP_4D_REPORT.md): preserved all §1–§15 findings intact and appended a clearly labelled `## Step 4E Clarification Addendum (2026-12-20)`.

---

## 4. Before / After Manifest & Artifact Hashes

| Artifact / Snapshot | Before (Step 4C/4D) | After (Step 4E) |
| :--- | :--- | :--- |
| `nse_2023_candidate_manifest.json` (Disk File) | `40,821` B, `c7bdaf3bb572027a8ad522d6a04e4986a5de2a7e091258fdd88ee83f64bd6e6f` | `40,904` B, `09e6966c80ad27faf27e574b0c0761392a7c602f2bf0e8fdd6e3cc9a87312e54` |
| NSE 2023 Canonical `manifest_sha256` (`v2` vs `v5`) | `v2`: `ea6d5130deedb11928989d8217e6995e22addd1cc0be6ca709a9cf947f93be60` (unchanged in DB) | `v5`: `cbde44ff66ef304258aee804d8072d30cd8549672db6dc01b3a0d46ae5719ebb` |
| NSE 2023 Canonical `source_bundle_sha256` (`v2` vs `v5`) | `v2`: `0c7d924fe554dfc02f116f3444ae642e6e083136bdc12fc7cd4912332059d0ed` (unchanged in audit log) | `v5`: `b7677f7cc411cbe499a3b933b27d0fc210bdd4cad0b151d93d044e64446063aa` |
| `nse_2024_candidate_manifest.json` (Disk File & DB `v3`) | `61,072` B, `a20e3086f0c2503bc6841e5da5160045d1aa407d22433578bc2d4724b66defb7` / DB `9f3386e2...4aac87f` | **Identical / Untouched** |
| `nse_2025_candidate_manifest.json` (Disk File & DB `v4`) | `37,241` B, `b8d585772e56b12aca8886ef0bb55b6798af94ab3ded02624f1ce9da3af6042f` / DB `49a180d5...7ca57689` | **Identical / Untouched** |
| `calendar_ingestion.py` | `84,186` B, `48e8325eb51524723a6b3b4277f7fcb7671de67b24f4d8a0ed14ba4100b12365` | `84,298` B, `e2acf8545db01d84a6c501f9dcfbff342aeda41ffa60cd986a83bb5d91e76e74` |
| `test_calendar_nse_candidates.py` | `25,471` B, `1ffdd136c3b3d1dd5db2e0cb3ff843082540ce292ae5be293cb2256d9c128ced` | `25,693` B, `e9d0bbd1532483e7407e97171a4c828917fc516947ba99c026b7b7b2337c3f50` |
| `test_calendar_nse_step4d_verification.py` | `20,030` B, `8b91316d1a0c7ca53480af1e73c20de1d83d2cfb5dcd92322a1c8626ef652d4e` | `20,775` B, `b49fd52fee3f679abc159e4b2a5dbabd7e0eaaa32f60ad90035c2b946bc96599` |
| `test_calendar_nse_step4e_correction.py` | *(New in Step 4E)* | `20,590` B, `165ae245070efae14991e5f792185e037c2eaa86f5a895e1e7a7c4f3eae8f581` |

---

## 5. Immutable `v2` / `v3` / `v4` Preservation, `v5` Lineage & Active `v1` Proof

Queried directly from `data/legendquant.db` (`778,240` B, SHA-256 `2be6cbcb4bd007294df835f080aae6cb3b34f393917da9d902c4e1b1218f2b20`):

| `version_seq` | `version_tag` | `parent_version_seq` | Canonical `manifest_sha256` | `2023-03-15` Site | Runtime State |
| ---: | :--- | ---: | :--- | :---: | :--- |
| `1` | `cal-v1-initial-unverified-seed` | `NULL` | `bffd5d74d2dfd95c1c0228dace64aff25992469b1b7cdaa38379be40e48025d0` | *(Unverified)* | **ACTIVE** (`active_version_seq = 1`, `NSE=unverified`, `BSE=partial`) |
| `2` | `nse-cm-2023-candidate-v1` | `1` | `ea6d5130deedb11928989d8217e6995e22addd1cc0be6ca709a9cf947f93be60` | `["DR"]*5` (`1335d6ec-396e-4369-ae94-b5d6f956c1a3`) | **Inactive / Preserved Byte-Identical** |
| `3` | `nse-cm-2024-candidate-v1` | `1` | `9f3386e242e55446faf8d6c2e878c441f73f2c10e846bc2f057c1aebc4aac87f` | *(2024 only)* | **Inactive / Untouched** |
| `4` | `nse-cm-2025-candidate-v1` | `1` | `49a180d5ac1eba72b7116cfbdd6d1e837782f1914a8a0edd8481b7957ca57689` | *(2025 only)* | **Inactive / Untouched** |
| `5` | `nse-cm-2023-candidate-v2` | `2` | `cbde44ff66ef304258aee804d8072d30cd8549672db6dc01b3a0d46ae5719ebb` | `["PR"]*5` (`5c0c15cf-6349-4ee5-bb29-efc341783dde`, `supersedes_override_id = 1335d6ec...`) | **Inactive Candidate (`activate=False`)** |

- **Idempotency & Verification:** Repeated ingestion on `data/legendquant.db` with both `base_version_seq=2, replace_base_exchange_years=True` and default `base_version_seq=None` returned `version_seq=5, idempotent_reuse=True, activated=False`. `verify_candidate_snapshot(..., version_seq=5)` confirmed active `v1` unchanged (`active_version_seq_unchanged=1`), `cross_exchange_isolated=True`, `next_year_fail_closed=True`, `15` holidays, `1` special session, and `3` modified entries.
- **Database Integrity:** `PRAGMA integrity_check = [('ok',)]`, `PRAGMA foreign_key_check = []`, and all `13` immutability triggers active (`BEFORE UPDATE` / `BEFORE DELETE`).
- **Frozen Sample Dataset:** `data/sample/lqdemo_daily.csv` remains `2,227` B, SHA-256 `f99f2cc0379740a42178cfa56464ad95d6f900af83d5091a93831bfa63c53f09`.

---

## 6. Automated Test Results (After All Code, Manifest & Test Edits)

| Suite / Scope | Exact Command | Result |
| :--- | :--- | :--- |
| Step 4E Focused Tests | `.\.venv\Scripts\pytest.exe backend\tests\test_calendar_nse_step4e_correction.py -v --tb=short` | **2 passed, 1 warning in 2.27s** (`0` failed, `0` skipped) |
| Combined Calendar Regression Suite (8 modules) | `.\.venv\Scripts\pytest.exe backend\tests\test_calendar_nse_step4e_correction.py backend\tests\test_calendar_nse_step4d_verification.py backend\tests\test_calendar_nse_candidates.py backend\tests\test_calendar_ingestion.py backend\tests\test_calendar_registry.py backend\tests\test_calendar_api.py backend\tests\test_calendar_consumer_integration.py backend\tests\test_calendar_domain.py -v --tb=short` | **51 passed, 1 warning in 22.21s** (`0` failed, `0` skipped) |
| Full Backend Regression Suite | `.\.venv\Scripts\pytest.exe backend\tests -v --tb=short` | **200 passed, 1 warning in 42.10s** (`0` failed, `0` skipped) |

*(Warning noted: `StarletteDeprecationWarning` from `.venv\Lib\site-packages\fastapi\testclient.py:1` regarding `httpx`.)*

---

## 7. Git Status & Changed-File Inventory

- **Branch & HEAD:** `master` at `1be69cb2cfe2f27311a18389514757b1bb90aa92` (`git diff --check` exited `0`; zero staged files, zero commits, zero tags, zero pushes).
- **Step 4E Modified / Added Files:**
  - [nse_2023_candidate_manifest.json](file:///C:/Users/Lenovo/legendquant-ai/backend/app/market_data/calendars/nse_2023_candidate_manifest.json)
  - [calendar_ingestion.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/services/calendar_ingestion.py)
  - [test_calendar_nse_candidates.py](file:///C:/Users/Lenovo/legendquant-ai/backend/tests/test_calendar_nse_candidates.py)
  - [test_calendar_nse_step4d_verification.py](file:///C:/Users/Lenovo/legendquant-ai/backend/tests/test_calendar_nse_step4d_verification.py)
  - [test_calendar_nse_step4e_correction.py](file:///C:/Users/Lenovo/legendquant-ai/backend/tests/test_calendar_nse_step4e_correction.py)
  - [PHASE_4G2_STEP_4C_REPORT.md](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_STEP_4C_REPORT.md)
  - [PHASE_4G2_STEP_4D_REPORT.md](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_STEP_4D_REPORT.md)
  - [PHASE_4G2_STEP_4E_REPORT.md](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_STEP_4E_REPORT.md)
- **Untouched Candidate Manifests & Backups:** `nse_2024_candidate_manifest.json`, `nse_2025_candidate_manifest.json`, `legendquant_step4c_pre_backup.db`, `legendquant_step4e_pre_backup.db`, `data/sample/lqdemo_daily.csv`.

---

## 8. Remaining Scope & Explicit Stop Boundary

- **Candidate Status Only:** Corrected `v5` (`nse-cm-2023-candidate-v2`), `v3` (`nse-cm-2024-candidate-v1`), and `v4` (`nse-cm-2025-candidate-v1`) remain **inactive single-year candidates**.
- **Active Fail-Closed Registry Preserved:** `Registry v1` remains active (`NSE=unverified`, `BSE=partial`), keeping NSE `2026`, BSE `2023–2026`, and `2027+` fail closed.
- **Stop Point:** Step 4E is complete. Do not begin Step 4F, multi-year calendar consolidation, publication, activation, or Git checkpointing without explicit user approval.
