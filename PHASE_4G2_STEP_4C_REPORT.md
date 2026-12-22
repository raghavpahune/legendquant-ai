# PHASE 4G-2 STEP 4C — NSE 2023–2025 CANDIDATE CALENDAR INGESTION REPORT

**Repository:** `C:\Users\Lenovo\legendquant-ai`  
**Branch:** `master`  
**Git HEAD:** `1be69cb2cfe2f27311a18389514757b1bb90aa92` (`docs(research): finalize open-source component audit and integration roadmap` — no commits, tags, or pushes created)  
**Alembic Revision:** `0007_phase4g2_calendar_registry (head)`  
**Active Runtime Registry:** `version_seq = 1` (`cal-v1-initial-unverified-seed`, **UNCHANGED**)  
**Step 4C Verdict:** **COMPLETE — Candidate Versions Persisted (`v2`, `v3`, `v4`, Inactive); Zero Promotions/Activations Executed**

---

## 1. Executive Summary

Step 4C converted the primary NSE Equities / Capital Market (`CM`) evidence verified in Step 4B into three structured, immutable, SHA-256-attested candidate calendar manifests and persisted them as **inactive** candidate snapshots (`activate=False`) in `data/legendquant.db` without altering active `Registry v1`:

- **NSE 2023 Candidate (`v2`):** `nse-cm-2023-candidate-v1` — 5 primary NSE circulars (`2023-01-01` .. `2023-12-31`, 15 holidays, 1 Muhurat session, 3 modified entries including Bakri Id swap `2023-06-28` -> `2023-06-29`, 30 session overrides, 49 verified IST windows).
- **NSE 2024 Candidate (`v3`):** `nse-cm-2024-candidate-v1` — 17 primary NSE/NCL circulars (14 active + 3 wholly superseded `NSE/MSD/59999`, `NSE/MSD/60300`, `NSE/MSD/60318`; `2024-01-01` .. `2024-12-31`, 16 holidays including `2024-01-22`, `2024-05-20`, `2024-11-20`; 4 special sessions including `2024-01-20` PR full session, `2024-03-02` & `2024-05-18` PR->DR split sessions, `2024-11-01` Muhurat; 5 modified entries; 32 session overrides; 46 verified IST windows).
- **NSE 2025 Candidate (`v4`):** `nse-cm-2025-candidate-v1` — 6 primary NSE circulars (`2025-01-01` .. `2025-12-31`, 13 holidays, 2 special sessions including `2025-02-01` Union Budget & `2025-10-21` Muhurat `13:45–14:45 IST`, 1 modified entry, 26 session overrides, 39 verified IST windows).
- **Active Fail-Closed Preservation:** `calendar_registry_state.active_version_seq` remains `1` (`NSE = unverified`, `BSE = partial`, 0 complete years). All real-exchange research, scanner, daily-risk, and paper-execution paths using the active registry continue to fail closed.
- **No Unverified Claims:** No candidate version was activated, promoted, or published. `NSE 2026` remains partial/unverified, `BSE 2023–2026` remains partial, and `2027+` remains unavailable/unverified (`UnverifiedCalendarHorizonError`). Live trading remains permanently disabled.

---

## 2. Baseline Verification & Preservation

| Verification Item | Observed Baseline / Post-Step-4C State |
| :--- | :--- |
| Repository & Branch | `C:\Users\Lenovo\legendquant-ai` on `master` |
| Git HEAD | `1be69cb2cfe2f27311a18389514757b1bb90aa92` |
| Pre-Step-4C Backend Suite | `188 passed, 1 warning` in `41.70s` |
| Pre-Step-4C DB Backup | `C:\Users\Lenovo\.gemini\antigravity\brain\ff5712c5-68f1-4ee6-9c45-8bfc7deb05c6\scratch\legendquant_step4c_pre_backup.db` (`573,440` B, SHA-256 `6cf25520a1d30159206666d2364cc1073feb1bc75cc3f162459d64e8b33667e4`) |
| Alembic Current Head | `0007_phase4g2_calendar_registry (head)` |
| Frozen Sample Dataset (`data/sample/lqdemo_daily.csv`) | `2,227` B, SHA-256 `f99f2cc0379740a42178cfa56464ad95d6f900af83d5091a93831bfa63c53f09` (unchanged) |
| Active `Registry v1` Manifest SHA-256 | `bffd5d74d2dfd95c1c0228dace64aff25992469b1b7cdaa38379be40e48025d0` (identical to pre-backup DB) |
| Active `Registry v1` Coverage Rows | `BSE` (`2023`..`2026` = `partial`, 34 overrides, 17 windows), `NSE` (`2024`..`2026` = `unverified`, 0 overrides) |

---

## 3. Code, Manifests & Test Files Modified or Added

| Artifact Path | Purpose / Summary of Changes | Size (B) | SHA-256 |
| :--- | :--- | ---: | :--- |
| `backend/app/services/calendar_ingestion.py` | Added `OfficialDocumentFormat.ZIP`, `CANDIDATE_MANIFEST_REQUIRED_KEYS`, `_resolve_raw_artifact_bytes`, `_cross_check_manifest_summaries`, `load_candidate_manifest_bundle`, `ingest_candidate_manifest` (forbids `activate=True` via `calendar_candidate_activation_forbidden`, rejects `is_test_fixture=True`, uses deterministic attestation timestamp), and `verify_candidate_snapshot` | 84,186 | `48e8325eb51524723a6b3b4277f7fcb7671de67b24f4d8a0ed14ba4100b12365` |
| `backend/app/services/__init__.py` | Re-exported `load_candidate_manifest_bundle`, `ingest_candidate_manifest`, `verify_candidate_snapshot` in `__all__` | 8,558 | `f5651fd102af2edc593b96be91e0de4ec125414450d35509c91754988a3ee1b2` |
| `backend/app/market_data/calendars/__init__.py` | Defined `CALENDAR_MANIFESTS_DIR` and `NSE_CANDIDATE_MANIFEST_PATHS` mapping years `2023`–`2025` | 524 | `f889ec9ea54e9b6b59197a2e0e05cb0ec30f46d14c5994a77cb8ae6f6cd709e7` |
| `backend/app/market_data/calendars/nse_2023_candidate_manifest.json` | Canonical NSE 2023 Equity candidate manifest (`nse-cm-2023-candidate-v1`) | 40,821 | `c7bdaf3bb572027a8ad522d6a04e4986a5de2a7e091258fdd88ee83f64bd6e6f` |
| `backend/app/market_data/calendars/nse_2024_candidate_manifest.json` | Canonical NSE 2024 Equity candidate manifest (`nse-cm-2024-candidate-v1`) | 61,072 | `a20e3086f0c2503bc6841e5da5160045d1aa407d22433578bc2d4724b66defb7` |
| `backend/app/market_data/calendars/nse_2025_candidate_manifest.json` | Canonical NSE 2025 Equity candidate manifest (`nse-cm-2025-candidate-v1`) | 37,241 | `b8d585772e56b12aca8886ef0bb55b6798af94ab3ded02624f1ce9da3af6042f` |
| `backend/tests/test_calendar_nse_candidates.py` | 5 comprehensive candidate manifest validation, ingestion, DB persistence, conflict/tamper/duplicate rejection, and active-`v1` preservation tests | 25,471 | `1ffdd136c3b3d1dd5db2e0cb3ff843082540ce292ae5be293cb2256d9c128ced` |

---

## 4. Candidate Manifest Provenance & Session Breakdown

Each manifest was validated deterministically (`verified_by="step4b_step4c_verification"`, `verified_at="2026-12-20T09:30:00Z"`, `is_test_fixture=False`) and cross-checked across summary lists (`trading_holidays`, `special_trading_sessions`, `modified_holidays`, `superseded_sources`) and normalized `official_source_documents`.

### 4.1 NSE 2023 (`nse-cm-2023-candidate-v1` -> Candidate `v2`)

- **Coverage:** `2023-01-01` .. `2023-12-31` (`complete` candidate, subject to validation)
- **Manifest SHA-256:** `ea6d5130deedb11928989d8217e6995e22addd1cc0be6ca709a9cf947f93be60`
- **Source Bundle SHA-256:** `0c7d924fe554dfc02f116f3444ae642e6e083136bdc12fc7cd4912332059d0ed`
- **Equities API Sweep Scope:** `2022-12-01` .. `2023-12-31` (`6,287` Equities API records swept); excluded `NSE/CD/58620` (Id-e-Milad CD only; CM remained open).
- **Overrides / Windows:** `30` overrides (`15` `closed_holiday`, `1` `muhurat`, `9` `normal`, `5` `weekend_closed`), `49` verified windows (`19` `block_deal`, `10` `pre_open`, `10` `normal`, `1` `closing`, `9` `post_close`).

| Circular ID | Ref No. | Pub Date | Ret Date | Format | Bytes | SHA-256 | Role / Notes |
| :--- | :--- | :--- | :--- | :--- | ---: | :--- | :--- |
| `NSE/CMTR/54757` | `150/2022` | `2022-12-08` | `2026-12-20` | `pdf` | 97,353 | `035ea9a4178e322549b87c6d72f7fc74c7cec06e2d6074c01ac2a7e6a5a7b621` | Annual 2023 CM holidays + 4 weekend holidays + `2023-11-12` placeholder |
| `NSE/CMTR/57285` | `76/2023` | `2023-06-27` | `2026-12-20` | `zip` | 297,472 | `3fb71dc522449ca306e0e947f56cfba9e41016a54042689659bc85d35f38615d` | Supersedes `54757`: Bakri Id moved `2023-06-28` -> `2023-06-29` (`CMTR57285.pdf` SHA `f8294598d95fb8b070d59272a06621f8ac2a16755767b59ef95a5dc82f48dec3`, Gazette PDF SHA `817a7bef5ebcf228c3ffe746fceb9860694e667117a30980f426f59158650db1`) |
| `NSE/CMTR/59124` | `139/2023` | `2023-10-27` | `2026-12-20` | `pdf` | 70,960 | `09f80430f3ec95aeaeeb98938124273892abccc38a7aaa440b38a6426b428c21` | Supersedes `54757` placeholder: `2023-11-12` Sunday Muhurat (`18:15–19:15 IST` normal) |
| `NSE/CMTR/55911` | `32/2023` | `2023-03-09` | `2026-12-20` | `pdf` | 150,113 | `48be9e2530751f57fb6707f996eae9ad12af92c0c44a0be7ef38f1b33e452a98` | March 2023 DR live weekdays (`2023-03-13`..`15`) + Sat mock `2023-03-11` (`weekend_closed`) |
| `NSE/CMTR/58291` | `112/2023` | `2023-09-07` | `2026-12-20` | `pdf` | 149,368 | `f873609689188c85cd1770848ecef8626417f086e2f7cf8cf670234a99778bc3` | Sep 2023 DR live weekdays (`2023-09-11`..`15`) + Sat mock `2023-09-09` (`weekend_closed`) |

**NSE 2023 Key Overrides & Modifications:**
- **15 Trading Holidays:** `2023-01-26`, `2023-03-07`, `2023-03-30`, `2023-04-04`, `2023-04-07`, `2023-04-14`, `2023-05-01`, `2023-06-29` *(moved from June 28)*, `2023-08-15`, `2023-09-19`, `2023-10-02`, `2023-10-24`, `2023-11-14`, `2023-11-27`, `2023-12-25`.
- **Modified Trading Dates (3):** `2023-06-28` restored `normal` (`09:15–15:30 IST`), `2023-06-29` added `closed_holiday`, `2023-11-12` Sunday Muhurat specified (`18:15–19:15 IST`).

---

### 4.2 NSE 2024 (`nse-cm-2024-candidate-v1` -> Candidate `v3`)

- **Coverage:** `2024-01-01` .. `2024-12-31` (`complete` candidate, subject to validation)
- **Manifest SHA-256:** `9f3386e242e55446faf8d6c2e878c441f73f2c10e846bc2f057c1aebc4aac87f`
- **Source Bundle SHA-256:** `9ddb7aff8a1ea837c16ccdebee7f6ddda9768845689d60d20579fd6095749a1b`
- **Equities API Sweep Scope:** `2024-01-01` .. `2024-12-31` (`6,817` Equities API records swept); excluded `NSE/CD/63952` (Id-e-Milad CD only; CM remained open).
- **Overrides / Windows:** `32` overrides (`16` `closed_holiday`, `3` `special_weekend`, `1` `muhurat`, `5` `normal`, `7` `weekend_closed`), `46` verified windows (`15` `block_deal`, `11` `pre_open`, `11` `normal`, `3` `closing`, `6` `post_close`).

| Circular ID | Ref No. | Pub Date | Ret Date | Format | Bytes | SHA-256 | Role / Notes |
| :--- | :--- | :--- | :--- | :--- | ---: | :--- | :--- |
| `NSE/CMTR/59722` | `154/2023` | `2023-12-12` | `2026-12-20` | `pdf` | 97,711 | `7157229ba94c179d280dd0d732da56d0992c482e862fac72d9d3879626c77c8a` | Annual 2024 CM holidays + 5 weekend holidays + `2024-11-01` Muhurat placeholder |
| `NSE/MSD/59999` | `80/2023` | `2023-12-28` | `2026-12-20` | `pdf` | 157,039 | `614b965d1152ed636052e983a01206117ff6af224365348fa00b7165a6baa243` | **Superseded** by `NSE/MSD/60340` (initial Jan 20 DR split draft withdrawn) |
| `NSE/MSD/60300` | `02/2024` | `2024-01-18` | `2026-12-20` | `pdf` | 174,617 | `96dc70980bcbc2fab13c10300aad16e0664bbca8b56b15a6a212145c1564e3be` | **Superseded** by `NSE/MSD/60340` |
| `NSE/MSD/60318` | `04/2024` | `2024-01-19` | `2026-12-20` | `pdf` | 134,609 | `55f804597dac4d7635e790edc0972ac022b4da2bf25c9e1197f6c6d0f6bf40` | **Superseded** by `NSE/MSD/60340` |
| `NSE/MSD/60340` | `05/2024` | `2024-01-19` | `2026-12-20` | `pdf` | 89,845 | `6d165b8d132b7b430ae79032356ea331fab3d852192b74df4bc9e56722f54cdd` | Supersedes `59999/60300/60318`: Saturday `2024-01-20` regular full PR session (`09:15–15:30 IST`) |
| `NSE/CMTR/60338` | `11/2024` | `2024-01-19` | `2026-12-20` | `zip` | 501,069 | `c70a96e353be65fa1905057300ddd0cb8823fb8398bb3b9e13d95fbe166888b2` | Supersedes `59722`: adds `2024-01-22` NI Act holiday (`CMTR60338.pdf` `e848537f...548c`, MH Govt `5a548746...4089`, RBI `59914293...4248`) |
| `NCL/CMPT/60343` | `022/2024` | `2024-01-19` | `2026-12-20` | `pdf` | 301,064 | `9236595e1d85a2c58abaa9d6a8e2d148f8ca7fdd696faa20407e91b233840361` | Corroborating clearing/settlement schedule for `2024-01-22` |
| `NSE/MSD/60677` | `08/2024` | `2024-02-14` | `2026-12-20` | `pdf` | 163,493 | `04b67f39314bae95672d86497c28cbed6cea698ad6f029ba47ef74feb9f6da91` | Saturday `2024-03-02` PR `09:15–10:00` + DR `11:30–12:30` split session |
| `NSE/MSD/60929` | `16/2024` | `2024-02-29` | `2026-12-20` | `pdf` | 150,082 | `acd1902566c1ec855deee0f8f3384a6417987203f2882d89ed1e2ddaae364e7f` | ENIT/Member Portal supporting notice for `2024-03-02` |
| `NSE/MSD/60942` | `17/2024` | `2024-03-01` | `2026-12-20` | `pdf` | 87,271 | `9129c15ab9fd56e48de9ed1bc84f5ba9245b6be409c36ab22db5b1e444ee975d` | Reminder notice for `2024-03-02` |
| `NSE/CMTR/61302` | `43/2024` | `2024-03-22` | `2026-12-20` | `pdf` | 184,099 | `cf567916ff09978c84a13499fd3c8d554fcbe1b13dc825e1a13b00ddb735721d` | Mar 2024 DR live weekdays (`2024-03-26`..`28`) + Sat mock `2024-03-23` (`weekend_closed`; *Step 4E doc fix: corrected from prose typo `2024-03-30` — manifest & DB `v3` remained unchanged*) |
| `NSE/CMTR/61518` | `52/2024` | `2024-04-08` | `2026-12-20` | `pdf` | 68,003 | `8f44e5dab885e081e9809aa41cbc6017309cf35281d29655a219d822e6f31a39` | Supersedes `59722`: adds `2024-05-20` Lok Sabha Parliamentary Elections holiday |
| `NSE/MSD/61893` | `40/2024` | `2024-05-07` | `2026-12-20` | `pdf` | 135,194 | `2483f60d67c34231d6fd25024cf5767c031b234196a7a475535d434cd4e758c8` | Saturday `2024-05-18` PR `09:15–10:00` + DR `11:30–12:30` split session |
| `NSE/MSD/62061` | `42/2024` | `2024-05-16` | `2026-12-20` | `pdf` | 169,048 | `8257dcb8ac4f5853f66a508283e2b5ffe095be8068014409a3ee5f005ae06cbb` | Extranet/NOTIS supporting notice for `2024-05-18` |
| `NSE/CMTR/64204` | `132/2024` | `2024-09-27` | `2026-12-20` | `pdf` | 153,670 | `84d525590768874d6b001d65f09e13fe8f0c4e03d11adbc1d55151ce64154ab8` | Sep–Oct 2024 DR live weekdays (`2024-09-30`, `2024-10-01`) + Sat mock `2024-09-28` (`weekend_closed`) |
| `NSE/CMTR/64628` | `147/2024` | `2024-10-19` | `2026-12-20` | `pdf` | 73,602 | `dd1b8bc34a4b3c2900002341c41e4b8f165af862a74fd2a5bfb1355b0afec4a8` | Supersedes `59722`: Friday `2024-11-01` Muhurat (`18:00–19:00 IST` normal) |
| `NSE/CMTR/64960` | `154/2024` | `2024-11-08` | `2026-12-20` | `pdf` | 68,117 | `342b404b2f6631e8d2b74bb203e53faeb5e8b02abc21eb31094ef0c53b168e31` | Supersedes `59722`: adds `2024-11-20` Maharashtra Assembly Elections holiday |

**NSE 2024 Key Overrides & Modifications:**
- **16 Trading Holidays:** `2024-01-22`, `2024-01-26`, `2024-03-08`, `2024-03-25`, `2024-03-29`, `2024-04-11`, `2024-04-17`, `2024-05-01`, `2024-05-20`, `2024-06-17`, `2024-07-17`, `2024-08-15`, `2024-10-02`, `2024-11-15`, `2024-11-20`, `2024-12-25`.
- **4 Special Sessions:** `2024-01-20` (Sat regular PR `09:15–15:30 IST`), `2024-03-02` (Sat PR `09:15–10:00` + DR `11:30–12:30 IST`), `2024-05-18` (Sat PR `09:15–10:00` + DR `11:30–12:30 IST`), `2024-11-01` (Fri Muhurat `18:00–19:00 IST`).
- **3 Wholly Superseded Circulars Retained With Explicit Provenance:** `NSE/MSD/59999`, `NSE/MSD/60300`, `NSE/MSD/60318` (all expressly withdrawn by `NSE/MSD/60340`).

---

### 4.3 NSE 2025 (`nse-cm-2025-candidate-v1` -> Candidate `v4`)

- **Coverage:** `2025-01-01` .. `2025-12-31` (`complete` candidate, subject to validation)
- **Manifest SHA-256:** `49a180d5ac1eba72b7116cfbdd6d1e837782f1914a8a0edd8481b7957ca57689`
- **Source Bundle SHA-256:** `fd2704f1ebfe7503527553c88ae14665a39b73cca553daf252e6f3613a23ea18`
- **Equities API Sweep Scope:** `2025-01-01` .. `2025-12-31` (`6,965` Equities API records swept); excluded `NSE/CD/70033` (Id-e-Milad CD only; CM remained open).
- **Overrides / Windows:** `26` overrides (`13` `closed_holiday`, `1` `special_weekend`, `1` `muhurat`, `6` `normal`, `5` `weekend_closed`), `39` verified windows (`15` `block_deal`, `8` `pre_open`, `8` `normal`, `1` `closing`, `7` `post_close`).

| Circular ID | Ref No. | Pub Date | Ret Date | Format | Bytes | SHA-256 | Role / Notes |
| :--- | :--- | :--- | :--- | :--- | ---: | :--- | :--- |
| `NSE/CMTR/65587` | `170/2024` | `2024-12-13` | `2026-12-20` | `pdf` | 96,234 | `1e0f85615fbbcde9243dd6cafbbad4d9b581b8d2467fd9e27c0a4fe42a720c7d` | Annual 2025 CM holidays + 4 weekend holidays + `2025-10-21` Muhurat placeholder |
| `NSE/CMTR/65729` | `172/2024` | `2024-12-23` | `2026-12-20` | `pdf` | 117,525 | `84d12e29654e75f77baa0b9064a26f6d0e4c3ff58e64df14e01247a0c15a91be` | Saturday `2025-02-01` Union Budget live session (`09:15–15:30 IST` normal) |
| `NSE/MSD/66381` | `05/2025` | `2025-01-30` | `2026-12-20` | `pdf` | 71,438 | `3f7b5c68e66fd67b9021149f125d8527ec09e16a2d18ba146fbbd5fc6f58e9ce` | Union Budget `2025-02-01` operating confirmation |
| `NSE/CMTR/67028` | `28/2025` | `2025-03-07` | `2026-12-20` | `pdf` | 152,734 | `f4829281842f1a7d47808b0246c953343fa0d7cf1ab0380f0ec5c4819361521b` | Mar 2025 DR live weekdays (`2025-03-10`..`13`) + Sat mock `2025-03-08` (`weekend_closed`) |
| `NSE/MSD/70263` | `43/2025` | `2025-09-18` | `2026-12-20` | `pdf` | 142,056 | `71eb1f79fba85916d10a00d089663aeacd38534abb075bb759d9e17a5ec8b61f` | Sep 2025 DR unannounced live weekdays (`2025-09-22`, `2025-09-23`) |
| `NSE/CMTR/70319` | `124/2025` | `2025-09-22` | `2026-12-20` | `pdf` | 87,867 | `19b7d88003cb05eb8c6abdc8d1bfad5df821a17e4f9ae36f75e327a68a48d258` | Supersedes `65587` placeholder: Tuesday `2025-10-21` Diwali Muhurat (`13:45–14:45 IST` normal) |

**NSE 2025 Key Overrides & Modifications:**
- **13 Trading Holidays:** `2025-02-26`, `2025-03-14`, `2025-03-31`, `2025-04-10`, `2025-04-14`, `2025-04-18`, `2025-05-01`, `2025-08-15`, `2025-08-27`, `2025-10-02`, `2025-10-22`, `2025-11-05`, `2025-12-25`.
- **2 Special Sessions:** `2025-02-01` (Sat Union Budget `09:15–15:30 IST`), `2025-10-21` (Tue Muhurat afternoon `13:45–14:45 IST`).

---

## 5. Persisted Database State & Integrity Verification (`data/legendquant.db`)

- **Database Size & SHA-256:** `720,896` B (`f0f4d1bcf572aeb706a9536718f660d9f92f9027f2d77db4c7b0b1b0eaf2295b`)
- **SQLite Integrity Checks:** `PRAGMA integrity_check = ok`; `PRAGMA foreign_key_check = []` (`0` violations)
- **Immutability Triggers:** All `13` SQLite `BEFORE UPDATE` / `BEFORE DELETE` immutability triggers present and active across `calendar_registry_versions`, `calendar_registry_state` (delete forbidden), `exchange_session_overrides`, `exchange_session_windows`, `calendar_version_overrides`, `exchange_calendar_coverage`, and `calendar_registry_audit_logs`.
- **Active State Pointer:** `singleton_id = 1`, `active_version_seq = 1`, `activated_by = 'alembic_0007_seed'`, `activated_at = '2026-12-20 07:30:00.000000'`.
- **Audit Log Entries (`4` total):** `1` initial seed entry (`seed_initialized`) + `3` inactive `version_created` entries (`v2`, `v3`, `v4`, each logging `activated=False`). Zero activation or rollback entries exist.

| `version_seq` | `version_tag` | `parent_version_seq` | `manifest_sha256` | Status | `verify_candidate_snapshot` Checks |
| ---: | :--- | ---: | :--- | :--- | :--- |
| `1` | `cal-v1-initial-unverified-seed` | `NULL` | `bffd5d74d2dfd95c1c0228dace64aff25992469b1b7cdaa38379be40e48025d0` | **ACTIVE** (Untouched) | Baseline unverified/partial seed |
| `2` | `nse-cm-2023-candidate-v1` | `1` | `ea6d5130deedb11928989d8217e6995e22addd1cc0be6ca709a9cf947f93be60` | Inactive Candidate | Active `v1` unchanged; `BSE` isolated; `2024+` fail-closed |
| `3` | `nse-cm-2024-candidate-v1` | `1` | `9f3386e242e55446faf8d6c2e878c441f73f2c10e846bc2f057c1aebc4aac87f` | Inactive Candidate | Active `v1` unchanged; `BSE` isolated; `2025+` fail-closed |
| `4` | `nse-cm-2025-candidate-v1` | `1` | `49a180d5ac1eba72b7116cfbdd6d1e837782f1914a8a0edd8481b7957ca57689` | Inactive Candidate | Active `v1` unchanged; `BSE` isolated; `2026+` fail-closed |

---

## 6. Calendar Coverage Status Summary

| Exchange / Year / Target | Step 4C Status |
| :--- | :--- |
| **NSE 2023** | **Candidate, subject to validation** (`version_seq = 2`, `nse-cm-2023-candidate-v1`, inactive) |
| **NSE 2024** | **Candidate, subject to validation** (`version_seq = 3`, `nse-cm-2024-candidate-v1`, inactive) |
| **NSE 2025** | **Candidate, subject to validation** (`version_seq = 4`, `nse-cm-2025-candidate-v1`, inactive) |
| **NSE 2026** | **Remains partial / unverified** (active `v1` holds `NSE 2026 = unverified`) |
| **BSE 2023–2026** | **Remains partial** (active `v1` only; untouched by Step 4C) |
| **Any 2027 dates** | **Unavailable / unverified** (`UnverifiedCalendarHorizonError` fail-closed) |
| **Active production registry** | **Remains Registry `v1`** (`cal-v1-initial-unverified-seed`, `active_version_seq = 1`) |

---

## 7. Automated Test & Verification Results

| Check | Exact Command | Result |
| :--- | :--- | :--- |
| Step 4C + Calendar Focused Suite | `.\.venv\Scripts\pytest.exe backend\tests\test_calendar_nse_candidates.py backend\tests\test_calendar_ingestion.py backend\tests\test_calendar_registry.py backend\tests\test_calendar_api.py backend\tests\test_calendar_consumer_integration.py backend\tests\test_calendar_domain.py -v --tb=short` | **44 passed, 1 warning in 19.03s** (`0` failed, `0` skipped) |
| Full Backend Regression Suite | `.\.venv\Scripts\pytest.exe backend\tests -v --tb=short` | **193 passed, 1 warning in 47.96s** (`0` failed, `0` skipped) |
| Alembic Head Check | `.\.venv\Scripts\alembic.exe -c alembic.ini current` | **`0007_phase4g2_calendar_registry (head)`** |
| Diff Hygiene & Cleanliness | `git rev-parse HEAD; git diff --check; git status --short` | `HEAD = 1be69cb2cfe2f27311a18389514757b1bb90aa92`; `git diff --check` exited `0` |
| Snapshot & Integrity Audit | `.\.venv\Scripts\python.exe ...\scratch\audit_step4c_summary.py` | Exit `0`; verified SHA-256 parity across `v2`, `v3`, `v4`, `v1` immutability, FK/integrity checks, sample CSV hash, zero secret/unofficial-host/weekday leakage |

*(Warning noted: `StarletteDeprecationWarning` from `fastapi/testclient.py:1` regarding `httpx` in the `.venv` environment.)*

---

## 8. Remaining Scope & Explicit Stop Point

- **Architecture Boundary:** Candidates `v2`, `v3`, and `v4` were ingested standalone (`base_version_seq=None`) for isolated per-year auditability without inheriting `v1` BSE partial/unverified-window rows. Consolidating verified NSE `2023–2025` (plus future verified BSE / NSE `2026` calendars) into an activatable production snapshot belongs to a later, explicitly authorized publication/activation step.
- **No Step 4D or Activation Started:** No candidate version was activated, promoted, or published. No Git stage, commit, tag, or push was executed. Live trading remains disabled.
