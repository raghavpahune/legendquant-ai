# PHASE 4G-2 STEP 4F-D — INDEPENDENT VERIFICATION OF STEP 4F-C CORRECTIONS

**Repository:** `C:\Users\Lenovo\legendquant-ai`  
**Branch:** `master`  
**Git HEAD:** `1be69cb2cfe2f27311a18389514757b1bb90aa92`  
**Alembic Revision:** `0007_phase4g2_calendar_registry (head)`  
**Active Runtime Registry:** `version_seq = 1` (`cal-v1-initial-unverified-seed`, **UNCHANGED**)  
**Audit Mode:** Strict **READ-ONLY** independent verification. Zero code, tests, manifests, database records, migrations, or Git state modified.

---

## FINAL DECISION: **`PASS`**

All three consolidation safety blockers identified in [PHASE_4G2_STEP_4F_REPORT.md](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_STEP_4F_REPORT.md) and corrected in [PHASE_4G2_STEP_4F_C_REPORT.md](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_STEP_4F_C_REPORT.md) are **independently verified fixed** via complete code inspection, isolated temporary-database adversarial probes (`scratch/step4fd_independent_audit.py`), and direct re-execution of all `204/204` backend tests (`0` failures, `0` skips). Only an intentional non-blocking storage trade-off from Limitation #4 remains documented below.

---

## 1. Baseline & Git State Verified

| Check | Independent Step 4F-D Observation |
| :--- | :--- |
| Repository & Branch | `C:\Users\Lenovo\legendquant-ai` (`master`) |
| Git HEAD & Tags | `1be69cb2cfe2f27311a18389514757b1bb90aa92`; tags `phase4a-baseline` .. `phase4g1b-risk-performance` unchanged |
| Alembic Current | `0007_phase4g2_calendar_registry (head)` |
| Git Staging / Diff Check | `git diff --cached --name-only` = empty; `git diff --check` = exit `0`; zero commits or pushes |
| Live DB (`data/legendquant.db`) | `778,240` B, SHA-256 `2be6cbcb4bd007294df835f080aae6cb3b34f393917da9d902c4e1b1218f2b20` (byte-identical pre/post) |
| Frozen Sample CSV (`lqdemo_daily.csv`) | `2,227` B, SHA-256 `f99f2cc0379740a42178cfa56464ad95d6f900af83d5091a93831bfa63c53f09` (byte-identical pre/post) |
| Active Registry (`v1`) | `version_seq = 1`, `cal-v1-initial-unverified-seed`, `bffd5d74d2dfd95c1c0228dace64aff25992469b1b7cdaa38379be40e48025d0` |
| Inactive Candidates (`v2`–`v5`) | `v2` (`nse-cm-2023-candidate-v1`, `ea6d5130...`); `v3` (`nse-cm-2024-candidate-v1`, `9f3386e2...`); `v4` (`nse-cm-2025-candidate-v1`, `49a180d5...`); `v5` (`nse-cm-2023-candidate-v2`, `cbde44ff...`, `parent=2`) |

### Implementation Files Audited Completely
- [calendar_ingestion.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/services/calendar_ingestion.py) (`2,041` lines, `85,557` B, SHA-256 `5b923d37cd3bc71791f6a35f8f58b70375055fff241eaec5967eafa7f69db2dc`) — untracked since Step 4A (`??`), verified directly line-by-line against Step 4F/4F-C diffs.
- [test_calendar_nse_step4fc_corrections.py](file:///C:/Users/Lenovo/legendquant-ai/backend/tests/test_calendar_nse_step4fc_corrections.py) (`576` lines, `26,402` B, SHA-256 `5edb71a96f21bca422efb98b67545a92772e6c9a28498822389e1f135fd611b3`).
- Tracked changes baseline (`git diff --stat`) remains strictly Steps 1A–3A/3B files (`calendar.py`, `tables.py`, `main.py`, consumers, Phase 1–4 tests), untouched by Step 4F-C or Step 4F-D.

---

## 2. Independent Verification by Blocker & Limitation

### Blocker #1 — Missing `RegistryUnavailableError` Import (`PASS`)
- **Code Inspection:** `RegistryUnavailableError` is imported directly from canonical module `app.market_data.calendar` (`lines 29–43`), while `app/market_data/calendar.py` imports nothing from `app/services/`.
- **Independent Probes (`step4fd_independent_audit.py` + Step 4F-C test):**
  - Clean Python subprocess import (`import app.services.calendar_ingestion as ci`) exited `0` (`ci.RegistryUnavailableError is RegistryUnavailableError`) with zero circular imports.
  - Post-flush `OperationalError` and `OSError` (injected via `_record_audit` after `ver_row`, coverage, overrides, and windows flushed) both rolled back all `6` registry tables + `state` cleanly (`_counts` unchanged) and re-raised `RegistryUnavailableError` with `__cause__` preserved (`exc.__cause__ is cause`).
  - Unrelated programming errors (`KeyError("probe_bug")` in Step 4F-D probe; `RuntimeError` in Step 4F-C test) propagated directly without being swallowed into `RegistryUnavailableError`, while rolling back the transaction cleanly.

### Blocker #2 — `replace_base_exchange_years=True` Stale-Date Carry-Forward (`PASS`)
- **Code Inspection (`calendar_ingestion.py` lines 1344–1402):** Confirmed exact carry-forward branching inside `if base_version_seq is not None:`:
  - `if key in ingested_ovr_map:` validates supersession / `replace_base_exchange_years=True` and sets `superseded_id_by_key[key] = prev_row.id`.
  - `elif not (replace_base_exchange_years and (exch, sdate.year) in ingested_groups): reused_links[key] = prev_row` preserves unaffected exchanges/years cleanly and preserves incremental addendum layering when `replace_base_exchange_years=False`, while dropping omitted dates inside an explicitly replaced `(exchange, year)`.
- **Independent Probes:**
  - Built multi-year + multi-exchange snapshot (`v1` `BSE` partial + `NSE 2024` + `NSE 2023` incl. `2023-03-11` / `2023-03-16`) in isolated temp DB, then replaced `(NSE, 2023)` omitting stale dates (`2023-03-11`, and separately `2023-03-16`).
  - Verified omitted dates were absent from the replaced `CalendarSnapshot.overrides` (`29` NSE 2023 overrides left cleanly, `2023-03-15` `PR`, Bakri Id `06-28`/`29`, and Muhurat `11-12` intact), all `32` `NSE 2024` overrides & all `34` `BSE` overrides/`4` `partial` years preserved verbatim, base versions immutable (`2023-03-11`/`16` intact in base), `replace_base_exchange_years=False` conflict protection unchanged, and mid-transaction rollback atomic across all 6 tables.

### Blocker #3 — Merged-State Idempotency, Provenance, Activation & Concurrency (`PASS`)
- **Order of Operations Inspection (`lines 1218–1490`):** Verified inside `immediate_session_scope` + `_acquire_write_lock`:
  1. Standalone pre-validation (`_validate_and_prepare_domain_records`, plus `_assert_version_activatable` early only if `base_version_seq is None`).
  2. Base merge (`if base_version_seq is not None:`) builds `effective_cov_list`, `reused_links`, `merged_overrides_for_validation`, and merged `(cov_by_exch, ovr_with_raw, manifest_sha256)`, followed by merged `_assert_version_activatable` when `activate=True`.
  3. `existing_tag` lookup checks merged `existing_tag.manifest_sha256 == manifest_sha256`, `parent_matches` (`base_version_seq is None or existing_tag.parent_version_seq == base_version_seq`), and `existing_bundle_sha == prepared.source_bundle_sha256` (or `None`).
  4. `dedupe_by_source_digest` checks merged `manifest_sha256`, `cand_bundle_sha == prepared.source_bundle_sha256`, and `(base_version_seq is None or candidate.parent_version_seq == base_version_seq)`.
  5. `_check_expected_active_and_tag` and inserts.
- **Independent Adversarial Verification:**
  - NSE-only retry & `NSE+BSE` merged retry against `v1` (same tag and new tag via `dedupe`) both returned `idempotent_reuse=True` with merged counts.
  - **Adversarial Mismatch Traps Confirmed Rejected (`CalendarConcurrencyError`):** (a) retrying an `NSE+BSE` merged tag with `base_version_seq=None` (missing BSE); (b) altering `NSE/CMTR/55911` payload (`2023-03-14` site); (c) altering zero-record corroborating document `NCL/CMPT/60343` `publication_date` (`manifest_sha256` unchanged, caught via `source_bundle_sha256`); (d) passing `activate=True` on retry of `NSE+BSE` `v1`-layered snapshot caught fail-closed with `CalendarCoverageError`.
  - Concurrent identical calls created `1` version (`idempotent_reuse` `[False, True]`); concurrent conflicting payloads under same tag created `1` winner and `1` `CalendarConcurrencyError`.

### Limitation #4 Audit (`PASS WITH KNOWN NON-BLOCKING STORAGE NOTE`)
- Verified in `step4fd_independent_audit.py` on merged `NSE 2023` over `NSE 2024 + BSE v1`: `CalendarRegistryAuditLog` `payload_json` recorded `"base_version_seq": 3`, `"carried_coverage_groups": ["BSE:2023", "BSE:2024", "BSE:2025", "BSE:2026", "NSE:2024", "NSE:2025", "NSE:2026"]`, `"coverage_count": 8`, `"override_count": 95`, and `"assessments"` length `1` (`2023`), clearly separating inherited coverage from newly ingested bundle assessments.
- Checked all `30/30` persisted `v5` rows in `data/legendquant.db` (`calendar_version_overrides`): every `v5` row points via `supersedes_override_id` to the exact `v2` `override_id` on the same `session_date` (zero crossed/broken links; duplicate unchanged override rows remain an accepted storage-isolation choice).

---

## 3. Independent Automated Test Verification

| Suite | Exact Command | Outcome |
| :--- | :--- | :--- |
| Step 4F-C Regression Tests | `.\.venv\Scripts\pytest.exe backend\tests\test_calendar_nse_step4fc_corrections.py -v --tb=short` | Exit `0`: **4 passed in 5.87s** (`0` failed, `0` skipped, `0` warnings) |
| Combined 9-Module Calendar Regression Suite | `.\.venv\Scripts\pytest.exe backend\tests\test_calendar_nse_step4fc_corrections.py backend\tests\test_calendar_nse_step4d_verification.py backend\tests\test_calendar_nse_step4e_correction.py backend\tests\test_calendar_nse_candidates.py backend\tests\test_calendar_ingestion.py backend\tests\test_calendar_registry.py backend\tests\test_calendar_api.py backend\tests\test_calendar_consumer_integration.py backend\tests\test_calendar_domain.py -v --tb=short` | Exit `0`: **55 passed, 1 warning in 32.61s** (`0` failed, `0` skipped) |
| Full Backend Regression Suite | `.\.venv\Scripts\pytest.exe backend\tests -v --tb=short` | Exit `0`: **204 passed, 1 warning in 57.08s** (`0` failed, `0` skipped) |

*(Warning noted: `StarletteDeprecationWarning` from `.venv\Lib\site-packages\fastapi\testclient.py:1` regarding `httpx`.)*

---

## 4. Critical Invariants, Security & Database Checksums

- **Production DB Unchanged:** [legendquant.db](file:///C:/Users/Lenovo/legendquant-ai/data/legendquant.db) remained `778,240` B, SHA-256 `2be6cbcb4bd007294df835f080aae6cb3b34f393917da9d902c4e1b1218f2b20` before and after all probes/tests (`PRAGMA integrity_check = [('ok',)]`, `PRAGMA foreign_key_check = []`, `13` triggers active, `active_version_seq = 1`, `v1`–`v5` hashes untouched, `v5` inactive).
- **Frozen Sample Dataset:** [lqdemo_daily.csv](file:///C:/Users/Lenovo/legendquant-ai/data/sample/lqdemo_daily.csv) remained `2,227` B, SHA-256 `f99f2cc0379740a42178cfa56464ad95d6f900af83d5091a93831bfa63c53f09`.
- **Fail-Closed & Live-Trading Guards:** `NSE 2026`, `BSE`, and `2027` fail closed (`CalendarCoverageError` / `UnverifiedCalendarHorizonError`), `SAMPLE` stays isolated, zero synthetic weekday fallback exists, and `live_order_routing_enabled()` returns `False`.
- **Security & Git Hygiene:** Zero secret/credential hits (`secret_scan hits: []`), zero staged files, `git diff --check` exit `0`, zero commits/tags/pushes, GLM workspace untouched.

---

## 5. Pass / Fail Matrix & Explicit Stop Point

| Audit Area | Classification | Independence Basis |
| :--- | :---: | :--- |
| 1. Baseline & Git State | **`PASS`** | Direct Git/Alembic/hash inspection |
| 2. Blocker #1 (`RegistryUnavailableError` import & wrapping) | **`PASS`** | Code read + subprocess + `KeyError`/`OperationalError`/`OSError` probes + pytest |
| 3. Blocker #2 (`replace_base_exchange_years` stale-date drop) | **`PASS`** | Code read + multi-exchange/year omitted-date probe + `False` regression + pytest |
| 4. Blocker #3 (post-merge idempotency, dedupe, provenance, concurrency) | **`PASS`** | Code read + unmerged mismatch/zero-record tamper/activate retry probes + pytest |
| 5. Limitation #4 (`base_version_seq` / `carried_coverage_groups` & `v5` links) | **`PASS`** | Merged audit payload probe + `30/30` live DB supersession link audit |
| 6. All Regression Suites (`55/55` calendar, `204/204` backend) | **`PASS`** | Executed directly in `.venv` |
| 7. DB Integrity, Fail-Closed, Live-Disabled & Git Security | **`PASS`** | Direct read-only SQLite, hash, secret, and Git checks |

**Verification Complete — Stopped prior to Step 4G.** Step 4F-C corrections are verified safe for Step 4G multi-year consolidation upon your explicit approval.
