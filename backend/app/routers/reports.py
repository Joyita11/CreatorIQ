from datetime import datetime, timedelta, timezone
import re

from fastapi import APIRouter, Depends, HTTPException, Response, status
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_current_user
from app.models import ReportRun, ScheduledReport, User
from app.notification_service import add_notification
from app.reporting_service import build_report_csv, validate_report_type
from app.workspace_access import ActiveWorkspace, get_active_workspace, require_workspace_manager


router = APIRouter(prefix="/reports", tags=["reports"])


class ScheduleCreate(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    report_type: str
    cadence: str

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        value = value.strip()
        if len(value) < 2:
            raise ValueError("Schedule name must contain at least two characters.")
        return value


class ScheduleUpdate(BaseModel):
    is_active: bool


class ReportRunCreate(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    report_type: str

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        value = value.strip()
        if len(value) < 2:
            raise ValueError("Report name must contain at least two characters.")
        return value


def next_occurrence(now: datetime, cadence: str) -> datetime:
    if cadence == "weekly":
        return now + timedelta(days=7)
    year, month = now.year, now.month + 1
    if month == 13:
        year, month = year + 1, 1
    day = min(now.day, 28)
    return now.replace(year=year, month=month, day=day)


def _schedule_view(item: ScheduledReport) -> dict:
    return {
        "id": item.id,
        "name": item.name,
        "report_type": item.report_type,
        "cadence": item.cadence,
        "is_active": item.is_active,
        "next_run_at": item.next_run_at.isoformat() if item.next_run_at else None,
        "last_run_at": item.last_run_at.isoformat() if item.last_run_at else None,
    }


def _run_view(item: ReportRun) -> dict:
    return {
        "id": item.id,
        "name": item.name,
        "report_type": item.report_type,
        "file_name": item.file_name,
        "status": item.status,
        "error_message": item.error_message,
        "created_at": item.created_at.isoformat() if item.created_at else None,
        "download_url": f"/api/reports/runs/{item.id}/download" if item.status == "ready" else None,
    }


def _file_name(name: str, run_id: int) -> str:
    slug = re.sub(r"[^a-zA-Z0-9]+", "-", name).strip("-").lower()[:60] or "creatoriq-report"
    return f"{slug}-{run_id}.csv"


def create_report_run(
    db: Session,
    workspace_id: int,
    created_by_user_id: int | None,
    name: str,
    report_type: str,
    workspace,
    schedule_id: int | None = None,
) -> ReportRun:
    content = build_report_csv(db, workspace, report_type)
    item = ReportRun(
        workspace_id=workspace_id,
        scheduled_report_id=schedule_id,
        created_by_user_id=created_by_user_id,
        name=name,
        report_type=report_type,
        file_name="report.csv",
        csv_content=content,
        status="ready",
    )
    db.add(item)
    db.flush()
    item.file_name = _file_name(name, item.id)
    return item


@router.get("/types")
def available_report_types(active: ActiveWorkspace = Depends(get_active_workspace)):
    kinds = [{"id": "content", "label": "Content performance"}]
    if active.workspace.workspace_type in {"creator", "marketing"}:
        kinds.append({"id": "revenue", "label": "Revenue summary" if active.workspace.workspace_type == "marketing" else "Creator revenue"})
    if active.workspace.workspace_type == "marketing":
        kinds.append({"id": "campaigns", "label": "Campaign summary"})
    return {"types": kinds}


@router.get("/schedules")
def list_schedules(
    active: ActiveWorkspace = Depends(get_active_workspace),
    db: Session = Depends(get_db),
):
    rows = db.scalars(
        select(ScheduledReport)
        .where(ScheduledReport.workspace_id == active.workspace.id)
        .order_by(ScheduledReport.created_at.desc())
    ).all()
    return {"can_edit": active.membership.role in {"owner", "manager"}, "schedules": [_schedule_view(item) for item in rows]}


@router.post("/schedules", status_code=status.HTTP_201_CREATED)
def create_schedule(
    payload: ScheduleCreate,
    user: User = Depends(get_current_user),
    active: ActiveWorkspace = Depends(get_active_workspace),
    db: Session = Depends(get_db),
):
    require_workspace_manager(active)
    if payload.cadence not in {"weekly", "monthly"}:
        raise HTTPException(status_code=422, detail="Cadence must be weekly or monthly.")
    validate_report_type(active.workspace, payload.report_type)
    now = datetime.now(timezone.utc)
    item = ScheduledReport(
        workspace_id=active.workspace.id,
        created_by_user_id=user.id,
        name=payload.name.strip(),
        report_type=payload.report_type,
        cadence=payload.cadence,
        next_run_at=next_occurrence(now, payload.cadence),
        is_active=True,
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return _schedule_view(item)


@router.patch("/schedules/{schedule_id}")
def update_schedule(
    schedule_id: int,
    payload: ScheduleUpdate,
    active: ActiveWorkspace = Depends(get_active_workspace),
    db: Session = Depends(get_db),
):
    require_workspace_manager(active)
    item = db.scalar(select(ScheduledReport).where(
        ScheduledReport.id == schedule_id,
        ScheduledReport.workspace_id == active.workspace.id,
    ))
    if item is None:
        raise HTTPException(status_code=404, detail="Scheduled report not found.")
    item.is_active = payload.is_active
    db.commit()
    db.refresh(item)
    return _schedule_view(item)


@router.delete("/schedules/{schedule_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_schedule(
    schedule_id: int,
    active: ActiveWorkspace = Depends(get_active_workspace),
    db: Session = Depends(get_db),
):
    require_workspace_manager(active)
    item = db.scalar(select(ScheduledReport).where(
        ScheduledReport.id == schedule_id,
        ScheduledReport.workspace_id == active.workspace.id,
    ))
    if item is None:
        raise HTTPException(status_code=404, detail="Scheduled report not found.")
    db.delete(item)
    db.commit()


@router.post("/runs", status_code=status.HTTP_201_CREATED)
def run_report(
    payload: ReportRunCreate,
    user: User = Depends(get_current_user),
    active: ActiveWorkspace = Depends(get_active_workspace),
    db: Session = Depends(get_db),
):
    validate_report_type(active.workspace, payload.report_type)
    item = create_report_run(
        db, active.workspace.id, user.id, payload.name.strip(), payload.report_type, active.workspace
    )
    db.commit()
    db.refresh(item)
    return _run_view(item)


@router.post("/schedules/{schedule_id}/run-now", status_code=status.HTTP_201_CREATED)
def run_schedule_now(
    schedule_id: int,
    user: User = Depends(get_current_user),
    active: ActiveWorkspace = Depends(get_active_workspace),
    db: Session = Depends(get_db),
):
    item = db.scalar(select(ScheduledReport).where(
        ScheduledReport.id == schedule_id,
        ScheduledReport.workspace_id == active.workspace.id,
    ))
    if item is None:
        raise HTTPException(status_code=404, detail="Scheduled report not found.")
    run = create_report_run(
        db, active.workspace.id, user.id, item.name, item.report_type, active.workspace, item.id
    )
    item.last_run_at = datetime.now(timezone.utc)
    add_notification(
        db, user.id, "report", "Report is ready", f"{item.name} is ready to download.",
        href="/reports", workspace_id=active.workspace.id,
    )
    db.commit()
    db.refresh(run)
    return _run_view(run)


@router.get("/runs")
def list_runs(
    active: ActiveWorkspace = Depends(get_active_workspace),
    db: Session = Depends(get_db),
):
    items = db.scalars(
        select(ReportRun)
        .where(ReportRun.workspace_id == active.workspace.id)
        .order_by(ReportRun.created_at.desc())
        .limit(30)
    ).all()
    return {"runs": [_run_view(item) for item in items]}


@router.get("/runs/{run_id}/download")
def download_run(
    run_id: int,
    active: ActiveWorkspace = Depends(get_active_workspace),
    db: Session = Depends(get_db),
):
    item = db.scalar(select(ReportRun).where(
        ReportRun.id == run_id,
        ReportRun.workspace_id == active.workspace.id,
    ))
    if item is None:
        raise HTTPException(status_code=404, detail="Report file not found.")
    if item.status != "ready":
        raise HTTPException(status_code=409, detail=item.error_message or "This report could not be generated.")
    return Response(
        content=item.csv_content,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{item.file_name}"', "Cache-Control": "no-store"},
    )
