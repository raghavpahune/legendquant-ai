# PHASE 4G-2 STEP 4D — INDEPENDENT NSE CANDIDATE CALENDAR VERIFICATION REPORT

**Repository:** `C:\Users\Lenovo\legendquant-ai`  
**Branch:** `master`  
**Git HEAD:** `1be69cb2cfe2f27311a18389514757b1bb90aa92` (`docs(research): finalize open-source component audit and integration roadmap`)  
**Alembic Revision:** `0007_phase4g2_calendar_registry (head)`  
**Active Runtime Registry:** `version_seq = 1` (`cal-v1-initial-unverified-seed`, **UNCHANGED**)  
**Audit Scope Guarantee:** Read-only independent audit against primary official NSE source files + isolated temporary DB tests. Zero candidate manifests modified, zero candidate versions activated/promoted, zero source documents edited, and zero Git staging/commits/tags/pushes performed.

---

## Executive Verdict by Candidate Version

| Candidate Version | Tag | Overall Classification | Summary Rationale |
| :--- | :--- | :--- | :--- |
| **`v2` (NSE 2023)** | `nse-cm-2023-candidate-v1` | **`FAILED`** | All 15 holidays, names, Bakri Id shift (`2023-06-28` -> `2023-06-29`), and Diwali Muhurat (`2023-11-12`) match primary circulars (`246` open / `119` closed days), **however** `nse_2023_candidate_manifest.json` and persisted DB `v2` mislabel **`2023-03-15` (Wednesday)** as `session_site="DR"` (`"Live trading from DR site"`), contradicting `NSE/CMTR/55911` Page 1 which explicitly designates `March 15, 2023` as **`Primary site`** (`PR`). |
| **`v3` (NSE 2024)** | `nse-cm-2024-candidate-v1` | **`VERIFIED WITH LIMITATIONS`** | Zero missing/unexpected holidays (`16`), exact holiday names, `2024-01-20` PR regular session, `2024-01-22` holiday, withdrawn `MSD/59999, 60300, 60318`, split PR/DR sessions (`2024-03-02`, `2024-05-18`), elections (`2024-05-20`, `2024-11-20`), mock/DR dates (`2024-03-23`..`28`, `2024-09-28`..`10-01`), and `2024-11-01` Muhurat (`249` open / `117` closed leap-year days). Subject to scope limitations in §14. |
| **`v4` (NSE 2025)** | `nse-cm-2025-candidate-v1` | **`VERIFIED WITH LIMITATIONS`** | Zero missing/unexpected holidays (`13`), exact holiday names, `2025-02-01` Union Budget session (`09:15–15:30 IST`), `2025-03-08`..`13` & `2025-09-18`..`19` DR periods, and `2025-10-21` afternoon Muhurat (`13:45–14:45 IST`) (`249` open / `116` closed days). Subject to scope limitations in §14. |

---

## 1. Baseline Git & Database State

| Item | Observed Value |
| :--- | :--- |
| Repository & Branch | `C:\Users\Lenovo\legendquant-ai` (`master`) |
| Git HEAD | `1be69cb2cfe2f27311a18389514757b1bb90aa92` |
| Alembic Head | `0007_phase4g2_calendar_registry (head)` |
| Live DB (`data/legendquant.db`) | `720,896` B, SHA-256 `f0f4d1bcf572aeb706a9536718f660d9f92f9027f2d77db4c7b0b1b0eaf2295b` (byte-identical before & after audit) |
| Step 4C Pre-Backup DB | `legendquant_step4c_pre_backup.db` (`573,440` B, SHA-256 `6cf25520a1d30159206666d2364cc1073feb1bc75cc3f162459d64e8b33667e4`, preserved intact) |
| Active Version (`calendar_registry_state`) | `singleton_id = 1`, `active_version_seq = 1` (`cal-v1-initial-unverified-seed`, `bffd5d74d2dfd95c1c0228dace64aff25992469b1b7cdaa38379be40e48025d0`, `NSE=unverified` `2024–2026`, `BSE=partial` `2023–2026`, `0` complete active years) |
| Live Trading Guard | Permanently disabled (`live_trading_enabled = false`) |

---

## 2. Independent Source-Document Inventory

All `28` primary documents referenced across the three manifests (`5` for 2023, `17` for 2024, `6` for 2025) were located inside local Step 4B primary archives under `<appDataDir>\brain\ff5712c5-68f1-4ee6-9c45-8bfc7deb05c6\scratch\official_docs*` (`0` missing files), extracted cleanly where archived in `.zip`, and inspected page-by-page directly via rendered page + extracted PDF text:

- **Segment Verification:** Every included document originates from `https://nsearchives.nseindia.com/content/circulars/` (`CMTR`, `MSD`, or `NCL/CMPT`). Although NSE's API metadata tags multi-segment notices under varying `circDepartment` labels (e.g., `"Emerge"` for `CMTR/57285`, `"Debt Segment"` for `MSD/70263`), direct page inspection confirms every document header/body covers **Capital Market / Equity (`CM`)**. Currency Derivatives circulars (`NSE/CD/58620`, `NSE/CD/63952`, `NSE/CD/70033`) are properly excluded from Equity overrides.
- **API Sweep Completeness:** Cross-checked against the `2022-12-01` .. `2025-12-31` Equities circular sweep in `nse_circulars_sweep_2023_2026.json` (`20,069` records across 2023–2025 windows: `6,287` + `6,817` + `6,965`): zero uncaptured Equity trading holidays, special weekend live sessions, election closures, Budget sessions, or Muhurat sessions exist. Auxiliary notices (`NSE/CMTR/55905`, `58277`, `61274`, `67036` eOFS DR drills; `NSE/CMTR/61805` Auction timings; `NSE/MSD/60678` routine mock schedule; routine Saturday mock circulars) neither open non-trading days nor close continuous Equity trading hours (`09:15–15:30 IST`).
- **Corroborating Archive Inspections Completed Directly:** Unzipped inner `CMTR57285.pdf`, `GazetteSearchaspx__2__230627_105509.pdf`, `CMTR60338.pdf`, `Maharashtra Government Notification_19_01_2024.pdf`, `RBI Press Release 2023-2024 1716.pdf`, plus `NSE/SURV/60342` and `NCL/CMPT/60026`.

---

## 3. Source & Manifest SHA-256 Hashes

All 28 primary source files matched their manifest `bytes` and `source_sha256` 100% (`0` mismatches), and all 3 DB candidate `manifest_sha256` digests matched `load_candidate_manifest_bundle(...)` recomputation 100%:

- **Manifest JSON File Hashes:**
  - `nse_2023_candidate_manifest.json`: `40,821` B, file SHA-256 `c7bdaf3bb572027a8ad522d6a04e4986a5de2a7e091258fdd88ee83f64bd6e6f`
  - `nse_2024_candidate_manifest.json`: `61,072` B, file SHA-256 `a20e3086f0c2503bc6841e5da5160045d1aa407d22433578bc2d4724b66defb7`
  - `nse_2025_candidate_manifest.json`: `37,241` B, file SHA-256 `b8d585772e56b12aca8886ef0bb55b6798af94ab3ded02624f1ce9da3af6042f`
  - `test_calendar_nse_step4d_verification.py`: `20,030` B, SHA-256 `8b91316d1a0c7ca53480af1e73c20de1d83d2cfb5dcd92322a1c8626ef652d4e`
- **Database Snapshot Digest Parity:**
  - `v2` (`nse-cm-2023-candidate-v1`): DB == Computed `ea6d5130deedb11928989d8217e6995e22addd1cc0be6ca709a9cf947f93be60` (`match=True`)
  - `v3` (`nse-cm-2024-candidate-v1`): DB == Computed `9f3386e242e55446faf8d6c2e878c441f73f2c10e846bc2f057c1aebc4aac87f` (`match=True`)
  - `v4` (`nse-cm-2025-candidate-v1`): DB == Computed `49a180d5ac1eba72b7116cfbdd6d1e837782f1914a8a0edd8481b7957ca57689` (`match=True`)

### Source File Checksum Verification Summary

- **2023 (`5/5` matched on disk):**
  - `NSE/CMTR/54757`: `97,353` B, `035ea9a4178e322549b87c6d72f7fc74c7cec06e2d6074c01ac2a7e6a5a7b621`
  - `NSE/CMTR/57285` (`.zip`): `297,472` B, `3fb71dc522449ca306e0e947f56cfba9e41016a54042689659bc85d35f38615d` (`CMTR57285.pdf`: `68,844` B, `f8294598d95fb8b070d59272a06621f8ac2a16755767b59ef95a5dc82f48dec3`; Gazette: `267,760` B, `817a7bef5ebcf228c3ffe746fceb9860694e667117a30980f426f59158650db1`)
  - `NSE/CMTR/59124`: `70,960` B, `09f80430f3ec95aeaeeb98938124273892abccc38a7aaa440b38a6426b428c21`
  - `NSE/CMTR/55911`: `150,113` B, `48be9e2530751f57fb6707f996eae9ad12af92c0c44a0be7ef38f1b33e452a98`
  - `NSE/CMTR/58291`: `149,368` B, `f873609689188c85cd1770848ecef8626417f086e2f7cf8cf670234a99778bc3`
- **2024 (`17/17` matched on disk):**
  - `NSE/CMTR/59722`: `97,711` B, `7157229ba94c179d280dd0d732da56d0992c482e862fac72d9d3879626c77c8a`
  - `NSE/MSD/59999` (`superseded`): `157,039` B, `614b965d1152ed636052e983a01206117ff6af224365348fa00b7165a6baa243`
  - `NSE/MSD/60300` (`superseded`): `174,617` B, `96dc70980bcbc2fab13c10300aad16e0664bbca8b56b15a6a212145c1564e3be`
  - `NSE/MSD/60318` (`superseded`): `134,609` B, `55f804597dac4d7635e790edc0972ac022b4da2bf25c9e1197f6c6d0f6bf40`
  - `NSE/MSD/60340`: `89,845` B, `6d165b8d132b7b430ae79032356ea331fab3d852192b74df4bc9e56722f54cdd`
  - `NSE/CMTR/60338` (`.zip`): `501,069` B, `c70a96e353be65fa1905057300ddd0cb8823fb8398bb3b9e13d95fbe166888b2` (`CMTR60338.pdf`: `68,245` B, `e848537f183da42ed5adf355b520e5cfbeaae8355ba5c3384d451f23be45548c`; MH Govt: `147,019` B, `5a548746cdbeb248eacad733540b63c8f4eb068338f3d253b497247a886a4089`; RBI PR `2023-2024/1716`: `313,420` B, `5991429382f2b9329b18008118cc0f945130106d6e777fddf04b663cf2d64248`)
  - `NCL/CMPT/60343`: `301,064` B, `9236595e1d85a2c58abaa9d6a8e2d148f8ca7fdd696faa20407e91b233840361`
  - `NSE/MSD/60677`: `163,493` B, `04b67f39314bae95672d86497c28cbed6cea698ad6f029ba47ef74feb9f6da91`
  - `NSE/MSD/60929`: `150,082` B, `acd1902566c1ec855deee0f8f3384a6417987203f2882d89ed1e2ddaae364e7f`
  - `NSE/MSD/60942`: `87,271` B, `9129c15ab9fd56e48de9ed1bc84f5ba9245b6be409c36ab22db5b1e444ee975d`
  - `NSE/CMTR/61302`: `184,099` B, `cf567916ff09978c84a13499fd3c8d554fcbe1b13dc825e1a13b00ddb735721d`
  - `NSE/CMTR/61518`: `68,003` B, `8f44e5dab885e081e9809aa41cbc6017309cf35281d29655a219d822e6f31a39`
  - `NSE/MSD/61893`: `135,194` B, `2483f60d67c34231d6fd25024cf5767c031b234196a7a475535d434cd4e758c8`
  - `NSE/MSD/62061`: `169,048` B, `8257dcb8ac4f5853f66a508283e2b5ffe095be8068014409a3ee5f005ae06cbb`
  - `NSE/CMTR/64204`: `153,670` B, `84d525590768874d6b001d65f09e13fe8f0c4e03d11adbc1d55151ce64154ab8`
  - `NSE/CMTR/64628`: `73,602` B, `dd1b8bc34a4b3c2900002341c41e4b8f165af862a74fd2a5bfb1355b0afec4a8`
  - `NSE/CMTR/64960`: `68,117` B, `342b404b2f6631e8d2b74bb203e53faeb5e8b02abc21eb31094ef0c53b168e31`
- **2025 (`6/6` matched on disk):**
  - `NSE/CMTR/65587`: `96,234` B, `1e0f85615fbbcde9243dd6cafbbad4d9b581b8d2467fd9e27c0a4fe42a720c7d`
  - `NSE/CMTR/65729`: `117,525` B, `84d12e29654e75f77baa0b9064a26f6d0e4c3ff58e64df14e01247a0c15a91be`
  - `NSE/MSD/66381`: `71,438` B, `3f7b5c68e66fd67b9021149f125d8527ec09e16a2d18ba146fbbd5fc6f58e9ce`
  - `NSE/CMTR/67028`: `152,734` B, `f4829281842f1a7d47808b0246c953343fa0d7cf1ab0380f0ec5c4819361521b`
  - `NSE/MSD/70263`: `142,056` B, `71eb1f79fba85916d10a00d089663aeacd38534abb075bb759d9e17a5ec8b61f`
  - `NSE/CMTR/70319`: `87,867` B, `19b7d88003cb05eb8c6abdc8d1bfad5df821a17e4f9ae36f75e327a68a48d258`

---

## 4. Reconstructed Expected Calendars

- **NSE 2023 (`365` days = `246` open + `119` closed):**
  - `15` closed weekday holidays (`01-26`, `03-07`, `03-30`, `04-04`, `04-07`, `04-14`, `05-01`, **`06-29`** [*moved from `06-28`*], `08-15`, `09-19`, `10-02`, `10-24`, `11-14`, `11-27`, `12-25`).
  - `2023-06-28` (Wed): regular open trading day (`09:15–15:30 IST`, `NSE/CMTR/57285`).
  - `2023-11-12` (Sun): open Muhurat (`18:15–19:15 IST`, `NSE/CMTR/59124`).
  - `2023-03-13`..`14`: regular hours on DR site; **`2023-03-15`**: regular hours on **Primary site (`PR`)** (`NSE/CMTR/55911`); `2023-09-11`..`15`: regular hours on DR site (`NSE/CMTR/58291`). Mock Saturdays `2023-03-11`, `2023-09-09` closed.
- **NSE 2024 (`366` days = `249` open + `117` closed):**
  - `16` closed weekday holidays (`01-22`, `01-26`, `03-08`, `03-25`, `03-29`, `04-11`, `04-17`, `05-01`, `05-20`, `06-17`, `07-17`, `08-15`, `10-02`, `11-15`, `11-20`, `12-25`).
  - `4` special sessions: `2024-01-20` (Sat regular PR `09:15–15:30 IST`, `MSD/60340`), `2024-03-02` (Sat PR `09:15–10:00` + DR `11:30–12:30`, `MSD/60677`), `2024-05-18` (Sat PR `09:15–10:00` + DR `11:30–12:30`, `MSD/61893`), `2024-11-01` (Fri Muhurat `18:00–19:00`, `CMTR/64628`).
  - Live DR weekdays: `2024-03-26..28` (`CMTR/61302`), `2024-09-30..10-01` (`CMTR/64204`). Mock Saturdays `2024-03-23`, `2024-09-28` closed.
- **NSE 2025 (`365` days = `249` open + `116` closed):**
  - `13` closed weekday holidays (`02-26`, `03-14`, `03-31`, `04-10`, `04-14`, `04-18`, `05-01`, `08-15`, `08-27`, `10-02`, `10-22`, `11-05`, `12-25`).
  - `2` special sessions: `2025-02-01` (Sat Union Budget `09:15–15:30 IST`, `CMTR/65729`), `2025-10-21` (Tue afternoon Muhurat `13:45–14:45 IST`, `CMTR/70319`).
  - Live DR weekdays: `2025-03-10..13` (`CMTR/67028`), `2025-09-18..19` (`MSD/70263`). Mock Saturday `2025-03-08` closed.

---

## 5. Actual Candidate Calendar Comparison

| Year | DB `version_seq` | Expected Overrides | Actual Overrides | Expected Holidays | Actual Holidays | Full-Year Open / Closed | Manifest/DB Discrepancies |
| :---: | :---: | ---: | ---: | ---: | ---: | :---: | :--- |
| 2023 | `v2` | 30 | 30 | 15 | 15 | `246` / `119` | **1 Error:** `2023-03-15` `session_site="DR"` (expected `"PR"` per `NSE/CMTR/55911` p.1) |
| 2024 | `v3` | 32 | 32 | 16 | 16 | `249` / `117` | **0** in manifest/DB *(note: Step 4C report §4.2 prose typo `2024-03-30` vs true `2024-03-23`)* |
| 2025 | `v4` | 26 | 26 | 13 | 13 | `249` / `116` | **0** |

---

## 6. Missing, Unexpected & Critical Regression Cases

- **Missing Dates:** `[]` (none in 2023, 2024, or 2025).
- **Unexpected Dates:** `[]` (none in 2023, 2024, or 2025).
- **Holiday Name Mismatches:** `[]` (all 15 + 16 + 13 holiday descriptions match the official annual/modification tables).
- **Critical Regression Verification:**
  - **2023:** `2023-06-28` is **NOT** retained as a holiday (resolves `normal`, `is_open=True`, `09:15–15:30 IST`, `NSE/CMTR/57285`); `2023-06-29` resolves `closed_holiday`; `2023-11-12` resolves `muhurat` (`18:15–19:15 IST`).
  - **2024:** `2024-01-20` resolves `special_weekend`, `is_open=True`, `PR`, `09:15–15:30 IST` (`NSE/MSD/60340`); `2024-01-22` resolves `closed_holiday` (`NSE/CMTR/60338`); withdrawn `MSD/59999`, `60300`, `60318` emit zero overrides; `2024-03-02`, `2024-05-18`, `2024-05-20`, `2024-11-01`, `2024-11-20` all match.
  - **2025:** `2025-02-01` resolves `special_weekend` `09:15–15:30 IST`; `2025-10-21` resolves `muhurat` `13:45–14:45 IST` (timestamps inside morning hours like `10:00 IST` fail closed `is_timestamp_in_session == False`, while `14:00 IST` returns `True`).

---

## 7. Session-Window Verification

- **2023 Muhurat (`2023-11-12`, `CMTR/59124`):** `block_deal 17:45–18:00`, `pre_open 18:00–18:08`, `normal 18:15–19:15`, `closing 19:25–19:35` (`PR`) — **EXACT MATCH**.
- **2023 DR Week (`2023-03-13..15`, `CMTR/55911`):** `2023-03-13` & `2023-03-14` (`DR`, `08:45–16:00`, normal `09:15–15:30`) match; **`2023-03-15` ERROR:** `CMTR55911.pdf` Page 1 designates `March 15, 2023 | Live Trading | Primary site`, whereas manifest & DB `v2` store `session_site="DR"` on all 5 windows (`08:45–09:00`, `09:00–09:08`, `09:15–15:30`, `14:05–14:20`, `15:40–16:00`) and `evidence_notes="Live trading from DR site..."`.
- **2024 Special & Muhurat Sessions:** `2024-01-20` (`PR` `08:45–16:00`, normal `09:15–15:30`), `2024-03-02` & `2024-05-18` (PR `08:45–09:00`, `09:00–09:08`, `09:15–10:00` + DR `11:15–11:23`, `11:30–12:30`, `12:40–12:50`), `2024-11-01` (`block_deal 17:30–17:45`, `pre_open 17:45–18:00`*, `normal 18:00–19:00`, `closing 19:10–19:20`) — **ALL MATCH OFFICIAL PDF TABLES**.
- **2025 Budget & Muhurat Sessions:** `2025-02-01` (`block_deal 08:45–09:00`, `pre_open 09:00–09:08`, `normal 09:15–15:30`, `block_deal 14:05–14:20`, `post_close 15:40–16:00` `PR`), `2025-10-21` (`block_deal 13:15–13:30`, `pre_open 13:30–13:45`*, `normal 13:45–14:45`, `closing 14:55–15:05` `PR`) — **ALL MATCH OFFICIAL PDF TABLES**.

*\*See §14 Limitation #3 regarding Pre-Open random-closure order-entry sub-windows (`17:45–17:53` and `13:30–13:38`).*

---

## 8. Supersession Audit

- `2023`: `NSE/CMTR/57285` supersedes `NSE/CMTR/54757` on `2023-06-28`; `NSE/CMTR/59124` supersedes `NSE/CMTR/54757`'s `unverified_window` on `2023-11-12`. Zero stale unverified windows or `2023-06-28` holiday claims remain in DB `v2`.
- `2024`: `NSE/MSD/60340` supersedes `NSE/MSD/59999`, `NSE/MSD/60300`, `NSE/MSD/60318` (all 3 retained as `classification="superseded"`, `records=[]`, explicit `superseded_sources` metadata); `NSE/CMTR/60338`, `61518`, `64628`, `64960` cleanly amend/supersede `NSE/CMTR/59722`.
- `2025`: `NSE/CMTR/70319` supersedes `NSE/CMTR/65587`'s `unverified_window` on `2025-10-21`.

---

## 9. Registry Immutability & Read-Only Inspection Audit

- **SQLite Trigger Enforcement:** Tested all `13` triggers on an isolated temp copy of `data/legendquant.db` (`step4d_registry_and_api_audit.py`): every `UPDATE` / `DELETE` across `calendar_registry_versions`, `calendar_registry_state` (delete), `exchange_session_overrides`, `exchange_session_windows`, `calendar_version_overrides`, `exchange_calendar_coverage`, and `calendar_registry_audit_logs` raised `sqlite3.DatabaseError` and aborted.
- **Read-Only API & Domain Inspection:** Authenticated `GET /api/v1/calendar/status`, `/versions`, and `/versions/{2,3,4}` succeeded (`HTTP 200`, `is_active=False` on `v2/v3/v4`, `active_version_seq=1` unchanged before & after). Inspecting `load_versioned_exchange_calendar(session, version_seq=2/3/4)` leaves `v1` active, isolates `BSE` (`CalendarCoverageError`), and fails closed on `2026`/`2027` (`UnverifiedCalendarHorizonError`). Calling `active_cal.resolve_session(..., version_seq=2/3/4)` from the active-only loader rejects inactive `vseq` cleanly (`RegistryNoActiveVersionError`).

---

## 10. Automated Test Results

| Check | Command / Scope | Result |
| :--- | :--- | :--- |
| Step 4D + Calendar Focused Suite | `.\.venv\Scripts\pytest.exe backend\tests\test_calendar_nse_step4d_verification.py backend\tests\test_calendar_nse_candidates.py backend\tests\test_calendar_ingestion.py backend\tests\test_calendar_registry.py backend\tests\test_calendar_api.py backend\tests\test_calendar_consumer_integration.py backend\tests\test_calendar_domain.py -v --tb=short` | **49 passed, 1 warning in 28.36s** (`0` failed, `0` skipped) |
| Full Backend Regression Suite | `.\.venv\Scripts\pytest.exe backend\tests -v --tb=short` | **198 passed, 1 warning in 50.59s** (`0` failed, `0` skipped) |

---

## 11. Database Integrity

- `PRAGMA integrity_check`: `[('ok',)]`
- `PRAGMA foreign_key_check`: `[]` (`0` violations)
- Trigger count: `13` (`BEFORE UPDATE` / `BEFORE DELETE` immutability guards active)
- `data/legendquant.db` SHA-256 unchanged: `f0f4d1bcf572aeb706a9536718f660d9f92f9027f2d77db4c7b0b1b0eaf2295b`

---

## 12. Frozen Dataset Checksum

- `data/sample/lqdemo_daily.csv`: `2,227` bytes, SHA-256 `f99f2cc0379740a42178cfa56464ad95d6f900af83d5091a93831bfa63c53f09` (unchanged).

---

## 13. Git Status & Diff Cleanliness

- **Branch & HEAD:** `master` at `1be69cb2cfe2f27311a18389514757b1bb90aa92`
- **No Staging/Commit/Tag/Push:** Zero Git state mutations executed; Step 4D added only [test_calendar_nse_step4d_verification.py](file:///C:/Users/Lenovo/legendquant-ai/backend/tests/test_calendar_nse_step4d_verification.py) and [PHASE_4G2_STEP_4D_REPORT.md](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_STEP_4D_REPORT.md).

---

## 14. Unresolved Issues, Errors & Limitations

1. **Candidate Defect — `NSE 2023` (`v2`) `2023-03-15` `session_site` Error (`FAILED`):**  
   `nse_2023_candidate_manifest.json` and DB `v2` tag `2023-03-15` (Wednesday) with `session_site="DR"` and `notes="Live trading from DR site as per normal market timings (2023-03-15)"`, whereas primary circular `NSE/CMTR/55911` Page 1 explicitly specifies `March 15, 2023 | Live Trading | Primary site` (`PR`). Market open/close hours (`09:15–15:30 IST`) are unaffected, but site attribution & evidence text are factually incorrect and `v2` is immutable — per Step 4D freeze, NOT modified here.
2. **Documentation Typo in `PHASE_4G2_STEP_4C_REPORT.md` (§4.2 Table):**  
   Prose summary next to `NSE/CMTR/61302` says `Sat mock 2024-03-30`, whereas `nse_2024_candidate_manifest.json` and DB `v3` record the true `CMTR/61302` date `2024-03-23`. *(Per Step 4D freeze, Step 4C report was not altered here.)*
3. **Domain / Sub-Window Scope Limitations (`2024` `v3` & `2025` `v4`):**
   - `2024-11-01` (`CMTR/64628`) and `2025-10-21` (`CMTR/70319`) encode the full table `Pre-Open` bounds (`17:45–18:00` and `13:30–13:45` including buffer/matching), while footnotes place random order-entry close at `17:52–17:53` and `13:37–13:38`.
   - Price-band caps (`5%` on `2024-03-02` & `2024-05-18`), T+0 settlement exclusions (`2024-05-18`, `2025-02-01`), and special Auction/Call Auction Illiquid sub-windows (`CMTR/61805`, Muhurat SPOS/Illiquid) live in window notes rather than typed domain constraints.
   - Routine non-DR Saturday mock circulars are verified via API sweep + default `weekend_closed` baseline rather than ingesting ~40+ individual Saturday mock PDFs per year.
4. **Pending Coverage Outside Step 4C/4D Scope:**
   - **Standalone Single-Year Isolation:** `v2` (2023 only), `v3` (2024 only), `v4` (2025 only) are isolated candidates, not yet consolidated into one multi-year production version.
   - **NSE 2026:** Remains partial/unverified (`v1` still `NSE=unverified`).
   - **BSE 2023–2026:** Remains partial (`v1` only; bulk negative-proof sweep pending).
   - **2027+:** Unpublished/unverified (`UnverifiedCalendarHorizonError`).

---

## 15. Recommendation for Next Phase (Awaiting Explicit Approval)

**STOP before any activation, promotion, or manifest mutation.** Recommended scoped Step 4E correction & consolidation workflow once approved:
1. Correct `2023-03-15` in `nse_2023_candidate_manifest.json` from `session_site="DR"` / `"DR site"` note to **`session_site="PR"`** (`"Live trading resumed on Primary site (PR) per normal market timings"` per `NSE/CMTR/55911`), and fix the `2024-03-30` -> `2024-03-23` prose typo in `PHASE_4G2_STEP_4C_REPORT.md` §4.2.
2. Re-ingest corrected NSE 2023 as a new immutable version (`v5`) with `activate=False` (preserving immutable `v2` and active `v1`), and update Step 4D verification tests to assert `session_site="PR"` on `2023-03-15`.
3. Only in an explicit consolidation/publication step (after full user sign-off) build a multi-year consolidated version (preserving `BSE` `partial` status in `v1` without downgrading fail-closed protections) before any promotion of `Registry v1`.

---

## Step 4E Clarification Addendum (2026-12-20)

- **Historical Findings Preserved:** All original Step 4D findings in §1–§15 above remain unchanged as the authoritative audit record of `v2` (`nse-cm-2023-candidate-v1`), `v3` (`nse-cm-2024-candidate-v1`), and `v4` (`nse-cm-2025-candidate-v1`). Persisted database `v2` remains unmodified, inactive, and classified `FAILED` for its `2023-03-15` `DR` label.
- **Step 4E Corrective Action:** `backend/app/market_data/calendars/nse_2023_candidate_manifest.json` was subsequently updated to `nse-cm-2023-candidate-v2` changing `2023-03-15` (`NSE/CMTR/55911`) windows from `DR` to `PR` and ingested as a new immutable inactive snapshot `v5` (linked to `parent_version_seq = 2`), while leaving `Registry v1` active and `v2`/`v3`/`v4` byte-for-byte unchanged.
- **Step 4C Prose Typo Resolved:** Section 4.2 of `PHASE_4G2_STEP_4C_REPORT.md` was transparently corrected from `2024-03-30` to `2024-03-23` without altering the 2024 manifest or database `v3`. See `PHASE_4G2_STEP_4E_REPORT.md` for full evidence and hashes.
