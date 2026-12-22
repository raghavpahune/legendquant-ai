# ANTIGRAVITY GITHUB TRANSFER REVIEW RESOLUTION

**Project:** LegendQuant AI  
**Generated:** 2026-12-22T12:34:00+05:30  
**Repository:** `C:\Users\Lenovo\legendquant-ai` (`master`, `HEAD = 1be69cb2cfe2f27311a18389514757b1bb90aa92`)  
**Remote:** `origin -> https://github.com/raghavpahune/legendquant-ai.git`  
**Prior Inventory Reviewed:** [ANTIGRAVITY_GITHUB_TRANSFER_INVENTORY_REPORT.md](file:///C:/Users/Lenovo/legendquant-ai/ANTIGRAVITY_GITHUB_TRANSFER_INVENTORY_REPORT.md) (`SHA-256: FC5DF3417BE1D84794614E43D170287117EA6725890824C3B3B849CC8DFF9592`)  
**Operation Mode:** Strictly **READ-ONLY** resolution analysis (no code/test edits, no staging, no commits, no branch creation/switching, no pushes)

---

## 1. Executive Resolution Summary

All **`18`** baseline `REVIEW` items from Section 2.2.C (`#80`–`#97`) of [ANTIGRAVITY_GITHUB_TRANSFER_INVENTORY_REPORT.md](file:///C:/Users/Lenovo/legendquant-ai/ANTIGRAVITY_GITHUB_TRANSFER_INVENTORY_REPORT.md) (plus the `2` transfer-preparation documents created in this sequence) and the GitHub remote divergence have been fully investigated:

1. **`backend/tests/test_calendar_bse_step4ka.py` -> Recommend `INCLUDE`:** Essential for full **`224/224`** backend suite reproducibility (`4` BSE Step 4K-A tests; excluding it drops the suite to `220` tests). Exposes zero secrets/tokens; its local `.gemini` scratch directory lookup (`L175`) and `data/legendquant.db` lookup (`L497`) both degrade gracefully on clean clones (`if raw_dir.is_dir() else None` and `pytest.skip`).
2. **All `17` `PHASE_4G2_STEP_*.md` Reports -> `0` secrets found; exact split by evidentiary value:**
   - **`12` Unique Primary-Evidence / Architecture / Consolidation / Lineage Audit Reports -> Recommend `INCLUDE`** (preserving original SHA-256 integrity intact without silently editing historical reports).
   - **`5` Superseded Intermediate Step Reports (`STEP_3B`, `4A`, `4F`, `4F_C`, `4F_D`) -> `NEEDS USER DECISION`** (safe to `INCLUDE` for a 100% unbroken audit chain, or `EXCLUDE` from the transfer commit to trim root-directory report volume since their code/tests/findings rolled forward cleanly).
3. **GitHub Remote Divergence Resolved (`origin` Live Verified):**
   - Network access is available outside the sandbox: `git ls-remote --heads --tags origin` and `git fetch origin --prune` succeeded cleanly (`exit 0`).
   - GitHub `origin/master` is at `bee3a634c40ba590f6ed8ad704ba1306acb58203` (**zero unknown upstream commits**); local `master` (`1be69cb2cfe2f27311a18389514757b1bb90aa92`) is **1 strict fast-forward docs commit ahead** (`docs(research): finalize open-source component audit and integration roadmap`, adding only the `4` `LEGENDQUANT_*` open-source research files).
   - `refs/heads/integration/antigravity-transfer` **does not exist on GitHub**, confirming zero remote-overwrite collision risk.
4. **Dataset Checksum Preservation (`data/sample/lqdemo_daily.csv`):** Verified unchanged (`2,227` B, `F99F2CC0379740A42178CFA56464AD95D6F900AF83D5091A93831BFA63C53F09`); safe non-destructive 3-part sidecar + doc + test-assertion preservation method proposed in Section 4.

---

## 2. Detailed File-by-File Resolution of All `18` Baseline `REVIEW` Items

### A. Special Inspection: `backend/tests/test_calendar_bse_step4ka.py`

- **Exact Path:** [backend/tests/test_calendar_bse_step4ka.py](file:///C:/Users/Lenovo/legendquant-ai/backend/tests/test_calendar_bse_step4ka.py) (`584` lines, `29,554` bytes)
- **Purpose & Relevance:** Implements all `4` Phase 4G-2 Step 4K-A tests validating BSE `2023–2025` candidate JSON manifests (`L170-258`), isolated BSE ingestion & Commodity/EGR-vs-Equity holiday isolation (`L261-365`), dual-exchange `NSE+BSE` consolidated candidate creation & `2026`/`2027` fail-closed parity (`L368-488`), and local runtime `v1..v10` DB checks (`L491-584`).
- **Workstation-Path Inspection:**
  - `L174-177`: `raw_dir = Path(r"C:\Users\Lenovo\.gemini\antigravity\brain\ff5712c5-68f1-4ee6-9c45-8bfc7deb05c6\scratch\official_docs_step4i\bse_notices")`, `raw_by_cid = {p.stem: p for p in raw_dir.glob("*.html")} if raw_dir.is_dir() else None`. When absent (GitHub Actions / fresh clone), `raw_by_cid` evaluates to `None`, while manifest schema/host/SHA-format/holiday validation and in-memory raw-byte SHA mismatch enforcement (`L211-215`) still execute unconditionally.
  - `L497-498`: `if not LIVE_DB_PATH.exists(): pytest.skip("Runtime data/legendquant.db not present in workspace")` safely skips local-DB-only assertions when `data/legendquant.db` is excluded.
- **Secrets / Exposure Risk:** **`0` credentials or tokens** (only Windows username `Lenovo` and local session UUID `ff5712c5-...`, matching conventions already committed in tracked `README.md` and `LEGENDQUANT_OPEN_SOURCE_RESEARCH_AUDIT.md`).
- **Reproducibility Impact if Excluded:** Excluding this file reduces the verified backend test suite from **`224` tests to `220` tests** and leaves BSE `2023–2025` candidate manifests without integration/EGR-separation test coverage.
- **Recommendation:** **`INCLUDE`** (unchanged on `integration/antigravity-transfer`; optional future hygiene follow-up can generalize `L174` to read `os.getenv("LQ_STEP4I_BSE_NOTICES_DIR")`).

### B. All `17` `PHASE_4G2_STEP_*.md` Reports (`56`–`72` in Inventory Baseline)

Regex verification across all 17 reports confirmed **zero API secrets, credentials, or `.env` values** (`"sk-"` hits in `STEP_4F*`, `4G`, `4H`, `4K_A_*` were false substring matches on git tag `phase4g1b-risk-performance`). Historically recorded SHA-256 checksums (`9e05701f...`, `2299f86f...`, `aee4cf16...`, etc.) link across audit reports, so **none should be silently rewritten**.

| # | Exact Path (Size / Lines) | Purpose & Unique Technical Decisions | Path / Duplication Notes | Risk of Inclusion | Recommendation |
|---|---|---|---|---|---|
| 1 | [PHASE_4G2_STEP_3B_REPORT.md](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_STEP_3B_REPORT.md) (`11,223` B / `117`) | Documents initial read-only `/api/v1/calendar/*` routes & `CalendarDomainError` HTTP status mapping | Coverage rolled into `test_calendar_api.py` & later `AUD-MAJ-03` reports (which also cleaned `DEF-MAJ03-01` schemas). `1` `C:\Users\Lenovo\legendquant-ai` ref, `0` `.gemini`/`/home/z/`. | Root `.md` clutter only; `0` secrets | **`NEEDS USER DECISION`** *(Safe `EXCLUDE` as superseded step summary, or `INCLUDE` for completeness)* |
| 2 | [PHASE_4G2_STEP_4A_REPORT.md](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_STEP_4A_REPORT.md) (`33,789` B / `170`) | Establishes `calendar_ingestion.py` architecture & initial 404/partial circular status table | Source gaps (404s, BSE annuals) were later closed in `STEP_4B` & `STEP_4I`. `11` `C:/Users/Lenovo/legendquant-ai` links, `0` `.gemini`/`/home/z/`. | Minimal (redundant source matrix only) | **`NEEDS USER DECISION`** *(Useful ingestion design history, but `STEP_4B`+`4I` supersede its source inventory)* |
| 3 | [PHASE_4G2_STEP_4B_REPORT.md](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_STEP_4B_REPORT.md) (`41,274` B / `242`) | **Unique:** Resolves `NSE/CMTR/60338.zip`, `NSE/MSD/60340.pdf`, 27,013-record NSE circular sweep, `2023-06-28->29` Bakri Id swap, & BSE Identity-H PDF decoding | Not fully duplicated elsewhere. `1` `C:\Users\Lenovo\legendquant-ai` ref + `1` `<appDataDir>\...\scratch\official_docs_step4b\` ref. | Local scratch folder name; `0` secrets | **`INCLUDE`** *(Unique primary NSE evidence provenance)* |
| 4 | [PHASE_4G2_STEP_4C_REPORT.md](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_STEP_4C_REPORT.md) (`21,890` B / `185`) | Documents NSE `2023–2025` candidate creation (`v2`, `v3`, `v4` hashes & manifests) with inline Step 4E `2024-03-23` fix note | Records `v2..v4` provenance before `v5` correction. `1` `C:\Users\Lenovo\legendquant-ai` + `1` `C:\Users\Lenovo\.gemini\...\legendquant_step4c_pre_backup.db` ref. | Local `.gemini` backup filename ref; `0` secrets | **`INCLUDE`** *(Documents `v2..v4` candidate lineage)* |
| 5 | [PHASE_4G2_STEP_4D_REPORT.md](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_STEP_4D_REPORT.md) (`22,857` B / `224`) | **Unique:** Independent audit catching the `2023-03-15` `DR->PR` defect in `v2` (`NSE/CMTR/55911`) & rejecting premature `2023` certification | Origin of `v5` fix & Step 4E clarification addendum. `3` `C:/Users/...` refs + `1` `appDataDir>\...\scratch\official_docs*` ref. | Minor local scratch ref; `0` secrets | **`INCLUDE`** *(Irreplaceable defect-discovery audit trail)* |
| 6 | [PHASE_4G2_STEP_4E_REPORT.md](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_STEP_4E_REPORT.md) (`13,422` B / `136`) | Documents corrected `nse_2023_candidate_manifest.json` (`v2`) & immutable `v5` ingestion (`replace_base_exchange_years`) | Captures why both `v2` & `v5` exist in lineage. `9` `C:/Users/Lenovo/legendquant-ai` refs, `0` `.gemini`/`/home/z/`. | Minimal (file links to repo root) | **`INCLUDE`** *(Explains `nse_2023_candidate_manifest.json` `v2` & `v5`)* |
| 7 | [PHASE_4G2_STEP_4F_REPORT.md](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_STEP_4F_REPORT.md) (`16,665` B / `153`) | Audits `v5` & exposes three consolidation blockers (`RegistryUnavailableError`, stale carry-forward, idempotency hash mismatch) | Verified independently by `4F-C`/`4F-D` & fixed in `calendar_ingestion.py`. `5` `C:/Users/Lenovo/legendquant-ai` refs, `0` `.gemini`/`/home/z/`. | Minimal (intermediate defect log) | **`NEEDS USER DECISION`** *(Safe `EXCLUDE` as superseded intermediate defect log, or `INCLUDE` for full `v5->v6` history)* |
| 8 | [PHASE_4G2_STEP_4F_C_REPORT.md](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_STEP_4F_C_REPORT.md) (`9,958` B / `79`) | Remediation report for Blockers #1–#3 & Limitation #4 in `calendar_ingestion.py` | Code & tests in `test_calendar_nse_step4fc_corrections.py` already preserve this behavior. `4` `C:/Users/Lenovo/legendquant-ai` refs, `0` `.gemini`. | Minimal (intermediate remediation note) | **`NEEDS USER DECISION`** *(Safe `EXCLUDE` alongside `4F`/`4F_D`, or `INCLUDE` for completeness)* |
| 9 | [PHASE_4G2_STEP_4F_D_REPORT.md](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_STEP_4F_D_REPORT.md) (`12,228` B / `106`) | Independent `PASS` verification of `STEP_4F_C` fixes | Summarized/superseded operationally once `STEP_4G` consolidated `v6`. `7` `C:/Users/Lenovo/legendquant-ai` refs, `0` `.gemini`/`/home/z/`. | Minimal (intermediate re-audit note) | **`NEEDS USER DECISION`** *(Safe `EXCLUDE` with `4F`/`4F_C`, or `INCLUDE` for full trace)* |
| 10 | [PHASE_4G2_STEP_4G_REPORT.md](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_STEP_4G_REPORT.md) (`23,118` B / `217`) | Documents creation & rehearsal of consolidated NSE `2023–2025` candidate (`v6`, `122` overrides, `151` windows) | Authoritative lineage record for `v6`. `14` `C:/Users/Lenovo/legendquant-ai` links, `0` `.gemini`/`/home/z/`. | Minimal (file links to repo root) | **`INCLUDE`** *(Canonical `v6` consolidation record)* |
| 11 | [PHASE_4G2_STEP_4H_REPORT.md](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_STEP_4H_REPORT.md) (`20,909` B / `141`) | **Unique Decision:** Activation-readiness audit (`CONDITIONAL PASS — DO NOT ACTIVATE v6 NOW` due to `NSE 2026` & `BSE` gaps) | Governs why `v1` stayed active! `15` `C:/Users/Lenovo/legendquant-ai` links, `0` `.gemini`/`/home/z/`. | Minimal (file links to repo root) | **`INCLUDE`** *(Critical safety/governance decision record)* |
| 12 | [PHASE_4G2_STEP_4I_REPORT.md](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_STEP_4I_REPORT.md) (`47,549` B / `272`) | **Unique Primary Catalog:** Closes `NSE 2026` (to `Dec 20`) & `BSE 2023–2026` evidence gaps via `2,357`-notice sweep & documents SEBI CAS 1.0 / Pre-Open / CAS 2.0 regimes | Primary provenance backing `bse_2023..2025` manifests & 2026 deferral rules. `12` `C:/Users/...` + `1` `.gemini/.../official_docs_step4i/` path. | Local `.gemini` scratch dir path; `0` secrets | **`INCLUDE`** *(Primary BSE & CAS evidence catalog)* |
| 13 | [PHASE_4G2_STEP_4J_REPORT.md](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_STEP_4J_REPORT.md) (`41,329` B / `219`) | **Unique Architecture Spec:** Assesses `BSE 2023–2025` manifest rules, `2026` partial-year blocks, & `CAS 1.0` schema v1.1 design | Directly authorizes `bse_2023..2025` manifests & identifies consumer/partial-year rules. `42` `C:/Users/Lenovo/legendquant-ai` refs, `0` `.gemini`/`/home/z/`. | Minimal (workspace Markdown links) | **`INCLUDE`** *(Architecture baseline for Step 4K-A/future CAS)* |
| 14 | [PHASE_4G2_STEP_4J_INDEPENDENT_AUDIT.md](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_STEP_4J_INDEPENDENT_AUDIT.md) (`33,591` B / `179`) | **Originating Audit Spec:** Defines **`AUD-MAJ-01`**, **`AUD-MAJ-02`**, **`AUD-MAJ-03`**, and `AUD-MIN-01..03` | Essential prerequisite for understanding the `3` closed `AUD-MAJ` audits! `42` `C:/Users/...` + `1` `.gemini/.../bse_notices/` ref. | Local `.gemini` scratch dir ref; `0` secrets | **`INCLUDE`** *(Defines `AUD-MAJ-01..03`)* |
| 15 | [PHASE_4G2_STEP_4K_A_REPORT.md](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_STEP_4K_A_REPORT.md) (`30,130` B / `246`, `SHA 9e05701f...` restored) | Canonical Step 4K-A implementation record (`bse_2023..2025` manifests, `v7..v10`, `46`-notice hashes) | Explains BSE `v7..v9` & dual `v10`. `17` `C:/Users/Lenovo/legendquant-ai` links, `0` `.gemini`/`/home/z/`. | Minimal (file links to repo root) | **`INCLUDE`** *(Canonical BSE & `v10` record)* |
| 16 | [PHASE_4G2_STEP_4K_A_INDEPENDENT_AUDIT.md](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_STEP_4K_A_INDEPENDENT_AUDIT.md) (`35,286` B / `238`) | Independent Step 4K-A audit raising `FAIL-4KA-01` & `MOD-4KA-01` (v7–v9 single-year activation gap) | Explains `FAIL-4KA-01` & tracks open `MOD-4KA-01`. `17` `C:/Users/...`, `4` `.gemini` scratch refs, `1` `/home/z/my-project/legendquant-ai` prompt quote. | Mentions local `.gemini` paths & separate GLM path string; `0` secrets | **`INCLUDE`** *(Tracks `MOD-4KA-01` & `FAIL-4KA-01`)* |
| 17 | [PHASE_4G2_STEP_4K_A_RESTORATION_REAUDIT.md](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_STEP_4K_A_RESTORATION_REAUDIT.md) (`14,907` B / `162`) | Independently resolves `FAIL-4KA-01` (`CONDITIONAL PASS`), verifying `9e05701f...` restoration & `v1..v10` parity | Closes `FAIL-4KA-01`. `9` `C:/Users/...`, `1` `.gemini/.../transcript_full.jsonl` ref, `1` `/home/z/my-project/legendquant-ai` quote. | Mentions local `.gemini` log filename & GLM path string; `0` secrets | **`INCLUDE`** *(Closes `FAIL-4KA-01` audit finding)* |

*Note on `2` Transfer-Preparation Reports (added after the `97`-item inventory baseline):*
- `#98` [ANTIGRAVITY_GITHUB_TRANSFER_INVENTORY_REPORT.md](file:///C:/Users/Lenovo/legendquant-ai/ANTIGRAVITY_GITHUB_TRANSFER_INVENTORY_REPORT.md) (`51,004` B, `SHA-256: FC5DF3417BE1D84794614E43D170287117EA6725890824C3B3B849CC8DFF9592`) and `#99` `ANTIGRAVITY_GITHUB_TRANSFER_REVIEW_RESOLUTION.md` (this file) — **`NEEDS USER DECISION`** (`INCLUDE` if you want transfer governance records committed onto `integration/antigravity-transfer`, or **`EXCLUDE`** as local pre-transfer checklists leaving the transfer branch free of meta-prep docs).

*Sanitization Principle:* Do **not** edit historical Step/Audit Markdown files silently—all audit digests (`9e05701f...`, `2299f86f...`, `aee4cf16...`, etc.) rely on exact preserved bytes. If clean public-repo aesthetics are preferred later, run a separate explicit docs-relocation PR (e.g., moving `PHASE_4G2_*.md` under `docs/audits/phase4g2/`) after transfer.

---

## 3. GitHub Remote Divergence & Ancestry Verification

Executed live read-only checks against `origin` (`https://github.com/raghavpahune/legendquant-ai.git`) outside sandbox restrictions:

| Command Executed | Exit | Observed Output & Finding |
|---|---|---|
| `git ls-remote --heads --tags origin` *(sandboxed first -> DNS blocked `Could not resolve host: github.com`; then unsandboxed read-only)* | `0` | Remote has **only one branch**: `refs/heads/master = bee3a634c40ba590f6ed8ad704ba1306acb58203`, plus all **`9` milestone tags** (`phase4a-baseline` .. `phase4g1b-risk-performance`) matching local tags 100%. **`refs/heads/integration/antigravity-transfer` does NOT exist remotely.** |
| `git fetch origin --prune` *(unsandboxed)* | `0` | Confirmed `origin/master` remains `bee3a634c40ba590f6ed8ad704ba1306acb58203`; zero upstream divergence or stale remote branches. |
| `git merge-base --is-ancestor bee3a634... 1be69cb2...` | `0` | `bee3a63` (`origin/master`) is a **direct ancestor** of local `HEAD` (`1be69cb`). Zero split/rebased history. |
| `git log --stat origin/master..HEAD` | `0` | Local `master` is **strictly `1` commit ahead** (`1be69cb`, `docs(research): finalize open-source component audit and integration roadmap`, authored `2026-12-20`), touching **only `4` tracked research Markdown files** (`LEGENDQUANT_INTEGRATION_ROADMAP.md`, `LEGENDQUANT_OPEN_SOURCE_COMPONENT_REGISTRY.md`, `LEGENDQUANT_OPEN_SOURCE_RESEARCH_AUDIT.md`, `LEGENDQUANT_OPEN_SOURCE_RESEARCH_REPORT.md`, `+971` insertions). |

**Divergence Conclusion:** Pushing `integration/antigravity-transfer` branched from local `HEAD` (`1be69cb`) includes the finalized open-source research commit cleanly atop `origin/master` (`bee3a63`), creates a brand-new remote branch without touching `origin/master`, and carries **zero risk of overwriting remote work**.

---

## 4. Safe Checksum Preservation Recommendation (`data/sample/lqdemo_daily.csv`)

Checked [data/sample/lqdemo_daily.csv](file:///C:/Users/Lenovo/legendquant-ai/data/sample/lqdemo_daily.csv) (`2,227` bytes, verified `SHA-256: F99F2CC0379740A42178CFA56464AD95D6F900AF83D5091A93831BFA63C53F09`, unchanged) alongside [data/sample/README.md](file:///C:/Users/Lenovo/legendquant-ai/data/sample/README.md), [sample.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/market_data/sample.py), and [test_sample_data.py](file:///C:/Users/Lenovo/legendquant-ai/backend/tests/test_sample_data.py).

**Recommended Method (Deferred Until Post-Authorization Step — Zero Edits Applied Now):**
1. Add a standard detached checksum sidecar [`data/sample/lqdemo_daily.csv.sha256`](file:///C:/Users/Lenovo/legendquant-ai/data/sample/lqdemo_daily.csv) containing exact lowercase SHA-256 (`f99f2cc0379740a42178cfa56464ad95d6f900af83d5091a93831bfa63c53f09  lqdemo_daily.csv`), without altering a single byte of `lqdemo_daily.csv`.
2. Record the SHA-256 value explicitly inside [`data/sample/README.md`](file:///C:/Users/Lenovo/legendquant-ai/data/sample/README.md).
3. Add a deterministic check inside [`backend/tests/test_sample_data.py`](file:///C:/Users/Lenovo/legendquant-ai/backend/tests/test_sample_data.py) asserting the live file bytes match the `.sha256` sidecar so any future accidental edit to `lqdemo_daily.csv` fails `pytest` automatically.

---

## 5. Recommended Final Transfer Lists

### 5.1 Recommended Final `INCLUDE` List (`92` Files = `79` Inventory `INCLUDE` + `13` Approved `REVIEW`)
- **`38` Modified files** (`#01`–`#38` from Inventory Report §2.1: `26` backend app, `9` backend tests, `3` frontend files).
- **`24` Untracked backend code / migration / calendar-manifest / core test files** (`#56`–`#79` from Inventory Report §2.2.B).
- **`17` Closed `AUD-MAJ-01..03` audit & remediation reports** (`#39`–`#55` from Inventory Report §2.2.A).
- **`+1` [`backend/tests/test_calendar_bse_step4ka.py`](file:///C:/Users/Lenovo/legendquant-ai/backend/tests/test_calendar_bse_step4ka.py)** (required for full `224/224` test suite).
- **`+12` High-value Phase 4G-2 primary-evidence / audit / lineage Step reports:** `STEP_4B`, `4C`, `4D`, `4E`, `4G`, `4H`, `4I`, `4J_REPORT`, `4J_INDEPENDENT_AUDIT`, `4K_A_REPORT`, `4K_A_INDEPENDENT_AUDIT`, `4K_A_RESTORATION_REAUDIT`.

### 5.2 Recommended Final `EXCLUDE` List (`14,309` Ignored Files)
All `14,309` `.gitignore`-matched entries remain **excluded** without changes:
- `.env` (`1`), `data/legendquant.db` (`1`), `.run/backups/**` (`6` DBs/zip archive), `.run/benchmark_*.json` (`2`), `frontend/tsconfig.tsbuildinfo` (`1`), `.venv/**` (`9,334`), `frontend/node_modules/**` (`4,834`), `**/__pycache__/**` (`122`), `.pytest_cache/**` (`5`), `frontend/dist/**` (`3`).

### 5.3 Remaining `NEEDS USER DECISION` (`5` Intermediate Step Docs + `2` Transfer Prep Docs = `7` Files)
- **`5` Superseded/Intermediate Step Logs:** `PHASE_4G2_STEP_3B_REPORT.md`, `PHASE_4G2_STEP_4A_REPORT.md`, `PHASE_4G2_STEP_4F_REPORT.md`, `PHASE_4G2_STEP_4F_C_REPORT.md`, `PHASE_4G2_STEP_4F_D_REPORT.md` *(include for 100% verbatim chronicle, or leave untracked/backed up outside the transfer branch)*.
- **`2` Transfer-Preparation Reports:** [ANTIGRAVITY_GITHUB_TRANSFER_INVENTORY_REPORT.md](file:///C:/Users/Lenovo/legendquant-ai/ANTIGRAVITY_GITHUB_TRANSFER_INVENTORY_REPORT.md) and `ANTIGRAVITY_GITHUB_TRANSFER_REVIEW_RESOLUTION.md` *(include as transfer governance proof on `integration/antigravity-transfer`, or keep local)*.

---

## 6. Unresolved Risks & Recommended Next Operation

- **Open Non-Blocking Governance Note:** Existing historical reports & `test_calendar_bse_step4ka.py:L175` retain local `C:\Users\Lenovo\...` / `.gemini` references (zero secrets/tokens); also `MOD-4KA-01` (future candidate activation rules) remains documented & deferred with Registry `v1` safely active.
- **Safety Invariants Verified Unchanged:** `live_order_routing_enabled() == False`; `master` remains at `1be69cb`; `origin/master` remains at `bee3a63`; `STAGED = 0`; `MOD = 38`, `UNT = 61` (`+1` for this resolution report), `IGN = 14,309`.
- **Recommended Next Operation (Awaiting Your Explicit Approval):**
  1. Confirm your decision on the `5` intermediate `STEP_*` reports and `2` transfer-prep reports (either include all `99` working-tree files, or commit the clean `92`-file set).
  2. Optionally authorize adding `data/sample/lqdemo_daily.csv.sha256` + README/test check before staging.
  3. Authorize executing the non-destructive branch & transfer sequence (`git checkout -b integration/antigravity-transfer`, explicit `git add -- <files>`, `git commit`, and `git push -u origin integration/antigravity-transfer` — keeping `master` untouched).
