"""Add platform-specific views, impressions, reach, and saves counters.

Revision ID: 0007_platform_metric_fields
Revises: 0006_marketing_campaigns
"""
from alembic import op
import sqlalchemy as sa


revision = "0007_platform_metric_fields"
down_revision = "0006_marketing_campaigns"
branch_labels = None
depends_on = None


def upgrade():
    for table in ("channel_metric_snapshots", "content_metric_snapshots"):
        op.add_column(table, sa.Column("impressions", sa.Integer(), nullable=True))
        op.add_column(table, sa.Column("reach", sa.Integer(), nullable=True))
        op.add_column(table, sa.Column("saves", sa.Integer(), nullable=True))


def downgrade():
    for table in ("content_metric_snapshots", "channel_metric_snapshots"):
        op.drop_column(table, "saves")
        op.drop_column(table, "reach")
        op.drop_column(table, "impressions")
