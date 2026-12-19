"""Phase 4F additive quantitative research runs history table and instrument market_cap field.

Revision ID: 0004_phase4f_research_engine
Revises: 0003_phase4d_market_data_providers
Create Date: 2026-12-19 20:45:00
"""

from alembic import op
import sqlalchemy as sa

from app.models.tables import MONEY_NUMERIC, PRICE_NUMERIC, UTCDateTime

revision = "0004_phase4f_research_engine"
down_revision = "0003_phase4d_market_data_providers"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("instruments") as batch_op:
        batch_op.add_column(sa.Column("market_cap", MONEY_NUMERIC, nullable=True))
        batch_op.create_check_constraint(
            "ck_instruments_market_cap_nonneg",
            "market_cap IS NULL OR market_cap >= 0",
        )

    op.create_table(
        "research_runs",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("run_type", sa.String(length=24), nullable=False),
        sa.Column("strategy_code", sa.String(length=64), nullable=False, server_default=""),
        sa.Column("strategy_category", sa.String(length=48), nullable=False, server_default=""),
        sa.Column("universe_mode", sa.String(length=32), nullable=False, server_default="real_only"),
        sa.Column("symbols_json", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("benchmark_symbol", sa.String(length=48), nullable=True),
        sa.Column("timeframe", sa.String(length=8), nullable=False, server_default="1d"),
        sa.Column("start_date", sa.String(length=16), nullable=True),
        sa.Column("end_date", sa.String(length=16), nullable=True),
        sa.Column("initial_cash", MONEY_NUMERIC, nullable=False, server_default="1000000.00"),
        sa.Column("fee_bps", PRICE_NUMERIC, nullable=False, server_default="5.0000"),
        sa.Column("slippage_bps", PRICE_NUMERIC, nullable=False, server_default="5.0000"),
        sa.Column("parameters_json", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("status", sa.String(length=16), nullable=False, server_default="completed"),
        sa.Column("sample_sufficiency", sa.String(length=32), nullable=False, server_default="SUFFICIENT"),
        sa.Column("total_return_pct", MONEY_NUMERIC, nullable=True),
        sa.Column("cagr_pct", MONEY_NUMERIC, nullable=True),
        sa.Column("max_drawdown_pct", MONEY_NUMERIC, nullable=True),
        sa.Column("sharpe_ratio", PRICE_NUMERIC, nullable=True),
        sa.Column("sortino_ratio", PRICE_NUMERIC, nullable=True),
        sa.Column("win_rate_pct", MONEY_NUMERIC, nullable=True),
        sa.Column("profit_factor", PRICE_NUMERIC, nullable=True),
        sa.Column("trade_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("summary_json", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("created_at", UTCDateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.CheckConstraint(
            "run_type IN ('scanner', 'backtest', 'walk_forward', 'comparison')",
            name="ck_research_runs_type",
        ),
        sa.CheckConstraint("status IN ('completed', 'failed')", name="ck_research_runs_status"),
        sa.CheckConstraint("initial_cash > 0", name="ck_research_runs_initial_cash_pos"),
        sa.CheckConstraint("fee_bps >= 0 AND slippage_bps >= 0", name="ck_research_runs_costs_nonneg"),
        sa.CheckConstraint("trade_count >= 0", name="ck_research_runs_trade_count_nonneg"),
    )
    op.create_index("ix_research_runs_type_created", "research_runs", ["run_type", "created_at"])


def downgrade() -> None:
    op.drop_index("ix_research_runs_type_created", table_name="research_runs")
    op.drop_table("research_runs")
    with op.batch_alter_table("instruments") as batch_op:
        batch_op.drop_constraint("ck_instruments_market_cap_nonneg", type_="check")
        batch_op.drop_column("market_cap")
