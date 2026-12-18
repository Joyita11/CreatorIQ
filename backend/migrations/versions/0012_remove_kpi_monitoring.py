"""Remove KPI monitoring and its saved targets.

Revision ID: 0012_remove_kpi_monitoring
Revises: 0011_shared_revenue_kpis
"""
from alembic import op
import sqlalchemy as sa


revision = "0012_remove_kpi_monitoring"
down_revision = "0011_shared_revenue_kpis"
branch_labels = None
depends_on = None


def upgrade():
    op.drop_index("ix_kpi_targets_workspace_id", table_name="kpi_targets")
    op.drop_index("ix_kpi_targets_id", table_name="kpi_targets")
    op.drop_table("kpi_targets")


def downgrade():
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
