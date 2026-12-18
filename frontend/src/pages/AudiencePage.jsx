import { Clock3, Globe2, MonitorPlay, Timer, Users } from "lucide-react";
import { useEffect } from "react";
import { ConnectionNotice, formatNumber, LoadingState, MetricTile, PageHeader, PercentBar, PlatformPicker, rangeLabel, RangePicker } from "../components/AnalyticsComponents";
import { useAnalyticsRange } from "../hooks/useAnalyticsRange";
import { useAnalyticsPlatform } from "../hooks/useAnalyticsPlatform";
import { useAnalytics } from "../hooks/useAnalytics";
import { useAuth } from "../auth/AuthContext";
import PlatformAnalyticsView from "../components/PlatformAnalyticsView";
import { PLATFORM_OPTIONS } from "../platforms";

function countryName(code) {
  if (!code || code === "ZZ") return "Unknown location";
  try { return new Intl.DisplayNames(["en"], { type: "region" }).of(code) || code; }
  catch { return code; }
}

function demographicName(segment) {
  const [age = "", gender = ""] = segment.split(" / ");
  const ageLabel = age.replace(/^age/, "").replace(/-$/, "+").replace("-", "–");
  const genderLabel = ({ female: "Women", male: "Men", user_specified: "Self-described" })[gender] || gender;
  return [ageLabel, genderLabel].filter(Boolean).join(" · ");
}

function durationLabel(seconds) {
  const whole = Math.round(seconds);
  return `${Math.floor(whole / 60)}:${String(whole % 60).padStart(2, "0")}`;
}

export default function AudiencePage() {
  const { activeWorkspace } = useAuth();
  const isCreator = activeWorkspace?.workspace_type === "creator";
  const isAgency = activeWorkspace?.workspace_type === "agency";
  const [days, setDays] = useAnalyticsRange();
  const { data, error, loading, refresh } = useAnalytics(days);
  const [platform, setPlatform] = useAnalyticsPlatform();
  const audiencePlatforms = PLATFORM_OPTIONS.filter(({ key }) => key !== "linkedin");
  useEffect(() => { if (platform === "linkedin") setPlatform("youtube"); }, [platform, setPlatform]);
  if (loading) return <LoadingState label="Getting to know your audience…" />;
  if (error) return <div className="page-error" role="alert"><strong>Audience insights didn’t load.</strong><span>{error}</span><button className="secondary-button" onClick={refresh}>Try again</button></div>;

  if (platform !== "all" && platform !== "youtube") return <PlatformAnalyticsView platform={platform} section="audience" data={data} onPlatformChange={setPlatform} />;

  const audience = data.audience || { countries: [], demographics: [] };
  const summary = data.summary || {};
  const countries = (audience.countries || []).filter((row) => row.share_pct != null);
  const demographics = (audience.demographics || []).filter((row) => row.share_pct != null);
  const watchRows = (data.top_content || []).filter((item) => item.average_view_percentage != null).slice(0, 7);
  const hasDuration = summary.average_view_duration_seconds != null;
  const audienceMetrics = [
    summary.followers != null && { label: "Subscribers", value: formatNumber(summary.followers), helper: "latest channel audience size", icon: Users, tone: "followers" },
    summary.estimated_minutes_watched != null && { label: "Watch time", value: `${formatNumber(summary.estimated_minutes_watched)} min`, helper: `last ${rangeLabel(days)}`, icon: Clock3, tone: "views" },
    summary.average_view_percentage != null && { label: "Average watched", value: `${summary.average_view_percentage}%`, helper: "average view percentage", icon: MonitorPlay, tone: "engagement" },
    audience.top_country && { label: "Top country", value: countryName(audience.top_country.segment), helper: audience.top_country.views != null ? `${formatNumber(audience.top_country.views)} views` : "", icon: Globe2, tone: "rate" },
  ].filter(Boolean);

  return (
    <div className="analytics-page">
      <PageHeader kicker={isCreator ? "AUDIENCE INSIGHTS" : isAgency ? "AGENCY · CREATOR AUDIENCE MIX" : "MARKETING · AUDIENCE PLANNING"} title={isCreator ? "Meet the people who watch" : isAgency ? "Compare shared creator audiences" : "Plan with creator audience signals"} description={isCreator ? "YouTube audience reports, when returned for your channel and date range." : isAgency ? "Audience data returned for creator workspaces shared with your agency." : "Audience data returned for creator workspaces shared with your marketing team."} actions={<div className="platform-range-actions"><PlatformPicker value={platform} onChange={setPlatform} accounts={data.connection?.accounts || []} platforms={audiencePlatforms} /><RangePicker value={days} onChange={setDays} /></div>} />
      <ConnectionNotice data={data} refresh={refresh} />

      {audienceMetrics.length > 0 && <section className="metric-grid audience-metrics" aria-label="Audience behavior summary">{audienceMetrics.map((metric) => <MetricTile key={metric.label} {...metric} />)}</section>}

      {(countries.length > 0 || demographics.length > 0) && <section className="dashboard-grid dashboard-grid-main analytics-dashboard-grid audience-grid">
        {countries.length > 0 && <article className="panel audience-panel"><div className="panel-heading"><div><span className="eyebrow">AROUND THE WORLD</span><h2>Where viewers are</h2><p>Countries ranked by reported views in this period.</p></div><span className="metric-icon metric-icon-rate"><Globe2 size={16} /></span></div><div className="audience-bars">{countries.map((row) => <PercentBar key={`${row.platform}-${row.segment}`} label={countryName(row.segment)} value={row.share_pct} meta={row.views != null ? `${formatNumber(row.views)} views · ${row.platform}` : row.platform} />)}</div></article>}
        {demographics.length > 0 && <article className="panel audience-panel"><div className="panel-heading"><div><span className="eyebrow">WHO’S WATCHING</span><h2>Age & gender mix</h2><p>Viewer distribution returned by YouTube.</p></div><span className="tiny-sticker">privacy protected</span></div><div className="audience-bars">{demographics.map((row) => <PercentBar key={`${row.platform}-${row.segment}`} label={demographicName(row.segment)} value={row.share_pct} meta={row.platform} />)}</div></article>}
      </section>}

      {(hasDuration || watchRows.length > 0) && <section className="dashboard-grid dashboard-grid-main audience-behavior-grid"><article className="panel behavior-panel"><div className="panel-heading"><div><span className="eyebrow">WATCH HABITS</span><h2>How long viewers stay</h2><p>Average view duration and watched percentage.</p></div></div>
        {hasDuration && <div className="watch-duration-callout"><span><Timer size={14} /> Average view duration</span><strong>{durationLabel(summary.average_view_duration_seconds)}</strong></div>}
        {watchRows.length > 0 && <div className="audience-bars">{watchRows.map((item) => <PercentBar key={item.id} label={item.title} value={item.average_view_percentage} meta={item.watch_minutes != null ? `${formatNumber(item.watch_minutes)} minutes watched` : null} />)}</div>}
      </article></section>}
    </div>
  );
}
