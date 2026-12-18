from datetime import datetime, timedelta, timezone

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.models import (
    AudienceBreakdownSnapshot,
    ChannelMetricSnapshot,
    ContentItem,
    ContentMetricSnapshot,
    Notification,
    ReportRun,
    SocialAccount,
    SyncRun,
)


def purge_expired_youtube_data(db: Session) -> None:
    """Retain authorized analytics while access is actively revalidated.

    YouTube Analytics reports can support long-range history. If an account has
    not completed a successful sync for 30 days, purge its stored analytics;
    stale resource metadata is also removed after 30 days unless refreshed.
    """
    now = datetime.now(timezone.utc)
    datetime_cutoff = now - timedelta(days=30)
    stale_youtube_accounts = select(SocialAccount.id).where(
        SocialAccount.platform == "youtube",
        (SocialAccount.last_synced_at.is_(None)) | (SocialAccount.last_synced_at < datetime_cutoff),
    )
    db.execute(
        delete(ChannelMetricSnapshot).where(
            ChannelMetricSnapshot.social_account_id.in_(stale_youtube_accounts),
        )
    )
    db.execute(
        delete(AudienceBreakdownSnapshot).where(
            AudienceBreakdownSnapshot.social_account_id.in_(stale_youtube_accounts),
        )
    )
    youtube_accounts = select(SocialAccount.id).where(SocialAccount.platform == "youtube")
    stale_content = select(ContentItem.id).where(
        ContentItem.social_account_id.in_(youtube_accounts),
        ContentItem.metadata_refreshed_at < datetime_cutoff,
    )
    db.execute(delete(ContentMetricSnapshot).where(ContentMetricSnapshot.content_item_id.in_(stale_content)))
    db.execute(
        delete(ContentItem).where(
            ContentItem.social_account_id.in_(youtube_accounts),
            ContentItem.metadata_refreshed_at < datetime_cutoff,
        )
    )
    db.execute(delete(SyncRun).where(SyncRun.social_account_id.in_(youtube_accounts), SyncRun.started_at < datetime_cutoff))


def purge_expired_workspace_activity(db: Session) -> None:
    """Limit how long generated exports and notification history are retained."""
    now = datetime.now(timezone.utc)
    db.execute(delete(ReportRun).where(ReportRun.created_at < now - timedelta(days=90)))
    db.execute(delete(Notification).where(Notification.created_at < now - timedelta(days=180)))
