# PHASE 4G-2 — STEP 4K-A INDEPENDENT AUDIT REPORT

**Repository:** `C:\Users\Lenovo\legendquant-ai` (Antigravity Workspace Only — Separate GLM workspace `/home/z/my-project/legendquant-ai` untouched)  
**Branch / HEAD:** `master` / `1be69cb2cfe2f27311a18389514757b1bb90aa92`  
**Audited Target Report:** [PHASE_4G2_STEP_4K_A_REPORT.md](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_STEP_4K_A_REPORT.md)  
**Audit Date (`IST`):** `2026-12-21`  
**Audit Mode:** Strictly **READ-ONLY** (Zero source, test, manifest, DB, migration, frozen-data, scratch-script, or Git mutations; no candidate activation; `Step 4K-B` not started)

---

## 1. Executive Verdict

### Final Verdict: **`FAIL`** *(Deliverable Report Overwritten on Disk — Underlying Technical Step 4K-A Artifacts Verified)*

Independent read-only inspection reveals a sharp split between the **deliverable report file on disk** and the **underlying technical Step 4K-A deliverables**:

1. **Blocking Deliverable Integrity Failure (`FAIL-4KA-01`, Critical):** As currently stored on disk (`mtime 2026-12-21T12:10:33`, `1,406` B, `28` lines, SHA-256 `2eb4b04943bbf469240ebace06471a79ae824ca67e1d8c6b5f0ce93ddaebc1f5`), [PHASE_4G2_STEP_4K_A_REPORT.md](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_STEP_4K_A_REPORT.md) does **not** contain the Step 4K-A implementation and verification report — it contains the 28-line Step 4K-A Independent Audit prompt (overwritten when that prompt was entered while the file was active in the editor at `12:10:33+05:30`). Because this audit is strictly read-only, the audit left [PHASE_4G2_STEP_4K_A_REPORT.md](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_STEP_4K_A_REPORT.md) untouched. Every claim originally drafted in the prior `30,129`-B report (`SHA-256 9e05701f4372c5f7cc8d36cdd503cca1e7b8ac398b46fcd9de89db024a3f3e9e`, observed in earlier session logs) is **unverifiable against the file currently on disk** until that report is restored.
2. **Underlying Technical Implementation (`Audits A–G` on manifests, notices, DB `v7–v10`, parity, tests): Independently Verified (`PASS WITH NOTES`):**
   - All three BSE Equity candidate manifests (`2023`, `2024`, `2025`), all `46/46` primary BSE HTML notices (`0` SHA-256 mismatches, `0` URL violations), complete pre/post DB reconciliation (`v1..v6` byte/row-identical, `v1` active, `v6..v10` inactive), consolidated `v10` (`193` overrides, `100%` daily and normal-window parity with NSE `2023–2025`, `NSE 2026 = unverified`, `BSE 2026 = partial`), and full backend test suite (**`210 passed, 0 failed, 0 skipped`**) independently pass verification.
   - Four non-activation technical/test observations were identified (`MOD-4KA-01` single-year `v7..v9` activation gap in `_assert_version_activatable`, `MIN-4KA-01` implicit baseline timings on `bse_2023` DR/PR notices & unarchived referenced notice `20251211-75`, and `MIN-4KA-02` machine-local scratch fallback path in `test_calendar_bse_step4ka.py:L170` + `176`-row `exchange_session_overrides` duplication on `v10`).

### Independently Verified Facts vs. Unverified Report Claims

| Subject | Directly Reproduced on Current Disk Artifacts? | Audit Evidence & Qualification |
|---|---|---|
| [PHASE_4G2_STEP_4K_A_REPORT.md](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_STEP_4K_A_REPORT.md) content & `9e05701f...` hash | **NO (`FAIL-4KA-01`)** | On disk currently: `1,406` B, SHA-256 `2eb4b049...` containing the 28-line audit request. Prior `30,129`-B content existed before `12:10:33` per session transcript only and cannot pass on-disk deliverable verification. |
| Three BSE manifests (`2023–2025`) + SHA-256 + schema validation | **YES (Verified)** | Recomputed bytes, file hashes, canonical `manifest_sha256`, `source_bundle_sha256`, URL checks, disjoint weekend/holiday sets directly via `load_candidate_manifest_bundle`. |
| `46/46` Primary BSE HTML notices vs. manifest records | **YES (Verified w/ `MIN-4KA-01`)** | Extracted all `46` `.html` files directly with stdlib `HTMLParser`; verified `46/46` hashes, tables, Muhurat (`12h` clocks), Budget, split `PR->DR`, supersessions, and Commodity/EGR exclusions. Noted external `.zip`/PDF annexures, `20251211-75` unarchived, and `"Normal Market Timings"` baseline usage. |
| Pre- vs. Post-DB (`v1..v6` untouched; `v7..v10` inactive; `20` non-cal tables `0` diffs) | **YES (Verified)** | Read-only SQLite row/content diff between `scratch/legendquant_step4ka_pre_backup.db` (`954,368` B) and [data/legendquant.db](file:///C:/Users/Lenovo/legendquant-ai/data/legendquant.db) (`1,388,544` B). |
| Consolidated `v10` (`193` overrides, `100%` NSE/BSE `2023–2025` parity, `2026`/`2027` guards) | **YES (Verified)** | Independently checked all `1,096` dates (`2023–2025`) and `2026`/`2027` probes against `v10` snapshot in an isolated temp clone; blocked `activate_calendar_version(..., target_version_seq=10)` confirmed; standalone `v7..v9` activation gap documented (`MOD-4KA-01`). |
| Test runs (`4/4` Step 4K-A standalone; `61/61` calendar tests; `210/210` full backend) | **YES (Verified)** | Executed `test_calendar_bse_step4ka.py` standalone (`4 passed, 8.63s`) and full `backend/tests` (`210 passed, 125.51s`, `1` `StarletteDeprecationWarning`) cleanly after `12:10:33` with `legendquant.db` hash unchanged (`84f4c1db...`). |
| Step 4J Open Findings (`AUD-MAJ-01..03`, `AUD-MIN-01..03`) remain open | **YES (Verified)** | Reproduced `AUD-MAJ-01` live on `v1`, confirmed `backtests.py` (`AUD-MAJ-02`) and research response/market-data schemas (`AUD-MAJ-03`) remain untouched. |

---

## 2. Manifest-by-Manifest Findings (`Audit A`)

All three manifests were inspected structurally and executed through `load_candidate_manifest_bundle(..., raw_artifacts_by_circular_id=raw_by_cid)` (`calendar_ingestion.py`) against the `46` raw BSE `.html` files on scratch disk:

| Check | `BSE 2023` | `BSE 2024` | `BSE 2025` |
|---|---|---|---|
| **File Path** | [bse_2023_candidate_manifest.json](file:///C:/Users/Lenovo/legendquant-ai/backend/app/market_data/calendars/bse_2023_candidate_manifest.json) | [bse_2024_candidate_manifest.json](file:///C:/Users/Lenovo/legendquant-ai/backend/app/market_data/calendars/bse_2024_candidate_manifest.json) | [bse_2025_candidate_manifest.json](file:///C:/Users/Lenovo/legendquant-ai/backend/app/market_data/calendars/bse_2025_candidate_manifest.json) |
| **File Size & SHA-256** | `49,390` B / `b78449c50f229f97a710f7a8cc728ebcd4c4954476c709518936e76706c7d5cd` | `75,986` B / `3d9ff7f2064c137060f51b9570fd0604c42a3cf34e8777925c48abb4e0af3e9f` | `49,675` B / `48daf967a1cfa167680a99f40cf98779bab14291f57522eea62c4e197b074894` |
| **`version_tag` / Schema** | `bse-eq-2023-candidate-v1` / `1.0` | `bse-eq-2024-candidate-v1` / `1.0` | `bse-eq-2025-candidate-v1` / `1.0` |
| **Recomputed `manifest_sha256`** | `d7f82958a699bd33ba8c9f53a69e1073ddaaf3dc333b2212d9dc94d146841042` | `538664042bf5fc299e4b5020101901df17540db7d9a1c96c925eadc3fc520ce3` | `01ca789eb18b385c060e9533096e771e1339ebe5ae7a298864caf344aa09af6c` |
| **Recomputed `source_bundle_sha256`** | `0a8bccbd0f8ab08814a7a35536d019bf04408dd1155f061414df110ea2fc8b6b` | `f0127d4c088f6ffcbf102481773dba2e2845ae7da1e7c235536290c412b56c4f` | `59f7db196cab7afc32332a3764d25b6f1458ff33f1a0fd57e8e7cd4653ac8050` |
| **Source Docs (`46` Unique)** | `11` (`0` conflicts) | `21` (`2` superseded) | `14` (`0` conflicts) |
| **Host Validation (`bseindia.com`)** | `11/11` `beta.bseindia.com` valid | `21/21` `beta.bseindia.com` valid | `14/14` `beta.bseindia.com` valid |
| **Trading / Weekend Holidays** | `15` weekdays / `3` weekends (disjoint) | `16` weekdays / `5` weekends (disjoint) | `13` weekdays / `4` weekends (disjoint) |
| **Special Sessions / Modified** | `1` (`2023-11-12` Muhurat) / `3` | `4` (`Jan 20`, `Mar 02`, `May 18`, `Nov 01`) / `5` | `2` (`Feb 01` Budget, `Oct 21` Muhurat) / `1` |
| **Resolved DB Overrides** | `28` | `33` | `27` |
| **Superseded Notices (`records=[]`)** | `0` | `2` (`20231228-43`, `20240424-5`) | `0` |
| **Commodity/EGR Exclusions** | N/A | Strict (`2024-04-17` & `2024-06-17` kept closed for Equity) | N/A |
| **Coverage Span & Open/Closed** | `2023-01-01..2023-12-31` -> **`246` open / `119` closed** | `2024-01-01..2024-12-31` -> **`249` open / `117` closed** *(leap)* | `2025-01-01..2025-12-31` -> **`249` open / `116` closed** |

### Manifest Audit Observations
- **Pass Points:** Explicit `NORMAL` windows exist on every open override (`PR` or `DR` site); `weekend_closed` records stay cleanly separated in `weekend_holidays`; `2023-06-28 -> 2023-06-29` Bakri Eid shift (`20230627-2` superseding `20221208-31`) restores `2023-06-28` as open; Muhurat placeholders in annual notices are superseded cleanly by notice-specific circulars; DR ranges (`2023-12-28 onwards`, `2025-12-26..30`) do **not** leak onto Dec 30–31 / Dec 27–28 weekends.
- **Minor Nuance (`MIN-4KA-01`):** `bse_2023` DR/PR notices (`20230627-2`, `20230429-3`, `20231223-1`, `20231228-1`) and `bse_2024` DR/PR notices (`20240416-1`, `20240417-2`, `20240426-3`, `20240613-6`, `20241218-54`) say `"Normal Market Timings"` (or resume PR without printing clocks) and are populated from BSE's regular 6-window Equity schedule (`08:45–09:00`, `09:00–09:15`, `09:15–15:30`, `14:05–14:20`, `15:30–15:40`, `15:40–16:00`, printed in full in `20241223-12`). Whereas `bse_2024` explicitly disclosed `20240119-37` regular-timings fallback inside `unresolved_evidence`, `bse_2023` (`unresolved_evidence`) did not explicitly note that `2023`'s regular Equity clocks originate from the baseline/`20241223-12` schedule rather than a 2023-vintage notice printing `09:15–15:30`.

---

## 3. Official BSE Primary Evidence Verification (`Audit B`)

Inspected `C:\Users\Lenovo\.gemini\antigravity\brain\ff5712c5-68f1-4ee6-9c45-8bfc7deb05c6\scratch\official_docs_step4i\bse_notices\` and re-parsed all **`46/46`** raw HTML files directly with Python's stdlib `HTMLParser`:

- **Cryptographic File Parity:** All `46` claimed HTML notices exist on scratch disk (`11` in `2023`, `21` in `2024`, `14` in `2025`, `46` unique IDs). Every recomputed SHA-256 and byte count matched `bse_notices_summary.json["bse"]` and the manifests (`0` mismatches).
- **Direct Content Verification (Beyond HTTP 200):**
  - **Annual Schedules:** `20221208-31` (`2023`: `15` weekdays incl. original Jun 28 + `4` weekends incl. `*Nov 12`), `20231212-40` (`2024`: `14` weekdays incl. `*Nov 01` + `5` weekends), and `20241213-30` (`2025`: `14` weekdays incl. `*Oct 21` + `4` weekends) match every holiday date and festival name in the manifests.
  - **Bakri Id Shift (`2023`):** `20230627-2` explicitly shifts `June 28, 2023 -> June 29, 2023` citing Maharashtra GAD notification (`2023-06-26`); `20230627-4` clarifies derivatives expiry without altering Equity cash dates.
  - **Muhurat Timings (`2023`, `2024`, `2025`):** Notice bodies print 12-hour/dot formats (`05:45 pm–06.00 pm`, `06:00 pm–06:15 pm`, `06:15 pm–07:15 pm`, etc. in `20231027-40`; `05:30 pm–05.45 pm`, `06:00 pm–07:00 pm` in `20241019-1`; `01:15 pm–01.30 pm`, `01:45 pm–02:45 pm` in `20250922-21`). Converted 24-hour IST windows in the manifests match all three notice tables exactly.
  - **Budget `2025-02-01` & Split `PR->DR` Saturdays (`2024-03-02`, `2024-05-18`):** `20241223-12` explicitly prints the full 6-window regular Equity live session (`08:45–09:00`, `09:00–09:15`, `09:15–15:30`, `14:05–14:20`, `15:30–15:40`, `15:40–16:00`); `20240214-20` (confirmed by `20240302-3`) and `20240507-18` match every split `PR` (`09:15–10:00`) -> `DR` (`11:15–11:30`, `11:30–12:30`, `12:30–12:40`, `12:40–12:50`) window.
  - **Withdrawn / Deferred / Election Notices (`2024`):** `20231228-43` (split `2024-01-20` PR->DR) is genuinely superseded (`records=[]`) by `20240119-37` (`"as per regular timings ... from its primary site (PR)"`); `20240424-5` (Apr 29–30 DR) is genuinely deferred/superseded (`records=[]`) by `20240426-3` (`PR`); `20240119-39` (`2024-01-22`), `20240408-25` (`2024-05-20`), and `20241108-19` (`2024-11-20`) match the HTML closure notices verbatim.
  - **Commodity/EGR-Only Evenings (`2024-04-17`, `2024-06-17`):** `20240417-2` literally states `Wednesday, April 17 2024 (only commodity derivatives and EGR)` -> `Thursday, April 18, 2024 (All Segments)`, and `20240613-6` literally states `Monday, 17th June 2024 (Commodity Derivatives and EGR) Second session` -> `18th–19th June 2024 (All segments)`. Keeping Equity closed on `2024-04-17` & `2024-06-17` matches the HTML source text.
  - **Saturday Mock Drills & Unarchived Cross-Reference (`MIN-4KA-01`):** `20230429-3` explicitly schedules a May 06, 2023 mock (`weekend_closed`), `20250329-1/2` covers a March 29, 2025 DR->PR Saturday mock (`weekend_closed`), and `20251213-1/2` records Saturday Dec 13, 2025 alternate-venue invocation & BSE Equity resumption citing notice `20251211-75` (`2025-12-11`). Note: `20251211-75` itself was **not** downloaded in `bse_notices/` (`[]`), though Saturday Dec 13 non-live status is corroborated by Step 4I's `NSE/CMTR/71767` and `20251213-1/2`.
  - **Disclosed Non-Blocking Attachments (`AUD-MIN-02`):** HTML pages reference external `.zip` connection annexures (`Annexure_EQ.zip`, `Annexure_CDX.zip`, etc.), `GazetteSearchaspx__2__230627_105509.pdf`, `thereof.pdf`, and `Framework.pdf` that are not separately archived; all manifest `unresolved_evidence` arrays disclose this honestly.

---

## 4. Database Before/After Reconciliation (`Audit C`)

Opened both SQLite databases strictly read-only (`?mode=ro`, `uri=True`) and compared every user table, row, trigger, constraint, and pragma:

- **Pre-Change Backup:** `C:\Users\Lenovo\.gemini\antigravity\brain\ff5712c5-68f1-4ee6-9c45-8bfc7deb05c6\scratch\legendquant_step4ka_pre_backup.db` (`954,368` B, SHA-256 `3022442a3a62c8da0093a30e8981f8e4fad1cb373e616225736eceb66f644870`).
- **Post-Change Runtime DB:** [data/legendquant.db](file:///C:/Users/Lenovo/legendquant-ai/data/legendquant.db) (`1,388,544` B, SHA-256 `84f4c1db08df44fc1f03b9bb59efdcfd344c4814bce5179c015560739985e432`).
- **Structural & Integrity Checks:** Both pre and post DBs returned `PRAGMA integrity_check = [('ok',)]`, `PRAGMA foreign_key_check = []`, `alembic_version = [('0007_phase4g2_calendar_registry',)]`, and **`13` identical SQLite immutability triggers**.

### Row-Count & Content Diff Across All `27` SQLite Tables

| Table | Pre (`Backup`) | Post (`Live DB`) | Delta | Content Reconciliation Verdict |
|---|---:|---:|---:|---|
| **20 Non-Calendar Tables** (`accounts`, `alembic_version`, `audit_logs`, `candles`, `corporate_actions`, `daily_risk_*`, `executions`, `instrument_symbol_mappings`, `instruments`, `journal_entries`, `market_data_ingestion_logs`, `orders`, `position_corporate_actions`, `positions`, `research_runs`, `risk_decisions`, `risk_limits`, `signals`, `strategy_definitions`) | Identical | Identical | **`0`** | **100% row- and value-identical** (`0` mutations) |
| `calendar_registry_state` | `1` | `1` | `0` | Exact match: `(1, 1, 'alembic_0007_seed', '2026-12-20 07:30:00.000000', 'Initial migration 0007 seed (NSE unverified, BSE partial)')` |
| `calendar_registry_versions` | `6` | `10` | **`+4`** | `v1..v6` exact match; added `v7`, `v8`, `v9`, `v10` |
| `exchange_calendar_coverage` | `19` | `30` | **`+11`** | `v1..v6` exact match; added `v7` (`1`), `v8` (`1`), `v9` (`1`), `v10` (`8`) |
| `calendar_version_overrides` | `274` | `555` | **`+281`** | `v1..v6` exact match; added `v7` (`28`) + `v8` (`33`) + `v9` (`27`) + `v10` (`193`) |
| `exchange_session_overrides` | `240` | `416` | **`+176`** | All `240` pre-existing rows unchanged; `88` created for `v7..v9` + `88` new duplicate rows inserted for `v10`'s BSE `2023–2025` overrides (`MIN-4KA-02`) |
| `exchange_session_windows` | `334` | `680` | **`+346`** | All `334` pre-existing rows unchanged; added windows for `v7..v10`'s `176` new overrides |
| `calendar_registry_audit_logs` | `6` | `10` | **`+4`** | Pre-existing `6` logs unchanged; added `4` `version_created` logs (`v7..v10`) |

---

## 5. `v1–v10` Registry Verification (`Audit C` & Immutability)

All `10` versions in [data/legendquant.db](file:///C:/Users/Lenovo/legendquant-ai/data/legendquant.db) passed `load_calendar_snapshot(verify_manifest=True)` and independent recomputation of `compute_calendar_manifest_sha256` directly from DB rows:

| `seq` | `version_tag` | `parent` | `created_by` | State | `source_summary` / Override Count | DB Recomputed `manifest_sha256` (`Match`) |
|---:|---|---:|---|---|---|---|
| `1` | `cal-v1-initial-unverified-seed` | `None` | — | **ACTIVE** | `NSE: unverified \| BSE: partial (7 HTTP-200 Equity/General notices)` (`34` ovr) | `bffd5d74d2dfd95c1c0228dace64aff25992469b1b7cdaa38379be40e48025d0` |
| `2` | `nse-cm-2023-candidate-v1` | `1` | — | Inactive | `official_ingestion (5 docs)` (`30` ovr) | `ea6d5130deedb11928989d8217e6995e22addd1cc0be6ca709a9cf947f93be60` |
| `3` | `nse-cm-2024-candidate-v1` | `1` | — | Inactive | `official_ingestion (17 docs)` (`32` ovr) | `9f3386e242e55446faf8d6c2e878c441f73f2c10e846bc2f057c1aebc4aac87f` |
| `4` | `nse-cm-2025-candidate-v1` | `1` | — | Inactive | `official_ingestion (6 docs)` (`26` ovr) | `49a180d5ac1eba72b7116cfbdd6d1e837782f1914a8a0edd8481b7957ca57689` |
| `5` | `nse-cm-2023-candidate-v2` | `2` | — | Inactive | `official_ingestion (5 docs)` (`30` ovr) | `cbde44ff66ef304258aee804d8072d30cd8549672db6dc01b3a0d46ae5719ebb` |
| `6` | `nse-cm-2023-2025-consolidated-v1` | `1` | — | Inactive | `official_ingestion (28 docs)` (`122` ovr) | `276c4017376964a719cd3df0379c9b3769c871e9584b25a215b317a821aad1c4` |
| `7` | `bse-eq-2023-candidate-v1` | `1` | `step4ka_bse_candidate_ingestion` | **Inactive** | `official_ingestion (11 docs)` (`28` ovr; audit `7836844e...`) | `d7f82958a699bd33ba8c9f53a69e1073ddaaf3dc333b2212d9dc94d146841042` |
| `8` | `bse-eq-2024-candidate-v1` | `1` | `step4ka_bse_candidate_ingestion` | **Inactive** | `official_ingestion (21 docs)` (`33` ovr; audit `27766366...`) | `538664042bf5fc299e4b5020101901df17540db7d9a1c96c925eadc3fc520ce3` |
| `9` | `bse-eq-2025-candidate-v1` | `1` | `step4ka_bse_candidate_ingestion` | **Inactive** | `official_ingestion (14 docs)` (`27` ovr; audit `fc9931ed...`) | `01ca789eb18b385c060e9533096e771e1339ebe5ae7a298864caf344aa09af6c` |
| `10` | `nse-bse-2023-2025-consolidated-v1` | `6` | `step4ka_dual_exchange_consolidation` | **Inactive** | `official_ingestion (46 docs)` (`193` ovr; audit `7cb0dc05-589a-42e7-b358-00c967eed248`) | `221de7980fa60ec9cd6f6f0c13cf6ecfbc0991de4bda545a6b4304fcefb4ffc9` |

**Activation-Guard Finding (`MOD-4KA-01`):** In isolated temporary clones of [data/legendquant.db](file:///C:/Users/Lenovo/legendquant-ai/data/legendquant.db), `activate_calendar_version(..., target_version_seq=seq)` raised `CalendarCoverageError` on `v6` and `v10`, **but succeeded on `v7`, `v8`, and `v9`** (`active_now=7`, `8`, `9`) because `_assert_version_activatable` (`calendar_registry.py:L972-1020`) checks only coverage rows present inside that version (and `v7..v9`, like `v2..v5`, carry one `complete` BSE year without `NSE` or `2026`). While all runtime BSE/NSE consumers still fail closed for unverified years and `v7..v9` remain strictly inactive in `legendquant.db`, promoting a standalone single-year candidate would drop `BSE 2026` partial provenance unless `_assert_version_activatable` also enforces exchange/year baseline invariants.

---

## 6. Consolidated `v10` Coverage, Parity & Hash Verification (`Audit D`)

Verified directly against [data/legendquant.db](file:///C:/Users/Lenovo/legendquant-ai/data/legendquant.db) (`v10`, `parent_version_seq = 6`, `activated = False`):

- **Override Breakdown (`193` Total, `0` Duplicates):**
  - `NSE 2023` (`30`) + `NSE 2024` (`32`) + `NSE 2025` (`26`) = **`88`** (`NSE` slice `override_id`s & coverage inherited unchanged from `v6`).
  - `BSE 2023` (`28`) + `BSE 2024` (`33`) + `BSE 2025` (`27`) = **`88`** (`BSE 2023–2025` slice manifests hash-identical to `v7`, `v8`, `v9`).
  - `BSE 2026` (`17` partial overrides) = **`17`**, sharing identical `override_id`s with `v6` (`v10_other_in_v6 = True`).
  - Total = `88 + 88 + 17 = 193`. `GROUP BY exchange, session_date HAVING COUNT(*) > 1` returned `[]`.
- **Coverage Table Matrix (`8` Rows):**
  - `NSE`: `2023=complete` (`NSE/CMTR/54757`), `2024=complete` (`NSE/CMTR/59722`), `2025=complete` (`NSE/CMTR/65587`), **`2026=unverified`** (`None`).
  - `BSE`: `2023=complete` (`20221208-31`), `2024=complete` (`20231212-40`), `2025=complete` (`20241213-30`), **`2026=partial`** (`20251212-8`).
- **Independently Recomputed Hashes:**
  - DB `manifest_sha256`: **`221de7980fa60ec9cd6f6f0c13cf6ecfbc0991de4bda545a6b4304fcefb4ffc9`** (exact match).
  - 46-document `OfficialCalendarBundle` `source_bundle_sha256`: **`ceb7b5b9ea7fa8214eff9e372419baff693d6136e9c6c513b2f0f052bfe329bd`** (exact match to `v10` audit log `payload_json`; note this hashes the 46 BSE layer documents passed into consolidation onto `base_version_seq=6`, whereas NSE 2023–2025 sources remain recorded in `v6`).
- **All `1,096` Days `2023–2025` Parity + Fail-Closed Checks (Isolated Clone):**
  - `2023`: `246/246` open, `119/119` closed, `type_diffs=[]`, `normal_window_diffs=[]`; only `DR`/`PR` `session_site` differences on exchange-specific drills (`NSE`: `Mar 13-15`, `Sep 11-15`; `BSE`: `May 02-05`, `Dec 26-28`).
  - `2024`: `249/249` open, `117/117` closed, `type_diffs=[]`, `normal_window_diffs=[]`; only exchange-specific weekday `DR`/`PR` site differences (`NSE`: `Mar 26-28`, `Sep 30-Oct 01`; `BSE`: `Apr 16`, `Apr 18`, `Apr 29-30`, `Jun 18-19`, `Dec 23-24`).
  - `2025`: `249/249` open, `116/116` closed, `type_diffs=[]`, `normal_window_diffs=[]`; only exchange-specific weekday `DR` site differences (`NSE`: `Mar 10-13`, `Sep 18-19`; `BSE`: `Jun 18-20`, `Dec 26,29,30`).
  - `2026` & `2027+` on `v10`: `NSE` & `BSE` raise `CalendarCoverageError` on normal/budget/holiday `2026` dates; `BSE 2026-11-08` raises `SessionWindowUnverifiedError` under default `strict=True` (and falls under open `AUD-MAJ-01` when `strict=False`); `2027-01-04` raises `UnverifiedCalendarHorizonError` for both `NSE` and `BSE`. Accidental activation via `activate_calendar_version(..., target_version_seq=10)` raises `CalendarCoverageError`.

---

## 7. Test Audit (`Audit E`)

### Independent Read-Only Execution (Run After `2026-12-21T12:10:33`)

| Test Run Scope | Command | Result & Timing | DB Hash Impact |
|---|---|---|---|
| **Step 4K-A Standalone** | `.\.venv\Scripts\pytest.exe backend\tests\test_calendar_bse_step4ka.py -v --tb=short` | **`4 passed, 0 failed, 0 skipped`** (`1` warning, `8.63s`) | Unchanged (`84f4c1db...`) |
| **Complete Backend Regression (incl. all `61` calendar tests across `11` modules)** | `.\.venv\Scripts\pytest.exe backend\tests -v --tb=short` | **`210 passed, 0 failed, 0 skipped`** (`1` `StarletteDeprecationWarning`, `125.51s`) | Unchanged (`84f4c1db...`) |

### Test Quality, Independence & Gap Analysis
1. **Behavioral Depth (Not Metadata-Only):** [test_calendar_bse_step4ka.py](file:///C:/Users/Lenovo/legendquant-ai/backend/tests/test_calendar_bse_step4ka.py) verifies real calendar behavior: `(246, 119)`, `(249, 117)`, `(249, 116)` day-by-day loops with `require_verified_windows=True`, Bakri Eid shift (`2023-06-28` vs `29`), split `PR->DR` `15m` timestamp blocking at `10:30` IST & acceptance at `12:00` IST (`2024-03-02`, `2024-05-18`), Equity closure on Commodity/EGR-only evenings (`2024-04-17`, `2024-06-17`), Muhurat IST times, Saturday mock closures (`2023-05-06`, `2025-03-29`, `2025-12-13`), SQLite `UPDATE`/`DELETE` trigger rejection, negative tamper/host/orphan-supersession/conflict tests, and read-only FastAPI `/api/v1/calendar/{status,versions/3}` verification.
2. **Test Narrowing Review (`test_calendar_nse_step4g_consolidation.py:L332`):** Changed query from `ORDER BY version_seq` to `WHERE version_seq IN (1, 2, 3, 4, 5, 6) ORDER BY version_seq` (mirroring the Step 4G precedent at [test_calendar_nse_step4fc_corrections.py](file:///C:/Users/Lenovo/legendquant-ai/backend/tests/test_calendar_nse_step4fc_corrections.py#L540)). All assertions on `v1..v6` (`manifest_sha256`, `v1`/`v6` `BSE` `34`-override equality, `13` triggers, `v1` active) remain 100% intact and unweakened.
3. **Order Independence & Live-DB Reliance:** Running `test_calendar_bse_step4ka.py` standalone passes `4/4` (`8.63s`). `3/4` tests execute cleanly against isolated `tmp_path` SQLite DBs; `test_step4ka_live_db_preserves_v1_to_v6_and_verifies_bse_and_v10` inspects `data/legendquant.db` (`skip`s only if `data/legendquant.db` does not exist) without mutating it.
4. **Test Gaps Noted (`MOD-4KA-01` & `MIN-4KA-02`):**
   - `test_bse_candidate_manifests_schema_provenance_urls_and_rejection_guards` (`L170`) hardcodes the machine-local path `C:\Users\Lenovo\.gemini\antigravity\brain\...\scratch\official_docs_step4i\bse_notices` (silently setting `raw_by_cid = None` elsewhere; portable tamper rejection still uses inline `b"<html>TAMPERED</html>"`).
   - Missing negative test calling `activate_calendar_version` directly on standalone `v7..v9` (which surfaced `MOD-4KA-01`) and no probe for `BSE 2026-11-08` `SessionWindowUnverifiedError` in `test_calendar_bse_step4ka.py:L579`.

---

## 8. Temporary Artifact Inventory (`Audit F`)

All Step 4K-A temporary scripts and backups sit outside the Git repo under `C:\Users\Lenovo\.gemini\antigravity\brain\ff5712c5-68f1-4ee6-9c45-8bfc7deb05c6\scratch\` (`git status`: none inside workspace):

| Scratch Artifact | Bytes | SHA-256 | Operation & Safety Profile | Retention Recommendation |
|---|---:|---|---|---|
| `step4ka_build_and_rehearse.py` | `62,204` | `b5ee5202ff5b58a829ffcdbf0e1258ecc20adc781bb32dafa4acb071470c4eb2` | Generates `bse_2023/2024/2025_candidate_manifest.json` from Step 4I HTML notices & validates via `load_candidate_manifest_bundle` (`write_text` to manifest paths only, zero DB/code writes). | **Retain** as reproducible manifest-generation provenance (or clean up only after explicit authorization / Step 4K-B). |
| `step4ka_rehearse_temp_db.py` | `10,338` | `3abcabf0d57d66e90044b1f7348a4effe2a497c58bbad0831fea6d0e7b9cbb96` | Copies `legendquant.db` into `TemporaryDirectory()`, ingests `v7..v10` (`activate=False`), verifies fail-closed `activate=True` on consolidated bundle & `pre == post` live DB hash. | **Retain** until Step 4K-A sign-off/commit cleanup. |
| `step4ka_ingest_live_db.py` | `7,324` | `5c1863c2573cbeda7929219aa1c68e303b20d2dceab7202500636f53b40d70a1` | Verifies `LIVE_DB == BACKUP_DB`, ingests inactive `v7..v10` + idempotency checks, then reads via `sqlite3 ?mode=ro`. | **Retain** as ingestion audit trail. |
| `step4ka_final_verify.py` | `3,932` | `ba3529e605e97262bca7e55e102e9dce1479064ec0aebe8683b3c3f55485fbec` | Read-only verifier checking file stats, `?mode=ro` pragmas/tables, and `load_calendar_snapshot(verify_manifest=True)`. | Safe to retain or remove later. |
| `legendquant_step4ka_pre_backup.db` | `954,368` | `3022442a3a62c8da0093a30e8981f8e4fad1cb373e616225736eceb66f644870` | Pre-Step 4K-A byte-identical SQLite backup (`v1..v6`). | **Retain** until Step 4K-A milestone checkpointed/archived. |

*(Plus Step 4I primary evidence directory `scratch/official_docs_step4i/bse_notices/` containing the `46` BSE `2023–2025` HTML notices must be retained if local raw-bytes manifest verification is desired.)*

---

## 9. Git & Frozen-Data Verification (`Audit F` cont.)

- **Git Branch & HEAD:** `master` at `1be69cb2cfe2f27311a18389514757b1bb90aa92` (`origin: https://github.com/raghavpahune/legendquant-ai.git`); zero commits, tags, pushes, resets, stashes, or amendments performed.
- **Tags Present:** `phase4a-baseline`, `phase4b-minervini`, `phase4b-verified`, `phase4c-oneil-weinstein`, `phase4d-market-data`, `phase4e-data-manager`, `phase4f-research-engine`, `phase4g1a-corporate-actions`, `phase4g1b-risk-performance`.
- **Staged Changes (`git diff --cached --name-only`):** **None (empty)**.
- **Step 4K-A Files Confirmed via `mtime >= 2026-12-21` Scan (`data/legendquant.db` gitignored):**
  - New/modified Step 4K-A files: `backend/app/market_data/calendars/{bse_2023,bse_2024,bse_2025}_candidate_manifest.json`, `backend/app/market_data/calendars/__init__.py`, `backend/tests/test_calendar_bse_step4ka.py`, `backend/tests/test_calendar_nse_step4g_consolidation.py`. Zero tracked runtime modules (`backend/app/main.py`, `calendar.py`, routers, schemas, services) were touched during Step 4K-A.
  - Unexpectedly modified on disk at `2026-12-21T12:10:33`: [PHASE_4G2_STEP_4K_A_REPORT.md](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_STEP_4K_A_REPORT.md) (`1,406` B, overwrite described in **`FAIL-4KA-01`**).
  - Newly created by this audit: [PHASE_4G2_STEP_4K_A_INDEPENDENT_AUDIT.md](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_STEP_4K_A_INDEPENDENT_AUDIT.md).
- **Frozen Sample Dataset ([data/sample/lqdemo_daily.csv](file:///C:/Users/Lenovo/legendquant-ai/data/sample/lqdemo_daily.csv)):** `2,227` B, SHA-256 **`f99f2cc0379740a42178cfa56464ad95d6f900af83d5091a93831bfa63c53f09`** (unchanged).
- **Live Order Routing:** `live_order_routing_enabled() == False`.

---

## 10. Open Findings & Newly Discovered Risks (`Audit G`)

### 10.1 All Six Step 4J Audit Findings Confirmed Still OPEN & Unbypassed

| Step 4J ID | Severity | Verification Check in This Audit | Current Status |
|---|---|---|---|
| **`AUD-MAJ-01`** | `MAJOR` | Reproduced live against `v1`: `cal1.is_timestamp_in_session("BSE", 2024-11-01 09:15 IST, timeframe="1d") == True`; `cal1.resolve_session_range("BSE", 2026-11-08, 2026-11-08).coverage_status == 'complete'` (`trading_dates=['2026-11-08']`); `cal1.missing_trading_sessions("BSE", [], start_date=2026-11-08, end_date=2026-11-08) == [date(2026, 11, 8)]`. | **OPEN** |
| **`AUD-MAJ-02`** | `MAJOR` | Verified [backtests.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/api/routers/backtests.py) contains neither `validate_series_calendar` nor `resolve_exchange_calendar`. | **OPEN** |
| **`AUD-MAJ-03`** | `MAJOR` | Verified `ResearchBacktestResponse`, `WalkForwardResponse`, `StrategyComparisonResponse` ([schemas.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/api/schemas.py)) and [market_data.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/api/routers/market_data.py) still lack `calendar_version_seq` attribution. | **OPEN** |
| **`AUD-MIN-01`** | `MINOR` | Architectural terminology note ("three procedural gates + DB/domain invariants") tracked; no schema/doc bypass introduced. | **OPEN** |
| **`AUD-MIN-02`** | `MINOR` | Non-archived `.zip`/PDF annexures & `20240119-37` baseline timings are disclosed in `bse_2023..2025` `unresolved_evidence`; minor gap noted in **`MIN-4KA-01`**. | **OPEN / PARTIALLY ADDRESSED** |
| **`AUD-MIN-03`** | `MINOR` | `ResolvedExchangeSession` CAS 1.0 pre-filtering, `PRE_OPEN` ETF exclusions & `Migration 0008` edge cases deferred untouched. | **OPEN** |

### 10.2 Newly Discovered Step 4K-A Audit Findings

| Audit ID | Severity | Finding & Direct Evidence |
|---|---|---|
| **`FAIL-4KA-01`** | **`CRITICAL`** | **Target Report File Overwritten on Disk:** [PHASE_4G2_STEP_4K_A_REPORT.md](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_STEP_4K_A_REPORT.md) currently contains `1,406` B (`28` lines, `2eb4b049...`, `mtime 12:10:33`) holding the Step 4K-A Independent Audit prompt instead of the Step 4K-A implementation report. |
| **`MOD-4KA-01`** | **`MEDIUM`** | **Single-Year Candidates `v7..v9` Pass `activate_calendar_version`:** Verified in isolated DB clones that `activate_calendar_version(..., target_version_seq=7\|8\|9)` succeeds (`active_now=7, 8, 9`) because `_assert_version_activatable` (`calendar_registry.py:L972-1020`) only rejects explicit `partial`/`unverified` coverage rows and does not require `NSE` + `BSE` baseline completeness. Currently mitigated in runtime DB only because `v1` stays active (`v7..v9` inactive) and `v10` carries `BSE 2026 = partial` / `NSE 2026 = unverified` (which fails closed). |
| **`MIN-4KA-01`** | **`MINOR`** | **Provenance Nuances in `bse_2023` & `20251213-1`:** `bse_2023` `unresolved_evidence` does not state that `Normal Market Timings` (`09:15–15:30`) are resolved from the later `20231228-43`/`20241223-12` regular Equity baseline (`bse_2024` states this for `20240119-37`), and `20251213-1` references notice `20251211-75` which is not archived in `scratch/official_docs_step4i/bse_notices/`. |
| **`MIN-4KA-02`** | **`MINOR`** | **Scratch-Path Coupling & Duplicate Override Storage:** `test_calendar_bse_step4ka.py:L170` hardcodes a conversation-local `scratch` path for `raw_by_cid` (falling back to `None` elsewhere), and `v10` ingestion created `88` duplicate `exchange_session_overrides` rows (`OID_SHARING: overlap(v789, v10)=0`, harmless storage overhead matching prior `v6` consolidation behavior). |

---

## 11. Recommended Corrective Actions

1. **Before Authorizing Step 4K-B (Required to Clear `FAIL`):**
   - Restore [PHASE_4G2_STEP_4K_A_REPORT.md](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_STEP_4K_A_REPORT.md) with the verified Step 4K-A implementation & verification report (matching the verified artifacts on disk and citing the post-`12:10:33` test verification results cleanly). Do **not** regenerate manifests or re-ingest `legendquant.db`, as all manifests and `v7..v10` DB state are already verified intact.
2. **In Step 4K-B / Before Any Candidate Activation or Research Promotion:**
   - Harden `_assert_version_activatable` (`calendar_registry.py`) and add regression tests so single-exchange or single-year candidates (`v2..v5`, `v7..v9`) cannot bypass activation guards (`MOD-4KA-01`).
   - Remediate `AUD-MAJ-01`, `AUD-MAJ-02`, and `AUD-MAJ-03` before partial-year queries or HTTP candidate pinning (`Step 4K-B`), and address `AUD-MIN-03` before `Migration 0008` / CAS 1.0 support.
   - Optionally expand `bse_2023` `unresolved_evidence` for the regular-timings baseline cross-reference (and fetch `20251211-75` into evidence archive if desired, noting doing so later would only affect future manifest versions if manifests are modified).

---

## 12. Stop-Condition Verification Summary

Confirmed immediately prior to concluding this audit:
- **Active Calendar Version:** `version_seq = 1` (`cal-v1-initial-unverified-seed`, unchanged).
- **Inactive Versions `v6–v10`:** Strictly inactive (`v6`, `v7`, `v8`, `v9`, `v10`).
- **Database Integrity & Hash:** `PRAGMA integrity_check = [('ok',)]`, `PRAGMA foreign_key_check = []`, [data/legendquant.db](file:///C:/Users/Lenovo/legendquant-ai/data/legendquant.db) SHA-256 unchanged after all pytest & probe runs (`84f4c1db08df44fc1f03b9bb59efdcfd344c4814bce5179c015560739985e432`).
- **Frozen Sample Dataset:** [data/sample/lqdemo_daily.csv](file:///C:/Users/Lenovo/legendquant-ai/data/sample/lqdemo_daily.csv) `2,227` B, SHA-256 `f99f2cc0379740a42178cfa56464ad95d6f900af83d5091a93831bfa63c53f09`.
- **Live Trading Guard:** `live_order_routing_enabled() == False`.
- **Git & Mutations:** `master`, HEAD `1be69cb2cfe2f27311a18389514757b1bb90aa92`, zero commits/tags/pushes/stashes, zero edits to manifests/code/tests/DB/scratch scripts; **STOPPING HERE** awaiting explicit user authorization.
