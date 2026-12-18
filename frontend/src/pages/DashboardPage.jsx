import { CircleDollarSign, Clock3, Eye, Heart, MousePointer2, Sparkles, Users } from "lucide-react";
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Area, AreaChart, Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { ConnectionNotice, EmptyPanel, formatNumber, LoadingState, MetricTile, PageHeader, PlatformPicker, rangeLabel, RangePicker } from "../components/AnalyticsComponents";
import { useAnalyticsRange } from "../hooks/useAnalyticsRange";
import { useAnalyticsPlatform } from "../hooks/useAnalyticsPlatform";
import { useAnalytics } from "../hooks/useAnalytics";
import { useAuth } from "../auth/AuthContext";
import { api } from "../api";
import PlatformAnalyticsView from "../components/PlatformAnalyticsView";

function TrendTooltip({ active, payload, label }) {
  if (!active || !payload?.length) return null;
  return <div className="chart-tooltip"><strong>{label}</strong><span>{formatNumber(payload[0]?.value)} views</span><span>{formatNumber(payload[1]?.value)} engagements</span></div>;
}

function readableDate(value) {
  return value ? new Intl.DateTimeFormat("en", { month: "short", day: "numeric" }).format(new Date(value)) : "Date unavailable";
}

export default function DashboardPage() {
  const { user, activeWorkspace } = useAuth();
  const [days, setDays] = useAnalyticsRange();
  const { data, error, loading, refresh } = useAnalytics(days);
  const [platform, setPlatform] = useAnalyticsPlatform();
  const [campaignData, setCampaignData] = useState(null);
  const [revenueData, setRevenueData] = useState(null);
  const [campaignsLoading, setCampaignsLoading] = useState(false);
  const [campaignsError, setCampaignsError] = useState("");
  const isMarketingWorkspace = activeWorkspace?.workspace_type === "marketing";

  useEffect(() => {
    if (!isMarketingWorkspace) {
      setCampaignData(null);
      setCampaignsLoading(false);
      setCampaignsError("");
      return;
    }
    let current = true;
    setCampaignData(null);
    setCampaignsLoading(true);
    setCampaignsError("");
    api.marketingCampaigns(days).then((result) => {
      if (current) setCampaignData(result);
    }).catch((loadError) => {
      if (current) {
        setCampaignData({ campaigns: [] });
        setCampaignsError(loadError.message || "Campaign performance could not be loaded.");
      }
    }).finally(() => {
      if (current) setCampaignsLoading(false);
    });
    return () => { current = false; };
  }, [activeWorkspace?.id, days, isMarketingWorkspace]);

  useEffect(() => {
    if (!isMarketingWorkspace) {
      setRevenueData(null);
      return;
    }
    let current = true;
    api.revenue().then((result) => { if (current) setRevenueData(result); }).catch(() => { if (current) setRevenueData(null); });
    return () => { current = false; };
  }, [activeWorkspace?.id, isMarketingWorkspace]);

  if (loading) return <LoadingState label="Gathering your creator insights…" />;
  if (error) return <div className="page-error" role="alert"><strong>We couldn’t load your overview.</strong><span>{error}</span><button className="secondary-button" onClick={refresh}>Try again</button></div>;
  if (platform !== "all" && platform !== "youtube") return <PlatformAnalyticsView platform={platform} section={isMarketingWorkspace ? "overview" : "content"} campaigns={campaignData?.campaigns || []} campaignsLoading={campaignsLoading || (isMarketingWorkspace && campaignData === null)} campaignsError={campaignsError} data={data} onPlatformChange={setPlatform} />;

  const summary = data.summary || {};
  const firstName = user?.full_name?.split(" ")[0] || "Creator";
  const isCreatorWorkspace = activeWorkspace?.workspace_type === "creator";
  const isAgencyWorkspace = activeWorkspace?.workspace_type === "agency";
  const campaigns = campaignData?.campaigns || [];
  const campaignPosts = campaigns.flatMap((campaign) => campaign.posts.map((post) => ({ ...post, campaign_name: campaign.name })));
  const overviewPosts = isMarketingWorkspace ? campaignPosts : data.top_content;
  const hasContentMetrics = overviewPosts.some((item) => [item.views, item.likes, item.comments, item.shares].some((value) => value !== null && value !== undefined));
  const hasSyncedContentMetrics = data.top_content.some((item) => item.views !== null);
  const activeCampaignCount = campaigns.filter((campaign) => campaign.status === "active").length;
  const campaignPlatformMetrics = campaigns.flatMap((campaign) => Object.values(campaign.metrics_by_platform || {}));
  const campaignViews = campaignPlatformMetrics.filter((metrics) => metrics.platform === "youtube").reduce((total, metrics) => total + (metrics.views || 0), 0);
  const campaignPlatforms = new Set(campaignPlatformMetrics.map((metrics) => metrics.platform)).size;
  const marketingRevenue = revenueData?.summary?.received || 0;
  const revenueCurrency = revenueData?.currency || "INR";
  const formattedMarketingRevenue = new Intl.NumberFormat("en-IN", { style: "currency", currency: revenueCurrency, maximumFractionDigits: 0 }).format(marketingRevenue);
  const sharedRevenueByCurrency = Object.entries(revenueData?.shared_summary_by_currency || {}).filter(([, summary]) => summary.record_count > 0);
  const sharedRevenueValues = sharedRevenueByCurrency.map(([currency, summary]) => new Intl.NumberFormat("en-IN", { style: "currency", currency, maximumFractionDigits: 0 }).format(summary.received));
  const sharedRevenueDetails = (revenueData?.shared_summary_by_creator_currency || []).map((item) => `${item.creator_workspace_name} · ${item.currency}: ${new Intl.NumberFormat("en-IN", { style: "currency", currency: item.currency, maximumFractionDigits: 0 }).format(item.received)} received · ${new Intl.NumberFormat("en-IN", { style: "currency", currency: item.currency, maximumFractionDigits: 0 }).format(item.expected)} expected · ${new Intl.NumberFormat("en-IN", { style: "currency", currency: item.currency, maximumFractionDigits: 0 }).format(item.overdue)} overdue`);
  const portfolio = data.creator_portfolio || [];
  const portfolioChannels = portfolio.reduce((total, creator) => total + creator.channel_count, 0);
  const overviewTitle = isCreatorWorkspace ? <>Good morning, {firstName}<span className="wave">✦</span></> : <>{activeWorkspace?.name || "Workspace"}<span className="wave">✦</span></>;
  const overviewDescription = isCreatorWorkspace ? "A lively little home for the numbers behind your next big idea." : isAgencyWorkspace ? "Compare each creator who has shared their workspace with your agency portfolio." : "Organize approved creator posts into brand campaigns and track their synced performance.";
  const creatorMetrics = [
    { label: "Video views", value: formatNumber(summary.views), helper: `${isCreatorWorkspace ? "YouTube" : "Shared creators"} · last ${rangeLabel(days)}`, icon: Eye, tone: "views" },
    { label: "Engagements", value: formatNumber(summary.engagements), helper: "likes + comments + shares", icon: Heart, tone: "engagement" },
    { label: "Engagement rate", value: summary.engagement_rate_by_subscribers == null ? "—" : `${summary.engagement_rate_by_subscribers}%`, helper: "interactions ÷ subscribers", icon: MousePointer2, tone: "rate" },
    { label: "Subscribers", value: formatNumber(summary.followers), helper: "latest available channel total", icon: Users, tone: "followers" },
  ];
  const agencyMetrics = [
    { label: "Shared creators", value: formatNumber(portfolio.length), helper: "creator workspaces in portfolio", icon: Users, tone: "followers" },
    { label: "Connected channels", value: formatNumber(portfolioChannels), helper: "across shared creators", icon: Eye, tone: "views" },
    { label: "Portfolio views", value: formatNumber(summary.views), helper: `last ${rangeLabel(days)}`, icon: Eye, tone: "engagement" },
    { label: "Portfolio interactions", value: formatNumber(summary.engagements), helper: "likes + comments + shares", icon: Heart, tone: "rate" },
  ];
  const marketingMetrics = [
    { label: "Active campaigns", value: formatNumber(activeCampaignCount), helper: "within planned dates", icon: Users, tone: "followers" },
    { label: "Selected creator posts", value: formatNumber(campaignPosts.length), helper: "grouped into your campaigns", icon: Eye, tone: "views" },
    { label: "YouTube period views", value: formatNumber(campaignViews), helper: `YouTube only · last ${rangeLabel(days)}`, icon: Eye, tone: "engagement" },
    { label: "Platforms represented", value: formatNumber(campaignPlatforms), helper: "channel metrics stay separate", icon: Heart, tone: "rate" },
    { label: "Revenue received", value: formattedMarketingRevenue, helper: `${revenueCurrency} · received in this workspace`, icon: CircleDollarSign, tone: "followers" },
    ...(sharedRevenueValues.length ? [{ label: "Shared creator revenue", value: sharedRevenueValues.length > 1 ? `${sharedRevenueValues.length} currencies` : sharedRevenueValues[0], helper: sharedRevenueDetails.join(" · "), icon: CircleDollarSign, tone: "rate" }] : []),
  ];
  const metrics = isAgencyWorkspace ? agencyMetrics : isMarketingWorkspace ? marketingMetrics : creatorMetrics;
  const visibleMetrics = metrics.filter((metric) => metric.value != null && metric.value !== "—");

  return (
    <div className="dashboard-page analytics-page">
      <PageHeader
        kicker={isCreatorWorkspace ? "YOUR CREATOR OVERVIEW" : isAgencyWorkspace ? "AGENCY CREATOR PORTFOLIO" : "MARKETING CAMPAIGN OVERVIEW"}
        title={overviewTitle}
        description={overviewDescription}
        actions={<div className="platform-range-actions"><PlatformPicker value={platform} onChange={setPlatform} accounts={data.connection?.accounts || []} /><RangePicker value={days} onChange={setDays} /></div>}
      />
      <ConnectionNotice data={data} refresh={refresh} />

      {visibleMetrics.length > 0 && <section className="metric-grid" aria-label={isMarketingWorkspace ? "Campaign performance summary" : isAgencyWorkspace ? "Agency portfolio summary" : "Creator performance summary"}>
        {visibleMetrics.map((metric) => <MetricTile key={metric.label} {...metric} />)}
      </section>}

      <section className="dashboard-grid dashboard-grid-main analytics-dashboard-grid">
        <article className="panel trend-panel">
          <div className="panel-heading"><div><span className="eyebrow">THE MOMENTUM</span><h2>{isAgencyWorkspace ? "Portfolio views & engagement" : isMarketingWorkspace ? "Shared creator momentum" : "Views & engagement"}</h2><p>Day-by-day YouTube Analytics across the channels available in this workspace.</p></div><span className="tiny-sticker">✦ {rangeLabel(days)} view</span></div>
          {data.trend.length ? <>
            <div className="chart-legend"><span><i className="legend-mark legend-views" /> Views</span><span><i className="legend-mark legend-engagements" /> Engagements</span></div>
            <div className="trend-chart" role="img" aria-label="Chart showing daily YouTube views and engagements">
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={data.trend} margin={{ top: 8, right: 8, left: -18, bottom: 0 }}>
                  <defs><linearGradient id="viewsFill" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stopColor="#6558d3" stopOpacity={0.2} /><stop offset="100%" stopColor="#6558d3" stopOpacity={0} /></linearGradient><linearGradient id="engagementFill" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stopColor="#39b8a4" stopOpacity={0.15} /><stop offset="100%" stopColor="#39b8a4" stopOpacity={0} /></linearGradient></defs>
                  <CartesianGrid stroke="#edf0f3" vertical={false} />
                  <XAxis dataKey="label" axisLine={false} tickLine={false} tick={{ fill: "#9399a7", fontSize: 10 }} dy={10} minTickGap={22} />
                  <YAxis axisLine={false} tickLine={false} tick={{ fill: "#9399a7", fontSize: 10 }} tickFormatter={formatNumber} />
                  <Tooltip content={<TrendTooltip />} />
                  <Area type="monotone" dataKey="views" stroke="#6558d3" strokeWidth={2.5} fill="url(#viewsFill)" connectNulls={false} />
                  <Area type="monotone" dataKey="engagements" stroke="#39b8a4" strokeWidth={2.3} fill="url(#engagementFill)" connectNulls={false} />
                </AreaChart>
              </ResponsiveContainer>
            </div>
          </> : <EmptyPanel title="Your chart is ready for real data">Connect your YouTube channel, then sync to fill this chart with daily views, likes, comments, and shares.</EmptyPanel>}
        </article>

        <article className="panel format-panel">
          <div className="panel-heading"><div><span className="eyebrow">CONTENT MIX</span><h2>{isMarketingWorkspace ? "Shared creator format mix" : isAgencyWorkspace ? "Portfolio format mix" : "What you’re publishing"}</h2><p>Compare views across video length groups.</p></div><span className="sample-count">{data.top_content.length} videos</span></div>
          {hasSyncedContentMetrics ? <>
            <div className="platform-chart" role="img" aria-label="Chart comparing views by content duration group">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={data.content_formats} layout="vertical" margin={{ top: 4, right: 8, left: 3, bottom: 0 }} barSize={13}>
                  <CartesianGrid stroke="#edf0f3" horizontal={false} />
                  <XAxis type="number" axisLine={false} tickLine={false} tick={{ fill: "#9399a7", fontSize: 9 }} tickFormatter={formatNumber} />
                  <YAxis type="category" dataKey="label" axisLine={false} tickLine={false} width={132} tick={{ fill: "#626a7a", fontSize: 9, fontWeight: 600 }} />
                  <Tooltip formatter={(value) => [formatNumber(value), "Views"]} cursor={{ fill: "#f7f7fb" }} />
                  <Bar dataKey="views" fill="#8d83e2" radius={[0, 6, 6, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
            <p className="tiny-disclaimer">Duration is a proxy; YouTube’s API doesn’t provide video orientation to confirm Shorts.</p>
          </> : <EmptyPanel title="Your content mix will show here">Sync a channel with published videos to compare performance by video length.</EmptyPanel>}
          {summary.estimated_minutes_watched != null && <div className="mini-stat-row"><span><Clock3 size={14} /> Watch time</span><strong>{formatNumber(summary.estimated_minutes_watched)} min</strong></div>}
        </article>
      </section>

      {isAgencyWorkspace && <section className="panel content-panel analytics-content-panel">
        <div className="panel-heading content-heading"><div><span className="eyebrow">CREATOR PORTFOLIO</span><h2>Performance by creator</h2><p>Compare the creator workspaces shared with your agency over the last {rangeLabel(days)}.</p></div><Link className="text-link" to="/analytics">Explore portfolio <span>↗</span></Link></div>
        {portfolio.length ? <div className="content-table-wrap"><table className="content-table"><thead><tr><th>CREATOR WORKSPACE</th><th>CHANNELS</th><th>FOLLOWERS</th><th>{`${rangeLabel(days)} VIEWS`}</th><th>INTERACTIONS</th><th>INTERACTIONS / VIEWS</th></tr></thead><tbody>{portfolio.map((creator) => <tr key={creator.workspace_id}><td><strong>{creator.name}</strong><small className="portfolio-channel-names">{creator.channels.map((channel) => channel.name).join(" · ")}</small></td><td className="table-number">{creator.channel_count}</td><td className="table-number">{formatNumber(creator.followers)}</td><td className="table-number">{formatNumber(creator.views)}</td><td className="table-number">{formatNumber(creator.engagements)}</td><td className="table-number">{creator.engagement_rate_by_views == null ? "—" : `${creator.engagement_rate_by_views}%`}</td></tr>)}</tbody></table></div> : <EmptyPanel title="No creators in the portfolio yet">Invite creators to share their workspace. Their channels will be compared here once analytics are synced.</EmptyPanel>}
      </section>}

      {isMarketingWorkspace && <section className="panel content-panel analytics-content-panel">
        <div className="panel-heading content-heading"><div><span className="eyebrow">BRAND CAMPAIGNS</span><h2>Campaign performance</h2><p>Each platform’s metrics and reporting window are shown separately.</p></div><Link className="text-link" to="/campaigns">Manage campaigns <span>↗</span></Link></div>
        {campaigns.length ? <div className="content-table-wrap"><table className="content-table"><thead><tr><th>CAMPAIGN</th><th>STATUS</th><th>POSTS</th><th>PLATFORM METRICS</th></tr></thead><tbody>{campaigns.map((campaign) => <tr key={campaign.id}><td><strong>{campaign.name}</strong><small className="portfolio-channel-names">{campaign.brand || campaign.objective || "Creator collaboration"}</small></td><td><span className={`campaign-status campaign-status-${campaign.status}`}>{campaign.status}</span></td><td className="table-number">{campaign.posts.length}</td><td><div className="campaign-dashboard-breakdown">{Object.values(campaign.metrics_by_platform || {}).map((metrics) => <div key={metrics.platform}><strong>{metrics.platform_label}</strong><small>{metrics.metric_label}{metrics.metrics_as_of && metrics.metric_basis === "counter" ? ` · synced ${metrics.metrics_as_of}` : ""}</small><span>{[metrics.views !== null ? `${formatNumber(metrics.views)} views` : null, metrics.likes !== null ? `${formatNumber(metrics.likes)} likes` : null, metrics.comments !== null ? `${formatNumber(metrics.comments)} comments` : null, metrics.shares !== null ? `${formatNumber(metrics.shares)} shares` : null].filter(Boolean).join(" · ") || "No metrics returned"}</span></div>)}</div></td></tr>)}</tbody></table></div> : <EmptyPanel title="No campaigns yet">Create a campaign group, select shared creator posts, then return here to track their synced performance.</EmptyPanel>}
      </section>}

      <section className="panel content-panel analytics-content-panel">
        <div className="panel-heading content-heading"><div><span className="eyebrow">{isMarketingWorkspace ? "SELECTED CAMPAIGN POSTS" : "CONTENT SPOTLIGHT"}</span><h2>{isCreatorWorkspace ? "Your top videos" : isAgencyWorkspace ? "Top shared creator content" : "Posts in your campaigns"}</h2><p>Period metrics cover the last {rangeLabel(days)} when available; current counters show the latest sync.</p></div><Link className="text-link" to={isMarketingWorkspace ? "/campaigns" : "/analytics"}>Explore content <span>↗</span></Link></div>
        {hasContentMetrics ? <div className="content-table-wrap"><table className="content-table"><thead><tr><th>CONTENT</th>{isMarketingWorkspace && <th>CAMPAIGN</th>}<th>CHANNEL</th>{isMarketingWorkspace && <th>METRIC WINDOW</th>}<th>{isMarketingWorkspace ? "VIEWS / PLAYS" : `${rangeLabel(days)} VIEWS`}</th>{!isMarketingWorkspace && <th>CURRENT VIEWS</th>}<th>LIKES</th><th>COMMENTS</th>{isMarketingWorkspace && <th>SHARES</th>}<th>PUBLISHED</th></tr></thead><tbody>
          {overviewPosts.slice(0, 6).map((item, index) => <tr key={`${item.id}-${item.campaign_name || index}`}>
            <td><a className="post-cell post-link" href={item.url} target="_blank" rel="noreferrer"><span className="post-thumb video-thumb">{item.thumbnail_url ? <img src={item.thumbnail_url} alt="" /> : <span>✦</span>}</span><span className="post-title">{item.title}</span></a></td>
            {isMarketingWorkspace && <td><span className="platform-pill">{item.campaign_name}</span></td>}<td><span className={`platform-pill platform-pill-${item.platform}`}>{item.platform_label || item.platform || "YouTube"}</span></td>{isMarketingWorkspace && <td className="table-muted">{item.metric_label}{item.metrics_as_of && item.metric_basis === "counter" ? ` · ${item.metrics_as_of}` : ""}</td>}<td className="table-number">{formatNumber(item.views)}</td>{!isMarketingWorkspace && <td className="table-number" title={item.counter_snapshot_date ? `Latest counter synced ${item.counter_snapshot_date}` : "Latest counter from the most recent sync"}>{formatNumber(item.lifetime_views)}</td>}<td className="table-number">{formatNumber(item.likes)}</td><td className="table-number">{formatNumber(item.comments)}</td>{isMarketingWorkspace && <td className="table-number">{formatNumber(item.shares)}</td>}<td className="table-muted">{readableDate(item.published_at)}</td>
          </tr>)}
        </tbody></table></div> : <EmptyPanel title={isMarketingWorkspace ? "No campaign posts selected yet" : "No videos synced yet"}>{isMarketingWorkspace ? "Create a campaign and select posts from creator workspaces shared with your marketing team." : "Your first YouTube sync will add recent uploads and their available analytics to this list."}</EmptyPanel>}
        {hasContentMetrics && <div className="mobile-content-list">{overviewPosts.slice(0, 5).map((item, index) => <a className="mobile-content-row" href={item.url} target="_blank" rel="noreferrer" key={`${item.id}-${item.campaign_name || index}`}><span className="post-thumb video-thumb">{item.thumbnail_url ? <img src={item.thumbnail_url} alt="" /> : "✦"}</span><div><strong>{item.title}</strong><span>{item.platform_label || item.platform} · {formatNumber(item.views)} views · {formatNumber(item.likes)} likes{item.campaign_name ? ` · ${item.campaign_name}` : ""}</span></div></a>)}</div>}
      </section>
      <div className="dashboard-bottom-note"><Sparkles size={15} /><span>{isMarketingWorkspace ? "Channel metrics remain separate. YouTube shows period reports; other channels show their latest counters." : "Engagement rate here means interactions divided by the latest subscriber count."}</span><span className="bottom-note-divider" /><span>YouTube Analytics data may arrive 48–72 hours after activity.</span></div>
    </div>
  );
}
