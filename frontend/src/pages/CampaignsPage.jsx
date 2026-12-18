import { ArrowRight, BriefcaseBusiness, Check, Plus, Trash2 } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { Navigate } from "react-router-dom";
import { api } from "../api";
import { useAuth } from "../auth/AuthContext";
import { EmptyPanel, formatNumber, LoadingState, MetricTile, PageHeader, rangeLabel, RangePicker } from "../components/AnalyticsComponents";
import { useAnalyticsRange } from "../hooks/useAnalyticsRange";

export default function CampaignsPage() {
  const { activeWorkspace } = useAuth();
  const [days, setDays] = useAnalyticsRange();
  const [data, setData] = useState(null);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [selectedPosts, setSelectedPosts] = useState([]);
  const [postPlatform, setPostPlatform] = useState("all");
  const [form, setForm] = useState({ name: "", brand: "", objective: "", starts_on: "", ends_on: "" });

  async function loadCampaigns() {
    setLoading(true);
    setError("");
    try {
      setData(await api.marketingCampaigns(days));
    } catch (loadError) {
      setError(loadError.message);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => { loadCampaigns(); }, [days, activeWorkspace?.id]);

  useEffect(() => {
    setSelectedPosts([]);
    setPostPlatform("all");
  }, [activeWorkspace?.id]);

  const availablePosts = data?.available_content || [];
  const availablePlatforms = useMemo(() => {
    const platforms = new Map();
    for (const post of data?.available_content || []) platforms.set(post.platform, post.platform_label);
    return [...platforms.entries()];
  }, [data]);
  const visiblePosts = postPlatform === "all"
    ? availablePosts
    : availablePosts.filter((post) => post.platform === postPlatform);

  const totals = useMemo(() => {
    const campaigns = data?.campaigns || [];
    const platformMetrics = campaigns.flatMap((campaign) => Object.values(campaign.metrics_by_platform || {}));
    const youtubeViews = platformMetrics.filter((item) => item.platform === "youtube").reduce((total, item) => total + (item.views || 0), 0);
    const platforms = new Set(platformMetrics.map((item) => item.platform)).size;
    return {
      active: campaigns.filter((campaign) => campaign.status === "active").length,
      posts: campaigns.reduce((total, campaign) => total + campaign.posts.length, 0),
      youtubeViews,
      platforms,
    };
  }, [data]);

  const platformSummaries = useMemo(() => {
    const summaries = {};
    for (const campaign of data?.campaigns || []) {
      for (const [platform, metrics] of Object.entries(campaign.metrics_by_platform || {})) {
        const summary = summaries[platform] ||= {
          ...metrics,
          post_count: 0,
          metrics_as_of: null,
          views: null,
          likes: null,
          comments: null,
          shares: null,
        };
        summary.post_count += metrics.post_count;
        for (const key of ["views", "likes", "comments", "shares"]) {
          if (metrics[key] !== null && metrics[key] !== undefined) summary[key] = (summary[key] || 0) + metrics[key];
        }
        if (metrics.metrics_as_of && (!summary.metrics_as_of || metrics.metrics_as_of > summary.metrics_as_of)) summary.metrics_as_of = metrics.metrics_as_of;
      }
    }
    return Object.values(summaries);
  }, [data]);

  if (activeWorkspace?.workspace_type !== "marketing") return <Navigate to="/dashboard" replace />;
  if (loading && !data) return <LoadingState label="Gathering campaign performance…" />;

  function updateForm(event) {
    setForm((current) => ({ ...current, [event.target.name]: event.target.value }));
  }

  function togglePost(postId) {
    setSelectedPosts((current) => current.includes(postId) ? current.filter((id) => id !== postId) : [...current, postId]);
  }

  function reportedMetrics(post) {
    const values = [
      post.views !== null && post.views !== undefined ? `${formatNumber(post.views)} views` : null,
      post.likes !== null && post.likes !== undefined ? `${formatNumber(post.likes)} likes` : null,
      post.comments !== null && post.comments !== undefined ? `${formatNumber(post.comments)} comments` : null,
      post.shares !== null && post.shares !== undefined ? `${formatNumber(post.shares)} shares` : null,
    ].filter(Boolean);
    return values.length ? values.join(" · ") : "Metrics not reported by this sync";
  }

  async function createCampaign(event) {
    event.preventDefault();
    setSaving(true);
    setError("");
    setNotice("");
    try {
      await api.createMarketingCampaign({
        ...form,
        starts_on: form.starts_on || null,
        ends_on: form.ends_on || null,
        content_item_ids: selectedPosts,
      });
      setForm({ name: "", brand: "", objective: "", starts_on: "", ends_on: "" });
      setSelectedPosts([]);
      setNotice("Campaign created. YouTube uses period metrics; other channels show their latest reported counters.");
      await loadCampaigns();
    } catch (saveError) {
      setError(saveError.message);
    } finally {
      setSaving(false);
    }
  }

  async function deleteCampaign(campaign) {
    if (!window.confirm(`Delete the campaign “${campaign.name}”? Its reporting group will be removed, but the creator posts stay in their own workspaces.`)) return;
    setError("");
    setNotice("");
    try {
      await api.deleteMarketingCampaign(campaign.id);
      setNotice("Campaign removed.");
      await loadCampaigns();
    } catch (deleteError) {
      setError(deleteError.message);
    }
  }

  const editable = Boolean(data?.editable);
  return (
    <div className="analytics-page campaign-page">
      <PageHeader kicker="MARKETING · CAMPAIGN TRACKING" title="Campaigns with creator content" description="Group approved creator posts by brand or campaign. Each channel keeps its own metric type and reporting window." actions={<RangePicker value={days} onChange={setDays} />} />
      {error && <div className="form-error" role="alert">{error}</div>}
      {notice && <div className="form-success" role="status"><Check size={15} />{notice}</div>}

      <section className="metric-grid" aria-label="Campaign summary">
        <MetricTile label="Active campaigns" value={formatNumber(totals.active)} helper="within their planned dates" icon={BriefcaseBusiness} tone="views" />
        <MetricTile label="Posts in campaigns" value={formatNumber(totals.posts)} helper="creator posts selected" icon={Plus} tone="followers" />
        <MetricTile label="YouTube period views" value={formatNumber(totals.youtubeViews)} helper={`YouTube only · last ${rangeLabel(days)}`} icon={BriefcaseBusiness} tone="engagement" />
        <MetricTile label="Platforms represented" value={formatNumber(totals.platforms)} helper="metrics stay separated by channel" icon={Check} tone="rate" />
      </section>

      {platformSummaries.length > 0 && <section className="panel campaign-platform-summary">
        <div className="panel-heading"><div><span className="eyebrow">CHANNEL-BY-CHANNEL</span><h2>Reported campaign metrics</h2><p>YouTube values use the selected period. Other platforms show their latest synced counters.</p></div></div>
        <div className="campaign-platform-summary-grid">{platformSummaries.map((summary) => <article className="campaign-platform-summary-card" key={summary.platform}>
          <div className="campaign-platform-summary-heading"><strong>{summary.platform_label}</strong><small>{summary.metric_basis === "period" ? summary.metric_label : `${summary.metric_label}${summary.metrics_as_of ? ` · synced ${summary.metrics_as_of}` : ""}`}</small></div>
          <div className="campaign-platform-summary-values">
            {summary.views !== null && <span><strong>{formatNumber(summary.views)}</strong> views</span>}
            {summary.likes !== null && <span><strong>{formatNumber(summary.likes)}</strong> likes</span>}
            {summary.comments !== null && <span><strong>{formatNumber(summary.comments)}</strong> comments</span>}
            {summary.shares !== null && <span><strong>{formatNumber(summary.shares)}</strong> shares</span>}
            <span><strong>{summary.post_count}</strong> campaign placements</span>
          </div>
        </article>)}</div>
      </section>}

      <div className="workspace-page-grid campaign-workspace-grid">
        <section className="settings-card panel">
          <div className="settings-card-heading"><div><h2>Create a campaign group</h2><p>Choose creator posts already shared with this marketing workspace. Their source channels remain creator-owned.</p></div></div>
          {!editable && <div className="workspace-readonly-note">A workspace owner or manager can create and delete campaign groups.</div>}
          <form className="settings-form" onSubmit={createCampaign}>
            <label className="field-label">Campaign name<input name="name" value={form.name} onChange={updateForm} required minLength={2} maxLength={160} placeholder="e.g. Spring product launch" disabled={!editable} /></label>
            <label className="field-label">Brand or client<input name="brand" value={form.brand} onChange={updateForm} maxLength={160} placeholder="e.g. Northstar Studio" disabled={!editable} /></label>
            <label className="field-label">Campaign objective<textarea name="objective" value={form.objective} onChange={updateForm} maxLength={1000} rows={3} placeholder="What should this creator collaboration achieve?" disabled={!editable} /></label>
            <div className="campaign-dates">
              <label className="field-label">Start date<input type="date" name="starts_on" value={form.starts_on} onChange={updateForm} disabled={!editable} /></label>
              <label className="field-label">End date<input type="date" name="ends_on" value={form.ends_on} onChange={updateForm} min={form.starts_on || undefined} disabled={!editable} /></label>
            </div>
            <div className="field-label">Select creator posts <span className="campaign-selection-count">{selectedPosts.length} selected across channels</span></div>
            {availablePosts.length ? <>
              <div className="campaign-channel-filters" role="group" aria-label="Filter shared posts by platform">
                <button type="button" className={postPlatform === "all" ? "active" : ""} onClick={() => setPostPlatform("all")}>All channels <span>{availablePosts.length}</span></button>
                {availablePlatforms.map(([key, label]) => <button type="button" className={postPlatform === key ? "active" : ""} key={key} onClick={() => setPostPlatform(key)}>{label} <span>{availablePosts.filter((post) => post.platform === key).length}</span></button>)}
              </div>
              <p className="campaign-channel-hint">Change the channel filter to find posts from each platform. Your selections stay checked as you switch.</p>
              <div className="campaign-post-picker">{visiblePosts.map((post) => <label className="campaign-post-option" key={post.id}>
              <input type="checkbox" checked={selectedPosts.includes(post.id)} onChange={() => togglePost(post.id)} disabled={!editable} />
              <span className="post-thumb video-thumb">{post.thumbnail_url ? <img src={post.thumbnail_url} alt="" /> : "✦"}</span>
              <span className="campaign-post-copy"><strong>{post.title}</strong><small>{post.creator_name} · {post.channel_name} · {post.metric_label}</small></span>
              <span className={`platform-pill platform-pill-${post.platform}`}>{post.platform_label}</span>
              <span className="campaign-post-views">{reportedMetrics(post)}</span>
              </label>)}</div>
            </> : <div className="workspace-readonly-note">No shared posts are available yet. Ask a creator to share their workspace and sync a channel first.</div>}
            <button className="primary-button" type="submit" disabled={!editable || saving}><Plus size={15} />{saving ? "Creating…" : "Create campaign"}</button>
          </form>
        </section>

        <section className="settings-card panel campaign-explainer-card">
          <div className="settings-card-heading"><div><h2>How campaign reporting works</h2><p>Campaigns give marketing teams a way to organize creator posts around a brand objective.</p></div></div>
          <div className="campaign-explainer-steps">
            <div><span>01</span><p>Creators share their workspace with your marketing workspace.</p></div>
            <div><span>02</span><p>Select the posts that belong to a campaign and add its dates and objective.</p></div>
            <div><span>03</span><p>Compare each platform’s reported metrics. YouTube uses the selected period; other channels show their latest counters.</p></div>
          </div>
          <div className="workspace-permission-note"><BriefcaseBusiness size={15} /><span>Views here are not unique reach or paid ad impressions. CreatorIQ only reports metrics returned by connected platform APIs.</span></div>
        </section>
      </div>

      <section className="panel content-panel campaign-list-panel">
        <div className="panel-heading"><div><span className="eyebrow">CAMPAIGN PERFORMANCE</span><h2>Your campaign groups</h2><p>Selected post metrics for the last {rangeLabel(days)}. Results update after creators sync their channels.</p></div><span className="tiny-sticker">{data?.campaigns?.length || 0} campaigns</span></div>
        {data?.campaigns?.length ? <div className="campaign-list">{data.campaigns.map((campaign) => <article className="campaign-card panel" key={campaign.id}>
          <div className="campaign-card-heading"><div><span className={`campaign-status campaign-status-${campaign.status}`}>{campaign.status}</span><h3>{campaign.name}</h3><p>{[campaign.brand, campaign.objective].filter(Boolean).join(" · ") || "No brand or objective added"}</p><small>{campaign.starts_on || "No start date"} → {campaign.ends_on || "No end date"}</small></div>{editable && <button className="icon-button danger-icon" type="button" onClick={() => deleteCampaign(campaign)} aria-label={`Delete ${campaign.name}`} title="Delete campaign"><Trash2 size={16} /></button>}</div>
          <div className="campaign-card-platforms">{Object.values(campaign.metrics_by_platform || {}).map((metrics) => <div className="campaign-card-platform" key={metrics.platform}>
            <div className="campaign-card-platform-heading"><strong>{metrics.platform_label}</strong><small>{metrics.metric_basis === "period" ? metrics.metric_label : `${metrics.metric_label}${metrics.metrics_as_of ? ` · synced ${metrics.metrics_as_of}` : ""}`}</small></div>
            <div className="campaign-platform-summary-values">
              {metrics.views !== null && <span><strong>{formatNumber(metrics.views)}</strong> views</span>}
              {metrics.likes !== null && <span><strong>{formatNumber(metrics.likes)}</strong> likes</span>}
              {metrics.comments !== null && <span><strong>{formatNumber(metrics.comments)}</strong> comments</span>}
              {metrics.shares !== null && <span><strong>{formatNumber(metrics.shares)}</strong> shares</span>}
              <span><strong>{metrics.post_count}</strong> posts</span>
            </div>
          </div>)}</div>
          {campaign.posts.length ? <div className="campaign-card-posts">{campaign.posts.slice(0, 6).map((post) => <a href={post.url} target="_blank" rel="noreferrer" key={post.id}><span className="post-thumb video-thumb">{post.thumbnail_url ? <img src={post.thumbnail_url} alt="" /> : "✦"}</span><span><strong>{post.title}</strong><small>{post.creator_name} · {post.platform_label} · {reportedMetrics(post)}</small></span><ArrowRight size={14} /></a>)}</div> : <EmptyPanel title="No shared posts in this campaign">This campaign’s selected channel is no longer shared, or it was created without posts. Add another campaign with available shared posts.</EmptyPanel>}
        </article>)}</div> : <EmptyPanel title="Your first campaign goes here">Create a campaign group and select approved creator posts to start comparing their synced performance.</EmptyPanel>}
      </section>
      <p className="tiny-disclaimer campaign-disclaimer">YouTube reports use the selected analytics window. Facebook, Instagram, and LinkedIn show the latest counters available from their connector. Campaign dates organize your work; metrics are not yet filtered to those dates.</p>
    </div>
  );
}
