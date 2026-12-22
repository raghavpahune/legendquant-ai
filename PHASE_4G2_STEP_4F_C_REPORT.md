# PHASE 4G-2 STEP 4F-C — CONSOLIDATION SAFETY CORRECTIONS REPORT

**Repository:** `C:\Users\Lenovo\legendquant-ai`  
**Branch:** `master`  
**Git HEAD:** `1be69cb2cfe2f27311a18389514757b1bb90aa92` (`docs(research): finalize open-source component audit and integration roadmap` — zero staging, commits, tags, or pushes performed)  
**Alembic Revision:** `0007_phase4g2_calendar_registry (head)`  
**Active Runtime Registry:** `version_seq = 1` (`cal-v1-initial-unverified-seed`, **UNCHANGED**)  
**Step 4F-C Outcome:** **COMPLETE — All three consolidation safety blockers fixed in [calendar_ingestion.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/services/calendar_ingestion.py), verified by new regression tests in [test_calendar_nse_step4fc_corrections.py](file:///C:/Users/Lenovo/legendquant-ai/backend/tests/test_calendar_nse_step4fc_corrections.py) and `204/204` passing backend tests (`0` failures, `0` skips). Production DB `v1`–`v5` unchanged.**

---

## 1. Baseline State (Verified Pre-Edit)

| Item | Observed Pre-Step-4F-C Baseline |
| :--- | :--- |
| Repository & Branch | `C:\Users\Lenovo\legendquant-ai` (`master`) |
| Git HEAD & Tags | `1be69cb2cfe2f27311a18389514757b1bb90aa92`; existing tags `phase4a-baseline` .. `phase4g1b-risk-performance` |
| Alembic Head | `0007_phase4g2_calendar_registry (head)` |
| Live DB (`data/legendquant.db`) | `778,240` B, SHA-256 `2be6cbcb4bd007294df835f080aae6cb3b34f393917da9d902c4e1b1218f2b20` |
| Active Version (`v1`) | `version_seq = 1`, `cal-v1-initial-unverified-seed`, `bffd5d74d2dfd95c1c0228dace64aff25992469b1b7cdaa38379be40e48025d0` |
| Preserved Inactive Versions (`v2`–`v5`) | `v2`: `ea6d5130...93be60`; `v3`: `9f3386e2...4aac87f`; `v4`: `49a180d5...7ca57689`; `v5`: `cbde44ff...5719ebb` |
| Frozen Dataset (`data/sample/lqdemo_daily.csv`) | `2,227` B, SHA-256 `f99f2cc0379740a42178cfa56464ad95d6f900af83d5091a93831bfa63c53f09` |
| `calendar_ingestion.py` (Before) | `84,298` B, SHA-256 `e2acf8545db01d84a6c501f9dcfbff342aeda41ffa60cd986a83bb5d91e76e74` |

---

## 2. Root Causes, Fixes Applied & Before/After Behaviour

### Blocker #1 — Missing `RegistryUnavailableError` Import ([calendar_ingestion.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/services/calendar_ingestion.py))
- **Root Cause:** `ingest_official_calendar_bundle` caught `(SQLAlchemyError, OSError)` and raised `RegistryUnavailableError(...) from exc`, while `RegistryUnavailableError` was missing from the `from app.market_data.calendar import (...)` block.
- **Fix:** Added `RegistryUnavailableError` to `from app.market_data.calendar import (...)` (canonical domain module; zero circular dependency verified in fresh subprocess).
- **Before vs. After:** Previously raised unhandled `NameError: name 'RegistryUnavailableError' is not defined` on post-flush DB/OS errors; now rolls back SQLite cleanly inside `immediate_session_scope` and raises `RegistryUnavailableError` with `__cause__` preserved (`__cause__ is original_exc`), without swallowing unrelated `RuntimeError`/programming bugs.

### Blocker #2 — Stale-Date Carry-Forward in `replace_base_exchange_years=True`
- **Root Cause:** Inside `if base_version_seq is not None:`, overrides absent from `ingested_ovr_map` fell through unconditionally to `else: reused_links[key] = prev_row`, carrying forward omitted base dates even inside an `(exchange, year)` present in `ingested_groups` (contradicting exchange-year replacement semantics).
- **Fix:** Narrowed fallback reuse to `elif not (replace_base_exchange_years and (exch, sdate.year) in ingested_groups): reused_links[key] = prev_row`.
- **Before vs. After:** Replacing `(NSE, 2023)` with a manifest omitting stale/erroneous dates (`2023-03-11`, `2023-03-16`) now omits those stale dates from the new version while keeping `replace_base_exchange_years=False` incremental layering unchanged, leaving `NSE 2024` and `BSE 2023–2026` untouched/preserved, and keeping base snapshots immutable.

### Blocker #3 — Pre-Merge Idempotency & Dedupe Hash Mismatch
- **Root Cause:** `existing_tag.manifest_sha256` (merged snapshot hash) was compared against `prepared.manifest_sha256` (unmerged bundle hash) *before* executing the `base_version_seq` merge, and `dedupe_by_source_digest` skipped `base_version_seq is not None` calls.
- **Fix:** Computed the `base_version_seq` merge and effective `(cov_by_exch, ovr_with_raw, manifest_sha256)` *inside* `immediate_session_scope` **before** checking `existing_tag` (including `parent_matches` and `existing_bundle_sha`) and `dedupe_by_source_digest` (scoped by `base_version_seq is None or candidate.parent_version_seq == base_version_seq`), and re-ran `_assert_version_activatable` on merged state when `activate=True` before idempotent return or insert.
- **Before vs. After:** Retrying identical `NSE+BSE` merged ingestion onto `v1` (with same `version_tag` or via `dedupe_by_source_digest` under a new tag) now returns `idempotent_reuse=True` with accurate merged `override_count`; retries with altered session payloads or altered document provenance (`source_url` or `document_title`) still fail closed with `CalendarConcurrencyError`; concurrent identical calls create `1` version (`idempotent_reuse` `[False, True]`) while concurrent conflicting calls yield `1` winner + `1` `CalendarConcurrencyError`.

### Limitation #4 Investigation (Duplicate Override Rows & Audit Assessments Scope)
1. **Duplicate-content override rows in replacement versions:** Investigated cleanly — not a correctness or provenance defect (immutable `v2` & `v5` remain isolated with explicit `supersedes_override_id` links and canonical `manifest_sha256` excludes `override_id`). Left unchanged to avoid touching storage design or weakening per-version provenance.
2. **Audit `assessments` vs. `coverage_count`:** Consistent design where `audit_extra["assessments"]` reflects documents evaluated in the current bundle while `coverage_count` reflects merged rows persisted in the new snapshot. Added minimal non-breaking keys `"base_version_seq": base_version_seq` and `"carried_coverage_groups": sorted(carried_coverage_groups)` to `CalendarRegistryAuditLog` `payload_json` so audit entries unambiguously identify carried vs. newly evaluated coverage.

---

## 3. Exact Files Changed & Hashes

| Artifact | Purpose | Size (B) | SHA-256 |
| :--- | :--- | ---: | :--- |
| [calendar_ingestion.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/services/calendar_ingestion.py) | Fixed Blockers #1–#3 + added `base_version_seq` / `carried_coverage_groups` audit metadata | 85,557 | `5b923d37cd3bc71791f6a35f8f58b70375055fff241eaec5967eafa7f69db2dc` |
| [test_calendar_nse_step4fc_corrections.py](file:///C:/Users/Lenovo/legendquant-ai/backend/tests/test_calendar_nse_step4fc_corrections.py) | New Step 4F-C regression suite covering Blockers #1–#3, Limitation #4 audit keys, rollback, concurrency, & fail-closed DB invariants | 26,402 | `5edb71a96f21bca422efb98b67545a92772e6c9a28498822389e1f135fd611b3` |
| [PHASE_4G2_STEP_4F_C_REPORT.md](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_STEP_4F_C_REPORT.md) | Step 4F-C verification and implementation report | *(this doc)* | — |

---

## 4. Regression Tests, Database Integrity & Security Checks

| Check / Suite | Exact Command | Result |
| :--- | :--- | :--- |
| Step 4F-C Focused Regression | `.\.venv\Scripts\pytest.exe backend\tests\test_calendar_nse_step4fc_corrections.py -v --tb=short` | Exit `0`: **4 passed in 5.84s** (`0` failed, `0` skipped, `0` warnings) |
| Combined 9-Module Calendar Suite (Step 4F-C, Step 4D, Step 4E, Candidates, Ingestion, Registry, API, Consumers, Domain) | `.\.venv\Scripts\pytest.exe backend\tests\test_calendar_nse_step4fc_corrections.py backend\tests\test_calendar_nse_step4d_verification.py backend\tests\test_calendar_nse_step4e_correction.py backend\tests\test_calendar_nse_candidates.py backend\tests\test_calendar_ingestion.py backend\tests\test_calendar_registry.py backend\tests\test_calendar_api.py backend\tests\test_calendar_consumer_integration.py backend\tests\test_calendar_domain.py -v --tb=short` | Exit `0`: **55 passed, 1 warning in 30.88s** (`0` failed, `0` skipped) |
| Full Backend Regression Suite | `.\.venv\Scripts\pytest.exe backend\tests -v --tb=short` | Exit `0`: **204 passed, 1 warning in 59.80s** (`0` failed, `0` skipped) |
| DB Integrity, FKs & Triggers | Read-only check on `data/legendquant.db` | `PRAGMA integrity_check = [('ok',)]`; `PRAGMA foreign_key_check = []`; `13` triggers active; `active_version_seq = 1`; `v1`–`v5` hashes unchanged |
| DB & Frozen CSV Checksums | `data/legendquant.db` / `data/sample/lqdemo_daily.csv` | `778,240` B (`2be6cbcb4bd007294df835f080aae6cb3b34f393917da9d902c4e1b1218f2b20`) / `2,227` B (`f99f2cc0379740a42178cfa56464ad95d6f900af83d5091a93831bfa63c53f09`) — byte-identical |
| Secret Scan & Diff Check | Secret regex scan on changed files + `git diff --check` | Zero secrets found (`hits: []`); `git diff --check` exited `0`; zero commits/tags/pushes |

*(Warning noted: `StarletteDeprecationWarning` in `.venv\Lib\site-packages\fastapi\testclient.py:1` regarding `httpx`.)*

---

## 5. Remaining Limitations, Risks & Stop Boundary

- **Remaining Known Limitation:** Full exchange-year replacements still create fresh `exchange_session_overrides` rows linked via `supersedes_override_id` rather than sharing duplicate unchanged rows by UUID across candidate revisions (accepted to preserve clean version-scoped attribution and immutability).
- **Consolidation Not Started:** Active runtime registry remains `v1` (`NSE=unverified`, `BSE=partial`), `v2`–`v5` remain isolated inactive single-year candidates, NSE `2026` / BSE `2023–2026` / `2027+` fail closed, `SAMPLE` stays isolated, and live trading remains permanently disabled.
- **Stop Point:** Corrective work and verification are complete. Awaiting explicit user approval before starting **Step 4G** multi-year consolidation.
