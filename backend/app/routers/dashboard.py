from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.analytics_service import build_analytics_overview
from app.database import get_db
from app.dependencies import get_current_user
from app.models import User
from app.workspace_access import ActiveWorkspace, get_active_workspace


router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("/overview")
def dashboard_overview(
    days: int = Query(default=30, ge=7, le=1825),
    user: User = Depends(get_current_user),
    active: ActiveWorkspace = Depends(get_active_workspace),
    db: Session = Depends(get_db),
):
    """Return persisted account analytics. Empty connections are represented as empty data."""
    return build_analytics_overview(db, user, active, days)
