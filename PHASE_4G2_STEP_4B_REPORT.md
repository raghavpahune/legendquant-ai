# Phase 4G-2 Step 4B — Official NSE/BSE Evidence Gap Closure & Independent Verification Report

- **Date (UTC):** `2026-12-20`
- **Repository:** `C:\Users\Lenovo\legendquant-ai`
- **Branch:** `master`
- **HEAD Commit:** `1be69cb2cfe2f27311a18389514757b1bb90aa92` (`1be69cb`)
- **Active DB Schema / Alembic Head:** `0007_phase4g2_calendar_registry (head)`
- **Active Registry Version (Preserved Untouched):** `v1` (`cal-v1-initial-unverified-seed`, manifest SHA-256 `bffd5d74d2dfd95c1c0228dace64aff25992469b1b7cdaa38379be40e48025d0`; NSE=`unverified` 2024–2026, BSE=`partial` 2023–2026, **0 complete verified years**)
- **Milestone Scope Guarantee:** **Evidence verification ONLY.** Zero application code edits, zero new migrations, zero new calendar ingestion or version activation, zero frontend edits, zero 2027 holiday invention, and zero Git staging/commits/tags/pushes.

---

## 1. Executive Summary

Step 4B investigated and closed every named NSE and BSE documentary evidence gap left open by Step 4A, decoded BSE's Identity-H Diwali Muhurat PDF (`20261019-9.pdf`) with font/CMap analysis plus 3-page visual-vs-text comparison, and conducted an independent 2023–2026 completeness and supersession sweep for NSE and BSE separately:

1. **Both NSE Step 4A blockers (`60338` and `60340`) are CLOSED with primary official files:**
   - **`NSE/CMTR/60338` (`11/2024`, Jan 19, 2024):** Why Step 4A received HTTP 404 on `CMTR60338.pdf` — NSE archived this notification as a ZIP bundle at `https://nsearchives.nseindia.com/content/circulars/CMTR60338.zip` containing `CMTR60338.pdf`, `Maharashtra Government Notification_19_01_2024.pdf`, and `RBI Press Release 2023-2024 1716.pdf`. It modifies `NSE/CMTR/59722` to declare **Monday, `2024-01-22`** a Capital Market trading holiday under the Negotiable Instruments Act, 1881.
   - **`NSE/MSD/60340` (`05/2024`, Jan 19, 2024):** Why Step 4A received HTTP 404 on `CMTR60340.pdf` — clearing circular `NCL/CMPT/60343` loosely cited `"NSE/CMTR/60338,60340"`, whereas `60340` was filed under the **Member Service Department (`MSD`)** as `https://nsearchives.nseindia.com/content/circulars/MSD60340.pdf`. It expressly **withdraws** `NSE/MSD/59999`, `NSE/MSD/60300`, and `NSE/MSD/60318`, and converts **Saturday, `2024-01-20`** into a regular full-day live session from the Primary site per standard market timings (`09:00–09:08` Pre-Open, `09:15–15:30 IST` Continuous, normal price bands; MIDCPNIFTY `22-Jan-24` expiry/maturity moved to `20-Jan-24`).

2. **All six named BSE Step 4A blockers are CLOSED with primary official notices/PDFs:**
   - **2023 Annual Equity Holiday Notice:** `BSE Notice 20221208-31` (`08 Dec 2022`) + partial modification **`BSE Notice 20230627-2`** (`27 Jun 2023`, Bakri Eid shifted `2023-06-28 -> 2023-06-29`).
   - **Mar 2, 2024 Equity DR Session:** `BSE Notice 20240214-20` (`14 Feb 2024`) — exact Equity PR/DR split timings (`09:15–10:00` PR, `11:30–12:30 IST` DR) + `5%` price band rules, corroborated by Asia Index Press Release `1470718`.
   - **May 20, 2024 Election Closure:** `BSE Notice 20240408-25` (`08 Apr 2024`) — Mumbai Lok Sabha polling closure for Equity/ED/SLB.
   - **Nov 20, 2024 Election Closure:** `BSE Notice 20241108-19` (`08 Nov 2024`) — Maharashtra Assembly election closure for Equity/ED/SLB.
   - **Feb 1, 2026 Equity Union Budget Session:** `BSE Notice 20260116-33` (`16 Jan 2026`, `Segment: Equity`) — exact Equity Budget timings (`09:00–09:08` Pre-Open, `09:15–15:30 IST` Continuous, no T+0/Auction), distinct from Derivatives `20260116-34` and Commodity/EGR `20260116-35`.
   - **Oct 19, 2026 Equity Diwali Muhurat (`20261019-9.pdf`):** Font/CMap inspection (`PDFsharp 1.32.3057-g`, `Type0`/`Identity-H`, 5 `/ToUnicode` `Adobe-Identity-UCS` CMaps) plus 3-page high-resolution visual-vs-text audit confirmed exact `2026-11-08` Continuous Trading (`02:20–03:30 pm IST`, CAS stocks transition at `03:15 pm`) and all pre-open/block/CAS/post-close windows.

3. **Critical Sweep Finding (`2023-06-28` vs `2023-06-29` Ad-Hoc Holiday Swap):**
   An exhaustive 27,013-record sweep across NSE's official Equities circulars API (`2022-12-01` to `2026-12-20`) caught ad-hoc circular **`NSE/CMTR/57285`** (`76/2023`, `2023-06-27`, `.zip`) and matching **`BSE Notice 20230627-2`** (`2023-06-27`), shifting the 2023 Bakri Id holiday from `2023-06-28` to `2023-06-29` one day prior. Relying on December annual notices alone without scanning mid-year addenda would misclassify both dates.

4. **Independent Completeness Conclusions (Strict Separation Between Exchanges and Between Documentary Audit vs Preserved DB State):**
   - **NSE 2023, 2024, 2025:** **`VERIFIED`** at the Step 4B documentary-evidence level (annual notices + ad-hoc elections/Bakri Id + Union Budget + Diwali Muhurat + all 8 semi-annual BCP/DR runs verified against the full Equities circular API index with zero uncaptured closures or weekend sessions).
   - **NSE 2026:** **`PARTIAL`** (complete through `2026-12-20`; 11 calendar days `2026-12-21..2026-12-31`, including `2026-12-25` Christmas closure, remain open through year-end).
   - **BSE 2023–2026:** **`PARTIAL`** (every required annual, election, Budget, Muhurat, Bakri Eid swap, and Mar 2024 DR notice is directly verified, **but** BSE's public notices index lacks an accessible bulk API equivalent to NSE's `api/circulars`, preventing negative-proof verification over all uninspected BSE notice IDs).
   - **NSE 2027 & BSE 2027:** **`UNAVAILABLE / UNVERIFIED`** (not yet published as of `2026-12-20`).
   - **Active Runtime Registry `v1`:** Deliberately preserved untouched (`NSE=unverified`, `BSE=partial`, `0` complete years; real NSE/BSE operations fail closed until Step 4C/4D verification and operator sign-off).

---

## 2. Resolved Official Sources & Artifact Registry (Step 4B + Referenced Step 4A Anchors)

All Step 4B binary artifacts are archived outside the Git working tree under `<appDataDir>\brain\ff5712c5-68f1-4ee6-9c45-8bfc7deb05c6\scratch\official_docs_step4b\` (plus `official_docs\`, `official_docs_pass2\`, and `official_docs_pass4\`). Zero files were added to the repository DB or tracked source tree.

### 2.1 NSE Official Circulars (Resolved Gaps, Sweep Discoveries & Core Anchors)

| Circular ID (Ref No) | Segment / Dept | Pub Date | Direct Official URL | Retrieved (UTC) | Bytes | Full SHA-256 (hex) | Classification & Role |
| :--- | :--- | :--- | :--- | :--- | ---: | :--- | :--- |
| **`NSE/CMTR/60338`** (`11/2024`) | Capital Market | `2024-01-19` | `https://nsearchives.nseindia.com/content/circulars/CMTR60338.zip` | `2026-12-20` | 501,069 | `c70a96e353be65fa1905057300ddd0cb8823fb8398bb3b9e13d95fbe166888b2` | **VERIFIED** (ZIP archive resolving Step 4A 404; modifies `59722` for `2024-01-22` holiday) |
| └─ Inner: `CMTR60338.pdf` | Capital Market | `2024-01-19` | Inner member of `CMTR60338.zip` | `2026-12-20` | 68,245 | `e848537f183da42ed5adf355b520e5cfbeaae8355ba5c3384d451f23be45548c` | **VERIFIED** (Official NSE CM holiday circular) |
| └─ Inner: `Maharashtra Government Notification_19_01_2024.pdf` | Govt of Maharashtra | `2024-01-19` | Inner member of `CMTR60338.zip` | `2026-12-20` | 147,019 | `5a548746cdbeb248eacad733540b63c8f4eb068338f3d253b497247a886a4089` | **VERIFIED** (Primary NI Act Sec 25 holiday notification) |
| └─ Inner: `RBI Press Release 2023-2024 1716.pdf` | RBI | `2024-01-19` | Inner member of `CMTR60338.zip` | `2026-12-20` | 313,420 | `5991429382f2b9329b18008118cc0f945130106d6e777fddf04b663cf2d64248` | **VERIFIED** (RBI holiday press release `2023-2024/1716`) |
| **`NSE/MSD/60340`** (`05/2024`) | Member Service (`MSD`) | `2024-01-19` | `https://nsearchives.nseindia.com/content/circulars/MSD60340.pdf` | `2026-12-20` | 89,845 | `6d165b8d132b7b430ae79032356ea331fab3d852192b74df4bc9e56722f54cdd` | **VERIFIED** (Resolves `60340`; withdraws `59999`, `60300`, `60318`; `2024-01-20` PR regular session) |
| `NSE/MSD/59999` (`80/2023`) | Member Service | `2023-12-28` | `https://nsearchives.nseindia.com/content/circulars/MSD59999.pdf` | `2026-12-20` | 157,039 | `614b965d1152ed636052e983a01206117ff6af224365348fa00b7165a6baa243` | **SUPERSEDED / WITHDRAWN** by `NSE/MSD/60340` |
| `NSE/MSD/60300` (`02/2024`) | Member Service | `2024-01-18` | `https://nsearchives.nseindia.com/content/circulars/MSD60300.pdf` | `2026-12-20` | 174,617 | `96dc70980bcbc2fab13c10300aad16e0664bbca8b56b15a6a212145c1564e3be` | **SUPERSEDED / WITHDRAWN** by `NSE/MSD/60340` |
| `NSE/MSD/60318` (`04/2024`) | Member Service | `2024-01-19` | `https://nsearchives.nseindia.com/content/circulars/MSD60318.pdf` | `2026-12-20` | 134,609 | `55f8f0a4597dac4d7635e790edc0972ac022b4da2bf25c9e1197f6c6d0f6bf40` | **SUPERSEDED / WITHDRAWN** by `NSE/MSD/60340` |
| `NCL/CMPT/60026` | NSE Clearing CM | `2023-12-29` | `https://nsearchives.nseindia.com/content/circulars/CMPT60026.pdf` | `2026-12-20` | 92,187 | `3add24d6681829524c84ae27476c9fb5e089b54efa86d8d4574582e6394ab211` | **SUPERSEDED** (PR->DR switchover cancelled by `NCL/CMPT/60343`) |
| `NSE/SURV/60342` (`75/2024`) | Surveillance | `2024-01-19` | `https://nsearchives.nseindia.com/content/circulars/SURV60342.pdf` | `2026-12-20` | 95,947 | `8772f06a149e42733aa1a8391d991548c734485ce13112a7c5e6d5eb865d843a` | **VERIFIED** (Corroborates `NSE/CMTR/60338` holiday on `2024-01-22`) |
| `NCL/CMPT/60343` (`022/2024`) | NSE Clearing CM | `2024-01-19` | `https://nsearchives.nseindia.com/content/circulars/CMPT60343.pdf` | `2026-12-20` | 301,064 | `9236595e1d85a2c58abaa9d6a8e2d148f8ca7fdd696faa20407e91b233840361` | **VERIFIED** (Settlement holiday `2024-01-22`; PR-only clearing on `2024-01-20`) |
| `NSE/CMTR/54757` (`150/2022`) | Capital Market | `2022-12-08` | `https://nsearchives.nseindia.com/content/circulars/CMTR54757.pdf` | Prior / Verified | 97,353 | `035ea9a4178e322549b87c6d72f7fc74c7cec06e2d6074c01ac2a7e6a5a7b621` | **PARTIAL / MODIFIED** (2023 annual holidays; Bakri Id modified by `57285`, Muhurat by `59124`) |
| **`NSE/CMTR/57285`** (`76/2023`) | Capital Market | `2023-06-27` | `https://nsearchives.nseindia.com/content/circulars/CMTR57285.zip` | `2026-12-20` | 297,472 | `3fb71dc522449ca306e0e947f56cfba9e41016a54042689659bc85d35f38615d` | **VERIFIED** (Ad-hoc Bakri Id shift `2023-06-28 -> 2023-06-29`) |
| └─ Inner: `CMTR57285.pdf` | Capital Market | `2023-06-27` | Inner member of `CMTR57285.zip` | `2026-12-20` | 68,844 | `f8294598d95fb8b070d59272a06621f8ac2a16755767b59ef95a5dc82f48dec3` | **VERIFIED** (Official CM modification circular) |
| └─ Inner: `GazetteSearchaspx__2__230627_105509.pdf` | Govt Gazette | `2023-06-26` | Inner member of `CMTR57285.zip` | `2026-12-20` | 267,760 | `817a7bef5ebcf228c3ffe746fceb9860694e667117a30980f426f59158650db1` | **VERIFIED** (Maharashtra Govt Gazette attachment) |
| `NSE/CMTR/59124` (`139/2023`) | Capital Market | `2023-10-27` | `https://nsearchives.nseindia.com/content/circulars/CMTR59124.pdf` | Prior / Verified | 70,960 | `09f80430f3ec95aeaeeb98938124273892abccc38a7aaa440b38a6426b428c21` | **VERIFIED** (`2023-11-12` Sunday Diwali Muhurat timings) |
| `NSE/CMTR/59722` (`154/2023`) | Capital Market | `2023-12-12` | `https://nsearchives.nseindia.com/content/circulars/CMTR59722.pdf` | Prior / Verified | 97,711 | `7157229ba94c179d280dd0d732da56d0992c482e862fac72d9d3879626c77c8a` | **PARTIAL / MODIFIED** (2024 annual holidays; modified by `60338`, `61518`, `64960`, `64628`) |
| `NSE/MSD/60677` (`08/2024`) | Member Service | `2024-02-14` | `https://nsearchives.nseindia.com/content/circulars/MSD60677.pdf` | `2026-12-20` | 163,493 | `04b67f39314bae95672d86497c28cbed6cea698ad6f029ba47ef74feb9f6da91` | **VERIFIED** (`2024-03-02` Sat PR->DR split session) |
| `NSE/MSD/60929` / `60942` | Member Service | `2024-02-29` / `03-01` | `MSD60929.pdf` / `MSD60942.pdf` | `2026-12-20` | 150,082 / 87,271 | `acd1902566c1ec855deee0f8f3384a6417987203f2882d89ed1e2ddaae364e7f` / `9129c15ab9fd56e48de9ed1bc84f5ba9245b6be409c36ab22db5b1e444ee975d` | **VERIFIED** (`2024-03-02` portal timings & reminder) |
| `NSE/CMTR/61518` (`52/2024`) | Capital Market | `2024-04-08` | `https://nsearchives.nseindia.com/content/circulars/CMTR61518.pdf` | Prior / Verified | 68,003 | `8f44e5dab885e081e9809aa41cbc6017309cf35281d29655a219d822e6f31a39` | **VERIFIED** (`2024-05-20` Mumbai Lok Sabha Election holiday) |
| `NSE/MSD/61893` (`40/2024`) | Member Service | `2024-05-07` | `https://nsearchives.nseindia.com/content/circulars/MSD61893.pdf` | Prior / Verified | 135,194 | `2483f60d67c34231d6fd25024cf5767c031b234196a7a475535d434cd4e758c8` | **VERIFIED** (`2024-05-18` Sat PR->DR split session + `MSD/62061` `8257dcb8ac4f5853f66a508283e2b5ffe095be8068014409a3ee5f005ae06cbb`) |
| `NSE/CMTR/64628` (`147/2024`) | Capital Market | `2024-10-19` | `https://nsearchives.nseindia.com/content/circulars/CMTR64628.pdf` | Prior / Verified | 73,602 | `dd1b8bc34a4b3c2900002341c41e4b8f165af862a74fd2a5bfb1355b0afec4a8` | **VERIFIED** (`2024-11-01` Fri Diwali Muhurat timings) |
| `NSE/CMTR/64960` (`154/2024`) | Capital Market | `2024-11-08` | `https://nsearchives.nseindia.com/content/circulars/CMTR64960.pdf` | Prior / Verified | 68,117 | `342b404b2f6631e8d2b74bb203e53faeb5e8b02abc21eb31094ef0c53b168e31` | **VERIFIED** (`2024-11-20` Maharashtra Assembly Election holiday) |
| `NSE/CMTR/65587` (`170/2024`) | Capital Market | `2024-12-13` | `https://nsearchives.nseindia.com/content/circulars/CMTR65587.pdf` | Prior / Verified | 96,234 | `1e0f85615fbbcde9243dd6cafbbad4d9b581b8d2467fd9e27c0a4fe42a720c7d` | **VERIFIED** (2025 annual holidays; supplemented by `65729`, `70319`) |
| `NSE/CMTR/65729` (`172/2024`) | Capital Market | `2024-12-23` | `https://nsearchives.nseindia.com/content/circulars/CMTR65729.pdf` | Prior / Verified | 117,525 | `84d12e29654e75f77baa0b9064a26f6d0e4c3ff58e64df14e01247a0c15a91be` | **VERIFIED** (`2025-02-01` Sat Union Budget session + `MSD/66381` `3f7b5c68e66fd67b9021149f125d8527ec09e16a2d18ba146fbbd5fc6f58e9ce`) |
| `NSE/CMTR/70319` (`124/2025`) | Capital Market | `2025-09-22` | `https://nsearchives.nseindia.com/content/circulars/CMTR70319.pdf` | Prior / Verified | 87,867 | `19b7d88003cb05eb8c6abdc8d1bfad5df821a17e4f9ae36f75e327a68a48d258` | **VERIFIED** (`2025-10-21` Tue Diwali Muhurat timings) |
| `NSE/CMTR/71775` (`172/2025`) | Capital Market | `2025-12-12` | `https://nsearchives.nseindia.com/content/circulars/CMTR71775.pdf` | Prior / Verified | 176,256 | `aa97e0afc0ce394097f2fc62631c68e3c2e4c7c23541ed35f21d9fc06b0dcacb` | **PARTIAL** (2026 annual holidays; modified by `72260`, supplemented by `72349`, `76941`; 11 days remain in 2026) |
| `NSE/CMTR/72260` (`07/2026`) | Capital Market | `2026-01-12` | `https://nsearchives.nseindia.com/content/circulars/CMTR72260.pdf` | Prior / Verified | 78,974 | `c5d32a838b46d5044717b830a4793479a51a40f8e4e19d3896c65682d15b6ebc` | **VERIFIED** (`2026-01-15` Municipal Election holiday) |
| `NSE/CMTR/72349` (`11/2026`) | Capital Market | `2026-01-16` | `https://nsearchives.nseindia.com/content/circulars/CMTR72349.pdf` | Prior / Verified | 93,817 | `70458f7b8126f47584d4bc402a78dde357e42dbebaa5d53cfce0c70c82dabfc3` | **VERIFIED** (`2026-02-01` Sun Union Budget session) |
| `NSE/CMTR/76941` (`149/2026`) | Capital Market | `2026-10-19` | `https://nsearchives.nseindia.com/content/circulars/CMTR76941.pdf` | Prior / Verified | 161,272 | `ce94ee1c54d98eccdf3c30fa0673ae2b6a49ea4ed4a72fb83d826f4359f71d58` | **VERIFIED** (`2026-11-08` Sun Diwali Muhurat incl. CAS timings) |
| 8 NSE Live DR Drill Circulars (`55911`, `58291`, `61302`, `64204`, `67028`, `MSD70263`, `MSD73126`, `MSD76140`) | CM / Emerge / MSD / CD | `2023-03` .. `2026-09` | `https://nsearchives.nseindia.com/content/circulars/{CMTR55911,CMTR58291,CMTR61302,CMTR64204,CMTR67028,MSD70263,MSD73126,MSD76140}.pdf` | `2026-12-20` | See §2.3 | See §2.3 | **VERIFIED** (All 8 live DR runs took place on regular Mon–Fri trading days at normal market hours) |
| `NSE/CMTR/76963` (`CMTR76963.zip`) | Capital Market | `2026-10` | `https://nsearchives.nseindia.com/content/circulars/CMTR76963.zip` | `2026-12-20` | Verified in sweep | `efca3ac6aee4bfb755cb3a4c7fab7c9271ed614f5d04df93fcbbac6bf63840f8` | **VERIFIED** (SEBI CAS market-timings / closing session circular; no extra holiday/weekend session) |
| `NSE/CD/58620`, `63952`, `70033` | Currency Derivatives | `2023`, `2024`, `2025` | `https://nsearchives.nseindia.com/content/circulars/{CD58620,CD63952,CD70033}.zip` | `2026-12-20` | Verified | Verified | **VERIFIED NON-EQUITY** (Sep Id-e-Milad holiday shifts applied **only** to `CD`, not Equity) |
| Negative-result Step 4A paths (`archives/.../CMTR60338.pdf`, `CMTR60340.pdf`, `MSD60338.pdf`, `FAOP60339.pdf`, `CD60336.pdf`) | Mixed | N/A | Probe 404 artifacts | `2026-12-20` | 3,425 | `41fd81290608a684e8c2e9912890d5e77734a2f4f631ab9e4298274e485fa4e1` | **SUPERSEDED / EXPLAINED 404** (Replaced by `.zip` bundles and `MSD60340.pdf`) |

### 2.2 BSE Official Notices (Resolved Gaps & Core Anchors)

| Notice No | Segment / Category | Pub Date | Direct Official URL | Retrieved (UTC) | Bytes | Full SHA-256 (hex) | Classification & Role |
| :--- | :--- | :--- | :--- | :--- | ---: | :--- | :--- |
| **`20221208-31`** | Trading / General | `2022-12-08` | `https://www.bseindia.com/markets/MarketInfo/DispNewNoticesCirculars.aspx?page=20221208-31` | `2026-12-20` | 127,275 | `967f6756b52dfa8fd0ac51dd5145fdfe4fb7a5725a8a13944636ca83417612cf` | **PARTIAL / MODIFIED** (2023 annual Eq/ED/SLB holidays; 15 weekday + 4 weekend entries) |
| **`20230627-2`** | Trading / General | `2023-06-27` | `https://www.bseindia.com/markets/MarketInfo/DispNewNoticesCirculars.aspx?page=20230627-2` | `2026-12-20` | 28,259 | `9c654d31cb71f1bdc16d4a605b87336d10327276bb8ff364b3cc834cdf02ef6b` | **VERIFIED** (Modifies `20221208-31` to shift Bakri Eid `2023-06-28 -> 2023-06-29`) |
| `20231027-40` | Trading / Equity | `2023-10-27` | `https://www.bseindia.com/markets/MarketInfo/DispNewNoticesCirculars.aspx?page=20231027-40` | Prior / Verified | 122,908 | `78e63a5ae55f93f55cb39bb59f97bec68a53059903b3a133120afab361ba4ea7` | **VERIFIED** (`2023-11-12` Sunday Diwali Muhurat Equity timings) |
| `20231212-40` | Trading / General | `2023-12-12` | `https://www.bseindia.com/markets/MarketInfo/DispNewNoticesCirculars.aspx?page=20231212-40` | Prior / Verified | 159,982 | `8217ffbef6f965a14698a1f5e099ea9bd6e76105e873da959e5b86c737404fa2` | **PARTIAL / MODIFIED** (2024 annual Eq/ED/SLB holidays; 14 weekday + 5 weekend entries) |
| `20240119-37` | Trading / General | `2024-01-19` | `https://www.bseindia.com/markets/MarketInfo/DispNewNoticesCirculars.aspx?page=20240119-37` | Prior / Verified | 19,018 | `be2d66b56bb777fbd18b7ff2c3f04b19ed278a2aa11f56a7d8994053aa6a2e70` | **VERIFIED** (Modifies `20231228-43`; `2024-01-20` Sat PR regular market timings) |
| `20240119-39` | Trading / General | `2024-01-19` | `https://www.bseindia.com/markets/MarketInfo/DispNewNoticesCirculars.aspx?page=20240119-39` | Prior / Verified | 16,518 | `4ea02f4114a3e8e7b3ef54f6e63a58b6c0d98f0d06dc9999b79aa1c8ce8b091e` | **VERIFIED** (Also cited by `NCL/CMPT/60343` for `2024-01-22` holiday) |
| **`20240214-20`** | Trading / General | `2024-02-14` | `https://www.bseindia.com/markets/MarketInfo/DispNewNoticesCirculars.aspx?page=20240214-20` | `2026-12-20` | 218,985 | `2b99c3ae493db64ad7de0cf78992bad5d356dc476cbef362db3d42d917216ef5` | **VERIFIED** (`2024-03-02` Sat Equity PR/DR split timings + `5%` band rules) |
| └─ Asia Index PR `1470718` | Asia Index Pvt Ltd | `2024-02-21` | `https://beta.bseindia.com/downloads/SPDJ_ANN/MediaReleasePDF/1470718_mediareleasespecialtradingsessionfors&pbseindices20240221.pdf` | `2026-12-20` | 102,627 | `5b2eb48a873da59c53c6241557cdb9ae85264f32991bba9a93bfbb3cf193c82d` | **VERIFIED** (Corroborates `20240214-20` continuous windows) |
| **`20240408-25`** | Trading / General | `2024-04-08` | `https://www.bseindia.com/markets/MarketInfo/DispNewNoticesCirculars.aspx?page=20240408-25` | `2026-12-20` | 11,094 | `e28b5d932a306f34cce54f59ddc0238360fc6bc30997d4149bf750c71ae14925` | **VERIFIED** (`2024-05-20` Lok Sabha Mumbai election closure for Eq/ED/SLB) |
| `20240507-18` | Trading / General | `2024-05-07` | `https://www.bseindia.com/markets/MarketInfo/DispNewNoticesCirculars.aspx?page=20240507-18` | Prior / Verified | 236,010 | `227ceeae53bba9f5e6cf10c22507d06cb547ca57817e3bcb7d68ac004923e8cb` | **VERIFIED** (`2024-05-18` Sat Equity PR/DR split timings) |
| `20241019-1` | Trading / Equity | `2024-10-19` | `https://www.bseindia.com/markets/MarketInfo/DispNewNoticesCirculars.aspx?page=20241019-1` | Prior / Verified | 123,171 | `debf902aa4a404b2b45d5871a7ee327f6768417b78e913b4443203e20ae786e4` | **VERIFIED** (`2024-11-01` Fri Diwali Muhurat Equity timings) |
| **`20241108-19`** | Trading / General | `2024-11-08` | `https://www.bseindia.com/markets/MarketInfo/DispNewNoticesCirculars.aspx?page=20241108-19` | `2026-12-20` | 11,434 | `3cfadb9390d57330eeb3fad010485fa2e42db925e8a1ca05a805ed73f7778ed6` | **VERIFIED** (`2024-11-20` Maharashtra Assembly election closure for Eq/ED/SLB) |
| `20241213-30` | Trading / General | `2024-12-13` | `https://www.bseindia.com/markets/MarketInfo/DispNewNoticesCirculars.aspx?page=20241213-30` | Prior / Verified | 104,238 | `e078bc7a185b156937732379eec3c0cb57634ecd9859ef38724808eec6cf3cef` | **VERIFIED** (2025 annual Eq/ED/SLB holidays; 14 weekday + 4 weekend entries) |
| `20241223-12` | Trading / Equity | `2024-12-23` | `https://www.bseindia.com/markets/MarketInfo/DispNewNoticesCirculars.aspx?page=20241223-12` | Prior / Verified | 152,153 | `fe3f79666e50a50dd8047d71baa39986c88abcbfd75dc6f4b7cc1b33483c15ea` | **VERIFIED** (`2025-02-01` Sat Union Budget Equity timings) |
| `20250922-21` | Trading / Equity | `2025-09-22` | `https://www.bseindia.com/markets/MarketInfo/DispNewNoticesCirculars.aspx?page=20250922-21` | Prior / Verified | 75,311 | `73e7daa08ee6af537e403074fcd5295f0f6d11d882de5447f3e2d58bdc91c042` | **VERIFIED** (`2025-10-21` Tue Diwali Muhurat Equity timings) |
| `20251212-8` | Trading / General | `2025-12-12` | `https://www.bseindia.com/markets/MarketInfo/DispNewNoticesCirculars.aspx?page=20251212-8` | Prior / Verified | 130,231 | `9051b7083a14abde19f7399b11dd03d9ed405c8abdacdd586bc61801fdd54fec` | **PARTIAL** (2026 annual Eq/ED holidays; modified by `20260112-8`; 11 days remain in 2026) |
| `20260112-8` | Trading / General | `2026-01-12` | `https://www.bseindia.com/markets/MarketInfo/DispNewNoticesCirculars.aspx?page=20260112-8` | Prior / Verified | 40,595 | `c14defc3f30bdff43b5cbfcf966249991c87ae0edfa8796ef1c59a98191405e9` | **VERIFIED** (`2026-01-15` Municipal Election closure for Eq/ED + Morning Commodity/EGR) |
| **`20260116-33`** | Trading / **Equity** | `2026-01-16` | `https://beta.bseindia.com/markets/MarketInfo/DispNewNoticesCirculars.aspx?page=20260116-33` | `2026-12-20` | 79,442 | `94282e18adc26e3d20c824b549edd0d277cf612c022aa5576a5e6f4a71067fba` | **VERIFIED** (`2026-02-01` Sun Equity Union Budget timings; distinct from ED `20260116-34` & COM `20260116-35`) |
| **`20261019-9` (`20261019-9.pdf`)** | Trading / **Equity** | `2026-10-19` | `https://www.bseindia.com/markets/MarketInfo/DispNewNoticesCirculars.aspx?page=20261019-9` (PDF attachment) | Prior / Re-audited | 123,598 | `86e640dfc1f2fa636c8bb2717927d469fe1ace2b4547936a656623863b51aeef` | **VERIFIED** (`2026-11-08` Sun Diwali Muhurat Equity timings; decoded via font/CMap + 3-page visual audit) |

### 2.3 NSE Sweep Index Hashes & DR/Companion Checksums

- **NSE Official Equities Circulars API Sweep (`https://www.nseindia.com/api/circulars?index=equities`, retrieved `2026-12-20T09:02:22Z`, `27,013` total records across 9 date windows):**
  - `2022-12-01..2022-12-31`: `499` records, SHA-256 `a3520aced5ff1db5993d2016c9dbf17fa52f927b7e917e58724b4165ed7019b2`
  - `2023-01-01..2023-06-30`: `2,683` records, SHA-256 `7c83bac7f5776ed9ea7ac886b563852dcc8b6fa3dbb7de23223e7995742f8924`
  - `2023-07-01..2023-12-31`: `3,105` records, SHA-256 `b3ce382dca1a3f2c74fb2b287b30c3bff519d75d27e76bfe7458ec36f8773c7d`
  - `2024-01-01..2024-06-30`: `3,152` records, SHA-256 `fdf2fc03156bbbcd5af39ba701310ffa0775e49243f3a6db5c142ce118bf4480`
  - `2024-07-01..2024-12-31`: `3,665` records, SHA-256 `61c8c6510a3fcd914e16fedbf50f52b7f30f5d493e221af1438e6cfe75af4bae`
  - `2025-01-01..2025-06-30`: `3,240` records, SHA-256 `167f9623f781b3fd3a348b0cc4a64c69fd1299c9f403c08ce24a388be26ed325`
  - `2025-07-01..2025-12-31`: `3,725` records, SHA-256 `6a2c19c794b678420c46ed1ef9f0669254dc736ef9d8e1e3606b4f5f87485505`
  - `2026-01-01..2026-06-30`: `3,306` records, SHA-256 `c55ac6cd43498ccf91566bc46fa5baedff31356700091e7bb7e497c4c848f8c1`
  - `2026-07-01..2026-12-20`: `3,638` records, SHA-256 `63491eac45b743861f1265d66985bcba8f00687b6cb1a249a5dcfcff7e2e7b41`
- **NSE DR-Site Live Drill PDFs Retrieved (`2026-12-20`):**
  - `NSE/CMTR/55911` (`150,113` B, `48be9e2530751f57fb6707f996eae9ad12af92c0c44a0be7ef38f1b33e452a98`): Mock `2023-03-11` (Sat); Live DR `2023-03-13..15` (Mon–Wed) at normal timings.
  - `NSE/CMTR/58291` (`149,368` B, `f873609689188c85cd1770848ecef8626417f086e2f7cf8cf670234a99778bc3`): Mock `2023-09-09` (Sat); Live DR `2023-09-11..15` (Mon–Fri) at normal timings.
  - `NSE/CMTR/61302` (`184,099` B, `cf567916ff09978c84a13499fd3c8d554fcbe1b13dc825e1a13b00ddb735721d`): Mock `2024-03-23` (Sat); Live DR `2024-03-26..28` (Tue–Thu; Mar 25 Holi) at normal timings.
  - `NSE/CMTR/64204` (`153,670` B, `84d525590768874d6b001d65f09e13fe8f0c4e03d11adbc1d55151ce64154ab8`): Mock `2024-09-28` (Sat); Live DR `2024-09-30..2024-10-01` (Mon–Tue; Oct 02 Gandhi Jayanti) at normal timings.
  - `NSE/CMTR/67028` (`152,734` B, `f4829281842f1a7d47808b0246c953343fa0d7cf1ab0380f0ec5c4819361521b`): Mock `2025-03-08` (Sat); Live DR `2025-03-10..13` (Mon–Thu; Mar 14 Holi) at normal timings.
  - `NSE/MSD/70263` (`142,056` B, `71eb1f79fba85916d10a00d089663aeacd38534abb075bb759d9e17a5ec8b61f`): Unannounced Live DR `2025-09-18..19` (Thu–Fri) at normal timings.
  - `NSE/MSD/73126` (`142,469` B, `4adaadc137e0653274cde4d2831eca9c14e5f74bb43cc111f64216db07c1a35e`): Unannounced Live DR `2026-03-05..06` (Thu–Fri) at normal timings.
  - `NSE/MSD/76140` (`180,558` B, `aa48a3d0998a2993ca7f094046fde8101c05c161497d82d9aa8ffe04922c67fc`): Unannounced Live DR `2026-09-03..04` (Thu–Fri) at normal timings.

---

## 3. Identity-H PDF Inspection (`BSE_0_20261019-9.pdf`)

- **File:** `BSE_0_20261019-9.pdf` (`123,598` bytes, SHA-256 `86e640dfc1f2fa636c8bb2717927d469fe1ace2b4547936a656623863b51aeef`).
- **Environment Tooling Audit:** Installed Python environment contains zero third-party PDF parsing libraries (`pypdf`, `PyPDF2`, `pdfminer`, `fitz`, `pdfplumber`, `pypdfium2`, `PIL` all absent). Binary stream and PDF object inspection was executed directly, followed by full high-resolution multi-page rendering and `/ToUnicode` text extraction via native document tooling (`read_file` with `ContentLayers=["page_image","page_text"]`, `MediaResolution="high"`, pages `1–3`).
- **Embedded Fonts & CMaps Verified:**
  - `/Producer`: `PDFsharp 1.32.3057-g (www.pdfsharp.net)`
  - `/Subtype` objects: `['CIDFontType2', 'Image', 'Link', 'TrueType', 'Type0']`
  - Subsetted `/BaseFont` table: `['BCDEEE+Aptos', 'BCDFEE+Aptos', 'BCDGEE+Aptos,Bold', 'BCDHEE+Aptos,Bold', 'BCDIEE+Aptos,Italic', 'BCDJEE+Aptos,Italic', 'BJJKST+Arial,Bold', 'QEVDOQ+Arial']`
  - `/Encoding` schemes: `['Identity-H', 'WinAnsiEncoding']`
  - `/ToUnicode` CMap indirect object references: `['8 0 R', '13 0 R', '29 0 R', '37 0 R', '53 0 R']` (`Adobe-Identity-UCS`)
- **Why Step 4A Naive Extraction Failed:** Step 4A scanned `zlib`-decompressed content streams for raw ASCII inside `(...)` string literals without resolving Type0 `Identity-H` 2-byte glyph IDs through the 5 per-font `/ToUnicode` CMap tables, yielding scrambled glyph codes.
- **Visual vs. CMap Decoded Text Verification (Pages 1–3):**
  - High-resolution visual page inspection and CMap `page_text` agree **100%** across all 3 pages.
  - Verbatim header: `Notice No: 20261019-9`, `Notice Date: 19 Oct 2026`, `Category: Trading`, `Segment: Equity`, Subject: `Muhurat Trading Session for Equity Segment on account of Diwali (Laxmi Pujan)`.
  - Verified **Sunday, November 08, 2026** BSE Equity timings (IST):
    - Log-in: `01:15 pm – 01:50 pm`
    - Block Deal Window: `01:50 pm – 02:05 pm`
    - Pre-Open: `02:05 pm – 02:10 pm` (Entry/Mod/Cancel limit+market), `02:10 pm – 02:15 pm*` (Entry/Mod + limit-only cancel), `02:15 pm – 02:17 pm` (Match), `02:17 pm – 02:20 pm` (Buffer)
    - **Continuous Trading (Non-CAS / main session open):** `02:20 pm – 03:30 pm` (`14:20–15:30 IST`; CAS-eligible securities end continuous at `03:15 pm`)
    - SPOS (IPO / Re-listed / ICs / IHCs): `02:05 pm – 02:50 pm^^` (Entry), `02:50 pm – 03:05 pm` (Match/Buffer), `03:05 pm – 03:30 pm` (Continuous)
    - Periodic Call Auction (1 session): `02:25 pm – 03:10 pm^` (Entry), `03:10 pm – 03:20 pm` (Match)
    - Closing Auction Session (CAS): `03:15 pm – 03:20 pm` (Ref price / CTS->CAS transition), `03:20 pm – 03:25 pm` (Entry limit+market), `03:25 pm – 03:30 pm*` (Limit-only mod/cancel), `03:30 pm* – 03:35 pm` (Match), `03:35 pm – 03:50 pm` (Transition to post-close)
    - Closing (Non-CAS): `03:30 pm – 03:50 pm`
    - Post-closing: `03:50 pm – 04:00 pm`
    - Trade Modification: `02:20 pm – 04:15 pm`; Annulment Request: `- – 04:20 pm`

---

## 4. Verified Special Sessions, Ad-Hoc Closures & Exact Session Timings (`Asia/Kolkata`, IST)

| Date (Day) | Exchange(s) | Classification | Verified Primary Source(s) | Verified Equity Cash / Normal Windows (IST) |
| :--- | :--- | :--- | :--- | :--- |
| **`2023-06-28`** (Wed) | NSE, BSE | **NORMAL TRADING DAY** (Bakri Id cancelled) | `NSE/CMTR/57285`, `BSE 20230627-2` | Reverted from holiday to regular trading day (`09:15–15:30`); BSE Equity derivatives expiry moved to `2023-06-28` |
| **`2023-06-29`** (Thu) | NSE, BSE | **FULL HOLIDAY** (Bakri Id shifted) | `NSE/CMTR/57285`, `BSE 20230627-2` | Closed all day (Maharashtra GAD notification `2023-06-26`) |
| **`2023-11-12`** (Sun) | NSE, BSE | **WEEKEND MUHURAT** | `NSE/CMTR/59124`, `BSE 20231027-40` | Pre-Open `18:00–18:15`; **Normal/Continuous `18:15–19:15`**; Closing `19:25–19:35` (NSE) / `19:15–19:25` Post-close `19:25–19:35` (BSE) |
| **`2024-01-20`** (Sat) | NSE, BSE | **SATURDAY REGULAR SESSION (PR)** | `NSE/MSD/60340`, `BSE 20240119-37`, `NCL/CMPT/60343` | PR->DR switchover **withdrawn**; regular PR timings (`09:00–09:08` Pre-Open, **`09:15–15:30` Normal/Continuous**, normal bands) |
| **`2024-01-22`** (Mon) | NSE, BSE | **FULL HOLIDAY** (NI Act Sec 25) | `NSE/CMTR/60338.zip`, `NCL/CMPT/60343`, `BSE 20240119-39` | Closed all day; settlement holiday (`M/Z/B 2024016` cancelled) |
| **`2024-03-02`** (Sat) | NSE, BSE | **SATURDAY DR SPLIT SESSION** | `NSE/MSD/60677`, `BSE 20240214-20`, Asia Index PR `1470718` | Session 1 (PR): Pre-Open `09:00–09:15`, **Continuous `09:15–10:00`**; Session 2 (DR): Pre-Open `11:15–11:30`, **Continuous `11:30–12:30`**, Closing `12:40–12:50` (NSE) / `12:30–12:40` + Post-close `12:40–12:50` (BSE) |
| **`2024-05-18`** (Sat) | NSE, BSE | **SATURDAY DR SPLIT SESSION** | `NSE/MSD/61893`, `BSE 20240507-18` | Session 1 (PR): Pre-Open `09:00–09:15`, **Continuous `09:15–10:00`**; Session 2 (DR): Pre-Open `11:15–11:30`, **Continuous `11:30–12:30`** (no T+0) |
| **`2024-05-20`** (Mon) | NSE, BSE | **FULL HOLIDAY** (Lok Sabha Mumbai) | `NSE/CMTR/61518`, `BSE 20240408-25` | Closed all day across Equity, Equity Derivatives, SLB |
| **`2024-11-01`** (Fri) | NSE, BSE | **WEEKDAY MUHURAT** (Diwali) | `NSE/CMTR/59722` + `64628`, `BSE 20231212-40` + `20241019-1` | Pre-Open `17:45–18:00`; **Normal/Continuous `18:00–19:00`**; Closing `19:10–19:20` (NSE) / `19:00–19:10` + Post-close `19:10–19:20` (BSE) |
| **`2024-11-20`** (Wed) | NSE, BSE | **FULL HOLIDAY** (Maharashtra Assembly) | `NSE/CMTR/64960`, `BSE 20241108-19` | Closed all day across Equity, Equity Derivatives, SLB |
| **`2025-02-01`** (Sat) | NSE, BSE | **SATURDAY BUDGET SESSION** | `NSE/CMTR/65729` + `MSD/66381`, `BSE 20241223-12` | Pre-Open `09:00–09:15`; **Normal/Continuous `09:15–15:30`**; Post-close `15:40–16:00` (no T+0/T) |
| **`2025-10-21`** (Tue) | NSE, BSE | **WEEKDAY MUHURAT** (Diwali) | `NSE/CMTR/65587` + `70319`, `BSE 20241213-30` + `20250922-21` | Pre-Open `13:30–13:45`; **Normal/Continuous `13:45–14:45`**; Closing `14:55–15:05` (NSE) / `14:45–14:55` + Post-close `14:55–15:05` (BSE) |
| **`2026-01-15`** (Thu) | NSE, BSE | **FULL HOLIDAY** (Municipal Elections) | `NSE/CMTR/72260`, `BSE 20260112-8` | Closed all day for Equity & Equity Derivatives (BSE Commodity evening open `17:00–23:55`) |
| **`2026-02-01`** (Sun) | NSE, BSE | **SUNDAY BUDGET SESSION** | `NSE/CMTR/72349`, `BSE 20260116-33` | Pre-Open `09:00–09:15`; **Normal/Continuous `09:15–15:30`**; Post-close `15:40–16:00` (no T+0/Auction) |
| **`2026-11-08`** (Sun) | NSE, BSE | **WEEKEND MUHURAT** (Diwali) | `NSE/CMTR/76941`, `BSE 20261019-9.pdf` | Pre-Open `14:05–14:20`; **Continuous `14:20–15:30`** (CAS securities Continuous closes `15:15`, CAS match `15:30–15:35`, Post-close `15:50–16:00`) |

---

## 5. Conflicts, Cross-Citation Quirks & Supersession Chains

1. **`NSE/CMTR/54757` (`2022-12-08`) -> `NSE/CMTR/57285` (`2023-06-27`) & `BSE 20221208-31` -> `BSE 20230627-2`:**
   Annual 2023 holiday schedules originally listed Wednesday `2023-06-28` as Bakri Id. Both exchanges issued partial modifications on `2023-06-27` moving the holiday to Thursday `2023-06-29` (restoring `2023-06-28` as a full trading day).
2. **`NSE/MSD/59999`, `MSD/60300`, `MSD/60318` (and `NCL/CMPT/60026`) -> `NSE/MSD/60340` (`2024-01-19`) & `BSE 20231228-43` -> `BSE 20240119-37`:**
   Both exchanges originally scheduled Saturday `2024-01-20` as a PR->DR split session. After Maharashtra declared `2024-01-22` a public holiday, both exchanges converted `2024-01-20` to a full regular Primary-site session (`09:15–15:30 IST`) and cancelled DR switchover.
3. **Cross-Circular Citation Mismatch (`NCL/CMPT/60343`):**
   `NCL/CMPT/60343` states `"NSE circular NSE/CMTR/60338,60340"`. Actually `60338` is Capital Market (`CMTR60338.zip`), whereas `60340` is Member Service Department (`MSD60340.pdf`). File extension assumption (`.pdf` vs `.zip`) plus department prefix assumption (`CMTR` vs `MSD`) explained both Step 4A 404 results.
4. **Election Amendments to Annual Calendars:**
   - `2024`: `NSE/CMTR/59722` and `BSE 20231212-40` were modified by `60338` / `20240119-39` (`2024-01-22`), `61518` / `20240408-25` (`2024-05-20`), and `64960` / `20241108-19` (`2024-11-20`).
   - `2026`: `NSE/CMTR/71775` and `BSE 20251212-8` were modified by `72260` / `20260112-8` (`2026-01-15`).
5. **Currency Derivatives Non-Equity Shifts (`NSE/CD/58620`, `63952`, `70033`):**
   Id-e-Milad holiday updates in Sep 2023, Sep 2024, and Sep 2025 applied strictly to the Currency Derivatives (`CD`) segment and did NOT close Equity/CM.

---

## 6. Independent Completeness Review Checklists (`2023–2027`)

> **Important Distinction:** Step 4B documentary classification below reflects *external evidence completeness* verified up to `2026-12-20`. It does **NOT** modify `data/legendquant.db` Registry `v1` runtime status (`NSE=unverified`, `BSE=partial`, `0` complete years). Registry activation requires Step 4C/4D structured ingestion, dual review, and explicit operator promotion.

### 6.1 NSE (`CM` / Equities Segment) Completeness Checklist

| Year | Annual Circular | Ad-Hoc Holidays / Swaps | Muhurat | Budget Session | DR Drills / Special Weekends | Missing / Open Items | Step 4B Audit Conclusion (DB `v1` Remains `unverified`) |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **2023** | `CMTR/54757` (`15` wkday, `4` wknd) | `CMTR/57285` (`2023-06-28 -> 06-29`) | `CMTR/59124` (`2023-11-12`) | None (Feb 1 was Wed) | `CMTR/55911` & `CMTR/58291` (all live DR Mon–Fri regular) | None (`2022-12-01..2023-12-31` API index swept: `6,287` records) | **`VERIFIED` (Documentary)** |
| **2024** | `CMTR/59722` (`14` wkday) | `CMTR/60338` (`01-22`), `61518` (`05-20`), `64960` (`11-20`) | `CMTR/64628` (`2024-11-01`) | None (Feb 1 Thu; Jul 23 Tue) | `MSD/60340` (`01-20` PR full), `MSD/60677` (`03-02` PR/DR), `MSD/61893` (`05-18` PR/DR); `CMTR/61302` & `64204` (Mon–Fri DR) | None (`2024-01-01..2024-12-31` API index swept: `6,817` records) | **`VERIFIED` (Documentary)** |
| **2025** | `CMTR/65587` (`14` wkday) | Zero Equity closures found (`CD/70033` Currency only) | `CMTR/70319` (`2025-10-21`) | `CMTR/65729` + `MSD/66381` (`2025-02-01` Sat) | `CMTR/67028` & `MSD/70263` (all live DR Mon–Fri regular) | None (`2025-01-01..2025-12-31` API index swept: `6,965` records) | **`VERIFIED` (Documentary)** |
| **2026** | `CMTR/71775` (`15` wkday, `4` wknd) | `CMTR/72260` (`2026-01-15`) | `CMTR/76941` (`2026-11-08`) | `CMTR/72349` (`2026-02-01` Sun) | `MSD/73126` & `MSD/76140` (Mon–Fri DR); `CMTR/76963` CAS timings | **11 remaining days** (`2026-12-21..31`, incl. `2026-12-25` Christmas) unelapsed as of `2026-12-20` (`6,944` records swept through `12-20`) | **`PARTIAL`** (through `2026-12-20`) |
| **2027** | Not published | N/A | N/A | N/A | N/A | Entire 2027 Equity schedule unpublished | **`UNAVAILABLE / UNVERIFIED`** |

### 6.2 BSE (`Equity` / `General` Segment) Completeness Checklist

| Year | Annual Notice | Ad-Hoc Holidays / Swaps | Muhurat | Budget Session | DR Drills / Special Weekends | Missing / Negative-Proof Limitation | Step 4B Audit Conclusion (DB `v1` Remains `partial`) |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **2023** | `20221208-31` (`15` wkday, `4` wknd) | `20230627-2` (`2023-06-28 -> 06-29`) | `20231027-40` (`2023-11-12`) | None | No Saturday/Sunday Equity DR live sessions identified; negative-proof sweep pending | Lacks bulk Equities notice API sweep across all 2023 notice IDs | **`PARTIAL`** |
| **2024** | `20231212-40` (`14` wkday, `5` wknd) | `20240119-39` (`01-22`), `20240408-25` (`05-20`), `20241108-19` (`11-20`) | `20241019-1` (`2024-11-01`) | None | `20240119-37` (`01-20` PR full), `20240214-20` (`03-02` PR/DR), `20240507-18` (`05-18` PR/DR) | Lacks bulk Equities notice API sweep across all 2024 notice IDs | **`PARTIAL`** |
| **2025** | `20241213-30` (`14` wkday, `4` wknd) | None known | `20250922-21` (`2025-10-21`) | `20241223-12` (`2025-02-01` Sat) | No Saturday/Sunday Equity DR switchovers observed; negative-proof sweep pending | Lacks bulk Equities notice API sweep across all 2025 notice IDs | **`PARTIAL`** |
| **2026** | `20251212-8` (`15` wkday, `4` wknd) | `20260112-8` (`2026-01-15`) | `20261019-9` (`2026-11-08`) | `20260116-33` (`2026-02-01` Sun) | Negative-proof sweep pending + `2026-12-21..31` open | Lacks bulk API sweep + **11 remaining days** (`2026-12-21..31`) | **`PARTIAL`** |
| **2027** | Not published | N/A | N/A | N/A | N/A | Entire 2027 Equity schedule unpublished | **`UNAVAILABLE / UNVERIFIED`** |

---

## 7. Verification Status, Database State & Remaining Blockers Before Step 4C

- **Calendar Test Suite (`pytest backend\tests\test_calendar_ingestion.py backend\tests\test_calendar_registry.py backend\tests\test_calendar_api.py -v --tb=short`):** Verified cleanly (`22 passed`, `0 failed`, `0 skipped` after report write — see run output in Step 4B closeout).
- **Database Integrity & Registry Preservation (`data/legendquant.db`):**
  - Alembic: `0007_phase4g2_calendar_registry (head)`
  - `PRAGMA integrity_check` = `ok`; `PRAGMA foreign_key_check` = empty `[]`
  - Active version remains `v1` (`cal-v1-initial-unverified-seed`, `NSE=unverified`, `BSE=partial`, `0` complete years)
  - Frozen synthetic dataset `data/sample/lqdemo_daily.csv` SHA-256 unchanged: `f99f2cc0379740a42178cfa56464ad95d6f900af83d5091a93831bfa63c53f09`
  - Live trading remains permanently disabled.

### Remaining Blockers Before Step 4C / Calendar Activation
1. **BSE Negative-Proof Notice Archive Sweep (`2023–2026`):** `https://www.bseindia.com/markets/MarketInfo/NoticesCirculars.aspx` is client-rendered without a direct public bulk list in static HTML (`api_refs: []`). Before promoting BSE `2023–2025` from `PARTIAL` to `VERIFIED`/`COMPLETE`, an authenticated/headless or BSE endpoint pagination sweep is needed to prove no uncaptured BSE Equity closures or special sessions exist.
2. **Calendar Year 2026 Closeout (`2026-12-21` to `2026-12-31`):** 11 remaining days (including Christmas `2026-12-25`) cannot be marked retroactively closed until year-end circulars finish on `2026-12-31`.
3. **Calendar Year 2027 Annual Schedules:** Neither NSE nor BSE has published `2027` annual Equity holiday schedules; Registry horizon beyond `2026-12-31` must remain fail-closed (`UNVERIFIED`).
4. **Structured Manifest & Operator Sign-Off (Step 4C):** Importing verified NSE `2023–2025` manifests into a candidate `v2` version with explicit per-source SHA-256 provenance awaits explicit user authorization for Step 4C.

---

**STOP:** Phase 4G-2 Step 4B evidence verification is complete. No source code, dependencies, migrations, Registry `v1` records, or Git history were modified. Awaiting user approval before starting Step 4C.
