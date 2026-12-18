"""Enable revenue sharing on existing approved marketing analytics grants.

Revision ID: 0013_marketing_revenue_sync
Revises: 0012_remove_kpi_monitoring
"""
from alembic import op
import sqlalchemy as sa


revision = "0013_marketing_revenue_sync"
down_revision = "0012_remove_kpi_monitoring"
branch_labels = None
depends_on = None


def upgrade():
    grants = sa.table(
        "workspace_access_grants",
        sa.column("creator_workspace_id", sa.Integer()),
        sa.column("recipient_workspace_id", sa.Integer()),
        sa.column("can_view_analytics", sa.Boolean()),
        sa.column("can_view_revenue", sa.Boolean()),
    )
    workspaces = sa.table(
        "workspaces",
        sa.column("id", sa.Integer()),
        sa.column("workspace_type", sa.String()),
    )
    creators = sa.select(workspaces.c.id).where(workspaces.c.workspace_type == "creator")
    marketing = sa.select(workspaces.c.id).where(workspaces.c.workspace_type == "marketing")
    op.execute(
        grants.update()
        .where(
            grants.c.can_view_analytics.is_(True),
            grants.c.creator_workspace_id.in_(creators),
            grants.c.recipient_workspace_id.in_(marketing),
        )
        .values(can_view_revenue=True)
    )
    invitations = sa.table(
        "workspace_invitations",
        sa.column("workspace_id", sa.Integer()),
        sa.column("recipient_workspace_id", sa.Integer()),
        sa.column("invitation_type", sa.String()),
        sa.column("can_view_revenue", sa.Boolean()),
    )
    op.execute(
        invitations.update()
        .where(
            invitations.c.invitation_type == "creator_access",
            invitations.c.workspace_id.in_(marketing),
        )
        .values(can_view_revenue=True)
    )
    op.execute(
        invitations.update()
        .where(
            invitations.c.invitation_type == "creator_share",
            invitations.c.recipient_workspace_id.in_(marketing),
        )
        .values(can_view_revenue=True)
    )


def downgrade():
    # Do not revoke sharing during downgrade; a creator may have changed this setting afterward.
    pass
