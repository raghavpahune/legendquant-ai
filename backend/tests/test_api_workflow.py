"""End-to-end FastAPI integration tests and DB persistence verification across restart."""

from decimal import Decimal
from pathlib import Path

from fastapi.testclient import TestClient

from app.core.config import Settings
from app.database.session import make_engine
from app.main import create_app


def _client_for_db(db_path: Path, token: str = "phase3-api-token") -> tuple[TestClient, object]:
    url = f"sqlite:///{db_path.as_posix()}"
    settings = Settings(database_url=url, api_token=token)
    engine = make_engine(url)
    app = create_app(settings=settings, engine=engine)
    return TestClient(app), engine


def test_interactive_paper_trading_workflow_and_persistence_across_restart(tmp_path: Path) -> None:
    db_path = tmp_path / "api_workflow.db"
    headers = {"Authorization": "Bearer phase3-api-token"}

    client, engine = _client_for_db(db_path)
    try:
        # 1. Seed synthetic demo account and user paper account
        demo_resp = client.post("/api/v1/accounts/demo/seed", json={}, headers=headers)
        assert demo_resp.status_code == 200
        demo_id = demo_resp.json()["account"]["id"]
        assert demo_resp.json()["account"]["account_type"] == "synthetic_demo"

        user_resp = client.post(
            "/api/v1/accounts",
            json={"name": "desk_paper", "initial_cash": "1000000.00"},
            headers=headers,
        )
        assert user_resp.status_code == 201
        user_id = user_resp.json()["account"]["id"]

        # 2. Seed sample strategy and inspect legend placeholders
        strat_resp = client.post("/api/v1/strategies/seed-sample", headers=headers)
        assert strat_resp.status_code == 200
        assert strat_resp.json()["code"] == "sample_sma_volume"

        legends_resp = client.get("/api/v1/strategies/legends", headers=headers)
        assert legends_resp.status_code == 200
        legends_by_code = {item["code"]: item["status"] for item in legends_resp.json()}
        assert len(legends_by_code) == 19
        assert legends_by_code["minervini"] == "IMPLEMENTED"
        assert legends_by_code["oneil"] == "IMPLEMENTED"
        assert legends_by_code["weinstein"] == "IMPLEMENTED"
        assert sum(1 for status in legends_by_code.values() if status == "NOT_IMPLEMENTED") == 16

        # 3. Ingest labelled sample market data and scan instruments
        ingest_resp = client.post("/api/v1/market-data/ingest-sample", headers=headers)
        assert ingest_resp.status_code == 200
        assert ingest_resp.json()["candles_ingested"] == 26
        inst_id = ingest_resp.json()["instrument"]["id"]

        scan_resp = client.post("/api/v1/market-data/scan", json={"timeframe": "1d"}, headers=headers)
        assert scan_resp.status_code == 200
        assert scan_resp.json()[0]["symbol"] == "LQDEMO"
        assert scan_resp.json()[0]["bar_count"] == 26

        # 4. Generate signals on stored candles
        sig_resp = client.post(
            "/api/v1/signals/generate",
            json={"instrument_id": inst_id, "strategy_code": "sample_sma_volume", "timeframe": "1d"},
            headers=headers,
        )
        assert sig_resp.status_code == 200
        assert len(sig_resp.json()) == 1
        sig_id = sig_resp.json()[0]["id"]

        # 5. Risk evaluation on user paper account (approves buy quantity)
        risk_resp = client.post(
            "/api/v1/risk/evaluate",
            json={"account_id": user_id, "instrument_id": inst_id, "signal_id": sig_id},
            headers=headers,
        )
        assert risk_resp.status_code == 200
        risk_data = risk_resp.json()
        assert risk_data["approved"] is True
        dec_id = risk_data["decision"]["id"]
        approved_qty = risk_data["decision"]["quantity"]
        assert approved_qty == 4543

        # 6. Submit paper buy order & record execution -> updates position and portfolio
        order_resp = client.post(
            "/api/v1/orders",
            json={
                "account_id": user_id,
                "instrument_id": inst_id,
                "side": "buy",
                "order_type": "market_cap",
                "requested_quantity": approved_qty,
                "signal_id": sig_id,
                "risk_decision_id": dec_id,
                "limit_price": risk_data["reference_price"],
                "stop_price": risk_data["stop_price"],
                "idempotency_key": "ui-buy-1",
            },
            headers=headers,
        )
        assert order_resp.status_code == 201
        buy_order_id = order_resp.json()["id"]

        # Duplicate order idempotency key rejected with 409
        dup_ord = client.post(
            "/api/v1/orders",
            json={
                "account_id": user_id,
                "instrument_id": inst_id,
                "side": "buy",
                "order_type": "market_cap",
                "requested_quantity": approved_qty,
                "signal_id": sig_id,
                "risk_decision_id": dec_id,
                "idempotency_key": "ui-buy-1",
            },
            headers=headers,
        )
        assert dup_ord.status_code == 409

        exec_resp = client.post(
            f"/api/v1/orders/{buy_order_id}/execute",
            json={"fill_price": "110.0000"},
            headers=headers,
        )
        assert exec_resp.status_code == 200
        assert exec_resp.json()["order"]["status"] == "filled"
        assert len(exec_resp.json()["executions"]) == 1

        # Open position exists & portfolio reflects reduced cash + open position
        pos_resp = client.get(f"/api/v1/positions?account_id={user_id}&status=open", headers=headers)
        assert pos_resp.status_code == 200
        assert len(pos_resp.json()) == 1
        pos_id = pos_resp.json()[0]["id"]

        port_open = client.get(f"/api/v1/portfolio/{user_id}", headers=headers)
        assert port_open.status_code == 200
        assert port_open.json()["open_positions_count"] == 1
        assert port_open.json()["live_trading_enabled"] is False
        assert Decimal(port_open.json()["cash"]) < Decimal("1000000.00")

        # 7. Close open position -> creates sell order, execution, closes position, records journal!
        close_resp = client.post(
            f"/api/v1/positions/{pos_id}/close",
            json={"fill_price": "115.0000", "exit_reason": "target_hit"},
            headers=headers,
        )
        assert close_resp.status_code == 200
        assert close_resp.json()["status"] == "filled"

        journal_resp = client.get(f"/api/v1/journal?account_id={user_id}", headers=headers)
        assert journal_resp.status_code == 200
        entries = journal_resp.json()
        assert len(entries) == 1
        assert Decimal(entries[0]["net_pnl"]) > Decimal("0.00")

        # 8. Also run batch sample workflow on demo account & verify backtest endpoint
        batch_resp = client.post("/api/v1/paper-trading/run-sample", json={}, headers=headers)
        assert batch_resp.status_code == 200
        assert batch_resp.json()["account_id"] == demo_id
        assert batch_resp.json()["journal_entries_created"] == 1

        bt_resp = client.post("/api/v1/backtests/run", json={}, headers=headers)
        assert bt_resp.status_code == 200
        assert bt_resp.json()["bars_evaluated"] == 26
        assert len(bt_resp.json()["trades"]) == 1

        # 9. Kill switch blocks subsequent risk approval
        limits_put = client.put(
            f"/api/v1/risk/limits/{user_id}",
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
        assert limits_put.status_code == 200
        killed_eval = client.post(
            "/api/v1/risk/evaluate",
            json={"account_id": user_id, "instrument_id": inst_id, "signal_close": "110.0"},
            headers=headers,
        )
        assert killed_eval.status_code == 200
        assert killed_eval.json()["approved"] is False
        assert "kill switch" in killed_eval.json()["decision"]["reason"]
    finally:
        engine.dispose()

    # 10. Simulate full API server restart on the same SQLite DB -> records persist!
    client2, engine2 = _client_for_db(db_path)
    try:
        j_user = client2.get(f"/api/v1/journal?account_id={user_id}", headers=headers)
        j_demo = client2.get(f"/api/v1/journal?account_id={demo_id}", headers=headers)
        audits = client2.get(f"/api/v1/audit-logs?account_id={user_id}", headers=headers)
        assert j_user.status_code == 200 and len(j_user.json()) == 1
        assert j_demo.status_code == 200 and len(j_demo.json()) == 1
        assert audits.status_code == 200 and len(audits.json()) >= 4
    finally:
        engine2.dispose()
