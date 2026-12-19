# Quantitative Strategy Framework

Module: `backend/app/strategies/framework.py`
Registry: `backend/app/strategies/registry.py`

## Overview

Every trading and research strategy in LegendQuant AI implements `BaseStrategy` and produces deterministic `StrategySignalResult` objects backed by `Decimal` arithmetic (`backend/app/core/money.py`).

Supported signal outputs (`SignalAction`):
- `BUY`: All required entry rules and valid stop-loss constraints pass.
- `SELL`: An open long position violates its protective stop or exit trigger.
- `HOLD`: An open long position remains valid with no exit trigger firing.
- `NO_SIGNAL`: Entry criteria failed, required data is unavailable (`UNAVAILABLE_DATA`), historical length is insufficient, duplicate signal identity was detected, or input validation failed.

## Causal Anti-Lookahead Guarantees

1. `StrategyEvaluationInput(bars=..., eval_index=i)` slices `bars[:i + 1]` inside `BaseStrategy.validate_inputs` before subclasses inspect any data. Future bars `bars[i + 1:]` cannot be read during `compute_indicators`, `evaluate_entry`, `evaluate_exit`, or `compute_stop_loss`.
2. Benchmark series passed via `benchmark_bars` are filtered strictly to `bar.bar_time <= current_bar.bar_time` in UTC before any relative-strength calculation runs.
3. Duplicate protection builds canonical `make_signal_id(strategy_code, symbol, exchange, timeframe, bar_time)` identities and blocks repeated signals within `seen_signal_ids` as well as in SQLAlchemy (`Signal` unique constraint).
4. Missing prices, `NaN`, `Infinity`, binary `float`/`bool` types, duplicate timestamps, non-chronological bars, or mixed symbols/exchanges/timeframes cause immediate fail-closed `NO_SIGNAL` responses with explicit `RuleCheck(category="data_validation")` entries.

## Integration with Risk Engine and Execution

- Strategies never submit orders directly and never calculate position share counts bypassing account equity/drawdown/daily-loss limits.
- A `BUY` signal populates `PositionSizingInputs` (`suggested_entry_price`, `stop_loss_price`, `stop_fraction`, `risk_per_share`).
- Entry orders pass through `backend/app/risk/engine.py` (`approve_long_entry`) and persist exclusively on paper accounts (`is_paper = 1`, `live_order_routing_enabled() == False`).

## Implemented vs Placeholder Classification

- `sample_sma_volume`: `experimental` (internal fixture rule)
- `minervini`: `IMPLEMENTED` (`research_implemented` — SEPA Trend Template)
- `oneil`: `IMPLEMENTED` (`research_implemented` — CAN SLIM Growth Leader)
- `weinstein`: `IMPLEMENTED` (`research_implemented` — 4-Stage Analysis + Mansfield RS)
- Remaining 16 modules in `backend/app/strategies/legends/__init__.py`: `NOT_IMPLEMENTED` (raise `NotImplementedError`)
