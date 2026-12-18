from datetime import date, datetime, timezone
import logging

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.models import RevenueRecord, ScheduledReport, Workspace
from app.notification_service import add_notification, notify_workspace
from app.routers.reports import create_report_run, next_occurrence


logger = logging.getLogger(__name__)


def process_automations_once() -> None:
    now = datetime.now(timezone.utc)
    today = now.date()
    with SessionLocal() as db:
        _process_scheduled_reports(db, now)
        _process_revenue_alerts(db, today)


def _process_scheduled_reports(db: Session, now: datetime) -> None:
    due_ids = db.scalars(
        select(ScheduledReport.id)
        .where(ScheduledReport.is_active.is_(True), ScheduledReport.next_run_at <= now)
        .order_by(ScheduledReport.next_run_at)
        .limit(25)
    ).all()
    for schedule_id in due_ids:
        schedule = db.get(ScheduledReport, schedule_id)
        if schedule is None or not schedule.is_active:
            continue
        workspace = db.get(Workspace, schedule.workspace_id)
        if workspace is None:
            continue
        try:
            run = create_report_run(
                db,
                workspace.id,
                schedule.created_by_user_id,
                schedule.name,
                schedule.report_type,
                workspace,
                schedule.id,
            )
            add_notification(
                db,
                schedule.created_by_user_id,
                "report",
                "Scheduled report is ready",
                f"{schedule.name} is ready to download.",
                href="/reports",
                workspace_id=workspace.id,
                dedupe_key=f"report-run:{run.id}:{schedule.created_by_user_id}",
            )
        except Exception as error:
            db.rollback()
            logger.exception("Scheduled report %s failed.", schedule_id)
            schedule = db.get(ScheduledReport, schedule_id)
            if schedule is None:
                continue
            from app.models import ReportRun

            failed = ReportRun(
                workspace_id=schedule.workspace_id,
                scheduled_report_id=schedule.id,
                created_by_user_id=schedule.created_by_user_id,
                name=schedule.name,
                report_type=schedule.report_type,
                file_name="report-failed.csv",
                status="failed",
                error_message=str(error)[:1000],
                csv_content="",
            )
            db.add(failed)
            add_notification(
                db,
                schedule.created_by_user_id,
                "report",
                "Scheduled report failed",
                f"{schedule.name} could not be generated. Review the Reports page and try again.",
                href="/reports",
                workspace_id=schedule.workspace_id,
                dedupe_key=f"report-failed:{schedule.id}:{int(now.timestamp())}",
            )
        schedule.last_run_at = now
        schedule.next_run_at = next_occurrence(now, schedule.cadence)
        db.commit()


def _process_revenue_alerts(db: Session, today: date) -> None:
    records = db.scalars(
        select(RevenueRecord).where(
            RevenueRecord.status == "expected",
            RevenueRecord.expected_on.is_not(None),
            RevenueRecord.expected_on <= today,
        )
    ).all()
    changed = False
    for record in records:
        if record.expected_on == today and not record.due_notice_sent:
            notify_workspace(
                db,
                record.workspace_id,
                "revenue_due",
                "Revenue due today",
                f"{record.description} is due today.",
                href="/revenue",
                dedupe_key=f"revenue-due:{record.id}",
            )
            record.due_notice_sent = True
            changed = True
        elif record.expected_on < today and not record.overdue_notice_sent:
            notify_workspace(
                db,
                record.workspace_id,
                "revenue_overdue",
                "Revenue is overdue",
                f"{record.description} was due on {record.expected_on.isoformat()}.",
                href="/revenue",
                dedupe_key=f"revenue-overdue:{record.id}",
            )
            record.overdue_notice_sent = True
            changed = True
    if changed:
        db.commit()
