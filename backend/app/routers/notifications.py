from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import or_, select, update
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_current_user
from app.models import Notification, User
from app.notification_service import mark_read, notification_view
from app.workspace_access import ActiveWorkspace, get_active_workspace


router = APIRouter(prefix="/notifications", tags=["notifications"])


def _visible_notifications(user_id: int, workspace_id: int):
    return select(Notification).where(
        Notification.user_id == user_id,
        or_(Notification.workspace_id == workspace_id, Notification.workspace_id.is_(None)),
    )


@router.get("")
def list_notifications(
    user: User = Depends(get_current_user),
    active: ActiveWorkspace = Depends(get_active_workspace),
    db: Session = Depends(get_db),
):
    items = db.scalars(
        _visible_notifications(user.id, active.workspace.id)
        .order_by(Notification.created_at.desc(), Notification.id.desc())
        .limit(100)
    ).all()
    return {
        "unread_count": sum(item.read_at is None for item in items),
        "items": [notification_view(item) for item in items],
    }


@router.patch("/read-all")
def read_all_notifications(
    user: User = Depends(get_current_user),
    active: ActiveWorkspace = Depends(get_active_workspace),
    db: Session = Depends(get_db),
):
    result = db.execute(
        update(Notification)
        .where(
            Notification.user_id == user.id,
            Notification.read_at.is_(None),
            or_(Notification.workspace_id == active.workspace.id, Notification.workspace_id.is_(None)),
        )
        .values(read_at=datetime.now(timezone.utc))
    )
    db.commit()
    return {"updated": result.rowcount or 0}


@router.patch("/{notification_id}/read")
def read_notification(
    notification_id: int,
    user: User = Depends(get_current_user),
    active: ActiveWorkspace = Depends(get_active_workspace),
    db: Session = Depends(get_db),
):
    item = db.scalar(_visible_notifications(user.id, active.workspace.id).where(Notification.id == notification_id))
    if item is None:
        raise HTTPException(status_code=404, detail="Notification not found.")
    mark_read(item)
    db.commit()
    db.refresh(item)
    return notification_view(item)
