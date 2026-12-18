"""Phase 2 financial Numeric types, UTC timestamps, and integrity constraints.

Revision ID: 0002_phase2_financial_types_and_constraints
Revises: 0001_initial_schema
Create Date: 2026-12-18 23:26:00
"""

from datetime import datetime, timezone
from alembic import op
import sqlalchemy as sa

from app.models.tables import FRACTION_NUMERIC, MONEY_NUMERIC, PRICE_NUMERIC, UTCDateTime

revision = "0002_phase2_financial_types_and_constraints"
down_revision = "0001_initial_schema"
branch_labels = None
depends_on = None


def _parse_utc_dt(raw: str | datetime | None) -> datetime | None:
    if raw is None:
        return None
    if isinstance(raw, datetime):
        dt = raw if raw.tzinfo is not None else raw.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    parsed = datetime.fromisoformat(str(raw).strip())
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def _sqlite_convert_str_cols_to_utcdatetime(
    conn,
    table: str,
    columns: list[tuple[str, bool]],
) -> None:
    """Safely migrate SQLite TEXT timestamp columns to DateTime without CAST(... AS DATETIME) truncation."""
    with op.batch_alter_table(table) as batch_op:
        for col_name, _nullable in columns:
            batch_op.add_column(sa.Column(f"__tmp_{col_name}", sa.DateTime(timezone=True), nullable=True))

    col_names = [col for col, _ in columns]
    rows = conn.execute(sa.text(f"SELECT id, {', '.join(col_names)} FROM {table}")).fetchall()
    for row in rows:
        params: dict[str, object] = {"row_id": row[0]}
        assignments: list[str] = []
        for idx, (col_name, _) in enumerate(columns, start=1):
            dt_val = _parse_utc_dt(row[idx])
            if dt_val is not None:
                params[f"v_{col_name}"] = dt_val.strftime("%Y-%m-%d %H:%M:%S.%f")
                assignments.append(f"__tmp_{col_name} = :v_{col_name}")
        if assignments:
            conn.execute(
                sa.text(f"UPDATE {table} SET {', '.join(assignments)} WHERE id = :row_id"),
                params,
            )

    with op.batch_alter_table(table) as batch_op:
        for col_name, nullable in columns:
            batch_op.drop_column(col_name)
            batch_op.alter_column(
                f"__tmp_{col_name}",
                new_column_name=col_name,
                existing_type=sa.DateTime(timezone=True),
                existing_nullable=True,
                nullable=nullable,
            )


def _sqlite_convert_utcdatetime_to_str(
    conn,
    table: str,
    columns: list[tuple[str, bool]],
) -> None:
    with op.batch_alter_table(table) as batch_op:
        for col_name, _nullable in columns:
            batch_op.add_column(sa.Column(f"__tmp_{col_name}", sa.String(length=40), nullable=True))

    col_names = [col for col, _ in columns]
    rows = conn.execute(sa.text(f"SELECT id, {', '.join(col_names)} FROM {table}")).fetchall()
    for row in rows:
        params: dict[str, object] = {"row_id": row[0]}
        assignments: list[str] = []
        for idx, (col_name, _) in enumerate(columns, start=1):
            dt_val = _parse_utc_dt(row[idx])
            if dt_val is not None:
                params[f"v_{col_name}"] = dt_val.isoformat()
                assignments.append(f"__tmp_{col_name} = :v_{col_name}")
        if assignments:
            conn.execute(
                sa.text(f"UPDATE {table} SET {', '.join(assignments)} WHERE id = :row_id"),
                params,
            )

    with op.batch_alter_table(table) as batch_op:
        for col_name, nullable in columns:
            batch_op.drop_column(col_name)
            batch_op.alter_column(
                f"__tmp_{col_name}",
                new_column_name=col_name,
                existing_type=sa.String(length=40),
                existing_nullable=True,
                nullable=nullable,
            )


def upgrade() -> None:
    bind = op.get_bind()
    is_sqlite = bind.dialect.name == "sqlite"
    now_utc = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S.%f")

    # 1. instruments
    bind.execute(sa.text("UPDATE instruments SET created_at = :now WHERE created_at IS NULL"), {"now": now_utc})
    with op.batch_alter_table("instruments") as batch_op:
        batch_op.add_column(
            sa.Column("provenance", sa.String(length=32), nullable=False, server_default="synthetic_sample")
        )
        batch_op.alter_column("created_at", existing_type=sa.DateTime(timezone=True), type_=UTCDateTime(), nullable=False)
        batch_op.create_check_constraint("ck_instruments_is_sample", "is_sample IN (0, 1)")
        batch_op.create_check_constraint(
            "ck_instruments_provenance",
            "provenance IN ('synthetic_sample', 'historical_import', 'broker_feed')",
        )

    # 2. candles
    bind.execute(sa.text("UPDATE candles SET ingested_at = :now WHERE ingested_at IS NULL"), {"now": now_utc})
    if is_sqlite:
        _sqlite_convert_str_cols_to_utcdatetime(bind, "candles", [("bar_time", False)])
    with op.batch_alter_table("candles") as batch_op:
        if not is_sqlite:
            batch_op.alter_column(
                "bar_time",
                existing_type=sa.String(length=40),
                type_=UTCDateTime(),
                nullable=False,
                postgresql_using="bar_time::timestamptz",
            )
        for col in ("open", "high", "low", "close"):
            batch_op.alter_column(
                col,
                existing_type=sa.String(length=32),
                type_=PRICE_NUMERIC,
                nullable=False,
                postgresql_using=f"{col}::numeric(18,4)",
            )
        batch_op.alter_column("volume", existing_type=sa.Integer(), type_=sa.BigInteger(), nullable=False)
        batch_op.alter_column("ingested_at", existing_type=sa.DateTime(timezone=True), type_=UTCDateTime(), nullable=False)
        batch_op.create_index("ix_candles_lookup", ["instrument_id", "timeframe", "bar_time"], unique=False)
        batch_op.create_check_constraint(
            "ck_candles_positive_prices", "open > 0 AND high > 0 AND low > 0 AND close > 0"
        )
        batch_op.create_check_constraint("ck_candles_high_ge_low", "high >= low")
        batch_op.create_check_constraint("ck_candles_nonneg_volume", "volume >= 0")

    # 3. strategy_definitions
    bind.execute(sa.text("UPDATE strategy_definitions SET created_at = :now WHERE created_at IS NULL"), {"now": now_utc})
    with op.batch_alter_table("strategy_definitions") as batch_op:
        batch_op.alter_column("created_at", existing_type=sa.DateTime(timezone=True), type_=UTCDateTime(), nullable=False)

    # 4. accounts
    bind.execute(sa.text("UPDATE accounts SET created_at = :now WHERE created_at IS NULL"), {"now": now_utc})
    with op.batch_alter_table("accounts") as batch_op:
        batch_op.add_column(
            sa.Column("account_type", sa.String(length=32), nullable=False, server_default="user_paper")
        )
        batch_op.add_column(sa.Column("peak_equity", MONEY_NUMERIC, nullable=True))
        batch_op.add_column(sa.Column("updated_at", UTCDateTime(), nullable=True))
        batch_op.alter_column(
            "initial_cash",
            existing_type=sa.String(length=32),
            type_=MONEY_NUMERIC,
            nullable=False,
            postgresql_using="initial_cash::numeric(18,2)",
        )
        batch_op.alter_column(
            "cash",
            existing_type=sa.String(length=32),
            type_=MONEY_NUMERIC,
            nullable=False,
            postgresql_using="cash::numeric(18,2)",
        )
        batch_op.alter_column("created_at", existing_type=sa.DateTime(timezone=True), type_=UTCDateTime(), nullable=False)

    bind.execute(sa.text("UPDATE accounts SET peak_equity = initial_cash WHERE peak_equity IS NULL"))
    bind.execute(sa.text("UPDATE accounts SET updated_at = created_at WHERE updated_at IS NULL"))
    with op.batch_alter_table("accounts") as batch_op:
        batch_op.alter_column("peak_equity", existing_type=MONEY_NUMERIC, nullable=False)
        batch_op.alter_column("updated_at", existing_type=UTCDateTime(), nullable=False)
        batch_op.create_unique_constraint("uq_accounts_name", ["name"])
        batch_op.create_check_constraint("ck_accounts_paper_only", "is_paper = 1")
        batch_op.create_check_constraint(
            "ck_accounts_type", "account_type IN ('synthetic_demo', 'user_paper')"
        )
        batch_op.create_check_constraint("ck_accounts_initial_cash_pos", "initial_cash > 0")
        batch_op.create_check_constraint("ck_accounts_cash_nonneg", "cash >= 0")
        batch_op.create_check_constraint("ck_accounts_peak_ge_initial", "peak_equity >= initial_cash")

    # 5. risk_limits
    bind.execute(sa.text("UPDATE risk_limits SET updated_at = :now WHERE updated_at IS NULL"), {"now": now_utc})
    with op.batch_alter_table("risk_limits") as batch_op:
        for col in (
            "risk_fraction",
            "stop_fraction",
            "max_daily_loss_fraction",
            "max_drawdown_fraction",
        ):
            batch_op.alter_column(
                col,
                existing_type=sa.String(length=16),
                type_=FRACTION_NUMERIC,
                nullable=False,
                postgresql_using=f"{col}::numeric(10,6)",
            )
        batch_op.alter_column("updated_at", existing_type=sa.DateTime(timezone=True), type_=UTCDateTime(), nullable=False)
        batch_op.create_check_constraint("ck_risk_limits_risk_frac", "risk_fraction > 0 AND risk_fraction <= 1")
        batch_op.create_check_constraint("ck_risk_limits_stop_frac", "stop_fraction > 0 AND stop_fraction < 1")
        batch_op.create_check_constraint(
            "ck_risk_limits_daily_frac", "max_daily_loss_fraction > 0 AND max_daily_loss_fraction <= 1"
        )
        batch_op.create_check_constraint(
            "ck_risk_limits_dd_frac", "max_drawdown_fraction > 0 AND max_drawdown_fraction <= 1"
        )
        batch_op.create_check_constraint("ck_risk_limits_max_pos", "max_open_positions >= 1")
        batch_op.create_check_constraint("ck_risk_limits_max_orders", "max_orders_per_run >= 1")
        batch_op.create_check_constraint("ck_risk_limits_kill_switch", "kill_switch IN (0, 1)")

    # 6. signals
    bind.execute(sa.text("UPDATE signals SET created_at = :now WHERE created_at IS NULL"), {"now": now_utc})
    if is_sqlite:
        _sqlite_convert_str_cols_to_utcdatetime(bind, "signals", [("bar_time", False)])
    with op.batch_alter_table("signals") as batch_op:
        batch_op.add_column(sa.Column("timeframe", sa.String(length=8), nullable=False, server_default="1d"))
        if not is_sqlite:
            batch_op.alter_column(
                "bar_time",
                existing_type=sa.String(length=40),
                type_=UTCDateTime(),
                nullable=False,
                postgresql_using="bar_time::timestamptz",
            )
        batch_op.alter_column(
            "probability",
            existing_type=sa.String(length=16),
            type_=FRACTION_NUMERIC,
            nullable=True,
            postgresql_using="probability::numeric(10,6)",
        )
        batch_op.alter_column("created_at", existing_type=sa.DateTime(timezone=True), type_=UTCDateTime(), nullable=False)
        batch_op.create_unique_constraint(
            "uq_signal_identity", ["strategy_id", "instrument_id", "timeframe", "bar_time"]
        )
        batch_op.create_check_constraint("ck_signals_direction", "direction IN ('buy', 'sell')")

    # 7. risk_decisions
    bind.execute(sa.text("UPDATE risk_decisions SET created_at = :now WHERE created_at IS NULL"), {"now": now_utc})
    with op.batch_alter_table("risk_decisions") as batch_op:
        batch_op.alter_column(
            "potential_loss",
            existing_type=sa.String(length=32),
            type_=MONEY_NUMERIC,
            nullable=False,
            postgresql_using="potential_loss::numeric(18,2)",
        )
        batch_op.alter_column("created_at", existing_type=sa.DateTime(timezone=True), type_=UTCDateTime(), nullable=False)
        batch_op.create_index("ix_risk_decisions_signal_id", ["signal_id"], unique=False)
        batch_op.create_check_constraint("ck_risk_decisions_verdict", "verdict IN ('approved', 'rejected')")
        batch_op.create_check_constraint("ck_risk_decisions_qty", "quantity >= 0")
        batch_op.create_check_constraint("ck_risk_decisions_pot_loss", "potential_loss >= 0")

    # 8. orders
    bind.execute(sa.text("UPDATE orders SET submitted_at = :now WHERE submitted_at IS NULL"), {"now": now_utc})
    with op.batch_alter_table("orders") as batch_op:
        batch_op.alter_column("risk_decision_id", existing_type=sa.String(length=36), nullable=True)
        batch_op.add_column(
            sa.Column("strategy_code", sa.String(length=64), nullable=False, server_default="sample_sma_volume")
        )
        batch_op.add_column(sa.Column("timeframe", sa.String(length=8), nullable=False, server_default="1d"))
        batch_op.add_column(sa.Column("signal_time", UTCDateTime(), nullable=True))
        batch_op.add_column(sa.Column("stop_price", PRICE_NUMERIC, nullable=True))
        batch_op.add_column(sa.Column("idempotency_key", sa.String(length=160), nullable=True))
        batch_op.alter_column(
            "limit_price",
            existing_type=sa.String(length=32),
            type_=PRICE_NUMERIC,
            nullable=True,
            postgresql_using="limit_price::numeric(18,4)",
        )
        batch_op.alter_column("submitted_at", existing_type=sa.DateTime(timezone=True), type_=UTCDateTime(), nullable=False)
        batch_op.create_index("ix_orders_instrument_id", ["instrument_id"], unique=False)
        batch_op.create_index("ix_orders_signal_id", ["signal_id"], unique=False)
        batch_op.create_unique_constraint(
            "uq_order_account_idempotency", ["account_id", "idempotency_key"]
        )
        batch_op.create_check_constraint("ck_orders_side", "side IN ('buy', 'sell')")
        batch_op.create_check_constraint(
            "ck_orders_type", "order_type IN ('market', 'market_cap', 'limit', 'stop')"
        )
        batch_op.create_check_constraint(
            "ck_orders_status",
            "status IN ('pending', 'filled', 'partial', 'rejected', 'expired', 'cancelled')",
        )
        batch_op.create_check_constraint("ck_orders_req_qty_pos", "requested_quantity > 0")
        batch_op.create_check_constraint(
            "ck_orders_filled_qty_bounds", "filled_quantity >= 0 AND filled_quantity <= requested_quantity"
        )
        batch_op.create_check_constraint(
            "ck_orders_buy_requires_risk_decision", "side = 'sell' OR risk_decision_id IS NOT NULL"
        )

    # 9. executions
    if is_sqlite:
        _sqlite_convert_str_cols_to_utcdatetime(bind, "executions", [("filled_at", False)])
    with op.batch_alter_table("executions") as batch_op:
        batch_op.alter_column(
            "price",
            existing_type=sa.String(length=32),
            type_=PRICE_NUMERIC,
            nullable=False,
            postgresql_using="price::numeric(18,4)",
        )
        batch_op.alter_column(
            "fees",
            existing_type=sa.String(length=32),
            type_=MONEY_NUMERIC,
            nullable=False,
            postgresql_using="fees::numeric(18,2)",
        )
        batch_op.alter_column(
            "slippage",
            existing_type=sa.String(length=32),
            type_=MONEY_NUMERIC,
            nullable=False,
            postgresql_using="slippage::numeric(18,2)",
        )
        if not is_sqlite:
            batch_op.alter_column(
                "filled_at",
                existing_type=sa.String(length=40),
                type_=UTCDateTime(),
                nullable=False,
                postgresql_using="filled_at::timestamptz",
            )
        batch_op.create_check_constraint("ck_executions_qty_pos", "quantity > 0")
        batch_op.create_check_constraint("ck_executions_price_pos", "price > 0")
        batch_op.create_check_constraint("ck_executions_fees_nonneg", "fees >= 0")
        batch_op.create_check_constraint("ck_executions_slippage_nonneg", "slippage >= 0")

    # 10. positions
    if is_sqlite:
        _sqlite_convert_str_cols_to_utcdatetime(
            bind, "positions", [("opened_at", False), ("closed_at", True)]
        )
    with op.batch_alter_table("positions") as batch_op:
        batch_op.add_column(sa.Column("entry_order_id", sa.String(length=36), nullable=True))
        batch_op.add_column(sa.Column("exit_order_id", sa.String(length=36), nullable=True))
        batch_op.add_column(sa.Column("target_price", PRICE_NUMERIC, nullable=True))
        batch_op.create_foreign_key("fk_positions_entry_order", "orders", ["entry_order_id"], ["id"])
        batch_op.create_foreign_key("fk_positions_exit_order", "orders", ["exit_order_id"], ["id"])
        batch_op.alter_column(
            "average_price",
            existing_type=sa.String(length=32),
            type_=PRICE_NUMERIC,
            nullable=False,
            postgresql_using="average_price::numeric(18,4)",
        )
        batch_op.alter_column(
            "stop_price",
            existing_type=sa.String(length=32),
            type_=PRICE_NUMERIC,
            nullable=False,
            postgresql_using="stop_price::numeric(18,4)",
        )
        if not is_sqlite:
            batch_op.alter_column(
                "opened_at",
                existing_type=sa.String(length=40),
                type_=UTCDateTime(),
                nullable=False,
                postgresql_using="opened_at::timestamptz",
            )
            batch_op.alter_column(
                "closed_at",
                existing_type=sa.String(length=40),
                type_=UTCDateTime(),
                nullable=True,
                postgresql_using="closed_at::timestamptz",
            )
        batch_op.alter_column(
            "realized_pnl",
            existing_type=sa.String(length=32),
            type_=MONEY_NUMERIC,
            nullable=False,
            postgresql_using="realized_pnl::numeric(18,2)",
        )
        batch_op.create_index("ix_positions_instrument_id", ["instrument_id"], unique=False)
        batch_op.create_index("ix_positions_entry_order_id", ["entry_order_id"], unique=False)
        batch_op.create_index("ix_positions_exit_order_id", ["exit_order_id"], unique=False)
        batch_op.create_index("ix_positions_account_status", ["account_id", "status"], unique=False)
        batch_op.create_index(
            "uq_positions_open_account_instrument_strategy",
            ["account_id", "instrument_id", "strategy_code"],
            unique=True,
            sqlite_where=sa.text("status = 'open'"),
            postgresql_where=sa.text("status = 'open'"),
        )
        batch_op.create_check_constraint("ck_positions_side", "side IN ('long', 'buy')")
        batch_op.create_check_constraint("ck_positions_status", "status IN ('open', 'closed')")
        batch_op.create_check_constraint("ck_positions_qty_nonneg", "quantity >= 0")
        batch_op.create_check_constraint("ck_positions_avg_price_pos", "average_price > 0")
        batch_op.create_check_constraint("ck_positions_stop_price_pos", "stop_price > 0")
        batch_op.create_check_constraint(
            "ck_positions_state_consistency",
            "(status = 'open' AND quantity > 0 AND closed_at IS NULL) "
            "OR (status = 'closed' AND quantity = 0 AND closed_at IS NOT NULL)",
        )

    # 11. journal_entries
    bind.execute(sa.text("UPDATE journal_entries SET created_at = :now WHERE created_at IS NULL"), {"now": now_utc})
    with op.batch_alter_table("journal_entries") as batch_op:
        batch_op.drop_constraint("uq_journal_signal", type_="unique")
    if is_sqlite:
        _sqlite_convert_str_cols_to_utcdatetime(
            bind,
            "journal_entries",
            [("signal_time", False), ("entry_time", False), ("exit_time", False)],
        )
    with op.batch_alter_table("journal_entries") as batch_op:
        batch_op.add_column(sa.Column("entry_order_id", sa.String(length=36), nullable=True))
        batch_op.add_column(sa.Column("exit_order_id", sa.String(length=36), nullable=True))
        batch_op.create_foreign_key("fk_journal_entry_order", "orders", ["entry_order_id"], ["id"])
        batch_op.create_foreign_key("fk_journal_exit_order", "orders", ["exit_order_id"], ["id"])
        if not is_sqlite:
            for col in ("signal_time", "entry_time", "exit_time"):
                batch_op.alter_column(
                    col,
                    existing_type=sa.String(length=40),
                    type_=UTCDateTime(),
                    nullable=False,
                    postgresql_using=f"{col}::timestamptz",
                )
        for col in ("entry_price", "exit_price", "stop_price"):
            batch_op.alter_column(
                col,
                existing_type=sa.String(length=32),
                type_=PRICE_NUMERIC,
                nullable=False,
                postgresql_using=f"{col}::numeric(18,4)",
            )
        for col in ("fees", "slippage", "gross_pnl", "net_pnl"):
            batch_op.alter_column(
                col,
                existing_type=sa.String(length=32),
                type_=MONEY_NUMERIC,
                nullable=False,
                postgresql_using=f"{col}::numeric(18,2)",
            )
        batch_op.alter_column("created_at", existing_type=sa.DateTime(timezone=True), type_=UTCDateTime(), nullable=False)
        batch_op.create_unique_constraint(
            "uq_journal_signal",
            ["account_id", "strategy_code", "symbol", "signal_time", "exit_time"],
        )
        batch_op.create_check_constraint("ck_journal_qty_pos", "quantity > 0")
        batch_op.create_check_constraint("ck_journal_fees_nonneg", "fees >= 0")
        batch_op.create_check_constraint("ck_journal_slippage_nonneg", "slippage >= 0")

    # 12. audit_logs
    bind.execute(sa.text("UPDATE audit_logs SET created_at = :now WHERE created_at IS NULL"), {"now": now_utc})
    with op.batch_alter_table("audit_logs") as batch_op:
        batch_op.add_column(sa.Column("account_id", sa.String(length=36), nullable=True))
        batch_op.create_foreign_key("fk_audit_logs_account", "accounts", ["account_id"], ["id"])
        batch_op.create_index("ix_audit_logs_account_id", ["account_id"], unique=False)
        batch_op.alter_column("created_at", existing_type=sa.DateTime(timezone=True), type_=UTCDateTime(), nullable=False)


def downgrade() -> None:
    bind = op.get_bind()
    is_sqlite = bind.dialect.name == "sqlite"

    # 12. audit_logs
    with op.batch_alter_table("audit_logs") as batch_op:
        batch_op.drop_index("ix_audit_logs_account_id")
        batch_op.drop_constraint("fk_audit_logs_account", type_="foreignkey")
        batch_op.drop_column("account_id")
        batch_op.alter_column("created_at", existing_type=UTCDateTime(), type_=sa.DateTime(timezone=True), nullable=True)

    # 11. journal_entries
    with op.batch_alter_table("journal_entries") as batch_op:
        batch_op.drop_constraint("ck_journal_slippage_nonneg", type_="check")
        batch_op.drop_constraint("ck_journal_fees_nonneg", type_="check")
        batch_op.drop_constraint("ck_journal_qty_pos", type_="check")
        batch_op.drop_constraint("uq_journal_signal", type_="unique")
        batch_op.drop_constraint("fk_journal_exit_order", type_="foreignkey")
        batch_op.drop_constraint("fk_journal_entry_order", type_="foreignkey")
        batch_op.drop_column("exit_order_id")
        batch_op.drop_column("entry_order_id")
        for col in ("entry_price", "exit_price", "stop_price"):
            batch_op.alter_column(col, existing_type=PRICE_NUMERIC, type_=sa.String(length=32), nullable=False)
        for col in ("fees", "slippage", "gross_pnl", "net_pnl"):
            batch_op.alter_column(col, existing_type=MONEY_NUMERIC, type_=sa.String(length=32), nullable=False)
        batch_op.alter_column("created_at", existing_type=UTCDateTime(), type_=sa.DateTime(timezone=True), nullable=True)
    if is_sqlite:
        _sqlite_convert_utcdatetime_to_str(
            bind,
            "journal_entries",
            [("signal_time", False), ("entry_time", False), ("exit_time", False)],
        )
    else:
        with op.batch_alter_table("journal_entries") as batch_op:
            for col in ("signal_time", "entry_time", "exit_time"):
                batch_op.alter_column(col, existing_type=UTCDateTime(), type_=sa.String(length=40), nullable=False)
    with op.batch_alter_table("journal_entries") as batch_op:
        batch_op.create_unique_constraint("uq_journal_signal", ["strategy_code", "symbol", "signal_time"])

    # 10. positions
    with op.batch_alter_table("positions") as batch_op:
        batch_op.drop_constraint("ck_positions_state_consistency", type_="check")
        batch_op.drop_constraint("ck_positions_stop_price_pos", type_="check")
        batch_op.drop_constraint("ck_positions_avg_price_pos", type_="check")
        batch_op.drop_constraint("ck_positions_qty_nonneg", type_="check")
        batch_op.drop_constraint("ck_positions_status", type_="check")
        batch_op.drop_constraint("ck_positions_side", type_="check")
        batch_op.drop_index("uq_positions_open_account_instrument_strategy")
        batch_op.drop_index("ix_positions_account_status")
        batch_op.drop_index("ix_positions_exit_order_id")
        batch_op.drop_index("ix_positions_entry_order_id")
        batch_op.drop_index("ix_positions_instrument_id")
        batch_op.drop_constraint("fk_positions_exit_order", type_="foreignkey")
        batch_op.drop_constraint("fk_positions_entry_order", type_="foreignkey")
        batch_op.drop_column("target_price")
        batch_op.drop_column("exit_order_id")
        batch_op.drop_column("entry_order_id")
        batch_op.alter_column("average_price", existing_type=PRICE_NUMERIC, type_=sa.String(length=32), nullable=False)
        batch_op.alter_column("stop_price", existing_type=PRICE_NUMERIC, type_=sa.String(length=32), nullable=False)
        batch_op.alter_column("realized_pnl", existing_type=MONEY_NUMERIC, type_=sa.String(length=32), nullable=False)
    if is_sqlite:
        _sqlite_convert_utcdatetime_to_str(
            bind, "positions", [("opened_at", False), ("closed_at", True)]
        )
    else:
        with op.batch_alter_table("positions") as batch_op:
            batch_op.alter_column("opened_at", existing_type=UTCDateTime(), type_=sa.String(length=40), nullable=False)
            batch_op.alter_column("closed_at", existing_type=UTCDateTime(), type_=sa.String(length=40), nullable=True)

    # 9. executions
    with op.batch_alter_table("executions") as batch_op:
        batch_op.drop_constraint("ck_executions_slippage_nonneg", type_="check")
        batch_op.drop_constraint("ck_executions_fees_nonneg", type_="check")
        batch_op.drop_constraint("ck_executions_price_pos", type_="check")
        batch_op.drop_constraint("ck_executions_qty_pos", type_="check")
        batch_op.alter_column("price", existing_type=PRICE_NUMERIC, type_=sa.String(length=32), nullable=False)
        batch_op.alter_column("fees", existing_type=MONEY_NUMERIC, type_=sa.String(length=32), nullable=False)
        batch_op.alter_column("slippage", existing_type=MONEY_NUMERIC, type_=sa.String(length=32), nullable=False)
    if is_sqlite:
        _sqlite_convert_utcdatetime_to_str(bind, "executions", [("filled_at", False)])
    else:
        with op.batch_alter_table("executions") as batch_op:
            batch_op.alter_column("filled_at", existing_type=UTCDateTime(), type_=sa.String(length=40), nullable=False)

    # 8. orders
    with op.batch_alter_table("orders") as batch_op:
        batch_op.drop_constraint("ck_orders_buy_requires_risk_decision", type_="check")
        batch_op.drop_constraint("ck_orders_filled_qty_bounds", type_="check")
        batch_op.drop_constraint("ck_orders_req_qty_pos", type_="check")
        batch_op.drop_constraint("ck_orders_status", type_="check")
        batch_op.drop_constraint("ck_orders_type", type_="check")
        batch_op.drop_constraint("ck_orders_side", type_="check")
        batch_op.drop_constraint("uq_order_account_idempotency", type_="unique")
        batch_op.drop_index("ix_orders_signal_id")
        batch_op.drop_index("ix_orders_instrument_id")
        batch_op.drop_column("idempotency_key")
        batch_op.drop_column("stop_price")
        batch_op.drop_column("signal_time")
        batch_op.drop_column("timeframe")
        batch_op.drop_column("strategy_code")
        batch_op.alter_column("limit_price", existing_type=PRICE_NUMERIC, type_=sa.String(length=32), nullable=True)
        batch_op.alter_column("submitted_at", existing_type=UTCDateTime(), type_=sa.DateTime(timezone=True), nullable=True)

    # 7. risk_decisions
    with op.batch_alter_table("risk_decisions") as batch_op:
        batch_op.drop_constraint("ck_risk_decisions_pot_loss", type_="check")
        batch_op.drop_constraint("ck_risk_decisions_qty", type_="check")
        batch_op.drop_constraint("ck_risk_decisions_verdict", type_="check")
        batch_op.drop_index("ix_risk_decisions_signal_id")
        batch_op.alter_column("potential_loss", existing_type=MONEY_NUMERIC, type_=sa.String(length=32), nullable=False)
        batch_op.alter_column("created_at", existing_type=UTCDateTime(), type_=sa.DateTime(timezone=True), nullable=True)

    # 6. signals
    with op.batch_alter_table("signals") as batch_op:
        batch_op.drop_constraint("ck_signals_direction", type_="check")
        batch_op.drop_constraint("uq_signal_identity", type_="unique")
        batch_op.drop_column("timeframe")
        batch_op.alter_column("probability", existing_type=FRACTION_NUMERIC, type_=sa.String(length=16), nullable=True)
        batch_op.alter_column("created_at", existing_type=UTCDateTime(), type_=sa.DateTime(timezone=True), nullable=True)
    if is_sqlite:
        _sqlite_convert_utcdatetime_to_str(bind, "signals", [("bar_time", False)])
    else:
        with op.batch_alter_table("signals") as batch_op:
            batch_op.alter_column("bar_time", existing_type=UTCDateTime(), type_=sa.String(length=40), nullable=False)

    # 5. risk_limits
    with op.batch_alter_table("risk_limits") as batch_op:
        for col in (
            "ck_risk_limits_kill_switch",
            "ck_risk_limits_max_orders",
            "ck_risk_limits_max_pos",
            "ck_risk_limits_dd_frac",
            "ck_risk_limits_daily_frac",
            "ck_risk_limits_stop_frac",
            "ck_risk_limits_risk_frac",
        ):
            batch_op.drop_constraint(col, type_="check")
        for col in (
            "risk_fraction",
            "stop_fraction",
            "max_daily_loss_fraction",
            "max_drawdown_fraction",
        ):
            batch_op.alter_column(col, existing_type=FRACTION_NUMERIC, type_=sa.String(length=16), nullable=False)
        batch_op.alter_column("updated_at", existing_type=UTCDateTime(), type_=sa.DateTime(timezone=True), nullable=True)

    # 4. accounts
    with op.batch_alter_table("accounts") as batch_op:
        for ck in (
            "ck_accounts_peak_ge_initial",
            "ck_accounts_cash_nonneg",
            "ck_accounts_initial_cash_pos",
            "ck_accounts_type",
            "ck_accounts_paper_only",
        ):
            batch_op.drop_constraint(ck, type_="check")
        batch_op.drop_constraint("uq_accounts_name", type_="unique")
        batch_op.drop_column("updated_at")
        batch_op.drop_column("peak_equity")
        batch_op.drop_column("account_type")
        batch_op.alter_column("initial_cash", existing_type=MONEY_NUMERIC, type_=sa.String(length=32), nullable=False)
        batch_op.alter_column("cash", existing_type=MONEY_NUMERIC, type_=sa.String(length=32), nullable=False)
        batch_op.alter_column("created_at", existing_type=UTCDateTime(), type_=sa.DateTime(timezone=True), nullable=True)

    # 3. strategy_definitions
    with op.batch_alter_table("strategy_definitions") as batch_op:
        batch_op.alter_column("created_at", existing_type=UTCDateTime(), type_=sa.DateTime(timezone=True), nullable=True)

    # 2. candles
    with op.batch_alter_table("candles") as batch_op:
        batch_op.drop_constraint("ck_candles_nonneg_volume", type_="check")
        batch_op.drop_constraint("ck_candles_high_ge_low", type_="check")
        batch_op.drop_constraint("ck_candles_positive_prices", type_="check")
        batch_op.drop_index("ix_candles_lookup")
        for col in ("open", "high", "low", "close"):
            batch_op.alter_column(col, existing_type=PRICE_NUMERIC, type_=sa.String(length=32), nullable=False)
        batch_op.alter_column("volume", existing_type=sa.BigInteger(), type_=sa.Integer(), nullable=False)
        batch_op.alter_column("ingested_at", existing_type=UTCDateTime(), type_=sa.DateTime(timezone=True), nullable=True)
    if is_sqlite:
        _sqlite_convert_utcdatetime_to_str(bind, "candles", [("bar_time", False)])
    else:
        with op.batch_alter_table("candles") as batch_op:
            batch_op.alter_column("bar_time", existing_type=UTCDateTime(), type_=sa.String(length=40), nullable=False)

    # 1. instruments
    with op.batch_alter_table("instruments") as batch_op:
        batch_op.drop_constraint("ck_instruments_provenance", type_="check")
        batch_op.drop_constraint("ck_instruments_is_sample", type_="check")
        batch_op.drop_column("provenance")
        batch_op.alter_column("created_at", existing_type=UTCDateTime(), type_=sa.DateTime(timezone=True), nullable=True)
