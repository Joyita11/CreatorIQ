from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
import re
from statistics import mean

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    AudienceBreakdownSnapshot,
    ChannelMetricSnapshot,
    ContentItem,
    ContentMetricSnapshot,
    SocialAccount,
    User,
    Workspace,
)
from app.workspace_access import ActiveWorkspace, can_access_account, get_accessible_accounts


HASHTAG = re.compile(r"(?<![\w])#([\w\u0080-\uffff]{2,64})", re.UNICODE)


def _utc_iso(value: datetime | None) -> str | None:
    if value is None:
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def _sum_present(values: list[int | float | None]) -> int | float | None:
    present = [value for value in values if value is not None]
    return sum(present) if present else None


def _nonnegative(value: int | float | None) -> int | float | None:
    return value if value is not None and value >= 0 else None


def _hashtag_breakdown(period_content, counter_content, account_by_id, start_date, counter_start, today):
    """Keep period metrics and current counters separate by platform."""
    totals = {}
    sources = [(content, snapshot, "period") for content, snapshot in period_content]
    sources.extend((content, snapshot, "counter") for content, snapshot in counter_content)
    for content, snapshot, basis in sources:
        account = account_by_id.get(content.social_account_id)
        if account is None or (basis == "counter" and account.platform == "youtube"):
            continue
        if basis == "counter":
            published = content.published_at
            if published is None or not counter_start <= published.date() <= today:
                continue
        elif snapshot is None:
            published = content.published_at
            if published is None or not start_date <= published.date() <= today:
                continue

        text = f"{content.title or ''} {content.description or ''}"
        tags = {"#" + word.lower() for word in HASHTAG.findall(text)}
        for tag in tags:
            key = (account.platform, tag)
            row = totals.setdefault(key, {
                "platform": account.platform, "tag": tag, "metric_basis": basis,
                "posts": 0, "metric_posts": 0, "views": 0,
                "engagement_posts": 0, "engagements": 0,
                "rate_views": 0, "rate_engagements": 0,
            })
            row["posts"] += 1
            if snapshot is None:
                continue
            views = _nonnegative(snapshot.views)
            interactions = [_nonnegative(getattr(snapshot, field)) for field in ("likes", "comments", "shares")]
            engagement = sum(value for value in interactions if value is not None) if any(value is not None for value in interactions) else None
            if views is not None:
                row["metric_posts"] += 1
                row["views"] += views
            if engagement is not None:
                row["engagement_posts"] += 1
                row["engagements"] += engagement
            if views is not None and engagement is not None:
                row["rate_views"] += views
                row["rate_engagements"] += engagement

    result = []
    for row in totals.values():
        row["average_views"] = round(row["views"] / row["metric_posts"]) if row["metric_posts"] else None
        row["views"] = row["views"] if row["metric_posts"] else None
        row["engagements"] = row["engagements"] if row["engagement_posts"] else None
        row["engagement_rate"] = round(row["rate_engagements"] / row["rate_views"] * 100, 2) if row["rate_views"] else None
        del row["rate_views"], row["rate_engagements"]
        result.append(row)
    return sorted(result, key=lambda row: (row["posts"], row["tag"]), reverse=True)


def _regression_forecast(series: list[float], horizon: int = 7, clamp_zero: bool = True) -> list[float]:
    """Simple least-squares trend extrapolation, intended as a directional estimate."""
    count = len(series)
    x_mean = (count - 1) / 2
    y_mean = mean(series)
    denominator = sum((index - x_mean) ** 2 for index in range(count))
    slope = sum((index - x_mean) * (value - y_mean) for index, value in enumerate(series)) / denominator if denominator else 0
    intercept = y_mean - slope * x_mean
    projected = [intercept + slope * (count + step) for step in range(horizon)]
    return [max(0, value) for value in projected] if clamp_zero else projected


def build_analytics_overview(db: Session, user: User, active: ActiveWorkspace, days: int = 30) -> dict:
    workspace = active.workspace
    days = min(max(days, 7), 1825)
    today = datetime.now(timezone.utc).date()
    range_end_date = today - timedelta(days=3)
    start_date = range_end_date - timedelta(days=days - 1)
    accounts = get_accessible_accounts(db, workspace)
    account_ids = [account.id for account in accounts]
    period_account_ids = [account.id for account in accounts if account.platform == "youtube"]
    account_by_id = {account.id: account for account in accounts}
    source_workspace_ids = {account.workspace_id for account in accounts if account.workspace_id is not None}
    source_workspaces = {
        source.id: source
        for source in db.scalars(select(Workspace).where(Workspace.id.in_(source_workspace_ids))).all()
    } if source_workspace_ids else {}
    empty = {
        "connected": bool(accounts),
        "accounts": [
            {
                "id": item.id,
                "platform": item.platform,
                "display_name": item.display_name,
                "handle": item.handle,
                "avatar_url": item.avatar_url,
                "scopes": item.scopes or [],
                "last_synced_at": _utc_iso(item.last_synced_at),
                "can_sync": can_access_account(db, active, item, "sync"),
                "can_disconnect": can_access_account(db, active, item, "manage"),
                "is_shared": workspace.workspace_type != "creator" and item.workspace_id != workspace.id,
            }
            for item in accounts
        ],
    }

    channel_rows = []
    if period_account_ids:
        channel_rows = db.scalars(
            select(ChannelMetricSnapshot)
            .where(
                ChannelMetricSnapshot.social_account_id.in_(period_account_ids),
                ChannelMetricSnapshot.metric_basis == "period",
                ChannelMetricSnapshot.metric_date >= start_date,
            )
            .order_by(ChannelMetricSnapshot.metric_date.asc())
        ).all()

    counter_rows = []
    all_counter_rows = []
    if account_ids:
        all_counter_rows = db.scalars(
            select(ChannelMetricSnapshot)
            .where(
                ChannelMetricSnapshot.social_account_id.in_(account_ids),
                ChannelMetricSnapshot.metric_basis == "counter",
            )
            .order_by(ChannelMetricSnapshot.metric_date.desc())
        ).all()
        seen_accounts: set[int] = set()
        for row in all_counter_rows:
            if row.social_account_id not in seen_accounts:
                counter_rows.append(row)
                seen_accounts.add(row.social_account_id)

    daily: dict[date, dict] = defaultdict(lambda: {"views": 0, "likes": 0, "comments": 0, "shares": 0, "watch_minutes": 0.0, "subscribers_gained": 0, "subscribers_lost": 0})
    daily_presence: dict[date, set[str]] = defaultdict(set)
    for row in channel_rows:
        bucket = daily[row.metric_date]
        for field in ("views", "likes", "comments", "shares", "subscribers_gained", "subscribers_lost"):
            value = getattr(row, field)
            if value is not None and value >= 0:
                bucket[field] += value
                daily_presence[row.metric_date].add(field)
        if row.estimated_minutes_watched is not None:
            bucket["watch_minutes"] += row.estimated_minutes_watched
            daily_presence[row.metric_date].add("watch_minutes")

    trend = []
    for metric_date in sorted(daily):
        bucket = daily[metric_date]
        engagements = bucket["likes"] + bucket["comments"] + bucket["shares"]
        trend.append(
            {
                "date": metric_date.isoformat(),
                "label": metric_date.strftime("%b '%y" if days > 365 else "%b %d"),
                "views": bucket["views"] if "views" in daily_presence[metric_date] else None,
                "likes": bucket["likes"] if "likes" in daily_presence[metric_date] else None,
                "comments": bucket["comments"] if "comments" in daily_presence[metric_date] else None,
                "shares": bucket["shares"] if "shares" in daily_presence[metric_date] else None,
                "engagements": engagements if any(key in daily_presence[metric_date] for key in ("likes", "comments", "shares")) else None,
                "watch_minutes": bucket["watch_minutes"] if "watch_minutes" in daily_presence[metric_date] else None,
                "subscribers_gained": bucket["subscribers_gained"] if "subscribers_gained" in daily_presence[metric_date] else None,
                "subscribers_lost": bucket["subscribers_lost"] if "subscribers_lost" in daily_presence[metric_date] else None,
            }
        )

    totals = {
        "views": _sum_present([_nonnegative(row.views) for row in channel_rows]),
        "likes": _sum_present([_nonnegative(row.likes) for row in channel_rows]),
        "comments": _sum_present([_nonnegative(row.comments) for row in channel_rows]),
        "shares": _sum_present([_nonnegative(row.shares) for row in channel_rows]),
        "estimated_minutes_watched": _sum_present([row.estimated_minutes_watched for row in channel_rows]),
    }
    engagement_parts = [totals[key] for key in ("likes", "comments", "shares")]
    totals["engagements"] = sum(value for value in engagement_parts if value is not None) if any(value is not None for value in engagement_parts) else None

    latest_subscribers_by_account: dict[int, tuple[date, int]] = {}
    latest_watch_percentage: list[tuple[float, int | None]] = []
    view_duration_rows: list[tuple[float, int | None]] = []
    for row in channel_rows:
        if row.subscriber_count is not None:
            old = latest_subscribers_by_account.get(row.social_account_id)
            if old is None or row.metric_date >= old[0]:
                latest_subscribers_by_account[row.social_account_id] = (row.metric_date, row.subscriber_count)
        if row.average_view_percentage is not None:
            latest_watch_percentage.append((row.average_view_percentage, row.views))
        if row.average_view_duration_seconds is not None:
            view_duration_rows.append((row.average_view_duration_seconds, row.views))
    followers = _sum_present([value[1] for value in latest_subscribers_by_account.values()])
    totals["followers"] = followers
    totals["engagement_rate_by_subscribers"] = (
        round(totals["engagements"] / followers * 100, 2)
        if totals["engagements"] is not None and followers
        else None
    )
    totals["engagement_rate_by_views"] = (
        round(totals["engagements"] / totals["views"] * 100, 2)
        if totals["engagements"] is not None and totals["views"]
        else None
    )
    weighted_watch = [(percentage, views) for percentage, views in latest_watch_percentage if views and views > 0]
    if weighted_watch:
        totals["average_view_percentage"] = round(
            sum(percentage * views for percentage, views in weighted_watch) / sum(views for _, views in weighted_watch), 2
        )
    else:
        totals["average_view_percentage"] = round(mean(percentage for percentage, _ in latest_watch_percentage), 2) if latest_watch_percentage else None
    weighted_duration = [(duration, views) for duration, views in view_duration_rows if views and views > 0]
    if weighted_duration:
        totals["average_view_duration_seconds"] = round(
            sum(duration * views for duration, views in weighted_duration) / sum(views for _, views in weighted_duration), 1
        )
    else:
        totals["average_view_duration_seconds"] = round(mean(duration for duration, _ in view_duration_rows), 1) if view_duration_rows else None

    portfolio_groups: dict[int, dict] = {}
    if workspace.workspace_type == "agency":
        for account in accounts:
            source = source_workspaces.get(account.workspace_id)
            if source is None or source.workspace_type != "creator":
                continue
            group = portfolio_groups.setdefault(source.id, {"workspace": source, "accounts": []})
            group["accounts"].append(account)
        creator_portfolio = []
        for source_id, group in portfolio_groups.items():
            creator_account_ids = {account.id for account in group["accounts"]}
            creator_rows = [row for row in channel_rows if row.social_account_id in creator_account_ids]
            creator_views = _sum_present([_nonnegative(row.views) for row in creator_rows])
            creator_likes = _sum_present([_nonnegative(row.likes) for row in creator_rows])
            creator_comments = _sum_present([_nonnegative(row.comments) for row in creator_rows])
            creator_shares = _sum_present([_nonnegative(row.shares) for row in creator_rows])
            interaction_values = [creator_likes, creator_comments, creator_shares]
            creator_engagements = sum(value for value in interaction_values if value is not None) if any(value is not None for value in interaction_values) else None
            creator_followers = _sum_present([
                latest_subscribers_by_account[account_id][1]
                for account_id in creator_account_ids
                if account_id in latest_subscribers_by_account
            ])
            creator_portfolio.append({
                "workspace_id": source_id,
                "name": group["workspace"].name,
                "channels": [
                    {"id": account.id, "name": account.display_name, "handle": account.handle, "platform": account.platform}
                    for account in group["accounts"]
                ],
                "channel_count": len(group["accounts"]),
                "views": creator_views,
                "engagements": creator_engagements,
                "followers": creator_followers,
                "engagement_rate_by_views": round(creator_engagements / creator_views * 100, 2) if creator_engagements is not None and creator_views else None,
            })
        creator_portfolio.sort(key=lambda item: item["views"] or 0, reverse=True)
    else:
        creator_portfolio = []

    latest_content: list[tuple[ContentItem, ContentMetricSnapshot | None]] = []
    if period_account_ids:
        content_rows = db.execute(
            select(ContentItem, ContentMetricSnapshot)
            .outerjoin(
                ContentMetricSnapshot,
                (ContentMetricSnapshot.content_item_id == ContentItem.id)
                & (ContentMetricSnapshot.range_days == days)
                & (ContentMetricSnapshot.metric_basis == "period"),
            )
            .where(ContentItem.social_account_id.in_(period_account_ids))
            .order_by(ContentMetricSnapshot.snapshot_date.desc().nullslast(), ContentItem.published_at.desc().nullslast())
        ).all()
        seen_content: set[int] = set()
        for content, snapshot in content_rows:
            if content.id in seen_content:
                continue
            seen_content.add(content.id)
            latest_content.append((content, snapshot))

    counter_content: list[tuple[ContentItem, ContentMetricSnapshot]] = []
    if account_ids:
        current_rows = db.execute(
            select(ContentItem, ContentMetricSnapshot)
            .join(
                ContentMetricSnapshot,
                (ContentMetricSnapshot.content_item_id == ContentItem.id)
                & (ContentMetricSnapshot.range_days == 0)
                & (ContentMetricSnapshot.metric_basis == "counter"),
            )
            .where(ContentItem.social_account_id.in_(account_ids))
            .order_by(ContentMetricSnapshot.snapshot_date.desc(), ContentItem.published_at.desc().nullslast())
        ).all()
        seen_content: set[int] = set()
        for content, snapshot in current_rows:
            if content.id in seen_content:
                continue
            seen_content.add(content.id)
            counter_content.append((content, snapshot))

    def content_engagement(snapshot: ContentMetricSnapshot | None) -> int | None:
        if snapshot is None:
            return None
        fields = [_nonnegative(snapshot.likes), _nonnegative(snapshot.comments), _nonnegative(snapshot.shares)]
        return sum(value for value in fields if value is not None) if any(value is not None for value in fields) else None

    counter_by_content_id = {content.id: snapshot for content, snapshot in counter_content}
    top_content = []
    for content, snapshot in sorted(latest_content, key=lambda pair: (pair[1].views or 0) if pair[1] else 0, reverse=True)[:10]:
        account = account_by_id.get(content.social_account_id)
        top_content.append(
            {
                "id": content.id,
                "title": content.title,
                "platform": account.platform if account else "unknown",
                "platform_name": account.display_name if account else "",
                "creator_workspace_id": account.workspace_id if account else None,
                "creator_workspace_name": source_workspaces.get(account.workspace_id).name if account and account.workspace_id in source_workspaces else None,
                "published_at": content.published_at.isoformat() if content.published_at else None,
                "url": content.url,
                "thumbnail_url": content.thumbnail_url,
                "duration_seconds": content.duration_seconds,
                "views": _nonnegative(snapshot.views) if snapshot else None,
                "lifetime_views": _nonnegative(counter_by_content_id[content.id].views) if content.id in counter_by_content_id else None,
                "lifetime_likes": _nonnegative(counter_by_content_id[content.id].likes) if content.id in counter_by_content_id else None,
                "lifetime_comments": _nonnegative(counter_by_content_id[content.id].comments) if content.id in counter_by_content_id else None,
                "counter_snapshot_date": counter_by_content_id[content.id].snapshot_date.isoformat() if content.id in counter_by_content_id else None,
                "likes": _nonnegative(snapshot.likes) if snapshot else None,
                "comments": _nonnegative(snapshot.comments) if snapshot else None,
                "shares": _nonnegative(snapshot.shares) if snapshot else None,
                "engagements": content_engagement(snapshot),
                "watch_minutes": snapshot.estimated_minutes_watched if snapshot else None,
                "average_view_duration_seconds": snapshot.average_view_duration_seconds if snapshot else None,
                "average_view_percentage": snapshot.average_view_percentage if snapshot else None,
                "range_start_date": snapshot.range_start_date.isoformat() if snapshot else None,
                "range_end_date": snapshot.range_end_date.isoformat() if snapshot else None,
            }
        )

    formats: dict[str, dict] = {
        "short_form_candidate": {"label": "Under 3 minutes (format candidate)", "videos": 0, "metric_videos": 0, "views": 0, "engagements": 0},
        "longer_video": {"label": "Over 3 minutes", "videos": 0, "metric_videos": 0, "views": 0, "engagements": 0},
    }
    hashtag_totals: dict[str, dict] = defaultdict(lambda: {"posts": 0, "metric_posts": 0, "views": 0, "engagements": 0})
    for content, snapshot in latest_content:
        if content.duration_seconds is not None:
            key = "short_form_candidate" if content.duration_seconds <= 180 else "longer_video"
            formats[key]["videos"] += 1
            if snapshot and snapshot.views is not None:
                formats[key]["metric_videos"] += 1
                formats[key]["views"] += snapshot.views
            if (engagements := content_engagement(snapshot)) is not None:
                formats[key]["engagements"] += engagements
        words = set(HASHTAG.findall(f"{content.title or ''} {content.description or ''}"))
        for word in words:
            hashtag = "#" + word.lower()
            hashtag_totals[hashtag]["posts"] += 1
            if snapshot and snapshot.views is not None:
                hashtag_totals[hashtag]["metric_posts"] += 1
                hashtag_totals[hashtag]["views"] += snapshot.views
            if (engagements := content_engagement(snapshot)) is not None:
                hashtag_totals[hashtag]["engagements"] += engagements
    for value in formats.values():
        value["average_views"] = round(value["views"] / value["metric_videos"]) if value["metric_videos"] else None
        value["engagement_rate_by_views"] = round(value["engagements"] / value["views"] * 100, 2) if value["views"] else None
    hashtags = [
        {"tag": tag, **stats, "average_views": round(stats["views"] / stats["metric_posts"]) if stats["metric_posts"] else None}
        for tag, stats in sorted(hashtag_totals.items(), key=lambda item: (item[1]["views"], item[1]["posts"]), reverse=True)[:50]
    ]

    countries: list[dict] = []
    demographics: list[dict] = []
    for account_id in account_ids:
        for category, destination in (("country", countries), ("demographics", demographics)):
            rows = db.scalars(
                select(AudienceBreakdownSnapshot)
                .where(
                    AudienceBreakdownSnapshot.social_account_id == account_id,
                    AudienceBreakdownSnapshot.category == category,
                    AudienceBreakdownSnapshot.range_days == days,
                )
                .order_by(AudienceBreakdownSnapshot.snapshot_date.desc())
            ).all()
            if not rows:
                continue
            latest_date = rows[0].snapshot_date
            rows = [row for row in rows if row.snapshot_date == latest_date]
            total_views = sum(row.views or 0 for row in rows)
            for row in rows:
                share = row.viewer_percentage
                if category == "country" and total_views:
                    share = round((row.views or 0) / total_views * 100, 2)
                destination.append(
                    {
                        "platform": account_by_id[account_id].platform,
                        "segment": row.segment,
                        "views": row.views,
                        "share_pct": share,
                    }
                )
    countries.sort(key=lambda item: item["views"] or 0, reverse=True)
    demographics.sort(key=lambda item: item["share_pct"] or 0, reverse=True)

    reach_rows = db.scalars(
        select(AudienceBreakdownSnapshot)
        .where(
            AudienceBreakdownSnapshot.social_account_id.in_(period_account_ids),
            AudienceBreakdownSnapshot.category == "reach",
            AudienceBreakdownSnapshot.range_days == 0,
            AudienceBreakdownSnapshot.snapshot_date >= start_date,
            AudienceBreakdownSnapshot.snapshot_date <= range_end_date,
        )
    ).all() if period_account_ids else []
    impression_values = [_nonnegative(row.views) for row in reach_rows]
    thumbnail_impressions = _sum_present(impression_values)
    weighted_ctr_rows = [
        (row.viewer_percentage, row.views)
        for row in reach_rows
        if row.viewer_percentage is not None and row.views is not None and row.views > 0
    ]
    totals["thumbnail_impressions"] = thumbnail_impressions
    totals["thumbnail_impressions_ctr"] = (
        round(sum(ctr * impressions for ctr, impressions in weighted_ctr_rows) / sum(impressions for _, impressions in weighted_ctr_rows), 2)
        if weighted_ctr_rows
        else None
    )

    view_series = [float(point["views"]) for point in trend if point["views"] is not None]
    net_subscriber_series = [
        float((point["subscribers_gained"] or 0) - (point["subscribers_lost"] or 0))
        for point in trend
        if point["subscribers_gained"] is not None or point["subscribers_lost"] is not None
    ]
    forecast_available = len(view_series) >= 7 and len(net_subscriber_series) >= 7 and followers is not None
    forecast = {"available": forecast_available, "method": "linear trend over daily YouTube Analytics data", "horizon_days": 7}
    if forecast_available:
        predicted_views = _regression_forecast(view_series)
        net_points = _regression_forecast(net_subscriber_series, clamp_zero=False)
        forecast.update(
            {
                "daily_views": [round(value) for value in predicted_views],
                "views_next_7_days": round(sum(predicted_views)),
                "audience_change_next_7_days": round(sum(net_points)),
                "audience_size_in_7_days": max(0, int(followers + sum(net_points))),
                "direction": "up" if predicted_views[-1] >= predicted_views[0] else "down",
            }
        )
        for metric in ("likes", "comments", "shares"):
            metric_series = [float(point[metric]) for point in trend if point[metric] is not None]
            forecast[metric + "_next_7_days"] = (
                round(sum(_regression_forecast(metric_series))) if len(metric_series) >= 7 else None
            )
    else:
        forecast["reason"] = "Sync at least seven days of YouTube Analytics data to generate a directional forecast."

    last_synced = max((account.last_synced_at for account in accounts if account.last_synced_at), default=None)
    top_country = countries[0] if countries else None
    platform_snapshots = []
    for row in counter_rows:
        account = account_by_id[row.social_account_id]
        platform_snapshots.append({
            "account_id": account.id,
            "platform": account.platform,
            "display_name": account.display_name,
            "handle": account.handle,
            "followers": row.subscriber_count,
            "views": row.views,
            "impressions": row.impressions,
            "reach": row.reach,
            "likes": row.likes,
            "comments": row.comments,
            "shares": row.shares,
            "saves": row.saves,
            "snapshot_date": row.metric_date.isoformat(),
            "scopes": account.scopes or [],
        })
    current_posts = []
    platform_post_counts: dict[str, int] = defaultdict(int)
    displayed_post_counts: dict[str, int] = defaultdict(int)
    for content, snapshot in counter_content:
        account = account_by_id.get(content.social_account_id)
        if account is None or account.platform == "youtube":
            continue
        platform_post_counts[account.platform] += 1
        if displayed_post_counts[account.platform] < 30:
            current_posts.append({
                "id": content.id,
                "title": content.title,
                "platform": account.platform,
                "platform_name": account.display_name,
                "published_at": content.published_at.isoformat() if content.published_at else None,
                "url": content.url,
                "thumbnail_url": content.thumbnail_url,
                "content_type": content.content_type,
                "views": snapshot.views,
                "impressions": snapshot.impressions,
                "reach": snapshot.reach,
                "likes": snapshot.likes,
                "comments": snapshot.comments,
                "shares": snapshot.shares,
                "saves": snapshot.saves,
                "snapshot_date": snapshot.snapshot_date.isoformat(),
            })
            displayed_post_counts[account.platform] += 1
        # Count every imported item, but keep up to 30 displayed items per
        # platform so one channel cannot hide another channel's table.
    history_cutoff = today - timedelta(days=days)
    platform_history = []
    for row in sorted(all_counter_rows, key=lambda item: (item.metric_date, item.social_account_id)):
        account = account_by_id.get(row.social_account_id)
        if account is None or account.platform == "youtube" or row.metric_date < history_cutoff:
            continue
        platform_history.append({
            "account_id": account.id,
            "platform": account.platform,
            "display_name": account.display_name,
            "date": row.metric_date.isoformat(),
            "followers": row.subscriber_count,
            "views": row.views,
            "impressions": row.impressions,
            "reach": row.reach,
            "likes": row.likes,
            "comments": row.comments,
            "shares": row.shares,
            "saves": row.saves,
        })
    return {
        "range_days": days,
        "range_start_date": start_date.isoformat(),
        "range_end_date": range_end_date.isoformat(),
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "connection": empty,
        "last_synced_at": _utc_iso(last_synced),
        "summary": totals,
        "creator_portfolio": creator_portfolio,
        "trend": trend,
        "top_content": top_content,
        "platform_snapshots": platform_snapshots,
        "current_platform_content": current_posts,
        "platform_post_counts": dict(platform_post_counts),
        "platform_history": platform_history,
        "content_formats": list(formats.values()),
        "hashtags": hashtags,
        "hashtag_breakdown": _hashtag_breakdown(
            latest_content, counter_content, account_by_id, start_date, today - timedelta(days=days - 1), today
        ),
        "audience": {
            "countries": countries[:12],
            "demographics": demographics[:20],
            "top_country": top_country,
        },
        "forecast": forecast,
        "availability": {
            "impressions": {"available": bool(reach_rows), "reason": "Enable the YouTube Reporting API in Google Cloud, then return to CreatorIQ and click Sync now. YouTube creates the daily report asynchronously; the first report can take up to 48 hours."},
            "completion_rate": {"available": totals["average_view_percentage"] is not None, "reason": "Sync YouTube for average percentage watched. YouTube does not return an exact count of viewers who watched to the final frame."},
        },
    }
