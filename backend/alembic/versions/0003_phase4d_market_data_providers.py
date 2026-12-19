"""Phase 4D additive NSE/BSE market-data provider tables and instrument metadata.

Revision ID: 0003_phase4d_market_data_providers
Revises: 0002_phase2_financial_types_and_constraints
Create Date: 2026-12-19 20:08:00
"""

from alembic import op
import sqlalchemy as sa

from app.models.tables import MONEY_NUMERIC, PRICE_NUMERIC, UTCDateTime

revision = "0003_phase4d_market_data_providers"
down_revision = "0002_phase2_financial_types_and_constraints"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("instruments") as batch_op:
        batch_op.add_column(sa.Column("sector", sa.String(length=100), nullable=True))
        batch_op.add_column(sa.Column("isin", sa.String(length=20), nullable=True))
        batch_op.add_column(
            sa.Column("lot_size", sa.Integer(), nullable=False, server_default="1")
        )
        batch_op.create_check_constraint("ck_instruments_lot_size_pos", "lot_size >= 1")

    op.create_table(
        "instrument_symbol_mappings",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("instrument_id", sa.String(length=36), nullable=False),
        sa.Column("provider", sa.String(length=32), nullable=False),
        sa.Column("exchange", sa.String(length=16), nullable=False),
        sa.Column("provider_symbol", sa.String(length=64), nullable=False),
        sa.Column("provider_token", sa.String(length=64), nullable=True),
        sa.Column("created_at", UTCDateTime(), nullable=False),
        sa.Column("updated_at", UTCDateTime(), nullable=False),
        sa.ForeignKeyConstraint(["instrument_id"], ["instruments.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("instrument_id", "provider", name="uq_mapping_inst_provider"),
        sa.UniqueConstraint(
            "provider",
            "exchange",
            "provider_symbol",
            name="uq_mapping_provider_symbol",
        ),
    )
    op.create_index(
        op.f("ix_instrument_symbol_mappings_instrument_id"),
        "instrument_symbol_mappings",
        ["instrument_id"],
        unique=False,
    )

    op.create_table(
        "corporate_actions",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("instrument_id", sa.String(length=36), nullable=False),
        sa.Column("action_type", sa.String(length=24), nullable=False),
        sa.Column("ex_date", sa.Date(), nullable=False),
        sa.Column("ratio_numerator", PRICE_NUMERIC, nullable=True),
        sa.Column("ratio_denominator", PRICE_NUMERIC, nullable=True),
        sa.Column("cash_amount", MONEY_NUMERIC, nullable=True),
        sa.Column("source", sa.String(length=64), nullable=False),
        sa.Column("notes", sa.Text(), nullable=False),
        sa.Column("created_at", UTCDateTime(), nullable=False),
        sa.CheckConstraint(
            "action_type IN ('dividend', 'split', 'bonus', 'rights', 'merger', 'other')",
            name="ck_corporate_actions_type",
        ),
        sa.ForeignKeyConstraint(["instrument_id"], ["instruments.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "instrument_id",
            "action_type",
            "ex_date",
            "source",
            name="uq_corporate_action_identity",
        ),
    )
    op.create_index(
        op.f("ix_corporate_actions_instrument_id"),
        "corporate_actions",
        ["instrument_id"],
        unique=False,
    )

    op.create_table(
        "market_data_ingestion_logs",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("provider", sa.String(length=32), nullable=False),
        sa.Column("instrument_id", sa.String(length=36), nullable=True),
        sa.Column("symbol", sa.String(length=32), nullable=False),
        sa.Column("exchange", sa.String(length=16), nullable=False),
        sa.Column("timeframe", sa.String(length=8), nullable=False),
        sa.Column("provenance", sa.String(length=32), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("bars_fetched", sa.Integer(), nullable=False),
        sa.Column("bars_inserted", sa.Integer(), nullable=False),
        sa.Column("bars_skipped_duplicate", sa.Integer(), nullable=False),
        sa.Column("missing_sessions_count", sa.Integer(), nullable=False),
        sa.Column("invalid_bars_count", sa.Integer(), nullable=False),
        sa.Column("error_message", sa.Text(), nullable=False),
        sa.Column("created_at", UTCDateTime(), nullable=False),
        sa.CheckConstraint(
            "provenance IN ('synthetic_sample', 'historical_import', 'broker_feed')",
            name="ck_ingestion_logs_provenance",
        ),
        sa.CheckConstraint(
            "status IN ('success', 'partial', 'rejected', 'failed')",
            name="ck_ingestion_logs_status",
        ),
        sa.CheckConstraint("bars_fetched >= 0", name="ck_ingestion_logs_fetched_nonneg"),
        sa.CheckConstraint("bars_inserted >= 0", name="ck_ingestion_logs_inserted_nonneg"),
        sa.CheckConstraint("bars_skipped_duplicate >= 0", name="ck_ingestion_logs_dup_nonneg"),
        sa.CheckConstraint("missing_sessions_count >= 0", name="ck_ingestion_logs_miss_nonneg"),
        sa.CheckConstraint("invalid_bars_count >= 0", name="ck_ingestion_logs_inv_nonneg"),
        sa.ForeignKeyConstraint(["instrument_id"], ["instruments.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_market_data_ingestion_logs_instrument_id"),
        "market_data_ingestion_logs",
        ["instrument_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_market_data_ingestion_logs_provider"),
        "market_data_ingestion_logs",
        ["provider"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_market_data_ingestion_logs_provider"), table_name="market_data_ingestion_logs")
    op.drop_index(op.f("ix_market_data_ingestion_logs_instrument_id"), table_name="market_data_ingestion_logs")
    op.drop_table("market_data_ingestion_logs")

    op.drop_index(op.f("ix_corporate_actions_instrument_id"), table_name="corporate_actions")
    op.drop_table("corporate_actions")

    op.drop_index(op.f("ix_instrument_symbol_mappings_instrument_id"), table_name="instrument_symbol_mappings")
    op.drop_table("instrument_symbol_mappings")

    with op.batch_alter_table("instruments") as batch_op:
        batch_op.drop_constraint("ck_instruments_lot_size_pos", type_="check")
        batch_op.drop_column("lot_size")
        batch_op.drop_column("isin")
        batch_op.drop_column("sector")
