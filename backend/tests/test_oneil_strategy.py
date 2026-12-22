"""Unit, causal anti-lookahead, fail-closed, and API tests for William O'Neil CAN SLIM."""

from dataclasses import replace
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

from fastapi.testclient import TestClient

from app.core.config import Settings
from app.database.session import make_engine, session_scope
from app.main import create_app
from app.market_data.bars import Bar
from app.services import ingest_bars
from app.strategies.framework import (
    FundamentalSnapshot,
    SignalAction,
    StrategyEvaluationInput,
)
from app.strategies.legends import LEGEND_STATUS, run_legend
from app.strategies.legends.oneil import ONeilCanSlimStrategy, ONeilParameters
from calendar_test_helpers import as_sample_weekday_bars


def _growth_leader_series(
    n: int = 262,
    *,
    symbol: str = "CANS",
    exchange: str = "NSE",
    start_price: Decimal = Decimal("100.00"),
    step: Decimal = Decimal("0.50"),
    base_volume: int = 40_000,
    breakout_idx: int | None = None,
    breakout_volume: int = 100_000,
) -> list[Bar]:
    start = datetime(2024, 1, 1, 9, 15, tzinfo=timezone(timedelta(hours=5, minutes=30)))
    bars: list[Bar] = []
    for idx in range(n):
        c = start_price + Decimal(idx) * step
        vol = breakout_volume if breakout_idx is not None and idx == breakout_idx else base_volume
        if breakout_idx is not None and idx == breakout_idx:
            c = c + Decimal("6.00")
        bars.append(
            Bar(
                symbol=symbol,
                exchange=exchange,
                timeframe="1d",
                bar_time=(start + timedelta(days=idx)).isoformat(),
                open=c - Decimal("0.50"),
                high=c + Decimal("1.50"),
                low=c - Decimal("1.50"),
                close=c,
                volume=vol,
                source="historical_import",
                quality_status="ok",
            )
        )
    return bars


def _uptrend_benchmark(n: int = 262, *, step: Decimal = Decimal("1.00")) -> list[Bar]:
    return _growth_leader_series(
        n,
        symbol="NIFTY50",
        exchange="NSE",
        start_price=Decimal("20000.00"),
        step=step,
        base_volume=1_000_000,
    )


def _valid_fundamentals(bar_time: str) -> FundamentalSnapshot:
    return FundamentalSnapshot(
        quarterly_eps_growth=Decimal("0.38"),
        annual_eps_growth=Decimal("0.34"),
        quarterly_sales_growth=Decimal("0.31"),
        institutional_holders_count=48,
        institutional_ownership_pct=Decimal("24.50"),
        institutional_holders_change=5,
        reported_at=bar_time,
    )


def test_oneil_canslim_passes_when_all_components_valid() -> None:
    bars = _growth_leader_series(262, breakout_idx=261, breakout_volume=95_000)
    bench = _uptrend_benchmark(262, step=Decimal("1.00"))  # ~1.3% 1y return vs >130% asset
    funds = _valid_fundamentals(bars[255].bar_time)

    strat = ONeilCanSlimStrategy()
    res = strat.evaluate(
        StrategyEvaluationInput(bars=bars, benchmark_bars=bench, fundamentals=funds)
    )

    assert res.action == SignalAction.BUY
    assert res.entry_conditions_met is True
    assert len(res.rule_checks) == 8
    assert all(c.passed for c in res.rule_checks)
    assert res.stop_loss_price is not None
    assert res.sizing_inputs is not None
    assert res.sizing_inputs.stop_fraction <= strat.params.max_stop_fraction
    assert res.sizing_inputs.target_price is not None
    assert LEGEND_STATUS["oneil"] == "IMPLEMENTED"
    assert (
        run_legend(
            "oneil",
            StrategyEvaluationInput(bars=bars, benchmark_bars=bench, fundamentals=funds),
        ).action
        == SignalAction.BUY
    )


def test_oneil_fails_closed_when_fundamentals_institutional_or_market_missing() -> None:
    bars = _growth_leader_series(262, breakout_idx=261, breakout_volume=95_000)
    bench = _uptrend_benchmark(262)
    strat = ONeilCanSlimStrategy()

    # 1. Missing fundamentals & institutional holdings -> UNAVAILABLE_DATA, never fabricated!
    res_no_fund = strat.evaluate(
        StrategyEvaluationInput(bars=bars, benchmark_bars=bench, universe_rs_rank=Decimal("90"))
    )
    assert res_no_fund.action == SignalAction.NO_SIGNAL
    by_code = {c.code: c for c in res_no_fund.rule_checks}
    assert by_code["c_quarterly_eps_growth"].status == "UNAVAILABLE_DATA"
    assert by_code["a_annual_eps_growth"].status == "UNAVAILABLE_DATA"
    assert by_code["n_sales_growth"].status == "UNAVAILABLE_DATA"
    assert by_code["i_institutional_sponsorship"].status == "UNAVAILABLE_DATA"
    assert not by_code["i_institutional_sponsorship"].passed

    # 2. Partial fundamentals missing ONLY institutional holders -> I fails closed
    partial_fund = replace(
        _valid_fundamentals(bars[250].bar_time),
        institutional_holders_count=None,
        institutional_ownership_pct=None,
        institutional_holders_change=None,
    )
    res_no_inst = strat.evaluate(
        StrategyEvaluationInput(bars=bars, benchmark_bars=bench, fundamentals=partial_fund)
    )
    assert res_no_inst.action == SignalAction.NO_SIGNAL
    assert [c.code for c in res_no_inst.rule_checks if not c.passed] == [
        "i_institutional_sponsorship"
    ]
    assert next(
        c for c in res_no_inst.rule_checks if c.code == "i_institutional_sponsorship"
    ).status == "UNAVAILABLE_DATA"

    # 3. Missing benchmark -> M and L fail closed with UNAVAILABLE_DATA
    res_no_bench = strat.evaluate(
        StrategyEvaluationInput(bars=bars, fundamentals=_valid_fundamentals(bars[250].bar_time))
    )
    assert res_no_bench.action == SignalAction.NO_SIGNAL
    no_bench_map = {c.code: c for c in res_no_bench.rule_checks}
    assert no_bench_map["m_market_direction_uptrend"].status == "UNAVAILABLE_DATA"
    assert no_bench_map["l_relative_strength_leader"].status == "UNAVAILABLE_DATA"


def test_oneil_individual_criteria_failures_and_exit_and_lookahead_blocking() -> None:
    bars = _growth_leader_series(262, breakout_idx=261, breakout_volume=95_000)
    bench = _uptrend_benchmark(262)
    funds = _valid_fundamentals(bars[250].bar_time)
    strat = ONeilCanSlimStrategy()

    # C fail (quarterly EPS < 25%)
    r_c = strat.evaluate(
        StrategyEvaluationInput(
            bars=bars,
            benchmark_bars=bench,
            fundamentals=replace(funds, quarterly_eps_growth=Decimal("0.10")),
        )
    )
    assert [c.code for c in r_c.rule_checks if not c.passed] == ["c_quarterly_eps_growth"]

    # A fail (annual EPS < 25%)
    r_a = strat.evaluate(
        StrategyEvaluationInput(
            bars=bars,
            benchmark_bars=bench,
            fundamentals=replace(funds, annual_eps_growth=Decimal("0.12")),
        )
    )
    assert [c.code for c in r_a.rule_checks if not c.passed] == ["a_annual_eps_growth"]

    # N-sales fail
    r_ns = strat.evaluate(
        StrategyEvaluationInput(
            bars=bars,
            benchmark_bars=bench,
            fundamentals=replace(funds, quarterly_sales_growth=Decimal("0.05")),
        )
    )
    assert [c.code for c in r_ns.rule_checks if not c.passed] == ["n_sales_growth"]

    # I fail (declining institutional holders)
    r_i = strat.evaluate(
        StrategyEvaluationInput(
            bars=bars,
            benchmark_bars=bench,
            fundamentals=replace(funds, institutional_holders_change=-3),
        )
    )
    assert [c.code for c in r_i.rule_checks if not c.passed] == [
        "i_institutional_sponsorship"
    ]

    # S fail (weak breakout volume)
    weak_vol_bars = _growth_leader_series(262, breakout_idx=261, breakout_volume=41_000)
    r_s = strat.evaluate(
        StrategyEvaluationInput(bars=weak_vol_bars, benchmark_bars=bench, fundamentals=funds)
    )
    assert [c.code for c in r_s.rule_checks if not c.passed] == ["s_breakout_volume_surge"]

    # M fail (downtrending benchmark market)
    bear_bench = _uptrend_benchmark(262, step=Decimal("-10.00"))
    r_m = strat.evaluate(
        StrategyEvaluationInput(
            bars=bars,
            benchmark_bars=bear_bench,
            universe_rs_rank=Decimal("90"),
            fundamentals=funds,
        )
    )
    assert [c.code for c in r_m.rule_checks if not c.passed] == [
        "m_market_direction_uptrend"
    ]

    # Anti-lookahead: future reported_at date on fundamentals MUST be rejected
    future_fund = _valid_fundamentals(
        (datetime.fromisoformat(bars[-1].bar_time) + timedelta(days=5)).isoformat()
    )
    r_future_f = strat.evaluate(
        StrategyEvaluationInput(bars=bars, benchmark_bars=bench, fundamentals=future_fund)
    )
    assert r_future_f.action == SignalAction.NO_SIGNAL
    assert any("look-ahead" in issue for issue in r_future_f.data_issues)

    # Anti-lookahead: future bar mutation cannot alter earlier eval_index=255
    bars_mut = _growth_leader_series(265, breakout_idx=261, breakout_volume=95_000)
    bench_mut = _uptrend_benchmark(265)
    for k in range(256, 265):
        bars_mut[k] = replace(bars_mut[k], close=Decimal("10"), high=Decimal("11"), low=Decimal("9"))
        bench_mut[k] = replace(bench_mut[k], close=Decimal("10"), high=Decimal("11"), low=Decimal("9"))
    assert strat.evaluate(
        StrategyEvaluationInput(bars=bars, benchmark_bars=bench, eval_index=255, fundamentals=funds)
    ) == strat.evaluate(
        StrategyEvaluationInput(bars=bars_mut, benchmark_bars=bench_mut, eval_index=255, fundamentals=funds)
    )

    # Exit SELL when stop hit vs HOLD when intact
    assert (
        strat.evaluate(
            StrategyEvaluationInput(
                bars=bars,
                benchmark_bars=bench,
                fundamentals=funds,
                has_open_position=True,
                open_entry_price=bars[-1].close,
                open_stop_price=bars[-1].close + Decimal("1"),
            )
        ).action
        == SignalAction.SELL
    )
    assert (
        strat.evaluate(
            StrategyEvaluationInput(
                bars=bars,
                benchmark_bars=bench,
                fundamentals=funds,
                has_open_position=True,
                open_entry_price=bars[-1].close,
                open_stop_price=bars[-1].close - Decimal("20"),
            )
        ).action
        == SignalAction.HOLD
    )


def test_oneil_api_risk_order_execution_and_journal_integration(tmp_path: Path) -> None:
    db_path = tmp_path / "oneil_api.db"
    url = f"sqlite:///{db_path.as_posix()}"
    settings = Settings(database_url=url, api_token="oneil-api-secret")
    engine = make_engine(url)
    app = create_app(settings=settings, engine=engine)
    client = TestClient(app)
    headers = {"Authorization": "Bearer oneil-api-secret"}

    try:
        bars = as_sample_weekday_bars(_growth_leader_series(262, breakout_idx=261, breakout_volume=95_000))
        bench = as_sample_weekday_bars(_uptrend_benchmark(262))
        with session_scope(app.state.session_factory) as session:
            inst, _ = ingest_bars(session, bars)
            bench_inst, _ = ingest_bars(session, bench)
            inst_id = inst.id
            bench_id = bench_inst.id

        # 1. Seed implemented strategies verifies oneil in DB & catalog
        seeded = client.post("/api/v1/strategies/seed-implemented", headers=headers)
        assert seeded.status_code == 200
        assert {s["code"] for s in seeded.json()} == {
            "sample_sma_volume",
            "minervini",
            "oneil",
            "weinstein",
        }

        # 2. Evaluate without fundamentals -> fails closed UNAVAILABLE_DATA
        fail_eval = client.post(
            "/api/v1/strategies/evaluate",
            json={
                "instrument_id": inst_id,
                "strategy_code": "oneil",
                "benchmark_instrument_id": bench_id,
            },
            headers=headers,
        ).json()
        assert fail_eval["action"] == "NO_SIGNAL"
        assert any(
            r["code"] == "c_quarterly_eps_growth" and r["status"] == "UNAVAILABLE_DATA"
            for r in fail_eval["rule_checks"]
        )

        # 3. Generate signal with valid point-in-time fundamentals -> Risk -> Order -> Execute -> Journal
        fund_payload = {
            "quarterly_eps_growth": "0.38",
            "annual_eps_growth": "0.34",
            "quarterly_sales_growth": "0.30",
            "institutional_holders_count": 48,
            "institutional_ownership_pct": "24.50",
            "institutional_holders_change": 5,
            "reported_at": bars[250].bar_time,
        }
        sigs = client.post(
            "/api/v1/signals/generate",
            json={
                "instrument_id": inst_id,
                "strategy_code": "oneil",
                "benchmark_instrument_id": bench_id,
                "fundamentals": fund_payload,
            },
            headers=headers,
        )
        assert sigs.status_code == 200
        assert len(sigs.json()) == 1
        sig_id = sigs.json()[0]["id"]

        acct_id = client.post(
            "/api/v1/accounts",
            json={"name": "oneil_paper", "initial_cash": "1000000.00"},
            headers=headers,
        ).json()["account"]["id"]

        r_ok = client.post(
            "/api/v1/risk/evaluate",
            json={"account_id": acct_id, "instrument_id": inst_id, "signal_id": sig_id},
            headers=headers,
        ).json()
        assert r_ok["approved"] is True

        ord_res = client.post(
            "/api/v1/orders",
            json={
                "account_id": acct_id,
                "instrument_id": inst_id,
                "side": "buy",
                "order_type": "market_cap",
                "requested_quantity": r_ok["decision"]["quantity"],
                "signal_id": sig_id,
                "risk_decision_id": r_ok["decision"]["id"],
                "limit_price": r_ok["reference_price"],
                "stop_price": r_ok["stop_price"],
                "idempotency_key": f"oneil-buy-{sig_id}",
            },
            headers=headers,
        ).json()
        assert ord_res["strategy_code"] == "oneil"

        exec_res = client.post(
            f"/api/v1/orders/{ord_res['id']}/execute",
            json={"fill_price": r_ok["reference_price"]},
            headers=headers,
        )
        assert exec_res.status_code == 200
        pos_id = client.get(
            f"/api/v1/positions?account_id={acct_id}&status=open", headers=headers
        ).json()[0]["id"]
        client.post(
            f"/api/v1/positions/{pos_id}/close",
            json={"fill_price": str(Decimal(r_ok["reference_price"]) + Decimal("15.00"))},
            headers=headers,
        )
        jrn = client.get(f"/api/v1/journal?account_id={acct_id}", headers=headers).json()
        assert len(jrn) == 1
        assert jrn[0]["strategy_code"] == "oneil"
        assert client.get("/api/v1/health").json()["live_trading_enabled"] is False
    finally:
        engine.dispose()
