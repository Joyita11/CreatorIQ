from dataclasses import dataclass

from fastapi import Depends, Header, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_current_user
from app.models import SocialAccount, User, Workspace, WorkspaceAccessGrant, WorkspaceMembership

SUPPORTED_SOCIAL_PLATFORMS = frozenset({"youtube", "instagram", "facebook", "linkedin"})


@dataclass(frozen=True)
class ActiveWorkspace:
    workspace: Workspace
    membership: WorkspaceMembership


def workspace_summary(workspace: Workspace, membership: WorkspaceMembership) -> dict:
    return {
        "id": workspace.id,
        "name": workspace.name,
        "workspace_type": workspace.workspace_type,
        "membership_role": membership.role,
        "owner_user_id": workspace.owner_user_id,
    }


def list_user_workspaces(db: Session, user: User) -> list[dict]:
    rows = db.execute(
        select(Workspace, WorkspaceMembership)
        .join(WorkspaceMembership, WorkspaceMembership.workspace_id == Workspace.id)
        .where(WorkspaceMembership.user_id == user.id)
        .order_by(Workspace.created_at.asc(), Workspace.id.asc())
    ).all()
    return [workspace_summary(workspace, membership) for workspace, membership in rows]


def user_response(db: Session, user: User) -> dict:
    return {
        "id": user.id,
        "email": user.email,
        "full_name": user.full_name,
        "role": user.role,
        "is_active": user.is_active,
        "created_at": user.created_at,
        "creator_profile": user.creator_profile,
        "workspaces": list_user_workspaces(db, user),
    }


def create_workspace_membership(
    db: Session,
    user: User,
    name: str,
    workspace_type: str,
    role: str = "owner",
) -> Workspace:
    workspace = Workspace(name=name.strip()[:160], workspace_type=workspace_type, owner_user_id=user.id)
    db.add(workspace)
    db.flush()
    db.add(WorkspaceMembership(workspace_id=workspace.id, user_id=user.id, role=role))
    db.flush()
    return workspace


def get_active_workspace(
    x_workspace_id: int | None = Header(default=None, alias="X-Workspace-ID"),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ActiveWorkspace:
    query = (
        select(Workspace, WorkspaceMembership)
        .join(WorkspaceMembership, WorkspaceMembership.workspace_id == Workspace.id)
        .where(WorkspaceMembership.user_id == user.id)
    )
    if x_workspace_id is not None:
        query = query.where(Workspace.id == x_workspace_id)
    else:
        query = query.order_by(Workspace.created_at.asc(), Workspace.id.asc())
    row = db.execute(query).first()
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This account has no accessible workspace. Contact a workspace owner or platform administrator.",
        )
    workspace, membership = row
    return ActiveWorkspace(workspace=workspace, membership=membership)


def accessible_accounts_query(db: Session, workspace: Workspace):
    query = select(SocialAccount).where(SocialAccount.platform.in_(SUPPORTED_SOCIAL_PLATFORMS))
    if workspace.workspace_type == "creator":
        return query.where(
            (SocialAccount.workspace_id == workspace.id)
            | ((SocialAccount.workspace_id.is_(None)) & (SocialAccount.user_id == workspace.owner_user_id))
        )
    granted_creator_workspaces = select(WorkspaceAccessGrant.creator_workspace_id).where(
        WorkspaceAccessGrant.recipient_workspace_id == workspace.id,
        WorkspaceAccessGrant.can_view_analytics.is_(True),
    )
    return query.where(SocialAccount.workspace_id.in_(granted_creator_workspaces))


def get_accessible_accounts(db: Session, workspace: Workspace) -> list[SocialAccount]:
    return list(db.scalars(accessible_accounts_query(db, workspace).order_by(SocialAccount.created_at.desc())).all())


def can_access_account(
    db: Session,
    active: ActiveWorkspace,
    account: SocialAccount,
    action: str = "read",
) -> bool:
    workspace = active.workspace
    member_role = active.membership.role
    if workspace.workspace_type == "creator" and (
        account.workspace_id == workspace.id
        or (account.workspace_id is None and account.user_id == workspace.owner_user_id)
    ):
        if action == "read":
            return True
        return member_role in {"owner", "manager"}

    if action == "manage":
        return False
    if account.workspace_id is None:
        return False
    grant = db.scalar(
        select(WorkspaceAccessGrant).where(
            WorkspaceAccessGrant.creator_workspace_id == account.workspace_id,
            WorkspaceAccessGrant.recipient_workspace_id == workspace.id,
        )
    )
    if grant is None or not grant.can_view_analytics:
        return False
    if action == "sync":
        return grant.can_sync and member_role in {"owner", "manager"}
    return True


def require_workspace_manager(active: ActiveWorkspace) -> None:
    if active.membership.role not in {"owner", "manager"}:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="A workspace owner or manager must do this.")


def require_workspace_owner(active: ActiveWorkspace) -> None:
    if active.membership.role != "owner" or active.workspace.owner_user_id != active.membership.user_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only the workspace owner can do this.")
