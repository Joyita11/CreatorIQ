from datetime import date, datetime, timezone
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_current_user
from app.models import RevenueRecord, User, Workspace, WorkspaceAccessGrant
from app.workspace_access import ActiveWorkspace, get_active_workspace, require_workspace_manager


router = APIRouter(prefix="/revenue", tags=["revenue"])
REVENUE_SOURCES = {"brand_deal", "ads", "affiliate", "subscription", "campaign", "sponsorship", "other"}


class RevenueCreate(BaseModel):
    description: str = Field(min_length=2, max_length=180)
    source: str = Field(default="brand_deal", max_length=32)
    partner_name: str | None = Field(default=None, max_length=160)
    campaign_name: str | None = Field(default=None, max_length=160)
    amount: Decimal = Field(gt=0, max_digits=14, decimal_places=2)
    currency: str = Field(default="INR", min_length=3, max_length=3)
    status: str = "expected"
    expected_on: date | None = None
    received_on: date | None = None

    @field_validator("description")
    @classmethod
    def clean_description(cls, value: str) -> str:
        value = value.strip()
        if len(value) < 2:
            raise ValueError("Description must contain at least two characters.")
        return value

    @field_validator("source")
    @classmethod
    def validate_source(cls, value: str) -> str:
        if value not in REVENUE_SOURCES:
            raise ValueError("Choose a valid revenue source.")
        return value

    @field_validator("currency")
    @classmethod
    def normalize_currency(cls, value: str) -> str:
        value = value.strip().upper()
        if not value.isascii() or not value.isalpha():
            raise ValueError("Currency must be a three-letter code.")
        return value

    @field_validator("status")
    @classmethod
    def validate_status(cls, value: str) -> str:
        if value not in {"expected", "received"}:
            raise ValueError("Status must be expected or received.")
        return value


class RevenueUpdate(BaseModel):
    description: str | None = Field(default=None, min_length=2, max_length=180)
    source: str | None = Field(default=None, max_length=32)
    partner_name: str | None = Field(default=None, max_length=160)
    campaign_name: str | None = Field(default=None, max_length=160)
    amount: Decimal | None = Field(default=None, gt=0, max_digits=14, decimal_places=2)
    currency: str | None = Field(default=None, min_length=3, max_length=3)
    status: str | None = None
    expected_on: date | None = None
    received_on: date | None = None

    @field_validator("description")
    @classmethod
    def clean_optional_description(cls, value: str | None) -> str | None:
        if value is None:
            return value
        value = value.strip()
        if len(value) < 2:
            raise ValueError("Description must contain at least two characters.")
        return value

    @field_validator("source")
    @classmethod
    def validate_optional_source(cls, value: str | None) -> str | None:
        if value is not None and value not in REVENUE_SOURCES:
            raise ValueError("Choose a valid revenue source.")
        return value

    @field_validator("status")
    @classmethod
    def validate_optional_status(cls, value: str | None) -> str | None:
        if value is not None and value not in {"expected", "received"}:
            raise ValueError("Status must be expected or received.")
        return value

    @field_validator("currency")
    @classmethod
    def validate_optional_currency(cls, value: str | None) -> str | None:
        if value is None:
            return value
        value = value.strip().upper()
        if len(value) != 3 or not value.isascii() or not value.isalpha():
            raise ValueError("Currency must be a three-letter code.")
        return value


def _require_financial_workspace(active: ActiveWorkspace) -> None:
    if active.workspace.workspace_type not in {"creator", "marketing"}:
        raise HTTPException(status_code=403, detail="Revenue tracking is available in creator and marketing workspaces.")


def _row(record: RevenueRecord) -> dict:
    state = record.status
    if state == "expected" and record.expected_on and record.expected_on < datetime.now(timezone.utc).date():
        state = "overdue"
    return {
        "id": record.id,
        "description": record.description,
        "source": record.revenue_source,
        "partner_name": record.partner_name,
        "campaign_name": record.campaign_name,
        "amount": float(record.amount),
        "currency": record.currency,
        "status": state,
        "expected_on": record.expected_on.isoformat() if record.expected_on else None,
        "received_on": record.received_on.isoformat() if record.received_on else None,
        "created_at": record.created_at.isoformat() if record.created_at else None,
    }


def _month_key(day: date) -> str:
    return day.strftime("%Y-%m")


def _month_labels(today: date) -> list[date]:
    values = []
    year, month = today.year, today.month
    for _ in range(5, -1, -1):
        values.append(date(year, month, 1))
        month -= 1
        if month == 0:
            year, month = year - 1, 12
    return values


def _summary(records: list[RevenueRecord], currency: str, today: date) -> dict:
    filtered = [record for record in records if record.currency == currency]
    received = sum((record.amount for record in filtered if record.status == "received"), Decimal("0"))
    expected = sum((record.amount for record in filtered if record.status == "expected" and not (record.expected_on and record.expected_on < today)), Decimal("0"))
    overdue = sum((record.amount for record in filtered if record.status == "expected" and record.expected_on and record.expected_on < today), Decimal("0"))
    return {"received": float(received), "expected": float(expected), "overdue": float(overdue), "record_count": len(filtered)}


@router.get("")
def list_revenue(
    currency: str | None = Query(default=None, min_length=3, max_length=3),
    user: User = Depends(get_current_user),
    active: ActiveWorkspace = Depends(get_active_workspace),
    db: Session = Depends(get_db),
):
    _require_financial_workspace(active)
    rows = db.scalars(
        select(RevenueRecord)
        .where(RevenueRecord.workspace_id == active.workspace.id)
        .order_by(RevenueRecord.expected_on.desc().nullslast(), RevenueRecord.created_at.desc())
    ).all()
    shared_rows: list[tuple[RevenueRecord, str]] = []
    if active.workspace.workspace_type == "marketing":
        shared_rows = db.execute(
            select(RevenueRecord, Workspace.name)
            .join(WorkspaceAccessGrant, WorkspaceAccessGrant.creator_workspace_id == RevenueRecord.workspace_id)
            .join(Workspace, Workspace.id == RevenueRecord.workspace_id)
            .where(
                WorkspaceAccessGrant.recipient_workspace_id == active.workspace.id,
                Workspace.workspace_type == "creator",
                WorkspaceAccessGrant.can_view_analytics.is_(True),
                WorkspaceAccessGrant.can_view_revenue.is_(True),
            )
            .order_by(RevenueRecord.expected_on.desc().nullslast(), RevenueRecord.created_at.desc())
        ).all()
    currencies = sorted({record.currency for record in rows} | {record.currency for record, _ in shared_rows}) or ["INR"]
    requested_currency = currency.upper() if currency else None
    selected_currency = requested_currency if requested_currency in currencies else ("INR" if "INR" in currencies else currencies[0])
    filtered = [record for record in rows if record.currency == selected_currency]
    today = datetime.now(timezone.utc).date()
    shared_summary_by_currency = {
        code: _summary([record for record, _ in shared_rows], code, today)
        for code in sorted({record.currency for record, _ in shared_rows})
    }
    creator_groups: dict[tuple[int, str, str], list[RevenueRecord]] = {}
    for record, creator_name in shared_rows:
        creator_groups.setdefault((record.workspace_id, creator_name, record.currency), []).append(record)
    months = _month_labels(today)
    monthly = { _month_key(month): Decimal("0") for month in months }
    for record in filtered:
        if record.status == "received" and record.received_on:
            key = _month_key(record.received_on)
            if key in monthly:
                monthly[key] += record.amount
    return {
        "currency": selected_currency,
        "currencies": currencies,
        "can_edit": active.membership.role in {"owner", "manager"},
        "summary": _summary(rows, selected_currency, today),
        "shared_summary": _summary([record for record, _ in shared_rows], selected_currency, today),
        "shared_summary_by_currency": shared_summary_by_currency,
        "shared_summary_by_creator_currency": [
            {
                "creator_workspace_id": workspace_id,
                "creator_workspace_name": creator_name,
                "currency": code,
                **_summary(records, code, today),
            }
            for (workspace_id, creator_name, code), records in sorted(creator_groups.items())
        ],
        "shared_record_count": len(shared_rows),
        "shared_records": [
            {"creator_workspace_id": record.workspace_id, "creator_workspace_name": owner, **_row(record)}
            for record, owner in shared_rows
        ],
        "monthly": [
            {"month": month.strftime("%b"), "amount": float(monthly[_month_key(month)])}
            for month in months
        ],
        "records": [_row(record) for record in filtered],
    }


@router.post("", status_code=status.HTTP_201_CREATED)
def create_revenue(
    payload: RevenueCreate,
    user: User = Depends(get_current_user),
    active: ActiveWorkspace = Depends(get_active_workspace),
    db: Session = Depends(get_db),
):
    _require_financial_workspace(active)
    require_workspace_manager(active)
    if payload.status == "received" and payload.received_on is None:
        payload.received_on = date.today()
    record = RevenueRecord(
        workspace_id=active.workspace.id,
        created_by_user_id=user.id,
        description=payload.description.strip(),
        revenue_source=payload.source,
        partner_name=payload.partner_name.strip() if payload.partner_name else None,
        campaign_name=payload.campaign_name.strip() if payload.campaign_name else None,
        amount=payload.amount,
        currency=payload.currency,
        status=payload.status,
        expected_on=payload.expected_on,
        received_on=payload.received_on,
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return _row(record)


@router.patch("/{record_id}")
def update_revenue(
    record_id: int,
    payload: RevenueUpdate,
    active: ActiveWorkspace = Depends(get_active_workspace),
    db: Session = Depends(get_db),
):
    _require_financial_workspace(active)
    require_workspace_manager(active)
    record = db.scalar(select(RevenueRecord).where(
        RevenueRecord.id == record_id,
        RevenueRecord.workspace_id == active.workspace.id,
    ))
    if record is None:
        raise HTTPException(status_code=404, detail="Revenue record not found.")
    changes = payload.model_dump(exclude_unset=True)
    if changes.get("source") is not None and changes["source"] not in REVENUE_SOURCES:
        raise HTTPException(status_code=422, detail="Choose a valid revenue source.")
    if changes.get("status") is not None and changes["status"] not in {"expected", "received"}:
        raise HTTPException(status_code=422, detail="Status must be expected or received.")
    if changes.get("currency") is not None:
        changes["currency"] = changes["currency"].strip().upper()
    for key, value in changes.items():
        setattr(record, "revenue_source" if key == "source" else key, value.strip() if isinstance(value, str) and key not in {"currency", "status", "source"} else value)
    if "expected_on" in changes or changes.get("status") == "expected":
        record.due_notice_sent = False
        record.overdue_notice_sent = False
    if record.status == "received" and record.received_on is None:
        record.received_on = date.today()
    if record.status == "expected":
        record.received_on = None
    db.commit()
    db.refresh(record)
    return _row(record)


@router.delete("/{record_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_revenue(
    record_id: int,
    active: ActiveWorkspace = Depends(get_active_workspace),
    db: Session = Depends(get_db),
):
    _require_financial_workspace(active)
    require_workspace_manager(active)
    record = db.scalar(select(RevenueRecord).where(
        RevenueRecord.id == record_id,
        RevenueRecord.workspace_id == active.workspace.id,
    ))
    if record is None:
        raise HTTPException(status_code=404, detail="Revenue record not found.")
    db.delete(record)
    db.commit()
