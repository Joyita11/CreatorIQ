import { useMemo, useState } from "react";
import { ArrowRight, BarChart3, Hash, Search, TrendingUp } from "lucide-react";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Link } from "react-router-dom";
import { ConnectionNotice, EmptyPanel, formatNumber, LoadingState, MetricTile, PageHeader, RangePicker } from "../components/AnalyticsComponents";
import { useAnalytics } from "../hooks/useAnalytics";
import { useAnalyticsRange } from "../hooks/useAnalyticsRange";
import { useAuth } from "../auth/AuthContext";

export default function HashtagAnalysisPage() {
  const { activeWorkspace } = useAuth();
  const [days, setDays] = useAnalyticsRange();
  const { data, loading, error, refresh } = useAnalytics(days);
  const [query, setQuery] = useState("");

  const hashtags = useMemo(() => {
    const search = query.trim().toLowerCase();
    return (data?.hashtags || []).filter((item) => !search || item.tag.toLowerCase().includes(search));
  }, [data, query]);
  const measurable = hashtags.filter((item) => item.average_views !== null && item.average_views !== undefined);
  const chartData = measurable.slice(0, 8).map((item) => ({ tag: item.tag, views: item.average_views }));
  const topTag = measurable[0];
  const totalPosts = hashtags.reduce((sum, item) => sum + item.posts, 0);
  const metricColumns = [
    { key: "average_views", label: "AVERAGE VIEWS", available: (item) => item.average_views != null, value: (item) => item.average_views == null ? "" : formatNumber(item.average_views) },
    { key: "views", label: "OBSERVED VIEWS", available: (item) => item.metric_posts > 0, value: (item) => item.metric_posts > 0 ? formatNumber(item.views) : "" },
    { key: "engagements", label: "ENGAGEMENTS", available: (item) => item.engagements != null, value: (item) => item.engagements == null ? "" : formatNumber(item.engagements) },
    { key: "rate", label: "ENGAGEMENT RATE", available: (item) => item.views > 0 && item.engagements != null, value: (item) => item.views > 0 && item.engagements != null ? `${((item.engagements / item.views) * 100).toFixed(2)}%` : "" },
  ].filter((column) => hashtags.some(column.available));

  if (loading && !data) return <LoadingState label="Reading hashtag performance…" />;
  if (error) return <div className="page-error" role="alert"><strong>Hashtag analysis couldn’t load.</strong><span>{error}</span><button className="secondary-button" onClick={refresh}>Try again</button></div>;

  return (
    <div className="analytics-page hashtag-analysis-page">
      <PageHeader
        kicker="CONTENT DISCOVERY · HASHTAGS"
        title="Hashtag analysis"
        description="Compare the observed performance of hashtags across synced creator posts."
        actions={<RangePicker value={days} onChange={setDays} />}
      />
      <ConnectionNotice data={data} refresh={refresh} />
      <section className="metric-grid" aria-label="Hashtag analysis KPIs">
        <MetricTile label="Hashtags found" value={formatNumber((data?.hashtags || []).length)} helper="top matches from synced posts" icon={Hash} tone="views" />
        <MetricTile label="Tag appearances" value={formatNumber(totalPosts)} helper="one post may include several tags" icon={BarChart3} tone="followers" />
        {topTag && <MetricTile label="Top observed tag" value={topTag.tag} helper={`${formatNumber(topTag.average_views)} average views`} icon={TrendingUp} tone="engagement" />}
        <MetricTile label="Reporting window" value={`${days} days`} helper="selected analytics range" icon={BarChart3} tone="rate" />
      </section>

      <section className="dashboard-grid dashboard-grid-main hashtag-analysis-grid">
        <article className="panel hashtag-chart-panel">
          <div className="panel-heading"><div><span className="eyebrow">OBSERVED AVERAGE VIEWS</span><h2>Tags drawing attention</h2><p>Average views per post with available view metrics.</p></div></div>
          {chartData.length ? <div className="hashtag-chart"><ResponsiveContainer width="100%" height="100%"><BarChart data={chartData} margin={{ top: 8, right: 10, left: 0, bottom: 4 }}>
            <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#eceef2" />
            <XAxis dataKey="tag" tickLine={false} axisLine={false} tick={{ fill: "#858b99", fontSize: 10 }} />
            <YAxis tickLine={false} axisLine={false} tick={{ fill: "#858b99", fontSize: 10 }} tickFormatter={(value) => new Intl.NumberFormat("en", { notation: "compact" }).format(value)} />
            <Tooltip formatter={(value) => [`${formatNumber(value)} average views`, "Observed"]} />
            <Bar dataKey="views" fill="#6558d3" radius={[5, 5, 0, 0]} maxBarSize={42} />
          </BarChart></ResponsiveContainer></div> : <EmptyPanel title="No hashtag metrics yet">Sync tagged content with available view metrics to build this comparison.</EmptyPanel>}
        </article>

        <article className="panel hashtag-insight-panel">
          <span className="eyebrow">HOW TO USE THIS</span>
          <h2>Compare before you reuse</h2>
          <p>Look for tags that appear across several posts, then compare their average views and engagement. A tag’s presence is an association, not proof that it caused a post to perform better.</p>
          <Link className="secondary-button" to="/analytics">Open content analytics <ArrowRight size={14} /></Link>
        </article>
      </section>

      <section className="panel content-panel hashtag-table-panel">
        <div className="panel-heading hashtag-table-heading"><div><span className="eyebrow">TAG PERFORMANCE</span><h2>Hashtags in synced content</h2><p>{activeWorkspace?.workspace_type === "creator" ? "Tags found in your connected content." : "Tags found in creator content shared with this workspace."}</p></div>
          <label className="hashtag-search"><Search size={15} /><input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Search hashtags" aria-label="Search hashtags" /></label>
        </div>
        {hashtags.length ? <div className="m3-table-wrap"><table className="hashtag-table"><thead><tr><th>HASHTAG</th><th>POSTS</th>{metricColumns.map((column) => <th key={column.key}>{column.label}</th>)}</tr></thead><tbody>
          {hashtags.map((item) => <tr key={item.tag}><td><strong className="hashtag-name">{item.tag}</strong></td><td>{item.posts}</td>{metricColumns.map((column) => <td key={column.key}>{column.value(item)}</td>)}</tr>)}
        </tbody></table></div> : <EmptyPanel title={query ? "No matching hashtags" : "No hashtags found yet"}>{query ? "Try a shorter or different search." : "Hashtags are extracted from post titles and descriptions after your channels sync."}</EmptyPanel>}
      </section>
      <p className="tiny-disclaimer">Hashtag metrics reflect the data returned by connected platforms and available syncs. They do not establish that a hashtag caused a change in reach or engagement.</p>
    </div>
  );
}
