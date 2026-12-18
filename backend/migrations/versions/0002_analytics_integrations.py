"""Add platform connections and analytics snapshots.

Revision ID: 0002_analytics_integrations
Revises: 0001_initial_schema
"""
from alembic import op
import sqlalchemy as sa


revision = "0002_analytics_integrations"
down_revision = "0001_initial_schema"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "social_accounts",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("platform", sa.String(length=32), nullable=False),
        sa.Column("external_account_id", sa.String(length=128), nullable=False),
        sa.Column("display_name", sa.String(length=200), nullable=False),
        sa.Column("handle", sa.String(length=200), nullable=True),
        sa.Column("avatar_url", sa.String(length=1000), nullable=True),
        sa.Column("access_token_encrypted", sa.Text(), nullable=False),
        sa.Column("refresh_token_encrypted", sa.Text(), nullable=True),
        sa.Column("access_token_expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("scopes", sa.JSON(), nullable=False),
        sa.Column("last_synced_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", "platform", "external_account_id"),
    )
    op.create_index("ix_social_accounts_id", "social_accounts", ["id"])
    op.create_index("ix_social_accounts_user_id", "social_accounts", ["user_id"])

    op.create_table(
        "oauth_states",
        sa.Column("state", sa.String(length=128), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("platform", sa.String(length=32), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("consumed_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("state"),
    )
    op.create_index("ix_oauth_states_user_id", "oauth_states", ["user_id"])

    op.create_table(
        "content_items",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("social_account_id", sa.Integer(), nullable=False),
        sa.Column("external_content_id", sa.String(length=128), nullable=False),
        sa.Column("title", sa.String(length=500), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("url", sa.String(length=1000), nullable=False),
        sa.Column("thumbnail_url", sa.String(length=1000), nullable=True),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("duration_seconds", sa.Integer(), nullable=True),
        sa.Column("content_type", sa.String(length=40), nullable=False),
        sa.Column("tags", sa.JSON(), nullable=False),
        sa.Column("metadata_refreshed_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["social_account_id"], ["social_accounts.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("social_account_id", "external_content_id"),
    )
    op.create_index("ix_content_items_id", "content_items", ["id"])
    op.create_index("ix_content_items_social_account_id", "content_items", ["social_account_id"])

    op.create_table(
        "channel_metric_snapshots",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("social_account_id", sa.Integer(), nullable=False),
        sa.Column("metric_date", sa.Date(), nullable=False),
        sa.Column("views", sa.Integer(), nullable=True),
        sa.Column("likes", sa.Integer(), nullable=True),
        sa.Column("comments", sa.Integer(), nullable=True),
        sa.Column("shares", sa.Integer(), nullable=True),
        sa.Column("estimated_minutes_watched", sa.Float(), nullable=True),
        sa.Column("average_view_duration_seconds", sa.Float(), nullable=True),
        sa.Column("average_view_percentage", sa.Float(), nullable=True),
        sa.Column("subscribers_gained", sa.Integer(), nullable=True),
        sa.Column("subscribers_lost", sa.Integer(), nullable=True),
        sa.Column("subscriber_count", sa.Integer(), nullable=True),
        sa.ForeignKeyConstraint(["social_account_id"], ["social_accounts.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("social_account_id", "metric_date"),
    )
    op.create_index("ix_channel_metric_snapshots_id", "channel_metric_snapshots", ["id"])
    op.create_index("ix_channel_metric_snapshots_social_account_id", "channel_metric_snapshots", ["social_account_id"])
    op.create_index("ix_channel_metric_snapshots_metric_date", "channel_metric_snapshots", ["metric_date"])

    op.create_table(
        "content_metric_snapshots",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("content_item_id", sa.Integer(), nullable=False),
        sa.Column("snapshot_date", sa.Date(), nullable=False),
        sa.Column("range_days", sa.Integer(), nullable=False),
        sa.Column("range_start_date", sa.Date(), nullable=False),
        sa.Column("range_end_date", sa.Date(), nullable=False),
        sa.Column("views", sa.Integer(), nullable=True),
        sa.Column("likes", sa.Integer(), nullable=True),
        sa.Column("comments", sa.Integer(), nullable=True),
        sa.Column("shares", sa.Integer(), nullable=True),
        sa.Column("estimated_minutes_watched", sa.Float(), nullable=True),
        sa.Column("average_view_duration_seconds", sa.Float(), nullable=True),
        sa.Column("average_view_percentage", sa.Float(), nullable=True),
        sa.ForeignKeyConstraint(["content_item_id"], ["content_items.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("content_item_id", "snapshot_date", "range_days"),
    )
    op.create_index("ix_content_metric_snapshots_id", "content_metric_snapshots", ["id"])
    op.create_index("ix_content_metric_snapshots_content_item_id", "content_metric_snapshots", ["content_item_id"])
    op.create_index("ix_content_metric_snapshots_snapshot_date", "content_metric_snapshots", ["snapshot_date"])

    op.create_table(
        "audience_breakdown_snapshots",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("social_account_id", sa.Integer(), nullable=False),
        sa.Column("snapshot_date", sa.Date(), nullable=False),
        sa.Column("range_days", sa.Integer(), nullable=False),
        sa.Column("category", sa.String(length=32), nullable=False),
        sa.Column("segment", sa.String(length=128), nullable=False),
        sa.Column("views", sa.Integer(), nullable=True),
        sa.Column("viewer_percentage", sa.Float(), nullable=True),
        sa.ForeignKeyConstraint(["social_account_id"], ["social_accounts.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("social_account_id", "snapshot_date", "range_days", "category", "segment"),
    )
    op.create_index("ix_audience_breakdown_snapshots_id", "audience_breakdown_snapshots", ["id"])
    op.create_index("ix_audience_breakdown_snapshots_social_account_id", "audience_breakdown_snapshots", ["social_account_id"])
    op.create_index("ix_audience_breakdown_snapshots_snapshot_date", "audience_breakdown_snapshots", ["snapshot_date"])

    op.create_table(
        "sync_runs",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("social_account_id", sa.Integer(), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("content_count", sa.Integer(), nullable=False),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(["social_account_id"], ["social_accounts.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_sync_runs_id", "sync_runs", ["id"])
    op.create_index("ix_sync_runs_social_account_id", "sync_runs", ["social_account_id"])


def downgrade():
    op.drop_index("ix_sync_runs_social_account_id", table_name="sync_runs")
    op.drop_index("ix_sync_runs_id", table_name="sync_runs")
    op.drop_table("sync_runs")
    op.drop_index("ix_audience_breakdown_snapshots_snapshot_date", table_name="audience_breakdown_snapshots")
    op.drop_index("ix_audience_breakdown_snapshots_social_account_id", table_name="audience_breakdown_snapshots")
    op.drop_index("ix_audience_breakdown_snapshots_id", table_name="audience_breakdown_snapshots")
    op.drop_table("audience_breakdown_snapshots")
    op.drop_index("ix_content_metric_snapshots_snapshot_date", table_name="content_metric_snapshots")
    op.drop_index("ix_content_metric_snapshots_content_item_id", table_name="content_metric_snapshots")
    op.drop_index("ix_content_metric_snapshots_id", table_name="content_metric_snapshots")
    op.drop_table("content_metric_snapshots")
    op.drop_index("ix_channel_metric_snapshots_metric_date", table_name="channel_metric_snapshots")
    op.drop_index("ix_channel_metric_snapshots_social_account_id", table_name="channel_metric_snapshots")
    op.drop_index("ix_channel_metric_snapshots_id", table_name="channel_metric_snapshots")
    op.drop_table("channel_metric_snapshots")
    op.drop_index("ix_content_items_social_account_id", table_name="content_items")
    op.drop_index("ix_content_items_id", table_name="content_items")
    op.drop_table("content_items")
    op.drop_index("ix_oauth_states_user_id", table_name="oauth_states")
    op.drop_table("oauth_states")
    op.drop_index("ix_social_accounts_user_id", table_name="social_accounts")
    op.drop_index("ix_social_accounts_id", table_name="social_accounts")
    op.drop_table("social_accounts")
