# PHASE 4G-2 STEP 4F — INDEPENDENT `v5` VERIFICATION & INGESTION SAFETY AUDIT REPORT

**Repository:** `C:\Users\Lenovo\legendquant-ai`  
**Branch:** `master`  
**Git HEAD:** `1be69cb2cfe2f27311a18389514757b1bb90aa92`  
**Alembic Revision:** `0007_phase4g2_calendar_registry (head)`  
**Active Runtime Registry:** `version_seq = 1` (`cal-v1-initial-unverified-seed`, **UNCHANGED**)  
**Audit Guarantee:** Strict **READ-ONLY** audit against primary official source files, source code, and isolated temporary database copies in scratch. Zero production database records, manifests, source files, migrations, or Git state were modified.

---

## Executive Verdict & Readiness for Multi-Year Consolidation

- **`v5` (`nse-cm-2023-candidate-v2`) Content & Integrity:** **`PASS`** — Independently verified against `NSE/CMTR/55911` (`Primary site` on `2023-03-15`), all 5 official 2023 raw circulars, canonical `manifest_sha256`, `source_bundle_sha256`, `v2` immutability, `parent_version_seq = 2`, and `30/30` `supersedes_override_id` links.
- **`replace_base_exchange_years` & General Consolidation Readiness:** **`FAIL` (CONSOLIDATION BLOCKER IDENTIFIED — NO CODE MODIFIED IN STEP 4F)** — While `v2 -> v5` (identical 30 dates, single exchange-year) executed safely, independent code inspection and isolated temp-DB probes identified **three blockers/defects** in `backend/app/services/calendar_ingestion.py` that MUST be remediated before multi-year or multi-exchange consolidation using `base_version_seq` / `replace_base_exchange_years=True`.

---

## 1. Baseline & Git State Comparison vs Step 4E Report

| Item | Current Step 4F Observation | Step 4E Report Parity / Delta |
| :--- | :--- | :--- |
| Repository & Branch | `C:\Users\Lenovo\legendquant-ai` (`master`) | Exact match |
| Git HEAD | `1be69cb2cfe2f27311a18389514757b1bb90aa92` | Exact match |
| Git Tags | `phase4a-baseline`, `phase4b-minervini`, `phase4b-verified`, `phase4c-oneil-weinstein`, `phase4d-market-data`, `phase4e-data-manager`, `phase4f-research-engine`, `phase4g1a-corporate-actions`, `phase4g1b-risk-performance` | Unchanged (zero Step 4F tags) |
| Git Remotes | `origin  https://github.com/raghavpahune/legendquant-ai.git` | No pushes performed |
| Git `diff --check` & Status | Exit `0`; zero staged files; added only untracked [PHASE_4G2_STEP_4F_REPORT.md](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_STEP_4F_REPORT.md) | Expected read-only audit delta (`+1` report `.md` only) |
| Alembic Head | `0007_phase4g2_calendar_registry (head)` | Exact match |
| Live DB (`data/legendquant.db`) | `778,240` B, SHA-256 `2be6cbcb4bd007294df835f080aae6cb3b34f393917da9d902c4e1b1218f2b20` | Exact match (byte-identical before & after audit) |
| Frozen Sample CSV (`lqdemo_daily.csv`) | `2,227` B, SHA-256 `f99f2cc0379740a42178cfa56464ad95d6f900af83d5091a93831bfa63c53f09` | Exact match |
| Step 4C/4D/4E Reports & Code/Manifests | Verified byte-for-byte SHA-256 identical to Step 4E audit output | Zero unexpected edits; note Step 4E §6 logged pre-report `42.10s` vs final post-report `50.82s` / Step 4F `54.51s` (same `200` passing assertions) |

---

## 2. Independent Official-Source Verification (`v5` vs `NSE/CMTR/55911`)

Direct inspection of raw circular `NSE_CMTR_55911_pdf.pdf` (`150,113` B, SHA-256 `48be9e2530751f57fb6707f996eae9ad12af92c0c44a0be7ef38f1b33e452a98`, Ref `32/2023`, dated `2023-03-09`, `CAPITAL MARKET SEGMENT`, `https://nsearchives.nseindia.com/content/circulars/CMTR55911.pdf`) and independent SHA-256 verification of all 5 2023 official source files:

- **2023-03-11 (Sat):** `weekend_closed`, `is_open = False` (`Mock Trading`, DR). Matches manifest & `v5`.
- **2023-03-13 (Mon) & 2023-03-14 (Tue):** `normal`, `is_open = True`, all 5 windows classified `session_site = "DR"`. Matches manifest & `v5`.
- **2023-03-15 (Wed):** `normal`, `is_open = True`, official Page 1 table designates **`Live Trading | Primary site | As per normal market timings`** (Page 2 lease-line DR cutoff ends `March 14, 2023`; Connect2NSE window finishes `08:00 AM` on `March 15`). Independent window verification in [nse_2023_candidate_manifest.json](file:///C:/Users/Lenovo/legendquant-ai/backend/app/market_data/calendars/nse_2023_candidate_manifest.json) & persisted DB `v5`:
  1. `block_deal`: `08:45:00`–`09:00:00`, `session_site = "PR"`
  2. `pre_open`: `09:00:00`–`09:08:00`, `session_site = "PR"`
  3. `normal`: `09:15:00`–`15:30:00`, `session_site = "PR"`
  4. `block_deal`: `14:05:00`–`14:20:00`, `session_site = "PR"`
  5. `post_close`: `15:40:00`–`16:00:00`, `session_site = "PR"`
  - Record note: `"Live trading from Primary site (PR) as per normal market timings (2023-03-15)"`.
- **Independent Canonical Hash & Diff Check:**
  - `load_candidate_manifest_bundle(..., raw_artifacts_by_circular_id=raw_2023)` & `compute_calendar_manifest_sha256(...)` independently reproduced `v5` canonical `manifest_sha256` = `cbde44ff66ef304258aee804d8072d30cd8549672db6dc01b3a0d46ae5719ebb` and `source_bundle_sha256` = `b7677f7cc411cbe499a3b933b27d0fc210bdd4cad0b151d93d044e64446063aa`.
  - Side-by-side comparison of persisted DB snapshots `v2` vs `v5` across all `30` dates proved **`diff_dates == ['2023-03-15']`**: every other holiday, Muhurat session, Bakri Id modification, circular ID, source SHA-256, and window across all remaining 29 dates matched `v2` identically.

---

## 3. Immutable Registry `v1`–`v5` Verification Table

Queried strictly read-only (`sqlite3 mode=ro`) against [legendquant.db](file:///C:/Users/Lenovo/legendquant-ai/data/legendquant.db):

| `version_seq` | `version_tag` | `parent_version_seq` | Canonical `manifest_sha256` | `2023-03-15` Site | Status & Verification |
| ---: | :--- | ---: | :--- | :---: | :--- |
| `1` | `cal-v1-initial-unverified-seed` | `NULL` | `bffd5d74d2dfd95c1c0228dace64aff25992469b1b7cdaa38379be40e48025d0` | *(Unverified)* | **ACTIVE** (`NSE=unverified`, `BSE=partial` `2023–2026`, `0` complete years) |
| `2` | `nse-cm-2023-candidate-v1` | `1` | `ea6d5130deedb11928989d8217e6995e22addd1cc0be6ca709a9cf947f93be60` | `["DR"]*5` (`1335d6ec-396e-4369-ae94-b5d6f956c1a3`) | **Inactive / Preserved Original Failed Snapshot** |
| `3` | `nse-cm-2024-candidate-v1` | `1` | `9f3386e242e55446faf8d6c2e878c441f73f2c10e846bc2f057c1aebc4aac87f` | *(2024 only)* | **Inactive / Unchanged** |
| `4` | `nse-cm-2025-candidate-v1` | `1` | `49a180d5ac1eba72b7116cfbdd6d1e837782f1914a8a0edd8481b7957ca57689` | *(2025 only)* | **Inactive / Unchanged** |
| `5` | `nse-cm-2023-candidate-v2` | `2` | `cbde44ff66ef304258aee804d8072d30cd8549672db6dc01b3a0d46ae5719ebb` | `["PR"]*5` (`5c0c15cf-6349-4ee5-bb29-efc341783dde`, `supersedes=1335d6ec...`) | **Inactive / Corrected Candidate** |

- **Supersession & Audit Trail:** All `30/30` `calendar_version_overrides` rows in `v5` cleanly reference their corresponding `v2` `override_id` via `supersedes_override_id`. `calendar_registry_audit_logs` contains `5` entries (`1` `seed_initialized` + `4` `version_created`) and **zero** `version_activated` or `version_rollback` events.
- **Immutability Enforcement:** Verified all `13` SQLite `BEFORE UPDATE` / `BEFORE DELETE` triggers exist in `sqlite_master` and rejected `UPDATE` / `DELETE` across `v2`, `v5`, and `calendar_registry_state` on an isolated temporary DB copy.

---

## 4. Critical Audit: `replace_base_exchange_years` (`calendar_ingestion.py`)

Inspected every occurrence (`lines 1197, 1383, 1863, 1894` of [calendar_ingestion.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/services/calendar_ingestion.py)) and probed behavior in isolated temporary copies of `legendquant.db`:

| Audit Question | Observed Behavior / Evidence | Risk Level |
| :--- | :--- | :--- |
| What does `False` guarantee? | Rejects any override collision on an existing date (`exch`, `session_date`) in `base_version_seq` unless the base circular ID is listed in `supersedes_circular_ids` or the base row is `unverified` (`calendar_source_conflict`). Proven on `v2 -> conflicting v3`. | **Safe** |
| What does `True` replace on `base_version_seq`? | Allows superseding existing `(exchange, session_date)` intersections without requiring circular-level supersession metadata; replaces `(exchange, year)` rows in `exchange_calendar_coverage` (`line 1325`). | **Conditional (See Blocker #2)** |
| Can it delete/replace unrelated exchange-year records or `BSE`? | **No.** Unaffected `(exchange, year)` coverage rows (`line 1325`) and dates absent from `ingested_ovr_map` (`line 1396`) are carried read-only into the new version via `reused_links`. Proven on `base_version_seq=1`: all 4 `BSE` coverage rows (`partial`) and `34` `BSE` overrides stayed intact in `v1` and unchanged in the layered version. | **Safe** |
| Can it affect active `Registry v1` or bypass triggers? | **No.** Runs inside `immediate_session_scope`, inserts strictly under `next_seq`, leaves `v1`/`v2`/`v3`/`v4` rows immutable, and enforces `activate=False` inside `ingest_candidate_manifest` (and `_assert_version_activatable` if `activate=True`). | **Safe** |
| Is rollback atomic after mid-tx failure? | **SQLite rollback is atomic (`6/6` table counts unchanged when `_record_audit` raised `OSError` post-flush), HOWEVER exception re-wrapping raises `NameError`!** | **FAIL (Blocker #1)** |
| Does `replace_base_exchange_years=True` clean out removed dates inside a replaced year? | **No (`stale-date carry-forward bug`).** `line 1396` (`else: reused_links[key] = prev_row`) carries forward dates from the **same** replaced `(exchange, year)` if absent from the new manifest (proven: omitting `2023-03-11` carried stale `2023-03-11` into the new version). | **FAIL (Blocker #2)** |
| Is retry idempotent when layering onto a multi-exchange `base_version_seq`? | **Only on single-year matching scope (`v2 -> v5`); FAILS on multi-exchange base (`base_version_seq=1`).** `line 1244` compares `existing_tag.manifest_sha256` (merged `NSE+BSE` hash) against `prepared.manifest_sha256` (`NSE-only` hash) pre-merge, raising `CalendarConcurrencyError`. | **FAIL (Blocker #3)** |

---

## 5. Idempotency, Duplicate Safety & Concurrency Findings

Tested against isolated copies of `data/legendquant.db` inside scratch:
- **Re-ingesting `v5`:** Both `base_version_seq=2, replace_base_exchange_years=True` and `base_version_seq=None` returned `version_seq=5, idempotent_reuse=True, activated=False` with total version count unchanged (`5`).
- **Same Tag / Altered Payload:** Rejected fail closed with `CalendarConcurrencyError` (`already exists with different content/provenance`).
- **Concurrent Ingestion (`ThreadPoolExecutor`):** Concurrent same-tag calls serialized cleanly via `BEGIN IMMEDIATE` into `1` version creation (`idempotent_reuse=False`) + `1` reuse (`idempotent_reuse=True`); concurrent conflicting payloads produced `1` winner and `1` `CalendarConcurrencyError`.
- **Exception Wrapping Gap (Blocker #1):** At `calendar_ingestion.py` `line 1564`, `except (SQLAlchemyError, OSError)` attempts to raise `RegistryUnavailableError`, which is missing from module imports (`lines 29–43`), causing a `NameError` to escape instead of `RegistryUnavailableError`.

---

## 6. Isolation, Fail-Closed & Live-Trading Safeguards

Verified both read-only and on isolated DB copies:
- **`Registry v1` Active State:** `active_version_seq == 1` (`cal-v1-initial-unverified-seed`), `NSE=unverified` (`2024–2026`), `BSE=partial` (`2023–2026`), `0` complete years.
- **Fail-Closed Consumers:** `is_kolkata_trading_day(..., exchange='NSE')` and `load_versioned_exchange_calendar` on `BSE` raise `CalendarCoverageError`; `v5` raises `CalendarCoverageError` for `BSE` and `UnverifiedCalendarHorizonError` for `NSE 2026` and `2027`.
- **Synthetic `SAMPLE` & Live Trading:** `SyntheticSampleCalendarAdapter().is_trading_day("SAMPLE", date(2026, 1, 15))` returns `True` in strict isolation; `live_order_routing_enabled()` returns `False`.

---

## 7. Exact Automated Test Results

| Suite | Exact Command | Outcome |
| :--- | :--- | :--- |
| Required Calendar Suites (Step 4D, Step 4E, Candidate Ingestion, Ingestion Foundation, Registry, API, Consumers, Domain) | `.\.venv\Scripts\pytest.exe backend\tests\test_calendar_nse_step4d_verification.py backend\tests\test_calendar_nse_step4e_correction.py backend\tests\test_calendar_nse_candidates.py backend\tests\test_calendar_ingestion.py backend\tests\test_calendar_registry.py backend\tests\test_calendar_api.py backend\tests\test_calendar_consumer_integration.py backend\tests\test_calendar_domain.py -v --tb=short` | Exit `0`: **51 passed, 1 warning in 28.65s** (`0` failed, `0` skipped) |
| Full Backend Regression Suite | `.\.venv\Scripts\pytest.exe backend\tests -v --tb=short` | Exit `0`: **200 passed, 1 warning in 54.51s** (`0` failed, `0` skipped) |

*(Warning noted: `StarletteDeprecationWarning` in `.venv\Lib\site-packages\fastapi\testclient.py:1` regarding `httpx`.)*

---

## 8. Database & Artifact Checksum Comparison (Before & After Audit)

| Artifact | Pre-Audit SHA-256 (Bytes) | Post-Audit SHA-256 (Bytes) | Match |
| :--- | :--- | :--- | :---: |
| `data/legendquant.db` | `2be6cbcb4bd007294df835f080aae6cb3b34f393917da9d902c4e1b1218f2b20` (`778,240`) | `2be6cbcb4bd007294df835f080aae6cb3b34f393917da9d902c4e1b1218f2b20` (`778,240`) | **Yes** |
| `data/sample/lqdemo_daily.csv` | `f99f2cc0379740a42178cfa56464ad95d6f900af83d5091a93831bfa63c53f09` (`2,227`) | `f99f2cc0379740a42178cfa56464ad95d6f900af83d5091a93831bfa63c53f09` (`2,227`) | **Yes** |
| SQLite `integrity_check` / `foreign_key_check` / Triggers | `[('ok',)]` / `[]` / `13` triggers | `[('ok',)]` / `[]` / `13` triggers | **Yes** |

---

## 9. Defects, Limitations & Blockers Identified (Unmodified per Step 4F)

1. **BLOCKER #1 — Missing `RegistryUnavailableError` Import (`calendar_ingestion.py` lines 29–43 & 1564):** Catching `(SQLAlchemyError, OSError)` raises `NameError: name 'RegistryUnavailableError' is not defined` instead of `RegistryUnavailableError` (while SQLite `immediate_session_scope` still rolls back cleanly).
2. **BLOCKER #2 — `replace_base_exchange_years=True` Stale-Date Carry-Forward (`calendar_ingestion.py` lines 1378–1396):** `reused_links` carries forward un-mentioned `base_version_seq` overrides even inside an `(exchange, year)` that is in `ingested_groups`, preventing clean removal of erroneous overrides if replacing a year with fewer override dates.
3. **BLOCKER #3 — Pre-Merge `manifest_sha256` Idempotency Check (`calendar_ingestion.py` line 1244):** `existing_tag.manifest_sha256` (merged state) is compared against `prepared.manifest_sha256` (unmerged state) before running the `base_version_seq` merge, breaking idempotent retry whenever `base_version_seq` contributes additional `(exchange, year)` rows (e.g., `BSE` in `v1`).
4. **Limitation #4 — Storage Duplication & Partial Audit Detail:** Equal-date `v2 -> v5` replacement inserts `30` new override rows (29 duplicate-content + 1 changed) rather than reusing the 29 unchanged rows via link references, and `audit_extra["assessments"]` reflects ingested groups only while `coverage_count` reflects merged total.

---

## 10. Final Step 4F Area Classification Matrix

| Audit Area | Classification | Notes |
| :--- | :---: | :--- |
| 1. Baseline, Git State & Report Parity | **`PASS`** | Exact match with Step 4E hashes & HEAD |
| 2. Independent `v5` Verification (`NSE/CMTR/55911`) | **`PASS`** | All 5 `2023-03-15` windows `PR`; canonical hashes & `29/30` parity verified |
| 3. Immutable `v1`–`v5` Registry & Triggers Audit | **`PASS`** | `v1` active, `v2`–`v4` untouched, `v5` linked to `v2`, `13` triggers active |
| 4. `replace_base_exchange_years` & Consolidation Safety | **`FAIL`** | Safe for `v2 -> v5` (`30==30` dates), **blocked for general consolidation** by Blockers #1–#3 |
| 5. Idempotency, Duplicate Safety & Concurrency | **`PASS WITH LIMITATIONS`** | Passes for standalone & `v2 -> v5`; limited by Blocker #1 & Blocker #3 on multi-exchange retry |
| 6. Isolation, Fail-Closed & Live-Trading Guards | **`PASS`** | `v1` active, `BSE`/`NSE 2026`/`2027` fail closed, `SAMPLE` isolated, live routing `False` |
| 7. Automated Verification & Regression Suites | **`PASS`** | `51/51` focused + `200/200` full backend tests passed (`0` failed/skipped) |
| 8. Database & Artifact Checksum Integrity | **`PASS`** | `data/legendquant.db` & `lqdemo_daily.csv` unchanged pre/post audit |

---

## Stop Point

**Do NOT modify code, consolidate calendars, publish candidates, activate any version, or commit/push during Step 4F.** Await explicit user approval to fix Blockers #1–#3 before proceeding to Step 4G multi-year consolidation.
