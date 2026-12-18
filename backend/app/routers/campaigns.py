from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_current_user
from app.models import (
    CampaignContent,
    ContentItem,
    ContentMetricSnapshot,
    MarketingCampaign,
    SocialAccount,
    User,
    Workspace,
)
from app.schemas import MarketingCampaignCreate
from app.workspace_access import ActiveWorkspace, get_accessible_accounts, get_active_workspace, require_workspace_manager


router = APIRouter(prefix="/campaigns", tags=["campaigns"])

PLATFORM_LABELS = {
    "youtube": "YouTube",
    "instagram": "Instagram",
    "facebook": "Facebook",
    "linkedin": "LinkedIn",
}


def _require_marketing(active: ActiveWorkspace) -> None:
    if active.workspace.workspace_type != "marketing":
        raise HTTPException(status_code=403, detail="Campaign management is available in a marketing workspace.")


def _content_for_campaigns(db: Session, active: ActiveWorkspace, days: int) -> dict[int, dict]:
    accessible_accounts = get_accessible_accounts(db, active.workspace)
    accessible_account_ids = [account.id for account in accessible_accounts]
    if not accessible_account_ids:
        return {}

    # YouTube provides period reports. Other connectors currently provide
    # current counters, so keep those bases separate in campaign reporting.
    report_filter = or_(
        and_(
            SocialAccount.platform == "youtube",
            ContentMetricSnapshot.range_days == days,
            ContentMetricSnapshot.metric_basis == "period",
        ),
        and_(
            SocialAccount.platform != "youtube",
            ContentMetricSnapshot.range_days == 0,
            ContentMetricSnapshot.metric_basis == "counter",
        ),
    )

    rows = db.execute(
        select(ContentItem, SocialAccount, ContentMetricSnapshot)
        .join(SocialAccount, SocialAccount.id == ContentItem.social_account_id)
        .outerjoin(
            ContentMetricSnapshot,
            and_(
                ContentMetricSnapshot.content_item_id == ContentItem.id,
                report_filter,
            ),
        )
        .where(SocialAccount.id.in_(accessible_account_ids))
        .order_by(ContentItem.published_at.desc().nullslast(), ContentMetricSnapshot.snapshot_date.desc().nullslast())
    ).all()

    workspace_ids = {account.workspace_id for _, account, _ in rows if account.workspace_id is not None}
    workspace_names = {
        workspace.id: workspace.name
        for workspace in db.scalars(select(Workspace).where(Workspace.id.in_(workspace_ids))).all()
    } if workspace_ids else {}

    content_by_id: dict[int, dict] = {}
    for content, account, snapshot in rows:
        if content.id in content_by_id:
            continue
        content_by_id[content.id] = {
            "id": content.id,
            "title": content.title,
            "url": content.url,
            "thumbnail_url": content.thumbnail_url,
            "published_at": content.published_at.isoformat() if content.published_at else None,
            "channel_name": account.display_name,
            "platform": account.platform,
            "platform_label": PLATFORM_LABELS.get(account.platform, account.platform.title()),
            "creator_workspace_id": account.workspace_id,
            "creator_name": workspace_names.get(account.workspace_id, account.display_name),
            "metric_basis": snapshot.metric_basis if snapshot else ("period" if account.platform == "youtube" else "counter"),
            "metric_label": (
                f"Last {days} days" if account.platform == "youtube"
                else "Latest reported counters"
            ) if snapshot else "Waiting for channel sync",
            "metrics_as_of": snapshot.snapshot_date.isoformat() if snapshot else None,
            "views": snapshot.views if snapshot else None,
            "likes": snapshot.likes if snapshot else None,
            "comments": snapshot.comments if snapshot else None,
            "shares": snapshot.shares if snapshot else None,
            "average_view_percentage": snapshot.average_view_percentage if snapshot else None,
        }
    return content_by_id


def _campaign_status(campaign: MarketingCampaign, today: date) -> str:
    if campaign.starts_on is not None and campaign.starts_on > today:
        return "planned"
    if campaign.ends_on is not None and campaign.ends_on < today:
        return "completed"
    return "active"


def _campaign_metrics_by_platform(content: list[dict]) -> dict[str, dict]:
    grouped: dict[str, dict] = {}
    for item in content:
        platform = item["platform"]
        group = grouped.setdefault(platform, {
            "platform": platform,
            "platform_label": item["platform_label"],
            "metric_basis": item["metric_basis"],
            "metric_label": item["metric_label"],
            "post_count": 0,
            "metrics_as_of": None,
            "views": None,
            "likes": None,
            "comments": None,
            "shares": None,
        })
        group["post_count"] += 1
        for key in ("views", "likes", "comments", "shares"):
            if item[key] is not None:
                group[key] = (group[key] or 0) + item[key]
        if item["metrics_as_of"] and (
            group["metrics_as_of"] is None or item["metrics_as_of"] > group["metrics_as_of"]
        ):
            group["metrics_as_of"] = item["metrics_as_of"]

    for group in grouped.values():
        interactions = [group[key] for key in ("likes", "comments", "shares") if group[key] is not None]
        group["engagements"] = sum(interactions) if interactions else None
        group["engagement_rate_by_views"] = (
            round(group["engagements"] / group["views"] * 100, 2)
            if group["engagements"] is not None and group["views"]
            else None
        )
    return grouped


@router.get("")
def list_campaigns(
    days: int = Query(default=30, ge=7, le=1825),
    active: ActiveWorkspace = Depends(get_active_workspace),
    db: Session = Depends(get_db),
):
    _require_marketing(active)
    campaigns = db.scalars(
        select(MarketingCampaign)
        .where(MarketingCampaign.workspace_id == active.workspace.id)
        .order_by(MarketingCampaign.created_at.desc(), MarketingCampaign.id.desc())
    ).all()
    content_by_id = _content_for_campaigns(db, active, days)
    campaign_ids = [campaign.id for campaign in campaigns]
    links = db.scalars(
        select(CampaignContent).where(CampaignContent.campaign_id.in_(campaign_ids))
    ).all() if campaign_ids else []
    posts_by_campaign: dict[int, list[dict]] = {campaign.id: [] for campaign in campaigns}
    for link in links:
        post = content_by_id.get(link.content_item_id)
        if post is not None:
            posts_by_campaign[link.campaign_id].append(post)

    today = date.today()
    campaign_items = []
    for campaign in campaigns:
        posts = posts_by_campaign[campaign.id]
        campaign_items.append({
            "id": campaign.id,
            "name": campaign.name,
            "brand": campaign.brand,
            "objective": campaign.objective,
            "starts_on": campaign.starts_on.isoformat() if campaign.starts_on else None,
            "ends_on": campaign.ends_on.isoformat() if campaign.ends_on else None,
            "status": _campaign_status(campaign, today),
            "created_at": campaign.created_at,
            "posts": posts,
            "metrics_by_platform": _campaign_metrics_by_platform(posts),
        })

    return {
        "range_days": days,
        "editable": active.membership.role in {"owner", "manager"},
        "campaigns": campaign_items,
        "available_content": list(content_by_id.values())[:200],
    }


@router.post("", status_code=status.HTTP_201_CREATED)
def create_campaign(
    payload: MarketingCampaignCreate,
    user: User = Depends(get_current_user),
    active: ActiveWorkspace = Depends(get_active_workspace),
    db: Session = Depends(get_db),
):
    _require_marketing(active)
    require_workspace_manager(active)
    if payload.starts_on is not None and payload.ends_on is not None and payload.ends_on < payload.starts_on:
        raise HTTPException(status_code=422, detail="Campaign end date must be on or after its start date.")

    campaign = MarketingCampaign(
        workspace_id=active.workspace.id,
        name=payload.name,
        brand=payload.brand,
        objective=payload.objective,
        starts_on=payload.starts_on,
        ends_on=payload.ends_on,
        created_by_user_id=user.id,
    )
    db.add(campaign)
    db.flush()

    if payload.content_item_ids:
        accessible_account_ids = [
            account.id for account in get_accessible_accounts(db, active.workspace)
        ]
        valid_ids = set(db.scalars(
            select(ContentItem.id)
            .join(SocialAccount, SocialAccount.id == ContentItem.social_account_id)
            .where(
                ContentItem.id.in_(payload.content_item_ids),
                SocialAccount.id.in_(accessible_account_ids),
            )
        ).all()) if accessible_account_ids else set()
        if valid_ids != set(payload.content_item_ids):
            db.rollback()
            raise HTTPException(status_code=400, detail="Select posts from creator channels currently shared with this marketing workspace.")
        db.add_all([
            CampaignContent(campaign_id=campaign.id, content_item_id=content_id)
            for content_id in payload.content_item_ids
        ])

    db.commit()
    db.refresh(campaign)
    return {"id": campaign.id, "name": campaign.name, "status": _campaign_status(campaign, date.today())}


@router.delete("/{campaign_id}")
def delete_campaign(
    campaign_id: int,
    active: ActiveWorkspace = Depends(get_active_workspace),
    db: Session = Depends(get_db),
):
    _require_marketing(active)
    require_workspace_manager(active)
    campaign = db.scalar(select(MarketingCampaign).where(
        MarketingCampaign.id == campaign_id,
        MarketingCampaign.workspace_id == active.workspace.id,
    ))
    if campaign is None:
        raise HTTPException(status_code=404, detail="Campaign not found in this workspace.")
    db.delete(campaign)
    db.commit()
    return {"status": "deleted"}
