# Phase 4G-2 Step 4A Report — Official NSE/BSE Exchange Calendar Research & Ingestion Foundation

**Repository:** `C:\Users\Lenovo\legendquant-ai`  
**Branch:** `master`  
**Git HEAD:** `1be69cb2cfe2f27311a18389514757b1bb90aa92`  
**Alembic Revision / Head:** `0007_phase4g2_calendar_registry`  
**Live Trading Status:** Permanently disabled (`live_trading_enabled = False`)  
**Active DB Registry State (`data/legendquant.db`):** Preserved at `version_seq=1` (`cal-v1-initial-unverified-seed`, `NSE=unverified`, `BSE=partial`, `0` complete verified years)

---

## 1. Executive Summary

Phase 4G-2 Step 4A completed:
1. **Phase A (Official Source Research):** Direct retrieval and SHA-256 verification of official NSE (`nseindia.com` / `nsearchives.nseindia.com` / `archives.nseindia.com`) and BSE (`bseindia.com` / `beta.bseindia.com`) trading-holiday, Muhurat-session, election-closure, and special Saturday/Sunday circulars for 2023–2026, while honestly classifying bot-gated, 404, non-extractable, missing-addenda, and unpublished 2027 sources as `unavailable`, `ambiguous`, `partial`, or `unverified`.
2. **Phase B (Registry Audit):** Audited `calendar_registry.py`, `calendar.py`, `tables.py`, `0007_phase4g2_calendar_registry.py`, `calendar_triggers.py`, `api/routers/calendar.py`, and existing calendar tests; identified missing multi-document ingestion/conflict/completeness/hash-verification contracts and activation-guard gaps without duplicating domain contracts or database tables.
3. **Phase C (Safe Ingestion Foundation & Hardening):** Implemented `backend/app/services/calendar_ingestion.py` and added an activation completeness guard in `backend/app/services/calendar_registry.py` ensuring partial, unverified, or incomplete calendars can **never** be promoted or activated (`CalendarCoverageError`).
4. **Verification:** Added `9` focused tests in `backend/tests/test_calendar_ingestion.py` using clearly marked `is_test_fixture=True` fixtures; ran focused calendar tests (`22 passed`) and the full backend regression suite (`188 passed, 0 failed, 0 skipped`).

---

## 2. Phase A — Official Source Research Inventory (NSE & BSE Only)

All checks below retrieved primary official exchange endpoints directly on **2026-12-20 UTC** (`08:32Z`–`08:38Z`). Unofficial holiday aggregators were never used as verification evidence.

### 2.1 National Stock Exchange (NSE) Official Documents

| Year | Circular / Source ID | Title / Subject | Publication Date | Retrieval Date (UTC) | Format / Bytes | SHA-256 (Downloaded Content) | Status & Evidence Notes | URL |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| 2023 | `NSE/CMTR/54757` (`150/2022`) | Trading holidays for the calendar year 2023 (CM) | 2022-12-08 | 2026-12-20 | `pdf` / 97,353 | `035ea9a4178e322549b87c6d72f7fc74c7cec06e2d6074c01ac2a7e6a5a7b621` | **Partial (2023 set)** — 15 weekday holidays + 4 weekend dates incl. Nov 12 Muhurat note | https://nsearchives.nseindia.com/content/circulars/CMTR54757.pdf |
| 2023 | `NSE/CMTR/59124` (`139/2023`) | Muhurat Trading session on Sunday, Nov 12, 2023 | 2023-10-27 | 2026-12-20 | `pdf` / 70,960 | `09f80430f3ec95aeaeeb98938124273892abccc38a7aaa440b38a6426b428c21` | **Verified document** — Block 17:45–18:00, Pre-open 18:00–18:08, Normal 18:15–19:15, Closing 19:25–19:35 | https://nsearchives.nseindia.com/content/circulars/CMTR59124.pdf |
| 2024 | `NSE/CMTR/59722` (`154/2023`) | Trading holidays for the calendar year 2024 (CM) | 2023-12-12 | 2026-12-20 | `pdf` / 97,711 | `7157229ba94c179d280dd0d732da56d0992c482e862fac72d9d3879626c77c8a` | **Verified document (superseded on ad-hoc election/Jan 22 dates)** — 14 weekday holidays + 5 weekend dates | https://nsearchives.nseindia.com/content/circulars/CMTR59722.pdf |
| 2024 | `NSE/MSD/59999` (`80/2023`) | Special Live trading session on Saturday, Jan 20, 2024 (PR/DR) | 2023-12-28 | 2026-12-20 | `pdf` / 157,039 | `614b965d1152ed636052e983a01206117ff6af224365348fa00b7165a6baa243` | **Superseded / Partially Modified** — Originally scheduled PR 09:15–10:00 & DR 11:30–12:30; DR shift later cancelled per `NCL/CMPT/60343` / `CMTR/60338`/`60340` | https://nsearchives.nseindia.com/content/circulars/MSD59999.pdf |
| 2024 | `NCL/CMPT/60343` (`022/2024`) | Revised Clearing & settlement in view of public holiday on Jan 22, 2024 | 2024-01-19 | 2026-12-20 | `pdf` / 301,064 | `9236595e1d85a2c58abaa9d6a8e2d148f8ca7fdd696faa20407e91b233840361` | **Verified clearing circular** — Confirms Jan 22, 2024 holiday & Jan 20, 2024 PR-only operation (no DR shift); cites `NSE/CMTR/60338,60340` | https://nsearchives.nseindia.com/content/circulars/CMPT60343.pdf |
| 2024 | `NSE/CMTR/60338` | Holiday notification for Jan 22, 2024 (cited in `NCL/CMPT/60343`) | Unknown (est. 2024-01-19) | 2026-12-20 | `html 404` / 3,425 | `41fd81290608a684e8c2e9912890d5e77734a2f4f631ab9e4298274e485fa4e1` | **Unavailable (HTTP 404)** — Direct archive PDF URL returned 404 | https://nsearchives.nseindia.com/content/circulars/CMTR60338.pdf |
| 2024 | `NSE/CMTR/60340` | Modified Sat Jan 20, 2024 session timings (cited in `NCL/CMPT/60343`) | Unknown (est. 2024-01-19) | 2026-12-20 | `html 404` / 3,425 | `41fd81290608a684e8c2e9912890d5e77734a2f4f631ab9e4298274e485fa4e1` | **Unavailable (HTTP 404)** — Direct archive PDF URL returned 404 | https://nsearchives.nseindia.com/content/circulars/CMTR60340.pdf |
| 2024 | `NSE/MSD/60677` (`08/2024`) | Special Live trading session on Saturday, Mar 02, 2024 (PR/DR) | 2024-02-14 | 2026-12-20 | `pdf` / 163,493 | `04b67f39314bae95672d86497c28cbed6cea698ad6f029ba47ef74feb9f6da91` | **Verified document** — PR: Pre-open 09:00–09:08, Normal 09:15–10:00; DR: Pre-open 11:15–11:23, Normal 11:30–12:30, Closing 12:40–12:50 | https://nsearchives.nseindia.com/content/circulars/MSD60677.pdf |
| 2024 | `NSE/CMTR/61518` (`52/2024`) | Trading Holiday on May 20, 2024 (Parliamentary Elections Mumbai) | 2024-04-08 | 2026-12-20 | `pdf` / 68,003 | `8f44e5dab885e081e9809aa41cbc6017309cf35281d29655a219d822e6f31a39` | **Verified document** — Modifies `CMTR/59722`; declares Monday 2024-05-20 closed holiday | https://nsearchives.nseindia.com/content/circulars/CMTR61518.pdf |
| 2024 | `NSE/MSD/61893` (`40/2024`) | Special Live trading session on Saturday, May 18, 2024 (PR/DR) | 2024-05-07 | 2026-12-20 | `pdf` / 135,194 | `2483f60d67c34231d6fd25024cf5767c031b234196a7a475535d434cd4e758c8` | **Verified document** — PR: Pre-open 09:00–09:08, Normal 09:15–10:00; DR: Pre-open 11:15–11:23, Normal 11:30–12:30, Closing 12:40–12:50 | https://nsearchives.nseindia.com/content/circulars/MSD61893.pdf |
| 2024 | `NSE/CMTR/64628` (`147/2024`) | Muhurat Trading session on Friday, Nov 01, 2024 | 2024-10-19 | 2026-12-20 | `pdf` / 73,602 | `dd1b8bc34a4b3c2900002341c41e4b8f165af862a74fd2a5bfb1355b0afec4a8` | **Verified document** — Block 17:30–17:45, Pre-open 17:45–18:00, Normal 18:00–19:00, Closing 19:10–19:20 | https://nsearchives.nseindia.com/content/circulars/CMTR64628.pdf |
| 2024 | `NSE/CMTR/64960` (`154/2024`) | Trading Holiday on Nov 20, 2024 (Assembly Elections Maharashtra) | 2024-11-08 | 2026-12-20 | `pdf` / 68,117 | `342b404b2f6631e8d2b74bb203e53faeb5e8b02abc21eb31094ef0c53b168e31` | **Verified document** — Modifies `CMTR/59722`; declares Wednesday 2024-11-20 closed holiday | https://nsearchives.nseindia.com/content/circulars/CMTR64960.pdf |
| 2025 | `NSE/CMTR/65587` (`170/2024`) | Trading holidays for the calendar year 2025 (CM) | 2024-12-13 | 2026-12-20 | `pdf` / 96,234 | `1e0f85615fbbcde9243dd6cafbbad4d9b581b8d2467fd9e27c0a4fe42a720c7d` | **Verified document** — 14 weekday holidays + 4 weekend dates | https://nsearchives.nseindia.com/content/circulars/CMTR65587.pdf |
| 2025 | `NSE/CMTR/65729` (`172/2024`) | Live Trading Session on Saturday, Feb 01, 2025 (Union Budget) | 2024-12-23 | 2026-12-20 | `pdf` / 117,525 | `84d12e29654e75f77baa0b9064a26f6d0e4c3ff58e64df14e01247a0c15a91be` | **Verified document** — Block-1 08:45–09:00, Pre-open 09:00–09:08, Normal 09:15–15:30, Block-2 14:05–14:20, Post-close 15:40–16:00 | https://nsearchives.nseindia.com/content/circulars/CMTR65729.pdf |
| 2025 | `NSE/CMTR/70319` (`124/2025`) | Muhurat Trading session on Tuesday, Oct 21, 2025 | 2025-09-22 | 2026-12-20 | `pdf` / 87,867 | `19b7d88003cb05eb8c6abdc8d1bfad5df821a17e4f9ae36f75e327a68a48d258` | **Verified document** — Block 13:15–13:30, Pre-open 13:30–13:45, Normal 13:45–14:45, Closing 14:55–15:05 | https://nsearchives.nseindia.com/content/circulars/CMTR70319.pdf |
| 2026 | `NSE/CMTR/71775` (`172/2025`) | Trading holidays for the calendar year 2026 (CM) | 2025-12-12 | 2026-12-20 | `pdf` / 176,256 | `aa97e0afc0ce394097f2fc62631c68e3c2e4c7c23541ed35f21d9fc06b0dcacb` | **Verified document (superseded on Jan 15 election date)** — 15 weekday holidays + 4 weekend dates | https://nsearchives.nseindia.com/content/circulars/CMTR71775.pdf |
| 2026 | `NSE/CMTR/72260` (`07/2026`) | Trading Holiday on Jan 15, 2026 (Municipal Corp. Election Maharashtra) | 2026-01-12 | 2026-12-20 | `pdf` / 78,974 | `c5d32a838b46d5044717b830a4793479a51a40f8e4e19d3896c65682d15b6ebc` | **Verified document** — Modifies `CMTR/71775`; declares Thursday 2026-01-15 closed holiday | https://archives.nseindia.com/content/circulars/CMTR72260.pdf |
| 2026 | `NSE/CMTR/72349` (`11/2026`) | Live Trading Session on Sunday, Feb 01, 2026 (Union Budget) | 2026-01-16 | 2026-12-20 | `pdf` / 93,817 | `70458f7b8126f47584d4bc402a78dde357e42dbebaa5d53cfce0c70c82dabfc3` | **Verified document** — Pre-open 09:00–09:08, Normal 09:15–15:30, Post-close 15:40–16:00 | https://nsearchives.nseindia.com/content/circulars/CMTR72349.pdf |
| 2026 | `NSE/CMTR/76941` (`149/2026`) | Muhurat Trading session on Sunday, Nov 08, 2026 | 2026-10-19 | 2026-12-20 | `pdf` / 161,272 | `ce94ee1c54d98eccdf3c30fa0673ae2b6a49ea4ed4a72fb83d826f4359f71d58` | **Verified document** — Pre-open 14:05–14:20, Continuous trading 14:20–15:30 (non-CAS) / 14:20–15:15 + CAS 15:15–15:50, Post-close 15:50–16:00 | https://nsearchives.nseindia.com/content/circulars/CMTR76941.pdf |
| 2026 | `NSE-API-HOLIDAY-MASTER` | Official `holiday-master?type=trading` CM holiday feed (20 entries for 2026) | 2026 (live) | 2026-12-20 | `json` / 35,739 | `8903f442b9b3bef9bb1e835112ffae68faab995948d591adc9dcbd6ddd056d6a` | **Partial / Secondary API corroboration** — Matches all 16 closures (`15-Jan-2026`..`25-Dec-2026`) + 4 weekend holidays; `morning_session`/`evening_session` fields null | https://www.nseindia.com/api/holiday-master?type=trading |
| 2023–2026 | `NSE-PORTAL-HOLIDAYS` | Market Timings & Holidays HTML portal | N/A | 2026-12-20 | `html` / 328,702 | `3c58c52d10a9d201b5744957cef929032929ebfdc8667bf88b640696bd1caa49` | **Unavailable (bot/WAF challenge HTML)** — Rejected; not trusted | https://www.nseindia.com/resources/exchange-communication-holidays |
| 2027 | Unpublished | 2027 Annual Equity Trading Holidays Circular | None | 2026-12-20 | N/A | N/A | **Unavailable / Unverified** — Official 2027 holiday circular not yet published as of 2026-12-20 | N/A |

### 2.2 Bombay Stock Exchange (BSE) Official Documents

| Year | Notice / Source ID | Title / Subject | Publication Date | Retrieval Date (UTC) | Format / Bytes | SHA-256 (Downloaded Content) | Status & Evidence Notes | URL |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| 2023 | `BSE 20231027-40` | Muhurat Trading Session for Equity Segment (Nov 12, 2023) | 2023-10-27 | 2026-12-20 | `html` / 122,908 | `78e63a5ae55f93f55cb39bb59f97bec68a53059903b3a133120afab361ba4ea7` | **Verified document** — Block 17:45–18:00, Pre-open 18:00–18:15, Continuous 18:15–19:15, Closing 19:15–19:25, Post-close 19:25–19:35 | https://www.bseindia.com/markets/MarketInfo/DispNewNoticesCirculars.aspx?page=20231027-40 |
| 2023 | BSE 2023 Annual Notice | Trading Holidays for Calendar Year 2023 (Equity/ED/SLB) | Not retrieved | 2026-12-20 | N/A | N/A | **Unavailable** — Direct notice ID not verified/downloaded | N/A |
| 2024 | `BSE 20231212-40` | Trading Holidays for Calendar Year 2024 (Equity/ED/SLB) | 2023-12-12 | 2026-12-20 | `html` / 159,982 | `8217ffbef6f965a14698a1f5e099ea9bd6e76105e873da959e5b86c737404fa2` | **Verified document (superseded on ad-hoc Jan 22 & election dates)** — 14 weekday holidays + 5 weekend dates | https://www.bseindia.com/markets/MarketInfo/DispNewNoticesCirculars.aspx?page=20231212-40 |
| 2024 | `BSE 20231228-43` / `SPDJ-PRDR-20240105` | Asia Index Media Release citing BSE `20231228-43` (Jan 20, 2024 PR/DR) | 2024-01-05 | 2026-12-20 | `pdf` / 102,708 | `92d5ae7337fb1a16e9ccebe74b25757c98ee447cdf73054e65edd18c75a7c0bc` | **Superseded / Secondary index release** — Direct notice `20231228-43` not fetched; superseded by `20240119-37` | https://beta.bseindia.com/downloads/SPDJ_ANN/MediaReleasePDF/1470003_mediareleasespecialtradingsessionfors&pbseindices20240105.pdf |
| 2024 | `BSE 20240119-37` | Special Live trading session on Sat, Jan 20, 2024 – Update | 2024-01-19 | 2026-12-20 | `html` / 19,018 | `be2d66b56bb777fbd18b7ff2c3f04b19ed278a2aa11f56a7d8994053aa6a2e70` | **Verified document (supersedes `20231228-43`)** — Regular session from PR site only; DR switchover cancelled | https://www.bseindia.com/markets/MarketInfo/DispNewNoticesCirculars.aspx?page=20240119-37 |
| 2024 | `BSE 20240119-39` | Trading Holiday on Jan 22, 2024 (Equity/ED/SLB) | 2024-01-19 | 2026-12-20 | `html` / 16,518 | `4ea02f4114a3e8e7b3ef54f6e63a58b6c0d98f0d06dc9999b79aa1c8ce8b091e` | **Verified document** — Partially modifies `20231212-40`; declares Monday 2024-01-22 closed | https://www.bseindia.com/markets/MarketInfo/DispNewNoticesCirculars.aspx?page=20240119-39 |
| 2024 | `BSE 20240507-18` | Special Live trading session on Saturday, May 18, 2024 (PR/DR) | 2024-05-07 | 2026-12-20 | `html` / 236,010 | `227ceeae53bba9f5e6cf10c22507d06cb547ca57817e3bcb7d68ac004923e8cb` | **Verified document** — PR Continuous 09:15–10:00 + Pre-open 09:00–09:15 + Block 08:45–09:00; DR Pre-open 11:15–11:30 + Continuous 11:30–12:30 + Close/Post 12:30–12:50 | https://www.bseindia.com/markets/MarketInfo/DispNewNoticesCirculars.aspx?page=20240507-18 |
| 2024 | `BSE 20241019-1` | Muhurat Trading Session for Equity Segment (Fri Nov 01, 2024) | 2024-10-19 | 2026-12-20 | `html` / 123,171 | `debf902aa4a404b2b45d5871a7ee327f6768417b78e913b4443203e20ae786e4` | **Verified document** — Block 17:30–17:45, Pre-open 17:45–18:00, Continuous 18:00–19:00, Closing/Post 19:00–19:20 | https://www.bseindia.com/markets/MarketInfo/DispNewNoticesCirculars.aspx?page=20241019-1 |
| 2024 | `BSE 20241019-4` | Muhurat Trading Session for SLB Segment (Fri Nov 01, 2024) | 2024-10-19 | 2026-12-20 | `html` / 39,033 | `f5760e2bea5e15972f73a88a344deb852c35c2fa1e4fdb3c436bda67309e16d1` | **Verified SLB companion** — Continuous 18:00–19:00 (SLB segment) | https://www.bseindia.com/markets/MarketInfo/DispNewNoticesCirculars.aspx?page=20241019-4 |
| 2024 | BSE Mar 2 / May 20 / Nov 20 notices | Official BSE notices for 2024-03-02 DR & May 20 / Nov 20 elections | Not retrieved | 2026-12-20 | N/A | N/A | **Unavailable** — Direct BSE Exchange Notice URLs not retrieved in this run (note: corpfiling PDFs resolved from search were skipped as issuer filings, not exchange notices) | N/A |
| 2025 | `BSE 20241213-30` | Trading Holidays for Calendar Year 2025 (Equity/ED/SLB) | 2024-12-13 | 2026-12-20 | `html` / 104,238 | `e078bc7a185b156937732379eec3c0cb57634ecd9859ef38724808eec6cf3cef` | **Verified document** — 14 weekday holidays + 4 weekend dates | https://www.bseindia.com/markets/MarketInfo/DispNewNoticesCirculars.aspx?page=20241213-30 |
| 2025 | `BSE 20241223-12` | Trading Session on account of Union Budget 2025–26 – Equity (Sat Feb 01, 2025) | 2024-12-23 | 2026-12-20 | `html` / 152,153 | `fe3f79666e50a50dd8047d71baa39986c88abcbfd75dc6f4b7cc1b33483c15ea` | **Verified document** — Morning Block 08:45–09:00, Pre-open 09:00–09:15, Continuous 09:15–15:30, Afternoon Block 14:05–14:20, Closing/Post 15:30–16:00 | https://www.bseindia.com/markets/MarketInfo/DispNewNoticesCirculars.aspx?page=20241223-12 |
| 2025 | `BSE 20250922-21` | Muhurat Trading Session for Equity Segment (Tue Oct 21, 2025) | 2025-09-22 | 2026-12-20 | `html` / 75,311 | `73e7daa08ee6af537e403074fcd5295f0f6d11d882de5447f3e2d58bdc91c042` | **Verified document** — Block 13:15–13:30, Pre-open 13:30–13:45, Continuous 13:45–14:45, Closing/Post 14:45–15:05 | https://www.bseindia.com/markets/MarketInfo/DispNewNoticesCirculars.aspx?page=20250922-21 |
| 2025 | `BSE 20250922-22` | Muhurat Trading Session for Equity Derivatives Segment (Tue Oct 21, 2025) | 2025-09-22 | 2026-12-20 | `html` / 29,502 | `c2691c7aeb07503f4d325a116a8048d5f5a93e88de5f78322c07c84f506df524` | **Verified ED companion** — Derivatives Continuous 13:45–14:45 | https://www.bseindia.com/markets/MarketInfo/DispNewNoticesCirculars.aspx?page=20250922-22 |
| 2026 | `BSE 20251212-8` | Trading Holidays for Calendar Year 2026 (Equity & Equity Derivatives) | 2025-12-12 | 2026-12-20 | `html` / 130,231 | `9051b7083a14abde19f7399b11dd03d9ed405c8abdacdd586bc61801fdd54fec` | **Verified document (superseded on Jan 15 election date)** — 15 weekday holidays + 4 weekend dates | https://www.bseindia.com/markets/MarketInfo/DispNewNoticesCirculars.aspx?page=20251212-8 |
| 2026 | `BSE 20260112-8` | Trading Holiday on Jan 15, 2026 (Municipal Corp. Election Maharashtra) | 2026-01-12 | 2026-12-20 | `html` / 40,595 | `c14defc3f30bdff43b5cbfcf966249991c87ae0edfa8796ef1c59a98191405e9` | **Verified document** — Closes Equity, Equity Derivatives, and morning Commodity/EGR on Thursday 2026-01-15 | https://www.bseindia.com/markets/MarketInfo/DispNewNoticesCirculars.aspx?page=20260112-8 |
| 2026 | `BSE 20260116-34` | Equity Derivatives Trading Session on Union Budget 2026 (Sun Feb 01, 2026) | 2026-01-16 | 2026-12-20 | `html` / 45,999 | `4cc233f8866e6ddaf8fb0d3f69903454176fca506a864d3a2f69c7a40e21f5af` | **Partial (Derivatives segment only)** — Equity segment notice for 2026-02-01 not separately retrieved | https://beta.bseindia.com/markets/MarketInfo/DispNewNoticesCirculars.aspx?page=20260116-34 |
| 2026 | `BSE 20261019-9` (`20261019-9.pdf`) | Muhurat Trading Session for Equity Segment (Sun Nov 08, 2026) | Unknown in HTML; PDF fetched | 2026-12-20 | `html` / 4,641; `pdf` / 123,598 | `86e640dfc1f2fa636c8bb2717927d469fe1ace2b4547936a656623863b51aeef` | **Ambiguous locally** — ASPX container rendered empty headers; PDF downloaded cleanly from `bseindia.com`, but uses custom Identity-H glyph encoding not text-decodable via stdlib `zlib`/CMap without full PDF parser | https://www.bseindia.com/downloads/UploadDocs/Notices/20261019-9/20261019-9.pdf |
| 2025–2026 | `BSE-BETA-LISTHOLI` | Official BSE Holidays list page (`beta.bseindia.com`) | Live | 2026-12-20 | `html` / 65,328 | `7349f613e85924a26278428b3bd6a729b480017714aa1a69f78e641ee9af3982` | **Partial HTML summary** — Confirms 2025 (14 holidays) and 2026 (16 holidays incl. `15-Jan-26` MCGM Election day) | https://beta.bseindia.com/static/markets/marketinfo/listholi.aspx |
| 2027 | Unpublished | 2027 Annual Equity Trading Holidays Notice | None | 2026-12-20 | N/A | N/A | **Unavailable / Unverified** — Official 2027 notice not published as of 2026-12-20 | N/A |

---

## 3. Exchange / Year Coverage Assessment Matrix

| Exchange | Year | Research Evidence Classification | Active DB Status (`v1`) | Why Not Promoted to Verified `COMPLETE` Yet |
| :--- | :--- | :--- | :--- | :--- |
| **NSE** | 2023 | **Partial** (`CMTR/54757` + `CMTR/59124` verified) | Not seeded (`unverified`) | Full 2023 exceptional-closure / DR-drill review not yet verified. |
| **NSE** | 2024 | **Partial / Blocked by 404 addenda** (`CMTR/59722`, `MSD/59999`, `CMPT/60343`, `MSD/60677`, `CMTR/61518`, `MSD/61893`, `CMTR/64628`, `CMTR/64960` verified; `CMTR/60338` & `CMTR/60340` returned HTTP 404) | `unverified` | Direct CMTR circulars `60338` (Jan 22 holiday) & `60340` (Jan 20 timing modification) returned HTTP 404; step 4A forbids automatic promotion. |
| **NSE** | 2025 | **Partial (pending full DR/ad-hoc sweep)** (`CMTR/65587`, `CMTR/65729`, `CMTR/70319` verified) | `unverified` | Annual + Union Budget (Feb 1) + Muhurat (Oct 21) circulars verified, but complete review proving zero uncaptured 2025 DR drills/ad-hoc circulars not finalized; Step 4A forbids promotion. |
| **NSE** | 2026 | **Partial (pending Dec 31 closeout & full special-session sweep)** (`CMTR/71775`, `CMTR/72260`, `CMTR/72349`, `CMTR/76941`, `holiday-master` verified) | `unverified` | Annual + Jan 15 election + Feb 1 Budget + Nov 8 Muhurat circulars verified; full-year exceptional-closure/DR completeness review and Step 4B operator sign-off pending. |
| **NSE** | 2027 | **Unavailable / Unverified** | Out of horizon (fail closed) | Official 2027 schedule not yet published by NSE. |
| **BSE** | 2023 | **Partial** (`20231027-40` verified; 2023 annual notice unavailable) | `partial` | Missing direct 2023 annual holiday notice. |
| **BSE** | 2024 | **Partial** (`20231212-40`, `20240119-37`, `20240119-39`, `20240507-18`, `20241019-1` verified; Mar 2, May 20, Nov 20 direct notices not fetched) | `partial` | Missing directly verified Equity notices for Mar 02 DR, May 20 Lok Sabha, and Nov 20 Assembly elections. |
| **BSE** | 2025 | **Partial (pending full sweep)** (`20241213-30`, `20241223-12`, `20250922-21` verified) | `partial` | Annual + Feb 1 Budget + Oct 21 Muhurat notices verified, but full DR/ad-hoc closure sweep and Step 4B sign-off pending. |
| **BSE** | 2026 | **Partial / Ambiguous** (`20251212-8`, `20260112-8` verified; `20260116-34` ED only; `20261019-9.pdf` unreadable Identity-H glyphs) | `partial` | Equity Feb 1 Budget notice not retrieved and `20261019-9.pdf` Muhurat windows not reliably text-extracted locally. |
| **BSE** | 2027 | **Unavailable / Unverified** | Out of horizon (fail closed) | Official 2027 notice not yet published by BSE. |

---

## 4. Phase B — Existing Registry Audit & Gaps Discovered

Audited `calendar_registry.py`, `calendar.py`, `tables.py`, `0007_phase4g2_calendar_registry.py`, `calendar_triggers.py`, `api/routers/calendar.py`, and existing calendar tests:

### Already Supported & Reused
- **7 immutable registry tables** + `ck_ecc_complete_attestation`, `ck_eso_sha256_len`, `ck_ecc_sha256_len`, and `ck_cal_audit_action` in [tables.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/models/tables.py) and [0007_phase4g2_calendar_registry.py](file:///C:/Users/Lenovo/legendquant-ai/backend/alembic/versions/0007_phase4g2_calendar_registry.py).
- **3-layer immutability enforcement** (ORM listeners + SQLite triggers + PostgreSQL trigger DDL + manifest SHA-256 verification on read) in [calendar_triggers.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/database/calendar_triggers.py) and [calendar_registry.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/services/calendar_registry.py).
- **Per-exchange coverage & split intraday windows** in [calendar.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/market_data/calendar.py).
- **Read-only authenticated Step 3B API endpoints** in [calendar.py router](file:///C:/Users/Lenovo/legendquant-ai/backend/app/api/routers/calendar.py) (zero write/activation routes).

### Missing Capabilities Closed in Step 4A
1. **Multi-document provenance contract (`OfficialSourceDocument` / `OfficialCalendarBundle`):** Previously `ExchangeCalendarCoverage` held only one annual circular reference per `(version, exchange, year)` and no structured source-document bundle validator existed to enforce title, circular ID, official host check (`nseindia.com`/`bseindia.com`), publication/retrieval date ordering, format, 64-hex SHA-256 validation, and cryptographic `raw_bytes` verification.
2. **Duplicate, date-format, conflict, and supersession resolution:** Previously there was no source-level validator rejecting malformed dates, cross-year date leakage, intra-circular duplicates, duplicate `circular_id`s, un-superseded cross-document contradictions, cyclic supersessions, or base-version override conflicts without explicit supersession.
3. **Per-exchange/year completeness evaluator:** Previously no automated gate checked annual circular completeness, full `Jan 1..Dec 31` span, special-session/exceptional-closure review attestations, `unavailable`/`ambiguous` source exclusions, and `UNVERIFIED_WINDOW` elimination before marking `COMPLETE`.
4. **Activation completeness guard (`_assert_version_activatable`):** Previously `create_calendar_version`, `publish_calendar_correction_version`, and `activate_calendar_version` permitted activating versions whose coverage contained `unverified`/`partial` years or `UNVERIFIED_WINDOW` overrides.
5. **Deterministic idempotency by source-bundle + manifest digest:** Repeated ingestion of identical bundles now returns the existing immutable version (`idempotent_reuse=True`) without inserting duplicates or mutating existing versions.

---

## 5. Phase C — Files Changed & Ingestion Architecture

### Files Created / Modified in Step 4A
1. **Created:** [backend/app/services/calendar_ingestion.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/services/calendar_ingestion.py)
   - Defines `DocumentClassification`, `OfficialDocumentFormat`, `OfficialSessionRecordInput`, `OfficialSourceDocument`, `OfficialCalendarBundle`, `CompletenessAssessment`, `PreparedCalendarIngestion`, `CalendarIngestionResult`, `validate_official_source_document`, `evaluate_official_calendar_bundle`, and `ingest_official_calendar_bundle`.
   - Enforces official domain allowlist (`nseindia.com`, `bseindia.com`), `SAMPLE` isolation (`SyntheticCalendarIsolationError`), strict `YYYY-MM-DD` dates, SHA-256 format & `raw_bytes` verification, intra-/inter-document duplicate & conflict rejection, explicit DAG supersession resolution, completeness evaluation, `activate=False` safe default, atomic transaction rollback, and full multi-document manifest audit logging into `calendar_registry_audit_logs` (`action="version_created"`).
2. **Modified:** [backend/app/services/calendar_registry.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/services/calendar_registry.py)
   - Added `_assert_version_activatable(...)` and wired it into `create_calendar_version(..., activate=True)`, `publish_calendar_correction_version(..., activate=True)`, and `activate_calendar_version(..., allow_unverified_rollback=False)` so unverified/partial calendars or unverified session windows cannot be activated accidentally (while preserving audited `is_rollback=True, allow_unverified_rollback=True` rollback to `v1`).
   - Added optional `audit_payload_extra` support to `create_calendar_version`.
3. **Modified:** [backend/app/services/__init__.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/services/__init__.py)
   - Exported Step 4A public types and functions cleanly.
4. **Created:** [backend/tests/test_calendar_ingestion.py](file:///C:/Users/Lenovo/legendquant-ai/backend/tests/test_calendar_ingestion.py)
   - 9 comprehensive tests using explicitly labeled `is_test_fixture=True` fixtures (`test://pytest-calendar-fixture/...`, `verified_by="pytest_fixture"`).
5. **Created:** [PHASE_4G2_STEP_4A_REPORT.md](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_STEP_4A_REPORT.md) (this report).

No new database tables, Alembic migrations, frontend edits, broker routing, or live-trading changes were introduced.

---

## 6. Verification Results

| Check | Command / Scope | Observed Result |
| :--- | :--- | :--- |
| **1. Focused ingestion & calendar suite** | `pytest backend\tests\test_calendar_ingestion.py backend\tests\test_calendar_registry.py backend\tests\test_calendar_api.py -v --tb=short` | **22 passed, 0 failed, 0 skipped** (`9` ingestion + `7` registry + `6` API) |
| **2. Full backend regression suite** | `pytest backend\tests -v --tb=short` | **188 passed, 0 failed, 0 skipped** (in `42.37s`) |
| **3. Calendar API regression tests** | Included in Check 1 & 2 (`test_calendar_api.py`) | **6 passed, 0 failed** |
| **4. Database integrity check** | `PRAGMA integrity_check` on `data/legendquant.db` | **`[('ok',)]`** |
| **5. Foreign-key check** | `PRAGMA foreign_key_check` on `data/legendquant.db` | **`[]`** (zero violations) |
| **6. Alembic current / head** | `alembic -c alembic.ini current` & `heads` | **`0007_phase4g2_calendar_registry (head)`** |
| **7. Registry v1 preservation check** | Queried `calendar_registry_state`, `calendar_registry_versions`, `exchange_calendar_coverage` on `data/legendquant.db` | Active `v1` (`cal-v1-initial-unverified-seed`, manifest `bffd5d74d2dfd95c1c0228dace64aff25992469b1b7cdaa38379be40e48025d0`), `NSE` 2024–2026 `unverified`, `BSE` 2023–2026 `partial`, **0 complete years** |
| **8. Frozen dataset SHA-256** | `hashlib.sha256` on `data/sample/lqdemo_daily.csv` | **`f99f2cc0379740a42178cfa56464ad95d6f900af83d5091a93831bfa63c53f09`** (unchanged) |
| **9. Diff whitespace / patch check** | `git diff --check` | Exit code **0** (clean) |
| **10. Static fallback audit** | Inspected all `.weekday(`, `KNOWN_NSE_BSE_HOLIDAYS`, `missing_weekdays`, and `SyntheticSampleCalendarAdapter` occurrences across `backend/app` | Zero unguarded real-exchange weekday fallbacks: `.weekday(` occurs only inside `SyntheticSampleCalendarAdapter`, legacy `quality.missing_weekdays` (explicit holiday list), and `VersionedExchangeCalendar` post-verification weekend branch (`year_cov` COMPLETE check first) |
| **11. Registry immutability audit** | `sqlite_master` trigger check on `data/legendquant.db` + ORM/SQL trigger tests in `test_calendar_ingestion.py` & `test_calendar_registry.py` | **13 SQLite triggers** active across the 6 immutable tables (`no_update`/`no_delete`) + `calendar_registry_state` (`no_delete`); `backend/app/api/routers/calendar.py` exposes GET routes only |

---

## 7. Git Status & Checkpoint Constraints

- **HEAD:** `1be69cb2cfe2f27311a18389514757b1bb90aa92` (`master`)
- **Staging / Commits / Tags / Push:** None performed (working tree preserved uncommitted per Step 4A Section 10).
- **Modified tracked files (30 — all 30 inherited from Steps 1A–3B, with `backend/app/services/__init__.py` extended in Step 4A):**
  `backend/app/api/routers/research.py`, `backend/app/api/schemas.py`, `backend/app/database/session.py`, `backend/app/main.py`, `backend/app/market_data/__init__.py`, `backend/app/market_data/calendar.py`, `backend/app/models/__init__.py`, `backend/app/models/tables.py`, `backend/app/research/scanner.py`, `backend/app/services/__init__.py`, `backend/app/services/accounts.py`, `backend/app/services/daily_risk.py`, `backend/app/services/exceptions.py`, `backend/app/services/executions.py`, `backend/app/services/journal.py`, `backend/app/services/market_data.py`, `backend/app/services/orders.py`, `backend/app/services/paper_execution.py`, `backend/app/services/paper_workflow.py`, `backend/app/services/research.py`, `backend/app/services/risk_decisions.py`, `backend/app/strategies/indicators.py`, `backend/tests/test_alembic_migrations.py`, `backend/tests/test_corporate_actions_and_resolution.py`, `backend/tests/test_daily_risk_persistence.py`, `backend/tests/test_market_data_providers.py`, `backend/tests/test_minervini_strategy.py`, `backend/tests/test_oneil_strategy.py`, `backend/tests/test_research_engine.py`, `backend/tests/test_weinstein_strategy.py`
- **Untracked files (13 — 10 inherited from Steps 1A–3B including `backend/app/services/calendar_registry.py` updated in Step 4A, plus 3 newly created Step 4A files):**
  `PHASE_4G2_STEP_3B_REPORT.md`, `PHASE_4G2_STEP_4A_REPORT.md`, `backend/alembic/versions/0007_phase4g2_calendar_registry.py`, `backend/app/api/routers/calendar.py`, `backend/app/database/calendar_triggers.py`, `backend/app/services/calendar_ingestion.py`, `backend/app/services/calendar_registry.py`, `backend/tests/calendar_test_helpers.py`, `backend/tests/test_calendar_api.py`, `backend/tests/test_calendar_consumer_integration.py`, `backend/tests/test_calendar_domain.py`, `backend/tests/test_calendar_ingestion.py`, `backend/tests/test_calendar_registry.py`

---

## 8. Remaining Blockers Before Step 4B / Verified Calendar Publication

1. **NSE 2024 404 circulars (`NSE/CMTR/60338`, `NSE/CMTR/60340`):** Direct archive URLs returned HTTP 404; must either retrieve verified Equity circular text/archive or retain `2024-01-20` / `2024-01-22` NSE evidence as `partial`/`unverified` unless corroborated by official NSE Equity archives.
2. **BSE PDF font-encoding & missing direct notice pages:** `20261019-9.pdf` uses Type0 Identity-H glyph encoding not extractable via stdlib `zlib` alone (requires `pypdf`/`pdfminer`/PDF renderer verification to confirm exact Muhurat windows vs BSE Equity notice), and BSE 2023 annual, Mar 02 DR (`2024`), May 20 / Nov 20 election (`2024`), and Feb 01 (`2026` Equity) direct notices remain unretrieved.
3. **Full annual special-session / ad-hoc sweep for 2025 & 2026:** Even where annual + Budget + Muhurat circulars were retrieved (`NSE 2025/2026`, `BSE 2025`), an explicit completeness audit across all SEBI BCP/DR mock-to-live drills and ad-hoc circulars for those years is required before operator sign-off promotes any year to `COMPLETE`.
4. **2027 Exchange Holidays Unpublished:** Official NSE and BSE 2027 trading-holiday circulars have not been published as of 2026-12-20; 2027 dates must remain fail-closed beyond the verified horizon.
5. **Step 4A Stop Condition Observed:** No official calendar version was ingested into or activated in `data/legendquant.db`. Registry `v1` remains active with `0` complete years pending explicit approval for Step 4B.
