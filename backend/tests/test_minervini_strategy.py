"""Comprehensive tests for Mark Minervini Trend Template strategy & API integration."""

from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

from fastapi.testclient import TestClient
import pytest

from app.core.config import Settings
from app.database.session import make_engine
from app.main import create_app
from app.market_data.bars import Bar
from app.strategies.framework import SignalAction, StrategyEvaluationInput
from app.strategies.legends import LEGEND_STATUS, run_legend
from app.strategies.legends.minervini import (
    MinerviniParameters,
    MinerviniTrendTemplateStrategy,
)
from calendar_test_helpers import as_sample_weekday_bars


def _stage2_series(
    n: int = 270,
    *,
    symbol: str = "LEADER",
    exchange: str = "NSE",
    source: str = "historical_import",
    start_price: Decimal = Decimal("100.00"),
    step: Decimal = Decimal("0.50"),
    volume: int = 50_000,
) -> list[Bar]:
    """Build deterministic Stage 2 uptrend series satisfying SMA(50) > SMA(150) > SMA(200)."""
    start = datetime(2024, 1, 1, 9, 15, tzinfo=timezone(timedelta(hours=5, minutes=30)))
    bars: list[Bar] = []
    for idx in range(n):
        c = start_price + Decimal(idx) * step
        bars.append(
            Bar(
                symbol=symbol,
                exchange=exchange,
                timeframe="1d",
                bar_time=(start + timedelta(days=idx)).isoformat(),
                open=c - Decimal("0.50"),
                high=c + Decimal("2.00"),
                low=c - Decimal("2.00"),
                close=c,
                volume=volume,
                source=source,
                quality_status="ok",
            )
        )
    return bars


def _flat_benchmark_series(n: int = 270, *, step: Decimal = Decimal("0.05")) -> list[Bar]:
    return _stage2_series(
        n,
        symbol="NIFTY50",
        exchange="NSE",
        start_price=Decimal("20000.00"),
        step=step,
        volume=1_000_000,
    )


def test_minervini_trend_template_passes_with_universe_rs_and_computes_stop() -> None:
    bars = _stage2_series(270)
    strat = MinerviniTrendTemplateStrategy()
    res = strat.evaluate(
        StrategyEvaluationInput(bars=bars, universe_rs_rank=Decimal("88"))
    )

    assert res.action == SignalAction.BUY
    assert res.entry_conditions_met is True
    assert len(res.rule_checks) == 9
    assert all(c.passed for c in res.rule_checks)
    assert res.stop_loss_price is not None
    assert res.stop_loss_price < bars[-1].close
    assert res.sizing_inputs is not None
    assert res.sizing_inputs.stop_fraction <= strat.params.max_stop_fraction
    assert res.confidence_score == Decimal("1.0000")
    assert LEGEND_STATUS["minervini"] == "IMPLEMENTED"
    assert run_legend("minervini", StrategyEvaluationInput(bars=bars, universe_rs_rank=Decimal("88"))).action == SignalAction.BUY


def test_minervini_fails_closed_when_relative_strength_data_missing() -> None:
    bars = _stage2_series(270)
    strat = MinerviniTrendTemplateStrategy()
    res = strat.evaluate(StrategyEvaluationInput(bars=bars))

    assert res.action == SignalAction.NO_SIGNAL
    assert res.entry_conditions_met is False
    rs_check = next(c for c in res.rule_checks if c.code == "relative_strength_ranking")
    assert rs_check.passed is False
    assert rs_check.status == "UNAVAILABLE_DATA"

    # When caller explicitly disables RS requirement, structural trend rules pass
    no_rs_strat = MinerviniTrendTemplateStrategy(
        MinerviniParameters(require_relative_strength=False)
    )
    res_no_rs = no_rs_strat.evaluate(StrategyEvaluationInput(bars=bars))
    assert res_no_rs.action == SignalAction.BUY


def test_minervini_benchmark_rs_passes_outperformer_and_blocks_underperformer() -> None:
    leader = _stage2_series(270, start_price=Decimal("100"), step=Decimal("0.60"))
    slower_bench = _flat_benchmark_series(270, step=Decimal("1.00"))  # <0.01% per bar
    stronger_bench = _stage2_series(
        270, symbol="BENCHHI", start_price=Decimal("100"), step=Decimal("5.00")
    )

    strat = MinerviniTrendTemplateStrategy()
    win = strat.evaluate(StrategyEvaluationInput(bars=leader, benchmark_bars=slower_bench))
    assert win.action == SignalAction.BUY
    rs_win = next(c for c in win.rule_checks if c.code == "relative_strength_ranking")
    assert rs_win.passed is True

    lose = strat.evaluate(StrategyEvaluationInput(bars=leader, benchmark_bars=stronger_bench))
    assert lose.action == SignalAction.NO_SIGNAL
    rs_lose = next(c for c in lose.rule_checks if c.code == "relative_strength_ranking")
    assert rs_lose.passed is False
    assert rs_lose.status == "FAIL"


def test_minervini_individual_criteria_failures_are_isolated_and_explained() -> None:
    strat = MinerviniTrendTemplateStrategy()

    # 1. Insufficient bars (<252)
    short_bars = _stage2_series(251)
    assert strat.evaluate(
        StrategyEvaluationInput(bars=short_bars, universe_rs_rank=Decimal("90"))
    ).action == SignalAction.NO_SIGNAL

    # 2. Low RS rank (<70)
    bars = _stage2_series(270)
    low_rs = strat.evaluate(StrategyEvaluationInput(bars=bars, universe_rs_rank=Decimal("55")))
    assert low_rs.action == SignalAction.NO_SIGNAL
    assert any(c.code == "relative_strength_ranking" and not c.passed for c in low_rs.rule_checks)

    # 3. Price pulls back below 50-day SMA (keep 50 > 150 > 200 intact)
    dip_bars = list(bars)
    last = dip_bars[-1]
    dip_close = Decimal("205.00")  # below SMA50 (~222) while still above SMA150 (~197)
    dip_bars[-1] = Bar(
        symbol=last.symbol,
        exchange=last.exchange,
        timeframe=last.timeframe,
        bar_time=last.bar_time,
        open=dip_close,
        high=dip_close + Decimal("1"),
        low=dip_close - Decimal("1"),
        close=dip_close,
        volume=last.volume,
        source=last.source,
        quality_status="ok",
    )
    res_dip = strat.evaluate(StrategyEvaluationInput(bars=dip_bars, universe_rs_rank=Decimal("90")))
    assert res_dip.action == SignalAction.NO_SIGNAL
    assert any(c.code == "price_above_sma50" and not c.passed for c in res_dip.rule_checks)

    # 4. Too far below 52w high (>25% drawdown from 52w high)
    crash_bars = _stage2_series(270)
    crash_bars[180] = Bar(
        symbol="LEADER",
        exchange="NSE",
        timeframe="1d",
        bar_time=crash_bars[180].bar_time,
        open=Decimal("400"),
        high=Decimal("500"),
        low=Decimal("390"),
        close=Decimal("400"),
        volume=50_000,
        source="historical_import",
        quality_status="ok",
    )
    res_far_high = strat.evaluate(
        StrategyEvaluationInput(bars=crash_bars, universe_rs_rank=Decimal("90"))
    )
    assert res_far_high.action == SignalAction.NO_SIGNAL
    assert any(
        c.code == "price_near_52w_high_threshold" and not c.passed
        for c in res_far_high.rule_checks
    )

    # 5. Not +30% above 52w low (flat crawl)
    crawl = _stage2_series(270, start_price=Decimal("100.00"), step=Decimal("0.05"))
    res_crawl = strat.evaluate(
        StrategyEvaluationInput(bars=crawl, universe_rs_rank=Decimal("90"))
    )
    assert res_crawl.action == SignalAction.NO_SIGNAL
    assert any(
        c.code == "price_above_52w_low_threshold" and not c.passed
        for c in res_crawl.rule_checks
    )

    # 6. Falling 200-day SMA (high initial start decaying then bouncing briefly)
    falling_200 = _stage2_series(200, start_price=Decimal("500"), step=Decimal("-1.50")) + [
        Bar(
            symbol="LEADER",
            exchange="NSE",
            timeframe="1d",
            bar_time=(
                datetime(2024, 1, 1, 9, 15, tzinfo=timezone(timedelta(hours=5, minutes=30)))
                + timedelta(days=200 + i)
            ).isoformat(),
            open=Decimal("360") + Decimal(i),
            high=Decimal("362") + Decimal(i),
            low=Decimal("358") + Decimal(i),
            close=Decimal("360") + Decimal(i),
            volume=50_000,
            source="historical_import",
            quality_status="ok",
        )
        for i in range(70)
    ]
    res_fall_200 = strat.evaluate(
        StrategyEvaluationInput(bars=falling_200, universe_rs_rank=Decimal("90"))
    )
    assert res_fall_200.action == SignalAction.NO_SIGNAL
    assert any(
        c.code in {"sma200_trending_up", "sma150_above_sma200"} and not c.passed
        for c in res_fall_200.rule_checks
    )


def test_minervini_experimental_vcp_and_breakout_filters_and_exits() -> None:
    bars = _stage2_series(270)
    # Build explicit contraction (last 5 bars tight +/- 0.10 vs prior 15 bars +/- 5.00)
    # and final breakout bar closing above prior highs on 2x volume
    start_dt = datetime(2024, 1, 1, 9, 15, tzinfo=timezone(timedelta(hours=5, minutes=30)))
    for i in range(250, 265):
        c = bars[i].close
        bars[i] = Bar(
            symbol="LEADER",
            exchange="NSE",
            timeframe="1d",
            bar_time=(start_dt + timedelta(days=i)).isoformat(),
            open=c,
            high=c + Decimal("6.00"),
            low=c - Decimal("6.00"),
            close=c,
            volume=40_000,
            source="historical_import",
            quality_status="ok",
        )
    for i in range(265, 269):
        c = bars[i].close
        bars[i] = Bar(
            symbol="LEADER",
            exchange="NSE",
            timeframe="1d",
            bar_time=(start_dt + timedelta(days=i)).isoformat(),
            open=c,
            high=c + Decimal("0.20"),
            low=c - Decimal("0.20"),
            close=c,
            volume=35_000,
            source="historical_import",
            quality_status="ok",
        )
    brk_close = Decimal("245.00")
    bars[269] = Bar(
        symbol="LEADER",
        exchange="NSE",
        timeframe="1d",
        bar_time=(start_dt + timedelta(days=269)).isoformat(),
        open=brk_close - Decimal("0.10"),
        high=brk_close + Decimal("0.20"),
        low=brk_close - Decimal("0.10"),
        close=brk_close,
        volume=120_000,  # > 1.4x prior 20-bar avg
        source="historical_import",
        quality_status="ok",
    )

    exp_strat = MinerviniTrendTemplateStrategy(
        MinerviniParameters(
            enable_vcp_filter=True,
            enable_breakout_filter=True,
        )
    )
    res = exp_strat.evaluate(StrategyEvaluationInput(bars=bars, universe_rs_rank=Decimal("92")))
    assert res.action == SignalAction.BUY
    exp_checks = [c for c in res.rule_checks if c.category == "experimental_filter"]
    assert len(exp_checks) == 2
    assert all(c.passed for c in exp_checks)

    # Weak breakout volume blocks experimental breakout filter while core template passes
    weak_bars = list(bars)
    weak_bars[269] = Bar(
        symbol="LEADER",
        exchange="NSE",
        timeframe="1d",
        bar_time=bars[269].bar_time,
        open=brk_close - Decimal("0.10"),
        high=brk_close + Decimal("0.20"),
        low=brk_close - Decimal("0.10"),
        close=brk_close,
        volume=10_000,
        source="historical_import",
        quality_status="ok",
    )
    res_weak = exp_strat.evaluate(
        StrategyEvaluationInput(bars=weak_bars, universe_rs_rank=Decimal("92"))
    )
    assert res_weak.action == SignalAction.NO_SIGNAL
    assert any(c.code == "exp_breakout_confirmation" and not c.passed for c in res_weak.rule_checks)

    # Exit triggers SELL when close hits stop price
    sell_res = exp_strat.evaluate(
        StrategyEvaluationInput(
            bars=bars,
            universe_rs_rank=Decimal("92"),
            has_open_position=True,
            open_entry_price=Decimal("245.00"),
            open_stop_price=Decimal("246.00"),
        )
    )
    assert sell_res.action == SignalAction.SELL
    assert sell_res.exit_conditions_met is True


def test_minervini_anti_lookahead_invariance_on_bars_and_benchmark() -> None:
    bars_a = _stage2_series(280)
    bench_a = _flat_benchmark_series(280)

    # Alter bars & benchmark strictly AFTER eval_index=260
    bars_b = list(bars_a)
    bench_b = list(bench_a)
    for i in range(261, 280):
        bars_b[i] = Bar(
            symbol=bars_b[i].symbol,
            exchange=bars_b[i].exchange,
            timeframe=bars_b[i].timeframe,
            bar_time=bars_b[i].bar_time,
            open=Decimal("5.00"),
            high=Decimal("6.00"),
            low=Decimal("4.00"),
            close=Decimal("5.00"),
            volume=1,
            source=bars_b[i].source,
            quality_status="ok",
        )
        bench_b[i] = Bar(
            symbol=bench_b[i].symbol,
            exchange=bench_b[i].exchange,
            timeframe=bench_b[i].timeframe,
            bar_time=bench_b[i].bar_time,
            open=Decimal("999999"),
            high=Decimal("999999"),
            low=Decimal("999999"),
            close=Decimal("999999"),
            volume=1,
            source=bench_b[i].source,
            quality_status="ok",
        )

    strat = MinerviniTrendTemplateStrategy()
    res_a = strat.evaluate(
        StrategyEvaluationInput(bars=bars_a, benchmark_bars=bench_a, eval_index=260)
    )
    res_b = strat.evaluate(
        StrategyEvaluationInput(bars=bars_b, benchmark_bars=bench_b, eval_index=260)
    )
    assert res_a == res_b


def test_minervini_api_seed_evaluate_signal_and_paper_risk_integration(tmp_path: Path) -> None:
    db_path = tmp_path / "minervini_api.db"
    url = f"sqlite:///{db_path.as_posix()}"
    settings = Settings(database_url=url, api_token="minervini-api-secret")
    engine = make_engine(url)
    app = create_app(settings=settings, engine=engine)
    client = TestClient(app)
    headers = {"Authorization": "Bearer minervini-api-secret"}

    try:
        # Ingest 265 historical NSE leader bars and benchmark index bars via service layer
        from app.database.session import session_scope
        from app.services import ingest_bars

        with session_scope(app.state.session_factory) as session:
            leader_inst, _ = ingest_bars(session, as_sample_weekday_bars(_stage2_series(265)))
            bench_inst, _ = ingest_bars(session, as_sample_weekday_bars(_flat_benchmark_series(265)))
            leader_id = leader_inst.id
            bench_id = bench_inst.id

        # 1. Seed implemented strategies + inspect catalog documentation
        seed_resp = client.post("/api/v1/strategies/seed-implemented", headers=headers)
        assert seed_resp.status_code == 200
        seeded_codes = {s["code"] for s in seed_resp.json()}
        assert seeded_codes == {"minervini", "oneil", "weinstein", "sample_sma_volume"}

        catalog_resp = client.get("/api/v1/strategies/catalog", headers=headers)
        assert catalog_resp.status_code == 200
        min_cat = next(c for c in catalog_resp.json() if c["code"] == "minervini")
        assert min_cat["status"] == "IMPLEMENTED"
        assert min_cat["required_bars"] == 252
        assert min_cat["live_trading_enabled"] is False
        assert len(min_cat["known_limitations"]) >= 1

        # 2. Evaluate without benchmark -> fails closed with UNAVAILABLE_DATA
        fail_eval = client.post(
            "/api/v1/strategies/evaluate",
            json={"instrument_id": leader_id, "strategy_code": "minervini"},
            headers=headers,
        )
        assert fail_eval.status_code == 200
        assert fail_eval.json()["action"] == "NO_SIGNAL"
        rs_item = next(
            r for r in fail_eval.json()["rule_checks"] if r["code"] == "relative_strength_ranking"
        )
        assert rs_item["status"] == "UNAVAILABLE_DATA"

        # 3. Evaluate with benchmark -> BUY + sizing inputs
        ok_eval = client.post(
            "/api/v1/strategies/evaluate",
            json={
                "instrument_id": leader_id,
                "strategy_code": "minervini",
                "benchmark_instrument_id": bench_id,
            },
            headers=headers,
        )
        assert ok_eval.status_code == 200
        assert ok_eval.json()["action"] == "BUY"
        assert ok_eval.json()["sizing_inputs"] is not None

        # 4. Generate persisted Minervini signals & run paper risk/order flow
        gen_resp = client.post(
            "/api/v1/signals/generate",
            json={
                "instrument_id": leader_id,
                "strategy_code": "minervini",
                "benchmark_instrument_id": bench_id,
            },
            headers=headers,
        )
        assert gen_resp.status_code == 200
        assert len(gen_resp.json()) >= 1
        sig_id = gen_resp.json()[0]["id"]

        acct_resp = client.post(
            "/api/v1/accounts",
            json={"name": "minervini_paper", "initial_cash": "1000000.00"},
            headers=headers,
        )
        assert acct_resp.status_code == 201
        acct_id = acct_resp.json()["account"]["id"]
        assert acct_resp.json()["account"]["is_paper"] == 1

        risk_resp = client.post(
            "/api/v1/risk/evaluate",
            json={"account_id": acct_id, "instrument_id": leader_id, "signal_id": sig_id},
            headers=headers,
        )
        assert risk_resp.status_code == 200
        assert risk_resp.json()["approved"] is True
        dec_id = risk_resp.json()["decision"]["id"]
        qty = risk_resp.json()["decision"]["quantity"]

        ord_resp = client.post(
            "/api/v1/orders",
            json={
                "account_id": acct_id,
                "instrument_id": leader_id,
                "side": "buy",
                "order_type": "market_cap",
                "requested_quantity": qty,
                "signal_id": sig_id,
                "risk_decision_id": dec_id,
                "limit_price": risk_resp.json()["reference_price"],
                "stop_price": risk_resp.json()["stop_price"],
                "idempotency_key": f"minervini-buy-{sig_id}",
            },
            headers=headers,
        )
        assert ord_resp.status_code == 201
        assert ord_resp.json()["strategy_code"] == "minervini"
    finally:
        engine.dispose()


def _replace_close(bars: list[Bar], idx: int, new_close: Decimal) -> list[Bar]:
    updated = list(bars)
    b = updated[idx]
    updated[idx] = Bar(
        symbol=b.symbol,
        exchange=b.exchange,
        timeframe=b.timeframe,
        bar_time=b.bar_time,
        open=new_close,
        high=max(new_close + Decimal("1.00"), new_close),
        low=max(Decimal("1.00"), new_close - Decimal("1.00")),
        close=new_close,
        volume=b.volume,
        source=b.source,
        quality_status="ok",
    )
    return updated


def test_minervini_all_nine_criteria_verified_individually() -> None:
    """Verify each of the 9 Trend Template rule codes catches its exact violation."""
    strat = MinerviniTrendTemplateStrategy()

    # 1. price_above_sma50 isolated failure (close=210 < SMA50 ~222, while > SMA150 & > SMA200)
    b1 = _replace_close(_stage2_series(270), 269, Decimal("210.00"))
    r1 = strat.evaluate(StrategyEvaluationInput(bars=b1, universe_rs_rank=Decimal("90")))
    assert r1.action == SignalAction.NO_SIGNAL
    assert [c.code for c in r1.rule_checks if not c.passed] == ["price_above_sma50"]

    # 2. price_above_sma150 fails when close drops below SMA150 (~197) while staying > SMA200 (~185)
    b2 = _replace_close(_stage2_series(270), 269, Decimal("192.00"))
    r2 = strat.evaluate(StrategyEvaluationInput(bars=b2, universe_rs_rank=Decimal("90")))
    assert r2.action == SignalAction.NO_SIGNAL
    failed2 = {c.code for c in r2.rule_checks if not c.passed}
    assert failed2 == {"price_above_sma50", "price_above_sma150"}

    # 3. price_above_sma200 fails when close drops below SMA200 (~185) while within 52w envelope
    b3 = _replace_close(_stage2_series(270), 269, Decimal("178.00"))
    r3 = strat.evaluate(StrategyEvaluationInput(bars=b3, universe_rs_rank=Decimal("90")))
    assert r3.action == SignalAction.NO_SIGNAL
    failed3 = {c.code for c in r3.rule_checks if not c.passed}
    assert failed3 == {"price_above_sma50", "price_above_sma150", "price_above_sma200"}

    # 4. sma50_above_sma150 isolated failure (recent pullback lowers SMA50 below SMA150, then strong rebound close)
    b4 = _stage2_series(270, start_price=Decimal("100.00"), step=Decimal("0.60"))
    for i in range(215, 255):
        b4 = _replace_close(b4, i, Decimal("150.00"))
    for i in range(255, 270):
        b4 = _replace_close(b4, i, Decimal("250.00") + Decimal(i - 255) * Decimal("0.50"))
    r4 = strat.evaluate(StrategyEvaluationInput(bars=b4, universe_rs_rank=Decimal("90")))
    assert r4.action == SignalAction.NO_SIGNAL
    assert [c.code for c in r4.rule_checks if not c.passed] == ["sma50_above_sma150"]

    # 5. sma150_above_sma200 isolated failure (older elevated peak still anchors SMA200 > SMA150, while rising tail keeps SMA200 up & SMA50 > SMA150)
    b5 = _stage2_series(270, start_price=Decimal("100.00"), step=Decimal("0.10"))
    for i in range(0, 70):
        b5 = _replace_close(b5, i, Decimal("110.00"))
    for i in range(70, 120):
        b5 = _replace_close(b5, i, Decimal("260.00"))
    for i in range(120, 200):
        b5 = _replace_close(b5, i, Decimal("115.00"))
    for i in range(200, 270):
        b5 = _replace_close(b5, i, Decimal("165.00") + Decimal(i - 200) * Decimal("1.10"))
    r5 = strat.evaluate(StrategyEvaluationInput(bars=b5, universe_rs_rank=Decimal("90")))
    assert r5.action == SignalAction.NO_SIGNAL
    assert [c.code for c in r5.rule_checks if not c.passed] == ["sma150_above_sma200"]

    # 6. sma200_trending_up isolated failure (bars 50..69 high exiting window > trailing bars 250..269 entering window)
    b6 = _stage2_series(270, start_price=Decimal("100.00"), step=Decimal("0.10"))
    for i in range(50, 70):
        b6 = _replace_close(b6, i, Decimal("250.00"))
    for i in range(70, 200):
        b6 = _replace_close(b6, i, Decimal("150.00"))
    for i in range(200, 270):
        b6 = _replace_close(b6, i, Decimal("190.00") + Decimal(i - 200) * Decimal("0.50"))
    r6 = strat.evaluate(StrategyEvaluationInput(bars=b6, universe_rs_rank=Decimal("90")))
    assert r6.action == SignalAction.NO_SIGNAL
    assert [c.code for c in r6.rule_checks if not c.passed] == ["sma200_trending_up"]

    # 7. price_above_52w_low_threshold isolated failure (< +30% from 52w low)
    b7 = _stage2_series(270, start_price=Decimal("100.00"), step=Decimal("0.05"))
    r7 = strat.evaluate(StrategyEvaluationInput(bars=b7, universe_rs_rank=Decimal("90")))
    assert r7.action == SignalAction.NO_SIGNAL
    assert [c.code for c in r7.rule_checks if not c.passed] == [
        "price_above_52w_low_threshold"
    ]

    # 8. price_near_52w_high_threshold isolated failure (> 25% below 52w high)
    b8 = _stage2_series(270)
    b8[180] = Bar(
        symbol="LEADER",
        exchange="NSE",
        timeframe="1d",
        bar_time=b8[180].bar_time,
        open=Decimal("400"),
        high=Decimal("500"),
        low=Decimal("390"),
        close=Decimal("400"),
        volume=50_000,
        source="historical_import",
        quality_status="ok",
    )
    r8 = strat.evaluate(StrategyEvaluationInput(bars=b8, universe_rs_rank=Decimal("90")))
    assert r8.action == SignalAction.NO_SIGNAL
    assert [c.code for c in r8.rule_checks if not c.passed] == [
        "price_near_52w_high_threshold"
    ]

    # 9. relative_strength_ranking isolated failure (RS < 70)
    b9 = _stage2_series(270)
    r9 = strat.evaluate(StrategyEvaluationInput(bars=b9, universe_rs_rank=Decimal("69")))
    assert r9.action == SignalAction.NO_SIGNAL
    assert [c.code for c in r9.rule_checks if not c.passed] == [
        "relative_strength_ranking"
    ]


def test_minervini_rejects_invalid_and_non_chronological_ohlcv_and_benchmark() -> None:
    strat = MinerviniTrendTemplateStrategy()
    base = _stage2_series(270)
    bench = _flat_benchmark_series(270)

    # NaN close
    nan_bars = list(base)
    b = nan_bars[200]
    nan_bars[200] = Bar(b.symbol, b.exchange, b.timeframe, b.bar_time, b.open, b.high, b.low, Decimal("NaN"), b.volume, b.source, b.quality_status)
    res_nan = strat.evaluate(StrategyEvaluationInput(bars=nan_bars, universe_rs_rank=Decimal("90")))
    assert res_nan.action == SignalAction.NO_SIGNAL
    assert any("non_finite_price" in issue for issue in res_nan.data_issues)

    # Infinity high
    inf_bars = list(base)
    b = inf_bars[210]
    inf_bars[210] = Bar(b.symbol, b.exchange, b.timeframe, b.bar_time, b.open, Decimal("Infinity"), b.low, b.close, b.volume, b.source, b.quality_status)
    res_inf = strat.evaluate(StrategyEvaluationInput(bars=inf_bars, universe_rs_rank=Decimal("90")))
    assert res_inf.action == SignalAction.NO_SIGNAL
    assert any("non_finite_price" in issue for issue in res_inf.data_issues)

    # high < low
    hl_bars = list(base)
    b = hl_bars[150]
    hl_bars[150] = Bar(b.symbol, b.exchange, b.timeframe, b.bar_time, b.close, b.close - Decimal("5"), b.close, b.close, b.volume, b.source, b.quality_status)
    res_hl = strat.evaluate(StrategyEvaluationInput(bars=hl_bars, universe_rs_rank=Decimal("90")))
    assert res_hl.action == SignalAction.NO_SIGNAL
    assert any("high_below_low" in issue for issue in res_hl.data_issues)

    # Out-of-order timestamps
    unsorted_bars = list(base)
    unsorted_bars[100], unsorted_bars[101] = unsorted_bars[101], unsorted_bars[100]
    res_unsorted = strat.evaluate(StrategyEvaluationInput(bars=unsorted_bars, universe_rs_rank=Decimal("90")))
    assert res_unsorted.action == SignalAction.NO_SIGNAL
    assert any("chronological" in issue for issue in res_unsorted.data_issues)

    # Corrupt benchmark series fails cleanly
    bad_bench = list(bench)
    bb = bad_bench[100]
    bad_bench[100] = Bar(bb.symbol, bb.exchange, bb.timeframe, bb.bar_time, bb.open, bb.high, bb.low, Decimal("-1"), bb.volume, bb.source, bb.quality_status)
    res_bad_bench = strat.evaluate(StrategyEvaluationInput(bars=base, benchmark_bars=bad_bench))
    assert res_bad_bench.action == SignalAction.NO_SIGNAL
    assert any("benchmark" in issue for issue in res_bad_bench.data_issues)


def test_minervini_respects_risk_engine_controls_and_full_journal_attribution(
    tmp_path: Path,
) -> None:
    db_path = tmp_path / "minervini_risk_controls.db"
    url = f"sqlite:///{db_path.as_posix()}"
    settings = Settings(database_url=url, api_token="minervini-risk-secret")
    engine = make_engine(url)
    app = create_app(settings=settings, engine=engine)
    client = TestClient(app)
    headers = {"Authorization": "Bearer minervini-risk-secret"}

    try:
        from app.database.session import session_scope
        from app.services import ingest_bars

        with session_scope(app.state.session_factory) as session:
            leader_inst, _ = ingest_bars(session, as_sample_weekday_bars(_stage2_series(265)))
            leader2_inst, _ = ingest_bars(
                session,
                as_sample_weekday_bars(_stage2_series(265, symbol="LEADER2", start_price=Decimal("200.00"))),
            )
            bench_inst, _ = ingest_bars(session, as_sample_weekday_bars(_flat_benchmark_series(265)))
            leader_id = leader_inst.id
            leader2_id = leader2_inst.id
            bench_id = bench_inst.id

        sigs = client.post(
            "/api/v1/signals/generate",
            json={
                "instrument_id": leader_id,
                "strategy_code": "minervini",
                "benchmark_instrument_id": bench_id,
            },
            headers=headers,
        ).json()
        assert len(sigs) == 1
        sig_first = sigs[0]["id"]

        sigs2 = client.post(
            "/api/v1/signals/generate",
            json={
                "instrument_id": leader2_id,
                "strategy_code": "minervini",
                "benchmark_instrument_id": bench_id,
            },
            headers=headers,
        ).json()
        assert len(sigs2) == 1
        sig_second = sigs2[0]["id"]

        acct_id = client.post(
            "/api/v1/accounts",
            json={"name": "risk_check_paper", "initial_cash": "1000000.00"},
            headers=headers,
        ).json()["account"]["id"]

        # 1. Valid approval, execute order, close position -> journal attributed to minervini
        r_ok = client.post(
            "/api/v1/risk/evaluate",
            json={"account_id": acct_id, "instrument_id": leader_id, "signal_id": sig_first},
            headers=headers,
        ).json()
        assert r_ok["approved"] is True
        qty = r_ok["decision"]["quantity"]

        ord_created = client.post(
            "/api/v1/orders",
            json={
                "account_id": acct_id,
                "instrument_id": leader_id,
                "side": "buy",
                "order_type": "market_cap",
                "requested_quantity": qty,
                "signal_id": sig_first,
                "risk_decision_id": r_ok["decision"]["id"],
                "limit_price": r_ok["reference_price"],
                "stop_price": r_ok["stop_price"],
                "idempotency_key": f"m-exec-{sig_first}",
            },
            headers=headers,
        ).json()
        assert ord_created["strategy_code"] == "minervini"

        exec_res = client.post(
            f"/api/v1/orders/{ord_created['id']}/execute",
            json={"fill_price": r_ok["reference_price"]},
            headers=headers,
        )
        assert exec_res.status_code == 200
        pos_list = client.get(
            f"/api/v1/positions?account_id={acct_id}&status=open", headers=headers
        ).json()
        assert len(pos_list) == 1
        assert pos_list[0]["strategy_code"] == "minervini"

        close_res = client.post(
            f"/api/v1/positions/{pos_list[0]['id']}/close",
            json={"fill_price": str(Decimal(r_ok["reference_price"]) + Decimal("10.00"))},
            headers=headers,
        )
        assert close_res.status_code == 200
        jrn = client.get(f"/api/v1/journal?account_id={acct_id}", headers=headers).json()
        assert len(jrn) == 1
        assert jrn[0]["strategy_code"] == "minervini"

        # 2. Duplicate Minervini signal blocked by Risk Engine
        r_dup = client.post(
            "/api/v1/risk/evaluate",
            json={"account_id": acct_id, "instrument_id": leader_id, "signal_id": sig_first},
            headers=headers,
        ).json()
        assert r_dup["approved"] is False
        assert "duplicate" in r_dup["decision"]["reason"].lower()

        # 3. Kill switch blocks fresh Minervini signal on LEADER2
        client.put(
            f"/api/v1/risk/limits/{acct_id}",
            json={
                "risk_fraction": "0.01",
                "stop_fraction": "0.02",
                "max_daily_loss_fraction": "0.02",
                "max_drawdown_fraction": "0.10",
                "max_open_positions": 3,
                "max_orders_per_run": 10,
                "kill_switch": True,
            },
            headers=headers,
        )
        r_kill = client.post(
            "/api/v1/risk/evaluate",
            json={"account_id": acct_id, "instrument_id": leader2_id, "signal_id": sig_second},
            headers=headers,
        ).json()
        assert r_kill["approved"] is False
        assert "kill switch" in r_kill["decision"]["reason"].lower()
        assert client.get("/api/v1/health").json()["live_trading_enabled"] is False
    finally:
        engine.dispose()

