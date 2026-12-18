from datetime import date, datetime
import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models import UserRole, WorkspaceType


class RegisterRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=120)
    email: str = Field(min_length=5, max_length=320)
    password: str = Field(min_length=8, max_length=128)
    workspace_type: WorkspaceType = WorkspaceType.CREATOR

    @field_validator("full_name")
    @classmethod
    def normalize_full_name(cls, value: str) -> str:
        value = value.strip()
        if len(value) < 2:
            raise ValueError("Enter a name with at least two characters.")
        return value

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        value = value.strip().lower()
        if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", value):
            raise ValueError("Enter a valid email address.")
        return value


class LoginRequest(BaseModel):
    email: str
    password: str

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        return value.strip().lower()


class CreatorProfileOut(BaseModel):
    handle: str | None = None
    niche: str | None = None
    bio: str | None = None
    timezone: str = "UTC"

    model_config = ConfigDict(from_attributes=True)


class WorkspaceOut(BaseModel):
    id: int
    name: str
    workspace_type: WorkspaceType
    membership_role: str
    owner_user_id: int


class UserOut(BaseModel):
    id: int
    email: str
    full_name: str
    role: UserRole
    is_active: bool
    created_at: datetime
    creator_profile: CreatorProfileOut | None = None
    workspaces: list[WorkspaceOut] = []

    model_config = ConfigDict(from_attributes=True)


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"


class ProfileUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=120)
    handle: str | None = Field(default=None, max_length=80)
    niche: str | None = Field(default=None, max_length=80)
    bio: str | None = Field(default=None, max_length=1000)
    timezone: str | None = Field(default=None, max_length=64)

    @field_validator("full_name")
    @classmethod
    def normalize_full_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        if len(value) < 2:
            raise ValueError("Enter a name with at least two characters.")
        return value


class RoleUpdate(BaseModel):
    role: UserRole


class WorkspaceCreate(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    workspace_type: WorkspaceType

    @field_validator("name")
    @classmethod
    def normalize_workspace_name(cls, value: str) -> str:
        value = value.strip()
        if len(value) < 2:
            raise ValueError("Enter a workspace name with at least two characters.")
        return value


class WorkspaceRename(BaseModel):
    name: str = Field(min_length=2, max_length=160)

    @field_validator("name")
    @classmethod
    def normalize_workspace_name(cls, value: str) -> str:
        value = value.strip()
        if len(value) < 2:
            raise ValueError("Enter a workspace name with at least two characters.")
        return value


class WorkspaceInvitationCreate(BaseModel):
    email: str = Field(min_length=5, max_length=320)
    purpose: Literal["team_member", "creator_access", "creator_share"]
    member_role: Literal["manager", "analyst"] = "analyst"
    can_sync: bool = False
    can_view_revenue: bool = False
    recipient_workspace_id: int | None = None

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        value = value.strip().lower()
        if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", value):
            raise ValueError("Enter a valid email address.")
        return value


class WorkspaceInvitationAccept(BaseModel):
    code: str = Field(min_length=20, max_length=256)
    can_sync: bool | None = None
    can_view_revenue: bool = False


class WorkspaceAccessUpdate(BaseModel):
    can_view_revenue: bool


class WorkspaceMembershipRoleUpdate(BaseModel):
    role: Literal["manager", "analyst"]


class MarketingCampaignCreate(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    brand: str | None = Field(default=None, max_length=160)
    objective: str | None = Field(default=None, max_length=1000)
    starts_on: date | None = None
    ends_on: date | None = None
    content_item_ids: list[int] = Field(default_factory=list, max_length=100)

    @field_validator("name")
    @classmethod
    def normalize_campaign_name(cls, value: str) -> str:
        value = value.strip()
        if len(value) < 2:
            raise ValueError("Enter a campaign name with at least two characters.")
        return value

    @field_validator("brand", "objective")
    @classmethod
    def normalize_optional_text(cls, value: str | None) -> str | None:
        return value.strip() or None if value is not None else None

    @field_validator("content_item_ids")
    @classmethod
    def unique_content_ids(cls, value: list[int]) -> list[int]:
        if len(value) != len(set(value)):
            raise ValueError("Select each post only once.")
        return value

    @field_validator("ends_on")
    @classmethod
    def validate_campaign_dates(cls, value: date | None, info):
        starts_on = info.data.get("starts_on")
        if value is not None and starts_on is not None and value < starts_on:
            raise ValueError("Campaign end date must be on or after its start date.")
        return value


class AdminUserOut(BaseModel):
    id: int
    email: str
    full_name: str
    role: UserRole
    is_active: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class MetricOut(BaseModel):
    key: str
    label: str
    value: str
    change: str
    direction: str
    helper: str


class TrendPointOut(BaseModel):
    label: str
    views: int
    engagements: int


class PlatformOut(BaseModel):
    name: str
    followers: int
    growth: str
    engagement_rate: str
    color: str


class ContentOut(BaseModel):
    title: str
    platform: str
    published: str
    views: int
    engagements: int
    thumbnail_color: str


class DashboardOut(BaseModel):
    range_label: str
    is_demo: bool
    metrics: list[MetricOut]
    trend: list[TrendPointOut]
    platforms: list[PlatformOut]
    top_content: list[ContentOut]
