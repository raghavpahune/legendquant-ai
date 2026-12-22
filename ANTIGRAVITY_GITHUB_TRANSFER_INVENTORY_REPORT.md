# ANTIGRAVITY GITHUB TRANSFER INVENTORY & PREPARATION REPORT

**Project:** LegendQuant AI  
**Generated:** 2026-12-22T12:25:00+05:30  
**Repository Root:** `C:\Users\Lenovo\legendquant-ai` (`C:/Users/Lenovo/legendquant-ai`)  
**Remote (`origin`):** `https://github.com/raghavpahune/legendquant-ai.git`  
**Current Branch:** `master`  
**Current HEAD:** `1be69cb2cfe2f27311a18389514757b1bb90aa92` (`docs(research): finalize open-source component audit and integration roadmap`)  
**Proposed Transfer Branch:** `integration/antigravity-transfer`  
**Operation Mode:** Strictly read-only inventory & transfer preparation (`0` files staged, committed, pushed, modified, reset, cleaned, or deleted)

---

## 1. Repository Baseline & Git Inventory Summary

| Property | Value |
|---|---|
| Workspace Path | `C:\Users\Lenovo\legendquant-ai` |
| Git Top-Level Root | `C:/Users/Lenovo/legendquant-ai` |
| Current Branch | `master` |
| Local `HEAD` Commit | `1be69cb2cfe2f27311a18389514757b1bb90aa92` (`1` local docs commit ahead of `refs/remotes/origin/master`) |
| Cached Remote Ref (`refs/remotes/origin/master`) | `bee3a634c40ba590f6ed8ad704ba1306acb58203` (`phase4g1b-risk-performance`) |
| Remote URL (`fetch` & `push`) | `https://github.com/raghavpahune/legendquant-ai.git` |
| Existing Local Branches | `master` (`integration/antigravity-transfer` does **not** exist locally yet) |
| Tracked Files in `HEAD` (`git ls-files`) | `165` (`11` root, `105` `backend/`, `4` `data/`, `12` `docs/`, `31` `frontend/`, `1` `notebooks/`, `1` `scripts/`) |
| Existing Tags (`9`) | `phase4a-baseline` (`c8afbe5`), `phase4b-minervini` (`8edbbbf`), `phase4b-verified` (`01eb764`), `phase4c-oneil-weinstein` (`483d8a6`), `phase4d-market-data` (`873e31a`), `phase4e-data-manager` (`ebdcc95`), `phase4f-research-engine` (`daa4b75`), `phase4g1a-corporate-actions` (`7447075`), `phase4g1b-risk-performance` (`143b701`) |
| Pre-Report Modified Files (`M`) | **`38`** |
| Pre-Report Untracked Files (`??`) | **`59`** (`60` post-report after creating `ANTIGRAVITY_GITHUB_TRANSFER_INVENTORY_REPORT.md`) |
| Ignored Files (`!!`, `--ignored -uall`) | **`14,309`** (`11` discrete special files + `14,298` generated/dependency files across `5` cache/vendor directories) |

### Classification Action Totals (Baseline vs. Post-Report)

| Action | BaselineDirty (`97`) | Ignored (`14,309`) | Total Baseline (`14,406`) | Total Post-Report (`14,407`) | Summary Breakdown |
|---|---|---|---|---|---|
| **INCLUDE** | `79` | `0` | **`79`** | **`79`** | `38` modified source/test files (`26` backend, `9` backend tests, `3` frontend) + `24` untracked backend code/migration/calendar-manifest/test files + `17` closed `AUD-MAJ-01..03` audit/remediation reports |
| **EXCLUDE** | `0` | `14,309` | **`14,309`** | **`14,309`** | `1` `.env` file, `6` SQLite/archive DB files (`data/legendquant.db` + `.run/backups/**`), `2` `.run/benchmark_*.json`, `1` `repo_snapshot.zip`, `1` `tsconfig.tsbuildinfo`, `9,334` `.venv/**`, `4,834` `frontend/node_modules/**`, `122` `**/__pycache__/**`, `5` `.pytest_cache/**`, `3` `frontend/dist/**` |
| **REVIEW** | `18` | `0` | **`18`** | **`19`** | `1` `backend/tests/test_calendar_bse_step4ka.py` (contains non-secret `.gemini` scratch path with safe `is_dir()` guard — recommend `INCLUDE`), `17` `PHASE_4G2_STEP_*.md` intermediate step logs/audits (contain local Windows `.gemini` paths and two quote the separate GLM path `/home/z/my-project/...`), plus `1` newly added `ANTIGRAVITY_GITHUB_TRANSFER_INVENTORY_REPORT.md` (transfer inventory itself) |

---

## 2. File-by-File Inventory Classification (`38` Modified + `59` Untracked Baseline + `1` This Report)

### 2.1 Modified Files (`38` — All `REQUIRED_PROJECT_SOURCE`, `INCLUDE`)

| # | Relative Path | Status | Category | Action | Reason | Sensitive Info | Necessary to Reproduce |
|---|---|---|---|---|---|---|---|
| 1 | [backend/app/api/routers/backtests.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/api/routers/backtests.py) | `M` | `REQUIRED_PROJECT_SOURCE` | `INCLUDE` | Phase 4G-2 calendar-bound backtest API integration | No | Yes |
| 2 | [backend/app/api/routers/market_data.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/api/routers/market_data.py) | `M` | `REQUIRED_PROJECT_SOURCE` | `INCLUDE` | Coverage `calendar_version_seq` pinning & provenance fields | No | Yes |
| 3 | [backend/app/api/routers/research.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/api/routers/research.py) | `M` | `REQUIRED_PROJECT_SOURCE` | `INCLUDE` | Research candidate pinning & dynamic `is_active_calendar` | No | Yes |
| 4 | [backend/app/api/schemas.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/api/schemas.py) | `M` | `REQUIRED_PROJECT_SOURCE` | `INCLUDE` | Calendar registry & research/market-data provenance schemas (`DEF-MAJ03-01` verified) | No | Yes |
| 5 | [backend/app/database/session.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/database/session.py) | `M` | `REQUIRED_PROJECT_SOURCE` | `INCLUDE` | Calendar registry cache/session integration hooks | No | Yes |
| 6 | [backend/app/execution/paper/simulator.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/execution/paper/simulator.py) | `M` | `REQUIRED_PROJECT_SOURCE` | `INCLUDE` | Calendar-aware paper simulation integration (`live_order_routing_enabled() == False`) | No | Yes |
| 7 | [backend/app/main.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/main.py) | `M` | `REQUIRED_PROJECT_SOURCE` | `INCLUDE` | Mounts `/api/v1/calendar` router & calendar exception handlers | No | Yes |
| 8 | [backend/app/market_data/__init__.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/market_data/__init__.py) | `M` | `REQUIRED_PROJECT_SOURCE` | `INCLUDE` | Exports Phase 4G-2 calendar domain types & errors | No | Yes |
| 9 | [backend/app/market_data/calendar.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/market_data/calendar.py) | `M` | `REQUIRED_PROJECT_SOURCE` | `INCLUDE` | Exchange Calendar Port, fail-closed session/horizon checks, `AUD-MAJ-01` remediation | No | Yes |
| 10 | [backend/app/models/__init__.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/models/__init__.py) | `M` | `REQUIRED_PROJECT_SOURCE` | `INCLUDE` | Exports Phase 4G-2 calendar ORM models | No | Yes |
| 11 | [backend/app/models/tables.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/models/tables.py) | `M` | `REQUIRED_PROJECT_SOURCE` | `INCLUDE` | 7 persistent calendar registry tables & provenance columns matching Alembic `0007` | No | Yes |
| 12 | [backend/app/research/engine.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/research/engine.py) | `M` | `REQUIRED_PROJECT_SOURCE` | `INCLUDE` | Research backtest/walk-forward/comparison calendar metadata | No | Yes |
| 13 | [backend/app/research/scanner.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/research/scanner.py) | `M` | `REQUIRED_PROJECT_SOURCE` | `INCLUDE` | Multi-stock scanner calendar pinning & `DEF-MAJ03-02` `SAMPLE`-only fix | No | Yes |
| 14 | [backend/app/services/__init__.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/services/__init__.py) | `M` | `REQUIRED_PROJECT_SOURCE` | `INCLUDE` | Exports calendar registry & ingestion services | No | Yes |
| 15 | [backend/app/services/accounts.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/services/accounts.py) | `M` | `REQUIRED_PROJECT_SOURCE` | `INCLUDE` | Calendar-integrated paper account service updates | No | Yes |
| 16 | [backend/app/services/daily_risk.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/services/daily_risk.py) | `M` | `REQUIRED_PROJECT_SOURCE` | `INCLUDE` | Exchange-calendar session awareness for IST daily risk baselines | No | Yes |
| 17 | [backend/app/services/exceptions.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/services/exceptions.py) | `M` | `REQUIRED_PROJECT_SOURCE` | `INCLUDE` | HTTP exception mappings (`404`/`422`/`400`) for calendar & provenance | No | Yes |
| 18 | [backend/app/services/executions.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/services/executions.py) | `M` | `REQUIRED_PROJECT_SOURCE` | `INCLUDE` | Execution provenance binding updates | No | Yes |
| 19 | [backend/app/services/journal.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/services/journal.py) | `M` | `REQUIRED_PROJECT_SOURCE` | `INCLUDE` | Trade journal provenance alignment | No | Yes |
| 20 | [backend/app/services/market_data.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/services/market_data.py) | `M` | `REQUIRED_PROJECT_SOURCE` | `INCLUDE` | Ingestion/coverage/session validation wired to `VersionedExchangeCalendar` | No | Yes |
| 21 | [backend/app/services/orders.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/services/orders.py) | `M` | `REQUIRED_PROJECT_SOURCE` | `INCLUDE` | Paper order provenance consistency | No | Yes |
| 22 | [backend/app/services/paper_execution.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/services/paper_execution.py) | `M` | `REQUIRED_PROJECT_SOURCE` | `INCLUDE` | Active-registry binding for runtime paper execution (`AUD-MAJ-02`) | No | Yes |
| 23 | [backend/app/services/paper_workflow.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/services/paper_workflow.py) | `M` | `REQUIRED_PROJECT_SOURCE` | `INCLUDE` | Strict `SAMPLE` vs active-registry binding in paper workflow | No | Yes |
| 24 | [backend/app/services/research.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/services/research.py) | `M` | `REQUIRED_PROJECT_SOURCE` | `INCLUDE` | Candidate calendar pinning & `NEW-MAJ03-01` evaluated-bar provenance fix | No | Yes |
| 25 | [backend/app/services/risk_decisions.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/services/risk_decisions.py) | `M` | `REQUIRED_PROJECT_SOURCE` | `INCLUDE` | Calendar-aware risk decision logging | No | Yes |
| 26 | [backend/app/strategies/indicators.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/strategies/indicators.py) | `M` | `REQUIRED_PROJECT_SOURCE` | `INCLUDE` | Indicator helper updates supporting calendar-validated series | No | Yes |
| 27 | [backend/tests/test_alembic_migrations.py](file:///C:/Users/Lenovo/legendquant-ai/backend/tests/test_alembic_migrations.py) | `M` | `REQUIRED_PROJECT_SOURCE` | `INCLUDE` | Verifies Alembic `0007` schema, triggers, and initial `v1` seed | No | Yes |
| 28 | [backend/tests/test_corporate_actions_and_resolution.py](file:///C:/Users/Lenovo/legendquant-ai/backend/tests/test_corporate_actions_and_resolution.py) | `M` | `REQUIRED_PROJECT_SOURCE` | `INCLUDE` | Corporate-action tests updated for explicit calendar bindings (uses dummy test `api_token`) | No | Yes |
| 29 | [backend/tests/test_daily_risk_persistence.py](file:///C:/Users/Lenovo/legendquant-ai/backend/tests/test_daily_risk_persistence.py) | `M` | `REQUIRED_PROJECT_SOURCE` | `INCLUDE` | Daily risk persistence tests updated for explicit calendar bindings (dummy `api_token`) | No | Yes |
| 30 | [backend/tests/test_market_data_providers.py](file:///C:/Users/Lenovo/legendquant-ai/backend/tests/test_market_data_providers.py) | `M` | `REQUIRED_PROJECT_SOURCE` | `INCLUDE` | Provider ingestion tests updated for explicit verified calendars (dummy test tokens) | No | Yes |
| 31 | [backend/tests/test_minervini_strategy.py](file:///C:/Users/Lenovo/legendquant-ai/backend/tests/test_minervini_strategy.py) | `M` | `REQUIRED_PROJECT_SOURCE` | `INCLUDE` | Minervini suite updated for explicit calendar bindings (dummy test `api_token`) | No | Yes |
| 32 | [backend/tests/test_oneil_strategy.py](file:///C:/Users/Lenovo/legendquant-ai/backend/tests/test_oneil_strategy.py) | `M` | `REQUIRED_PROJECT_SOURCE` | `INCLUDE` | O'Neil CAN SLIM suite updated for explicit calendar bindings (dummy test `api_token`) | No | Yes |
| 33 | [backend/tests/test_paper_simulator.py](file:///C:/Users/Lenovo/legendquant-ai/backend/tests/test_paper_simulator.py) | `M` | `REQUIRED_PROJECT_SOURCE` | `INCLUDE` | Simulator tests including `AUD-MAJ-02` parity coverage | No | Yes |
| 34 | [backend/tests/test_research_engine.py](file:///C:/Users/Lenovo/legendquant-ai/backend/tests/test_research_engine.py) | `M` | `REQUIRED_PROJECT_SOURCE` | `INCLUDE` | Research engine integration tests updated for explicit calendar bindings (dummy `api_token`) | No | Yes |
| 35 | [backend/tests/test_weinstein_strategy.py](file:///C:/Users/Lenovo/legendquant-ai/backend/tests/test_weinstein_strategy.py) | `M` | `REQUIRED_PROJECT_SOURCE` | `INCLUDE` | Weinstein Stage Analysis suite updated for explicit calendar bindings (dummy `api_token`) | No | Yes |
| 36 | [frontend/src/api/client.ts](file:///C:/Users/Lenovo/legendquant-ai/frontend/src/api/client.ts) | `M` | `REQUIRED_PROJECT_SOURCE` | `INCLUDE` | Frontend client read-only calendar pinning API updates (`AUD-MAJ-03`) | No | Yes |
| 37 | [frontend/src/test/client.test.ts](file:///C:/Users/Lenovo/legendquant-ai/frontend/src/test/client.test.ts) | `M` | `REQUIRED_PROJECT_SOURCE` | `INCLUDE` | Vitest client contract unit tests | No | Yes |
| 38 | [frontend/src/types.ts](file:///C:/Users/Lenovo/legendquant-ai/frontend/src/types.ts) | `M` | `REQUIRED_PROJECT_SOURCE` | `INCLUDE` | TypeScript DTO parity (`is_active_calendar`, `calendar_mode`, etc.) | No | Yes |

### 2.2 Untracked Files (`59` Baseline + `1` This Report)

#### A. Closed Audit & Remediation Evidence Reports (`17` — `REQUIRED_PROJECT_SOURCE`, `INCLUDE`)

All `17` reports document the closed `AUD-MAJ-01`, `AUD-MAJ-02`, and `AUD-MAJ-03` independent audits explicitly requested in Phase 3 (`0` secrets; contain standard local repo workspace paths such as `C:\Users\Lenovo\legendquant-ai` consistent with already-tracked `README.md` / `LEGENDQUANT_OPEN_SOURCE_RESEARCH_AUDIT.md`).

| # | Relative Path | Status | Category | Action | Reason | Sensitive Info | Necessary to Reproduce |
|---|---|---|---|---|---|---|---|
| 39 | [PHASE_4G2_AUD_MAJ_01_INVESTIGATION.md](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_AUD_MAJ_01_INVESTIGATION.md) | `??` | `REQUIRED_PROJECT_SOURCE` | `INCLUDE` | Root-cause investigation for closed `AUD-MAJ-01` | No | Audit Evidence |
| 40 | [PHASE_4G2_AUD_MAJ_01_REMEDIATION_REPORT.md](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_AUD_MAJ_01_REMEDIATION_REPORT.md) | `??` | `REQUIRED_PROJECT_SOURCE` | `INCLUDE` | `AUD-MAJ-01` Round 1 remediation evidence | No | Audit Evidence |
| 41 | [PHASE_4G2_AUD_MAJ_01_INDEPENDENT_REAUDIT.md](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_AUD_MAJ_01_INDEPENDENT_REAUDIT.md) | `??` | `REQUIRED_PROJECT_SOURCE` | `INCLUDE` | `AUD-MAJ-01` Round 1 independent audit evidence | No | Audit Evidence |
| 42 | [PHASE_4G2_AUD_MAJ_01_REMEDIATION_ROUND_2_REPORT.md](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_AUD_MAJ_01_REMEDIATION_ROUND_2_REPORT.md) | `??` | `REQUIRED_PROJECT_SOURCE` | `INCLUDE` | `AUD-MAJ-01` Round 2 remediation evidence | No | Audit Evidence |
| 43 | [PHASE_4G2_AUD_MAJ_01_ROUND_2_INDEPENDENT_REAUDIT.md](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_AUD_MAJ_01_ROUND_2_INDEPENDENT_REAUDIT.md) | `??` | `REQUIRED_PROJECT_SOURCE` | `INCLUDE` | `AUD-MAJ-01` Round 2 independent re-audit | No | Audit Evidence |
| 44 | [PHASE_4G2_AUD_MAJ_01_REMEDIATION_ROUND_3_REPORT.md](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_AUD_MAJ_01_REMEDIATION_ROUND_3_REPORT.md) | `??` | `REQUIRED_PROJECT_SOURCE` | `INCLUDE` | `AUD-MAJ-01` Round 3 contract hardening report | No | Audit Evidence |
| 45 | [PHASE_4G2_AUD_MAJ_01_ROUND_3_INDEPENDENT_REAUDIT.md](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_AUD_MAJ_01_ROUND_3_INDEPENDENT_REAUDIT.md) | `??` | `REQUIRED_PROJECT_SOURCE` | `INCLUDE` | Final closing PASS report for `AUD-MAJ-01` | No | Audit Evidence |
| 46 | [PHASE_4G2_AUD_MAJ_02_SCOPE_REVIEW.md](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_AUD_MAJ_02_SCOPE_REVIEW.md) | `??` | `REQUIRED_PROJECT_SOURCE` | `INCLUDE` | Approved remediation scope for `AUD-MAJ-02` | No | Audit Evidence |
| 47 | [PHASE_4G2_AUD_MAJ_02_REMEDIATION_REPORT.md](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_AUD_MAJ_02_REMEDIATION_REPORT.md) | `??` | `REQUIRED_PROJECT_SOURCE` | `INCLUDE` | `AUD-MAJ-02` implementation report | No | Audit Evidence |
| 48 | [PHASE_4G2_AUD_MAJ_02_INDEPENDENT_REAUDIT.md](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_AUD_MAJ_02_INDEPENDENT_REAUDIT.md) | `??` | `REQUIRED_PROJECT_SOURCE` | `INCLUDE` | Final closing PASS report for `AUD-MAJ-02` | No | Audit Evidence |
| 49 | [PHASE_4G2_AUD_MAJ_03_SCOPE_REVIEW.md](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_AUD_MAJ_03_SCOPE_REVIEW.md) | `??` | `REQUIRED_PROJECT_SOURCE` | `INCLUDE` | Approved 5-decision design scope for `AUD-MAJ-03` | No | Audit Evidence |
| 50 | [PHASE_4G2_AUD_MAJ_03_REMEDIATION_REPORT.md](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_AUD_MAJ_03_REMEDIATION_REPORT.md) | `??` | `REQUIRED_PROJECT_SOURCE` | `INCLUDE` | `AUD-MAJ-03` initial remediation report | No | Audit Evidence |
| 51 | [PHASE_4G2_AUD_MAJ_03_INDEPENDENT_REAUDIT.md](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_AUD_MAJ_03_INDEPENDENT_REAUDIT.md) | `??` | `REQUIRED_PROJECT_SOURCE` | `INCLUDE` | `AUD-MAJ-03` independent re-audit report | No | Audit Evidence |
| 52 | [PHASE_4G2_AUD_MAJ_03_MINOR_REMEDIATION_REPORT.md](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_AUD_MAJ_03_MINOR_REMEDIATION_REPORT.md) | `??` | `REQUIRED_PROJECT_SOURCE` | `INCLUDE` | `DEF-MAJ03-01` & `DEF-MAJ03-02` remediation report | No | Audit Evidence |
| 53 | [PHASE_4G2_AUD_MAJ_03_FINAL_INDEPENDENT_REAUDIT.md](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_AUD_MAJ_03_FINAL_INDEPENDENT_REAUDIT.md) | `??` | `REQUIRED_PROJECT_SOURCE` | `INCLUDE` | Closing report for `DEF-MAJ03-01`/`02` raising `NEW-MAJ03-01` | No | Audit Evidence |
| 54 | [PHASE_4G2_AUD_MAJ_03_NEW_DEFECT_REMEDIATION_REPORT.md](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_AUD_MAJ_03_NEW_DEFECT_REMEDIATION_REPORT.md) | `??` | `REQUIRED_PROJECT_SOURCE` | `INCLUDE` | `NEW-MAJ03-01` remediation report | No | Audit Evidence |
| 55 | [PHASE_4G2_AUD_MAJ_03_NEW_DEFECT_INDEPENDENT_REAUDIT.md](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_AUD_MAJ_03_NEW_DEFECT_INDEPENDENT_REAUDIT.md) | `??` | `REQUIRED_PROJECT_SOURCE` | `INCLUDE` | Final closing PASS report for `NEW-MAJ03-01` / `AUD-MAJ-03` | No | Audit Evidence |

#### B. Untracked Backend Source, Migrations, Manifests & Core Tests (`24` — `REQUIRED_PROJECT_SOURCE`, `INCLUDE`)

| # | Relative Path | Status | Category | Action | Reason | Sensitive Info | Necessary to Reproduce |
|---|---|---|---|---|---|---|---|
| 56 | [backend/alembic/versions/0007_phase4g2_calendar_registry.py](file:///C:/Users/Lenovo/legendquant-ai/backend/alembic/versions/0007_phase4g2_calendar_registry.py) | `??` | `REQUIRED_PROJECT_SOURCE` | `INCLUDE` | Alembic head migration creating calendar registry schema, triggers, and `v1` seed | No | Yes |
| 57 | [backend/app/api/routers/calendar.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/api/routers/calendar.py) | `??` | `REQUIRED_PROJECT_SOURCE` | `INCLUDE` | Read-only calendar registry & session-resolution FastAPI router | No | Yes |
| 58 | [backend/app/database/calendar_triggers.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/database/calendar_triggers.py) | `??` | `REQUIRED_PROJECT_SOURCE` | `INCLUDE` | SQLite/PostgreSQL immutability triggers preventing silent calendar overwrites | No | Yes |
| 59 | [backend/app/market_data/calendars/__init__.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/market_data/calendars/__init__.py) | `??` | `REQUIRED_PROJECT_SOURCE` | `INCLUDE` | Package marker for official calendar candidate manifests | No | Yes |
| 60 | [backend/app/market_data/calendars/bse_2023_candidate_manifest.json](file:///C:/Users/Lenovo/legendquant-ai/backend/app/market_data/calendars/bse_2023_candidate_manifest.json) | `??` | `REQUIRED_PROJECT_SOURCE` | `INCLUDE` | Provenance-backed BSE 2023 candidate calendar & circular SHA-256 manifest | No | Yes |
| 61 | [backend/app/market_data/calendars/bse_2024_candidate_manifest.json](file:///C:/Users/Lenovo/legendquant-ai/backend/app/market_data/calendars/bse_2024_candidate_manifest.json) | `??` | `REQUIRED_PROJECT_SOURCE` | `INCLUDE` | Provenance-backed BSE 2024 candidate calendar & circular SHA-256 manifest | No | Yes |
| 62 | [backend/app/market_data/calendars/bse_2025_candidate_manifest.json](file:///C:/Users/Lenovo/legendquant-ai/backend/app/market_data/calendars/bse_2025_candidate_manifest.json) | `??` | `REQUIRED_PROJECT_SOURCE` | `INCLUDE` | Provenance-backed BSE 2025 candidate calendar & circular SHA-256 manifest | No | Yes |
| 63 | [backend/app/market_data/calendars/nse_2023_candidate_manifest.json](file:///C:/Users/Lenovo/legendquant-ai/backend/app/market_data/calendars/nse_2023_candidate_manifest.json) | `??` | `REQUIRED_PROJECT_SOURCE` | `INCLUDE` | Provenance-backed NSE 2023 candidate calendar & circular SHA-256 manifest | No | Yes |
| 64 | [backend/app/market_data/calendars/nse_2024_candidate_manifest.json](file:///C:/Users/Lenovo/legendquant-ai/backend/app/market_data/calendars/nse_2024_candidate_manifest.json) | `??` | `REQUIRED_PROJECT_SOURCE` | `INCLUDE` | Provenance-backed NSE 2024 candidate calendar & circular SHA-256 manifest | No | Yes |
| 65 | [backend/app/market_data/calendars/nse_2025_candidate_manifest.json](file:///C:/Users/Lenovo/legendquant-ai/backend/app/market_data/calendars/nse_2025_candidate_manifest.json) | `??` | `REQUIRED_PROJECT_SOURCE` | `INCLUDE` | Provenance-backed NSE 2025 candidate calendar & circular SHA-256 manifest | No | Yes |
| 66 | [backend/app/services/calendar_ingestion.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/services/calendar_ingestion.py) | `??` | `REQUIRED_PROJECT_SOURCE` | `INCLUDE` | Manifest validation, SHA-256 verification, and consolidation service | No | Yes |
| 67 | [backend/app/services/calendar_registry.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/services/calendar_registry.py) | `??` | `REQUIRED_PROJECT_SOURCE` | `INCLUDE` | Versioned registry persistence, cache, pinning & activation gates | No | Yes |
| 68 | [backend/tests/calendar_test_helpers.py](file:///C:/Users/Lenovo/legendquant-ai/backend/tests/calendar_test_helpers.py) | `??` | `REQUIRED_PROJECT_SOURCE` | `INCLUDE` | Shared test-only verified calendar fixture builder | No | Yes |
| 69 | [backend/tests/test_aud_maj03_http_pinning.py](file:///C:/Users/Lenovo/legendquant-ai/backend/tests/test_aud_maj03_http_pinning.py) | `??` | `REQUIRED_PROJECT_SOURCE` | `INCLUDE` | `AUD-MAJ-03` HTTP pinning, `DEF-MAJ03-01/02`, and `NEW-MAJ03-01` regression tests | No | Yes |
| 70 | [backend/tests/test_calendar_api.py](file:///C:/Users/Lenovo/legendquant-ai/backend/tests/test_calendar_api.py) | `??` | `REQUIRED_PROJECT_SOURCE` | `INCLUDE` | Calendar API endpoint & secret-redaction tests (dummy test strings only) | No | Yes |
| 71 | [backend/tests/test_calendar_consumer_integration.py](file:///C:/Users/Lenovo/legendquant-ai/backend/tests/test_calendar_consumer_integration.py) | `??` | `REQUIRED_PROJECT_SOURCE` | `INCLUDE` | Consumer fail-closed integration tests | No | Yes |
| 72 | [backend/tests/test_calendar_domain.py](file:///C:/Users/Lenovo/legendquant-ai/backend/tests/test_calendar_domain.py) | `??` | `REQUIRED_PROJECT_SOURCE` | `INCLUDE` | Core calendar domain contract & `AUD-MAJ-01` contract tests | No | Yes |
| 73 | [backend/tests/test_calendar_ingestion.py](file:///C:/Users/Lenovo/legendquant-ai/backend/tests/test_calendar_ingestion.py) | `??` | `REQUIRED_PROJECT_SOURCE` | `INCLUDE` | Official calendar ingestion validation unit/integration tests | No | Yes |
| 74 | [backend/tests/test_calendar_nse_candidates.py](file:///C:/Users/Lenovo/legendquant-ai/backend/tests/test_calendar_nse_candidates.py) | `??` | `REQUIRED_PROJECT_SOURCE` | `INCLUDE` | NSE 2023–2025 candidate ingestion tests | No | Yes |
| 75 | [backend/tests/test_calendar_nse_step4d_verification.py](file:///C:/Users/Lenovo/legendquant-ai/backend/tests/test_calendar_nse_step4d_verification.py) | `??` | `REQUIRED_PROJECT_SOURCE` | `INCLUDE` | NSE candidate audit verification tests | No | Yes |
| 76 | [backend/tests/test_calendar_nse_step4e_correction.py](file:///C:/Users/Lenovo/legendquant-ai/backend/tests/test_calendar_nse_step4e_correction.py) | `??` | `REQUIRED_PROJECT_SOURCE` | `INCLUDE` | NSE 2023 `v5` site-correction regression tests | No | Yes |
| 77 | [backend/tests/test_calendar_nse_step4fc_corrections.py](file:///C:/Users/Lenovo/legendquant-ai/backend/tests/test_calendar_nse_step4fc_corrections.py) | `??` | `REQUIRED_PROJECT_SOURCE` | `INCLUDE` | Consolidation safety blocker fix tests | No | Yes |
| 78 | [backend/tests/test_calendar_nse_step4g_consolidation.py](file:///C:/Users/Lenovo/legendquant-ai/backend/tests/test_calendar_nse_step4g_consolidation.py) | `??` | `REQUIRED_PROJECT_SOURCE` | `INCLUDE` | Multi-year NSE `v6` consolidation tests | No | Yes |
| 79 | [backend/tests/test_calendar_registry.py](file:///C:/Users/Lenovo/legendquant-ai/backend/tests/test_calendar_registry.py) | `??` | `REQUIRED_PROJECT_SOURCE` | `INCLUDE` | Immutability, persistence, rollback & `AUD-MAJ-01` tests | No | Yes |

#### C. Items Flagged for Human Decision (`18` Baseline + `1` This Report = `19` `REVIEW`)

| # | Relative Path | Status | Category | Action | Reason Requiring Human Review | Sensitive Info | Necessary to Reproduce |
|---|---|---|---|---|---|---|---|
| 80 | [backend/tests/test_calendar_bse_step4ka.py](file:///C:/Users/Lenovo/legendquant-ai/backend/tests/test_calendar_bse_step4ka.py) | `??` | `REQUIRED_PROJECT_SOURCE` | **`REVIEW`** | Tests BSE `v7`–`v10` ingestion cleanly everywhere (`224/224` pass), but [`L175`](file:///C:/Users/Lenovo/legendquant-ai/backend/tests/test_calendar_bse_step4ka.py#L175) references `C:\Users\Lenovo\.gemini\...\bse_notices` (safely guarded by `if raw_dir.is_dir() else None`). **Recommend `INCLUDE`** (optional path env-var cleanup later). | No | Yes (`4` tests) |
| 81 | [PHASE_4G2_STEP_3B_REPORT.md](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_STEP_3B_REPORT.md) | `??` | `REQUIRED_PROJECT_SOURCE` | **`REVIEW`** | Phase 4G-2 Step 3B API report; decide whether to include all interim `STEP_*` logs on transfer branch or move under `docs/`. | No | Docs/Evidence |
| 82 | [PHASE_4G2_STEP_4A_REPORT.md](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_STEP_4A_REPORT.md) | `??` | `REQUIRED_PROJECT_SOURCE` | **`REVIEW`** | Step 4A source research & ingestion foundation report (contains local workspace paths). | No | Docs/Evidence |
| 83 | [PHASE_4G2_STEP_4B_REPORT.md](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_STEP_4B_REPORT.md) | `??` | `REQUIRED_PROJECT_SOURCE` | **`REVIEW`** | Step 4B NSE/BSE circular verification report (references local `appData` artifact dir). | No | Docs/Evidence |
| 84 | [PHASE_4G2_STEP_4C_REPORT.md](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_STEP_4C_REPORT.md) | `??` | `REQUIRED_PROJECT_SOURCE` | **`REVIEW`** | Step 4C NSE 2023–2025 candidate ingestion report (references `.gemini` scratch dir). | No | Docs/Evidence |
| 85 | [PHASE_4G2_STEP_4D_REPORT.md](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_STEP_4D_REPORT.md) | `??` | `REQUIRED_PROJECT_SOURCE` | **`REVIEW`** | Step 4D NSE candidate audit report (references local `appData` scratch dir). | No | Docs/Evidence |
| 86 | [PHASE_4G2_STEP_4E_REPORT.md](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_STEP_4E_REPORT.md) | `??` | `REQUIRED_PROJECT_SOURCE` | **`REVIEW`** | Step 4E NSE 2023 `v5` correction report (contains local workspace paths). | No | Docs/Evidence |
| 87 | [PHASE_4G2_STEP_4F_REPORT.md](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_STEP_4F_REPORT.md) | `??` | `REQUIRED_PROJECT_SOURCE` | **`REVIEW`** | Step 4F ingestion safety audit (contains local workspace paths). | No | Docs/Evidence |
| 88 | [PHASE_4G2_STEP_4F_C_REPORT.md](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_STEP_4F_C_REPORT.md) | `??` | `REQUIRED_PROJECT_SOURCE` | **`REVIEW`** | Step 4F-C ingestion blocker remediation report (contains local workspace paths). | No | Docs/Evidence |
| 89 | [PHASE_4G2_STEP_4F_D_REPORT.md](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_STEP_4F_D_REPORT.md) | `??` | `REQUIRED_PROJECT_SOURCE` | **`REVIEW`** | Step 4F-D independent re-audit report (contains local workspace paths). | No | Docs/Evidence |
| 90 | [PHASE_4G2_STEP_4G_REPORT.md](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_STEP_4G_REPORT.md) | `??` | `REQUIRED_PROJECT_SOURCE` | **`REVIEW`** | Step 4G NSE multi-year consolidation `v6` report (contains local workspace paths). | No | Docs/Evidence |
| 91 | [PHASE_4G2_STEP_4H_REPORT.md](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_STEP_4H_REPORT.md) | `??` | `REQUIRED_PROJECT_SOURCE` | **`REVIEW`** | Step 4H activation-readiness audit (contains local workspace paths). | No | Docs/Evidence |
| 92 | [PHASE_4G2_STEP_4I_REPORT.md](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_STEP_4I_REPORT.md) | `??` | `REQUIRED_PROJECT_SOURCE` | **`REVIEW`** | Step 4I NSE 2026 & BSE 2023–2026 evidence provenance report (references `.gemini` scratch docs). | No | Docs/Evidence |
| 93 | [PHASE_4G2_STEP_4J_REPORT.md](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_STEP_4J_REPORT.md) | `??` | `REQUIRED_PROJECT_SOURCE` | **`REVIEW`** | Step 4J BSE readiness report (contains local workspace paths). | No | Docs/Evidence |
| 94 | [PHASE_4G2_STEP_4J_INDEPENDENT_AUDIT.md](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_STEP_4J_INDEPENDENT_AUDIT.md) | `??` | `REQUIRED_PROJECT_SOURCE` | **`REVIEW`** | Step 4J audit defining `AUD-MAJ-01/02/03` (strong audit evidence — recommend **`INCLUDE`**; notes `.gemini` path). | No | Audit Evidence |
| 95 | [PHASE_4G2_STEP_4K_A_REPORT.md](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_STEP_4K_A_REPORT.md) | `??` | `REQUIRED_PROJECT_SOURCE` | **`REVIEW`** | Step 4K-A BSE & dual-exchange consolidation implementation report (local workspace paths). | No | Docs/Evidence |
| 96 | [PHASE_4G2_STEP_4K_A_INDEPENDENT_AUDIT.md](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_STEP_4K_A_INDEPENDENT_AUDIT.md) | `??` | `REQUIRED_PROJECT_SOURCE` | **`REVIEW`** | Step 4K-A audit (references `.gemini` scratch and quotes separate `/home/z/my-project/...` restriction). | No | Docs/Evidence |
| 97 | [PHASE_4G2_STEP_4K_A_RESTORATION_REAUDIT.md](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_STEP_4K_A_RESTORATION_REAUDIT.md) | `??` | `REQUIRED_PROJECT_SOURCE` | **`REVIEW`** | Step 4K-A restoration re-audit (references `.gemini` scratch and quotes `/home/z/my-project/...`). | No | Docs/Evidence |
| 98 | [ANTIGRAVITY_GITHUB_TRANSFER_INVENTORY_REPORT.md](file:///C:/Users/Lenovo/legendquant-ai/ANTIGRAVITY_GITHUB_TRANSFER_INVENTORY_REPORT.md) | `??` | `REQUIRED_PROJECT_SOURCE` | **`REVIEW`** | Transfer inventory report generated by this task; decide whether to commit onto `integration/antigravity-transfer` or keep local. | No | No |

### 2.3 Ignored Paths (`14,309` — All `EXCLUDE`)

Every ignored path was inspected for relevance without exposing secret values:

| Group / Path Pattern | File Count | Status | Category | Action | Reason & Relevance Check | Sensitive Info | Necessary to Reproduce |
|---|---|---|---|---|---|---|---|
| `.env` | `1` | `!!` | `SENSITIVE_OR_PRIVATE` | `EXCLUDE` | Contains non-empty `API_TOKEN` key; matched by `.gitignore` line 5 (`.env.example` provides safe template) | **Yes** (`API_TOKEN`) | **No** (user-supplied locally) |
| `data/legendquant.db` | `1` | `!!` | `SENSITIVE_OR_PRIVATE` | `EXCLUDE` | Local operational SQLite DB (`1,388,544` bytes); reproducible from Alembic `0001..0007` + manifests | Local operational data | **No** |
| `.run/backups/phase4a_baseline_20261219_002224/legendquant.db` | `1` | `!!` | `SENSITIVE_OR_PRIVATE` | `EXCLUDE` | Historical Phase 4A DB backup snapshot; matched by `.run/` in `.gitignore` | Local backup DB | **No** |
| `.run/backups/phase4a_baseline_20261219_002224/repo_snapshot.zip` | `1` | `!!` | `SENSITIVE_OR_PRIVATE` | `EXCLUDE` | Historical zip snapshot backup inside `.run/backups/` (could bundle ignored files) | Potential archive snapshot | **No** |
| `.run/backups/phase4d_pre_0003.db` | `1` | `!!` | `SENSITIVE_OR_PRIVATE` | `EXCLUDE` | Pre-migration `0003` SQLite DB backup | Local backup DB | **No** |
| `.run/backups/phase4f_pre_0004.db` | `1` | `!!` | `SENSITIVE_OR_PRIVATE` | `EXCLUDE` | Pre-migration `0004` SQLite DB backup | Local backup DB | **No** |
| `.run/backups/phase4g1a_pre_0005.db` | `1` | `!!` | `SENSITIVE_OR_PRIVATE` | `EXCLUDE` | Pre-migration `0005` SQLite DB backup | Local backup DB | **No** |
| `.run/backups/phase4g1b_pre_0006.db` | `1` | `!!` | `SENSITIVE_OR_PRIVATE` | `EXCLUDE` | Pre-migration `0006` SQLite DB backup | Local backup DB | **No** |
| `.run/benchmark_baseline.json` | `1` | `!!` | `GENERATED_OR_REPRODUCIBLE` | `EXCLUDE` | JSON output from `scripts/benchmark_research.py` (`metrics` also documented in `docs/PHASE_4G_1B_REPORT.md`); no secrets | No | **No** (reproducible via script) |
| `.run/benchmark_optimized.json` | `1` | `!!` | `GENERATED_OR_REPRODUCIBLE` | `EXCLUDE` | JSON output from `scripts/benchmark_research.py`; no secrets | No | **No** (reproducible via script) |
| `frontend/tsconfig.tsbuildinfo` | `1` | `!!` | `GENERATED_OR_REPRODUCIBLE` | `EXCLUDE` | Incremental TypeScript build cache (`*.tsbuildinfo` in `.gitignore`) | No | **No** |
| `.venv/**` | `9,334` | `!!` | `GENERATED_OR_REPRODUCIBLE` | `EXCLUDE` | Local Python 3.13 virtual environment (`backend/requirements.txt` & `requirements.lock` reproduce deps) | No | **No** |
| `frontend/node_modules/**` | `4,834` | `!!` | `GENERATED_OR_REPRODUCIBLE` | `EXCLUDE` | Local npm packages (`frontend/package.json` & `package-lock.json` reproduce deps) | No | **No** |
| `**/__pycache__/**` (`backend/`, `scripts/`) | `122` | `!!` | `GENERATED_OR_REPRODUCIBLE` | `EXCLUDE` | Python bytecode `.pyc` caches | No | **No** |
| `.pytest_cache/**` | `5` | `!!` | `GENERATED_OR_REPRODUCIBLE` | `EXCLUDE` | Local pytest cache | No | **No** |
| `frontend/dist/**` | `3` | `!!` | `GENERATED_OR_REPRODUCIBLE` | `EXCLUDE` | Vite production build bundle (`index.html` + `assets/`) generated from `npm run build` | No | **No** |

*(Total `D. IRRELEVANT_OR_UNRELATED` files across the workspace: **`0`**.)*

---

## 3. Exact Proposed `INCLUDE` List (`79` Working-Tree Files)

- **Modified (`38`):** items `#01`–`#38` in Section 2.1 (`backend/app/api/routers/backtests.py`, `market_data.py`, `research.py`; `backend/app/api/schemas.py`; `backend/app/database/session.py`; `backend/app/execution/paper/simulator.py`; `backend/app/main.py`; `backend/app/market_data/__init__.py`, `calendar.py`; `backend/app/models/__init__.py`, `tables.py`; `backend/app/research/engine.py`, `scanner.py`; `backend/app/services/__init__.py`, `accounts.py`, `daily_risk.py`, `exceptions.py`, `executions.py`, `journal.py`, `market_data.py`, `orders.py`, `paper_execution.py`, `paper_workflow.py`, `research.py`, `risk_decisions.py`; `backend/app/strategies/indicators.py`; `backend/tests/test_alembic_migrations.py`, `test_corporate_actions_and_resolution.py`, `test_daily_risk_persistence.py`, `test_market_data_providers.py`, `test_minervini_strategy.py`, `test_oneil_strategy.py`, `test_paper_simulator.py`, `test_research_engine.py`, `test_weinstein_strategy.py`; `frontend/src/api/client.ts`, `frontend/src/test/client.test.ts`, `frontend/src/types.ts`).
- **Untracked Required Source / Migrations / Manifests / Tests (`24`):** items `#56`–`#79` in Section 2.2.B (`0007_phase4g2_calendar_registry.py`, `calendar.py`, `calendar_triggers.py`, `calendars/__init__.py` + `6` JSON manifests, `calendar_ingestion.py`, `calendar_registry.py`, `calendar_test_helpers.py` + `11` untracked `test_*.py` suites).
- **Untracked Closed Audit Evidence (`17`):** items `#39`–`#55` in Section 2.2.A (`PHASE_4G2_AUD_MAJ_01_*` [7], `PHASE_4G2_AUD_MAJ_02_*` [3], `PHASE_4G2_AUD_MAJ_03_*` [7]).

---

## 4. Exact `EXCLUDE` (`14,309` Ignored) & `REVIEW` (`18` + `1`) Summaries

- **EXCLUDE (`14,309` entries — already excluded by `.gitignore`, never `git add`):**
  - Sensitive/DB/Backups (`8` files): `.env`, `data/legendquant.db`, and `6` `.run/backups/**` files (`legendquant.db`, `repo_snapshot.zip`, `phase4d_pre_0003.db`, `phase4f_pre_0004.db`, `phase4g1a_pre_0005.db`, `phase4g1b_pre_0006.db`).
  - Reproducible Benchmark / Build / Dependency / Cache Artifacts (`14,301` files): `.run/benchmark_baseline.json`, `.run/benchmark_optimized.json`, `frontend/tsconfig.tsbuildinfo`, `frontend/dist/**` (`3`), `.venv/**` (`9,334`), `frontend/node_modules/**` (`4,834`), `**/__pycache__/**` (`122`), `.pytest_cache/**` (`5`).
- **REVIEW (`18` baseline files + `1` this report = `19` requiring human approval):**
  1. [`backend/tests/test_calendar_bse_step4ka.py`](file:///C:/Users/Lenovo/legendquant-ai/backend/tests/test_calendar_bse_step4ka.py) — **Recommend `INCLUDE`**: passes cleanly without local raw files via `if raw_dir.is_dir() else None`, but human should approve keeping/refactoring the hardcoded `C:\Users\Lenovo\.gemini\...` literal at line `175`.
  2. **`17` `PHASE_4G2_STEP_*.md` reports** (`STEP_3B` through `STEP_4K_A_RESTORATION_REAUDIT`) — Decide whether to `INCLUDE` on `integration/antigravity-transfer` alongside the closed `AUD-MAJ` reports (`STEP_4J_INDEPENDENT_AUDIT.md` in particular defines `AUD-MAJ-01/02/03`), relocate under `docs/`, or exclude interim step reports referencing local `.gemini` scratch directories and quoting `/home/z/my-project/legendquant-ai`.
  3. [`ANTIGRAVITY_GITHUB_TRANSFER_INVENTORY_REPORT.md`](file:///C:/Users/Lenovo/legendquant-ai/ANTIGRAVITY_GITHUB_TRANSFER_INVENTORY_REPORT.md) (`+1` added in Phase 6) — Decide whether to commit this transfer-prep report onto `integration/antigravity-transfer`.

---

## 5. Secrets & Security Audit

| Check | Scope Checked | Result |
|---|---|---|
| Live `.env` isolation | Root `.env` | Ignored by `.gitignore`; contains non-empty `API_TOKEN` key (never printed/staged/included); `.env.example` (`17` lines) contains only blank placeholders & commented local Postgres example |
| Regex scan for AWS/GitHub/Google/PEM private keys | All `165` tracked + `97` dirty files | **`0` matches** across tracked and dirty files |
| Hardcoded dev/test tokens & credential strings | All `97` dirty files + `165` tracked files | `0` real credentials; `14` dirty test files + `2` tracked test files (`test_api_security.py`, `App.test.tsx`) contain **synthetic test-only strings** (`aud-maj-03-secret-token`, `risk-api-token`, `postgresql://user:supersecret@db.internal:5432/prod` for log-redaction assertions, etc.) |
| Private DB / backup files in `INCLUDE`/`REVIEW` | All `97` dirty + `165` tracked files | **`0` database/backup files** in `INCLUDE`/`REVIEW`; `.run/` (`6` backups) and `data/legendquant.db` remain excluded |
| Oversized files (`>100 KB`) in `INCLUDE`/`REVIEW` | All `97` dirty files | **`0` files > 100 KB** (largest: `calendar_ingestion.py` `85,557` bytes, `calendar.py` `79,227` bytes, `bse_2024_candidate_manifest.json` `75,986` bytes) |

---

## 6. Dataset Checksums & Required Completeness

- **Frozen Synthetic Dataset Integrity:**
  - File: [`data/sample/lqdemo_daily.csv`](file:///C:/Users/Lenovo/legendquant-ai/data/sample/lqdemo_daily.csv) (`2,227` bytes, tracked in `HEAD`)
  - Verified SHA-256: **`F99F2CC0379740A42178CFA56464AD95D6F900AF83D5091A93831BFA63C53F09`** (**Exact Match** with every historical Phase 4G-2 report)
- **Completeness Checklist Against `HEAD` (`1be69cb`) + Proposed `INCLUDE` (`79`) (+ optional `REVIEW`):**
  - Backend Source (`backend/app/**` including `main.py`, `api/`, `core/`, `database/`, `execution/`, `market_data/`, `models/`, `research/`, `risk/`, `services/`, `strategies/`): **Complete**
  - Frontend Source (`frontend/index.html`, `package.json`, `package-lock.json`, `tsconfig.json`, `vite.config.ts`, `src/**`, `e2e/`): **Complete**
  - Automated Tests (`backend/tests/` `33` files passing `224` tests if `test_calendar_bse_step4ka.py` is approved from `REVIEW`; `frontend/src/test/` `2` files passing `16` Vitest tests): **Complete** (subject to approving `test_calendar_bse_step4ka.py`)
  - Database Migrations (`alembic.ini`, `backend/alembic/env.py`, `0001`–`0007`): **Complete**
  - Dependency Manifests & Lockfiles (`backend/requirements.txt`, `backend/requirements.lock`, `frontend/package.json`, `frontend/package-lock.json`): **Present**
  - Safe Configuration Templates (`.env.example`, `pytest.ini`, `docker-compose.yml`, `.gitignore`): **Complete**
  - Essential Scripts (`scripts/benchmark_research.py`): **Present**
  - Closed Audit Evidence (`AUD-MAJ-01`, `AUD-MAJ-02`, `AUD-MAJ-03` reports): **Complete**
  - **Non-blocking Completeness Observations:**
    1. **Standalone Sample Checksum Manifest:** [`data/sample/README.md`](file:///C:/Users/Lenovo/legendquant-ai/data/sample/README.md) describes `lqdemo_daily.csv` cleanly without a dedicated `.sha256` sidecar file; its authoritative SHA-256 (`F99F2CC0379740A42178CFA56464AD95D6F900AF83D5091A93831BFA63C53F09`) is recorded across all `PHASE_4G2_*` audit reports, while the `6` NSE/BSE candidate manifests under `backend/app/market_data/calendars/*.json` embed full official document & manifest SHA-256 checksums.
    2. **Pre-4G2 Static Docs:** `README.md`, `PROJECT_HANDOFF.md`, and `docs/DATABASE_SCHEMA.md` describe baseline Phase 4G-1B state; untouched per no-edit transfer-prep rules.

---

## 7. Trading-Safety Verification (Reusing Verified Closed Audit Evidence)

| Safety Control | Status | Verification Basis |
|---|---|---|
| Live trading & broker routing permanently disabled | **VERIFIED (`False`)** | [`backend/app/execution/live_disabled.py`](file:///C:/Users/Lenovo/legendquant-ai/backend/app/execution/live_disabled.py#L14-L15) (`live_order_routing_enabled() -> False`) + DB `is_paper = 1` constraints |
| `SAMPLE` / `imported` / `real` data isolation | **VERIFIED** | [`AUD-MAJ-02`](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_AUD_MAJ_02_INDEPENDENT_REAUDIT.md), [`AUD-MAJ-03 Final`](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_AUD_MAJ_03_FINAL_INDEPENDENT_REAUDIT.md), & [`NEW-MAJ03-01`](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_AUD_MAJ_03_NEW_DEFECT_INDEPENDENT_REAUDIT.md) — `SAMPLE` never triggers real registry provenance or falls back to real calendars |
| No synthetic fallback on provider failure | **VERIFIED** | [`docs/MARKET_DATA_PROVIDERS.md`](file:///C:/Users/Lenovo/legendquant-ai/docs/MARKET_DATA_PROVIDERS.md) & [`test_market_data_providers.py`](file:///C:/Users/Lenovo/legendquant-ai/backend/tests/test_market_data_providers.py) |
| Fail-closed calendar validation | **VERIFIED** | [`AUD-MAJ-01 Round 3`](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_AUD_MAJ_01_ROUND_3_INDEPENDENT_REAUDIT.md) & [`AUD-MAJ-02`](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_AUD_MAJ_02_INDEPENDENT_REAUDIT.md) — unverified/partial/unknown calendars reject real operations with `422`/`404`; active production DB remains `v1` unverified |
| Latest Closed Test Baseline | **VERIFIED** | Backend: `224 passed, 0 failed, 0 skipped` (`PHASE_4G2_AUD_MAJ_03_NEW_DEFECT_INDEPENDENT_REAUDIT.md`); Frontend: `tsc` `0` errors + `16/16` Vitest (`PHASE_4G2_AUD_MAJ_03_FINAL_INDEPENDENT_REAUDIT.md` & Remediation Report) |

---

## 8. Proposed Transfer Branch Preparation Plan (`integration/antigravity-transfer` — NOT EXECUTED)

> [!IMPORTANT]
> None of the commands below were executed. Wait for explicit authorization and decisions on `REVIEW` items (`test_calendar_bse_step4ka.py`, `PHASE_4G2_STEP_*.md`, and this report) before executing.

```powershell
# 1. Verify live GitHub remote state safely before creating or pushing any branch
git fetch origin --prune
git ls-remote --heads origin integration/antigravity-transfer
git log --oneline origin/master..HEAD

# 2. Switch workspace safely onto new branch at current HEAD (preserves all dirty files & leaves local master untouched at 1be69cb)
git checkout -b integration/antigravity-transfer

# 3. Stage explicitly by file group (NEVER git add . or git add -A)
#    3a. Backend app source, migration 0007, and calendar manifests (50 files)
git add -- `
  backend/alembic/versions/0007_phase4g2_calendar_registry.py `
  backend/app/api/routers/backtests.py `
  backend/app/api/routers/calendar.py `
  backend/app/api/routers/market_data.py `
  backend/app/api/routers/research.py `
  backend/app/api/schemas.py `
  backend/app/database/calendar_triggers.py `
  backend/app/database/session.py `
  backend/app/execution/paper/simulator.py `
  backend/app/main.py `
  backend/app/market_data/__init__.py `
  backend/app/market_data/calendar.py `
  backend/app/market_data/calendars/__init__.py `
  backend/app/market_data/calendars/bse_2023_candidate_manifest.json `
  backend/app/market_data/calendars/bse_2024_candidate_manifest.json `
  backend/app/market_data/calendars/bse_2025_candidate_manifest.json `
  backend/app/market_data/calendars/nse_2023_candidate_manifest.json `
  backend/app/market_data/calendars/nse_2024_candidate_manifest.json `
  backend/app/market_data/calendars/nse_2025_candidate_manifest.json `
  backend/app/models/__init__.py `
  backend/app/models/tables.py `
  backend/app/research/engine.py `
  backend/app/research/scanner.py `
  backend/app/services/__init__.py `
  backend/app/services/accounts.py `
  backend/app/services/calendar_ingestion.py `
  backend/app/services/calendar_registry.py `
  backend/app/services/daily_risk.py `
  backend/app/services/exceptions.py `
  backend/app/services/executions.py `
  backend/app/services/journal.py `
  backend/app/services/market_data.py `
  backend/app/services/orders.py `
  backend/app/services/paper_execution.py `
  backend/app/services/paper_workflow.py `
  backend/app/services/research.py `
  backend/app/services/risk_decisions.py `
  backend/app/strategies/indicators.py `
  frontend/src/api/client.ts `
  frontend/src/types.ts

#    3b. Test suites (21 INCLUDE files + test_calendar_bse_step4ka.py if APPROVED from REVIEW)
git add -- `
  backend/tests/calendar_test_helpers.py `
  backend/tests/test_alembic_migrations.py `
  backend/tests/test_aud_maj03_http_pinning.py `
  backend/tests/test_calendar_api.py `
  backend/tests/test_calendar_consumer_integration.py `
  backend/tests/test_calendar_domain.py `
  backend/tests/test_calendar_ingestion.py `
  backend/tests/test_calendar_nse_candidates.py `
  backend/tests/test_calendar_nse_step4d_verification.py `
  backend/tests/test_calendar_nse_step4e_correction.py `
  backend/tests/test_calendar_nse_step4fc_corrections.py `
  backend/tests/test_calendar_nse_step4g_consolidation.py `
  backend/tests/test_calendar_registry.py `
  backend/tests/test_corporate_actions_and_resolution.py `
  backend/tests/test_daily_risk_persistence.py `
  backend/tests/test_market_data_providers.py `
  backend/tests/test_minervini_strategy.py `
  backend/tests/test_oneil_strategy.py `
  backend/tests/test_paper_simulator.py `
  backend/tests/test_research_engine.py `
  backend/tests/test_weinstein_strategy.py `
  frontend/src/test/client.test.ts
# Optional (if REVIEW item approved): git add -- backend/tests/test_calendar_bse_step4ka.py

#    3c. Closed audit/remediation reports (17 INCLUDE files) + approved STEP_* / inventory MD reports
git add -- `
  PHASE_4G2_AUD_MAJ_01_INDEPENDENT_REAUDIT.md `
  PHASE_4G2_AUD_MAJ_01_INVESTIGATION.md `
  PHASE_4G2_AUD_MAJ_01_REMEDIATION_REPORT.md `
  PHASE_4G2_AUD_MAJ_01_REMEDIATION_ROUND_2_REPORT.md `
  PHASE_4G2_AUD_MAJ_01_REMEDIATION_ROUND_3_REPORT.md `
  PHASE_4G2_AUD_MAJ_01_ROUND_2_INDEPENDENT_REAUDIT.md `
  PHASE_4G2_AUD_MAJ_01_ROUND_3_INDEPENDENT_REAUDIT.md `
  PHASE_4G2_AUD_MAJ_02_INDEPENDENT_REAUDIT.md `
  PHASE_4G2_AUD_MAJ_02_REMEDIATION_REPORT.md `
  PHASE_4G2_AUD_MAJ_02_SCOPE_REVIEW.md `
  PHASE_4G2_AUD_MAJ_03_FINAL_INDEPENDENT_REAUDIT.md `
  PHASE_4G2_AUD_MAJ_03_INDEPENDENT_REAUDIT.md `
  PHASE_4G2_AUD_MAJ_03_MINOR_REMEDIATION_REPORT.md `
  PHASE_4G2_AUD_MAJ_03_NEW_DEFECT_INDEPENDENT_REAUDIT.md `
  PHASE_4G2_AUD_MAJ_03_NEW_DEFECT_REMEDIATION_REPORT.md `
  PHASE_4G2_AUD_MAJ_03_REMEDIATION_REPORT.md `
  PHASE_4G2_AUD_MAJ_03_SCOPE_REVIEW.md
# Optional (if REVIEW items approved): git add -- PHASE_4G2_STEP_*.md ANTIGRAVITY_GITHUB_TRANSFER_INVENTORY_REPORT.md

# 4. Pre-commit staged verification (confirm 0 .env / *.db / .run / .venv / node_modules entries)
git diff --cached --name-only
git diff --cached --stat
git status --short --untracked-files=all

# 5. Commit onto integration/antigravity-transfer & verify master + tags untouched
git commit -m "feat(phase4g-2): versioned NSE/BSE calendar registry and AUD-MAJ-01..03 verified"
git rev-parse master
git log --oneline --decorate -n 3

# 6. Push ONLY the transfer branch (NEVER push master, NEVER --force)
git push -u origin integration/antigravity-transfer
```

---

## 9. Explicit List of Actions NOT Performed

- **NO** `git add`, `git add .`, or `git add -A` (staging area untouched).
- **NO** `git commit`, `git commit --amend`, or `git rebase`.
- **NO** `git checkout`, `git switch`, or branch/tag creation (`master` remains `1be69cb2cfe2f27311a18389514757b1bb90aa92`).
- **NO** `git reset`, `git clean`, `git stash`, or `git cherry-pick`.
- **NO** `git push` or network remote write (`origin` untouched).
- **NO** edits, deletions, renames, or formatting changes to source code, tests, migrations, `.gitignore`, `.env`, `data/legendquant.db`, `.run/`, or `data/sample/lqdemo_daily.csv`.

---

## 10. Unresolved Risks, Open Decisions & Pre-Push Blockers

1. **Offline Live-Remote Check (Pre-Push Gate):** Sandbox lacks network access, so `git ls-remote --heads origin integration/antigravity-transfer` and `git fetch origin --prune` could not be run yet. Local `refs/remotes/origin/master` (`bee3a63`) is `1` commit behind local `master` (`1be69cb`); live `origin` must be checked before pushing `integration/antigravity-transfer` to guarantee no remote branch collision or unexpected upstream commits.
2. **Human Decision Required on `19` `REVIEW` Files:**
   - Whether to approve [`backend/tests/test_calendar_bse_step4ka.py`](file:///C:/Users/Lenovo/legendquant-ai/backend/tests/test_calendar_bse_step4ka.py) (`4` BSE Step 4K-A tests; contains guarded local `C:\Users\Lenovo\.gemini\...` raw-notice dir fallback) — strongly recommended **`INCLUDE`** so all `224` backend tests remain intact.
   - Whether to include the `17` `PHASE_4G2_STEP_*.md` intermediate reports (`STEP_4J_INDEPENDENT_AUDIT.md`, etc., which contain workstation paths and two quote `/home/z/my-project/...`) and [`ANTIGRAVITY_GITHUB_TRANSFER_INVENTORY_REPORT.md`](file:///C:/Users/Lenovo/legendquant-ai/ANTIGRAVITY_GITHUB_TRANSFER_INVENTORY_REPORT.md) on `integration/antigravity-transfer`.
3. **Standalone Dataset Checksum File (Non-Blocking):** `data/sample/lqdemo_daily.csv` lacks a dedicated `.sha256` file in `data/sample/`; its verified hash `F99F2CC0379740A42178CFA56464AD95D6F900AF83D5091A93831BFA63C53F09` is documented in audit reports.
