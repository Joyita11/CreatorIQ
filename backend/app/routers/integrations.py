import csv
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
import io
import logging
import re
import secrets
from threading import Lock
from urllib.parse import urlencode, urlsplit

import httpx
from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import RedirectResponse
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.config import (
    FRONTEND_URL,
    LINKEDIN_CONFIGURED,
    LINKEDIN_REDIRECT_URI,
    META_CONFIGURED,
    META_REDIRECT_URI,
    YOUTUBE_CLIENT_ID,
    YOUTUBE_CLIENT_SECRET,
    YOUTUBE_CONFIGURED,
    YOUTUBE_REDIRECT_URI,
)
from app.database import get_db
from app.dependencies import get_current_user
from app.models import (
    AudienceBreakdownSnapshot,
    ChannelMetricSnapshot,
    ContentItem,
    ContentMetricSnapshot,
    OAuthState,
    SocialAccount,
    SyncRun,
    User,
    Workspace,
    WorkspaceMembership,
)
from app.reporting_service import invalidate_creator_content_exports
from app.retention import purge_expired_youtube_data
from app.token_vault import decrypt_token, encrypt_token
from app.workspace_access import (
    ActiveWorkspace,
    can_access_account,
    get_accessible_accounts,
    get_active_workspace,
    require_workspace_manager,
)


router = APIRouter(prefix="/integrations", tags=["integrations"])
logger = logging.getLogger(__name__)
YOUTUBE_AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
YOUTUBE_TOKEN_URL = "https://oauth2.googleapis.com/token"
YOUTUBE_API = "https://www.googleapis.com/youtube/v3"
ANALYTICS_API = "https://youtubeanalytics.googleapis.com/v2/reports"
YOUTUBE_REPORTING_API = "https://youtubereporting.googleapis.com/v1"
YOUTUBE_REACH_REPORT_TYPE = "channel_reach_basic_a1"
_YOUTUBE_SYNC_LOCKS: dict[int, Lock] = {}
_YOUTUBE_SYNC_LOCKS_GUARD = Lock()


def _youtube_sync_lock(account_id: int) -> Lock:
    with _YOUTUBE_SYNC_LOCKS_GUARD:
        return _YOUTUBE_SYNC_LOCKS.setdefault(account_id, Lock())
YOUTUBE_SCOPES = [
    "openid",
    "email",
    "https://www.googleapis.com/auth/youtube.readonly",
    "https://www.googleapis.com/auth/yt-analytics.readonly",
]


class ProviderError(Exception):
    pass


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _aware(value: datetime | None) -> datetime | None:
    if value is not None and value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value


def _safe_error_code(value: str | None) -> str:
    allowed = {"access_denied", "invalid_request", "temporarily_unavailable", "server_error"}
    return value if value in allowed else "connection_failed"


def _provider_json(response: httpx.Response) -> dict:
    try:
        payload = response.json()
    except ValueError:
        payload = {}
    if response.is_error:
        error = payload.get("error", {}) if isinstance(payload, dict) else {}
        description = payload.get("error_description", "") if isinstance(payload, dict) else ""
        if isinstance(error, dict):
            detail = error.get("message") or description
        else:
            code = str(error or "").strip()
            detail = ": ".join(part for part in (code, str(description).strip()) if part)
        raise ProviderError(detail or f"The provider returned HTTP {response.status_code}.")
    return payload if isinstance(payload, dict) else {}


def _get_json(url: str, access_token: str, params: dict | None = None) -> dict:
    try:
        response = httpx.get(
            url,
            params=params,
            headers={"Authorization": f"Bearer {access_token}"},
            timeout=30,
        )
    except httpx.HTTPError as exc:
        raise ProviderError("YouTube could not be reached. Check the connection and try again.") from exc
    return _provider_json(response)


def _post_json(url: str, access_token: str, payload: dict) -> dict:
    try:
        response = httpx.post(
            url,
            json=payload,
            headers={"Authorization": f"Bearer {access_token}"},
            timeout=30,
        )
    except httpx.HTTPError as exc:
        raise ProviderError("YouTube could not be reached. Check the connection and try again.") from exc
    return _provider_json(response)


def _ensure_youtube_reach_job(access_token: str) -> tuple[str, bool]:
    page_token = None
    while True:
        params = {"pageSize": 100}
        if page_token:
            params["pageToken"] = page_token
        payload = _get_json(f"{YOUTUBE_REPORTING_API}/jobs", access_token, params)
        for job in payload.get("jobs", []):
            if job.get("reportTypeId") == YOUTUBE_REACH_REPORT_TYPE:
                return job["id"], False
        page_token = payload.get("nextPageToken")
        if not page_token:
            break

    created = _post_json(
        f"{YOUTUBE_REPORTING_API}/jobs",
        access_token,
        {"reportTypeId": YOUTUBE_REACH_REPORT_TYPE, "name": "CreatorIQ video reach and impressions"},
    )
    job_id = created.get("id")
    if not job_id:
        raise ProviderError("YouTube did not return a reach reporting job ID.")
    return job_id, True


def _list_youtube_reach_reports(access_token: str, job_id: str, created_after: datetime | None) -> list[dict]:
    reports: list[dict] = []
    page_token = None
    while True:
        params = {"pageSize": 100}
        if created_after:
            params["createdAfter"] = created_after.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")
        if page_token:
            params["pageToken"] = page_token
        payload = _get_json(f"{YOUTUBE_REPORTING_API}/jobs/{job_id}/reports", access_token, params)
        reports.extend(payload.get("reports", []))
        page_token = payload.get("nextPageToken")
        if not page_token:
            return reports


def _download_youtube_report(access_token: str, download_url: str) -> list[dict]:
    parsed_url = urlsplit(download_url)
    host = parsed_url.hostname or ""
    if parsed_url.scheme != "https" or not (host == "youtubereporting.googleapis.com" or host.endswith(".googleapis.com")):
        raise ProviderError("YouTube returned an unexpected URL for its reach report.")
    try:
        response = httpx.get(
            download_url,
            headers={"Authorization": f"Bearer {access_token}"},
            timeout=60,
        )
    except httpx.HTTPError as exc:
        raise ProviderError("YouTube's reach report download failed. Try syncing again.") from exc
    if response.is_error:
        raise ProviderError(f"YouTube's reach report download returned HTTP {response.status_code}.")
    try:
        reader = csv.DictReader(io.StringIO(response.content.decode("utf-8-sig")))
        return [dict(row) for row in reader]
    except (UnicodeDecodeError, csv.Error) as exc:
        raise ProviderError("YouTube returned a reach report in an unreadable format.") from exc


def _exchange_code(code: str) -> dict:
    try:
        response = httpx.post(
            YOUTUBE_TOKEN_URL,
            data={
                "code": code,
                "client_id": YOUTUBE_CLIENT_ID,
                "client_secret": YOUTUBE_CLIENT_SECRET,
                "redirect_uri": YOUTUBE_REDIRECT_URI,
                "grant_type": "authorization_code",
            },
            timeout=30,
        )
    except httpx.HTTPError as exc:
        raise ProviderError("Google sign-in could not be reached. Please try again.") from exc
    return _provider_json(response)


def _refresh_access_token(account: SocialAccount, db: Session) -> str:
    access_expires = _aware(account.access_token_expires_at)
    if access_expires and access_expires > _utcnow() + timedelta(minutes=2):
        try:
            return decrypt_token(account.access_token_encrypted)
        except ValueError as exc:
            raise ProviderError(str(exc)) from exc
    if not account.refresh_token_encrypted:
        raise ProviderError("YouTube needs permission again. Reconnect the account from Settings.")
    try:
        refresh_token = decrypt_token(account.refresh_token_encrypted)
        response = httpx.post(
            YOUTUBE_TOKEN_URL,
            data={
                "client_id": YOUTUBE_CLIENT_ID,
                "client_secret": YOUTUBE_CLIENT_SECRET,
                "refresh_token": refresh_token,
                "grant_type": "refresh_token",
            },
            timeout=30,
        )
        payload = _provider_json(response)
    except ValueError as exc:
        logger.warning("YouTube token could not be decrypted for account %s: %s", account.id, exc)
        raise ProviderError("The saved YouTube permission cannot be read. Reconnect the account from Settings.") from exc
    except httpx.HTTPError as exc:
        logger.warning("Google token refresh could not reach the provider for account %s: %s", account.id, type(exc).__name__)
        raise ProviderError("Google's token service could not be reached. Check the connection and retry.") from exc
    except ProviderError as exc:
        detail = str(exc)
        logger.warning("Google rejected token refresh for YouTube account %s: %s", account.id, detail[:200])
        lowered = detail.lower()
        if "invalid_client" in lowered:
            raise ProviderError("Google rejected the OAuth client credentials. Check YOUTUBE_CLIENT_ID and YOUTUBE_CLIENT_SECRET in the API service Environment settings.") from exc
        if "invalid_grant" in lowered or "expired" in lowered or "revoked" in lowered:
            raise ProviderError("YouTube permission expired or was revoked. Reconnect the account from Settings.") from exc
        raise ProviderError(f"Google could not refresh YouTube access: {detail}") from exc
    new_access = payload.get("access_token")
    if not new_access:
        raise ProviderError("YouTube did not return a refreshed access token. Reconnect the account.")
    account.access_token_encrypted = encrypt_token(new_access)
    account.access_token_expires_at = _utcnow() + timedelta(seconds=int(payload.get("expires_in", 3600)))
    db.flush()
    return new_access


def _revoke_account(account: SocialAccount) -> None:
    """Best-effort Google grant revocation; local deletion still proceeds offline."""
    try:
        encrypted = account.refresh_token_encrypted or account.access_token_encrypted
        token = decrypt_token(encrypted)
        httpx.post("https://oauth2.googleapis.com/revoke", data={"token": token}, timeout=10)
    except (ValueError, httpx.HTTPError):
        pass


def _parse_duration(value: str | None) -> int | None:
    if not value:
        return None
    match = re.fullmatch(r"PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", value)
    if not match:
        return None
    hours, minutes, seconds = (int(part or 0) for part in match.groups())
    return hours * 3600 + minutes * 60 + seconds


def _parse_datetime(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


def _to_int(value) -> int | None:
    try:
        return int(float(value)) if value is not None else None
    except (ValueError, TypeError):
        return None


def _to_nonnegative_int(value) -> int | None:
    parsed = _to_int(value)
    return parsed if parsed is not None and parsed >= 0 else None


def _to_float(value) -> float | None:
    try:
        return float(value) if value is not None else None
    except (ValueError, TypeError):
        return None


def _report_rows(payload: dict) -> list[dict]:
    headers = [entry.get("name") for entry in payload.get("columnHeaders", [])]
    return [dict(zip(headers, values)) for values in payload.get("rows", [])]


def _analytics_report(
    access_token: str,
    start: date,
    end: date,
    metrics: str,
    dimensions: str,
    *,
    sort: str | None = None,
    max_results: int | None = None,
    filters: str | None = None,
    paginate: bool = True,
) -> list[dict]:
    params = {
        "ids": "channel==MINE",
        "startDate": start.isoformat(),
        "endDate": end.isoformat(),
        "metrics": metrics,
        "dimensions": dimensions,
        "maxResults": max_results or 200,
    }
    if sort:
        params["sort"] = sort
    if filters:
        params["filters"] = filters

    rows: list[dict] = []
    start_index = 1
    while True:
        params["startIndex"] = start_index
        payload = _get_json(ANALYTICS_API, access_token, params)
        page_rows = _report_rows(payload)
        rows.extend(page_rows)
        if not paginate or len(page_rows) < params["maxResults"]:
            break
        start_index += len(page_rows)
    return rows


def _fetch_channel(access_token: str) -> dict:
    payload = _get_json(
        f"{YOUTUBE_API}/channels",
        access_token,
        {"part": "id,snippet,statistics,contentDetails", "mine": "true", "maxResults": 1},
    )
    items = payload.get("items", [])
    if not items:
        raise ProviderError("No YouTube channel was found for this Google account.")
    return items[0]


def _fetch_recent_videos(access_token: str, uploads_playlist_id: str) -> list[dict]:
    video_ids: list[str] = []
    page_token = None
    # Keeping the first sync bounded protects the creator's API quota.
    while len(video_ids) < 100:
        params = {"part": "contentDetails", "playlistId": uploads_playlist_id, "maxResults": 50}
        if page_token:
            params["pageToken"] = page_token
        payload = _get_json(f"{YOUTUBE_API}/playlistItems", access_token, params)
        video_ids.extend(
            item.get("contentDetails", {}).get("videoId")
            for item in payload.get("items", [])
            if item.get("contentDetails", {}).get("videoId")
        )
        page_token = payload.get("nextPageToken")
        if not page_token:
            break

    return _fetch_videos_by_ids(access_token, video_ids[:100])


def _fetch_videos_by_ids(access_token: str, video_ids: list[str]) -> list[dict]:
    result: list[dict] = []
    for offset in range(0, len(video_ids), 50):
        payload = _get_json(
            f"{YOUTUBE_API}/videos",
            access_token,
            {"part": "snippet,contentDetails,statistics", "id": ",".join(video_ids[offset:offset + 50])},
        )
        result.extend(payload.get("items", []))
    return result


def _upsert_youtube_content_counters(db: Session, content_id: int, snapshot_date: date, statistics: dict) -> None:
    fields = {"viewCount": "views", "likeCount": "likes", "commentCount": "comments"}
    present = [source for source in fields if source in statistics]
    if not present:
        return
    row = db.scalar(
        select(ContentMetricSnapshot).where(
            ContentMetricSnapshot.content_item_id == content_id,
            ContentMetricSnapshot.snapshot_date == snapshot_date,
            ContentMetricSnapshot.range_days == 0,
        )
    )
    if row is None:
        row = ContentMetricSnapshot(
            content_item_id=content_id,
            snapshot_date=snapshot_date,
            range_days=0,
            range_start_date=snapshot_date,
            range_end_date=snapshot_date,
            metric_basis="counter",
        )
        db.add(row)
    row.metric_basis = "counter"
    for source in present:
        setattr(row, fields[source], _to_nonnegative_int(statistics.get(source)))


def _upsert_youtube_content_items(
    db: Session,
    account_id: int,
    videos: list[dict],
    content_by_external_id: dict[str, ContentItem],
) -> None:
    counter_updates: list[tuple[ContentItem, dict]] = []
    for video in videos:
        external_id = video.get("id")
        if not external_id:
            continue
        video_snippet = video.get("snippet", {})
        details = video.get("contentDetails", {})
        thumbnails = video_snippet.get("thumbnails", {})
        thumbnail = next(
            (entry.get("url") for key in ("maxres", "high", "medium", "default") if (entry := thumbnails.get(key))),
            None,
        )
        tags = [str(tag).strip().lstrip("#") for tag in video_snippet.get("tags", []) if str(tag).strip()]
        content = content_by_external_id.get(external_id)
        if content is None:
            content = db.scalar(
                select(ContentItem).where(
                    ContentItem.social_account_id == account_id,
                    ContentItem.external_content_id == external_id,
                )
            )
        if content is None:
            content = ContentItem(social_account_id=account_id, external_content_id=external_id, title="")
            db.add(content)
        content.title = (video_snippet.get("title") or "Untitled video")[:500]
        content.description = video_snippet.get("description") or None
        content.url = f"https://www.youtube.com/watch?v={external_id}"
        content.thumbnail_url = thumbnail
        content.published_at = _parse_datetime(video_snippet.get("publishedAt"))
        content.duration_seconds = _parse_duration(details.get("duration"))
        content.content_type = "video"
        content.tags = tags
        content.metadata_refreshed_at = _utcnow()
        content_by_external_id[external_id] = content
        counter_updates.append((content, video.get("statistics") or {}))

    if counter_updates:
        db.flush()
        snapshot_date = datetime.now(timezone.utc).date()
        for content, statistics in counter_updates:
            if content.id is not None:
                _upsert_youtube_content_counters(db, content.id, snapshot_date, statistics)


def _upsert_channel_metric(db: Session, account_id: int, metric_date: date, values: dict, subscriber_count: int | None):
    row = db.scalar(
        select(ChannelMetricSnapshot).where(
            ChannelMetricSnapshot.social_account_id == account_id,
            ChannelMetricSnapshot.metric_date == metric_date,
        )
    )
    if row is None:
        row = ChannelMetricSnapshot(social_account_id=account_id, metric_date=metric_date)
        db.add(row)
    row.views = _to_nonnegative_int(values.get("views"))
    row.likes = _to_nonnegative_int(values.get("likes"))
    row.comments = _to_nonnegative_int(values.get("comments"))
    row.shares = _to_nonnegative_int(values.get("shares"))
    row.estimated_minutes_watched = _to_float(values.get("estimatedMinutesWatched"))
    row.average_view_duration_seconds = _to_float(values.get("averageViewDuration"))
    row.average_view_percentage = _to_float(values.get("averageViewPercentage"))
    row.subscribers_gained = _to_nonnegative_int(values.get("subscribersGained"))
    row.subscribers_lost = _to_nonnegative_int(values.get("subscribersLost"))
    row.subscriber_count = _to_nonnegative_int(subscriber_count)


def _upsert_content_metric(db: Session, content_id: int, snapshot_date: date, range_days: int, start: date, end: date, values: dict):
    row = db.scalar(
        select(ContentMetricSnapshot).where(
            ContentMetricSnapshot.content_item_id == content_id,
            ContentMetricSnapshot.snapshot_date == snapshot_date,
            ContentMetricSnapshot.range_days == range_days,
        )
    )
    if row is None:
        row = ContentMetricSnapshot(content_item_id=content_id, snapshot_date=snapshot_date)
        db.add(row)
    row.range_days = range_days
    row.range_start_date = start
    row.range_end_date = end
    row.views = _to_nonnegative_int(values.get("views"))
    row.likes = _to_nonnegative_int(values.get("likes"))
    row.comments = _to_nonnegative_int(values.get("comments"))
    row.shares = _to_nonnegative_int(values.get("shares"))
    row.estimated_minutes_watched = _to_float(values.get("estimatedMinutesWatched"))
    row.average_view_duration_seconds = _to_float(values.get("averageViewDuration"))
    row.average_view_percentage = _to_float(values.get("averageViewPercentage"))


def _upsert_audience_rows(db: Session, account_id: int, snapshot_date: date, range_days: int, category: str, rows: list[dict]):
    if not rows:
        return
    db.execute(
        delete(AudienceBreakdownSnapshot).where(
            AudienceBreakdownSnapshot.social_account_id == account_id,
            AudienceBreakdownSnapshot.snapshot_date == snapshot_date,
            AudienceBreakdownSnapshot.range_days == range_days,
            AudienceBreakdownSnapshot.category == category,
        )
    )
    for values in rows:
        segment = values.get("country") if category == "country" else " / ".join(
            str(values.get(key, "")) for key in ("ageGroup", "gender") if values.get(key)
        )
        if not segment:
            continue
        db.add(
            AudienceBreakdownSnapshot(
                social_account_id=account_id,
                snapshot_date=snapshot_date,
                range_days=range_days,
                category=category,
                segment=segment,
                views=_to_int(values.get("views")),
                viewer_percentage=_to_float(values.get("viewerPercentage")),
            )
        )


def _upsert_daily_audience_metric(
    db: Session,
    account_id: int,
    metric_date: date,
    category: str,
    segment: str,
    count: int | None,
    percentage: float | None = None,
) -> None:
    row = db.scalar(
        select(AudienceBreakdownSnapshot).where(
            AudienceBreakdownSnapshot.social_account_id == account_id,
            AudienceBreakdownSnapshot.snapshot_date == metric_date,
            AudienceBreakdownSnapshot.range_days == 0,
            AudienceBreakdownSnapshot.category == category,
            AudienceBreakdownSnapshot.segment == segment,
        )
    )
    if row is None:
        row = AudienceBreakdownSnapshot(
            social_account_id=account_id,
            snapshot_date=metric_date,
            range_days=0,
            category=category,
            segment=segment,
        )
        db.add(row)
    row.views = _to_nonnegative_int(count)
    row.viewer_percentage = percentage if percentage is not None and 0 <= percentage <= 100 else None


def _fetch_youtube_reach_reports(access_token: str, last_synced_at: datetime | None) -> dict:
    job_id, job_created = _ensure_youtube_reach_job(access_token)
    last_sync = _aware(last_synced_at)
    created_after = last_sync - timedelta(days=3) if last_sync else None
    reports = _list_youtube_reach_reports(access_token, job_id, created_after)

    latest_by_period: dict[tuple[str, str], dict] = {}
    for report in reports:
        period = (report.get("startTime", ""), report.get("endTime", ""))
        previous = latest_by_period.get(period)
        if previous is None or report.get("createTime", "") > previous.get("createTime", ""):
            latest_by_period[period] = report

    report_rows = []
    for report in latest_by_period.values():
        download_url = report.get("downloadUrl")
        if not download_url:
            continue
        for values in _download_youtube_report(access_token, download_url):
            try:
                metric_date = date.fromisoformat((values.get("date") or "").strip())
            except ValueError:
                continue
            ctr = _to_float(values.get("video_thumbnail_impressions_ctr"))
            video_id = (values.get("video_id") or "").strip() or "__channel__"
            report_rows.append({
                "metric_date": metric_date,
                "video_id": video_id,
                "impressions": _to_nonnegative_int(values.get("video_thumbnail_impressions")),
                "ctr": ctr,
            })
    return {"job_created": job_created, "reports": len(latest_by_period), "rows": report_rows}


def _sync_youtube(account: SocialAccount, db: Session, run: SyncRun, days: int) -> dict:
    access_token = _refresh_access_token(account, db)
    last_synced_at = account.last_synced_at
    # Commit a refreshed token before making provider requests so SQLite does not
    # hold a write transaction open while waiting on YouTube.
    db.commit()
    channel = _fetch_channel(access_token)
    channel_id = channel.get("id", "")
    snippet = channel.get("snippet", {})
    statistics = channel.get("statistics", {})
    uploads_id = channel.get("contentDetails", {}).get("relatedPlaylists", {}).get("uploads")
    subscriber_count = _to_int(statistics.get("subscriberCount"))
    if not uploads_id:
        raise ProviderError("YouTube did not return the channel uploads playlist.")

    recent_video_items = _fetch_recent_videos(access_token, uploads_id)

    today = _utcnow().date()
    report_end = today - timedelta(days=3)
    report_start = report_end - timedelta(days=days - 1)
    warnings: list[str] = []
    with ThreadPoolExecutor(max_workers=5) as executor:
        daily_future = executor.submit(
            _analytics_report,
            access_token,
            report_start,
            report_end,
            "views,likes,comments,shares,estimatedMinutesWatched,averageViewDuration,averageViewPercentage,subscribersGained,subscribersLost",
            "day",
            sort="day",
        )
        video_future = executor.submit(
            _analytics_report,
            access_token,
            report_start,
            report_end,
            "views,likes,comments,shares,estimatedMinutesWatched,averageViewDuration,averageViewPercentage",
            "video",
            sort="-views",
            max_results=200,
            paginate=False,
        )
        country_future = executor.submit(
            _analytics_report,
            access_token,
            report_start,
            report_end,
            "views",
            "country",
        )
        demographics_future = executor.submit(
            _analytics_report,
            access_token,
            report_start,
            report_end,
            "viewerPercentage",
            "ageGroup,gender",
            filters=f"playlist=={uploads_id}",
        )
        reach_future = executor.submit(_fetch_youtube_reach_reports, access_token, last_synced_at)

        daily_rows = daily_future.result()
        video_rows = video_future.result()
        optional_rows = {}
        for category, future in (("country", country_future), ("demographics", demographics_future)):
            try:
                optional_rows[category] = future.result()
            except ProviderError as exc:
                optional_rows[category] = []
                warnings.append(f"{category} report was unavailable from YouTube: {exc}")
        try:
            reach_result = reach_future.result()
        except ProviderError as exc:
            reach_result = None
            warnings.append(f"Reach and impression reports are unavailable: {exc}")

    historical_video_ids = list(dict.fromkeys(values.get("video", "") for values in video_rows if values.get("video")))
    recent_video_ids = {item.get("id") for item in recent_video_items}
    missing_video_ids = [video_id for video_id in historical_video_ids if video_id not in recent_video_ids]
    historical_video_items = _fetch_videos_by_ids(access_token, missing_video_ids) if missing_video_ids else []

    # Finish provider/network work before writing analytics, reducing SQLite lock
    # time and allowing independent YouTube reports to complete in parallel.
    videos_by_id = {item.get("id"): item for item in recent_video_items if item.get("id")}
    videos_by_id.update({item.get("id"): item for item in historical_video_items if item.get("id")})
    content_by_external_id: dict[str, ContentItem] = {}
    _upsert_youtube_content_items(db, account.id, list(videos_by_id.values()), content_by_external_id)

    for values in daily_rows:
        try:
            metric_date = date.fromisoformat(values.get("day", ""))
        except ValueError:
            continue
        _upsert_channel_metric(db, account.id, metric_date, values, subscriber_count)

    for values in video_rows:
        content = content_by_external_id.get(values.get("video", ""))
        if content is not None:
            _upsert_content_metric(db, content.id, report_end, days, report_start, report_end, values)

    for category, rows in optional_rows.items():
        _upsert_audience_rows(db, account.id, report_end, days, category, rows)

    if reach_result:
        for row in reach_result["rows"]:
            _upsert_daily_audience_metric(
                db,
                account.id,
                row["metric_date"],
                "reach",
                row["video_id"],
                row["impressions"],
                row["ctr"],
            )
        if reach_result["job_created"]:
            warnings.append("YouTube's reach report job was created. Its first daily report can take up to 48 hours to arrive.")
        elif not reach_result["reports"]:
            warnings.append("YouTube's reach report is still waiting for daily processing. Try syncing again after 48 hours.")

    account.external_account_id = channel_id
    account.display_name = snippet.get("title") or account.display_name
    account.handle = snippet.get("customUrl")
    account.avatar_url = next(
        (entry.get("url") for key in ("high", "medium", "default") if (entry := snippet.get("thumbnails", {}).get(key))),
        account.avatar_url,
    )
    account.last_synced_at = _utcnow()
    purge_expired_youtube_data(db)
    run.content_count = len(content_by_external_id)
    run.status = "partial" if warnings else "completed"
    run.error_message = " ".join(warnings) if warnings else None
    run.finished_at = _utcnow()
    db.commit()
    return {
        "status": run.status,
        "content_count": run.content_count,
        "daily_points": len(daily_rows),
        "report_start_date": report_start.isoformat(),
        "report_end_date": report_end.isoformat(),
        "range_days": days,
        "warnings": warnings,
    }


@router.get("/status")
def integration_status(active: ActiveWorkspace = Depends(get_active_workspace), db: Session = Depends(get_db)):
    accounts = get_accessible_accounts(db, active.workspace)
    return {
        "youtube_configured": YOUTUBE_CONFIGURED,
        "providers": {
            "youtube": YOUTUBE_CONFIGURED,
            "instagram": META_CONFIGURED,
            "facebook": META_CONFIGURED,
            "linkedin": LINKEDIN_CONFIGURED,
        },
        "redirect_uris": {
            "youtube": YOUTUBE_REDIRECT_URI,
            "instagram": META_REDIRECT_URI,
            "facebook": META_REDIRECT_URI,
            "linkedin": LINKEDIN_REDIRECT_URI,
        },
        "accounts": [
            {
                "id": account.id,
                "platform": account.platform,
                "display_name": account.display_name,
                "handle": account.handle,
                "avatar_url": account.avatar_url,
                "last_synced_at": _aware(account.last_synced_at),
                "can_sync": can_access_account(db, active, account, "sync"),
                "can_disconnect": can_access_account(db, active, account, "manage"),
                "is_shared": active.workspace.workspace_type != "creator" and account.workspace_id != active.workspace.id,
            }
            for account in accounts
        ],
    }


@router.post("/youtube/connect-url")
def youtube_connect_url(
    user: User = Depends(get_current_user),
    active: ActiveWorkspace = Depends(get_active_workspace),
    db: Session = Depends(get_db),
):
    if active.workspace.workspace_type != "creator":
        raise HTTPException(status_code=403, detail="Social channels must be authorized from their creator workspace.")
    require_workspace_manager(active)
    if not YOUTUBE_CONFIGURED:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Set YOUTUBE_CLIENT_ID and YOUTUBE_CLIENT_SECRET in the API service environment, then redeploy it.",
        )
    state = secrets.token_urlsafe(32)
    db.add(OAuthState(state=state, user_id=user.id, workspace_id=active.workspace.id, platform="youtube", expires_at=_utcnow() + timedelta(minutes=10)))
    db.commit()
    params = {
        "client_id": YOUTUBE_CLIENT_ID,
        "redirect_uri": YOUTUBE_REDIRECT_URI,
        "response_type": "code",
        "scope": " ".join(YOUTUBE_SCOPES),
        "access_type": "offline",
        "include_granted_scopes": "true",
        "prompt": "consent",
        "state": state,
    }
    return {"url": f"{YOUTUBE_AUTH_URL}?{urlencode(params)}"}


@router.get("/youtube/callback", include_in_schema=False)
def youtube_oauth_callback(
    state: str = Query(default=""),
    code: str = Query(default=""),
    error: str | None = Query(default=None),
    db: Session = Depends(get_db),
):
    state_record = db.get(OAuthState, state) if state else None
    now = _utcnow()
    expiry = _aware(state_record.expires_at) if state_record else None
    if state_record is None or state_record.consumed_at is not None or expiry is None or expiry < now:
        return RedirectResponse(f"{FRONTEND_URL}/settings?youtube=error&reason=invalid_state", status_code=303)
    state_record.consumed_at = now
    db.commit()
    if error or not code:
        reason = _safe_error_code(error)
        return RedirectResponse(f"{FRONTEND_URL}/settings?youtube=error&reason={reason}", status_code=303)
    if not YOUTUBE_CONFIGURED:
        return RedirectResponse(f"{FRONTEND_URL}/settings?youtube=error&reason=server_configuration", status_code=303)

    try:
        token_data = _exchange_code(code)
        access_token = token_data.get("access_token")
        if not access_token:
            raise ProviderError("Google did not grant an access token.")
        channel = _fetch_channel(access_token)
        channel_id = channel.get("id")
        if not channel_id:
            raise ProviderError("No YouTube channel was found for this Google account.")
        workspace_id = state_record.workspace_id
        if workspace_id is None:
            membership = db.scalar(
                select(WorkspaceMembership).where(
                    WorkspaceMembership.user_id == state_record.user_id,
                    WorkspaceMembership.role == "owner",
                ).join(Workspace, Workspace.id == WorkspaceMembership.workspace_id).where(Workspace.workspace_type == "creator")
            )
            workspace_id = membership.workspace_id if membership else None
        workspace = db.get(Workspace, workspace_id) if workspace_id else None
        membership = db.scalar(
            select(WorkspaceMembership).where(
                WorkspaceMembership.workspace_id == workspace_id,
                WorkspaceMembership.user_id == state_record.user_id,
            )
        ) if workspace_id else None
        if workspace is None or workspace.workspace_type != "creator" or membership is None or membership.role not in {"owner", "manager"}:
            raise ProviderError("The creator workspace that started this connection is no longer available.")
        snippet = channel.get("snippet", {})
        account = db.scalar(
            select(SocialAccount).where(
                SocialAccount.user_id == state_record.user_id,
                SocialAccount.platform == "youtube",
                SocialAccount.external_account_id == channel_id,
            )
        )
        if account is not None and account.workspace_id not in {None, workspace_id}:
            raise ProviderError("This YouTube channel is already connected to another workspace for your account.")
        if account is None:
            account = SocialAccount(
                user_id=state_record.user_id,
                workspace_id=workspace_id,
                platform="youtube",
                external_account_id=channel_id,
                display_name=snippet.get("title") or "YouTube channel",
                access_token_encrypted=encrypt_token(access_token),
                scopes=YOUTUBE_SCOPES,
            )
            db.add(account)
        account.workspace_id = workspace_id
        account.display_name = snippet.get("title") or account.display_name
        account.handle = snippet.get("customUrl")
        account.avatar_url = next(
            (entry.get("url") for key in ("high", "medium", "default") if (entry := snippet.get("thumbnails", {}).get(key))),
            None,
        )
        account.access_token_encrypted = encrypt_token(access_token)
        refresh_token = token_data.get("refresh_token")
        if refresh_token:
            account.refresh_token_encrypted = encrypt_token(refresh_token)
        account.access_token_expires_at = now + timedelta(seconds=int(token_data.get("expires_in", 3600)))
        account.scopes = token_data.get("scope", "").split() or YOUTUBE_SCOPES
        db.commit()
    except (ProviderError, ValueError, httpx.HTTPError):
        db.rollback()
        return RedirectResponse(f"{FRONTEND_URL}/settings?youtube=error&reason=provider_error", status_code=303)
    return RedirectResponse(f"{FRONTEND_URL}/settings?youtube=connected", status_code=303)


@router.post("/youtube/{account_id}/sync")
def sync_youtube(
    account_id: int,
    days: int = Query(default=30, ge=7, le=1825),
    user: User = Depends(get_current_user),
    active: ActiveWorkspace = Depends(get_active_workspace),
    db: Session = Depends(get_db),
):
    account = db.scalar(
        select(SocialAccount).where(
            SocialAccount.id == account_id,
            SocialAccount.platform == "youtube",
        )
    )
    if account is None or not can_access_account(db, active, account, "sync"):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="That YouTube account is not connected.")
    sync_lock = _youtube_sync_lock(account.id)
    if not sync_lock.acquire(blocking=False):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="A sync is already running for this YouTube channel. Wait for it to finish before starting another.")
    try:
        run = SyncRun(social_account_id=account.id, status="running", content_count=0)
        db.add(run)
        db.commit()
        db.refresh(run)
        try:
            return _sync_youtube(account, db, run, days)
        except ProviderError as exc:
            db.rollback()
            run = db.get(SyncRun, run.id)
            if run:
                run.status = "failed"
                run.error_message = str(exc)[:1000]
                run.finished_at = _utcnow()
                db.commit()
            raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc
    finally:
        sync_lock.release()


@router.delete("/youtube/{account_id}")
def disconnect_youtube(
    account_id: int,
    user: User = Depends(get_current_user),
    active: ActiveWorkspace = Depends(get_active_workspace),
    db: Session = Depends(get_db),
):
    account = db.scalar(
        select(SocialAccount).where(
            SocialAccount.id == account_id,
            SocialAccount.platform == "youtube",
        )
    )
    if account is None or not can_access_account(db, active, account, "manage"):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="That YouTube account is not connected.")
    _revoke_account(account)
    invalidate_creator_content_exports(db, account.workspace_id)
    db.delete(account)
    db.commit()
    return {"status": "disconnected"}
