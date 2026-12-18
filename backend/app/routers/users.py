from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.dependencies import get_current_user, require_roles
from app.models import CreatorProfile, User, UserRole
from app.schemas import AdminUserOut, ProfileUpdate, RoleUpdate, UserOut
from app.workspace_access import list_user_workspaces, user_response


router = APIRouter(tags=["users"])
admin_router = APIRouter(prefix="/admin", tags=["administration"])


@router.get("/users/me", response_model=UserOut)
def get_profile(user: User = Depends(get_current_user)):
    return user


@router.patch("/users/me", response_model=UserOut)
def update_profile(
    payload: ProfileUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    values = payload.model_dump(exclude_unset=True)
    profile_values = {"handle", "niche", "bio", "timezone"}
    if "full_name" in values:
        full_name = values.pop("full_name")
        if full_name is not None:
            user.full_name = full_name
    if profile_values.intersection(values):
        if user.creator_profile is None:
            user.creator_profile = CreatorProfile()
        for key, value in values.items():
            if key == "timezone" and value is None:
                continue
            if isinstance(value, str):
                value = value.strip()
                if key in {"handle", "niche", "bio"} and not value:
                    value = None
            setattr(user.creator_profile, key, value)
    db.commit()
    updated_user = db.scalar(select(User).options(joinedload(User.creator_profile)).where(User.id == user.id))
    return user_response(db, updated_user)


@admin_router.get("/users", response_model=list[AdminUserOut])
def list_users(
    _: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
):
    return list(db.scalars(select(User).order_by(User.created_at.desc())).all())


@admin_router.patch("/users/{user_id}/role", response_model=AdminUserOut)
def update_user_role(
    user_id: int,
    payload: RoleUpdate,
    current_user: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
):
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")
    if user.id == current_user.id and payload.role != UserRole.ADMIN:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You cannot remove your own administrator role.",
        )
    user.role = payload.role
    db.commit()
    db.refresh(user)
    return user


@admin_router.delete("/users/{user_id}")
def delete_user(
    user_id: int,
    current_user: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
):
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")
    if user.id == current_user.id:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="You cannot delete the administrator account you are currently using.",
        )
    if user.role == UserRole.ADMIN:
        admin_count = db.scalar(select(func.count(User.id)).where(User.role == UserRole.ADMIN)) or 0
        if admin_count <= 1:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="You cannot delete the last administrator account. Assign another administrator first.",
            )

    db.delete(user)
    db.commit()
    return {"deleted": True, "user_id": user_id}
