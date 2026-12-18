"""Add workspaces, memberships, creator sharing, and scoped social accounts.

Revision ID: 0004_workspaces_and_access
Revises: 0003_multiplatform_connectors
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect


revision = "0004_workspaces_and_access"
down_revision = "0003_multiplatform_connectors"
branch_labels = None
depends_on = None


def _ensure_index(bind, table_name, index_name, columns):
    indexes = inspect(bind).get_indexes(table_name)
    if not any(index["name"] == index_name for index in indexes):
        op.create_index(index_name, table_name, columns)


def upgrade():
    bind = op.get_bind()
    tables = set(inspect(bind).get_table_names())

    if "workspaces" not in tables:
        op.create_table(
            "workspaces",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("name", sa.String(length=160), nullable=False),
            sa.Column("workspace_type", sa.String(length=24), nullable=False),
            sa.Column("owner_user_id", sa.Integer(), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.ForeignKeyConstraint(["owner_user_id"], ["users.id"], ondelete="CASCADE"),
            sa.PrimaryKeyConstraint("id"),
        )
    for index_name, columns in (
        ("ix_workspaces_id", ["id"]),
        ("ix_workspaces_workspace_type", ["workspace_type"]),
        ("ix_workspaces_owner_user_id", ["owner_user_id"]),
    ):
        _ensure_index(bind, "workspaces", index_name, columns)

    if "workspace_memberships" not in tables:
        op.create_table(
            "workspace_memberships",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("workspace_id", sa.Integer(), nullable=False),
            sa.Column("user_id", sa.Integer(), nullable=False),
            sa.Column("role", sa.String(length=24), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.ForeignKeyConstraint(["workspace_id"], ["workspaces.id"], ondelete="CASCADE"),
            sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
            sa.PrimaryKeyConstraint("id"),
            sa.UniqueConstraint("workspace_id", "user_id"),
        )
    for index_name, columns in (
        ("ix_workspace_memberships_id", ["id"]),
        ("ix_workspace_memberships_workspace_id", ["workspace_id"]),
        ("ix_workspace_memberships_user_id", ["user_id"]),
    ):
        _ensure_index(bind, "workspace_memberships", index_name, columns)

    if "workspace_access_grants" not in tables:
        op.create_table(
            "workspace_access_grants",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("creator_workspace_id", sa.Integer(), nullable=False),
            sa.Column("recipient_workspace_id", sa.Integer(), nullable=False),
            sa.Column("granted_by_user_id", sa.Integer(), nullable=False),
            sa.Column("can_view_analytics", sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column("can_sync", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.ForeignKeyConstraint(["creator_workspace_id"], ["workspaces.id"], ondelete="CASCADE"),
            sa.ForeignKeyConstraint(["recipient_workspace_id"], ["workspaces.id"], ondelete="CASCADE"),
            sa.ForeignKeyConstraint(["granted_by_user_id"], ["users.id"], ondelete="CASCADE"),
            sa.PrimaryKeyConstraint("id"),
            sa.UniqueConstraint("creator_workspace_id", "recipient_workspace_id"),
        )
    for index_name, columns in (
        ("ix_workspace_access_grants_id", ["id"]),
        ("ix_workspace_access_grants_creator_workspace_id", ["creator_workspace_id"]),
        ("ix_workspace_access_grants_recipient_workspace_id", ["recipient_workspace_id"]),
    ):
        _ensure_index(bind, "workspace_access_grants", index_name, columns)

    if "workspace_invitations" not in tables:
        op.create_table(
            "workspace_invitations",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("workspace_id", sa.Integer(), nullable=False),
            sa.Column("invited_email", sa.String(length=320), nullable=False),
            sa.Column("invitation_type", sa.String(length=24), nullable=False),
            sa.Column("member_role", sa.String(length=24), nullable=True),
            sa.Column("can_sync", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("token_hash", sa.String(length=64), nullable=False),
            sa.Column("created_by_user_id", sa.Integer(), nullable=False),
            sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("accepted_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("accepted_by_user_id", sa.Integer(), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.ForeignKeyConstraint(["workspace_id"], ["workspaces.id"], ondelete="CASCADE"),
            sa.ForeignKeyConstraint(["created_by_user_id"], ["users.id"], ondelete="CASCADE"),
            sa.ForeignKeyConstraint(["accepted_by_user_id"], ["users.id"], ondelete="SET NULL"),
            sa.PrimaryKeyConstraint("id"),
            sa.UniqueConstraint("token_hash"),
        )
    for index_name, columns in (
        ("ix_workspace_invitations_id", ["id"]),
        ("ix_workspace_invitations_workspace_id", ["workspace_id"]),
        ("ix_workspace_invitations_invited_email", ["invited_email"]),
    ):
        _ensure_index(bind, "workspace_invitations", index_name, columns)

    social_columns = {column["name"] for column in inspect(bind).get_columns("social_accounts")}
    if "workspace_id" not in social_columns:
        if bind.dialect.name == "sqlite":
            op.execute(
                "ALTER TABLE social_accounts ADD COLUMN workspace_id INTEGER "
                "REFERENCES workspaces(id) ON DELETE CASCADE"
            )
        else:
            op.add_column(
                "social_accounts",
                sa.Column("workspace_id", sa.Integer(), sa.ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=True),
            )
    _ensure_index(bind, "social_accounts", "ix_social_accounts_workspace_id", ["workspace_id"])

    oauth_columns = {column["name"] for column in inspect(bind).get_columns("oauth_states")}
    if "workspace_id" not in oauth_columns:
        if bind.dialect.name == "sqlite":
            op.execute(
                "ALTER TABLE oauth_states ADD COLUMN workspace_id INTEGER "
                "REFERENCES workspaces(id) ON DELETE CASCADE"
            )
        else:
            op.add_column(
                "oauth_states",
                sa.Column("workspace_id", sa.Integer(), sa.ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=True),
            )
    _ensure_index(bind, "oauth_states", "ix_oauth_states_workspace_id", ["workspace_id"])

    users_table = sa.table(
        "users",
        sa.column("id", sa.Integer()),
        sa.column("full_name", sa.String()),
        sa.column("role", sa.String()),
    )
    workspaces_table = sa.table(
        "workspaces",
        sa.column("id", sa.Integer()),
        sa.column("name", sa.String()),
        sa.column("workspace_type", sa.String()),
        sa.column("owner_user_id", sa.Integer()),
    )
    memberships_table = sa.table(
        "workspace_memberships",
        sa.column("workspace_id", sa.Integer()),
        sa.column("user_id", sa.Integer()),
        sa.column("role", sa.String()),
    )
    user_workspaces = {}
    for row in bind.execute(sa.select(users_table.c.id, users_table.c.full_name, users_table.c.role)):
        workspace_type = row.role if row.role in {"creator", "agency", "marketing"} else "creator"
        label = {"creator": "creator space", "agency": "agency workspace", "marketing": "marketing workspace"}[workspace_type]
        workspace_id = bind.execute(
            sa.select(workspaces_table.c.id)
            .where(workspaces_table.c.owner_user_id == row.id, workspaces_table.c.workspace_type == workspace_type)
            .order_by(workspaces_table.c.id.asc())
            .limit(1)
        ).scalar_one_or_none()
        if workspace_id is None:
            workspace_id = bind.execute(
                sa.insert(workspaces_table)
                .values(name=f"{row.full_name}'s {label}", workspace_type=workspace_type, owner_user_id=row.id)
                .returning(workspaces_table.c.id)
            ).scalar_one()
        existing_membership = bind.execute(
            sa.select(memberships_table.c.workspace_id).where(
                memberships_table.c.workspace_id == workspace_id,
                memberships_table.c.user_id == row.id,
            )
        ).scalar_one_or_none()
        if existing_membership is None:
            bind.execute(sa.insert(memberships_table).values(workspace_id=workspace_id, user_id=row.id, role="owner"))
        else:
            bind.execute(
                sa.update(memberships_table)
                .where(memberships_table.c.workspace_id == workspace_id, memberships_table.c.user_id == row.id)
                .values(role="owner")
            )
        user_workspaces[row.id] = workspace_id

    social_accounts = sa.table(
        "social_accounts",
        sa.column("user_id", sa.Integer()),
        sa.column("workspace_id", sa.Integer()),
    )
    for user_id, workspace_id in user_workspaces.items():
        bind.execute(
            sa.update(social_accounts)
            .where(social_accounts.c.user_id == user_id, social_accounts.c.workspace_id.is_(None))
            .values(workspace_id=workspace_id)
        )
    oauth_states = sa.table(
        "oauth_states",
        sa.column("user_id", sa.Integer()),
        sa.column("workspace_id", sa.Integer()),
    )
    for user_id, workspace_id in user_workspaces.items():
        bind.execute(
            sa.update(oauth_states)
            .where(oauth_states.c.user_id == user_id, oauth_states.c.workspace_id.is_(None))
            .values(workspace_id=workspace_id)
        )


def downgrade():
    op.drop_index("ix_oauth_states_workspace_id", table_name="oauth_states")
    op.drop_column("oauth_states", "workspace_id")
    op.drop_index("ix_social_accounts_workspace_id", table_name="social_accounts")
    op.drop_column("social_accounts", "workspace_id")
    op.drop_index("ix_workspace_invitations_invited_email", table_name="workspace_invitations")
    op.drop_index("ix_workspace_invitations_workspace_id", table_name="workspace_invitations")
    op.drop_index("ix_workspace_invitations_id", table_name="workspace_invitations")
    op.drop_table("workspace_invitations")
    op.drop_index("ix_workspace_access_grants_recipient_workspace_id", table_name="workspace_access_grants")
    op.drop_index("ix_workspace_access_grants_creator_workspace_id", table_name="workspace_access_grants")
    op.drop_index("ix_workspace_access_grants_id", table_name="workspace_access_grants")
    op.drop_table("workspace_access_grants")
    op.drop_index("ix_workspace_memberships_user_id", table_name="workspace_memberships")
    op.drop_index("ix_workspace_memberships_workspace_id", table_name="workspace_memberships")
    op.drop_index("ix_workspace_memberships_id", table_name="workspace_memberships")
    op.drop_table("workspace_memberships")
    op.drop_index("ix_workspaces_owner_user_id", table_name="workspaces")
    op.drop_index("ix_workspaces_workspace_type", table_name="workspaces")
    op.drop_index("ix_workspaces_id", table_name="workspaces")
    op.drop_table("workspaces")
