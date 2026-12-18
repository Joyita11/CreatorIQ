"""Add consent-based revenue sharing and synced KPI targets.

Revision ID: 0011_shared_revenue_kpis
Revises: 0010_collab_password_reset
"""
from alembic import op
import sqlalchemy as sa


revision = "0011_shared_revenue_kpis"
down_revision = "0010_collab_password_reset"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "workspace_access_grants",
        sa.Column("can_view_revenue", sa.Boolean(), server_default=sa.false(), nullable=False),
    )
    op.add_column(
        "workspace_invitations",
        sa.Column("can_view_revenue", sa.Boolean(), server_default=sa.false(), nullable=False),
    )
    op.create_table(
        "kpi_targets",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("workspace_id", sa.Integer(), nullable=False),
        sa.Column("created_by_user_id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("metric_key", sa.String(length=32), nullable=False),
        sa.Column("target_value", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("period", sa.String(length=16), nullable=False),
        sa.Column("currency", sa.String(length=3), server_default="INR", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.CheckConstraint("target_value > 0", name="ck_kpi_targets_positive_target"),
        sa.CheckConstraint("period IN ('weekly', 'monthly')", name="ck_kpi_targets_period"),
        sa.CheckConstraint("metric_key IN ('views', 'engagements', 'revenue_received')", name="ck_kpi_targets_metric"),
        sa.ForeignKeyConstraint(["workspace_id"], ["workspaces.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["created_by_user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_kpi_targets_id", "kpi_targets", ["id"])
    op.create_index("ix_kpi_targets_workspace_id", "kpi_targets", ["workspace_id"])


def downgrade():
    op.drop_index("ix_kpi_targets_workspace_id", table_name="kpi_targets")
    op.drop_index("ix_kpi_targets_id", table_name="kpi_targets")
    op.drop_table("kpi_targets")
    op.drop_column("workspace_invitations", "can_view_revenue")
    op.drop_column("workspace_access_grants", "can_view_revenue")
