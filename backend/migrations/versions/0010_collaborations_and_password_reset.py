"""Add sponsorship collaborations and expiring password reset tokens.

Revision ID: 0010_collab_password_reset
Revises: 0009_milestone_3
"""
from alembic import op
import sqlalchemy as sa


revision = "0010_collab_password_reset"
down_revision = "0009_milestone_3"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "password_reset_tokens",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("token_hash", sa.String(length=64), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("used_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("token_hash"),
    )
    op.create_index("ix_password_reset_tokens_id", "password_reset_tokens", ["id"])
    op.create_index("ix_password_reset_tokens_user_id", "password_reset_tokens", ["user_id"])
    op.create_index("ix_password_reset_tokens_expires_at", "password_reset_tokens", ["expires_at"])

    op.create_table(
        "sponsorship_deals",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("partner_workspace_id", sa.Integer(), nullable=False),
        sa.Column("creator_workspace_id", sa.Integer(), nullable=False),
        sa.Column("created_by_user_id", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(length=160), nullable=False),
        sa.Column("brand_name", sa.String(length=160), nullable=False),
        sa.Column("campaign_name", sa.String(length=160), nullable=True),
        sa.Column("deliverables", sa.Text(), nullable=False),
        sa.Column("compensation", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("currency", sa.String(length=3), server_default="INR", nullable=False),
        sa.Column("due_date", sa.Date(), nullable=True),
        sa.Column("status", sa.String(length=24), server_default="proposed", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.CheckConstraint("compensation > 0", name="ck_sponsorship_deals_positive_compensation"),
        sa.CheckConstraint("status IN ('proposed', 'accepted', 'declined', 'in_progress', 'completed', 'cancelled')", name="ck_sponsorship_deals_status"),
        sa.ForeignKeyConstraint(["partner_workspace_id"], ["workspaces.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["creator_workspace_id"], ["workspaces.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["created_by_user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_sponsorship_deals_id", "sponsorship_deals", ["id"])
    op.create_index("ix_sponsorship_deals_partner_workspace_id", "sponsorship_deals", ["partner_workspace_id"])
    op.create_index("ix_sponsorship_deals_creator_workspace_id", "sponsorship_deals", ["creator_workspace_id"])
    op.create_index("ix_sponsorship_deals_status", "sponsorship_deals", ["status"])


def downgrade():
    op.drop_index("ix_sponsorship_deals_status", table_name="sponsorship_deals")
    op.drop_index("ix_sponsorship_deals_creator_workspace_id", table_name="sponsorship_deals")
    op.drop_index("ix_sponsorship_deals_partner_workspace_id", table_name="sponsorship_deals")
    op.drop_index("ix_sponsorship_deals_id", table_name="sponsorship_deals")
    op.drop_table("sponsorship_deals")
    op.drop_index("ix_password_reset_tokens_expires_at", table_name="password_reset_tokens")
    op.drop_index("ix_password_reset_tokens_user_id", table_name="password_reset_tokens")
    op.drop_index("ix_password_reset_tokens_id", table_name="password_reset_tokens")
    op.drop_table("password_reset_tokens")
