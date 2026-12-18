"""Add workspace-scoped marketing campaigns and selected creator posts.

Revision ID: 0006_marketing_campaigns
Revises: 0005_invitation_recipient_workspace
"""
from alembic import op
import sqlalchemy as sa


revision = "0006_marketing_campaigns"
down_revision = "0005_invitation_recipient_workspace"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "marketing_campaigns",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("workspace_id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("brand", sa.String(length=160), nullable=True),
        sa.Column("objective", sa.Text(), nullable=True),
        sa.Column("starts_on", sa.Date(), nullable=True),
        sa.Column("ends_on", sa.Date(), nullable=True),
        sa.Column("created_by_user_id", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.ForeignKeyConstraint(["created_by_user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["workspace_id"], ["workspaces.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_marketing_campaigns_id", "marketing_campaigns", ["id"])
    op.create_index("ix_marketing_campaigns_workspace_id", "marketing_campaigns", ["workspace_id"])

    op.create_table(
        "campaign_contents",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("campaign_id", sa.Integer(), nullable=False),
        sa.Column("content_item_id", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["campaign_id"], ["marketing_campaigns.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["content_item_id"], ["content_items.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("campaign_id", "content_item_id"),
    )
    op.create_index("ix_campaign_contents_id", "campaign_contents", ["id"])
    op.create_index("ix_campaign_contents_campaign_id", "campaign_contents", ["campaign_id"])
    op.create_index("ix_campaign_contents_content_item_id", "campaign_contents", ["content_item_id"])


def downgrade():
    op.drop_index("ix_campaign_contents_content_item_id", table_name="campaign_contents")
    op.drop_index("ix_campaign_contents_campaign_id", table_name="campaign_contents")
    op.drop_index("ix_campaign_contents_id", table_name="campaign_contents")
    op.drop_table("campaign_contents")
    op.drop_index("ix_marketing_campaigns_workspace_id", table_name="marketing_campaigns")
    op.drop_index("ix_marketing_campaigns_id", table_name="marketing_campaigns")
    op.drop_table("marketing_campaigns")
