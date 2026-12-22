# PHASE 4G-2 — AUD-MAJ-03 NEW DEFECT REMEDIATION REPORT (`NEW-MAJ03-01`)

**Project:** LegendQuant AI  
**Repository:** `C:\Users\Lenovo\legendquant-ai`  
**Branch:** `master`  
**Baseline HEAD:** `1be69cb2cfe2f27311a18389514757b1bb90aa92`  
**Source Finding:** `NEW-MAJ03-01` (Minor) in [PHASE_4G2_AUD_MAJ_03_FINAL_INDEPENDENT_REAUDIT.md](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_AUD_MAJ_03_FINAL_INDEPENDENT_REAUDIT.md) (SHA-256 `245AE5533E53EACE1F57A96A6FC51DA9D3E2D8E98E9423E67DEC03B1B4357C44`)  
**Status:** Remediation implemented and locally verified; awaiting independent audit (NOT self-declared closed)

---

## 1. Root Cause of `NEW-MAJ03-01`

In [backend/app/services/research.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/services/research.py), `_resolve_universe_bars` previously computed `has_real = bool(all_candidate_exchs & INDIAN_EQUITY_EXCHANGES)` from all queried or selected candidate `Instrument` rows (`target_insts` plus optional `bench_inst`), eagerly resolved `pinned_real` and `sample_binding` before resolving any candles, and then dropped instruments with zero stored candles (`if not resolved.bars: continue`). Finally, at the end of `_resolve_universe_bars`, it chose:

```python
active_cal = pinned_real or sample_binding
```

Because `ZERONSE@NSE` (`0` stored candles) existed in `target_insts` alongside `LQDEMO@SAMPLE` (either via `include_sample=True` with omitted `instrument_ids` or explicit `[zero_id, sample_id]`), `pinned_real` was populated even though `ZERONSE@NSE` was skipped before evaluation. All three callers—`execute_and_persist_backtest`, `execute_and_persist_walk_forward`, and `execute_and_persist_comparison`—therefore stamped a `SAMPLE`-only evaluation (`symbols=["LQDEMO@SAMPLE"]`) with `calendar_mode="verified_registry"`, a real `calendar_version_seq` and `calendar_version_tag`, `is_active_calendar` derived from that real registry version, and (for non-active candidates) an inactive-candidate warning, or else failed with HTTP `422 calendar_coverage_incomplete` if the real registry version did not cover real NSE/BSE exchanges even though zero real bars existed.

---

## 2. Exact Change in `_resolve_universe_bars`

Modified [`_resolve_universe_bars`](file:///C:/Users/Lenovo/legendquant-ai/backend/app/services/research.py#L76-L271) in [backend/app/services/research.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/services/research.py) as follows:

1. **Preserve Upfront `404` & Pure-`SAMPLE` `400` Guards:**
   - Kept `validate_requested_calendar_version_seq(session, calendar_version_seq)` at [L99-L100](file:///C:/Users/Lenovo/legendquant-ai/backend/app/services/research.py#L99-L100) so an unknown `calendar_version_seq` still fails immediately with HTTP `404 calendar_version_not_found`.
   - Kept explicit synthetic isolation check when `all_candidate_exchs == {"SAMPLE"} and calendar_version_seq is not None` ([L117-L128](file:///C:/Users/Lenovo/legendquant-ai/backend/app/services/research.py#L117-L128)), preserving HTTP `400 synthetic_calendar_isolation_violation`.
2. **Lazy Bar-Evaluated Binding (`_binding_for`) & Provenance Flags:**
   - Replaced pre-loop `pinned_real` / `sample_binding` resolution with lazy helper `_binding_for(exch)` ([L135-L162](file:///C:/Users/Lenovo/legendquant-ai/backend/app/services/research.py#L135-L162)), invoked **only after** candles are resolved and non-empty:
     - Inside the `target_insts` loop: `resolved = resolve_candles_as_bars(...)` runs first; `if not resolved.bars: continue` skips zero-candle instruments before `_binding_for(inst_exch)` is called ([L170-L175](file:///C:/Users/Lenovo/legendquant-ai/backend/app/services/research.py#L170-L175)).
     - Inside the `bench_inst` block: `if not resolved_bench.bars: raise ValueError(...)` raises immediately for empty benchmarks before `_binding_for(b_exch)` is called ([L206-L210](file:///C:/Users/Lenovo/legendquant-ai/backend/app/services/research.py#L206-L210)).
   - `_binding_for` binds `sample_binding` and sets `sample_evaluated = True` only when `SAMPLE` bars are actually validated; it binds `pinned_real` via `resolve_pinned_real_calendar(...)` and sets `real_evaluated = True` only when NSE/BSE bars (either universe constituent or benchmark) are actually validated.
3. **Evaluated Provenance Output Derivation ([L236-L253](file:///C:/Users/Lenovo/legendquant-ai/backend/app/services/research.py#L236-L253)):**
   - When `real_evaluated and pinned_real is not None`: sets `(cal_seq, cal_tag, cal_mode)` from `pinned_real`.
   - Else when `sample_evaluated and sample_binding is not None`: sets `cal_seq = None`, `cal_tag = None`, `cal_mode = sample_binding.calendar_mode` (`"synthetic_sample"`), so `resolve_calendar_active_metadata(...)` returns `is_active_calendar = None` and zero candidate warnings.
   - Else: defaults to `(None, None, CalendarMode.LEGACY_PRE_0007.value)`.

All three callers of `_resolve_universe_bars` reside inside [backend/app/services/research.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/services/research.py) and share this fix identically:
- [`execute_and_persist_backtest`](file:///C:/Users/Lenovo/legendquant-ai/backend/app/services/research.py#L357-L390) (`L381`)
- [`execute_and_persist_walk_forward`](file:///C:/Users/Lenovo/legendquant-ai/backend/app/services/research.py#L453-L486) (`L477`)
- [`execute_and_persist_comparison`](file:///C:/Users/Lenovo/legendquant-ai/backend/app/services/research.py#L547-L578) (`L569`)

---

## 3. Files Changed

| File | Scope | Post-Remediation SHA-256 | Size / Lines |
|---|---|---|---|
| [backend/app/services/research.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/services/research.py) | Production fix (`_resolve_universe_bars`) | `FBEC2207B1CC2B13BD0D3F450F2B13B244B08012D67617F702D67E4942D03BBA` | `26,771` bytes, `676` lines |
| [backend/tests/test_aud_maj03_http_pinning.py](file:///C:/Users/Lenovo/legendquant-ai/backend/tests/test_aud_maj03_http_pinning.py) | Added `NEW-MAJ03-01` regression test (`#L1049-L1402`) | `A65414D693C1F432A184989FE68CA3146F12C79FB49E94C6579072ECD565B88B` | `66,445` bytes, `1,402` lines |
| [PHASE_4G2_AUD_MAJ_03_NEW_DEFECT_REMEDIATION_REPORT.md](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_AUD_MAJ_03_NEW_DEFECT_REMEDIATION_REPORT.md) | Remediation report (this file) | Added in this task | — |

Confirmed **no unrelated files were modified**: zero edits to routers, schemas, models, Alembic migrations, scanner, paper-trading, calendar registry, frontend source files, build artifacts, or existing audit reports.

---

## 4. Before vs. After Behavior

| Scenario | Before Fix | After Fix |
|---|---|---|
| `ZERONSE@NSE` (`0` candles) + `LQDEMO@SAMPLE` (`26` candles) via `/backtest` or `/compare` (`include_sample=True`, omitted IDs or `[zero_id, sample_id]`, unpinned active `v1` or explicit `v2`) | Unpinned active `v1`: failed closed `422 calendar_coverage_incomplete` even though zero NSE bars were evaluated; explicit `v2`: returned `200` with `symbols=["LQDEMO@SAMPLE"]` yet falsely stamped `calendar_mode="verified_registry"`, `calendar_version_seq=2`, `is_active_calendar=False`, and candidate warning. | Both active `v1` and `v2` evaluate `LQDEMO@SAMPLE` (`symbols=["LQDEMO@SAMPLE"]`), return `200` with `calendar_mode="synthetic_sample"`, `calendar_version_seq=None`, `calendar_version_tag=None`, `is_active_calendar=None`, no candidate warning, and persist `ResearchRun` as `synthetic_sample` with `None` sequence/tag. |
| `ZERONSE@NSE` (`0` candles) + `SMPLWF@SAMPLE` (`70` bars) / `LQDEMO@SAMPLE` via `/walk-forward` | Either `422` on active `v1` or falsely stamped `verified_registry` on `v2` when `SAMPLE`-only bars were evaluated. | Returns `200` with `calendar_mode="synthetic_sample"`, `calendar_version_seq=None`, `calendar_version_tag=None`, `is_active_calendar=None`, and persists matching `ResearchRun` metadata (short 26-bar series returns `400` date-sufficiency error rather than spurious `422`). |
| Unknown `calendar_version_seq=999999` with `include_sample=True` | `404 calendar_version_not_found`. | Preserved: `404 calendar_version_not_found`. |
| Pure `SAMPLE` explicit selection (`instrument_ids=[sample_id]`) + `calendar_version_seq=2` | `400 synthetic_calendar_isolation_violation`. | Preserved: `400 synthetic_calendar_isolation_violation`. |
| Zero-candle REAL benchmark (`ZEROBENCH@NSE`) alongside `SAMPLE` + `calendar_version_seq=2` | Raised `ValueError` -> HTTP `400` (`no '1d' candles`). | Preserved: raises `ValueError` -> HTTP `400` without claiming any provenance. |
| Populated REAL benchmark (`NIFTY50@NSE`) alongside `SAMPLE` across `/backtest`, `/compare`, `/walk-forward` | Unpinned `v1` / partial `v3`: `422`; `v2`: `200 verified_registry` (`seq=2`, `is_active=False`, warning). | Preserved identically across all three endpoints. |
| Populated REAL-only (`[RELIANCE@NSE]`) and mixed (`[ZERONSE, RELIANCE, SMPLWF]`) with `v2` | `200 verified_registry`, `seq=2`, `is_active=False`, warning; promotes dynamically to `is_active=True` when `v2` activates. | Preserved identically; when `v2` activates, `real_run_ids` update dynamically to `is_active_calendar=True` while `sample_run_ids` stay `None`. |

---

## 5. New Regression Tests & Exact Test Outputs

Added [`test_aud_maj03_new_maj03_01_zero_candle_real_instrument_provenance`](file:///C:/Users/Lenovo/legendquant-ai/backend/tests/test_aud_maj03_http_pinning.py#L1049-L1402) in [backend/tests/test_aud_maj03_http_pinning.py](file:///C:/Users/Lenovo/legendquant-ai/backend/tests/test_aud_maj03_http_pinning.py), covering:
- **Case A1:** Unknown `calendar_version_seq=999999` (`404`) and pure `[sample_id]` + `cand_v2` (`400 synthetic_calendar_isolation_violation`).
- **Case A2:** `/backtest` and `/compare` with `ZERONSE@NSE` + `LQDEMO@SAMPLE` under `{}` (unpinned active `v1`), `cand_v2`, `[zero_id, sample_id]`, and `[zero_id, sample_id] + cand_v2` -> all `200`, `synthetic_sample`, `seq=None`, `tag=None`, `is_active=None`, no candidate warning, persisted `ResearchRun` verified in DB; plus `/walk-forward` short-series `400` date-sufficiency behavior (no spurious `422`).
- **Case A3:** `/walk-forward` (`n_splits=2`) with 70-bar synthetic `SMPLWF@SAMPLE` + `ZERONSE@NSE` across `{}` / `cand_v2` / `[zero_id, sample_wf_id]` / `[zero_id, sample_wf_id] + cand_v2` -> all `200`, `synthetic_sample`, `seq=None`, `tag=None`, `is_active=None`, no candidate warning, persisted `ResearchRun` verified.
- **Case B:** Zero-candle REAL benchmark `ZEROBENCH@NSE` on all 3 endpoints -> `400` (`no '1d' candles`).
- **Case C:** Populated `NIFTY50@NSE` benchmark alongside `SMPLWF@SAMPLE` -> `422 calendar_coverage_incomplete` for unpinned `v1` and partial `v3`; `200 verified_registry` (`cand_v2`, `is_active=False`, warning) on all 3 endpoints.
- **Case D & History Parity:** `[rel_id]` and `[zero_id, rel_id, sample_wf_id]` retain `verified_registry` across all 3 endpoints; activating `cand_v2` flips `/api/v1/research/runs` `is_active_calendar` to `True` only for real-evaluated runs while keeping `sample_run_ids` at `None`.

---

## 6. Verification Results

All checks below were executed cleanly **after the final code and test edits**:

| Suite / Tool | Exact Command | Result | Warnings / Exit |
|---|---|---|---|
| Focused `AUD-MAJ-03` + Research | `.\.venv\Scripts\python.exe -m pytest backend\tests\test_aud_maj03_http_pinning.py backend\tests\test_research_engine.py -v` | **`14 passed, 0 failed, 0 skipped`** in `29.70s` (7 in `test_aud_maj03_http_pinning.py`, 7 in `test_research_engine.py`) | `1` (`StarletteDeprecationWarning`), exit `0` |
| **Complete Backend Suite** | `.\.venv\Scripts\python.exe -m pytest` | **`224 passed, 0 failed, 0 skipped`** in `157.34s` (`0:02:37`) across all 33 test files | `1` (`StarletteDeprecationWarning`), exit `0` |
| Frontend TypeScript | `Push-Location frontend; .\node_modules\.bin\tsc.cmd --noEmit` | Passed (`0` errors) | `0`, exit `0` |
| Frontend Vitest | `npm.cmd test` (`vitest run` in `frontend/`) | **`2` files, `16 passed, 0 failed, 0 skipped`** in `2.82s` (`App.test.tsx`, `client.test.ts`) | `0`, exit `0` |
| Frontend Production Build | N/A (skipped intentionally) | Not modified — zero `frontend/`, API router, or Pydantic schema files changed during `NEW-MAJ03-01`; `frontend/` last built and verified cleanly at commit state prior to this backend-only service fix. | — |

---

## 7. Safety Confirmation & Protected Checksum Verification

- **Live Trading:** `app.execution.live_disabled.live_order_routing_enabled()` returned **`False`** (`Settings().trading_mode = None`).
- **Database State (`data/legendquant.db`):**
  - Alembic head & current DB revision: `0007_phase4g2_calendar_registry` (no new migrations added).
  - `calendar_registry_state`: `(1, 1, 'alembic_0007_seed', '2026-12-20 07:30:00.000000', 'Initial migration 0007 seed (NSE unverified, BSE partial)')` (active version remains **`v1`**).
  - `calendar_registry_versions`: `v1`–`v10` intact and unmodified.
- **Checksums (`SHA-256`) Confirmed Identical to Baseline:**
  - [data/legendquant.db](file:///C:/Users/Lenovo/legendquant-ai/data/legendquant.db): `84F4C1DB08DF44FC1F03B9BB59EFDCFD344C4814BCE5179C015560739985E432` (`1,388,544` bytes) — **UNCHANGED**
  - [data/sample/lqdemo_daily.csv](file:///C:/Users/Lenovo/legendquant-ai/data/sample/lqdemo_daily.csv): `F99F2CC0379740A42178CFA56464AD95D6F900AF83D5091A93831BFA63C53F09` (`2,227` bytes) — **UNCHANGED**
  - [PHASE_4G2_AUD_MAJ_03_SCOPE_REVIEW.md](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_AUD_MAJ_03_SCOPE_REVIEW.md): `7A1085FE3AF4BF7CC473A31E3F3902F700A9685463748EF24EE5B87A577974F9` — **UNCHANGED**
  - [PHASE_4G2_AUD_MAJ_03_REMEDIATION_REPORT.md](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_AUD_MAJ_03_REMEDIATION_REPORT.md): `67EE92ADD9FAA8D60C5D416C2FE64D648ADD7C47AD33E741530FFF61A65BBA6A` — **UNCHANGED**
  - [PHASE_4G2_AUD_MAJ_03_INDEPENDENT_REAUDIT.md](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_AUD_MAJ_03_INDEPENDENT_REAUDIT.md): `861EE0CC94811BB0F0C13AD32B73EE10FBFCF660923FA77F065B17BBC2C76709` — **UNCHANGED**
  - [PHASE_4G2_AUD_MAJ_03_MINOR_REMEDIATION_REPORT.md](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_AUD_MAJ_03_MINOR_REMEDIATION_REPORT.md): `9CFB73F5A4777987D2E68D989B0727DA543019DA4AB457C6DAA7E96E5D450096` — **UNCHANGED**
  - [PHASE_4G2_AUD_MAJ_03_FINAL_INDEPENDENT_REAUDIT.md](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_AUD_MAJ_03_FINAL_INDEPENDENT_REAUDIT.md): `245AE5533E53EACE1F57A96A6FC51DA9D3E2D8E98E9423E67DEC03B1B4357C44` — **UNCHANGED**

---

## 8. Git HEAD & Working-Tree Status (Before vs. After)

- **Branch:** `master` (unchanged)
- **HEAD:** `1be69cb2cfe2f27311a18389514757b1bb90aa92` (unchanged; zero commits, tags, pushes, resets, or stashes performed)
- **Before Remediation:** `TOTAL=95`, `MOD=38`, `UNT=57` (`backend/app/services/research.py` pre-remediation SHA-256 `CE2DE7089DF07F0DE3F1CC529EEE67651FB0F041707E60A29DC3EC63B43883D2`, `backend/tests/test_aud_maj03_http_pinning.py` pre-remediation SHA-256 `0DB74BC620C118A162BD060D80759D167FBDFA01658FC635442F647736D7FF73`)
- **After Remediation:** `MOD=38` (unchanged), `UNT=58` (`+1` solely from adding [PHASE_4G2_AUD_MAJ_03_NEW_DEFECT_REMEDIATION_REPORT.md](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_AUD_MAJ_03_NEW_DEFECT_REMEDIATION_REPORT.md))

---

## 9. Remaining Limitations & Audit Disposition

1. **`start_date` / `end_date` Sub-Window Filtering Scope:** `_resolve_universe_bars` loads, validates, and derives calendar provenance over the stored `timeframe` series of all non-empty symbols entering `bars_by_symbol` (and optional `bench_bars`), before `run_research_backtest` / `compare_strategies` applies post-resolution `[start_date, end_date]` simulation slicing inside [backend/app/research/engine.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/research/engine.py#L593-L600). If a populated NSE/BSE instrument has stored candles outside `[start_date, end_date]` while zero real trades occur inside the slice, its calendar validation and provenance still reflect all calendar-checked series passed into simulation.
2. **Audit Closure:** Per protocol, `NEW-MAJ03-01` is submitted for independent verification and is **not** marked closed by this remediation report.
