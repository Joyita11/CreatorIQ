from datetime import date
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_current_user
from app.models import SponsorshipDeal, User, Workspace, WorkspaceAccessGrant
from app.notification_service import notify_workspace
from app.workspace_access import ActiveWorkspace, get_active_workspace, require_workspace_manager


router = APIRouter(prefix="/collaborations", tags=["sponsorship collaborations"])
STATUSES = {"proposed", "accepted", "declined", "in_progress", "completed", "cancelled"}


class CollaborationCreate(BaseModel):
    creator_workspace_id: int
    title: str = Field(min_length=2, max_length=160)
    brand_name: str = Field(min_length=2, max_length=160)
    campaign_name: str | None = Field(default=None, max_length=160)
    deliverables: str = Field(min_length=2, max_length=3000)
    compensation: Decimal = Field(gt=0, max_digits=14, decimal_places=2)
    currency: str = Field(default="INR", min_length=3, max_length=3)
    due_date: date | None = None

    @field_validator("title", "brand_name", "deliverables")
    @classmethod
    def clean_text(cls, value: str) -> str:
        value = value.strip()
        if len(value) < 2:
            raise ValueError("Enter at least two characters.")
        return value

    @field_validator("currency")
    @classmethod
    def normalize_currency(cls, value: str) -> str:
        value = value.strip().upper()
        if len(value) != 3 or not value.isascii() or not value.isalpha():
            raise ValueError("Currency must be a three-letter code.")
        return value


class CollaborationUpdate(BaseModel):
    status: str

    @field_validator("status")
    @classmethod
    def validate_status(cls, value: str) -> str:
        if value not in STATUSES:
            raise ValueError("Choose a valid collaboration status.")
        return value


def _view(db: Session, deal: SponsorshipDeal, workspace_id: int) -> dict:
    other_id = deal.creator_workspace_id if workspace_id == deal.partner_workspace_id else deal.partner_workspace_id
    other = db.get(Workspace, other_id)
    return {
        "id": deal.id,
        "title": deal.title,
        "brand_name": deal.brand_name,
        "campaign_name": deal.campaign_name,
        "deliverables": deal.deliverables,
        "compensation": float(deal.compensation),
        "currency": deal.currency,
        "due_date": deal.due_date.isoformat() if deal.due_date else None,
        "status": deal.status,
        "partner_name": other.name if workspace_id == deal.creator_workspace_id and other else None,
        "creator_name": other.name if workspace_id == deal.partner_workspace_id and other else None,
        "created_at": deal.created_at.isoformat() if deal.created_at else None,
    }


@router.get("")
def list_collaborations(
    active: ActiveWorkspace = Depends(get_active_workspace),
    db: Session = Depends(get_db),
):
    workspace = active.workspace
    if workspace.workspace_type == "creator":
        query = select(SponsorshipDeal).where(SponsorshipDeal.creator_workspace_id == workspace.id)
        targets = []
    elif workspace.workspace_type in {"marketing", "agency"}:
        query = select(SponsorshipDeal).where(SponsorshipDeal.partner_workspace_id == workspace.id)
        targets = [
            {"id": item.id, "name": item.name}
            for item in db.scalars(
                select(Workspace)
                .join(WorkspaceAccessGrant, WorkspaceAccessGrant.creator_workspace_id == Workspace.id)
                .where(
                    WorkspaceAccessGrant.recipient_workspace_id == workspace.id,
                    WorkspaceAccessGrant.can_view_analytics.is_(True),
                    Workspace.workspace_type == "creator",
                )
                .order_by(Workspace.name)
            ).all()
        ]
    else:
        raise HTTPException(status_code=403, detail="Sponsorship collaborations are not available in this workspace.")
    deals = db.scalars(query.order_by(SponsorshipDeal.created_at.desc())).all()
    return {
        "can_edit": active.membership.role in {"owner", "manager"},
        "workspace_type": workspace.workspace_type,
        "creator_targets": targets,
        "collaborations": [_view(db, item, workspace.id) for item in deals],
    }


@router.post("", status_code=status.HTTP_201_CREATED)
def create_collaboration(
    payload: CollaborationCreate,
    user: User = Depends(get_current_user),
    active: ActiveWorkspace = Depends(get_active_workspace),
    db: Session = Depends(get_db),
):
    require_workspace_manager(active)
    if active.workspace.workspace_type not in {"marketing", "agency"}:
        raise HTTPException(status_code=403, detail="Only an agency or marketing workspace can propose a sponsorship.")
    creator = db.scalar(
        select(Workspace)
        .join(WorkspaceAccessGrant, WorkspaceAccessGrant.creator_workspace_id == Workspace.id)
        .where(
            Workspace.id == payload.creator_workspace_id,
            Workspace.workspace_type == "creator",
            WorkspaceAccessGrant.recipient_workspace_id == active.workspace.id,
            WorkspaceAccessGrant.can_view_analytics.is_(True),
        )
    )
    if creator is None:
        raise HTTPException(status_code=404, detail="That creator has not shared their workspace with you.")
    deal = SponsorshipDeal(
        partner_workspace_id=active.workspace.id,
        creator_workspace_id=creator.id,
        created_by_user_id=user.id,
        title=payload.title,
        brand_name=payload.brand_name,
        campaign_name=payload.campaign_name.strip() if payload.campaign_name else None,
        deliverables=payload.deliverables,
        compensation=payload.compensation,
        currency=payload.currency,
        due_date=payload.due_date,
        status="proposed",
    )
    db.add(deal)
    db.flush()
    notify_workspace(
        db,
        creator.id,
        "collaboration",
        "New sponsorship proposal",
        f"{payload.brand_name} proposed “{payload.title}”. Review the deliverables and compensation.",
        href="/collaborations",
        dedupe_key=f"collaboration-proposed:{deal.id}",
    )
    db.commit()
    db.refresh(deal)
    return _view(db, deal, active.workspace.id)


@router.patch("/{deal_id}")
def update_collaboration(
    deal_id: int,
    payload: CollaborationUpdate,
    active: ActiveWorkspace = Depends(get_active_workspace),
    db: Session = Depends(get_db),
):
    require_workspace_manager(active)
    deal = db.get(SponsorshipDeal, deal_id)
    if deal is None or active.workspace.id not in {deal.partner_workspace_id, deal.creator_workspace_id}:
        raise HTTPException(status_code=404, detail="Sponsorship collaboration not found.")

    current = deal.status
    next_status = payload.status
    is_creator = active.workspace.id == deal.creator_workspace_id
    creator_actions = {"accepted", "declined"} if current == "proposed" else set()
    partner_actions = {
        "proposed": {"cancelled"},
        "accepted": {"in_progress", "cancelled"},
        "in_progress": {"completed", "cancelled"},
    }.get(current, set())
    if next_status not in (creator_actions if is_creator else partner_actions):
        raise HTTPException(status_code=409, detail="That status change is not available at this stage.")

    deal.status = next_status
    other_workspace_id = deal.partner_workspace_id if is_creator else deal.creator_workspace_id
    notify_workspace(
        db,
        other_workspace_id,
        "collaboration",
        "Sponsorship updated",
        f"{deal.title} is now {next_status.replace('_', ' ')}.",
        href="/collaborations",
        dedupe_key=f"collaboration-status:{deal.id}:{next_status}",
    )
    db.commit()
    db.refresh(deal)
    return _view(db, deal, active.workspace.id)
