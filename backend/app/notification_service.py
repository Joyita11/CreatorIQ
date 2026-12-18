from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Notification, WorkspaceMembership


def add_notification(
    db: Session,
    user_id: int,
    category: str,
    title: str,
    message: str,
    href: str | None = None,
    workspace_id: int | None = None,
    dedupe_key: str | None = None,
) -> Notification | None:
    if dedupe_key and db.scalar(select(Notification.id).where(Notification.dedupe_key == dedupe_key)):
        return None
    notification = Notification(
        user_id=user_id,
        workspace_id=workspace_id,
        category=category,
        title=title,
        message=message,
        href=href,
        dedupe_key=dedupe_key,
    )
    db.add(notification)
    return notification


def notify_workspace(
    db: Session,
    workspace_id: int,
    category: str,
    title: str,
    message: str,
    href: str | None = None,
    dedupe_key: str | None = None,
) -> None:
    member_ids = db.scalars(
        select(WorkspaceMembership.user_id).where(WorkspaceMembership.workspace_id == workspace_id)
    ).all()
    for user_id in member_ids:
        add_notification(
            db,
            user_id,
            category,
            title,
            message,
            href=href,
            workspace_id=workspace_id,
            dedupe_key=f"{dedupe_key}:{user_id}" if dedupe_key else None,
        )


def notification_view(item: Notification) -> dict:
    return {
        "id": item.id,
        "category": item.category,
        "title": item.title,
        "message": item.message,
        "href": item.href,
        "created_at": item.created_at.isoformat() if item.created_at else None,
        "read_at": item.read_at.isoformat() if item.read_at else None,
        "is_read": item.read_at is not None,
    }


def mark_read(item: Notification) -> None:
    if item.read_at is None:
        item.read_at = datetime.now(timezone.utc)
