"""Phase 4G-1B persistent daily risk-session baselines & carried-position snapshots.

Revision ID: 0006_phase4g1b_daily_risk_sessions
Revises: 0005_phase4g1a_corporate_actions
Create Date: 2026-12-19 22:45:00
"""

from alembic import op
import sqlalchemy as sa

from app.models.tables import MONEY_NUMERIC, PRICE_NUMERIC, UTCDateTime

revision = "0006_phase4g1b_daily_risk_sessions"
down_revision = "0005_phase4g1a_corporate_actions"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "daily_risk_sessions",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("account_id", sa.String(length=36), nullable=False),
        sa.Column("session_date", sa.Date(), nullable=False),
        sa.Column(
            "session_timezone",
            sa.String(length=32),
            nullable=False,
            server_default="Asia/Kolkata",
        ),
        sa.Column("is_trading_day", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("session_start_equity", MONEY_NUMERIC, nullable=False),
        sa.Column("session_start_cash", MONEY_NUMERIC, nullable=False),
        sa.Column("current_equity", MONEY_NUMERIC, nullable=False),
        sa.Column("peak_equity_snapshot", MONEY_NUMERIC, nullable=False),
        sa.Column("realized_pnl", MONEY_NUMERIC, nullable=False, server_default="0.00"),
        sa.Column("unrealized_pnl", MONEY_NUMERIC, nullable=False, server_default="0.00"),
        sa.Column("trading_costs", MONEY_NUMERIC, nullable=False, server_default="0.00"),
        sa.Column("daily_net_pnl", MONEY_NUMERIC, nullable=False, server_default="0.00"),
        sa.Column("daily_loss", MONEY_NUMERIC, nullable=False, server_default="0.00"),
        sa.Column("daily_loss_limit", MONEY_NUMERIC, nullable=False),
        sa.Column("daily_drawdown_pct", MONEY_NUMERIC, nullable=False, server_default="0.00"),
        sa.Column("cumulative_drawdown_pct", MONEY_NUMERIC, nullable=False, server_default="0.00"),
        sa.Column(
            "risk_status",
            sa.String(length=32),
            nullable=False,
            server_default="within_limits",
        ),
        sa.Column("orders_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("initialized_at", UTCDateTime(), nullable=False),
        sa.Column("last_calculated_at", UTCDateTime(), nullable=False),
        sa.ForeignKeyConstraint(["account_id"], ["accounts.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("account_id", "session_date", name="uq_drs_account_session_date"),
        sa.CheckConstraint("is_trading_day IN (0, 1)", name="ck_drs_is_trading_day"),
        sa.CheckConstraint("session_start_equity > 0", name="ck_drs_start_equity_pos"),
        sa.CheckConstraint("session_start_cash >= 0", name="ck_drs_start_cash_nonneg"),
        sa.CheckConstraint("current_equity >= 0", name="ck_drs_cur_equity_nonneg"),
        sa.CheckConstraint("peak_equity_snapshot > 0", name="ck_drs_peak_pos"),
        sa.CheckConstraint("trading_costs >= 0", name="ck_drs_costs_nonneg"),
        sa.CheckConstraint("daily_loss >= 0", name="ck_drs_daily_loss_nonneg"),
        sa.CheckConstraint("daily_loss_limit > 0", name="ck_drs_loss_limit_pos"),
        sa.CheckConstraint("daily_drawdown_pct >= 0", name="ck_drs_daily_dd_nonneg"),
        sa.CheckConstraint("cumulative_drawdown_pct >= 0", name="ck_drs_cum_dd_nonneg"),
        sa.CheckConstraint(
            "risk_status IN ('within_limits', 'daily_loss_breached', 'max_drawdown_breached', 'kill_switch_engaged')",
            name="ck_drs_risk_status",
        ),
        sa.CheckConstraint("orders_count >= 0", name="ck_drs_orders_nonneg"),
    )
    op.create_index("ix_drs_account_id", "daily_risk_sessions", ["account_id"])
    op.create_index("ix_drs_account_date", "daily_risk_sessions", ["account_id", "session_date"])

    op.create_table(
        "daily_risk_position_baselines",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("session_id", sa.String(length=36), nullable=False),
        sa.Column("position_id", sa.String(length=36), nullable=False),
        sa.Column("instrument_id", sa.String(length=36), nullable=False),
        sa.Column("start_quantity", sa.Integer(), nullable=False),
        sa.Column("start_mark_price", PRICE_NUMERIC, nullable=False),
        sa.Column("start_market_value", MONEY_NUMERIC, nullable=False),
        sa.Column("created_at", UTCDateTime(), nullable=False),
        sa.ForeignKeyConstraint(["session_id"], ["daily_risk_sessions.id"]),
        sa.ForeignKeyConstraint(["position_id"], ["positions.id"]),
        sa.ForeignKeyConstraint(["instrument_id"], ["instruments.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("session_id", "position_id", name="uq_drpb_session_position"),
        sa.CheckConstraint("start_quantity > 0", name="ck_drpb_qty_pos"),
        sa.CheckConstraint("start_mark_price > 0", name="ck_drpb_mark_pos"),
        sa.CheckConstraint("start_market_value >= 0", name="ck_drpb_mv_nonneg"),
    )
    op.create_index("ix_drpb_session_id", "daily_risk_position_baselines", ["session_id"])
    op.create_index("ix_drpb_position_id", "daily_risk_position_baselines", ["position_id"])


def downgrade() -> None:
    op.drop_index("ix_drpb_position_id", table_name="daily_risk_position_baselines")
    op.drop_index("ix_drpb_session_id", table_name="daily_risk_position_baselines")
    op.drop_table("daily_risk_position_baselines")

    op.drop_index("ix_drs_account_date", table_name="daily_risk_sessions")
    op.drop_index("ix_drs_account_id", table_name="daily_risk_sessions")
    op.drop_table("daily_risk_sessions")
