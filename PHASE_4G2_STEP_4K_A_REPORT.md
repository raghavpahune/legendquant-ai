# PHASE 4G-2 — STEP 4K-A IMPLEMENTATION & VERIFICATION REPORT
## BSE 2023–2025 Inactive Candidates & Dual-Exchange (`NSE+BSE`) Consolidation

**Repository:** `C:\Users\Lenovo\legendquant-ai` (Antigravity Workspace Only — Separate GLM workspace untouched)  
**Branch:** `master`  
**Git HEAD:** `1be69cb2cfe2f27311a18389514757b1bb90aa92` (`docs(research): finalize open-source component audit and integration roadmap`)  
**Alembic Revision:** `0007_phase4g2_calendar_registry`  
**Active Runtime Calendar:** `version_seq = 1` (`cal-v1-initial-unverified-seed`, **UNCHANGED**)  
**Previous Consolidated NSE Candidate:** `version_seq = 6` (`nse-cm-2023-2025-consolidated-v1`, **INACTIVE / UNCHANGED**)  
**New Inactive Candidates Created:** `v7` (`bse-eq-2023-candidate-v1`), `v8` (`bse-eq-2024-candidate-v1`), `v9` (`bse-eq-2025-candidate-v1`), `v10` (`nse-bse-2023-2025-consolidated-v1`)  
**Execution Date (`IST`):** `2026-12-21`

---

## 1. Executive Summary & Verdict

### Verdict: **`PASS`**

Step 4K-A has been completed strictly within the authorized scope of [PHASE_4G2_STEP_4J_REPORT.md](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_STEP_4J_REPORT.md) and [PHASE_4G2_STEP_4J_INDEPENDENT_AUDIT.md](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_STEP_4J_INDEPENDENT_AUDIT.md):

1. Authored and hash-verified three version-controlled official BSE Equity candidate manifests (`2023`, `2024`, `2025`) in [backend/app/market_data/calendars/](file:///C:/Users/Lenovo/legendquant-ai/backend/app/market_data/calendars/__init__.py) using strictly verified primary BSE HTML notices (`46` document citations across `2023` [`11`], `2024` [`21`], and `2025` [`14`], `0` SHA-256 mismatches, `0` non-`200` notices).
2. Rehearsed full ingestion & consolidation safely against an isolated temporary copy of [data/legendquant.db](file:///C:/Users/Lenovo/legendquant-ai/data/legendquant.db) after preserving a byte-identical pre-change backup in `scratch/legendquant_step4ka_pre_backup.db` (`954,368` B, SHA-256 `3022442a3a62c8da0093a30e8981f8e4fad1cb373e616225736eceb66f644870`).
3. Atomically ingested immutable **inactive** single-year BSE candidates **`v7` (`2023`)**, **`v8` (`2024`)**, and **`v9` (`2025`)** plus the dual-exchange consolidated **inactive** candidate **`v10` (`nse-bse-2023-2025-consolidated-v1`, layered atop `v6`)** via [calendar_ingestion.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/services/calendar_ingestion.py).
4. Enforced all four Step 4J BSE authoring constraints (`weekend_holidays` separated from `trading_holidays`, explicit `NORMAL` windows on all open weekday/DR records, strict Commodity/EGR-only evening exclusion on `2024-04-17` & `2024-06-17`, and `superseded` classification with `records=[]` for withdrawn pre-event notices `20231228-43` and `20240424-5`), plus transparent non-blocking attachment notes (`AUD-MIN-02`).
5. Verified zero regressions across all **61** focused calendar tests (`11` suites) and all **210** backend tests (`backend/tests`) while preserving `v1` active, `v2..v6` hashes untouched, `2026` fail-closed (`NSE` unverified / `BSE` partial), `2027+` out-of-horizon fail-closed, `lqdemo_daily.csv` unchanged, zero unrelated application changes, and live trading disabled (`False`).

---

## 2. BSE 2023 Manifest Evidence & Coverage

- **Manifest Path:** [bse_2023_candidate_manifest.json](file:///C:/Users/Lenovo/legendquant-ai/backend/app/market_data/calendars/bse_2023_candidate_manifest.json) (`49,390` B, file SHA-256 `b78449c50f229f97a710f7a8cc728ebcd4c4954476c709518936e76706c7d5cd`)
- **Candidate Version (`DB v7`):** `bse-eq-2023-candidate-v1` (`parent_version_seq = 1`, inactive, `28` overrides, canonical `manifest_sha256 = d7f82958a699bd33ba8c9f53a69e1073ddaaf3dc333b2212d9dc94d146841042`, `source_bundle_sha256 = 0a8bccbd0f8ab08814a7a35536d019bf04408dd1155f061414df110ea2fc8b6b`)
- **Annual Baseline & Full-Year Count:** `20221208-31` (`2022-12-08`, `127,093` B HTML) + WebForms archive negative proof (`2022-12-01..2023-12-31`, `0` truncations) -> **`246` open trading days / `119` closed days** across `365` calendar days (`100%` daily parity with NSE 2023).
- **Closed Weekdays (`15` `trading_holidays`):** `2023-01-26`, `2023-03-07`, `2023-03-30`, `2023-04-04`, `2023-04-07`, `2023-04-14`, `2023-05-01`, `2023-06-29` *(Bakri Eid rescheduled from Jun 28 via `20230627-2`)*, `2023-08-15`, `2023-09-19`, `2023-10-02`, `2023-10-24`, `2023-11-14`, `2023-11-27`, `2023-12-25`.
- **Scheduled Weekend Holidays (`3` `weekend_holidays`):** `2023-02-18` (Sat), `2023-04-22` (Sat), `2023-07-29` (Sat).
- **Special, DR/PR & Mock Handling:**
  - `2023-06-28`: Restored `normal` trading (`PR`, explicit 6-window Equity schedule `09:15–15:30` continuous) via `20230627-2` superseding `20221208-31` (`20230627-4` clarification carries `records=[]`).
  - `2023-11-12` (Sun): `muhurat` via `20231027-40` superseding `20221208-31` (`17:45–18:00` block_deal, `18:00–18:15` pre_open, `18:15–19:15` `normal`, `19:15–19:25` closing, `19:25–19:35` post_close).
  - Live DR/PR weekday runs: `2023-05-02..05` (`DR`, `20230429-3`, incl. May 05 Buddha Pournima settlement-only holiday), `2023-12-26..27` (`DR`, `20231223-1`), `2023-12-28` (`PR` switchback, `20231228-1` — `"onwards"` not projected onto Sat/Sun Dec 30–31).
  - Mock Saturday `2023-05-06` (`20230429-3`) mapped as `weekend_closed`; corroborating notices `20221219-12` (12 Sat mocks), `20221221-1` (settlement holidays), `20230927-65` (Id-E-Milad settlement shift), `20230110-20` (SEBI outage SOP) carry `records=[]`.

---

## 3. BSE 2024 Manifest Evidence & Coverage

- **Manifest Path:** [bse_2024_candidate_manifest.json](file:///C:/Users/Lenovo/legendquant-ai/backend/app/market_data/calendars/bse_2024_candidate_manifest.json) (`75,986` B, file SHA-256 `3d9ff7f2064c137060f51b9570fd0604c42a3cf34e8777925c48abb4e0af3e9f`)
- **Candidate Version (`DB v8`):** `bse-eq-2024-candidate-v1` (`parent_version_seq = 1`, inactive, `33` overrides, canonical `manifest_sha256 = 538664042bf5fc299e4b5020101901df17540db7d9a1c96c925eadc3fc520ce3`, `source_bundle_sha256 = f0127d4c088f6ffcbf102481773dba2e2845ae7da1e7c235536290c412b56c4f`)
- **Annual Baseline & Full-Year Count:** `20231212-40` (`2023-12-12`, `160,005` B HTML) + WebForms sweep (`2024-01-01..2024-12-31`, `0` truncations) -> **`249` open trading days / `117` closed days** across `366` leap-year days (`100%` daily parity with NSE 2024; resolves all 5 previously unverified BSE 2024 dates in `v1`).
- **Closed Weekdays (`16` `trading_holidays`):** `2024-01-22` (`20240119-39`), `2024-01-26`, `2024-03-08`, `2024-03-25`, `2024-03-29`, `2024-04-11`, `2024-04-17`, `2024-05-01`, `2024-05-20` (`20240408-25`), `2024-06-17`, `2024-07-17`, `2024-08-15`, `2024-10-02`, `2024-11-15`, `2024-11-20` (`20241108-19`), `2024-12-25`.
- **Scheduled Weekend Holidays (`5` `weekend_holidays`):** `2024-04-14` (Sun), `2024-04-21` (Sun), `2024-09-07` (Sat), `2024-10-12` (Sat), `2024-11-02` (Sat).
- **Special Sessions, Supersessions & Multi-Segment Safety:**
  - `2024-01-20` (Sat `special_weekend`): `20240119-37` withdraws PR->DR split (`20231228-43` marked `classification="superseded", records=[]`) and executes full regular `PR` session (`09:15–15:30` continuous, resolved from standard BSE Equity baseline schedule per `AUD-MIN-02`).
  - `2024-03-02` & `2024-05-18` (Sat `special_weekend`): split `PR` (`09:15–10:00`) -> `DR` (`11:30–12:30` normal, `12:30–12:40` closing, `12:40–12:50` post_close) via `20240214-20` (`20240302-3` & `20240214-31` carry `records=[]`) and `20240507-18`.
  - `2024-11-01` (Fri `muhurat`): `20241019-1` superseding `20231212-40` (`17:30–17:45` block_deal, `17:45–18:00` pre_open, `18:00–19:00` `normal`, `19:00–19:10` closing, `19:10–19:20` post_close).
  - **Commodity/EGR vs Equity Separation Enforced:** `20240417-2` (`2024-04-17` Commodity/EGR-only evening) and `20240613-6` (`2024-06-17` Commodity/EGR-only second session) emit ONLY Equity trading days (`2024-04-18` `PR`, `2024-06-18..19` `DR`); Ram Navami (`2024-04-17`) and Bakri Id (`2024-06-17`) remain strictly `closed_holiday`.
  - **DR Deferral Chain:** `20240424-5` marked `classification="superseded", records=[]`; `20240426-3` supersedes `20240424-5` and sets `2024-04-29..30` explicitly to `PR`.
  - Additional DR & corroborating docs: `20240416-1` (`Apr 16 DR`), `20241218-54` (`Dec 23–24 DR`), `20231220-35`, `20231228-65`, `20240914-5`, `20241113-31` (`records=[]`).

---

## 4. BSE 2025 Manifest Evidence & Coverage

- **Manifest Path:** [bse_2025_candidate_manifest.json](file:///C:/Users/Lenovo/legendquant-ai/backend/app/market_data/calendars/bse_2025_candidate_manifest.json) (`49,675` B, file SHA-256 `48daf967a1cfa167680a99f40cf98779bab14291f57522eea62c4e197b074894`)
- **Candidate Version (`DB v9`):** `bse-eq-2025-candidate-v1` (`parent_version_seq = 1`, inactive, `27` overrides, canonical `manifest_sha256 = 01ca789eb18b385c060e9533096e771e1339ebe5ae7a298864caf344aa09af6c`, `source_bundle_sha256 = 59f7db196cab7afc32332a3764d25b6f1458ff33f1a0fd57e8e7cd4653ac8050`)
- **Annual Baseline & Full-Year Count:** `20241213-30` (`2024-12-13`, `104,056` B HTML) + WebForms sweep (`2025-01-01..2025-12-31`, `0` truncations) -> **`249` open trading days / `116` closed days** across `365` days (`100%` daily parity with NSE 2025).
- **Closed Weekdays (`13` `trading_holidays`):** `2025-02-26`, `2025-03-14`, `2025-03-31`, `2025-04-10`, `2025-04-14`, `2025-04-18`, `2025-05-01`, `2025-08-15`, `2025-08-27`, `2025-10-02`, `2025-10-22`, `2025-11-05`, `2025-12-25`.
- **Scheduled Weekend Holidays (`4` `weekend_holidays`):** `2025-01-26` (Sun), `2025-04-06` (Sun), `2025-06-07` (Sat), `2025-07-06` (Sun).
- **Special, DR & Mock Handling:**
  - `2025-02-01` (Sat `special_weekend`): Union Budget 2025–26 (`20241223-12`, regular 6-window `PR` Equity schedule `09:15–15:30`, `T+0` & auction closed).
  - `2025-10-21` (Tue `muhurat`): Afternoon Diwali Muhurat (`20250922-21` superseding `20241213-30`; `13:15–13:30` block_deal, `13:30–13:45` pre_open, `13:45–14:45` `normal`, `14:45–14:55` closing, `14:55–15:05` post_close).
  - Weekday DR runs: `2025-06-18..20` (`20250618-1`), `2025-12-26`, `2025-12-29`, `2025-12-30` (`20251226-1`; Sat `Dec 27` & Sun `Dec 28` kept closed).
  - Non-live Saturday mocks: `2025-03-29` (`20250329-1` -> `weekend_closed`; `20250329-2` -> `records=[]`) and `2025-12-13` (`20251213-1` -> `weekend_closed`; `20251213-2` -> `records=[]`), plus corroborating `20241224-39`, `20241231-65`, `20250904-56`, `20251009-7`, `20251121-69` (`records=[]`).

---

## 5. Source-Document Inventory & SHA-256 Verification

All **`46`** primary BSE notice citations (`11` in 2023 + `21` in 2024 + `14` in 2025; `46` unique HTML files in scratch `bse_notices/*.html`) were verified directly via `load_candidate_manifest_bundle(..., raw_artifacts_by_circular_id=...)` against raw disk bytes (`46/46` exact SHA-256 and size matches; `_validate_source_url` host checks `bseindia.com` `46/46` passed):

### 5.1 BSE 2023 Documents (`11` Notices)

| Notice ID | Pub Date | Fmt | Bytes | Classification | Recs | Source SHA-256 |
|---|---|---|---:|---|---:|---|
| `20221208-31` | `2022-12-08` | `html` | `127,093` | `complete` (Annual) | `19` | `f1faa1a6e17ef2ae860345045cb1e7f19b9e488c5151e2f06362637718ca04ca` |
| `20230627-2` | `2023-06-27` | `html` | `28,470` | `complete` *(sup `20221208-31`)* | `2` | `f9fc8ff9e32dd736e309fa5112edcee75525796e9e80107523a12495c5a21b8d` |
| `20230627-4` | `2023-06-27` | `html` | `28,667` | `complete` | `0` | `3b7cb7cf307d18c83896cf1bb471a3552719a965ba633bc46d81ba0c80216ee8` |
| `20231027-40` | `2023-10-27` | `html` | `122,931` | `complete` *(sup `20221208-31`)* | `1` | `40cd6c476237cf3b0bbd5093bfb6b11b7b986c814243804dfa6a5f349ebd4868` |
| `20230429-3` | `2023-04-29` | `html` | `84,022` | `complete` | `5` | `3442ce7a4d67189ba80d25e209e2ac94aaaf3a912ca82d886bb0323230d074e3` |
| `20231223-1` | `2023-12-23` | `html` | `276,968` | `complete` | `2` | `945bf064b84a2b155c5202cb69516a63e4b58dc9916ca07b9fef99542b1138a1` |
| `20231228-1` | `2023-12-28` | `html` | `55,329` | `complete` | `1` | `71ebf44ee30514e437f51c8ea669cefea6e013f1b8de6ad4dfd7fa4a2b4c0e3d` |
| `20221219-12` | `2022-12-19` | `html` | `90,229` | `complete` | `0` | `faf9b652845332aab18e43024c769b23f847751dbc27daf8484a3aa26de27f97` |
| `20221221-1` | `2022-12-21` | `html` | `173,975` | `complete` | `0` | `0a039348c02f1c5ee40863c7147b97481d0b5d1edf297608bc319a522e0baf31` |
| `20230927-65` | `2023-09-27` | `html` | `98,676` | `complete` | `0` | `800d6059ce4e51c516c16881b2d4b3d800de51bfe7db504fc721f07cb8c00dcb` |
| `20230110-20` | `2023-01-10` | `html` | `15,551` | `complete` | `0` | `4d7902acdc1da1c380b395dfc4c967b8069eeae9a5cfc11c5f5c5ddc53d5aaed` |

### 5.2 BSE 2024 Documents (`21` Notices)

| Notice ID | Pub Date | Fmt | Bytes | Classification | Recs | Source SHA-256 |
|---|---|---|---:|---|---:|---|
| `20231212-40` | `2023-12-12` | `html` | `160,005` | `complete` (Annual) | `19` | `f3ca7718db51cdef3e371654077b75488b2bb954190e5711fe99c2841c11cd90` |
| `20231228-43` | `2023-12-28` | `html` | `235,141` | `superseded` | `0` | `793a9650215c4b9cabe6f7aaab7141503b097baa2d6e1b0e3b1486d5f9e71178` |
| `20240119-37` | `2024-01-19` | `html` | `18,848` | `complete` *(sup `20231228-43`)* | `1` | `22de0aa5aa3df9b58c28fe091e0526474e5c800e13751a231a2af856f728304b` |
| `20240119-39` | `2024-01-19` | `html` | `16,541` | `complete` *(sup `20231212-40`)* | `1` | `6a9bfa629f326aa6fdfafe2f25bd065db63c5d35da14be912d0bbca59db93ebe` |
| `20240214-20` | `2024-02-14` | `html` | `219,008` | `complete` | `1` | `78a85955c038fee025218d873b2e0d737168e487c59a7e6e8e576650b82089c1` |
| `20240214-31` | `2024-02-14` | `html` | `19,099` | `complete` | `0` | `353601fa5f3bbfe95dbe2e93366cb175e19bbbd184c743a3ee72ee1bb9bc7730` |
| `20240302-3` | `2024-03-02` | `html` | `117,336` | `complete` | `0` | `952d0c4a20edbf21b3d4a0106dc4e04878b2b81c7d52d5f4e495917528cb6c9f` |
| `20240408-25` | `2024-04-08` | `html` | `11,117` | `complete` *(sup `20231212-40`)* | `1` | `7090fb306619ab377a85537e918173053e663ba5ae9829b38ee0f5c874b4fff7` |
| `20240416-1` | `2024-04-16` | `html` | `62,720` | `complete` | `1` | `bed72eb56797e78d8e2471f8defa1f1f74a4cadf18b6af12e8b53fb78f78bc0a` |
| `20240417-2` | `2024-04-17` | `html` | `46,773` | `complete` | `1` | `bb64df7eecc7d76eaf511acf46c8fef78542c9ee1e4f013a02fc06f046cd5158` |
| `20240424-5` | `2024-04-24` | `html` | `268,595` | `superseded` | `0` | `7d139a5447bea06cb9e5770e30bc6c2c6d51c1c98c3710c329aa6c15e5001e96` |
| `20240426-3` | `2024-04-26` | `html` | `16,763` | `complete` *(sup `20240424-5`)* | `2` | `395ed712e4f56dcbbe20465306d18ea03b6844687c73b6ef50930c4e9d3468bc` |
| `20240507-18` | `2024-05-07` | `html` | `236,033` | `complete` | `1` | `7e88dee9e4cff885857a0399133a53fbda8c3912face92a92b9b069f7d285b33` |
| `20240613-6` | `2024-06-13` | `html` | `271,350` | `complete` | `2` | `e22d8237aa3f2656802f06cc278e1312a76ab50c8a089cda29c1cdb9a185c457` |
| `20241019-1` | `2024-10-19` | `html` | `122,997` | `complete` *(sup `20231212-40`)* | `1` | `9fa53ba25beabf6242e3795ae081c0b8c5f8a9543cbf446cd60b2a81759afc3b` |
| `20241108-19` | `2024-11-08` | `html` | `11,457` | `complete` *(sup `20231212-40`)* | `1` | `9d06000bde01f6bab6445ff43e1e8bcc99d4fc0a0284cffa590a7c39aed1f7d9` |
| `20241113-31` | `2024-11-13` | `html` | `28,482` | `complete` | `0` | `e48b40f432893f17ed007793feeeb6bfe08f5a642a3b15dfae24e203d1ef980a` |
| `20241218-54` | `2024-12-18` | `html` | `195,712` | `complete` | `2` | `a1d2d722c83bc466533270e07d6a9490e01512676214fd6a52c109f7da173197` |
| `20231220-35` | `2023-12-20` | `html` | `77,702` | `complete` | `0` | `246dc2ccc297b176aa912100bd892021d04124f651ba920cee298645a85afadc` |
| `20231228-65` | `2023-12-28` | `html` | `167,550` | `complete` | `0` | `42288c417e3ac75ff7c87fa69ff76859749c8abdfbef708836fa0064c23a09ee` |
| `20240914-5` | `2024-09-14` | `html` | `13,876` | `complete` | `0` | `840278febba6c5cb5ecb4fa393c728067331ae360eea5e11849bebbaec72a6b9` |

### 5.3 BSE 2025 Documents (`14` Notices)

| Notice ID | Pub Date | Fmt | Bytes | Classification | Recs | Source SHA-256 |
|---|---|---|---:|---|---:|---|
| `20241213-30` | `2024-12-13` | `html` | `104,056` | `complete` (Annual) | `18` | `0a24893aefec8e284cd4b197573425ad92ff7adb34952946a882a759f0a40578` |
| `20241223-12` | `2024-12-23` | `html` | `152,176` | `complete` | `1` | `1e31879b02dee833982fcf9b3d1bafde064545a8e5dfc3cf8b75afa8045eb419` |
| `20250922-21` | `2025-09-22` | `html` | `75,334` | `complete` *(sup `20241213-30`)* | `1` | `5f73944c0b7f2489ccfdfab6dec443c8bdc9fecbd17adb8ec9a6ba836f63cdb4` |
| `20250618-1` | `2025-06-18` | `html` | `66,122` | `complete` | `3` | `bb24dbd0fe1804a9a84b597308c643f13be70f6c961e50dcfa7676ac94899ee5` |
| `20251226-1` | `2025-12-26` | `html` | `67,027` | `complete` | `3` | `92f224aed93db3e2f6279545aba96adabc84fc4420ced4f5297008ab9a2feb5d` |
| `20250329-1` | `2025-03-29` | `html` | `157,885` | `complete` | `1` | `5e6b4c48fff696dbd9ce7f01978e98626cac8728c3bd2a3eaac0e0115b7ac98e` |
| `20250329-2` | `2025-03-29` | `html` | `181,955` | `complete` | `0` | `be8ef0a5b333a86871d86f6c9059fced2768d6112d089a613eec33e74cf1adf4` |
| `20251213-1` | `2025-12-13` | `html` | `9,437` | `complete` | `1` | `36acf242a36199f8478932387ddaa64167d1c27f3c318f5e592144a5c70012aa` |
| `20251213-2` | `2025-12-13` | `html` | `9,031` | `complete` | `0` | `b20675514ee6c6570c73bdd321c162033bc90a315e856e73f40637782b5c31b2` |
| `20241224-39` | `2024-12-24` | `html` | `55,807` | `complete` | `0` | `898ca81642a41f47238bf17976d53c4c5daf9b8dd525d73890558ceece178142` |
| `20241231-65` | `2024-12-31` | `html` | `162,989` | `complete` | `0` | `1654bce37741d8599f0c8436179f8f9e374bcba8716bc50207a2dab59d65e0d1` |
| `20250904-56` | `2025-09-04` | `html` | `46,145` | `complete` | `0` | `f726f0e336bb4816720c236212f2d67a956d1c70c141df195bd5feba99d08282` |
| `20251009-7` | `2025-10-09` | `html` | `10,027` | `complete` | `0` | `e2e99572335eaf130def342f290881977ff880ebb4e86a916862a9444fd1c097` |
| `20251121-69` | `2025-11-21` | `html` | `18,820` | `complete` | `0` | `f7a909b8b7da0899b0f6a11a0211b8200280ced24508c8431911060c86300ca7` |

*(Plus NSE `2023–2025` baseline manifests verified identically via `28` cached official NSE PDF/ZIP artifacts in [PHASE_4G2_STEP_4G_REPORT.md](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_STEP_4G_REPORT.md).)*

---

## 6. Consolidated Dual-Exchange Candidate (`v10`) Details & Manifest Hash

- **Version Seq / Tag:** `version_seq = 10` / **`nse-bse-2023-2025-consolidated-v1`**
- **Parent Lineage:** `parent_version_seq = 6` (`nse-cm-2023-2025-consolidated-v1`), preserving `v6` and `v1..v5` immutable and unmodified
- **Activation State:** **`activated = False` (INACTIVE)**; attempting `activate=True` raises `CalendarCoverageError` fail-closed
- **Canonical `manifest_sha256`:** `221de7980fa60ec9cd6f6f0c13cf6ecfbc0991de4bda545a6b4304fcefb4ffc9`
- **Source Bundle SHA-256 (`46` BSE docs layered atop `v6`):** `ceb7b5b9ea7fa8214eff9e372419baff693d6136e9c6c513b2f0f052bfe329bd`
- **Audit Log ID:** `7cb0dc05-589a-42e7-b358-00c967eed248` (`action='version_created'`, `actor='step4ka_dual_exchange_consolidation'`)
- **Exchange Coverage Matrix (`v10`):**
  - `NSE 2023`: `complete` (`NSE/CMTR/54757`, `30` overrides — carried unchanged from `v6`)
  - `NSE 2024`: `complete` (`NSE/CMTR/59722`, `32` overrides — carried unchanged from `v6`)
  - `NSE 2025`: `complete` (`NSE/CMTR/65587`, `26` overrides — carried unchanged from `v6`)
  - `NSE 2026`: `unverified` (`0` overrides — carried unchanged from `v6`, fail-closed)
  - `BSE 2023`: `complete` (`20221208-31`, `28` overrides — slice hash exact match with `v7`)
  - `BSE 2024`: `complete` (`20231212-40`, `33` overrides — slice hash exact match with `v8`)
  - `BSE 2025`: `complete` (`20241213-30`, `27` overrides — slice hash exact match with `v9`)
  - `BSE 2026`: `partial` (`20251212-8`, `17` overrides — all `17` `override_id` links carried unchanged from `v1`/`v6`, fail-closed)
- **Total Overrides in `v10`:** **`193`** (`88` NSE `2023–2025` + `88` BSE `2023–2025` + `17` BSE `2026`), `0` duplicate `(exchange, session_date)` keys, `100%` daily NSE/BSE trading-day parity (`246` / `249` / `249`).

---

## 7. Candidate Registry Status (`v1..v10`)

| `version_seq` | `version_tag` | Parent | Status | Source Summary | Canonical `manifest_sha256` |
|---:|---|---:|---|---|---|
| `1` | `cal-v1-initial-unverified-seed` | `NULL` | **ACTIVE** | `NSE: unverified \| BSE: partial (7 HTTP-200 Equity/General notices)` | `bffd5d74d2dfd95c1c0228dace64aff25992469b1b7cdaa38379be40e48025d0` |
| `2` | `nse-cm-2023-candidate-v1` | `1` | Inactive | `official_ingestion (5 docs)` | `ea6d5130deedb11928989d8217e6995e22addd1cc0be6ca709a9cf947f93be60` |
| `3` | `nse-cm-2024-candidate-v1` | `1` | Inactive | `official_ingestion (17 docs)` | `9f3386e242e55446faf8d6c2e878c441f73f2c10e846bc2f057c1aebc4aac87f` |
| `4` | `nse-cm-2025-candidate-v1` | `1` | Inactive | `official_ingestion (6 docs)` | `49a180d5ac1eba72b7116cfbdd6d1e837782f1914a8a0edd8481b7957ca57689` |
| `5` | `nse-cm-2023-candidate-v2` | `2` | Inactive | `official_ingestion (5 docs)` | `cbde44ff66ef304258aee804d8072d30cd8549672db6dc01b3a0d46ae5719ebb` |
| `6` | `nse-cm-2023-2025-consolidated-v1` | `1` | Inactive | `official_ingestion (28 docs)` | `276c4017376964a719cd3df0379c9b3769c871e9584b25a215b317a821aad1c4` |
| `7` | `bse-eq-2023-candidate-v1` | `1` | Inactive | `official_ingestion (11 docs)` | `d7f82958a699bd33ba8c9f53a69e1073ddaaf3dc333b2212d9dc94d146841042` |
| `8` | `bse-eq-2024-candidate-v1` | `1` | Inactive | `official_ingestion (21 docs)` | `538664042bf5fc299e4b5020101901df17540db7d9a1c96c925eadc3fc520ce3` |
| `9` | `bse-eq-2025-candidate-v1` | `1` | Inactive | `official_ingestion (14 docs)` | `01ca789eb18b385c060e9533096e771e1339ebe5ae7a298864caf344aa09af6c` |
| `10` | `nse-bse-2023-2025-consolidated-v1` | `6` | Inactive | `official_ingestion (46 docs)` | `221de7980fa60ec9cd6f6f0c13cf6ecfbc0991de4bda545a6b4304fcefb4ffc9` |

---

## 8. Exact Test Results

All test suites ran to completion with exit code `0`, zero failures, and zero skipped tests:

| Suite Scope | Exact Command | Result & Timing |
|---|---|---|
| **11-Module Calendar & Dual-Exchange Suite** | `.\.venv\Scripts\pytest.exe backend\tests\test_calendar_bse_step4ka.py backend\tests\test_calendar_nse_step4g_consolidation.py backend\tests\test_calendar_nse_step4fc_corrections.py backend\tests\test_calendar_nse_step4d_verification.py backend\tests\test_calendar_nse_step4e_correction.py backend\tests\test_calendar_nse_candidates.py backend\tests\test_calendar_ingestion.py backend\tests\test_calendar_registry.py backend\tests\test_calendar_domain.py backend\tests\test_calendar_api.py backend\tests\test_calendar_consumer_integration.py -v --tb=short` | **`61 passed, 0 failed, 0 skipped`** (`1` `StarletteDeprecationWarning` on `httpx`) in `114.18s` |
| **Complete Backend Regression Suite** | `.\.venv\Scripts\pytest.exe backend\tests -v --tb=short` | **`210 passed, 0 failed, 0 skipped`** (`1` `StarletteDeprecationWarning` on `httpx`) in `169.02s` |

---

## 9. Git & Database Safety Verification

- **Git Repository & Branch:** `C:\Users\Lenovo\legendquant-ai`, branch `master`, HEAD **`1be69cb2cfe2f27311a18389514757b1bb90aa92`** (zero commits, tags, pushes, resets, stashes, or amends; GLM workspace untouched).
- **Files Added / Modified in Step 4K-A (`data/legendquant.db` gitignored):**
  1. [bse_2023_candidate_manifest.json](file:///C:/Users/Lenovo/legendquant-ai/backend/app/market_data/calendars/bse_2023_candidate_manifest.json) (Added, `49,390` B)
  2. [bse_2024_candidate_manifest.json](file:///C:/Users/Lenovo/legendquant-ai/backend/app/market_data/calendars/bse_2024_candidate_manifest.json) (Added, `75,986` B)
  3. [bse_2025_candidate_manifest.json](file:///C:/Users/Lenovo/legendquant-ai/backend/app/market_data/calendars/bse_2025_candidate_manifest.json) (Added, `49,675` B)
  4. [calendars/\_\_init\_\_.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/market_data/calendars/__init__.py) (Added `BSE_CANDIDATE_MANIFEST_PATHS` export)
  5. [test_calendar_bse_step4ka.py](file:///C:/Users/Lenovo/legendquant-ai/backend/tests/test_calendar_bse_step4ka.py) (Added, `4` comprehensive unit/integration/API/live-DB tests)
  6. [test_calendar_nse_step4g_consolidation.py](file:///C:/Users/Lenovo/legendquant-ai/backend/tests/test_calendar_nse_step4g_consolidation.py#L332) (Scoped live-DB query at `L332` with `WHERE version_seq IN (1, 2, 3, 4, 5, 6)` matching `test_calendar_nse_step4fc_corrections.py:L540`, preserving all `v1..v6` assertions)
  7. [PHASE_4G2_STEP_4K_A_REPORT.md](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_STEP_4K_A_REPORT.md) (Added, this report)
- **Database Integrity & Pre/Post Comparison:**
  - Pre-Step-4K-A [legendquant.db](file:///C:/Users/Lenovo/legendquant-ai/data/legendquant.db) (`scratch/legendquant_step4ka_pre_backup.db`): `954,368` B, SHA-256 `3022442a3a62c8da0093a30e8981f8e4fad1cb373e616225736eceb66f644870`.
  - Post-Step-4K-A [legendquant.db](file:///C:/Users/Lenovo/legendquant-ai/data/legendquant.db): `1,388,544` B, SHA-256 `84f4c1db08df44fc1f03b9bb59efdcfd344c4814bce5179c015560739985e432`.
  - `PRAGMA integrity_check = [('ok',)]`; `PRAGMA foreign_key_check = []`; `13` SQLite immutability triggers active; Alembic revision `0007_phase4g2_calendar_registry`; `active_version_seq = 1`.
- **Frozen Synthetic Dataset & Live Execution Guard:**
  - [lqdemo_daily.csv](file:///C:/Users/Lenovo/legendquant-ai/data/sample/lqdemo_daily.csv): `2,227` B, SHA-256 **`f99f2cc0379740a42178cfa56464ad95d6f900af83d5091a93831bfa63c53f09`** (unchanged).
  - `live_order_routing_enabled()`: **`False`**.

---

## 10. Open Audit Findings & Current Status (`Do Not Hide or Misrepresent`)

All findings from [PHASE_4G2_STEP_4J_INDEPENDENT_AUDIT.md](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_STEP_4J_INDEPENDENT_AUDIT.md) remain explicitly **OPEN** and deferred to post-Step 4K-A work (`Step 4K-B` / future remediation step), as zero runtime API/backtest/calendar-resolution/CAS architecture code was touched here:

| Audit ID | Severity | Current Status | Step 4K-A Impact / Disposition |
|---|---|---|---|
| **`AUD-MAJ-01`** | `MAJOR` | **OPEN (Unmodified in 4K-A)** | `is_timestamp_in_session(..., timeframe="1d"\|"1w")`, `resolve_session_range`, and `missing_trading_sessions` bypass `year_cov` checks on `UNVERIFIED_WINDOW` / `PARTIAL` ranges in [calendar.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/market_data/calendar.py#L680-L719). Requires fix before partial-year relaxation or 2026 activation. |
| **`AUD-MAJ-02`** | `MAJOR` | **OPEN (Unmodified in 4K-A)** | Legacy `POST /api/v1/backtests/run` ([backtests.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/api/routers/backtests.py#L38-L95)) runs `simulate()` on real instruments without calling `validate_series_calendar`. Tracked separately; untouched in Step 4K-A. |
| **`AUD-MAJ-03`** | `MAJOR` | **OPEN (Unmodified in 4K-A)** | Research HTTP POST routes & `ResearchBacktestResponse` / `WalkForwardResponse` / `StrategyComparisonResponse` ([schemas.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/api/schemas.py#L1002-L1158)) + `/api/v1/market-data/{coverage,scan}` lack candidate `calendar_version_seq` request/response fields. |
| **`AUD-MIN-01`** | `MINOR` | **OPEN (Doc Note Only)** | Terminology clarification distinguishing 3 procedural gates + DB/domain structural constraints in Step 4J §5.1. |
| **`AUD-MIN-02`** | `MINOR` | **DOCUMENTED IN MANIFESTS (Raw ZIPs Unarchived)** | `unresolved_evidence` in BSE `2023–2025` manifests explicitly records unarchived ancillary `.zip`/gazette attachments and the `20240119-37` regular-timings wording while confirming all dates/clocks from hashed HTML notices. |
| **`AUD-MIN-03`** | `MINOR` | **OPEN (Deferred to Step 4K-B / 0008)** | `ResolvedExchangeSession` cohort pre-filtering, `PRE_OPEN` ETF exclusions, BSE scrip identity, and simpler `1d`-only vs `exchange_security_cohort_memberships` options deferred to `Migration 0008` design. |

---

## 11. Known Limitations & Unresolved Evidence Gaps

1. **Non-Blocking Ancillary Attachments Not Separately Archived (`AUD-MIN-02`):** Technical DNS/IP DR setup annexures (`Annexure_EQ.zip` in `20230429-3`, `20231223-1`, `20240214-20`, `20240416-1`, `20240424-5`, `20240507-18`, `20240613-6`, `20241218-54`, `20250618-1`, `20251226-1`) and referenced external GAD/RBI PDF attachments (`20230627-2`, `20240119-39`, `20230110-20`, `20251009-7`) are not downloaded as separate binary files in scratch; all trading-holiday revisions, dates, and live session schedules are present inline in the 46 hashed HTML notice bodies. Notice `20240119-37` (`2024-01-20` PR) relies on BSE regular Equity timings (`09:15–15:30`).
2. **2026 & 2027 Coverage Boundaries:** `NSE 2026` (`unverified`) and `BSE 2026` (`partial`) remain fail-closed inside both `v1` and `v10` until after `2026-12-31` (`>= 2027-01-01`) and `Migration 0008` CAS 1.0 intraday cohort resolution; all `2027+` dates raise `UnverifiedCalendarHorizonError`.
3. **Research Candidate Visibility via HTTP:** Because `AUD-MAJ-03` remains open, `v7..v10` can currently be inspected via read-only `/api/v1/calendar/versions/{seq}` and queried directly from Python services (`calendar_version_seq=10`), while HTTP research routes remain bound to active `v1`.

---

## 12. Explicit Activation & Stop Confirmation

- **No calendar version was activated.**
- **`version_seq = 1` (`cal-v1-initial-unverified-seed`) remains the sole active version.**
- **`version_seq = 6` (`nse-cm-2023-2025-consolidated-v1`) remains inactive and byte-identical.**
- **All new Step 4K-A versions (`v7`, `v8`, `v9`, `v10`) are immutable and strictly inactive.**
- **No frozen synthetic dataset changed (`lqdemo_daily.csv` unchanged), live trading remains `False`, and zero unrelated application modules were modified.**
- **Execution stops strictly here after Step 4K-A awaiting review before any Step 4K-B or subsequent work.**
 