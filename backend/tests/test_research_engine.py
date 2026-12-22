"""Phase 4F unit, integration, causal anti-lookahead, walk-forward, and API tests."""

from dataclasses import replace
from datetime import date, datetime, timedelta
from decimal import Decimal
import math
from pathlib import Path

from fastapi.testclient import TestClient
import pytest

from app.core.config import Settings
from app.database.session import make_engine, session_scope
from app.main import create_app
from app.market_data.bars import Bar
from app.market_data.calendar import KNOWN_NSE_BSE_HOLIDAYS, MARKET_TZ
from app.research import (
    MultiStockScanFilters,
    RESEARCH_CATEGORIES,
    compare_strategies,
    get_research_strategy,
    list_research_strategy_metadata,
    run_research_backtest,
    run_walk_forward_validation,
    scan_market_universe,
)
from app.services import get_or_create_instrument, ingest_bars
from app.strategies.indicators import atr_decimal, bollinger_zscore, relative_volume, rsi_wilder
from calendar_test_helpers import seed_test_verified_calendar


def _make_equity_series(
    *,
    symbol: str = "RELIANCE",
    exchange: str = "NSE",
    source: str = "historical_csv",
    start_day: date = date(2024, 1, 1),
    trading_days: int = 380,
    start_price: Decimal = Decimal("1000.00"),
    mode: str = "uptrend_waves",
) -> list[Bar]:
    """Generate deterministic NSE daily bars covering uptrends, pullbacks, and regimes."""
    bars: list[Bar] = []
    cur = start_day
    while len(bars) < trading_days:
        if cur.weekday() < 5 and cur not in KNOWN_NSE_BSE_HOLIDAYS:
            idx = len(bars)
            if mode == "uptrend_waves":
                # Rising trend with periodic 8-bar pullbacks to trigger clean entries & exits
                cycle = math.sin(idx / 7.5) * 35.0
                base = float(start_price) + idx * 1.45 + cycle
                open_f = base
                close_f = base + (6.0 if (idx % 12 != 0) else -10.0)
                if idx == trading_days - 1:
                    close_f = base + 95.0  # decisive breakout above 20d pivot on final bar
            elif mode == "pullback_latest":
                base = float(start_price) + idx * 1.30
                if idx >= trading_days - 12:
                    base -= (idx - (trading_days - 13)) * 18.0
                open_f = base + 2.0
                close_f = base
            elif mode == "regime_mix":
                # Bull -> Bear mid-phase -> Strong bull recovery across ~400 days
                if idx < 160:
                    base = float(start_price) + idx * 1.4
                elif idx < 250:
                    base = float(start_price) + 160 * 1.4 - (idx - 160) * 1.6
                else:
                    base = float(start_price) + 160 * 1.4 - 90 * 1.6 + (idx - 250) * 2.2
                open_f = base + math.sin(idx / 5.0) * 8.0
                close_f = open_f + math.cos(idx / 4.0) * 6.0
            else:
                base = float(start_price) + idx * 0.45
                open_f = base
                close_f = base + 1.5

            open_p = Decimal(f"{max(50.0, open_f):.4f}")
            close_p = Decimal(f"{max(50.0, close_f):.4f}")
            high_p = max(open_p, close_p) + Decimal("8.0000")
            low_p = min(open_p, close_p) - Decimal("6.0000")
            vol = 200_000 + idx * 300 + (350_000 if idx == trading_days - 1 else 0)
            bars.append(
                Bar(
                    symbol=symbol,
                    exchange=exchange,
                    timeframe="1d",
                    bar_time=datetime(cur.year, cur.month, cur.day, 9, 15, tzinfo=MARKET_TZ).isoformat(),
                    open=open_p,
                    high=high_p,
                    low=low_p,
                    close=close_p,
                    volume=vol,
                    source=source,
                    quality_status="ok",
                )
            )
        cur += timedelta(days=1)
    return bars


# ---------------------------------------------------------------------------
# 1. Causal Indicators & 7-Category Strategy Library Tests
# ---------------------------------------------------------------------------


def test_new_decimal_indicators_reject_floats_and_sparse_inputs() -> None:
    assert rsi_wilder([Decimal("10"), Decimal("11")], period=14) is None
    assert bollinger_zscore([Decimal("10")] * 5, period=20) is None
    assert atr_decimal([], period=14) is None
    assert relative_volume([], period=20) is None

    # Constant upward steps -> RSI should hit 100.00 cleanly
    up_closes = [Decimal(100 + i) for i in range(20)]
    assert rsi_wilder(up_closes, period=14) == Decimal("100.00")

    with pytest.raises(TypeError, match="binary float"):
        rsi_wilder([100.0] * 20, period=14)  # type: ignore[list-item]

    bars = _make_equity_series(trading_days=30)
    atr_val = atr_decimal(bars, period=14)
    z_val = bollinger_zscore([b.close for b in bars], period=20)
    rvol = relative_volume(bars, period=20)
    assert atr_val is not None and atr_val > Decimal("0")
    assert z_val is not None
    assert rvol is not None and rvol > Decimal("1")


def test_research_strategy_library_covers_all_seven_categories_safely() -> None:
    metas = list_research_strategy_metadata()
    categories = {m.research_category for m in metas}
    assert set(RESEARCH_CATEGORIES) == categories
    for m in metas:
        assert m.live_trading_enabled is False
        assert m.entry_conditions_summary
        assert m.exit_conditions_summary
        assert m.risk_rules_summary
        assert len(m.required_indicators) >= 2
        assert len(m.known_limitations) >= 1

    # Verify unknown strategies fail closed
    with pytest.raises(ValueError, match="Unknown"):
        get_research_strategy("nonexistent_rule")


# ---------------------------------------------------------------------------
# 2. Multi-Stock Scanner Filters, Transparent Ranking, & No Fabrication
# ---------------------------------------------------------------------------


def test_multi_stock_scanner_filters_ranking_and_missing_market_cap_honesty(tmp_path: Path) -> None:
    db_url = f"sqlite:///{(tmp_path / 'scanner4f.db').as_posix()}"
    engine = make_engine(db_url)
    from app.database.session import create_schema
    from app.database.session import make_session_factory

    create_schema(engine)
    seed_test_verified_calendar(engine, years=(2024, 2025, 2026))
    factory = make_session_factory(engine)

    rel_bars = _make_equity_series(symbol="RELIANCE", exchange="NSE", trading_days=265, start_price=Decimal("2400"), mode="uptrend_waves")
    tcs_bars = _make_equity_series(symbol="TCS", exchange="NSE", trading_days=265, start_price=Decimal("3600"), mode="pullback_latest")
    bse_short = _make_equity_series(symbol="SMALLBSE", exchange="BSE", trading_days=25, start_price=Decimal("180"))
    nifty = _make_equity_series(symbol="NIFTY50", exchange="NSE", trading_days=265, start_price=Decimal("20000"), mode="flat")

    with session_scope(factory) as session:
        rel = get_or_create_instrument(
            session,
            symbol="RELIANCE",
            exchange="NSE",
            is_sample=False,
            provenance="historical_import",
            sector="Energy",
            market_cap=Decimal("18500000000000.00"),
        )
        tcs = get_or_create_instrument(
            session,
            symbol="TCS",
            exchange="NSE",
            is_sample=False,
            provenance="historical_import",
            sector="IT",
            # Intentionally omit market_cap to verify missing value honesty
        )
        bse = get_or_create_instrument(
            session,
            symbol="SMALLBSE",
            exchange="BSE",
            is_sample=False,
            provenance="historical_import",
            sector="Industrial",
            market_cap=Decimal("5000000000.00"),
        )
        idx_inst = get_or_create_instrument(
            session,
            symbol="NIFTY50",
            exchange="NSE",
            is_sample=False,
            provenance="historical_import",
        )
        sample_inst = get_or_create_instrument(
            session,
            symbol="LQDEMO",
            exchange="SAMPLE",
            is_sample=True,
            provenance="synthetic_sample",
        )

        ingest_bars(session, rel_bars, instrument=rel, holidays=KNOWN_NSE_BSE_HOLIDAYS, provenance="historical_import")
        ingest_bars(session, tcs_bars, instrument=tcs, holidays=KNOWN_NSE_BSE_HOLIDAYS, provenance="historical_import")
        ingest_bars(session, bse_short, instrument=bse, holidays=KNOWN_NSE_BSE_HOLIDAYS, provenance="historical_import")
        ingest_bars(session, nifty, instrument=idx_inst, holidays=KNOWN_NSE_BSE_HOLIDAYS, provenance="historical_import")
        ingest_bars(
            session,
            _make_equity_series(symbol="LQDEMO", exchange="SAMPLE", source="sample_file", trading_days=26),
            instrument=sample_inst,
            provenance="synthetic_sample",
            check_missing_sessions=False,
        )

        # Default scan excludes synthetic sample and ranks RELIANCE above shorter/pullback stocks
        summary = scan_market_universe(
            session,
            filters=MultiStockScanFilters(exchanges=("NSE", "BSE")),
            benchmark_instrument_id=idx_inst.id,
        )
        symbols = [r.symbol for r in summary.results]
        assert "LQDEMO" not in symbols
        assert {"RELIANCE", "TCS", "SMALLBSE"}.issubset(symbols)

        by_sym = {r.symbol: r for r in summary.results}
        assert by_sym["SMALLBSE"].sma_200 is None  # Insufficient 25 bars never fabricated!
        assert by_sym["SMALLBSE"].universe_rs_rank is None
        assert by_sym["RELIANCE"].breakout_detected is True
        assert by_sym["RELIANCE"].score >= by_sym["SMALLBSE"].score
        assert len(by_sym["RELIANCE"].score_reasons) == 6
        assert by_sym["TCS"].market_cap is None

        # Filtering by min_market_cap excludes missing market_cap honestly without inventing numbers
        mcap_filtered = scan_market_universe(
            session,
            filters=MultiStockScanFilters(min_market_cap=Decimal("100000000000.00")),
        )
        assert [r.symbol for r in mcap_filtered.results] == ["RELIANCE"]
        assert mcap_filtered.excluded_missing_market_cap >= 1

        # Filtering breakout only matches RELIANCE cleanly
        bo_filtered = scan_market_universe(
            session,
            filters=MultiStockScanFilters(setup_type="breakout"),
        )
        assert all(r.breakout_detected for r in bo_filtered.results)
        assert "RELIANCE" in [r.symbol for r in bo_filtered.results]

    engine.dispose()


# ---------------------------------------------------------------------------
# 3. Backtester Costs, Analytics Sufficiency, Look-Ahead & Walk-Forward Leakage
# ---------------------------------------------------------------------------


def test_backtest_costs_analytics_sufficiency_and_anti_lookahead() -> None:
    bars_a = _make_equity_series(symbol="ALPHA", exchange="NSE", trading_days=340, start_price=Decimal("1000"), mode="uptrend_waves")
    bars_b = _make_equity_series(symbol="BETA", exchange="NSE", trading_days=340, start_price=Decimal("1500"), mode="regime_mix")
    bench = _make_equity_series(symbol="NIFTY50", exchange="NSE", trading_days=340, start_price=Decimal("20000"), mode="regime_mix")

    res_zero_cost = run_research_backtest(
        strategy_code="quant_momentum",
        bars_by_symbol={"ALPHA@NSE": bars_a, "BETA@NSE": bars_b},
        benchmark_bars=bench,
        fee_bps=Decimal("0"),
        slippage_bps=Decimal("0"),
    )
    res_with_cost = run_research_backtest(
        strategy_code="quant_momentum",
        bars_by_symbol={"ALPHA@NSE": bars_a, "BETA@NSE": bars_b},
        benchmark_bars=bench,
        fee_bps=Decimal("15"),
        slippage_bps=Decimal("10"),
    )
    assert res_with_cost.metrics.total_fees > Decimal("0")
    assert res_with_cost.metrics.total_slippage > Decimal("0")
    assert res_with_cost.ending_equity <= res_zero_cost.ending_equity
    assert res_with_cost.metrics.benchmark_total_return_pct is not None
    assert len(res_with_cost.regime_breakdown) >= 2

    # Short window (< 30 bars / < 90 calendar days) MUST suppress CAGR & Sharpe cleanly
    short_res = run_research_backtest(
        strategy_code="sample_sma_volume",
        bars_by_symbol={"ALPHA@NSE": bars_a[:25]},
    )
    assert short_res.metrics.cagr_pct is None
    assert short_res.metrics.sharpe_ratio is None
    assert short_res.metrics.sortino_ratio is None
    assert short_res.metrics.sample_sufficiency == "INSUFFICIENT_HISTORY"

    # Anti-lookahead test: radically mutate bars strictly after cutoff day `t`
    cutoff_idx = 220
    cutoff_date = datetime.fromisoformat(bars_a[cutoff_idx].bar_time).date()
    mutated_a = [
        b if idx <= cutoff_idx else replace(b, open=b.open * Decimal("3"), high=b.high * Decimal("3"), low=b.low * Decimal("3"), close=b.close * Decimal("3"))
        for idx, b in enumerate(bars_a)
    ]
    base_prefix = run_research_backtest(
        strategy_code="quant_momentum",
        bars_by_symbol={"ALPHA@NSE": bars_a},
        benchmark_bars=bench,
        end_date=cutoff_date,
    )
    mutated_prefix = run_research_backtest(
        strategy_code="quant_momentum",
        bars_by_symbol={"ALPHA@NSE": mutated_a},
        benchmark_bars=bench,
        end_date=cutoff_date,
    )
    assert base_prefix.equity_curve == mutated_prefix.equity_curve
    assert base_prefix.trades == mutated_prefix.trades


def test_walk_forward_prevents_test_data_leakage_and_compares_strategies() -> None:
    bars_a = _make_equity_series(symbol="MOM1", exchange="NSE", trading_days=420, start_price=Decimal("800"), mode="regime_mix")
    bench = _make_equity_series(symbol="NIFTY50", exchange="NSE", trading_days=420, start_price=Decimal("19000"), mode="regime_mix")

    candidates = [
        {"max_stop_fraction": Decimal("0.05"), "min_roc_short": Decimal("0.02")},
        {"max_stop_fraction": Decimal("0.09"), "min_roc_short": Decimal("0.06")},
    ]
    wf_base = run_walk_forward_validation(
        strategy_code="quant_momentum",
        bars_by_symbol={"MOM1@NSE": bars_a},
        benchmark_bars=bench,
        n_splits=3,
        train_ratio=Decimal("0.65"),
        embargo_bars=2,
        param_candidates=candidates,
    )
    assert len(wf_base.folds) == 3

    # Mutate ONLY the final fold's unseen out-of-sample test period -> Fold 1 & Fold 2 + Fold 3's TRAIN choice MUST NOT CHANGE!
    fold3_test_start = date.fromisoformat(wf_base.folds[-1].test_start)
    mutated_oos = [
        b if datetime.fromisoformat(b.bar_time).date() < fold3_test_start else replace(b, close=b.close * Decimal("4"), high=b.high * Decimal("4"))
        for b in bars_a
    ]
    wf_mutated = run_walk_forward_validation(
        strategy_code="quant_momentum",
        bars_by_symbol={"MOM1@NSE": mutated_oos},
        benchmark_bars=bench,
        n_splits=3,
        train_ratio=Decimal("0.65"),
        embargo_bars=2,
        param_candidates=candidates,
    )
    assert wf_base.folds[0] == wf_mutated.folds[0]
    assert wf_base.folds[1] == wf_mutated.folds[1]
    assert wf_base.folds[2].chosen_params == wf_mutated.folds[2].chosen_params
    assert wf_base.folds[2].is_total_return_pct == wf_mutated.folds[2].is_total_return_pct

    # Compare multiple strategies side-by-side cleanly
    comp = compare_strategies(
        strategy_codes=["quant_momentum", "quant_mean_reversion", "minervini"],
        bars_by_symbol={"MOM1@NSE": bars_a},
        benchmark_bars=bench,
        benchmark_symbol="NIFTY50@NSE",
    )
    assert {i.strategy_code for i in comp.items} == {"quant_momentum", "quant_mean_reversion", "minervini"}


# ---------------------------------------------------------------------------
# 4. Persisted API Workflow & Live-Disabled Verification
# ---------------------------------------------------------------------------


def test_phase4f_research_api_endpoints_and_history_persistence(tmp_path: Path) -> None:
    db_url = f"sqlite:///{(tmp_path / 'api_research4f.db').as_posix()}"
    settings = Settings(database_url=db_url, api_token="p4f-secret-tok")
    engine = make_engine(db_url)
    app = create_app(settings=settings, engine=engine)
    seed_test_verified_calendar(engine, years=(2024, 2025, 2026))
    client = TestClient(app)
    headers = {"Authorization": "Bearer p4f-secret-tok"}

    try:
        # Unauthenticated must fail closed
        assert client.get("/api/v1/research/strategies").status_code == 401

        # Seed two NSE historical equities + NSE benchmark into DB
        bars_rel = _make_equity_series(symbol="RELIANCE", exchange="NSE", trading_days=270, mode="uptrend_waves")
        bars_bench = _make_equity_series(symbol="NIFTY50", exchange="NSE", trading_days=270, start_price=Decimal("20000"), mode="flat")

        with app.state.session_factory() as s:
            rel = get_or_create_instrument(
                s,
                symbol="RELIANCE",
                exchange="NSE",
                is_sample=False,
                provenance="historical_import",
                sector="Energy",
                market_cap=Decimal("18500000000000.00"),
            )
            b_inst = get_or_create_instrument(
                s,
                symbol="NIFTY50",
                exchange="NSE",
                is_sample=False,
                provenance="historical_import",
            )
            ingest_bars(s, bars_rel, instrument=rel, holidays=KNOWN_NSE_BSE_HOLIDAYS, provenance="historical_import")
            ingest_bars(s, bars_bench, instrument=b_inst, holidays=KNOWN_NSE_BSE_HOLIDAYS, provenance="historical_import")
            s.commit()
            rel_id, bench_id = rel.id, b_inst.id

        # 1. Scanner API
        scan_resp = client.post(
            "/api/v1/research/scanner",
            json={"exchanges": ["NSE"], "benchmark_instrument_id": bench_id, "save_history": True},
            headers=headers,
        )
        assert scan_resp.status_code == 200
        assert scan_resp.json()["run_id"] is not None
        assert scan_resp.json()["results"][0]["symbol"] == "RELIANCE"

        # 2. Backtest API + Strategy Library real performance attachment
        bt_resp = client.post(
            "/api/v1/research/backtest",
            json={
                "strategy_code": "quant_momentum",
                "instrument_ids": [rel_id],
                "benchmark_instrument_id": bench_id,
                "fee_bps": "5",
                "slippage_bps": "5",
            },
            headers=headers,
        )
        assert bt_resp.status_code == 200
        bt_json = bt_resp.json()
        assert bt_json["run_id"]
        assert len(bt_json["equity_curve"]) == 270

        # Strategy Library now attaches real latest_run_id (zero fabrication for unrun strategies!)
        cat_resp = client.get("/api/v1/research/strategies", headers=headers)
        assert cat_resp.status_code == 200
        by_code = {item["code"]: item for item in cat_resp.json()}
        assert len(by_code) == 7
        assert by_code["quant_momentum"]["latest_run_id"] == bt_json["run_id"]
        assert by_code["quant_mean_reversion"]["latest_run_id"] is None

        # 3. Walk-Forward & Compare APIs
        wf_resp = client.post(
            "/api/v1/research/walk-forward",
            json={
                "strategy_code": "quant_momentum",
                "instrument_ids": [rel_id],
                "benchmark_instrument_id": bench_id,
                "n_splits": 2,
            },
            headers=headers,
        )
        assert wf_resp.status_code == 200
        assert len(wf_resp.json()["folds"]) == 2

        cmp_resp = client.post(
            "/api/v1/research/compare",
            json={
                "strategy_codes": ["quant_momentum", "minervini"],
                "instrument_ids": [rel_id],
                "benchmark_instrument_id": bench_id,
            },
            headers=headers,
        )
        assert cmp_resp.status_code == 200
        assert len(cmp_resp.json()["items"]) == 2

        # 4. Research History persists all 4 run types across requests
        runs_resp = client.get("/api/v1/research/runs", headers=headers)
        assert runs_resp.status_code == 200
        assert {r["run_type"] for r in runs_resp.json()} == {"scanner", "backtest", "walk_forward", "comparison"}
        detail_resp = client.get(f"/api/v1/research/runs/{bt_json['run_id']}", headers=headers)
        assert detail_resp.status_code == 200
        assert "equity_curve" in detail_resp.json()["summary_json"]

        # 5. Live trading safety invariant remains strictly false
        from app.execution.live_disabled import live_order_routing_enabled
        assert live_order_routing_enabled() is False
    finally:
        engine.dispose()


def test_backtest_skips_corrupt_ohlc_series_without_mutating_orders() -> None:
    """Corrupt symbols are skipped gracefully while valid symbols still simulate read-only."""
    valid = _make_equity_series(symbol="VALID", trading_days=140, mode="uptrend_waves")
    corrupt_bars = list(_make_equity_series(symbol="CORRUPT", trading_days=140, mode="uptrend_waves"))
    corrupt_bars[45] = replace(
        corrupt_bars[45],
        high=Decimal("1.0000"),
        low=Decimal("500.0000"),
    )

    res = run_research_backtest(
        strategy_code="quant_momentum",
        bars_by_symbol={"VALID@NSE": valid, "CORRUPT@NSE": corrupt_bars},
        provenance_by_symbol={"VALID@NSE": "historical_import", "CORRUPT@NSE": "historical_import"},
        initial_cash=Decimal("1000000.00"),
    )
    assert res.symbols == ["VALID@NSE"]
    assert len(res.skipped_symbols) == 1
    assert "CORRUPT@NSE" in res.skipped_symbols[0]
    assert len(res.equity_curve) == 140
    assert "live" not in res.strategy_category.lower()
