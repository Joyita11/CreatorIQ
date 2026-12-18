import csv
import io
from datetime import date

from fastapi import HTTPException
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.models import CampaignContent, ContentItem, ContentMetricSnapshot, MarketingCampaign, ReportRun, SocialAccount, Workspace, WorkspaceAccessGrant
from app.workspace_access import get_accessible_accounts


REPORT_TYPES = {"content", "revenue", "campaigns"}


def invalidate_content_exports(db: Session, workspace_ids: set[int]) -> None:
    if workspace_ids:
        db.execute(delete(ReportRun).where(
            ReportRun.workspace_id.in_(workspace_ids),
            ReportRun.report_type == "content",
        ))


def invalidate_revenue_exports(db: Session, workspace_ids: set[int]) -> None:
    if workspace_ids:
        db.execute(delete(ReportRun).where(
            ReportRun.workspace_id.in_(workspace_ids),
            ReportRun.report_type == "revenue",
        ))


def invalidate_creator_content_exports(db: Session, creator_workspace_id: int | None) -> None:
    if creator_workspace_id is None:
        return
    recipient_ids = db.scalars(select(WorkspaceAccessGrant.recipient_workspace_id).where(
        WorkspaceAccessGrant.creator_workspace_id == creator_workspace_id
    )).all()
    invalidate_content_exports(db, {creator_workspace_id, *recipient_ids})


def _write_csv_row(writer, values: list) -> None:
    safe = []
    for value in values:
        if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@")):
            value = "'" + value
        safe.append(value)
    writer.writerow(safe)


def validate_report_type(workspace: Workspace, report_type: str) -> None:
    if report_type not in REPORT_TYPES:
        raise HTTPException(status_code=422, detail="Choose a supported report type.")
    if report_type == "revenue" and workspace.workspace_type not in {"creator", "marketing"}:
        raise HTTPException(status_code=403, detail="Revenue reports are available in creator and marketing workspaces.")
    if report_type == "campaigns" and workspace.workspace_type != "marketing":
        raise HTTPException(status_code=403, detail="Campaign reports are available in marketing workspaces.")


def _campaign_status(campaign: MarketingCampaign) -> str:
    today = date.today()
    if campaign.starts_on and campaign.starts_on > today:
        return "planned"
    if campaign.ends_on and campaign.ends_on < today:
        return "completed"
    return "active"


def build_report_csv(db: Session, workspace: Workspace, report_type: str) -> str:
    validate_report_type(workspace, report_type)
    buffer = io.StringIO(newline="")
    writer = csv.writer(buffer)

    if report_type == "revenue":
        from app.models import RevenueRecord

        _write_csv_row(writer, ["Workspace", "Description", "Source", "Partner", "Campaign", "Amount", "Currency", "Status", "Expected on", "Received on"])
        records = [
            (record, workspace.name)
            for record in db.scalars(
            select(RevenueRecord)
            .where(RevenueRecord.workspace_id == workspace.id)
            .order_by(RevenueRecord.expected_on, RevenueRecord.id)
            ).all()
        ]
        if workspace.workspace_type == "marketing":
            shared = db.execute(
                select(RevenueRecord, Workspace.name)
                .join(WorkspaceAccessGrant, WorkspaceAccessGrant.creator_workspace_id == RevenueRecord.workspace_id)
                .join(Workspace, Workspace.id == RevenueRecord.workspace_id)
                .where(
                    WorkspaceAccessGrant.recipient_workspace_id == workspace.id,
                    Workspace.workspace_type == "creator",
                    WorkspaceAccessGrant.can_view_analytics.is_(True),
                    WorkspaceAccessGrant.can_view_revenue.is_(True),
                )
                .order_by(RevenueRecord.expected_on, RevenueRecord.id)
            ).all()
            records.extend(shared)
        for row, owner_name in records:
            state = row.status
            if state == "expected" and row.expected_on and row.expected_on < date.today():
                state = "overdue"
            _write_csv_row(writer, [
                owner_name, row.description, row.revenue_source, row.partner_name or "", row.campaign_name or "",
                f"{row.amount:.2f}", row.currency, state,
                row.expected_on.isoformat() if row.expected_on else "",
                row.received_on.isoformat() if row.received_on else "",
            ])
        return buffer.getvalue()

    if report_type == "campaigns":
        _write_csv_row(writer, ["Campaign", "Brand", "Objective", "Status", "Starts on", "Ends on", "Selected posts"])
        campaigns = db.scalars(
            select(MarketingCampaign)
            .where(MarketingCampaign.workspace_id == workspace.id)
            .order_by(MarketingCampaign.created_at.desc())
        ).all()
        for campaign in campaigns:
            count = db.scalar(
                select(func.count(CampaignContent.id)).where(CampaignContent.campaign_id == campaign.id)
            ) or 0
            _write_csv_row(writer, [
                campaign.name, campaign.brand or "", campaign.objective or "", _campaign_status(campaign),
                campaign.starts_on.isoformat() if campaign.starts_on else "",
                campaign.ends_on.isoformat() if campaign.ends_on else "", count,
            ])
        return buffer.getvalue()

    _write_csv_row(writer, [
        "Content", "Platform", "Channel", "Published at", "Metric basis", "Range days",
        "Snapshot date", "Views", "Likes", "Comments", "Shares",
    ])
    accounts = get_accessible_accounts(db, workspace)
    account_ids = [account.id for account in accounts]
    if not account_ids:
        return buffer.getvalue()
    rows = db.execute(
        select(ContentItem, SocialAccount, ContentMetricSnapshot)
        .join(SocialAccount, SocialAccount.id == ContentItem.social_account_id)
        .outerjoin(ContentMetricSnapshot, ContentMetricSnapshot.content_item_id == ContentItem.id)
        .where(SocialAccount.id.in_(account_ids))
        .order_by(ContentItem.published_at.desc().nullslast(), ContentMetricSnapshot.snapshot_date.desc().nullslast())
    ).all()
    seen: set[int] = set()
    for content, account, snapshot in rows:
        if content.id in seen:
            continue
        seen.add(content.id)
        _write_csv_row(writer, [
            content.title, account.platform, account.display_name,
            content.published_at.isoformat() if content.published_at else "",
            snapshot.metric_basis if snapshot else "unavailable",
            snapshot.range_days if snapshot else "",
            snapshot.snapshot_date.isoformat() if snapshot else "",
            snapshot.views if snapshot and snapshot.views is not None else "",
            snapshot.likes if snapshot and snapshot.likes is not None else "",
            snapshot.comments if snapshot and snapshot.comments is not None else "",
            snapshot.shares if snapshot and snapshot.shares is not None else "",
        ])
    return buffer.getvalue()
