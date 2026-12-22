# PHASE 4G-2 — STEP 4I REPORT
## Official NSE 2026 & BSE 2023–2026 Calendar Evidence Gap Closure

**Project:** LegendQuant AI (Antigravity Repository Only)  
**Repository:** `C:/Users/Lenovo/legendquant-ai`  
**Branch:** `master`  
**Git HEAD:** `1be69cb2cfe2f27311a18389514757b1bb90aa92`  
**Retrieval & Verification Window:** `2026-12-20T11:44Z` – `2026-12-20T12:25Z` (`2026-12-20` IST)  
**Mode:** Strictly **READ-ONLY / RESEARCH-ONLY**  

---

## 1. Executive Verdict

All primary documentary evidence gaps carried forward from [PHASE_4G2_STEP_4B_REPORT.md](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_STEP_4B_REPORT.md) and [PHASE_4G2_STEP_4H_REPORT.md](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_STEP_4H_REPORT.md) have been resolved with cryptographically hashed official exchange primary artifacts retrieved directly from `nseindia.com` (`equities` circular API, full Dec-2026 circulars API, `holiday-master`, and `nsearchives.nseindia.com` PDFs/ZIPs) and `beta.bseindia.com` / `www.bseindia.com` (`NoticesCircularsArchive.aspx`, `NoticesCirculars.aspx`, `DispNewNoticesCirculars.aspx`, `listholi.aspx`, and `UploadDocs/Notices` PDFs).

| Exchange & Year | Previous State (`v1` / `v6`) | Step 4I Evidence Verdict | Blocking / Qualification Reason |
|---|---|---|---|
| **BSE 2023** (Equity / Cash) | `PARTIAL` (`2023-11-12` only in `v1`) | **`VERIFIED COMPLETE`** | Closed full-year gap via `20221208-31`, `20230627-2`, `20230627-4`, `20231027-40`, `20230429-3`, `20231223-1`, `20231228-1`, `20221219-12`, `20221221-1`, plus exhaustive archive negative proof (`2022-12-01`..`2023-12-31`). |
| **BSE 2024** (Equity / Cash) | `PARTIAL` (5 dates unverified in `v1`) | **`VERIFIED COMPLETE`** | Closed all 5 unverified dates (`2024-01-20` via `20231228-43` + superseding `20240119-37`; `2024-01-22` via `20240119-39`; `2024-03-02` via `20240214-20` + `20240302-3`; `2024-05-20` via `20240408-25`; `2024-11-01` via `20241019-1`; plus `2024-11-20` via `20241108-19` and DR circulars). |
| **BSE 2025** (Equity / Cash) | `PARTIAL` (`2025-10-21` only in `v1`; HTTP 406 on annual/Budget) | **`VERIFIED COMPLETE`** | Retrieved annual schedule `20241213-30`, Union Budget `20241223-12`, Muhurat `20250922-21`, DR schedules (`20250618-1`, `20251226-1`), and full-year archive negative proof. |
| **NSE 2026** (Equity / CM) | `UNVERIFIED` (`v1`, `v6`) | **`PARTIALLY VERIFIED`** *(complete through `2026-12-20`)* | Complete primary circulars verified for `2026-01-01`..`2026-12-20` (`CMTR/71775`, `CMTR/72260`, `CMTR/72349`, `CMTR/76941`, `MSD/73126`, `MSD/76140`, CAS 1.0/Pre-Open/CAS 2.0 circulars). **Cannot be `VERIFIED COMPLETE` before `2027-01-01`** because `2026-12-21`..`2026-12-31` (11 future calendar days) have not elapsed and `evaluate_official_calendar_bundle` requires `coverage_end_date == 2026-12-31` for `COMPLETE`. Also documents `2026-08-03`..`2026-12-06` CAS 1.0 security-cohort intraday split (`15:15` vs `15:30`). |
| **BSE 2026** (Equity / Cash) | `PARTIAL` (HTTP 406 on `20261019-9`; Budget unverified) | **`PARTIALLY VERIFIED`** *(complete through `2026-12-20`)* | Retrieved & inspected `20251212-8`, `20260112-8`, `20260116-33`, `20261019-9.pdf` (page images verified visually, overcoming Identity-H font CMap failure), DR `20260622-1` / `20261214-1`, and BSE CAS 1.0/Pre-Open/CAS 2.0 notices. **Cannot be `VERIFIED COMPLETE` before `2027-01-01`** due to unelapsed `2026-12-21`..`2026-12-31` + CAS 1.0 cohort split. |
| **NSE & BSE 2027** | `UNVERIFIED` / out of horizon | **`UNVERIFIED`** | Zero 2027 Equity holiday schedules, Muhurat schedules, or mock calendars published by NSE or BSE as of `2026-12-20T11:48Z`. Fail-closed horizon enforcement remains mandatory. |

> [!IMPORTANT]
> **Critical Discovery Beyond Holiday Dates:** Both NSE and BSE implemented three SEBI-mandated Equity/CM market-structure changes in 2026: (1) **CAS 1.0** from `2026-08-03` to `2026-12-06` (ending Continuous Trading Session at **`15:15 IST`** for ~208 F&O-eligible CAS stocks vs **`15:30 IST`** for non-CAS stocks, shifting Post-Close to `15:50–16:00 IST`), (2) **Aligned Pre-Open Call Auction** effective `2026-09-07` (`09:00–09:05` limit+market, `09:05–09:10*` limit-only with random close `09:08–09:10`, matching `09:10–09:12`, buffer `09:12–09:15`), and (3) **CAS 2.0** effective `2026-12-07` (restoring Continuous Trading to `09:15–15:30 IST` for all CM/Equity stocks and running CAS `15:30–15:45 IST`, Post-Close `15:50–16:00 IST`).

---

## 2. Preflight & Read-Only Safety Baseline

Verified prior to and unchanged throughout Step 4I (read-only queries using `sqlite3` `?mode=ro`, `Get-FileHash`, and `git`):

| Item | Verified Baseline State | SHA-256 / Value |
|---|---|---|
| Repository Path / Branch | `C:/Users/Lenovo/legendquant-ai` / `master` | HEAD `1be69cb2cfe2f27311a18389514757b1bb90aa92` |
| Alembic Schema Revision | `0007_phase4g2_calendar_registry` | Confirmed in `data/legendquant.db` |
| Active Runtime Calendar | Version `1` (`cal-v1-initial-unverified-seed`) | Manifest `bffd5d74d2dfd95c1c0228dace64aff25992469b1b7cdaa38379be40e48025d0` |
| Consolidated NSE Candidate | Version `6` (`nse-cm-2023-2025-consolidated-v1`) | Manifest `276c4017376964a719cd3df0379c9b3769c871e9584b25a215b317a821aad1c4` (**inactive**) |
| Production DB File (`954,368` B) | [data/legendquant.db](file:///C:/Users/Lenovo/legendquant-ai/data/legendquant.db) | `3022442a3a62c8da0093a30e8981f8e4fad1cb373e616225736eceb66f644870` |
| Frozen Dataset (`2,227` B) | [data/sample/lqdemo_daily.csv](file:///C:/Users/Lenovo/legendquant-ai/data/sample/lqdemo_daily.csv) | `f99f2cc0379740a42178cfa56464ad95d6f900af83d5091a93831bfa63c53f09` |
| Step 4H Report Reference | [PHASE_4G2_STEP_4H_REPORT.md](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_STEP_4H_REPORT.md) | `ea40f9d1e8274ff979ed0731eaaed5804778982d986a043886d03a8ed2f8cf35` |
| Live Trading / Mutations | Permanently disabled (`False`) | Zero edits to source, manifests, tests, DB, or Git |

Registry `v1` active coverage matrix in [data/legendquant.db](file:///C:/Users/Lenovo/legendquant-ai/data/legendquant.db) prior to Step 4I remains untouched (`BSE 2023..2026` `partial`, `NSE 2024..2026` `unverified`, `34` overrides, `17` windows). All Step 4I downloaded artifacts are isolated outside the Git tree in `C:/Users/Lenovo/.gemini/antigravity/brain/ff5712c5-68f1-4ee6-9c45-8bfc7deb05c6/scratch/official_docs_step4i/`.

---

## 3. Primary-Source Sweep & Negative-Proof Methodology

### 3.1 NSE Official Circular & Holiday API Sweep (`2025-12-01` .. `2026-12-20`)

1. **Equities Circular API Index:** Queried `https://www.nseindia.com/api/circulars?index=equities` across three bounded date ranges (`2025-12-01..2025-12-31`: `645` records; `2026-01-01..2026-06-30`: `3,307` records; `2026-07-01..2026-12-20`: `3,638` records), yielding `7,590` total index entries, filtered systematically across `CMTR`, `MSD`, and `CMPT` for holiday, Muhurat, Budget, special session, DR/BCP, mock, CAS, pre-open, outage, halt, extension, election, and 2027 keywords (`165` unique calendar/operations/settlement circulars verified).
2. **All-Department Dec 2026 Scan & Holiday Master:** Queried `https://www.nseindia.com/api/circulars` (no segment filter, Dec 2026, `637` KB JSON) and `https://www.nseindia.com/api/holiday-master?type=trading` (`35,739` B) on `2026-12-20T11:44Z`. Verified `segment=CM` (`20` dates) vs `segment=CBM` (`24` dates) and confirmed **zero** 2027 Equity holiday/calendar circulars published to date.
3. **Why NSE 2026 Cannot Be Marked Complete Yet:** Even though all circulars from `2025-12-01` through `2026-12-20` (including [NSE/CMTR/78049](https://nsearchives.nseindia.com/content/circulars/CMTR78049.pdf) dated `2026-12-18`) were inspected, calendar days `2026-12-21` through `2026-12-31` remain in the future as of retrieval (`2026-12-20T11:48Z`). Exceptional outages, emergency closures, or late circulars cannot be ruled out prospectively.

### 3.2 BSE Official Notices Archive & Live ASP.NET Form Sweep (`2022-12-01` .. `2026-12-20`)

The prior HTTP 406/SPA failures occurred against Angular-wrapped URLs on `www.bseindia.com`. Step 4I discovered and queried BSE's authoritative server-rendered ASP.NET WebForms endpoints directly (all HTTP 200):

- `https://beta.bseindia.com/markets/MarketInfo/NoticesCircularsArchive.aspx` (notices prior to `14/03/2026`, covering `2022-12-01` .. `2026-03-13`, inline HTML payloads inside `DispNewNoticesCirculars.aspx?page=...` + optional ZIP/PDF attachments).
- `https://beta.bseindia.com/markets/MarketInfo/NoticesCirculars.aspx` (notices on/after `14/03/2026`, covering `2026-03-14` .. `2026-12-20`, direct PDF links on `www.bseindia.com/downloads/UploadDocs/Notices/<id>/<id>.pdf`).
- `https://beta.bseindia.com/static/markets/marketinfo/listholi.aspx` (`65,328` B, SHA-256 `24fd266346d32ed2c453d0183f9d025b381069ab97c12898324891be01014adf`: live Trading Holidays 2026 table + `Mock Trading Calendar 2026` pointer to `20251224-30`).

**Exhaustive Multi-Axis Query Design & Pagination Completeness (`2,357` Unique Notices):**
- **Axis A (All Segments × All Categories × All Departments, 19 Keywords × 6 Date Buckets = 114 queries):** `"Holiday"`, `"Muhurat"`, `"Budget"`, `"Mock Trading"`, `"Disaster Recovery"`, `"DR Site"`, `"BCP"`, `"Election"`, `"Closing Auction"`, `"Timings"`, `"Pre-Open"`, `"Special Live"`, `"Special Trading"`, `"Live Trading"`, `"Outage"`, `"Halt"`, `"Circuit Breaker"`, `"Extension"`, `"2027"`. Note that BSE classifies annual Equity holiday notices under **`Segment=General, Category=Trading`** rather than `Segment=Equity`, making `Segment=All` essential.
- **Axis B1 (`Segment=General, Category=Trading` × 6 Buckets):** All `221` exchange-wide general Trading notices inspected (`0` truncations).
- **Axis B2 (`Segment=Equity, Category=Trading` × `Trading Operations` / `Trading Development` / `Market Operations` / `Business Operations` × 6 Buckets):** All `1,106` operational Equity Trading notices inspected with full `__doPostBack` pagination (up to `12` pages / `232` rows per query, **`0` truncations**; the single `dep_not_in_dropdown:Market Operations` note in `2026_post0314` occurred because `NoticesCirculars.aspx` consolidated operations departments and omits the legacy `"Market Operations"` dropdown item).
- **Direct Primary Downloads:** Downloaded, parsed, and SHA-256 hashed **`68` target BSE notices** (all returning HTTP `200`, plus `13` PDFs for `2026-03-14` onward).

---

## 4. NSE 2026 Equity / Capital Market Evidence Matrix (Verified `2026-01-01` .. `2026-12-20`)

### 4.1 Core Calendar, Holiday, Special Session & DR Sources

| Event / Scope | Dates (`IST`) | Classification | Intraday Windows (`IST`) | Primary Circular & Publication Date | Artifact SHA-256 (`bytes`) |
|---|---|---|---|---|---|
| Annual Scheduled CM Holidays (`15` weekdays + `4` weekends) | `Jan 26`, `Mar 03`, `Mar 26`, `Mar 31`, `Apr 03`, `Apr 14`, `May 01`, `May 28`, `Jun 26`, `Sep 14`, `Oct 02`, `Oct 20`, `Nov 10`, `Nov 24`, `Dec 25` (`+ Sat/Sun: Feb 15, Mar 21, Aug 15, Nov 08*`) | `closed_holiday` (weekday) / `weekend_closed` (weekend, excl. Muhurat) | Closed | `NSE/CMTR/71775` (Ref `155/2025`, `2025-12-12`) | `aa97e0afc0ce394097f2fc62631c68e3c2e4c7c23541ed35f21d9fc06b0dcacb` (`176,256` B) |
| Maharashtra Municipal Corporation Election Closure | `2026-01-15` (Thu) | `closed_holiday` | Closed (`CM` Equity; `F&O` expiry preponed; `T+1`/`T+0` settled per `NCL/CMPT/72278`) | `NSE/CMTR/72260` (Ref `07/2026`, `2026-01-12`) | `c5d32a838b46d5044717b830a4793479a51a40f8e4e19d3896c65682d15b6ebc` (`78,974` B) |
| Union Budget 2026 Special Live Sunday Session | `2026-02-01` (Sun) | `special_weekend` (`is_open=True`) | Block1 `08:45–09:00`; Pre-Open `09:00–09:08*` (`09:08–09:15` match/buf); Normal CTS `09:15–15:30`; Block2 `14:05–14:20`; Closing `15:30–15:40`; Post-Close `15:40–16:00` (`T+0` & auction closed) | `NSE/CMTR/72349` (Ref `11/2026`, `2026-01-16`) | `70458f7b8126f47584d4bc402a78dde357e42dbebaa5d53cfce0c70c82dabfc3` (`93,817` B) |
| Diwali Laxmi Pujan Muhurat Trading Session (`Sun`) | `2026-11-08` (Sun) | `muhurat` (`is_open=True`) | Block `13:50–14:05`; Pre-Open `14:05–14:17` (`14:05–14:10` both, `14:10–14:15*` limit, `14:15–14:17` match, `14:17–14:20` buf); Normal Non-CAS `14:20–15:30`; Normal CAS `14:20–15:15` + CAS `15:15–15:35`; Closing Non-CAS `15:30–15:50` / CAS Buf `15:35–15:50`; Post-Close `15:50–16:00` | `NSE/CMTR/76941` (Ref `148/2026`, `2026-10-19`) | `ce94ee1c54d98eccdf3c30fa0673ae2b6a49ea4ed4a72fb83d826f4359f71d58` (`161,272` B) |
| Live Trading from Disaster Recovery (DR) Site #1 | `2026-03-05` .. `2026-03-06` (Thu–Fri) | `normal` (`DR` site) | Unchanged normal market timings | `NSE/MSD/73126` (`2026-03-05`) | `4adaadc137e0653274cde4d2831eca9c14e5f74bb43cc111f64216db07c1a35e` (`142,469` B) |
| Live Trading from Disaster Recovery (DR) Site #2 | `2026-09-03` .. `2026-09-04` (Thu–Fri) | `normal` (`DR` site) | Unchanged normal market timings | `NSE/MSD/76140` (`2026-09-03`) | `aa48a3d0998a2993ca7f094046fde8101c05c161497d82d9aa8ffe04922c67fc` (`180,558` B) |
| CM Settlement Holidays (Trading **OPEN** on 4 non-trading-holiday weekdays) | `Feb 19`, `Mar 19`, `Apr 01`, `Aug 26` (`+ 15 trading-holiday weekdays`) | `normal` (trading open; settlement holiday only) | Normal CM market timings (`holiday-master` lists `24` `CBM` vs `20` `CM` dates) | `NCL/CMPT/71904` (`2025-12-22`) & `holiday-master` | `b08d3c4462cfbbc083857b540463bebbd0ba2531d78790f9a980238cee590093` (`215,332` B) |
| Contingency Monthly Mock Schedule + Ad-hoc Weekend Mocks | 12 monthly Saturdays (`Jan 03, Feb 07, Mar 07, Apr 11, May 09, Jun 06, Jul 04, Aug 01, Sep 05, Oct 10, Nov 14, Dec 05`) + weekly/DR Saturday mocks (`Jan 10, Jan 17, Feb 14, Feb 28, Mar 14, Mar 21, Apr 18, May 16, May 23, Jun 13, Jun 20, Jul 11, Jul 18, Jul 25, Aug 08, Aug 22, Aug 29, Sep 12, Sep 19, Sep 26, Oct 03, Oct 17, Oct 24, Oct 31, Nov 07, Nov 21, Nov 28, Dec 12, Dec 19`) + **2 Sunday mocks** (`2026-08-02` CAS per `CMTR/75534`; `2026-08-30` DR per `CMTR/76033`) | `weekend_closed` (`is_open=False` — mock/drill only) | Non-live test traffic only | `NSE/MSD/71999` (`2025-12-24`) & individual `NSE/CMTR/*` mock circulars (`CMTR/73057`, `74691`, `75479`, `75534`, `75876`, `76033`, `76187`, `77196`, `77754`, `78049`) | Verified individually (`84,938` B .. `275,496` B) |
| Unelapsed Year-End Horizon (`11` calendar days) | `2026-12-21` .. `2026-12-31` (`incl. Dec 25 Christmas`) | **Unverified Future Window** | `Dec 25` scheduled holiday (`CMTR/71775`); Dec 21..24 & 28..31 cannot yet be certified outage/amendment-free (`CMTR/77723` notes Dec 31 T+0 expectation only) | Retrieval date `2026-12-20` (`latest Dec 18 CMTR/78049`) | Must fail closed beyond `2026-12-20` or classify `PARTIAL` |

*Note on `NSE/CMTR/73856` (`2026-04-22`): Special Pre-Open Session (SPOS) for Vedanta Limited scheme of arrangement — single-security SPOS inside regular hours, not a market-wide calendar override.*

---

## 5. BSE 2023 Equity Evidence Matrix (`VERIFIED COMPLETE`)

All previously missing BSE 2023 primary records were retrieved directly from `NoticesCircularsArchive.aspx` / `DispNewNoticesCirculars.aspx` (`HTTP 200`):

| Event / Scope | Dates (`IST`) | Classification | Intraday Windows (`IST`) | Primary Notice & Notice Date | Artifact SHA-256 (`bytes`) |
|---|---|---|---|---|---|
| 2023 Annual Holidays (`15` scheduled weekdays incl. original June 28 Bakri Id + `4` weekends: `Feb 18`, `Apr 22`, `Jul 29`, `Nov 12*`) | `Jan 26`, `Mar 07`, `Mar 30`, `Apr 04`, `Apr 07`, `Apr 14`, `May 01`, ~~`Jun 28`~~, `Aug 15`, `Sep 19`, `Oct 02`, `Oct 24`, `Nov 14`, `Nov 27`, `Dec 25` | `closed_holiday` / `weekend_closed` | Closed (excl. `Nov 12` Muhurat & `Jun 28` modification) | `20221208-31` (`2022-12-08`, General/Trading) | `f1faa1a6e17ef2ae860345045cb1e7f19b9e488c5151e2f06362637718ca04ca` (`127,093` B) |
| Bakri Id Holiday Reschedule (`Jun 28 -> Jun 29`) | `2023-06-28` -> `normal` (`open`); `2023-06-29` -> `closed_holiday` | Modified (`normal` / `closed_holiday`) | `2023-06-28` traded regular hours; `2023-06-29` closed | `20230627-2` & Clarification `20230627-4` (`2023-06-27`) | `f9fc8ff9e32dd736e309fa5112edcee75525796e9e80107523a12495c5a21b8d` (`28,470` B) / `3b7cb7cf307d18c83896cf1bb471a3552719a965ba633bc46d81ba0c80216ee8` (`28,667` B) |
| Diwali Laxmi Pujan Muhurat Trading (`Sun`) | `2023-11-12` (Sun) | `muhurat` (`is_open=True`) | Block `17:45–18:00`; Pre-Open `18:00–18:15` (`18:00–18:08*` entry, `18:08–18:15` match); Normal `18:15–19:15`; Closing `19:15–19:25`; Post-Close `19:25–19:35`; Trade Mod till `19:45` | `20231027-40` (`2023-10-27`, Equity/Trading) | `40cd6c476237cf3b0bbd5093bfb6b11b7b986c814243804dfa6a5f349ebd4868` (`122,931` B) |
| Live Weekday DR / PR Switchback Drills | `2023-05-02`..`05-05` & `2023-12-26`..`12-27` (`DR`), `2023-12-28` (`PR` switchback) | `normal` | Normal Market Timings | `20230429-3` (`2023-04-29`), `20231223-1` (`2023-12-23`), `20231228-1` (`2023-12-28`) | `3442ce...` (`84,022` B) / `945bf0...` (`276,968` B) / `71ebf4...` (`55,329` B) |
| 2023 Monthly Sat Mock Calendar, Settlement Holidays (`+ Sep 28->29 Id-E-Milad`) & Outage SOP | 12 monthly Sat mocks (`Jan 07..Dec 02`); 19 weekday settlement holidays; SEBI Jan 09 outage SOP | Non-live Sat (`mocks`) / Trading open on settlement-only days | Mocks `is_open=False`; Outage SOP framework (`2023-01-10`) with 0 triggered Equity outages in 2023 archive sweep | `20221219-12`, `20221221-1`, `20230927-65`, `20230110-20` | `faf9b6...` (`90,229` B) / `0a0393...` (`173,975` B) / `800d60...` (`98,676` B) / `4d7902...` (`15,551` B) |

---

## 6. BSE 2024 Equity Evidence Matrix (`VERIFIED COMPLETE`)

All five previously unverified BSE 2024 dates in `v1` (`2024-01-20`, `2024-01-22`, `2024-03-02`, `2024-05-20`, `2024-11-01`) plus `2024-11-20` Election closure and weekday DR runs are now 100% verified from primary BSE HTML notices:

| Event / Scope | Dates (`IST`) | Classification | Intraday Windows / Resolution (`IST`) | Primary Notice & Notice Date | Artifact SHA-256 (`bytes`) |
|---|---|---|---|---|---|
| 2024 Annual Holidays (`14` weekdays incl. Nov 01 Muhurat* + `5` weekends: `Apr 14, Apr 21, Sep 07, Oct 12, Nov 02`) | `Jan 26`, `Mar 08`, `Mar 25`, `Mar 29`, `Apr 11`, `Apr 17`, `May 01`, `Jun 17`, `Jul 17`, `Aug 15`, `Oct 02`, `Nov 01*`, `Nov 15`, `Dec 25` | `closed_holiday` / `weekend_closed` | Closed (excl. `Nov 01` Muhurat) | `20231212-40` (`2023-12-12`) | `f3ca7718db51cdef3e371654077b75488b2bb954190e5711fe99c2841c11cd90` (`160,005` B) |
| Special Live Saturday (`2024-01-20`) — PR/DR Split **Superseded** to Full Regular Day | `2024-01-20` (Sat) | `special_weekend` (`is_open=True`, `PR`) | **Superseded** `20231228-43` (PR+DR split); **`20240119-37`** restored full regular timings from Primary Site (`09:00–09:15` Pre-Open, **`09:15–15:30` Normal**, `15:30–15:40` Closing, `15:40–16:00` Post-Close) | `20231228-43` (`2023-12-28`, **superseded**) -> **`20240119-37`** (`2024-01-19`) | `793a96...` (`235,141` B) -> **`22de0aa5aa3df9b58c28fe091e0526474e5c800e13751a231a2af856f728304b`** (`18,848` B) |
| Public Holiday (Ram Temple Consecration / NI Act) | `2024-01-22` (Mon) | `closed_holiday` | Closed (`Equity, Equity Derivatives, SLB`) | `20240119-39` (`2024-01-19`) | `6a9bfa629f326aa6fdfafe2f25bd065db63c5d35da14be912d0bbca59db93ebe` (`16,541` B) |
| Special Live Saturday Split PR -> DR #1 *(Mock rescheduled `Mar 02 -> Mar 16` via `20240214-31`)* | `2024-03-02` (Sat) | `special_weekend` (`is_open=True`, split `PR`+`DR`) | **PR:** Block `08:45–09:00`, Pre-Open `09:00–09:15` (`09:00–09:08*`), Continuous **`09:15–10:00`**. **DR:** Pre-Open `11:15–11:30` (`11:15–11:23*`), Continuous **`11:30–12:30`**, Closing `12:30–12:40`, Post-Close `12:40–12:50`, Trade Mod `13:00` (`5%` cap) | `20240214-20` (`2024-02-14`) & Live DR schedule `20240302-3` (`2024-03-02`) | `78a85955c038fee025218d873b2e0d737168e487c59a7e6e8e576650b82089c1` (`219,008` B) & `952d0c4a20edbf21b3d4a0106dc4e04878b2b81c7d52d5f4e495917528cb6c9f` (`117,336` B) |
| General Elections (Lok Sabha Mumbai) Holiday | `2024-05-20` (Mon) | `closed_holiday` | Closed (`Equity, Equity Derivatives, SLB`) | `20240408-25` (`2024-04-08`) | `7090fb306619ab377a85537e918173053e663ba5ae9829b38ee0f5c874b4fff7` (`11,117` B) |
| Special Live Saturday Split PR -> DR #2 | `2024-05-18` (Sat) | `special_weekend` (`is_open=True`, split `PR`+`DR`) | **PR:** Block `08:45–09:00`, Pre-Open `09:00–09:15`, Continuous **`09:15–10:00`**. **DR:** Pre-Open `11:15–11:30`, Continuous **`11:30–12:30`**, Closing `12:30–12:40`, Post-Close `12:40–12:50`, Trade Mod `13:00` (`5%` cap; `T+0` closed) | `20240507-18` (`2024-05-07`) | `7e88dee9e4cff885857a0399133a53fbda8c3912face92a92b9b069f7d285b33` (`236,033` B) |
| Diwali Laxmi Pujan Muhurat Trading (`Fri`) | `2024-11-01` (Fri) | `muhurat` (`is_open=True`) | Block `17:30–17:45`; Pre-Open `17:45–18:00` (`17:45–17:53*` entry, `17:53–18:00` match); Normal **`18:00–19:00`**; Closing `19:00–19:10`; Post-Close `19:10–19:20`; Trade Mod `19:30` | `20241019-1` (`2024-10-19`) | `9fa53ba25beabf6242e3795ae081c0b8c5f8a9543cbf446cd60b2a81759afc3b` (`122,997` B) |
| Maharashtra Assembly General Elections Holiday | `2024-11-20` (Wed) | `closed_holiday` | Closed (`Equity, Equity Derivatives, SLB` + All segments Settlement Holiday) | `20241108-19` (`2024-11-08`) & `20241113-31` (`2024-11-13`) | `9d06000bde01f6bab6445ff43e1e8bcc99d4fc0a0284cffa590a7c39aed1f7d9` (`11,457` B) & `e48b40...` (`28,482` B) |
| Live Weekday DR Operations (`+ Deferred Apr 29–30 DR`) | `2024-04-16` (`DR` live -> `04-18` `PR`); `2024-04-29..30` (**deferred -> remained `PR`**); `2024-06-18..19` (`DR`); `2024-12-23..24` (`DR`) | `normal` | Normal Market Timings on all listed weekdays | `20240416-1`, `20240417-2`, `20240424-5` -> `20240426-3`, `20240613-6`, `20241218-54` | Full bytes & SHA-256 verified (`16,763` B .. `271,350` B) |
| 2024 Mocks & Settlement Holidays | `20231220-35` + `20240214-31`; `20231228-65` + `20240914-5` (`Sep 16` + `Sep 18` Id-E-Milad settlement) | Mocks `is_open=False`; Settlement-only days open | Trading open on `Feb 19, Apr 01, Apr 09, May 23, Sep 16, Sep 18` | `20231220-35`, `20240214-31`, `20231228-65`, `20240914-5` | `246dc2...` / `353601...` / `42288c...` / `840278...` |

---

## 7. BSE 2025 Equity Evidence Matrix (`VERIFIED COMPLETE`)

Closed both HTTP 406 gaps (`20241213-30` and `20241223-12`) plus weekday DR and Saturday interoperability drill verification:

| Event / Scope | Dates (`IST`) | Classification | Intraday Windows (`IST`) | Primary Notice & Notice Date | Artifact SHA-256 (`bytes`) |
|---|---|---|---|---|---|
| 2025 Annual Holidays (`13` closed weekdays + `Oct 21` Muhurat* + `4` weekends: `Jan 26, Apr 06, Jun 07, Jul 06`) | `Feb 26`, `Mar 14`, `Mar 31`, `Apr 10`, `Apr 14`, `Apr 18`, `May 01`, `Aug 15`, `Aug 27`, `Oct 02`, `Oct 21*`, `Oct 22`, `Nov 05`, `Dec 25` | `closed_holiday` / `weekend_closed` | Closed (excl. `Oct 21` Muhurat) | `20241213-30` (`2024-12-13`, General/Trading) | `0a24893aefec8e284cd4b197573425ad92ff7adb34952946a882a759f0a40578` (`104,056` B) |
| Union Budget 2025–26 Special Live Saturday Session | `2025-02-01` (Sat) | `special_weekend` (`is_open=True`) | Block1 `08:45–09:00`; Pre-Open `09:00–09:15` (`09:00–09:08*`); Normal **`09:15–15:30`**; Block2 `14:05–14:20`; Closing `15:30–15:40`; Post-Close `15:40–16:00`; Trade Mod `16:00` (`T+0` & settlement default auction closed) | `20241223-12` (`2024-12-23`, Equity/Trading) | `1e31879b02dee833982fcf9b3d1bafde064545a8e5dfc3cf8b75afa8045eb419` (`152,176` B) |
| Diwali Laxmi Pujan Muhurat Trading (`Tue` Afternoon) | `2025-10-21` (Tue) | `muhurat` (`is_open=True`) | Block `13:15–13:30`; Pre-Open `13:30–13:45` (`13:30–13:38*`); Normal **`13:45–14:45`**; Closing `14:45–14:55`; Post-Close `14:55–15:05`; Trade Mod `15:10`; Annulment `15:15` | `20250922-21` (`2025-09-22`, Equity/Trading) | `5f73944c0b7f2489ccfdfab6dec443c8bdc9fecbd17adb8ec9a6ba836f63cdb4` (`75,334` B) |
| Live Weekday DR Operations | `2025-06-18..20` (`Wed–Fri`) & `2025-12-26..30` (`Fri–Tue`) | `normal` (`DR` site) | Normal Market Timings | `20250618-1` (`2025-06-18`) & `20251226-1` (`2025-12-26`) | `bb24db...` (`66,122` B) & `92f224...` (`67,027` B) |
| Saturday Interoperable Venue Drill (`2025-12-13` Sat) | `2025-12-13` (Sat) | `weekend_closed` (`is_open=False` — special mock) | Test session only (`20251213-1` & `20251213-2`, invoked per `20251211-75` matching `NSE/CMTR/71767`) — confirmed NOT a weekday live outage | `20251213-1` & `20251213-2` (`2025-12-13`, Sat) | `36acf2...` (`9,437` B) & `b20675...` (`9,031` B) |
| 2025 Mocks, Settlement Holidays & Block Deal Review | 12 monthly Sat mocks (`+ Mar 29 DR-to-PR mock`); Settlement holidays (`Sep 05->08` Id-E-Milad); Block deal min Rs 25 Cr (`+/-3%` range w.e.f. `Dec 08, 2025`, times unchanged) | Non-live Sat (`mocks`) / Trading open on settlement-only days | All mock notices Saturday-only; Block deal timing windows unchanged (`08:45–09:00` / `14:05–14:20`) | `20241224-39`, `20241231-65`, `20250329-1`, `20250329-2`, `20250904-56`, `20251009-7`, `20251121-69` | All hashed & inspected |

---

## 8. BSE 2026 Equity Evidence Matrix (Verified `2026-01-01` .. `2026-12-20`)

Closed both previously failing 2026 BSE gaps (`20260116-33` Budget Sunday + `20261019-9.pdf` Muhurat Sunday rendered cleanly via page images) and verified all structural CAS / Pre-Open / Trade-Mod / DR updates:

| Event / Scope | Dates (`IST`) | Classification | Intraday Windows (`IST`) | Primary Notice & Notice Date | Artifact SHA-256 (`bytes`) |
|---|---|---|---|---|---|
| 2026 Annual Holidays (`15` closed weekdays + `4` weekends: `Feb 15, Mar 21, Aug 15, Nov 08*`) | `Jan 26`, `Mar 03`, `Mar 26`, `Mar 31`, `Apr 03`, `Apr 14`, `May 01`, `May 28`, `Jun 26`, `Sep 14`, `Oct 02`, `Oct 20`, `Nov 10`, `Nov 24`, `Dec 25` | `closed_holiday` / `weekend_closed` | Closed (excl. `Nov 08` Muhurat). *(Note: `listholi.html` omits the 4 weekend rows from its top Equity table while footnote retains `*Nov 08`; notice `20251212-8` contains the complete two-table source of truth.)* | `20251212-8` (`2025-12-12`, General/Trading) | `29374f189e1487f20e55c158c149609d53c11506fbf34844c3a1858821b9c386` (`130,254` B) |
| Maharashtra Municipal Corporation Election Closure | `2026-01-15` (Thu) | `closed_holiday` | Equity & Equity Derivatives closed (`Commodity`/`EGR` open evening `17:00+`); `F&O` expiry preponed to Jan 14 | `20260112-8` & `20260112-46` (`2026-01-12`) | `94ab145256f416f737c7250d7deebdc9188341bffa4f9ff251eaa3ff951bfa9f` (`40,618` B) & `d0f7e6...` (`24,936` B) |
| Union Budget 2026 Special Live Sunday Session | `2026-02-01` (Sun) | `special_weekend` (`is_open=True`) | Block1 `08:45–09:00`; Pre-Open `09:00–09:15` (`09:00–09:08*`); Continuous **`09:15–15:30`**; Block2 `14:05–14:20`; Closing `15:30–15:40`; Post-Close `15:40–16:00`; Trade Mod `09:15–16:00` (`T+0` & default auction closed) | `20260116-33` (`2026-01-16`, Equity/Trading) | `1f128aaffa994c49e019d2c4c31a8d42f6f403dd518f0cb123bacbfd81b3184b` (`79,241` B) |
| Trade Modification Cutoff Extension | `2026-06-01` onward | Regular operational parameter update | Equity Trade Modification extended from `16:00` to **`16:15 IST`** (`CTS` market hours unchanged) | `20260527-41` (`2026-05-27`, PDF attachment) | PDF `a71e885a8a0c63467c7c32f5d2d48527520b305655a821cb1ffb7b0e08ec77e0` (`90,154` B) |
| Closing Auction Session (CAS 1.0) Launch (`08/03..12/04`) | `2026-08-03` .. `2026-12-06` | `normal` (intraday cohort split) | Block1 `08:45–09:00`; Pre-Open `09:00–09:15`; Non-CAS CTS `09:15–15:30` (Closing `15:30–15:50`); **CAS CTS `09:15–15:15`** + Transition `15:15–15:20` + Entry `15:20–15:30*` (`15:25–15:30*` limit) + Match `15:30–15:35` + Buffer `15:35–15:50`; **Post-Close `15:50–16:00`** | `20260801-1` (`2026-08-01`) + `20260610-41` (`2026-06-10`) + `20260728-42` (`2026-07-28`) | PDF `71bade6a7ad4b61c88d1b37b7dc972c2cccc4692a7f6345266ee44560c551d54` (`97,319` B) / `65f101...` (`175,997` B) |
| Pre-Open Call Auction Modification Alignment | `2026-09-07` onward | Regular operational update | Pre-Open Entry `09:00–09:05` (both) + `09:05–09:10*` (limit-only, random closure last 2 mins), Match `09:10–09:12`, Buffer `09:12–09:15` (CTS still opens `09:15`) | `20260803-35` (`2026-08-03`) & `20260825-29` (`2026-08-25`) | PDF `b9bc6faa35584a72c36a412455021a0dc782e4a1b15500c6a8ba30611ecde9db` (`162,093` B) / `b97b85...` (`104,978` B) |
| Diwali Laxmi Pujan Muhurat Trading (`Sun` Afternoon) | `2026-11-08` (Sun) | `muhurat` (`is_open=True`) | Block `13:50–14:05`; Pre-Open `14:05–14:10` (both), `14:10–14:15*` (limit), Match `14:15–14:17`, Buffer `14:17–14:20`; Continuous **`14:20–15:30` Non-CAS / `14:20–15:15` CAS**; CAS `15:15–15:35`; Closing Non-CAS `15:30–15:50` / CAS Buf `15:35–15:50`; Post-Close `15:50–16:00`; Mod `16:15`, Annul `16:20` | **`20261019-9`** (`2026-10-19`, Equity/Trading, `page_image` verified) + `20261105-21` | PDF **`86e640dfc1f2fa636c8bb2717927d469fe1ace2b4547936a656623863b51aeef`** (`123,598` B) & `99d4b9...` (`135,502` B) |
| Closing Auction Session (CAS 2.0) Launch | `2026-12-07` onward | `normal` (unified CTS till `15:30`) | **CTS `09:15–15:30`** for BOTH CAS & Non-CAS securities (`BSE` & `CDSL` exempt from CAS on BSE per Section 1 unless BCI invoked); CAS `15:30–15:45` (`15:30–15:31` ref, `15:31–15:36` both, `15:36–15:40*` limit, `15:38/15:40–15:45` match), Buffer `15:45–15:50`, Post-Close `15:50–16:00` | `20261117-35` (`2026-11-17`) + `20261016-14` (`2026-10-16`) | PDF `8cb496c988df7c79f5da49715172ca30efb598276fb8a5c882504bb7646abdba` (`181,918` B) / `f9e4ef...` (`87,220` B) |
| Live Weekday DR Operations #1 & #2 | `2026-06-22..23` (`Mon–Tue`) & `2026-12-14..15` (`Mon–Tue`) | `normal` (`DR` site) | Normal Market Timings | `20260622-1` (`2026-06-22`) & `20261214-1` (`2026-12-14`) | PDF `26db46...` (`235,334` B) & `d68555...` (`307,253` B) |
| Sat Interoperable Drill (`Jan 10`) & Monthly Sat Mocks | `2026-01-10` (`20260110-6` mock) + Sat mocks | `weekend_closed` (`is_open=False`) | Non-live mock/drill sessions only (`20251224-30`) | `20251224-30` & `20260110-6` | `8b8116...` (`48,651` B) & `945c28...` (`9,709` B) |
| Unelapsed Year-End Horizon (`11` calendar days) | `2026-12-21` .. `2026-12-31` (`incl. Dec 25`) | **Unverified Future Window** | Future unelapsed days (`2026-12-21..2026-12-31`) cannot yet be certified outage/amendment-free as of `2026-12-20` | Retrieval `2026-12-20` | Blocks `VERIFIED COMPLETE` until post-`2026-12-31` sweep |

---

## 9. 2026 Structural Intraday Regime Evolution (NSE & BSE Uniform)

Unlike 2023–2025 (which shared a fixed baseline `09:00–09:08` Pre-Open, `09:15–15:30` Normal, `15:30–15:40` Closing, `15:40–16:00` Post-Close), **2026 Equity/CM intraday timings transitioned across four distinct official regimes** under SEBI Circulars `SEBI/HO/47/11/11(3)2025-MRD-POD2/I/2765/2026` (`2026-01-16`, inside `NSE_CMTR_72394__Annexure.pdf`) and `HO/47/11/11(3)2025-MRD-POD2/I/23843/2026` (`2026-10-15`, inside `NSE_CMTR_76963__Annexure.pdf`), plus ETF norms `HO/47/11/11(1)2026-MRD-POD3/I/13804/2026` & `I/19839/2026` (`NSE/CMTR/76101`):

1. **Regime 1 (`2026-01-01` .. `2026-08-02`):** Pre-Open `09:00–09:15` (`09:00–09:08*` entry); Continuous `09:15–15:30`; Closing `15:30–15:40`; Post-Close `15:40–16:00`. *(Note: BSE Trade Modification extended `16:00 -> 16:15` on `2026-06-01` per `20260527-41`.)*
2. **Regime 2 (`2026-08-03` .. `2026-09-06` — CAS 1.0 Launch):** Pre-Open unchanged (`09:00–09:08*`); **security-cohort split** where F&O-eligible **CAS stocks** (`208` securities as of `2026-08-10` per `CMTR/77355` FAQ #38) end Continuous Trading at **`15:15 IST`** (`CAS` runs `15:15–15:35`), while **Non-CAS stocks** remain open in Continuous Trading until **`15:30 IST`** (`Closing` `15:30–15:50` on BSE); Post-Close shifts to **`15:50–16:00 IST`** (`CMTR/74466`, `BSE 20260801-1`).
3. **Regime 3 (`2026-09-07` .. `2026-12-06` — CAS 1.0 + Aligned Pre-Open & ETF Split):** Pre-Open Entry changes to `09:00–09:05` (limit+market) + `09:05–09:10*` (limit-only, random closure last 2 min), Matching `09:10–09:12`, Buffer `09:12–09:15` (`CMTR/74969`, `BSE 20260803-35`); **Non-Commodity ETFs** excluded from Pre-Open (`CMTR/76101`); CAS 1.0 `15:15` vs `15:30` CTS close remains active (including on `2026-11-08` Muhurat!).
4. **Regime 4 (`2026-12-07` onward — CAS 2.0):** Continuous Trading restored to **`09:15–15:30 IST` for ALL CM/Equity securities**; CAS shortened to **`15:30–15:45`** (`15:30–15:31` ref/transition, `15:31–15:36` both orders, `15:36–15:40*` limit-only, matching till `15:45`), Buffer `15:45–15:50`, Post-Close `15:50–16:00` (`CMTR/77355`, `BSE 20261117-35`). *(Note: unexecuted Iceberg CTS-to-CAS carryover per para 4.8 of SEBI Oct 15 circular takes effect `2027-02-08`.)*

---

## 10. Cross-Exchange Reconciliation (NSE CM vs BSE Equity, 2023–2026)

| Dimension | 2023 Reconciliation | 2024 Reconciliation | 2025 Reconciliation | 2026 Reconciliation (`<= 2026-12-20`) |
|---|---|---|---|---|
| **Trading Holidays (Open/Closed Dates)** | **100% Match:** 15 closed weekdays incl. `Jun 28 -> Jun 29` Bakri Id move (`CMTR/57285` vs `20230627-2/4`) + 4 weekend holidays. | **100% Match:** 16 closed weekdays (`14` base - `Nov 01` open + `Jan 22`, `May 20`, `Nov 20` added) + 5 weekend holidays. | **100% Match:** 13 closed weekdays (`14` base - `Oct 21` open) + 4 weekend holidays. | **100% Match:** 16 closed weekdays (`15` base + `Jan 15` election) + 4 weekend holidays. |
| **Muhurat Live Session (`IST`)** | `2023-11-12` (Sun): **100% Match** (`18:15–19:15` Continuous). | `2024-11-01` (Fri): **100% Match** (`18:00–19:00` Continuous). | `2025-10-21` (Tue): **100% Match** (`13:45–14:45` Continuous). | `2026-11-08` (Sun): **100% Match** (`14:20–15:15` CAS / `14:20–15:30` Non-CAS; CAS `15:15–15:35`). |
| **Union Budget Weekend Live (`IST`)** | *None (2023-02-01 Wed normal).* | *None (2024-02-01 Thu normal).* | `2025-02-01` (Sat): **100% Match** (`09:15–15:30` normal; `T+0` closed). | `2026-02-01` (Sun): **100% Match** (`09:15–15:30` normal; `T+0` closed). |
| **Special Weekend PR/DR Live (`IST`)** | *None (2023-03-15 NSE was Wed PR drill; no weekend live).* | **100% Match:** `2024-01-20` restored full `09:15–15:30` PR; `2024-03-02` & `2024-05-18` split `09:15–10:00` PR + `11:30–12:30` DR. | *None.* | *None (all 2026 mocks were `is_open=False`, incl. NSE Aug 02 & Aug 30 Sun mocks).* |
| **Weekday Normal-Hours DR Runs (`Normal Timings`)** | Differ cleanly by exchange (`NSE` `2023-03-15` PR; `BSE` `2023-05-02..05` & `12-26..27` DR). | `BSE` `2024-04-16`, `06-18..19` DR (`Apr 29–30` deferred). Normal hours preserved. | `BSE` `2025-06-18..20`, `12-26..30` DR. Normal hours preserved. | Differ cleanly (`NSE` `2026-03-05..06`, `09-03..04`; `BSE` `2026-06-22..23`, `12-14..15`). Normal hours preserved. |
| **Cross-Exchange Symbol / CAS Caveat** | None affecting session dates. | None affecting session dates. | None affecting session dates. | Per `BSE 20261117-35` §1, **`BSE`** & **`CDSL`** are excluded from CAS on BSE unless interoperable BCI is invoked. |

---

## 11. Completeness & Activation-Eligibility Comparison (`v1` / `v6` vs Step 4I Evidence)

| Exchange-Year | Current Active `v1` | Current Consolidated `v6` (Inactive) | Post-Step 4I Evidentiary Classification | Eligible for Future Complete Promotion? |
|---|---|---|---|---|
| **NSE 2023** | *(Unlisted)* | `complete` (corrected via `v5`) | **`VERIFIED COMPLETE`** *(unchanged)* | Yes *(already consolidated in inactive `v6`)* |
| **NSE 2024** | `unverified` | `complete` (`17` docs) | **`VERIFIED COMPLETE`** *(unchanged)* | Yes *(already consolidated in inactive `v6`)* |
| **NSE 2025** | `unverified` | `complete` (`6` docs) | **`VERIFIED COMPLETE`** *(unchanged)* | Yes *(already consolidated in inactive `v6`)* |
| **NSE 2026** | `unverified` | `unverified` | **`PARTIALLY VERIFIED`** *(`2026-01-01`..`2026-12-20`)* | **No (blocked until post-`2026-12-31` verification + intraday cohort decision)** |
| **BSE 2023** | `partial` (`2023-11-12`) | `partial` (`2023-11-12`) | **`VERIFIED COMPLETE`** *(newly closed)* | **Yes (eligible for candidate manifest & consolidation)** |
| **BSE 2024** | `partial` (5 gaps) | `partial` (5 gaps) | **`VERIFIED COMPLETE`** *(newly closed)* | **Yes (eligible for candidate manifest & consolidation)** |
| **BSE 2025** | `partial` (`2025-10-21`) | `partial` (`2025-10-21`) | **`VERIFIED COMPLETE`** *(newly closed)* | **Yes (eligible for candidate manifest & consolidation)** |
| **BSE 2026** | `partial` (Budget/Muhurat missing) | `partial` | **`PARTIALLY VERIFIED`** *(`2026-01-01`..`2026-12-20`)* | **No (blocked until post-`2026-12-31` verification + intraday cohort decision)** |
| **NSE & BSE 2027** | Out of horizon | Out of horizon | **`UNVERIFIED`** (`0` circulars published) | **No (`0` primary circulars exist as of `2026-12-20`)** |

---

## 12. Candidate-Manifest & Code Schema Readiness Assessment

Inspected [calendar_ingestion.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/services/calendar_ingestion.py), [calendar.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/market_data/calendar.py), and [nse_2023_candidate_manifest.json](file:///C:/Users/Lenovo/legendquant-ai/backend/app/market_data/calendars/nse_2023_candidate_manifest.json):

### 12.1 Ready Now (`BSE 2023`, `BSE 2024`, `BSE 2025`)
- **Schema Compatibility:** Full compatibility with `CANDIDATE_MANIFEST_REQUIRED_KEYS` (`schema_version`, `version_tag`, `exchange`, `segment`, `calendar_year`, `timezone`, `candidate_status`, `official_source_documents`, `trading_holidays`, `special_trading_sessions`, `modified_holidays`, `superseded_sources`, `completeness_assessment`, `unresolved_evidence`).
- **Format & Host Compatibility:** Notice that pre-`2026-03-14` BSE notices are inline HTML documents served on `beta.bseindia.com`. [calendar_ingestion.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/services/calendar_ingestion.py#L46-L114) ALREADY permits `OfficialDocumentFormat.HTML = "html"` and `"bseindia.com"` host suffix matching (`OFFICIAL_EXCHANGE_HOST_SUFFIXES`), so saved `DispNewNoticesCirculars.aspx?page=<id>` HTML bytes + SHA-256 hashes can be ingested directly via `load_candidate_manifest_bundle(..., allow_partial_publication=False)` without fabricating PDFs or modifying core code.
- **Supersession Discipline:** `BSE 2024` candidate manifest must explicitly list `20231228-43` with `classification="superseded"` superseded by `20240119-37`, and `20240424-5` / `20240426-3` DR deferral, mirroring how `nse_2024_candidate_manifest.json` handles `NSE/MSD/59999` -> `NSE/MSD/60340`.

### 12.2 Blocked / Schema & Policy Constraints (`NSE 2026`, `BSE 2026`)
1. **`load_candidate_manifest_bundle` Hardcodes `COMPLETE`:** In [calendar_ingestion.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/services/calendar_ingestion.py#L1865-L1877), `load_candidate_manifest_bundle` hardcodes `intended_status_by_exchange_year={(exch, year): CoverageStatus.COMPLETE}` and `allow_partial_publication=False`. Inside `evaluate_official_calendar_bundle` ([L996-L1035](file:///C:/Users/Lenovo/legendquant-ai/backend/app/services/calendar_ingestion.py#L996-L1035)), any `coverage_end_date < 2026-12-31` raises `CalendarCoverageError`. Thus, ingesting partial `2026-01-01..2026-12-20` requires either calling `ingest_official_calendar_bundle(..., allow_partial_publication=True)` directly OR deferring JSON candidate manifest creation until `>= 2027-01-01` after `2026-12-21..2026-12-31` have actually elapsed cleanly.
2. **Baseline Regime Shift & Per-Symbol CAS Split (`2026-08-03..2026-12-06`):** `CalendarVersion` / `ExchangeSessionOverride` resolves open/close windows by `(exchange, session_date)`, and `SessionWindowType` defines `{block_deal, pre_open, normal, closing, post_close}` without a security-cohort flag (`cas_eligible` vs `non_cas`). During **`2026-08-03..2026-12-06`**, continuous trading (`NORMAL`) closed at **`15:15 IST`** for ~208 F&O-eligible stocks vs **`15:30 IST`** for non-CAS stocks (and `15:50–16:00` Post-Close across the year vs baseline `15:40–16:00`), whereas daily-bar (`1d`) open/close classification (`is_open` and date-level trading sessions) is unaffected! Explicit intraday consumer design (e.g., recording `15:15–15:30` split caveats or expanding `SessionOverrideInput` per-regime baseline defaults) should be decided in Step 4J planning rather than assumed.

---

## 13. 2027 Horizon Status

- **NSE:** `nse_all_dec2026.json` (`2026-12-01..2026-12-20`) contains **0** 2027 Equity holiday, Muhurat, or CMTR trading calendar circulars (the only `2027` items are Nifty G-Sec index funds `NSE/NMF/77786`, `78011` and Commodity Derivatives Jan 2027 delivery calendar `NCL/COM/77990`).
- **BSE:** Exhaustive `2026` sweep returned **0** 2027 Equity holiday or mock schedules (only `20260206-23` SLB Apr 2026–Mar 2027 and `20260401-5` FY 2026–2027 membership fees).
- **Mandatory Control:** Fail-closed rejection (`UnverifiedCalendarHorizonError`) for all `>= 2027-01-01` NSE/BSE dates **must remain strictly enforced**. No 2027 holiday or weekday assumptions may be synthesized.

---

## 14. Key Cryptographic Primary-Artifact Inventory (`scratch/official_docs_step4i/`)

Representative SHA-256 hashes of immutable primary bytes retrieved on `2026-12-20` (full 68-notice BSE & NSE index JSON manifests preserved in `bse_notices_summary.json` and `step4i_probe_1_summary.json` / `step4i_probe_2_summary.json`):

| Exchange | Identifier | Date | Format & Bytes | SHA-256 |
|---|---|---|---|---|
| NSE | `NSE/CMTR/71775` (2026 Holidays) | `2025-12-12` | PDF (`176,256` B) | `aa97e0afc0ce394097f2fc62631c68e3c2e4c7c23541ed35f21d9fc06b0dcacb` |
| NSE | `NSE/MSD/71999` (2026 Contingency Mocks) | `2025-12-24` | PDF (`84,938` B) | `4ebe68427b9748e12f67f0cdc4381c7bc668cfa70c019d509319aa765ed1eacc` |
| NSE | `NCL/CMPT/71904` (2026 Settlement Holidays) | `2025-12-22` | PDF (`215,332` B) | `b08d3c4462cfbbc083857b540463bebbd0ba2531d78790f9a980238cee590093` |
| NSE | `NSE/CMTR/72260` (2026-01-15 Election) | `2026-01-12` | PDF (`78,974` B) | `c5d32a838b46d5044717b830a4793479a51a40f8e4e19d3896c65682d15b6ebc` |
| NSE | `NSE/CMTR/72349` (2026-02-01 Budget Live) | `2026-01-16` | PDF (`93,817` B) | `70458f7b8126f47584d4bc402a78dde357e42dbebaa5d53cfce0c70c82dabfc3` |
| NSE | `NSE/MSD/73126` (2026-03-05..06 DR Live) | `2026-03-05` | PDF (`142,469` B) | `4adaadc137e0653274cde4d2831eca9c14e5f74bb43cc111f64216db07c1a35e` |
| NSE | `NSE/CMTR/74466` (CAS 1.0 Modalities ZIP) | `2026-05-29` | ZIP (`386,864` B) | `11bbe31123cfcb3e8fbd269cc0e2a9f2eed39ca198cb1ff6d41d6bf76b3e4b9d` |
| NSE | `NSE/CMTR/74969` (Pre-Open Alignment ZIP) | `2026-07-01` | ZIP (`534,593` B) | `98dc6d5d6e45b98f24c1ddb033bf9417a9f934a0d5c7359285dce7b947e59696` |
| NSE | `NSE/MSD/76140` (2026-09-03..04 DR Live) | `2026-09-03` | PDF (`180,558` B) | `aa48a3d0998a2993ca7f094046fde8101c05c161497d82d9aa8ffe04922c67fc` |
| NSE | `NSE/CMTR/76941` (2026-11-08 Muhurat) | `2026-10-19` | PDF (`161,272` B) | `ce94ee1c54d98eccdf3c30fa0673ae2b6a49ea4ed4a72fb83d826f4359f71d58` |
| NSE | `NSE/CMTR/77355` (CAS 2.0 Modalities ZIP) | `2026-11-06` | ZIP (`529,549` B) | `a14a7c6e32c7d08fd86aa94a96687a9dce1ee118d136c9d1455af0fd0b47bfb4` |
| NSE | `holiday-master?type=trading` API | `2026-12-20` | JSON (`35,739` B) | `8903f442b9b3bef9bb1e835112ffae68faab995948d591adc9dcbd6ddd056d6a` |
| BSE | `20221208-31` (2023 Holidays) | `2022-12-08` | HTML (`127,093` B) | `f1faa1a6e17ef2ae860345045cb1e7f19b9e488c5151e2f06362637718ca04ca` |
| BSE | `20230627-2` (2023 Bakri Id Move) | `2023-06-27` | HTML (`28,470` B) | `f9fc8ff9e32dd736e309fa5112edcee75525796e9e80107523a12495c5a21b8d` |
| BSE | `20231027-40` (2023 Muhurat) | `2023-10-27` | HTML (`122,931` B) | `40cd6c476237cf3b0bbd5093bfb6b11b7b986c814243804dfa6a5f349ebd4868` |
| BSE | `20231212-40` (2024 Holidays) | `2023-12-12` | HTML (`160,005` B) | `f3ca7718db51cdef3e371654077b75488b2bb954190e5711fe99c2841c11cd90` |
| BSE | `20240119-37` (2024-01-20 Full PR Update) | `2024-01-19` | HTML (`18,848` B) | `22de0aa5aa3df9b58c28fe091e0526474e5c800e13751a231a2af856f728304b` |
| BSE | `20240119-39` (2024-01-22 Closure) | `2024-01-19` | HTML (`16,541` B) | `6a9bfa629f326aa6fdfafe2f25bd065db63c5d35da14be912d0bbca59db93ebe` |
| BSE | `20240214-20` (2024-03-02 PR/DR Live) | `2024-02-14` | HTML (`219,008` B) | `78a85955c038fee025218d873b2e0d737168e487c59a7e6e8e576650b82089c1` |
| BSE | `20240408-25` (2024-05-20 Election) | `2024-04-08` | HTML (`11,117` B) | `7090fb306619ab377a85537e918173053e663ba5ae9829b38ee0f5c874b4fff7` |
| BSE | `20240507-18` (2024-05-18 PR/DR Live) | `2024-05-07` | HTML (`236,033` B) | `7e88dee9e4cff885857a0399133a53fbda8c3912face92a92b9b069f7d285b33` |
| BSE | `20241019-1` (2024-11-01 Muhurat) | `2024-10-19` | HTML (`122,997` B) | `9fa53ba25beabf6242e3795ae081c0b8c5f8a9543cbf446cd60b2a81759afc3b` |
| BSE | `20241108-19` (2024-11-20 Election) | `2024-11-08` | HTML (`11,457` B) | `9d06000bde01f6bab6445ff43e1e8bcc99d4fc0a0284cffa590a7c39aed1f7d9` |
| BSE | `20241213-30` (2025 Holidays) | `2024-12-13` | HTML (`104,056` B) | `0a24893aefec8e284cd4b197573425ad92ff7adb34952946a882a759f0a40578` |
| BSE | `20241223-12` (2025-02-01 Budget Live) | `2024-12-23` | HTML (`152,176` B) | `1e31879b02dee833982fcf9b3d1bafde064545a8e5dfc3cf8b75afa8045eb419` |
| BSE | `20250922-21` (2025-10-21 Muhurat) | `2025-09-22` | HTML (`75,334` B) | `5f73944c0b7f2489ccfdfab6dec443c8bdc9fecbd17adb8ec9a6ba836f63cdb4` |
| BSE | `20251212-8` (2026 Holidays) | `2025-12-12` | HTML (`130,254` B) | `29374f189e1487f20e55c158c149609d53c11506fbf34844c3a1858821b9c386` |
| BSE | `20260112-8` (2026-01-15 Election) | `2026-01-12` | HTML (`40,618` B) | `94ab145256f416f737c7250d7deebdc9188341bffa4f9ff251eaa3ff951bfa9f` |
| BSE | `20260116-33` (2026-02-01 Budget Live) | `2026-01-16` | HTML (`79,241` B) | `1f128aaffa994c49e019d2c4c31a8d42f6f403dd518f0cb123bacbfd81b3184b` |
| BSE | `20260801-1` (BSE CAS 1.0 Timings) | `2026-08-01` | PDF (`97,319` B) | `71bade6a7ad4b61c88d1b37b7dc972c2cccc4692a7f6345266ee44560c551d54` |
| BSE | `20260803-35` (BSE Pre-Open Revision) | `2026-08-03` | PDF (`162,093` B) | `b9bc6faa35584a72c36a412455021a0dc782e4a1b15500c6a8ba30611ecde9db` |
| BSE | `20261019-9` (2026-11-08 Muhurat) | `2026-10-19` | PDF (`123,598` B) | `86e640dfc1f2fa636c8bb2717927d469fe1ace2b4547936a656623863b51aeef` |
| BSE | `20261117-35` (BSE CAS 2.0 Guidelines) | `2026-11-17` | PDF (`181,918` B) | `8cb496c988df7c79f5da49715172ca30efb598276fb8a5c882504bb7646abdba` |

---

## 15. Stop Condition & Next Recommended Boundary

Step 4I is complete and stops **prior to Step 4J / ingestion / activation**:
- Zero application code, tests, manifests, database records, migrations, or Git history/state were altered.
- Registry `v1` remains active; candidate `v6` remains inactive; live trading remains disabled.
- All newly discovered evidence supports building **BSE 2023–2025 complete candidate manifests** (`VERIFIED COMPLETE`), while **NSE 2026** and **BSE 2026** must remain **`PARTIALLY VERIFIED`** (`2026-01-01..2026-12-20`) until post-`2026-12-31` verification and a decision on representing 2026 CAS 1.0 intraday cohort splits.
