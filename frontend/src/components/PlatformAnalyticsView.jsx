import { BarChart3, BriefcaseBusiness, Eye, FileText, Globe2, Heart, TrendingUp, Users } from "lucide-react";
import { Area, AreaChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Link } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";
import { EmptyPanel, formatDateTime, formatNumber, MetricTile, PageHeader, PlatformPicker, RangePicker, rangeLabel } from "./AnalyticsComponents";
import { PLATFORM_LABELS } from "../platforms";

function totalSnapshots(rows, key) {
  const values = rows.map((row) => row[key]).filter((value) => value !== null && value !== undefined && Number.isFinite(Number(value)));
  return values.length ? values.reduce((sum, value) => sum + Number(value), 0) : null;
}

function accountMetric(snapshots, key, supported = true) {
  if (!supported) return null;
  return totalSnapshots(snapshots, key);
}

function totalInteractions(rows) {
  const values = ["likes", "comments", "shares"]
    .map((key) => totalSnapshots(rows, key))
    .filter((value) => value !== null);
  return values.length ? values.reduce((sum, value) => sum + value, 0) : null;
}

function dateLabel(value) {
  if (!value) return "—";
  return new Date(`${value}T00:00:00Z`).toLocaleDateString(undefined, { month: "short", day: "numeric" });
}

function metricTable(platform, posts) {
  const availableColumns = platform === "instagram"
    ? [{ key: "views", label: "VIDEO VIEWS" }, { key: "likes", label: "LIKES" }, { key: "comments", label: "COMMENTS" }, { key: "shares", label: "SHARES" }, { key: "saves", label: "SAVES" }]
    : platform === "facebook"
      ? [{ key: "likes", label: "REACTIONS" }, { key: "comments", label: "COMMENTS" }, { key: "shares", label: "SHARES" }]
      : [];
  const columns = availableColumns.filter((column) => posts.some((item) => item[column.key] != null));
  const hasPublished = posts.some((item) => item.published_at);
  const hasSnapshot = posts.some((item) => item.snapshot_date);
  return <div className="platform-counter-table"><table><thead><tr><th>{platform === "instagram" ? "MEDIA" : platform === "facebook" ? "PAGE POST" : "LINKEDIN POST"}</th>{columns.map((column) => <th key={column.key}>{column.label}</th>)}{hasPublished && <th>PUBLISHED</th>}{hasSnapshot && <th>SYNCED</th>}</tr></thead><tbody>
    {posts.map((item) => <tr key={item.id}><td><a href={item.url} target="_blank" rel="noreferrer">{item.title || item.content_type || "Post"}</a><small className="platform-post-type">{item.content_type || "post"}</small></td>{columns.map((column) => <td key={column.key}>{item[column.key] == null ? "" : formatNumber(item[column.key])}</td>)}{hasPublished && <td>{item.published_at ? new Date(item.published_at).toLocaleDateString() : ""}</td>}{hasSnapshot && <td>{item.snapshot_date || ""}</td>}</tr>)}
  </tbody></table></div>;
}

function sumKnown(rows, key) {
  const values = rows.map((row) => row[key]).filter((value) => value !== null && value !== undefined && Number.isFinite(Number(value)));
  return values.length ? values.reduce((sum, value) => sum + Number(value), 0) : null;
}

function MarketingCampaignOverview({ platform, label, data, campaigns, campaignsLoading, campaignsError, onPlatformChange }) {
  const campaignRows = campaigns.map((campaign) => ({
    campaign,
    posts: (campaign.posts || []).filter((post) => post.platform === platform),
    metrics: campaign.metrics_by_platform?.[platform] || null,
  })).filter((row) => row.posts.length);
  const postMap = new Map();
  campaignRows.flatMap((row) => row.posts).forEach((post) => postMap.set(post.id, post));
  const uniquePosts = [...postMap.values()];
  const views = sumKnown(uniquePosts, "views");
  const interactionParts = ["likes", "comments", "shares"].map((key) => sumKnown(uniquePosts, key)).filter((value) => value !== null);
  const interactions = interactionParts.length ? interactionParts.reduce((total, value) => total + value, 0) : null;
  const sourceAccounts = (data?.connection?.accounts || []).filter((account) => account.platform === platform);
  const syncedPosts = data?.platform_post_counts?.[platform] ?? (data?.current_platform_content || []).filter((post) => post.platform === platform).length;
  const creatorCount = new Set(uniquePosts.map((post) => post.creator_workspace_id || post.creator_name || post.channel_name).filter(Boolean)).size;
  const metrics = [
    { label: "Campaigns with posts", value: formatNumber(campaignRows.length), helper: `${label} included in a campaign`, icon: BriefcaseBusiness, tone: "followers" },
    { label: "Creator posts selected", value: formatNumber(uniquePosts.length), helper: "unique posts across campaigns", icon: FileText, tone: "views" },
    { label: "Reported views", value: formatNumber(views), helper: "latest counters on selected posts", icon: Eye, tone: "rate" },
    { label: "Reported interactions", value: formatNumber(interactions), helper: "likes + comments + shares", icon: Heart, tone: "engagement" },
  ];

  return (
    <div className="analytics-page platform-analytics-page marketing-platform-overview">
      <PageHeader
        kicker={`${label.toUpperCase()} · MARKETING CAMPAIGNS`}
        title={`${label} campaign overview`}
        description={`Review ${label} creator posts selected for your campaigns. Meta counters are the latest values returned by the connected creator accounts.`}
        actions={<PlatformPicker value={platform} onChange={onPlatformChange} accounts={data?.connection?.accounts || []} />}
      />

      <div className={`creator-notice ${sourceAccounts.length ? "creator-notice-connected" : "creator-notice-connect"}`}>
        <span className="creator-notice-icon"><Users size={17} /></span>
        <div>
          <strong>{sourceAccounts.length ? `${sourceAccounts.length} creator ${label} channel${sourceAccounts.length === 1 ? "" : "s"} shared` : `No creator ${label} channels shared yet`}</strong>
          <p>{sourceAccounts.length
            ? `${sourceAccounts.map((account) => account.display_name).join(" · ")} · ${formatNumber(syncedPosts)} posts available; ${formatNumber(creatorCount)} creators represented in selected campaigns.`
            : "Invite a creator to share their workspace, then add approved posts to a campaign."}</p>
        </div>
        <Link className={sourceAccounts.length ? "secondary-button notice-action" : "primary-button notice-action"} to={sourceAccounts.length ? "/campaigns" : "/workspace"}>
          {sourceAccounts.length ? "Open campaigns" : "Invite a creator"}
        </Link>
      </div>

      <section className="metric-grid" aria-label={`${label} campaign summary`}>
        {metrics.map((metric) => <MetricTile key={metric.label} {...metric} />)}
      </section>

      <section className="panel content-panel platform-campaign-overview-panel">
        <div className="panel-heading"><div><span className="eyebrow">CAMPAIGN PLANNING</span><h2>{label} posts in your campaigns</h2><p>Campaign-level view of the creator content your team selected. A post can appear in more than one campaign.</p></div><span className="tiny-sticker">{campaignRows.length} campaigns</span></div>
        {campaignsLoading ? <div className="integration-loading"><span className="loader" />Loading campaign performance…</div> : campaignsError ? <div className="inline-feedback error-feedback" role="alert">{campaignsError}</div> : campaignRows.length ? <div className="platform-campaign-overview-list">{campaignRows.map(({ campaign, posts, metrics: platformMetrics }) => {
          const campaignCreators = new Set(posts.map((post) => post.creator_workspace_id || post.creator_name || post.channel_name).filter(Boolean)).size;
          const interactionSummary = [
            platformMetrics?.likes != null ? `${formatNumber(platformMetrics.likes)} likes` : null,
            platformMetrics?.comments != null ? `${formatNumber(platformMetrics.comments)} comments` : null,
            platformMetrics?.shares != null ? `${formatNumber(platformMetrics.shares)} shares` : null,
          ].filter(Boolean).join(" · ");
          return <article className="platform-campaign-overview-row" key={campaign.id}>
            <div className="platform-campaign-overview-copy">
              <div className="platform-campaign-overview-title"><strong>{campaign.name}</strong><span className={`campaign-status campaign-status-${campaign.status}`}>{campaign.status}</span></div>
              <p>{campaign.brand || campaign.objective || "Creator campaign"} · {posts.length} posts · {campaignCreators} creators</p>
            </div>
            <div className="platform-campaign-overview-results">
              <strong>{formatNumber(platformMetrics?.views)}</strong>
              <span>reported views</span>
              <small>{platformMetrics?.metric_label || "Latest reported counters"}{platformMetrics?.metrics_as_of ? ` · synced ${platformMetrics.metrics_as_of}` : ""}</small>
              {interactionSummary && <small>{interactionSummary}</small>}
            </div>
          </article>;
        })}</div> : <EmptyPanel title={campaigns.length ? `No ${label} posts selected yet` : "Start with your first campaign"}>
          {campaigns.length ? `Add approved ${label} posts to a campaign to see their performance summarized here.` : "Create a campaign, then choose posts from creator workspaces shared with your marketing team."}
        </EmptyPanel>}
      </section>
      <p className="dashboard-bottom-note"><Eye size={14} /><span>These are the latest counters on campaign posts, not a date-range total. Each creator platform keeps its own reporting basis.</span></p>
    </div>
  );
}

function LinkedInPermissionNote({ hasPosts, hasAnalytics }) {
  if (!hasPosts) return <div className="platform-access-note" role="note">LinkedIn is connected for profile sign-in. The current access does not expose your connections or posts. LinkedIn must approve <code>r_member_social</code> for post reading and <code>r_member_postAnalytics</code> for impressions, reach, reactions, comments, and reshares.</div>;
  if (!hasAnalytics) return <div className="platform-access-note" role="note">CreatorIQ can list your LinkedIn posts. LinkedIn post performance counters stay unavailable until the app is approved for <code>r_member_postAnalytics</code>.</div>;
  return <div className="platform-access-note" role="note">LinkedIn reports member post analytics when the API returns them. Personal connection counts are not part of this integration.</div>;
}

export default function PlatformAnalyticsView({ platform, section = "content", data, onPlatformChange, onRangeChange, days = 30, campaigns = [], campaignsLoading = false, campaignsError = "" }) {
  const label = PLATFORM_LABELS[platform] || platform;
  const { activeWorkspace } = useAuth();
  const isMarketingWorkspace = activeWorkspace?.workspace_type === "marketing";
  const accounts = (data?.connection?.accounts || []).filter((item) => item.platform === platform);
  if (isMarketingWorkspace && section === "overview") {
    return <MarketingCampaignOverview platform={platform} label={label} data={data} campaigns={campaigns} campaignsLoading={campaignsLoading} campaignsError={campaignsError} onPlatformChange={onPlatformChange} />;
  }
  const accountIds = new Set(accounts.map((item) => item.id));
  const snapshots = (data?.platform_snapshots || []).filter((item) => accountIds.has(item.account_id));
  const posts = (data?.current_platform_content || []).filter((item) => item.platform === platform);
  const history = (data?.platform_history || []).filter((item) => item.platform === platform && accountIds.has(item.account_id));
  const synced = accounts.some((item) => item.last_synced_at);
  const scopes = new Set(accounts.flatMap((item) => item.scopes || []));
  const linkedinPostsAvailable = platform === "linkedin" && scopes.has("r_member_social");
  const linkedinAnalyticsAvailable = platform === "linkedin" && scopes.has("r_member_postAnalytics");
  const currentFollowers = totalSnapshots(snapshots, "followers");
  const postCount = accounts.length && synced
    ? Number(data?.platform_post_counts?.[platform] ?? posts.length)
    : null;
  const postInteractions = totalInteractions(snapshots);
  const linkedInImpressions = accountMetric(snapshots, "impressions", linkedinAnalyticsAvailable);
  const facebookPageViews = accountMetric(snapshots, "views");
  // Use the full per-account sync totals. The content list is intentionally capped
  // for display, and Instagram labels reels as "reels" rather than "reel".
  const instagramVideoViews = accountMetric(snapshots, "views");
  const displayedInteractions = postInteractions ?? (synced && postCount === 0 ? 0 : null);
  const linkedInInteractions = linkedinAnalyticsAvailable
    ? postInteractions ?? (synced && postCount === 0 ? 0 : null)
    : null;

  const titleBySection = {
    content: { facebook: "Facebook Page content", instagram: "Instagram content", linkedin: "LinkedIn posts" },
    audience: { facebook: "Facebook Page audience", instagram: "Instagram audience", linkedin: "LinkedIn member audience" },
    growth: { facebook: "Facebook Page growth", instagram: "Instagram growth", linkedin: "LinkedIn growth" },
  };
  const descriptionBySection = {
    content: isMarketingWorkspace
      ? `Review individual posts from creator ${label} channels shared with your marketing workspace. Use campaigns to group selected posts for brand planning.`
      : `${label} post and media counters from the latest sync. Metrics stay in the provider's own measurement system.`,
    audience: isMarketingWorkspace
      ? `Audience information available from creator ${label} channels shared with your marketing workspace. A dash means the provider did not return that field or access is not available.`
      : `Audience information CreatorIQ can read for this ${label} account. A dash means the provider did not return that field or access is not available.`,
    growth: `Growth is based on CreatorIQ sync snapshots for ${label}. Sync again later to build a history; this is not backfilled from the platform's full lifetime history.`,
  };
  const marketingContentTitles = { facebook: "Facebook creator content", instagram: "Instagram creator content", linkedin: "LinkedIn creator content" };
  const title = isMarketingWorkspace && section === "content"
    ? marketingContentTitles[platform]
    : titleBySection[section]?.[platform] || `${label} data`;

  const followerValue = currentFollowers;
  let contentMetrics;
  if (platform === "instagram") {
    contentMetrics = [
      { label: "Followers", value: followerValue, helper: "latest professional profile count", icon: Users, tone: "followers" },
      { label: "Media synced", value: postCount, helper: "posts and reels imported", icon: FileText, tone: "views" },
      { label: "Video views", value: instagramVideoViews, helper: "video and reel views reported by Meta", icon: Eye, tone: "rate" },
      { label: "Post interactions", value: displayedInteractions, helper: "likes + comments + shares from the latest sync", icon: Heart, tone: "engagement" },
    ];
  } else if (platform === "facebook") {
    contentMetrics = [
      { label: "Page followers", value: followerValue, helper: "latest Page audience count", icon: Users, tone: "followers" },
      { label: "Page posts", value: postCount, helper: "recent Page posts imported", icon: FileText, tone: "views" },
      { label: "Media views", value: facebookPageViews, helper: snapshots.some((item) => item.views != null) ? "Page Insights · recent daily totals" : "Page Insights when Meta returns them", icon: Eye, tone: "rate" },
      { label: "Post interactions", value: displayedInteractions, helper: "reactions + comments + shares from the latest sync", icon: Heart, tone: "engagement" },
    ];
  } else {
    contentMetrics = [
      { label: "Profile connections", value: null, helper: "not exposed by current sign-in access", icon: Users, tone: "followers" },
      { label: "Posts synced", value: linkedinPostsAvailable ? postCount : null, helper: linkedinPostsAvailable ? "member posts returned by LinkedIn" : "requires approved post-reading access", icon: FileText, tone: "views" },
      { label: "Impressions", value: linkedInImpressions, helper: linkedinAnalyticsAvailable ? "member post analytics · latest sync" : "requires r_member_postAnalytics approval", icon: Eye, tone: "rate" },
      { label: "Reactions · comments · reshares", value: linkedInInteractions, helper: "member post analytics when approved", icon: Heart, tone: "engagement" },
    ];
  }

  if (isMarketingWorkspace) {
    contentMetrics = contentMetrics.map((metric) => ({
      ...metric,
      label: metric.label === "Followers" ? "Shared followers" : metric.label === "Page followers" ? "Shared Page followers" : metric.label,
      helper: metric.label.includes("followers") || metric.label === "Followers" ? "combined across shared creator channels" : metric.helper,
    }));
  }

  const audienceMetrics = platform === "facebook"
    ? [
      { label: "Page followers", value: followerValue, helper: "latest Page audience count", icon: Users, tone: "followers" },
      { label: "Page media views", value: facebookPageViews, helper: "available from Page Insights when eligible", icon: Eye, tone: "views" },
      { label: "Pages connected", value: accounts.length, helper: "in this creator workspace", icon: Globe2, tone: "rate" },
      { label: "Recent posts", value: postCount, helper: "from the latest sync", icon: FileText, tone: "engagement" },
    ]
    : platform === "instagram"
      ? [
        { label: "Followers", value: followerValue, helper: "latest professional profile count", icon: Users, tone: "followers" },
        { label: "Video viewers", value: instagramVideoViews, helper: "views on synced videos and reels", icon: Eye, tone: "views" },
        { label: "Media published", value: postCount, helper: "posts and reels imported", icon: FileText, tone: "rate" },
        { label: "Average interactions / media", value: postCount > 0 && postInteractions != null ? Math.round(postInteractions / postCount) : synced && postCount === 0 ? 0 : null, helper: "likes + comments + shares", icon: Heart, tone: "engagement" },
      ]
      : [
        { label: "Connections", value: null, helper: "not returned by LinkedIn sign-in access", icon: Users, tone: "followers" },
        { label: "Member followers", value: null, helper: "requires a separate approved follower analytics permission", icon: Globe2, tone: "views" },
        { label: "Posts available", value: linkedinPostsAvailable ? postCount : null, helper: linkedinPostsAvailable ? "member posts" : "requires approved post-reading access", icon: FileText, tone: "rate" },
        { label: "Post analytics", value: linkedinAnalyticsAvailable ? "Ready" : "—", helper: linkedinAnalyticsAvailable ? "LinkedIn analytics scope granted" : "restricted LinkedIn permission", icon: BarChart3, tone: "engagement" },
      ];
  const visibleMetrics = (section === "audience" ? audienceMetrics : contentMetrics)
    .filter((metric) => metric.value !== null && metric.value !== undefined && metric.value !== "—");

  const sortedHistory = [...history].sort((a, b) => a.date.localeCompare(b.date));
  const historyByDate = new Map();
  for (const row of sortedHistory) {
    const point = historyByDate.get(row.date) || { date: row.date, label: dateLabel(row.date), followers: null, views: null, impressions: null, interactions: null };
    for (const key of ["followers", "views", "impressions"]) {
      if (row[key] != null) point[key] = (point[key] || 0) + Number(row[key]);
    }
    const actions = [row.likes, row.comments, row.shares].filter((value) => value != null).map(Number);
    if (actions.length) point.interactions = (point.interactions || 0) + actions.reduce((sum, value) => sum + value, 0);
    historyByDate.set(row.date, point);
  }
  const growthPoints = [...historyByDate.values()];
  const growthKey = platform === "linkedin" ? "impressions" : "views";
  const growthValues = growthPoints.map((point) => point[growthKey]).filter((value) => value != null);
  const firstGrowthValue = growthValues[0];
  const latestGrowthValue = growthValues[growthValues.length - 1];
  const change = firstGrowthValue != null && latestGrowthValue != null ? latestGrowthValue - firstGrowthValue : null;
  const audienceValues = growthPoints.map((point) => point.followers).filter((value) => value != null);
  const followerChange = audienceValues.length > 1 ? audienceValues[audienceValues.length - 1] - audienceValues[0] : null;

  return (
    <div className="analytics-page platform-analytics-page">
      <PageHeader
        kicker={`${label.toUpperCase()} · ${isMarketingWorkspace && section === "content" ? "SHARED CREATOR POSTS" : section === "growth" ? "SYNC HISTORY" : section === "audience" ? "AUDIENCE SIGNALS" : "SEPARATE CHANNEL VIEW"}`}
        title={title}
        description={descriptionBySection[section] || descriptionBySection.content}
        actions={<div className="platform-range-actions"><PlatformPicker value={platform} onChange={onPlatformChange} accounts={data?.connection?.accounts || []} />{section === "growth" && <RangePicker value={days} onChange={onRangeChange} />}</div>}
      />

      {isMarketingWorkspace ? accounts.length ? (
        <div className="creator-notice creator-notice-connected platform-account-notice">
          <span className="creator-notice-icon"><Users size={17} /></span>
          <div>
            <strong>{accounts.length === 1 ? `One creator ${label} channel is shared` : `${accounts.length} creator ${label} channels are shared`}</strong>
            <p>{accounts.map((item) => `${item.display_name}${item.handle ? ` (${item.handle})` : ""}`).join(" · ")} · {synced ? `Last synced ${formatDateTime(accounts.map((item) => item.last_synced_at).filter(Boolean).sort().at(-1))}.` : "Waiting for the creator to sync this channel."}</p>
          </div>
          <Link className="secondary-button notice-action" to="/campaigns">Campaign planner</Link>
        </div>
      ) : (
        <div className="creator-notice creator-notice-connect">
          <span className="creator-notice-icon"><Users size={17} /></span>
          <div><strong>No {label} creator channels are shared yet</strong><p>Invite a creator from Team & access or ask them to share their workspace with your marketing team.</p></div>
          <Link className="primary-button notice-action" to="/workspace">Invite a creator</Link>
        </div>
      ) : accounts.length ? (
        <div className="creator-notice creator-notice-connected platform-account-notice">
          <span className="creator-notice-icon"><Users size={17} /></span>
          <div>
            <strong>{accounts.length === 1 ? `${accounts[0].display_name} is connected` : `${accounts.length} ${label} accounts are connected`}</strong>
            <p>{accounts.map((item) => `${item.display_name}${item.handle ? ` (${item.handle})` : ""}`).join(" · ")} · {synced ? `Last synced ${formatDateTime(accounts.map((item) => item.last_synced_at).filter(Boolean).sort().at(-1))}.` : "Connected; sync once to fetch available data."}</p>
          </div>
          <Link className="secondary-button notice-action" to="/settings#connections">Manage / sync</Link>
        </div>
      ) : (
        <div className="creator-notice creator-notice-connect">
          <span className="creator-notice-icon"><Users size={17} /></span>
          <div><strong>{label} isn’t connected in this workspace</strong><p>Connect this channel to import the information its API makes available.</p></div>
          <Link className="primary-button notice-action" to="/settings#connections">Connect {label}</Link>
        </div>
      )}

      {platform === "linkedin" && <LinkedInPermissionNote hasPosts={linkedinPostsAvailable} hasAnalytics={linkedinAnalyticsAvailable} />}

      {visibleMetrics.length > 0 && <section className="metric-grid" aria-label={`${label} ${section} metrics`}>
        {visibleMetrics.map((metric) => <MetricTile key={metric.label} {...metric} value={typeof metric.value === "number" ? formatNumber(metric.value) : metric.value} />)}
      </section>}

      {section === "content" && <>
        <section className="panel content-panel platform-data-panel">
          <div className="panel-heading"><div><span className="eyebrow">{isMarketingWorkspace ? "SHARED CREATOR POSTS" : `LATEST ${label.toUpperCase()} DATA`}</span><h2>{platform === "instagram" ? "Posts, reels & media counters" : platform === "facebook" ? "Page posts & reactions" : "Member posts"}</h2><p>Metrics shown are the latest values returned by the provider.</p></div><span className="tiny-sticker">{postCount == null ? "Not synced" : `${formatNumber(postCount, false)} posts`}</span></div>
          {posts.length ? metricTable(platform, posts) : <EmptyPanel title={isMarketingWorkspace && !accounts.length ? `No shared ${label} posts yet` : accounts.length && !synced ? "Run the first sync to fetch platform data" : synced ? `No ${label} posts were returned` : `Connect ${label} to begin`}>
            {platform === "linkedin" && !linkedinPostsAvailable
              ? "The connected LinkedIn access is for profile sign-in only. Post reading needs LinkedIn’s approved r_member_social permission."
              : isMarketingWorkspace && !accounts.length
                ? "Invite a creator to share their workspace. Once they share a channel, its approved posts will appear here."
              : accounts.length && synced
                ? "The connection is active. A zero-post account will show 0 after sync; the post list fills in when the provider has accessible posts."
                : `Open Settings → Connected channels and sync ${label}. CreatorIQ will show the fields the provider returns for this account.`}
          </EmptyPanel>}
        </section>
        {platform === "instagram" && <div className="platform-access-note" role="note">Instagram video views, likes, comments, shares, and saves are imported when Meta returns those media fields. Age/gender, top countries, active time, and unique reach need separate Insights access; the current connection does not invent those values.</div>}
        {platform === "facebook" && <div className="platform-access-note" role="note">Facebook post reactions, comments, shares, and Page followers come from the Page connection. Page media views and post impressions depend on Meta Page Insights access and may be withheld for small Pages.</div>}
      </>}

      {section === "audience" && <section className="dashboard-grid dashboard-grid-main analytics-dashboard-grid audience-grid platform-audience-grid">
        <article className="panel audience-panel platform-audience-panel"><div className="panel-heading"><div><span className="eyebrow">AUDIENCE SIZE</span><h2>{platform === "facebook" ? "People following your Page" : platform === "instagram" ? "People following your profile" : "LinkedIn audience access"}</h2><p>{platform === "linkedin" ? "LinkedIn sign-in does not return a member’s connections or followers." : "Latest follower counter from the connected account, when the provider returns it."}</p></div><span className="metric-icon metric-icon-followers"><Users size={16} /></span></div>
          {platform === "linkedin" ? <EmptyPanel title="Profile sign-in is connected">Connections, member followers, and follower demographics require separate LinkedIn API access. CreatorIQ does not scrape the LinkedIn website.</EmptyPanel> : snapshots.length ? <div className="platform-audience-list">{snapshots.map((item) => <div className="platform-audience-row" key={item.account_id}>
            <div className="platform-audience-copy"><strong>{item.display_name}</strong><small>Synced {item.snapshot_date || "date unavailable"}</small></div>
            <div className="platform-audience-count"><strong>{formatNumber(item.followers)}</strong><span>followers</span></div>
          </div>)}</div> : <EmptyPanel title="Sync to fetch the audience count">The provider has not returned a follower snapshot yet.</EmptyPanel>}
        </article>
      </section>}

      {section === "growth" && <section className="dashboard-grid dashboard-grid-main analytics-dashboard-grid growth-chart-grid">
        <article className="panel trend-panel"><div className="panel-heading"><div><span className="eyebrow">GROWTH FROM SYNC SNAPSHOTS</span><h2>{platform === "linkedin" ? "Impressions over time" : platform === "facebook" ? "Page views over time" : "Video views over time"}</h2><p>Selected window: last {rangeLabel(days)}. Only dates CreatorIQ actually synced are plotted.</p></div><span className="tiny-sticker"><TrendingUp size={13} /> {growthPoints.length} sync dates</span></div>
          {growthPoints.length > 1 && growthPoints.some((point) => point[growthKey] != null) ? <div className="trend-chart growth-chart" role="img" aria-label={`${label} ${growthKey} over time`}><ResponsiveContainer width="100%" height="100%"><AreaChart data={growthPoints} margin={{ top: 10, right: 8, left: -18, bottom: 0 }}><defs><linearGradient id={`platformGrowth-${platform}`} x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stopColor="#6558d3" stopOpacity={0.2} /><stop offset="100%" stopColor="#6558d3" stopOpacity={0} /></linearGradient></defs><CartesianGrid stroke="#edf0f3" vertical={false} /><XAxis dataKey="label" axisLine={false} tickLine={false} tick={{ fill: "#9399a7", fontSize: 10 }} minTickGap={24} /><YAxis axisLine={false} tickLine={false} tick={{ fill: "#9399a7", fontSize: 10 }} tickFormatter={formatNumber} /><Tooltip formatter={(value) => [formatNumber(value), platform === "linkedin" ? "Impressions" : "Views"]} /><Area type="monotone" dataKey={growthKey} stroke="#6558d3" strokeWidth={2.5} fill={`url(#platformGrowth-${platform})`} connectNulls /></AreaChart></ResponsiveContainer></div> : <EmptyPanel title={growthPoints.length ? "Sync again later to start a growth line" : "Your first sync starts the history"}>CreatorIQ records a snapshot whenever you sync. The platform API does not backfill this local history, so it takes at least two sync dates to compare growth.</EmptyPanel>}
        </article>
        <article className="panel forecast-panel"><div className="panel-heading"><div><span className="eyebrow">REAL CHANGE</span><h2>Since the first snapshot</h2><p>Observed change within the selected sync history.</p></div><span className="forecast-spark">✦</span></div>
          <div className="forecast-audience"><span><Eye size={15} /> {platform === "linkedin" ? "Impressions" : "Views"}</span><strong>{change == null ? "—" : `${change > 0 ? "+" : ""}${formatNumber(change)}`}</strong></div>
          <div className="forecast-audience"><span><Users size={15} /> Followers</span><strong>{followerChange == null ? "—" : `${followerChange > 0 ? "+" : ""}${formatNumber(followerChange)}`}</strong></div>
          <p className="tiny-disclaimer">This shows the difference between stored snapshots. CreatorIQ doesn’t label it a forecast, and a missing metric stays blank.</p>
        </article>
      </section>}
    </div>
  );
}
