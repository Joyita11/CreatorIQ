"""Merge viewer memberships into the analyst role.

Revision ID: 0008_merge_analyst_viewer
Revises: 0007_platform_metric_fields
"""
from alembic import op
import sqlalchemy as sa


revision = "0008_merge_analyst_viewer"
down_revision = "0007_platform_metric_fields"
branch_labels = None
depends_on = None


def upgrade():
    connection = op.get_bind()
    connection.execute(
        sa.text("UPDATE workspace_memberships SET role = 'analyst' WHERE role = 'viewer'")
    )
    connection.execute(
        sa.text("UPDATE workspace_invitations SET member_role = 'analyst' WHERE member_role = 'viewer'")
    )


def downgrade():
    # The former distinction cannot be reconstructed after viewer rows are merged.
    pass
