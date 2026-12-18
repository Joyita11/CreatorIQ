import { ArrowDownRight, ArrowUpRight, Compass, Flame, LineChart as LineChartIcon, Sparkles, Users } from "lucide-react";
import { Area, AreaChart, CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { ConnectionNotice, EmptyPanel, formatNumber, LoadingState, PageHeader, PlatformPicker, rangeLabel, RangePicker } from "../components/AnalyticsComponents";
import { useAnalyticsRange } from "../hooks/useAnalyticsRange";
import { useAnalyticsPlatform } from "../hooks/useAnalyticsPlatform";
import { useAnalytics } from "../hooks/useAnalytics";
import { useAuth } from "../auth/AuthContext";
import PlatformAnalyticsView from "../components/PlatformAnalyticsView";

function changePercent(current, previous) {
  if (!previous) return null;
  return ((current - previous) / previous) * 100;
}

function signalLabel(change) {
  if (change == null) return "building a baseline";
  if (change > 5) return "picking up";
  if (change < -5) return "cooling off";
  return "holding steady";
}

function SignalCard({ title, value, detail, icon: Icon }) {
  const change = value == null ? null : Number(value);
  const DirectionIcon = change != null && change < 0 ? ArrowDownRight : ArrowUpRight;
  if (change == null) return null;
  return <article className="signal-card"><span className="signal-icon"><Icon size={16} /></span><span className="signal-title">{title}</span><strong>{`${change > 0 ? "+" : ""}${change.toFixed(1)}%`}</strong><small>{signalLabel(change)} · {detail}</small><DirectionIcon className={change < 0 ? "signal-down" : "signal-up"} size={16} /></article>;
}

export default function GrowthPage() {
  const { activeWorkspace } = useAuth();
  const isCreator = activeWorkspace?.workspace_type === "creator";
  const isMarketing = activeWorkspace?.workspace_type === "marketing";
  const [days, setDays] = useAnalyticsRange();
  const { data, error, loading, refresh } = useAnalytics(days);
  const [platform, setPlatform] = useAnalyticsPlatform();
  if (loading) return <LoadingState label="Tracing your channel’s growth…" />;
  if (error) return <div className="page-error" role="alert"><strong>Growth analytics didn’t load.</strong><span>{error}</span><button className="secondary-button" onClick={refresh}>Try again</button></div>;

  if (platform !== "all" && platform !== "youtube") return <PlatformAnalyticsView platform={platform} section="growth" data={data} onPlatformChange={setPlatform} days={days} onRangeChange={setDays} />;

  const points = data.trend || [];
  const recent = points.slice(-7);
  const previous = points.slice(-14, -7);
  const sum = (rows, key) => rows.reduce((total, point) => total + (Number(point[key]) || 0), 0);
  const makeChange = (key) => changePercent(sum(recent, key), sum(previous, key));
  const priorNet = sum(previous, "subscribers_gained") - sum(previous, "subscribers_lost");
  const recentNet = sum(recent, "subscribers_gained") - sum(recent, "subscribers_lost");
  const netSubscriberChange = priorNet === 0 ? null : ((recentNet - priorNet) / Math.abs(priorNet)) * 100;
  const forecast = data.forecast || {};
  const signalItems = [
    { title: "Views", value: makeChange("views"), detail: "last 7 vs previous 7 days", icon: LineChartIcon },
    { title: "Engagements", value: makeChange("engagements"), detail: "likes, comments, shares", icon: Sparkles },
    { title: "Watch time", value: makeChange("watch_minutes"), detail: "estimated minutes watched", icon: Flame },
    { title: "Net subscribers", value: netSubscriberChange, detail: "gained minus lost", icon: Users },
  ].filter((item) => item.value != null);
  const topicTags = (data.hashtags || []).filter((tag) => tag.average_views != null && tag.posts > 0);

  return (
    <div className="analytics-page">
      <PageHeader kicker={isCreator ? "GROWTH & TRENDS · SMALL SIGNALS, BIG IDEAS" : isMarketing ? "MARKETING · SHARED CREATOR MOMENTUM" : "AGENCY · PORTFOLIO GROWTH"} title={isCreator ? "See your channel’s next chapter" : isMarketing ? "Spot momentum across campaign creators" : "Track growth across your creator portfolio"} description={isCreator ? "YouTube growth trends are shown here. Choose a platform to inspect the data its connector provides." : isMarketing ? "YouTube growth trends are shown here. Choose a platform to inspect the data shared by creators." : "YouTube growth trends are shown here. Choose a platform to inspect the data available across your portfolio."} actions={<div className="platform-range-actions"><PlatformPicker value={platform} onChange={setPlatform} accounts={data.connection?.accounts || []} /><RangePicker value={days} onChange={setDays} /></div>} />
      <ConnectionNotice data={data} refresh={refresh} />

      {signalItems.length > 0 && <section className="signal-grid" aria-label="Recent growth signals">{signalItems.map((item) => <SignalCard key={item.title} {...item} />)}</section>}

      <section className="dashboard-grid dashboard-grid-main analytics-dashboard-grid growth-chart-grid">
        <article className="panel trend-panel"><div className="panel-heading"><div><span className="eyebrow">YOUR CONTENT’S TRAJECTORY</span><h2>Growth over time</h2><p>Daily views and subscriber gains, as reported by YouTube.</p></div><span className="tiny-sticker"><Compass size={13} /> {rangeLabel(days)}</span></div>
          {points.length ? <div className="trend-chart growth-chart" role="img" aria-label="Line chart of daily channel views and subscriber gains"><ResponsiveContainer width="100%" height="100%"><AreaChart data={points} margin={{ top: 10, right: 5, left: -18, bottom: 0 }}><defs><linearGradient id="growthFill" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stopColor="#e7a748" stopOpacity={0.22} /><stop offset="100%" stopColor="#e7a748" stopOpacity={0} /></linearGradient></defs><CartesianGrid stroke="#edf0f3" vertical={false} /><XAxis dataKey="label" axisLine={false} tickLine={false} tick={{ fill: "#9399a7", fontSize: 10 }} minTickGap={25} /><YAxis yAxisId="views" axisLine={false} tickLine={false} tick={{ fill: "#9399a7", fontSize: 10 }} tickFormatter={formatNumber} /><YAxis yAxisId="subs" orientation="right" axisLine={false} tickLine={false} tick={{ fill: "#9399a7", fontSize: 9 }} width={30} /><Tooltip formatter={(value, name) => [formatNumber(value), name === "views" ? "Views" : "Subscribers gained"]} /><Area yAxisId="views" type="monotone" dataKey="views" stroke="#e5a340" strokeWidth={2.5} fill="url(#growthFill)" /><Line yAxisId="subs" type="monotone" dataKey="subscribers_gained" stroke="#6558d3" strokeWidth={2} dot={false} connectNulls /></AreaChart></ResponsiveContainer></div> : <EmptyPanel title="A growth line starts with a first sync">Connect YouTube, then sync daily analytics. We need at least a few days of history to show meaningful momentum.</EmptyPanel>}
        </article>

        <article className="panel forecast-panel"><div className="panel-heading"><div><span className="eyebrow">A GENTLE GUESS</span><h2>Next 7 days</h2><p>Directional estimate based on your recent daily trend.</p></div><span className="forecast-spark">✦</span></div>
          {forecast.available ? <><div className="forecast-number">{formatNumber(forecast.views_next_7_days)}<small>estimated views</small></div><div className="forecast-audience"><span><Users size={15} /> Audience size in 7 days</span><strong>{formatNumber(forecast.audience_size_in_7_days)}</strong></div><div className="forecast-audience"><span>Expected net audience change</span><strong>{forecast.audience_change_next_7_days > 0 ? "+" : ""}{formatNumber(forecast.audience_change_next_7_days)}</strong></div><div className="forecast-audience"><span>Estimated likes · comments · shares</span><strong>{formatNumber(forecast.likes_next_7_days)} · {formatNumber(forecast.comments_next_7_days)} · {formatNumber(forecast.shares_next_7_days)}</strong></div><p className="tiny-disclaimer">This is a straight-line trend estimate, not a guarantee. It doesn’t model seasonality, paid campaigns, or platform changes.</p></> : <EmptyPanel title="Forecasting needs a little history">{forecast.reason || "Sync at least seven days of daily YouTube Analytics data."}</EmptyPanel>}
        </article>
      </section>

      <section className="panel content-panel analytics-content-panel trend-signals-panel"><div className="panel-heading"><div><span className="eyebrow">TOPIC SIGNALS</span><h2>Hashtags appearing in your content</h2><p>Observed performance by tag in the synced date range.</p></div></div>
        {topicTags.length ? <div className="trend-tags">{topicTags.map((tag, index) => <article className="trend-tag-card" key={tag.tag}><span className="trend-tag-rank">{String(index + 1).padStart(2, "0")}</span><strong>{tag.tag}</strong><span>{formatNumber(tag.average_views)} avg views</span><small>{tag.posts} posts{tag.engagements != null ? ` · ${formatNumber(tag.engagements)} interactions` : ""}</small></article>)}</div> : <EmptyPanel title="Topic signals will appear after sync">We look for hashtags in video titles and descriptions, then compare them with the observed views and interactions.</EmptyPanel>}
        <p className="tiny-disclaimer">This first trend model uses your channel’s own data: view change, interactions, watch time, subscriber gains, and video hashtags. It does not read election calendars or external news trends.</p>
      </section>
    </div>
  );
}
