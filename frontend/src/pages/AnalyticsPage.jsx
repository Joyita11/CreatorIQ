import { Activity, Bookmark, Eye, Heart, MessageCircle, Share2, Timer } from "lucide-react";
import { ConnectionNotice, formatNumber, LoadingState, MetricTile, PageHeader, PlatformPicker, rangeLabel, RangePicker } from "../components/AnalyticsComponents";
import { useAnalyticsRange } from "../hooks/useAnalyticsRange";
import { useAnalyticsPlatform } from "../hooks/useAnalyticsPlatform";
import { useAnalytics } from "../hooks/useAnalytics";
import { useAuth } from "../auth/AuthContext";
import PlatformAnalyticsView from "../components/PlatformAnalyticsView";

function InsightMetricCard({ tag, title, value, detail }) {
  return <article className="unavailable-card insight-metric-card"><span className="unavailable-tag">{tag}</span><strong>{title}</strong><div className="insight-metric-value">{value}</div><p>{detail}</p></article>;
}

export default function AnalyticsPage() {
  const { activeWorkspace } = useAuth();
  const isAgency = activeWorkspace?.workspace_type === "agency";
  const isMarketing = activeWorkspace?.workspace_type === "marketing";
  const [days, setDays] = useAnalyticsRange();
  const { data, error, loading, refresh } = useAnalytics(days);
  const [platform, setPlatform] = useAnalyticsPlatform();
  if (loading) return <LoadingState label="Tuning into your content performance…" />;
  if (error) return <div className="page-error" role="alert"><strong>Content analytics didn’t load.</strong><span>{error}</span><button className="secondary-button" onClick={refresh}>Try again</button></div>;

  if (platform !== "all" && platform !== "youtube") return <PlatformAnalyticsView platform={platform} section="content" data={data} onPlatformChange={setPlatform} />;

  const summary = data.summary || {};
  const posts = data.top_content || [];
  const summaryMetrics = [
    { label: "Views", key: "views", helper: `${isAgency || isMarketing ? "shared creator channels" : "YouTube"} · last ${rangeLabel(days)}`, icon: Eye, tone: "views" },
    { label: "Likes", key: "likes", helper: "positive reactions", icon: Heart, tone: "engagement" },
    { label: "Comments", key: "comments", helper: "conversation started", icon: MessageCircle, tone: "followers" },
    { label: "Shares", key: "shares", helper: "shared through YouTube", icon: Share2, tone: "rate" },
  ].filter((metric) => summary[metric.key] != null).map((metric) => ({ ...metric, value: formatNumber(summary[metric.key]) }));
  const columns = [
    { key: "views", label: `${rangeLabel(days)} views` },
    { key: "lifetime_views", label: "Current views" },
    { key: "likes", label: `${rangeLabel(days)} likes` },
    { key: "comments", label: "Comments" },
    { key: "shares", label: "Shares" },
    { key: "average_view_percentage", label: "Avg. watch", format: (value) => `${Number(value).toFixed(1)}%` },
  ].filter((column) => posts.some((item) => item[column.key] != null));
  const contentAvailable = posts.length > 0 && columns.length > 0;
  const engagementRows = [
    { key: "likes", label: "Likes", icon: Heart },
    { key: "comments", label: "Comments", icon: MessageCircle },
    { key: "shares", label: "Shares", icon: Share2 },
    { key: "estimated_minutes_watched", label: "Watch time", icon: Timer, format: (value) => `${formatNumber(value)} min` },
  ].filter((item) => summary[item.key] != null);
  const engagementRate = summary.engagement_rate_by_views;
  const hasEngagement = engagementRate != null || engagementRows.length > 0 || summary.engagement_rate_by_subscribers != null;
  const formats = (data.content_formats || []).filter((format) => format.videos > 0 && format.average_views != null);
  const hashtags = (data.hashtags || []).filter((tag) => tag.average_views != null && tag.posts > 0).slice(0, 8);
  const formatHashtagInsights = formats.length > 0 || hashtags.length > 0;
  const reachCards = [
    summary.thumbnail_impressions != null && { tag: "YOUTUBE REACH REPORT", title: "Thumbnail impressions", value: formatNumber(summary.thumbnail_impressions), detail: "Eligible times thumbnails were shown." },
    summary.thumbnail_impressions_ctr != null && { tag: "YOUTUBE REACH REPORT", title: "Impression click-through rate", value: `${summary.thumbnail_impressions_ctr.toFixed(2)}%`, detail: "Impressions that led viewers to click and watch." },
    summary.average_view_percentage != null && { tag: "AVERAGE WATCH DEPTH", title: "Average video watched", value: `${summary.average_view_percentage.toFixed(1)}%`, detail: "Average portion of a video watched." },
  ].filter(Boolean);

  return (
    <div className="analytics-page">
      <PageHeader kicker={isAgency ? "AGENCY PORTFOLIO · CREATOR CONTENT" : isMarketing ? "MARKETING · SHARED CREATOR CONTENT" : "CONTENT ANALYTICS"} title={activeWorkspace?.workspace_type === "creator" ? "Make your next post a little smarter" : isAgency ? "Compare content across your creators" : "Review creator content for your campaigns"} description={activeWorkspace?.workspace_type === "creator" ? "See what earned attention, what kept people watching, and which topics are showing up in your best work." : isAgency ? "Review synced posts and compare performance from creator workspaces shared with your agency." : "Explore approved creator posts and use their performance to inform campaign planning."} actions={<div className="platform-range-actions"><PlatformPicker value={platform} onChange={setPlatform} accounts={data.connection?.accounts || []} /><RangePicker value={days} onChange={setDays} /></div>} />
      <ConnectionNotice data={data} refresh={refresh} />

      {summaryMetrics.length > 0 && <section className="metric-grid" aria-label="Content performance metrics">{summaryMetrics.map((metric) => <MetricTile key={metric.label} {...metric} />)}</section>}

      <section className="dashboard-grid dashboard-grid-main analytics-dashboard-grid">
        {contentAvailable && <article className="panel analytics-table-panel">
          <div className="panel-heading"><div><span className="eyebrow">POST BY POST</span><h2>{isAgency ? "Top content across the portfolio" : isMarketing ? "Creator posts to consider" : "What’s catching on"}</h2><p>Only metrics returned by YouTube are shown.</p></div><span className="tiny-sticker">{posts.length} posts</span></div>
          <div className="content-table-wrap"><table className="content-table"><thead><tr><th>CONTENT</th>{(isAgency || isMarketing) && <th>CREATOR WORKSPACE</th>}{columns.map((column) => <th key={column.key}>{column.label}</th>)}</tr></thead><tbody>
            {posts.map((item) => <tr key={item.id}><td><a className="post-cell post-link" href={item.url} target="_blank" rel="noreferrer"><span className="post-thumb video-thumb">{item.thumbnail_url ? <img src={item.thumbnail_url} alt="" /> : <span>✦</span>}</span><span className="post-title">{item.title}</span></a></td>{(isAgency || isMarketing) && <td>{item.creator_workspace_name || item.platform_name || "Shared creator"}</td>}{columns.map((column) => <td className="table-number" key={column.key}>{column.format ? column.format(item[column.key]) : formatNumber(item[column.key])}</td>)}</tr>)}
          </tbody></table></div>
          <div className="mobile-content-list">{posts.map((item) => <a className="mobile-content-row" href={item.url} target="_blank" rel="noreferrer" key={`mobile-${item.id}`}><span className="post-thumb video-thumb">{item.thumbnail_url ? <img src={item.thumbnail_url} alt="" /> : "✦"}</span><div><strong>{item.title}</strong><span>{columns.filter((column) => item[column.key] != null).map((column) => `${formatNumber(item[column.key])} ${column.label}`).join(" · ")}</span></div></a>)}</div>
        </article>}

        {hasEngagement && <article className="panel engagement-panel">
          <div className="panel-heading"><div><span className="eyebrow">AUDIENCE RESPONSE</span><h2>Engagement signals</h2><p>Metrics currently returned by YouTube.</p></div><span className="metric-icon metric-icon-engagement"><Activity size={16} /></span></div>
          {engagementRate != null && <div className="engagement-big-number">{engagementRate}%<small>interactions ÷ views</small></div>}
          <div className="engagement-breakdown">{engagementRows.map(({ key, label, icon: Icon, format }) => <div key={key}><Icon size={15} /><span>{label}</span><strong>{format ? format(summary[key]) : formatNumber(summary[key])}</strong></div>)}</div>
          {summary.engagement_rate_by_subscribers != null && <p className="metric-definition">Engagement rate by subscribers: {summary.engagement_rate_by_subscribers}%. Formula: interactions ÷ latest subscriber count.</p>}
        </article>}
      </section>

      {platform === "all" && (data.platform_snapshots?.length > 0 || data.current_platform_content?.length > 0) && <section className="platform-counter-section" aria-label="Latest social platform counters">
        <article className="panel content-panel">
          <div className="panel-heading"><div><span className="eyebrow">YOUR OTHER CHANNELS</span><h2>Fresh signals from your socials</h2><p>Latest counters from each platform sync.</p></div><span className="tiny-sticker">Latest syncs</span></div>
          {data.platform_snapshots?.length > 0 && <div className="platform-counter-grid">{data.platform_snapshots.map((item) => <div className="platform-counter-card" key={item.account_id}><span>{item.platform.toUpperCase()} · {item.handle || item.display_name}</span><strong>{formatNumber(item.followers)}</strong><small>followers · snapshot {item.snapshot_date}</small></div>)}</div>}
          {data.current_platform_content?.length > 0 && <div className="platform-counter-table"><table><thead><tr><th>POST / VIDEO</th><th>PLATFORM</th><th>VIEWS</th><th>LIKES</th><th>COMMENTS</th><th>SHARES</th><th>SNAPSHOT</th></tr></thead><tbody>{data.current_platform_content.slice(0, 20).map((item) => <tr key={item.id}><td><a href={item.url} target="_blank" rel="noreferrer">{item.title}</a></td><td>{item.platform}</td><td>{formatNumber(item.views)}</td><td>{formatNumber(item.likes)}</td><td>{formatNumber(item.comments)}</td><td>{formatNumber(item.shares)}</td><td>{item.snapshot_date}</td></tr>)}</tbody></table></div>}
        </article>
      </section>}

      {formatHashtagInsights && <section className="panel content-panel analytics-content-panel">
        <div className="panel-heading"><div><span className="eyebrow">CONTENT PATTERNS</span><h2>Video length & topic signals</h2><p>Patterns across published videos and tagged posts.</p></div></div>
        <div className="insight-grid">
          {formats.map((format) => <article className="format-insight-card" key={format.label}><span className="format-insight-icon">{format.label.startsWith("Under") ? "⚡" : "🎬"}</span><strong>{format.label}</strong><div className="format-insight-number">{formatNumber(format.average_views)}<small>avg views / video</small></div><div className="format-insight-meta">{format.videos} videos{format.engagement_rate_by_views != null ? ` · ${format.engagement_rate_by_views}% engagements / views` : ""}</div></article>)}
          {hashtags.length > 0 && <div className="hashtag-card"><div className="hashtag-card-title"><Bookmark size={15} /><strong>Hashtags in recent uploads</strong></div><div className="hashtag-list">{hashtags.map((tag) => <div className="hashtag-row" key={tag.tag}><span>{tag.tag}</span><small>{tag.posts} posts</small><strong>{formatNumber(tag.average_views)} avg views</strong></div>)}</div></div>}
        </div>
      </section>}

      {reachCards.length > 0 && <section className="unavailable-grid" aria-label="Additional YouTube performance metrics">{reachCards.map((card) => <InsightMetricCard key={card.title} {...card} />)}</section>}
    </div>
  );
}
