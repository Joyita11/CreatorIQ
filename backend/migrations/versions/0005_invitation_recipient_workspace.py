"""Bind creator-share invitations to one organization workspace.

Revision ID: 0005_invitation_recipient_workspace
Revises: 0004_workspaces_and_access
"""
from alembic import op
import sqlalchemy as sa


revision = "0005_invitation_recipient_workspace"
down_revision = "0004_workspaces_and_access"
branch_labels = None
depends_on = None


def upgrade():
    bind = op.get_bind()
    columns = {column["name"] for column in sa.inspect(bind).get_columns("workspace_invitations")}
    if "recipient_workspace_id" not in columns:
        if bind.dialect.name == "sqlite":
            op.execute(
                "ALTER TABLE workspace_invitations ADD COLUMN recipient_workspace_id INTEGER "
                "REFERENCES workspaces(id) ON DELETE CASCADE"
            )
        else:
            op.add_column(
                "workspace_invitations",
                sa.Column(
                    "recipient_workspace_id",
                    sa.Integer(),
                    sa.ForeignKey("workspaces.id", ondelete="CASCADE"),
                    nullable=True,
                ),
            )
    indexes = sa.inspect(bind).get_indexes("workspace_invitations")
    if not any(index["name"] == "ix_workspace_invitations_recipient_workspace_id" for index in indexes):
        op.create_index(
            "ix_workspace_invitations_recipient_workspace_id",
            "workspace_invitations",
            ["recipient_workspace_id"],
        )


def downgrade():
    op.drop_index("ix_workspace_invitations_recipient_workspace_id", table_name="workspace_invitations")
    op.drop_column("workspace_invitations", "recipient_workspace_id")
