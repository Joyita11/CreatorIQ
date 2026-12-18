from datetime import datetime, timedelta, timezone
import hashlib
import secrets

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_current_user
from app.models import (
    User,
    Workspace,
    WorkspaceAccessGrant,
    WorkspaceInvitation,
    WorkspaceMembership,
)
from app.reporting_service import invalidate_content_exports, invalidate_revenue_exports
from app.schemas import (
    WorkspaceCreate,
    WorkspaceInvitationAccept,
    WorkspaceInvitationCreate,
    WorkspaceAccessUpdate,
    WorkspaceMembershipRoleUpdate,
    WorkspaceRename,
)
from app.workspace_access import (
    ActiveWorkspace,
    create_workspace_membership,
    get_active_workspace,
    list_user_workspaces,
    require_workspace_manager,
    require_workspace_owner,
)


router = APIRouter(prefix="/workspaces", tags=["workspaces"])
INVITE_TTL = timedelta(days=7)
MEMBER_ROLES = {"manager", "analyst"}


def _aware(value: datetime) -> datetime:
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value


def _workspace_or_404(db: Session, workspace_id: int) -> Workspace:
    workspace = db.get(Workspace, workspace_id)
    if workspace is None:
        raise HTTPException(status_code=404, detail="Workspace not found.")
    return workspace


@router.get("/current/invitation-targets")
def invitation_targets(
    email: str = Query(min_length=5, max_length=320),
    active: ActiveWorkspace = Depends(get_active_workspace),
    db: Session = Depends(get_db),
):
    if active.workspace.workspace_type != "creator":
        raise HTTPException(status_code=400, detail="Choose a creator workspace to find organization workspaces.")
    require_workspace_owner(active)
    rows = db.execute(
        select(Workspace, WorkspaceMembership)
        .join(WorkspaceMembership, WorkspaceMembership.workspace_id == Workspace.id)
        .join(User, User.id == WorkspaceMembership.user_id)
        .where(
            User.email == email.strip().lower(),
            Workspace.workspace_type.in_(["agency", "marketing"]),
        )
        .order_by(Workspace.name.asc(), Workspace.id.asc())
    ).all()
    return {
        "workspaces": [
            {
                "id": workspace.id,
                "name": workspace.name,
                "workspace_type": workspace.workspace_type,
                "member_role": membership.role,
            }
            for workspace, membership in rows
        ]
    }


@router.get("")
def list_workspaces(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return {"workspaces": list_user_workspaces(db, user)}


@router.post("", status_code=status.HTTP_201_CREATED)
def create_workspace(
    payload: WorkspaceCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    labels = {"creator": "creator space", "agency": "agency workspace", "marketing": "marketing workspace"}
    workspace = create_workspace_membership(
        db,
        user,
        payload.name,
        payload.workspace_type.value,
    )
    db.commit()
    db.refresh(workspace)
    return {
        "id": workspace.id,
        "name": workspace.name,
        "workspace_type": workspace.workspace_type,
        "membership_role": "owner",
        "owner_user_id": workspace.owner_user_id,
        "description": f"New {labels[workspace.workspace_type]} created.",
    }


@router.patch("/current")
def rename_current_workspace(
    payload: WorkspaceRename,
    active: ActiveWorkspace = Depends(get_active_workspace),
    db: Session = Depends(get_db),
):
    require_workspace_manager(active)
    active.workspace.name = payload.name
    db.commit()
    return {"id": active.workspace.id, "name": active.workspace.name, "workspace_type": active.workspace.workspace_type}


@router.get("/current/access")
def current_workspace_access(
    active: ActiveWorkspace = Depends(get_active_workspace),
    db: Session = Depends(get_db),
):
    workspace = active.workspace
    member_rows = db.execute(
        select(WorkspaceMembership, User)
        .join(User, User.id == WorkspaceMembership.user_id)
        .where(WorkspaceMembership.workspace_id == workspace.id)
        .order_by(WorkspaceMembership.created_at.asc())
    ).all()
    if workspace.workspace_type == "creator":
        grant_rows = db.execute(
            select(WorkspaceAccessGrant, Workspace)
            .join(Workspace, Workspace.id == WorkspaceAccessGrant.recipient_workspace_id)
            .where(WorkspaceAccessGrant.creator_workspace_id == workspace.id)
            .order_by(WorkspaceAccessGrant.created_at.desc())
        ).all()
    else:
        grant_rows = db.execute(
            select(WorkspaceAccessGrant, Workspace)
            .join(Workspace, Workspace.id == WorkspaceAccessGrant.creator_workspace_id)
            .where(WorkspaceAccessGrant.recipient_workspace_id == workspace.id)
            .order_by(WorkspaceAccessGrant.created_at.desc())
        ).all()
    invites = db.scalars(
        select(WorkspaceInvitation)
        .where(WorkspaceInvitation.workspace_id == workspace.id, WorkspaceInvitation.accepted_at.is_(None))
        .order_by(WorkspaceInvitation.created_at.desc())
    ).all()
    return {
        "workspace": {
            "id": workspace.id,
            "name": workspace.name,
            "workspace_type": workspace.workspace_type,
            "membership_role": active.membership.role,
        },
        "members": [
            {
                "id": membership.id,
                "user_id": member.id,
                "full_name": member.full_name,
                "email": member.email,
                "role": membership.role,
                "is_owner": member.id == workspace.owner_user_id,
            }
            for membership, member in member_rows
        ],
        "creator_access": [
            {
                "id": grant.id,
                "workspace_id": related.id if workspace.workspace_type == "creator" else grant.creator_workspace_id,
                "workspace_name": related.name,
                "workspace_type": related.workspace_type,
                "can_view_analytics": grant.can_view_analytics,
                "can_sync": grant.can_sync,
                "can_view_revenue": grant.can_view_revenue,
                "can_manage_revenue": workspace.workspace_type == "creator" and workspace.owner_user_id == active.membership.user_id,
                "created_at": grant.created_at,
                "can_revoke": (
                    workspace.owner_user_id == active.membership.user_id
                    if workspace.workspace_type == "creator"
                    else active.membership.role in {"owner", "manager"}
                ),
            }
            for grant, related in grant_rows
        ],
        "pending_invitations": [
            {
                "id": invite.id,
                "email": invite.invited_email,
                "purpose": invite.invitation_type,
                "role": invite.member_role,
                "expires_at": invite.expires_at,
                "can_view_revenue": invite.can_view_revenue,
            }
            for invite in invites
        ],
    }


@router.post("/current/invitations", status_code=status.HTTP_201_CREATED)
def create_invitation(
    payload: WorkspaceInvitationCreate,
    user: User = Depends(get_current_user),
    active: ActiveWorkspace = Depends(get_active_workspace),
    db: Session = Depends(get_db),
):
    workspace = active.workspace
    require_workspace_manager(active)
    allowed = (
        {"creator_share", "team_member"}
        if workspace.workspace_type == "creator"
        else {"creator_access", "team_member"}
    )
    if payload.purpose not in allowed:
        raise HTTPException(status_code=400, detail="That invitation type does not match this workspace.")
    if payload.purpose == "team_member" and payload.member_role not in MEMBER_ROLES:
        raise HTTPException(status_code=400, detail="Choose manager or analyst for a team invitation.")
    if payload.purpose == "team_member" and payload.member_role == "manager" and active.membership.role != "owner":
        raise HTTPException(status_code=403, detail="Only the workspace owner can invite another manager.")
    if payload.purpose == "creator_share" and active.membership.role != "owner":
        raise HTTPException(status_code=403, detail="Only the creator workspace owner can share creator analytics.")

    recipient_workspace_id = None
    recipient_workspace_type = workspace.workspace_type if payload.purpose == "creator_access" else None
    if payload.purpose == "creator_share":
        target = db.execute(
            select(Workspace, User)
            .join(WorkspaceMembership, WorkspaceMembership.workspace_id == Workspace.id)
            .join(User, User.id == WorkspaceMembership.user_id)
            .where(
                Workspace.id == payload.recipient_workspace_id,
                User.email == payload.email,
                Workspace.workspace_type.in_(["agency", "marketing"]),
            )
        ).first()
        if target is None:
            raise HTTPException(status_code=400, detail="Select an agency or marketing workspace that the invited email belongs to.")
        recipient_workspace_id = target[0].id
        recipient_workspace_type = target[0].workspace_type
    elif payload.recipient_workspace_id is not None:
        raise HTTPException(status_code=400, detail="A target workspace is only used when sharing creator analytics.")

    raw_token = secrets.token_urlsafe(32)
    invite = WorkspaceInvitation(
        workspace_id=workspace.id,
        recipient_workspace_id=recipient_workspace_id,
        invited_email=payload.email,
        invitation_type=payload.purpose,
        member_role=payload.member_role if payload.purpose == "team_member" else None,
        can_sync=payload.can_sync if payload.purpose in {"creator_share", "creator_access"} else False,
        can_view_revenue=(
            payload.can_view_revenue and recipient_workspace_type == "marketing"
            if payload.purpose in {"creator_share", "creator_access"}
            else False
        ),
        token_hash=hashlib.sha256(raw_token.encode("utf-8")).hexdigest(),
        created_by_user_id=user.id,
        expires_at=datetime.now(timezone.utc) + INVITE_TTL,
    )
    db.add(invite)
    db.commit()
    return {"code": raw_token, "email": invite.invited_email, "purpose": invite.invitation_type, "expires_at": invite.expires_at}


@router.post("/invitations/accept")
def accept_invitation(
    payload: WorkspaceInvitationAccept,
    user: User = Depends(get_current_user),
    active: ActiveWorkspace = Depends(get_active_workspace),
    db: Session = Depends(get_db),
):
    code_hash = hashlib.sha256(payload.code.strip().encode("utf-8")).hexdigest()
    invite = db.scalar(select(WorkspaceInvitation).where(WorkspaceInvitation.token_hash == code_hash))
    if invite is None or invite.accepted_at is not None or _aware(invite.expires_at) < datetime.now(timezone.utc):
        raise HTTPException(status_code=400, detail="This invitation is invalid, expired, or already used.")
    if invite.invited_email.lower() != user.email.lower():
        raise HTTPException(status_code=403, detail="Sign in with the email address this invitation was sent to.")
    source_workspace = _workspace_or_404(db, invite.workspace_id)

    if invite.invitation_type == "team_member":
        existing = db.scalar(
            select(WorkspaceMembership).where(
                WorkspaceMembership.workspace_id == source_workspace.id,
                WorkspaceMembership.user_id == user.id,
            )
        )
        if existing is None:
            db.add(
                WorkspaceMembership(
                    workspace_id=source_workspace.id,
                    user_id=user.id,
                    role=invite.member_role or "analyst",
                )
            )
    elif invite.invitation_type == "creator_share":
        if source_workspace.workspace_type != "creator" or active.workspace.id != invite.recipient_workspace_id:
            raise HTTPException(status_code=400, detail="Switch to the organization workspace selected by the creator to accept this share.")
        creator_workspace, recipient_workspace = source_workspace, active.workspace
        can_sync = invite.can_sync
        can_view_revenue = invite.can_view_revenue
    elif invite.invitation_type == "creator_access":
        if source_workspace.workspace_type not in {"agency", "marketing"} or active.workspace.workspace_type != "creator":
            raise HTTPException(status_code=400, detail="Open your creator workspace to approve this access request.")
        require_workspace_owner(active)
        creator_workspace, recipient_workspace = active.workspace, source_workspace
        can_sync = bool(payload.can_sync and invite.can_sync)
        can_view_revenue = bool(payload.can_view_revenue and invite.can_view_revenue)
    else:
        raise HTTPException(status_code=400, detail="This invitation type is not supported.")

    if invite.invitation_type != "team_member":
        grant = db.scalar(
            select(WorkspaceAccessGrant).where(
                WorkspaceAccessGrant.creator_workspace_id == creator_workspace.id,
                WorkspaceAccessGrant.recipient_workspace_id == recipient_workspace.id,
            )
        )
        if grant is None:
            db.add(
                WorkspaceAccessGrant(
                    creator_workspace_id=creator_workspace.id,
                    recipient_workspace_id=recipient_workspace.id,
                    granted_by_user_id=user.id if invite.invitation_type == "creator_access" else invite.created_by_user_id,
                    can_view_analytics=True,
                    can_sync=can_sync,
                    can_view_revenue=can_view_revenue,
                )
            )
        else:
            grant.can_view_analytics = True
            grant.can_sync = can_sync
            grant.can_view_revenue = can_view_revenue

    invite.accepted_at = datetime.now(timezone.utc)
    invite.accepted_by_user_id = user.id
    db.commit()
    accepted_workspace = source_workspace if invite.invitation_type == "team_member" else active.workspace
    return {"status": "accepted", "workspace_id": accepted_workspace.id, "workspace_type": accepted_workspace.workspace_type}


@router.patch("/current/access/{grant_id}")
def update_creator_revenue_access(
    grant_id: int,
    payload: WorkspaceAccessUpdate,
    active: ActiveWorkspace = Depends(get_active_workspace),
    db: Session = Depends(get_db),
):
    grant = db.get(WorkspaceAccessGrant, grant_id)
    if grant is None or active.workspace.id != grant.creator_workspace_id:
        raise HTTPException(status_code=404, detail="Creator access grant not found in this workspace.")
    require_workspace_owner(active)
    if grant.can_view_revenue and not payload.can_view_revenue:
        invalidate_revenue_exports(db, {grant.recipient_workspace_id})
    grant.can_view_revenue = payload.can_view_revenue
    db.commit()
    return {"id": grant.id, "can_view_revenue": grant.can_view_revenue}


@router.delete("/current/access/{grant_id}")
def revoke_creator_access(
    grant_id: int,
    user: User = Depends(get_current_user),
    active: ActiveWorkspace = Depends(get_active_workspace),
    db: Session = Depends(get_db),
):
    grant = db.get(WorkspaceAccessGrant, grant_id)
    if grant is None:
        raise HTTPException(status_code=404, detail="Access grant not found.")
    if active.workspace.id == grant.creator_workspace_id:
        require_workspace_owner(active)
    elif active.workspace.id == grant.recipient_workspace_id:
        require_workspace_manager(active)
    else:
        raise HTTPException(status_code=404, detail="Access grant not found in this workspace.")
    invalidate_content_exports(db, {grant.recipient_workspace_id})
    invalidate_revenue_exports(db, {grant.recipient_workspace_id})
    db.delete(grant)
    db.commit()
    return {"status": "revoked"}


@router.delete("/current/members/{membership_id}")
def remove_workspace_member(
    membership_id: int,
    user: User = Depends(get_current_user),
    active: ActiveWorkspace = Depends(get_active_workspace),
    db: Session = Depends(get_db),
):
    require_workspace_manager(active)
    membership = db.scalar(
        select(WorkspaceMembership).where(
            WorkspaceMembership.id == membership_id,
            WorkspaceMembership.workspace_id == active.workspace.id,
        )
    )
    if membership is None:
        raise HTTPException(status_code=404, detail="Workspace member not found.")
    if membership.user_id == active.workspace.owner_user_id or membership.user_id == user.id:
        raise HTTPException(status_code=400, detail="The workspace owner or your own membership cannot be removed here.")
    if active.membership.role == "manager" and membership.role == "manager":
        raise HTTPException(status_code=403, detail="Only the workspace owner can remove another manager.")
    db.delete(membership)
    db.commit()
    return {"status": "removed"}


@router.patch("/current/members/{membership_id}/role")
def update_workspace_member_role(
    membership_id: int,
    payload: WorkspaceMembershipRoleUpdate,
    user: User = Depends(get_current_user),
    active: ActiveWorkspace = Depends(get_active_workspace),
    db: Session = Depends(get_db),
):
    require_workspace_manager(active)
    membership = db.scalar(
        select(WorkspaceMembership).where(
            WorkspaceMembership.id == membership_id,
            WorkspaceMembership.workspace_id == active.workspace.id,
        )
    )
    if membership is None:
        raise HTTPException(status_code=404, detail="Workspace member not found.")
    if membership.user_id == active.workspace.owner_user_id or membership.user_id == user.id:
        raise HTTPException(status_code=400, detail="The workspace owner or your own role cannot be changed here.")
    if active.membership.role == "manager" and membership.role == "manager":
        raise HTTPException(status_code=403, detail="Only the workspace owner can change another manager's role.")
    if payload.role == "manager" and active.membership.role != "owner":
        raise HTTPException(status_code=403, detail="Only the workspace owner can assign the manager role.")
    membership.role = payload.role
    db.commit()
    return {"id": membership.id, "user_id": membership.user_id, "role": membership.role}
