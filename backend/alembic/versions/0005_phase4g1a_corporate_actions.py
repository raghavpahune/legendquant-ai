"""Phase 4G-1A additive open-position continuity & corporate-action audit trail.

Revision ID: 0005_phase4g1a_corporate_actions
Revises: 0004_phase4f_research_engine
Create Date: 2026-12-19 22:15:00
"""

from alembic import op
import sqlalchemy as sa

from app.models.tables import ENTITLEMENT_NUMERIC, PRICE_NUMERIC, UTCDateTime

revision = "0005_phase4g1a_corporate_actions"
down_revision = "0004_phase4f_research_engine"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("positions") as batch_op:
        batch_op.add_column(sa.Column("original_quantity", sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column("original_average_price", PRICE_NUMERIC, nullable=True))
        batch_op.add_column(sa.Column("original_stop_price", PRICE_NUMERIC, nullable=True))
        batch_op.add_column(sa.Column("original_target_price", PRICE_NUMERIC, nullable=True))
        batch_op.add_column(
            sa.Column(
                "fractional_entitlement",
                ENTITLEMENT_NUMERIC,
                nullable=False,
                server_default="0.000000",
            )
        )
        batch_op.create_check_constraint(
            "ck_positions_frac_nonneg",
            "fractional_entitlement >= 0",
        )

    op.create_table(
        "position_corporate_actions",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("account_id", sa.String(length=36), nullable=False),
        sa.Column("position_id", sa.String(length=36), nullable=False),
        sa.Column("corporate_action_id", sa.String(length=36), nullable=False),
        sa.Column("action_type", sa.String(length=24), nullable=False),
        sa.Column("ex_date", sa.Date(), nullable=False),
        sa.Column("share_factor", ENTITLEMENT_NUMERIC, nullable=False),
        sa.Column("fractional_delta", ENTITLEMENT_NUMERIC, nullable=False),
        sa.Column("before_quantity", sa.Integer(), nullable=False),
        sa.Column("after_quantity", sa.Integer(), nullable=False),
        sa.Column("before_average_price", PRICE_NUMERIC, nullable=False),
        sa.Column("after_average_price", PRICE_NUMERIC, nullable=False),
        sa.Column("before_stop_price", PRICE_NUMERIC, nullable=False),
        sa.Column("after_stop_price", PRICE_NUMERIC, nullable=False),
        sa.Column("before_target_price", PRICE_NUMERIC, nullable=True),
        sa.Column("after_target_price", PRICE_NUMERIC, nullable=True),
        sa.Column("before_fractional_entitlement", ENTITLEMENT_NUMERIC, nullable=False),
        sa.Column("after_fractional_entitlement", ENTITLEMENT_NUMERIC, nullable=False),
        sa.Column("notes", sa.Text(), nullable=False, server_default=""),
        sa.Column("applied_at", UTCDateTime(), nullable=False),
        sa.ForeignKeyConstraint(["account_id"], ["accounts.id"]),
        sa.ForeignKeyConstraint(["position_id"], ["positions.id"]),
        sa.ForeignKeyConstraint(["corporate_action_id"], ["corporate_actions.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("position_id", "corporate_action_id", name="uq_pos_corp_action_once"),
        sa.CheckConstraint("before_quantity > 0", name="ck_pos_ca_before_qty"),
        sa.CheckConstraint("after_quantity > 0", name="ck_pos_ca_after_qty"),
        sa.CheckConstraint("share_factor > 0", name="ck_pos_ca_factor_pos"),
        sa.CheckConstraint("after_fractional_entitlement >= 0", name="ck_pos_ca_frac_nonneg"),
    )
    op.create_index("ix_pos_ca_account_id", "position_corporate_actions", ["account_id"])
    op.create_index("ix_pos_ca_position_id", "position_corporate_actions", ["position_id"])
    op.create_index("ix_pos_ca_corp_action_id", "position_corporate_actions", ["corporate_action_id"])


def downgrade() -> None:
    op.drop_index("ix_pos_ca_corp_action_id", table_name="position_corporate_actions")
    op.drop_index("ix_pos_ca_position_id", table_name="position_corporate_actions")
    op.drop_index("ix_pos_ca_account_id", table_name="position_corporate_actions")
    op.drop_table("position_corporate_actions")
    with op.batch_alter_table("positions") as batch_op:
        batch_op.drop_constraint("ck_positions_frac_nonneg", type_="check")
        batch_op.drop_column("fractional_entitlement")
        batch_op.drop_column("original_target_price")
        batch_op.drop_column("original_stop_price")
        batch_op.drop_column("original_average_price")
        batch_op.drop_column("original_quantity")
