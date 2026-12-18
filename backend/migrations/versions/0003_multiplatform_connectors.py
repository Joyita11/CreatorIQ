"""Add multi-provider OAuth and distinguish counters from period metrics.

Revision ID: 0003_multiplatform_connectors
Revises: 0002_analytics_integrations
"""
from alembic import op
import sqlalchemy as sa


revision = "0003_multiplatform_connectors"
down_revision = "0002_analytics_integrations"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("oauth_states", sa.Column("verifier_encrypted", sa.Text(), nullable=True))
    op.add_column(
        "channel_metric_snapshots",
        sa.Column("metric_basis", sa.String(length=24), nullable=False, server_default="period"),
    )
    op.add_column(
        "content_metric_snapshots",
        sa.Column("metric_basis", sa.String(length=24), nullable=False, server_default="period"),
    )


def downgrade():
    op.drop_column("content_metric_snapshots", "metric_basis")
    op.drop_column("channel_metric_snapshots", "metric_basis")
    op.drop_column("oauth_states", "verifier_encrypted")
