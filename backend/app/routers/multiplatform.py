"""OAuth and current public-counter syncs for Meta and LinkedIn."""
from datetime import date, datetime, timedelta, timezone
import logging
import secrets
from threading import Lock
from urllib.parse import urlencode

import httpx
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import RedirectResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import (
    FRONTEND_URL,
    LINKEDIN_API_VERSION,
    LINKEDIN_CLIENT_ID,
    LINKEDIN_CLIENT_SECRET,
    LINKEDIN_CONFIGURED,
    LINKEDIN_READ_POST_ANALYTICS,
    LINKEDIN_READ_POSTS,
    LINKEDIN_REDIRECT_URI,
    META_APP_ID,
    META_APP_SECRET,
    META_CONFIGURED,
    META_GRAPH_VERSION,
    META_REDIRECT_URI,
)
from app.database import get_db
from app.dependencies import get_current_user
from app.models import (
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
from app.token_vault import decrypt_token, encrypt_token
from app.workspace_access import ActiveWorkspace, can_access_account, get_active_workspace, require_workspace_manager


router = APIRouter(prefix="/integrations", tags=["multi-platform integrations"])
logger = logging.getLogger(__name__)
_account_sync_locks: dict[int, Lock] = {}
_account_sync_locks_guard = Lock()
LINKEDIN_SCOPES = "openid profile email"
META_FACEBOOK_SCOPES = "pages_show_list,pages_read_engagement,read_insights"
META_INSTAGRAM_SCOPES = "pages_show_list,pages_read_engagement,instagram_basic"
META_BASE = f"https://graph.facebook.com/{META_GRAPH_VERSION}"


class ProviderError(Exception):
    pass


def _account_sync_lock(account_id: int) -> Lock:
    with _account_sync_locks_guard:
        return _account_sync_locks.setdefault(account_id, Lock())


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _response_json(response: httpx.Response) -> dict:
    try:
        body = response.json()
    except ValueError:
        body = {}
    api_error = body.get("error") if isinstance(body, dict) else None
    if response.is_error or (isinstance(api_error, dict) and api_error.get("code") not in {None, "ok"}):
        error = api_error or {}
        message = error.get("message") if isinstance(error, dict) else ""
        raise ProviderError(message or f"Provider returned HTTP {response.status_code}.")
    return body if isinstance(body, dict) else {}


def _get(url: str, token: str, params: dict | None = None) -> dict:
    try:
        headers = {"Authorization": f"Bearer {token}"} if token else {}
        response = httpx.get(url, params=params, headers=headers, timeout=30)
    except httpx.HTTPError as exc:
        raise ProviderError("The social platform could not be reached. Check your connection and retry.") from exc
    return _response_json(response)


def _linkedin_get(url: str, token: str, params: dict | None = None) -> dict:
    try:
        response = httpx.get(
            url,
            params=params,
            headers={
                "Authorization": f"Bearer {token}",
                "LinkedIn-Version": LINKEDIN_API_VERSION,
                "X-Restli-Protocol-Version": "2.0.0",
            },
            timeout=30,
        )
    except httpx.HTTPError as exc:
        raise ProviderError("LinkedIn could not be reached. Check your connection and retry.") from exc
    return _response_json(response)


def _linkedin_oauth_scopes() -> str:
    scopes = LINKEDIN_SCOPES.split()
    if LINKEDIN_READ_POSTS:
        scopes.append("r_member_social")
    if LINKEDIN_READ_POST_ANALYTICS:
        scopes.append("r_member_postAnalytics")
    return " ".join(scopes)


def _post_form(url: str, data: dict, auth=None) -> dict:
    try:
        response = httpx.post(url, data=data, auth=auth, timeout=30)
    except httpx.HTTPError as exc:
        raise ProviderError("The social platform could not be reached. Check your connection and retry.") from exc
    return _response_json(response)


def _consume_state(db: Session, state: str, expected_platform: str | set[str]) -> OAuthState | None:
    record = db.get(OAuthState, state) if state else None
    allowed_platforms = {expected_platform} if isinstance(expected_platform, str) else expected_platform
    if (
        record is None
        or record.platform not in allowed_platforms
        or record.consumed_at is not None
        or (record.expires_at.replace(tzinfo=timezone.utc) if record.expires_at.tzinfo is None else record.expires_at) < _now()
    ):
        return None
    record.consumed_at = _now()
    db.commit()
    return record


def _creator_workspace_for_state(db: Session, record: OAuthState) -> int | None:
    workspace_id = record.workspace_id
    if workspace_id is None:
        workspace_id = db.scalar(
            select(WorkspaceMembership.workspace_id)
            .join(Workspace, Workspace.id == WorkspaceMembership.workspace_id)
            .where(
                WorkspaceMembership.user_id == record.user_id,
                WorkspaceMembership.role.in_(["owner", "manager"]),
                Workspace.workspace_type == "creator",
                Workspace.owner_user_id == record.user_id,
            )
            .order_by(Workspace.id.asc())
        )
    if workspace_id is None:
        return None
    membership = db.scalar(
        select(WorkspaceMembership)
        .join(Workspace, Workspace.id == WorkspaceMembership.workspace_id)
        .where(
            WorkspaceMembership.workspace_id == workspace_id,
            WorkspaceMembership.user_id == record.user_id,
            WorkspaceMembership.role.in_(["owner", "manager"]),
            Workspace.workspace_type == "creator",
        )
    )
    return workspace_id if membership is not None else None


def _save_account(
    db: Session,
    user_id: int,
    workspace_id: int,
    platform: str,
    external_id: str,
    display_name: str,
    access_token: str,
    *,
    handle: str | None = None,
    avatar: str | None = None,
    refresh_token: str | None = None,
    expires_in: int | None = None,
    scopes: list[str] | None = None,
) -> SocialAccount:
    account = db.scalar(
        select(SocialAccount).where(
            SocialAccount.user_id == user_id,
            SocialAccount.platform == platform,
            SocialAccount.external_account_id == external_id,
        )
    )
    if account is not None and account.workspace_id not in {None, workspace_id}:
        raise ProviderError("This platform account is already connected to another workspace for your account.")
    if account is None:
        account = SocialAccount(
            user_id=user_id,
            workspace_id=workspace_id,
            platform=platform,
            external_account_id=external_id,
            display_name=display_name or platform.title(),
            access_token_encrypted=encrypt_token(access_token),
        )
        db.add(account)
    account.workspace_id = workspace_id
    account.display_name = (display_name or account.display_name)[:200]
    account.handle = handle[:200] if handle else None
    account.avatar_url = avatar[:1000] if avatar else None
    account.access_token_encrypted = encrypt_token(access_token)
    if refresh_token:
        account.refresh_token_encrypted = encrypt_token(refresh_token)
    account.access_token_expires_at = _now() + timedelta(seconds=expires_in) if expires_in else None
    account.scopes = scopes or []
    return account


def _meta_granted_asset_ids(user_access_token: str) -> dict[str, list[str]]:
    """Read Page and Instagram IDs explicitly granted for this login.

    Meta may omit business-connected Pages from /me/accounts unless the app also
    requests business_management. The token debugger exposes the Page IDs granted
    under pages_show_list, plus Instagram IDs granted under instagram_basic.
    """
    app_access_token = f"{META_APP_ID}|{META_APP_SECRET}"
    token_info = _get(
        f"{META_BASE}/debug_token",
        "",
        {"input_token": user_access_token, "access_token": app_access_token},
    ).get("data", {})
    page_ids: list[str] = []
    instagram_ids: list[str] = []
    for grant in token_info.get("granular_scopes") or []:
        if grant.get("scope") == "pages_show_list":
            page_ids.extend(str(target_id) for target_id in grant.get("target_ids", []) if target_id)
        elif grant.get("scope") == "instagram_basic":
            instagram_ids.extend(str(target_id) for target_id in grant.get("target_ids", []) if target_id)
    return {
        "page_ids": list(dict.fromkeys(page_ids)),
        "instagram_ids": list(dict.fromkeys(instagram_ids)),
        "scopes": list(dict.fromkeys(token_info.get("scopes") or [])),
    }


def _persist_meta_assets(
    db: Session,
    user_id: int,
    workspace_id: int,
    access_token: str,
    expires_in: int | None,
    *,
    platform: str,
    scopes: str,
):
    fields = "id,name,access_token,picture"
    pages = _get(f"{META_BASE}/me/accounts", access_token, {
        "fields": fields,
        "limit": 100,
    }).get("data", [])
    accounts: list[SocialAccount] = []
    instagram_found = False
    lookup_errors: list[str] = []
    selected_page_ids: list[str] = []
    selected_instagram_ids: list[str] = []
    granted_scopes: list[str] = []
    if platform == "instagram":
        try:
            granted_assets = _meta_granted_asset_ids(access_token)
            selected_page_ids = granted_assets["page_ids"]
            selected_instagram_ids = granted_assets["instagram_ids"]
            granted_scopes = granted_assets["scopes"]
        except ProviderError as exc:
            lookup_errors.append(f"Selected asset lookup: {str(exc)[:180]}")
    if platform == "instagram":
        existing_page_ids = {str(page.get("id", "")) for page in pages}
        for page_id in selected_page_ids:
            if page_id in existing_page_ids:
                continue
            try:
                page = _get(f"{META_BASE}/{page_id}", access_token, {"fields": "id,name"})
            except ProviderError as exc:
                lookup_errors.append(f"Selected Page lookup: {str(exc)[:180]}")
                continue
            if page.get("id"):
                existing_page_ids.add(str(page["id"]))
                try:
                    page_auth = _get(f"{META_BASE}/{page_id}", access_token, {"fields": "access_token,picture"})
                    page.update(page_auth)
                except ProviderError as exc:
                    lookup_errors.append(f"Page token lookup: {str(exc)[:180]}")
                pages.append(page)
    for page in pages:
        page_id = str(page.get("id", ""))
        page_token = page.get("access_token") or access_token
        if not page_id:
            continue
        page_avatar = page.get("picture", {}).get("data", {}).get("url")
        accounts.append(_save_account(
            db, user_id, workspace_id, "facebook", page_id, page.get("name") or "Facebook Page", page_token,
            avatar=page_avatar, expires_in=expires_in, scopes=scopes.split(","),
        ))
        ig = None
        if platform == "instagram":
            # Query each Page node directly. Meta exposes Page-linked Instagram
            # accounts under different fields depending on how the link was made,
            # and the fields can require different token types.
            ig_fields = "{id,username,name,profile_picture_url}"
            for field, token in (
                ("connected_instagram_account", page_token),
                ("instagram_business_account", access_token),
                ("connected_page_backed_instagram_account", page_token),
            ):
                try:
                    page_details = _get(f"{META_BASE}/{page_id}", token, {"fields": f"{field}{ig_fields}"})
                except ProviderError as exc:
                    lookup_errors.append(f"{field}: {str(exc)[:180]}")
                    continue
                ig = page_details.get(field)
                if ig and ig.get("id"):
                    break
        if ig and ig.get("id"):
            instagram_found = True
            ig_id = str(ig["id"])
            accounts.append(_save_account(
                db, user_id, workspace_id, "instagram", ig_id, ig.get("name") or ig.get("username") or "Instagram account",
                page_token, handle=("@" + ig["username"]) if ig.get("username") else None,
                avatar=ig.get("profile_picture_url"), expires_in=expires_in, scopes=scopes.split(","),
            ))
    if platform == "instagram" and not instagram_found:
        for instagram_id in selected_instagram_ids:
            try:
                ig = _get(f"{META_BASE}/{instagram_id}", access_token, {
                    "fields": "id,username,name,profile_picture_url",
                })
            except ProviderError as exc:
                lookup_errors.append(f"Selected Instagram lookup: {str(exc)[:180]}")
                continue
            if not ig.get("id"):
                continue
            instagram_found = True
            accounts.append(_save_account(
                db, user_id, workspace_id, "instagram", str(ig["id"]),
                ig.get("name") or ig.get("username") or "Instagram account", access_token,
                handle=("@" + ig["username"]) if ig.get("username") else None,
                avatar=ig.get("profile_picture_url"), expires_in=expires_in, scopes=scopes.split(","),
            ))
            break
    return accounts, {
        "pages_found": len(pages),
        "instagram_found": instagram_found,
        "selected_page_ids": len(selected_page_ids),
        "selected_instagram_ids": len(selected_instagram_ids),
        "granted_scopes": granted_scopes,
        "lookup_errors": lookup_errors,
    }


def _record_current_content(db: Session, account: SocialAccount, items: list[dict]) -> int:
    today = _now().date()
    imported = 0
    for item in items:
        external_id = str(item.get("id") or "")
        if not external_id:
            continue
        content = db.scalar(select(ContentItem).where(
            ContentItem.social_account_id == account.id,
            ContentItem.external_content_id == external_id,
        ))
        if content is None:
            content = ContentItem(social_account_id=account.id, external_content_id=external_id, title="Untitled post", url="")
            db.add(content)
        content.title = (item.get("title") or item.get("caption") or item.get("text") or "Untitled post").strip()[:500]
        content.description = item.get("description") or item.get("caption") or item.get("text") or None
        content.url = item.get("url") or ""
        content.thumbnail_url = item.get("thumbnail")
        content.published_at = item.get("published_at")
        content.duration_seconds = item.get("duration")
        content.content_type = item.get("content_type") or "post"
        content.tags = item.get("tags") or []
        content.metadata_refreshed_at = _now()
        db.flush()
        snapshot = db.scalar(select(ContentMetricSnapshot).where(
            ContentMetricSnapshot.content_item_id == content.id,
            ContentMetricSnapshot.snapshot_date == today,
            ContentMetricSnapshot.range_days == 0,
        ))
        if snapshot is None:
            snapshot = ContentMetricSnapshot(
                content_item_id=content.id, snapshot_date=today,
                range_days=0, range_start_date=today, range_end_date=today,
                metric_basis="counter",
            )
            db.add(snapshot)
        snapshot.metric_basis = "counter"
        snapshot.range_days = 0
        snapshot.range_start_date = today
        snapshot.range_end_date = today
        snapshot.views = item.get("views")
        snapshot.impressions = item.get("impressions")
        snapshot.reach = item.get("reach")
        snapshot.likes = item.get("likes")
        snapshot.comments = item.get("comments")
        snapshot.shares = item.get("shares")
        snapshot.saves = item.get("saves")
        snapshot.estimated_minutes_watched = None
        snapshot.average_view_duration_seconds = None
        snapshot.average_view_percentage = None
        imported += 1
    return imported


def _save_account_counter(db: Session, account: SocialAccount, followers: int | None, **metrics: int | None):
    if followers is None and not any(value is not None for value in metrics.values()):
        return
    today = _now().date()
    row = db.scalar(select(ChannelMetricSnapshot).where(
        ChannelMetricSnapshot.social_account_id == account.id,
        ChannelMetricSnapshot.metric_date == today,
    ))
    if row is None:
        row = ChannelMetricSnapshot(social_account_id=account.id, metric_date=today, metric_basis="counter")
        db.add(row)
    row.metric_basis = "counter"
    if followers is not None:
        row.subscriber_count = followers
    for field in ("views", "impressions", "reach", "likes", "comments", "shares", "saves"):
        if field in metrics:
            setattr(row, field, metrics[field])


def _sum_reported(values: list[int | None], *, empty_is_zero: bool = False) -> int | None:
    present = [value for value in values if value is not None]
    if present:
        return sum(present)
    return 0 if empty_is_zero else None


def _refresh_account_token(account: SocialAccount, db: Session) -> str:
    expires_at = account.access_token_expires_at
    if expires_at and expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if expires_at and expires_at > _now() + timedelta(minutes=3):
        return decrypt_token(account.access_token_encrypted)
    if not account.refresh_token_encrypted:
        if account.platform in {"facebook", "instagram"}:
            return decrypt_token(account.access_token_encrypted)
        raise ProviderError(f"{account.platform.title()} permission expired. Reconnect it from Settings.")
    refresh = decrypt_token(account.refresh_token_encrypted)
    if account.platform == "linkedin":
        token_data = _post_form("https://www.linkedin.com/oauth/v2/accessToken", {
            "client_id": LINKEDIN_CLIENT_ID, "client_secret": LINKEDIN_CLIENT_SECRET,
            "grant_type": "refresh_token", "refresh_token": refresh,
        })
    else:
        return decrypt_token(account.access_token_encrypted)
    access = token_data.get("access_token")
    if not access:
        raise ProviderError(f"{account.platform.title()} could not refresh the connection. Reconnect it from Settings.")
    account.access_token_encrypted = encrypt_token(access)
    if token_data.get("refresh_token"):
        account.refresh_token_encrypted = encrypt_token(token_data["refresh_token"])
    account.access_token_expires_at = _now() + timedelta(seconds=int(token_data.get("expires_in", 7200)))
    db.flush()
    return access


def _sync_linkedin(account: SocialAccount, db: Session) -> tuple[int, str | None]:
    token = _refresh_account_token(account, db)
    profile = _get("https://api.linkedin.com/v2/userinfo", token)
    member_id = str(profile.get("sub") or account.external_account_id)
    account.display_name = profile.get("name") or account.display_name
    account.avatar_url = profile.get("picture") or account.avatar_url
    scopes = set(account.scopes or [])
    posts = []
    if "r_member_social" in scopes:
        author = f"urn:li:person:{member_id}"
        posts = _linkedin_get("https://api.linkedin.com/rest/posts", token, {
            "q": "author", "author": author, "count": 100,
        }).get("elements", [])
    normalized = []
    for post in posts:
        post_id = str(post.get("id", ""))
        created = post.get("createdAt")
        created_at = datetime.fromtimestamp(created / 1000, timezone.utc) if isinstance(created, (int, float)) else None
        normalized.append({
            "id": post_id, "text": post.get("commentary"),
            "url": f"https://www.linkedin.com/feed/update/{post_id}" if post_id else "https://www.linkedin.com/",
            "published_at": created_at, "content_type": "post",
        })
    imported = _record_current_content(db, account, normalized)
    analytics_warnings = []
    if "r_member_postAnalytics" in scopes:
        analytics: dict[str, int | None] = {}
        for query_type, field in (
            ("IMPRESSION", "impressions"),
            ("MEMBERS_REACHED", "reach"),
            ("REACTION", "likes"),
            ("COMMENT", "comments"),
            ("RESHARE", "shares"),
        ):
            try:
                response = _linkedin_get("https://api.linkedin.com/rest/memberCreatorPostAnalytics", token, {
                    "q": "me", "queryType": query_type, "aggregation": "TOTAL",
                })
            except ProviderError as exc:
                analytics[field] = None
                analytics_warnings.append(f"{query_type}: {str(exc)[:120]}")
                continue
            elements = response.get("elements") or []
            values = [element.get("count") for element in elements if isinstance(element.get("count"), int)]
            if values:
                analytics[field] = sum(values)
            elif "elements" in response:
                # An explicit empty result is a real zero. A missing field is
                # still unknown and must remain blank in the UI.
                analytics[field] = 0
            else:
                analytics[field] = response.get("count")
        _save_account_counter(
            db,
            account,
            None,
            views=analytics.get("impressions"),
            impressions=analytics.get("impressions"),
            reach=analytics.get("reach"),
            likes=analytics.get("likes"),
            comments=analytics.get("comments"),
            shares=analytics.get("shares"),
        )
    warning = None
    if analytics_warnings:
        warning = "LinkedIn posts synced, but some analytics were unavailable: " + "; ".join(analytics_warnings)
    return imported, warning


def _sync_instagram(account: SocialAccount, db: Session) -> int:
    token = _refresh_account_token(account, db)
    profile = _get(f"{META_BASE}/{account.external_account_id}", token, {
        "fields": "id,username,name,profile_picture_url,followers_count,media_count",
    })
    account.display_name = profile.get("name") or profile.get("username") or account.display_name
    account.handle = "@" + profile["username"] if profile.get("username") else account.handle
    account.avatar_url = profile.get("profile_picture_url") or account.avatar_url
    media_url = f"{META_BASE}/{account.external_account_id}/media"
    try:
        media = _get(media_url, token, {
            "fields": "id,caption,media_type,media_product_type,media_url,permalink,timestamp,thumbnail_url,like_count,comments_count,total_like_count,total_comments_count,total_views_count,shares_count,saved_count",
            "limit": 100,
        }).get("data", [])
    except ProviderError:
        # Core media stays importable if Meta withholds one of its optional
        # counters for this account or media type.
        media = _get(media_url, token, {
            "fields": "id,caption,media_type,media_url,permalink,timestamp,thumbnail_url,like_count,comments_count",
            "limit": 100,
        }).get("data", [])
    normalized = []
    for item in media:
        media_id = str(item.get("id", ""))
        media_type = (item.get("media_product_type") or item.get("media_type") or "post").lower()
        is_video = (item.get("media_type") or "").upper() == "VIDEO"
        total_views = item.get("total_views_count")
        if total_views is None:
            total_views = item.get("views_count")
        normalized.append({
            "id": media_id, "caption": item.get("caption"), "url": item.get("permalink") or "https://www.instagram.com/",
            "thumbnail": item.get("thumbnail_url") or item.get("media_url"),
            "published_at": _parse_timestamp(item.get("timestamp")),
            "views": total_views if is_video else None,
            "likes": item.get("total_like_count") if item.get("total_like_count") is not None else item.get("like_count"),
            "comments": item.get("total_comments_count") if item.get("total_comments_count") is not None else item.get("comments_count"),
            "shares": item.get("shares_count"), "saves": item.get("saved_count"),
            "content_type": media_type,
        })
    imported = _record_current_content(db, account, normalized)
    video_items = [item for item in media if (item.get("media_type") or "").upper() == "VIDEO"]
    _save_account_counter(
        db,
        account,
        profile.get("followers_count"),
        views=_sum_reported([
            item.get("total_views_count") if item.get("total_views_count") is not None else item.get("views_count")
            for item in video_items
        ], empty_is_zero=not video_items),
        likes=_sum_reported([item.get("total_like_count") if item.get("total_like_count") is not None else item.get("like_count") for item in media], empty_is_zero=not media),
        comments=_sum_reported([item.get("total_comments_count") if item.get("total_comments_count") is not None else item.get("comments_count") for item in media], empty_is_zero=not media),
        shares=_sum_reported([item.get("shares_count") for item in media], empty_is_zero=not media),
        saves=_sum_reported([item.get("saved_count") for item in media], empty_is_zero=not media),
    )
    return imported


def _sync_facebook(account: SocialAccount, db: Session) -> int:
    token = _refresh_account_token(account, db)
    page = _get(f"{META_BASE}/{account.external_account_id}", token, {
        "fields": "id,name,username,picture,followers_count,fan_count",
    })
    account.display_name = page.get("name") or account.display_name
    account.handle = "@" + page["username"] if page.get("username") else account.handle
    account.avatar_url = page.get("picture", {}).get("data", {}).get("url") or account.avatar_url
    followers = page.get("followers_count")
    if followers is None:
        followers = page.get("fan_count")
    posts = _get(f"{META_BASE}/{account.external_account_id}/posts", token, {
        "fields": "id,message,created_time,permalink_url,full_picture,shares,comments.summary(true),reactions.summary(true)",
        "limit": 100,
    }).get("data", [])
    normalized = []
    for post in posts:
        post_id = str(post.get("id", ""))
        normalized.append({
            "id": post_id, "text": post.get("message"), "url": post.get("permalink_url") or "https://www.facebook.com/",
            "thumbnail": post.get("full_picture"), "published_at": _parse_timestamp(post.get("created_time")),
            "likes": (post.get("reactions") or {}).get("summary", {}).get("total_count"),
            "comments": (post.get("comments") or {}).get("summary", {}).get("total_count"),
            "shares": (post.get("shares") or {}).get("count"), "content_type": "post",
        })
    imported = _record_current_content(db, account, normalized)
    page_views = None
    page_impressions = None
    try:
        now = _now()
        since = int((now - timedelta(days=28)).timestamp())
        until = int(now.timestamp())
        insights = _get(f"{META_BASE}/{account.external_account_id}/insights", token, {
            "metric": "page_media_view,page_posts_impressions",
            "period": "day",
            "since": since,
            "until": until,
        }).get("data", [])
        for insight in insights:
            values = [entry.get("value") for entry in insight.get("values", []) if isinstance(entry.get("value"), int)]
            if insight.get("name") == "page_media_view" and values:
                page_views = sum(values)
            elif insight.get("name") == "page_posts_impressions" and values:
                page_impressions = sum(values)
    except ProviderError:
        # Page insights are optional: Meta withholds some reporting from small
        # Pages or accounts without the required insight access.
        pass
    _save_account_counter(
        db,
        account,
        followers,
        views=page_views,
        impressions=page_impressions,
        likes=_sum_reported([item.get("likes") for item in normalized], empty_is_zero=not normalized),
        comments=_sum_reported([item.get("comments") for item in normalized], empty_is_zero=not normalized),
        shares=_sum_reported([item.get("shares") for item in normalized], empty_is_zero=not normalized),
    )
    return imported


def _parse_timestamp(value: str | None):
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except (TypeError, ValueError):
        return None


@router.post("/linkedin/connect-url")
def linkedin_connect_url(
    user: User = Depends(get_current_user),
    active: ActiveWorkspace = Depends(get_active_workspace),
    db: Session = Depends(get_db),
):
    if active.workspace.workspace_type != "creator":
        raise HTTPException(status_code=403, detail="Social channels must be authorized from their creator workspace.")
    require_workspace_manager(active)
    if not LINKEDIN_CONFIGURED:
        raise HTTPException(503, "Set LINKEDIN_CLIENT_ID and LINKEDIN_CLIENT_SECRET in the API service environment, then redeploy it.")
    state = secrets.token_urlsafe(32)
    db.add(OAuthState(state=state, user_id=user.id, workspace_id=active.workspace.id, platform="linkedin", expires_at=_now() + timedelta(minutes=10)))
    db.commit()
    scopes = _linkedin_oauth_scopes()
    query = urlencode({
        "response_type": "code", "client_id": LINKEDIN_CLIENT_ID, "redirect_uri": LINKEDIN_REDIRECT_URI,
        "scope": scopes, "state": state,
    })
    return {"url": "https://www.linkedin.com/oauth/v2/authorization?" + query}


@router.get("/linkedin/callback", include_in_schema=False)
def linkedin_callback(state: str = "", code: str = "", error: str | None = None, db: Session = Depends(get_db)):
    record = _consume_state(db, state, "linkedin")
    if record is None:
        return RedirectResponse(f"{FRONTEND_URL}/settings?linkedin=error&reason=invalid_state", 303)
    if error or not code or not LINKEDIN_CONFIGURED:
        reason = "access_denied" if error == "user_cancelled_login" else "provider_error"
        return RedirectResponse(f"{FRONTEND_URL}/settings?linkedin=error&reason={reason}", 303)
    try:
        tokens = _post_form("https://www.linkedin.com/oauth/v2/accessToken", {
            "grant_type": "authorization_code", "code": code,
            "redirect_uri": LINKEDIN_REDIRECT_URI, "client_id": LINKEDIN_CLIENT_ID,
            "client_secret": LINKEDIN_CLIENT_SECRET,
        })
        access = tokens.get("access_token")
        if not access:
            raise ProviderError("LinkedIn did not return an access token.")
        profile = _get("https://api.linkedin.com/v2/userinfo", access)
        member_id = profile.get("sub")
        if not member_id:
            raise ProviderError("LinkedIn did not return a member profile.")
        workspace_id = _creator_workspace_for_state(db, record)
        if workspace_id is None:
            raise ProviderError("The creator workspace that started this connection is no longer available.")
        fallback_scopes = _linkedin_oauth_scopes().split()
        raw_scopes = tokens.get("scope")
        scopes = (raw_scopes.replace(",", " ").split() if isinstance(raw_scopes, str) else raw_scopes) or fallback_scopes
        _save_account(db, record.user_id, workspace_id, "linkedin", str(member_id), profile.get("name") or "LinkedIn member", access,
            avatar=profile.get("picture"), refresh_token=tokens.get("refresh_token"),
            expires_in=tokens.get("expires_in"), scopes=scopes)
        db.commit()
    except (ProviderError, ValueError, httpx.HTTPError):
        db.rollback()
        return RedirectResponse(f"{FRONTEND_URL}/settings?linkedin=error&reason=provider_error", 303)
    return RedirectResponse(f"{FRONTEND_URL}/settings?linkedin=connected", 303)


@router.post("/meta/connect-url")
def meta_connect_url(
    platform: str = "facebook",
    user: User = Depends(get_current_user),
    active: ActiveWorkspace = Depends(get_active_workspace),
    db: Session = Depends(get_db),
):
    if active.workspace.workspace_type != "creator":
        raise HTTPException(status_code=403, detail="Social channels must be authorized from their creator workspace.")
    require_workspace_manager(active)
    if not META_CONFIGURED:
        raise HTTPException(503, "Set META_APP_ID and META_APP_SECRET in the API service environment, then redeploy it.")
    if platform not in {"facebook", "instagram"}:
        raise HTTPException(422, "Choose either Facebook or Instagram for Meta authorization.")
    scopes = META_FACEBOOK_SCOPES if platform == "facebook" else META_INSTAGRAM_SCOPES
    state = secrets.token_urlsafe(32)
    db.add(OAuthState(state=state, user_id=user.id, workspace_id=active.workspace.id, platform=f"meta_{platform}", expires_at=_now() + timedelta(minutes=10)))
    db.commit()
    query = urlencode({
        "client_id": META_APP_ID, "redirect_uri": META_REDIRECT_URI, "response_type": "code",
        "scope": scopes, "state": state,
    })
    return {"url": f"https://www.facebook.com/{META_GRAPH_VERSION}/dialog/oauth?{query}"}


@router.get("/meta/callback", include_in_schema=False)
def meta_callback(state: str = "", code: str = "", error: str | None = None, db: Session = Depends(get_db)):
    record = _consume_state(db, state, {"meta_facebook", "meta_instagram"})
    if record is None:
        return RedirectResponse(f"{FRONTEND_URL}/settings?meta=error&reason=invalid_state", 303)
    platform = record.platform.removeprefix("meta_")
    scopes = META_FACEBOOK_SCOPES if platform == "facebook" else META_INSTAGRAM_SCOPES
    if error or not code or not META_CONFIGURED:
        reason = "access_denied" if error else "provider_error"
        query = urlencode({"meta": "error", "reason": reason, "platform": platform})
        return RedirectResponse(f"{FRONTEND_URL}/settings?{query}", 303)
    try:
        tokens = _get(f"{META_BASE}/oauth/access_token", "", {
            "client_id": META_APP_ID, "client_secret": META_APP_SECRET, "redirect_uri": META_REDIRECT_URI, "code": code,
        })
        access = tokens.get("access_token")
        if not access:
            raise ProviderError("Meta did not return an access token.")
        # Exchange short-lived OAuth credentials for a longer-lived user token before listing Pages.
        long_lived = _get(f"{META_BASE}/oauth/access_token", "", {
            "grant_type": "fb_exchange_token", "client_id": META_APP_ID, "client_secret": META_APP_SECRET,
            "fb_exchange_token": access,
        })
        access = long_lived.get("access_token") or access
        expires_in = long_lived.get("expires_in") or tokens.get("expires_in")
        workspace_id = _creator_workspace_for_state(db, record)
        if workspace_id is None:
            raise ProviderError("The creator workspace that started this connection is no longer available.")
        assets, diagnostic = _persist_meta_assets(
            db,
            record.user_id,
            workspace_id,
            access,
            int(expires_in) if expires_in else None,
            platform=platform,
            scopes=scopes,
        )
        if not any(account.platform == platform for account in assets):
            db.rollback()
            logger.warning(
                "Meta %s OAuth found %s Page(s), selected_page_ids=%s, selected_instagram_ids=%s, instagram_found=%s, granted_scopes=%s, lookup_errors=%s",
                platform,
                diagnostic["pages_found"],
                diagnostic["selected_page_ids"],
                diagnostic["selected_instagram_ids"],
                diagnostic["instagram_found"],
                diagnostic["granted_scopes"],
                diagnostic["lookup_errors"][:3],
            )
            query = urlencode({
                "meta": "no_accounts",
                "platform": platform,
                "pages": diagnostic["pages_found"],
                "selected_pages": diagnostic["selected_page_ids"],
                "selected_instagrams": diagnostic["selected_instagram_ids"],
                "granted_scopes": ",".join(diagnostic["granted_scopes"]),
                "instagram_found": str(diagnostic["instagram_found"]).lower(),
                "lookup_error": diagnostic["lookup_errors"][0] if diagnostic["lookup_errors"] else "",
            })
            return RedirectResponse(f"{FRONTEND_URL}/settings?{query}", 303)
        db.commit()
    except ProviderError as exc:
        db.rollback()
        logger.warning("Meta %s OAuth failed: %s", platform, str(exc)[:200])
        query = urlencode({"meta": "error", "reason": "provider_error", "platform": platform, "detail": str(exc)[:200]})
        return RedirectResponse(f"{FRONTEND_URL}/settings?{query}", 303)
    except (ValueError, httpx.HTTPError):
        db.rollback()
        query = urlencode({"meta": "error", "reason": "provider_error", "platform": platform})
        return RedirectResponse(f"{FRONTEND_URL}/settings?{query}", 303)
    return RedirectResponse(f"{FRONTEND_URL}/settings?meta={'connected' if assets else 'no_accounts'}", 303)


@router.post("/accounts/{account_id}/sync")
def sync_account(
    account_id: int,
    active: ActiveWorkspace = Depends(get_active_workspace),
    db: Session = Depends(get_db),
):
    account = db.scalar(select(SocialAccount).where(SocialAccount.id == account_id))
    if account is None or account.platform not in {"instagram", "facebook", "linkedin"} or not can_access_account(db, active, account, "sync"):
        raise HTTPException(status_code=404, detail="That connected platform account was not found.")
    sync_lock = _account_sync_lock(account.id)
    if not sync_lock.acquire(blocking=False):
        raise HTTPException(status_code=409, detail="A sync is already running for this channel. Wait for it to finish before starting another.")
    try:
        run = SyncRun(social_account_id=account.id, status="running", content_count=0)
        db.add(run)
        db.commit()
        db.refresh(run)
        try:
            syncers = {
                "instagram": _sync_instagram,
                "facebook": _sync_facebook,
                "linkedin": _sync_linkedin,
            }
            sync_result = syncers[account.platform](account, db)
            if isinstance(sync_result, tuple):
                count, provider_notice = sync_result
            else:
                count, provider_notice = sync_result, None
            account.last_synced_at = _now()
            run.content_count = count
            run.status = "completed"
            run.finished_at = _now()
            db.commit()
            notice = provider_notice
            if account.platform == "linkedin":
                linked_scopes = set(account.scopes or [])
                if "r_member_social" not in linked_scopes:
                    notice = "LinkedIn profile refreshed. Reading posts requires LinkedIn approval for r_member_social; post analytics also require r_member_postAnalytics."
                elif "r_member_postAnalytics" not in linked_scopes:
                    notice = f"Imported {count} LinkedIn posts. Impressions, reach, reactions, comments, and reshares need LinkedIn approval for r_member_postAnalytics."
            return {
                "status": "completed",
                "platform": account.platform,
                "content_count": count,
                "metric_basis": "current provider counters",
                "synced_at": account.last_synced_at.isoformat(),
                "notice": notice,
            }
        except (ProviderError, ValueError, httpx.HTTPError) as exc:
            db.rollback()
            run = db.get(SyncRun, run.id)
            if run:
                run.status = "failed"
                run.error_message = str(exc)[:1000]
                run.finished_at = _now()
                db.commit()
            raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc
        except Exception as exc:
            db.rollback()
            logger.exception("Unexpected %s sync failure for account %s", account.platform, account.id)
            try:
                run = db.get(SyncRun, run.id)
                if run:
                    run.status = "failed"
                    run.error_message = f"Unexpected sync failure ({type(exc).__name__})."
                    run.finished_at = _now()
                    db.commit()
            except Exception:
                db.rollback()
                logger.exception("Could not save the failed sync status for account %s", account.id)
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"{account.platform.title()} sync failed inside CreatorIQ. Check the backend terminal for details.",
            ) from exc
    finally:
        sync_lock.release()


@router.delete("/accounts/{account_id}")
def disconnect_account(
    account_id: int,
    active: ActiveWorkspace = Depends(get_active_workspace),
    db: Session = Depends(get_db),
):
    account = db.scalar(select(SocialAccount).where(SocialAccount.id == account_id))
    if account is None or account.platform not in {"instagram", "facebook", "linkedin"} or not can_access_account(db, active, account, "manage"):
        raise HTTPException(status_code=404, detail="That connected platform account was not found.")
    invalidate_creator_content_exports(db, account.workspace_id)
    db.delete(account)
    db.commit()
    return {"status": "disconnected"}
