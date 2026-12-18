import { ArrowRight, RefreshCw, Sparkles } from "lucide-react";
import { Link } from "react-router-dom";
import { useState } from "react";
import { api } from "../api";
import { useAuth } from "../auth/AuthContext";
import { PLATFORM_OPTIONS } from "../platforms";

export function formatNumber(value, compact = true) {
  if (value === null || value === undefined || Number.isNaN(Number(value))) return "—";
  return new Intl.NumberFormat("en", {
    notation: compact && Math.abs(Number(value)) >= 10000 ? "compact" : "standard",
    maximumFractionDigits: 1,
  }).format(value);
}

export function rangeLabel(days) {
  return ({ 7: "7 days", 30: "30 days", 365: "1 year", 730: "2 years", 1825: "5 years" })[days] || `${days} days`;
}

export function formatDateTime(value) {
  if (!value) return "Time unavailable";
  const hasTimezone = typeof value !== "string" || /(?:Z|[+-]\d{2}:?\d{2})$/i.test(value);
  const date = new Date(typeof value === "string" && !hasTimezone ? `${value}Z` : value);
  if (Number.isNaN(date.getTime())) return "Time unavailable";
  return new Intl.DateTimeFormat(undefined, {
    year: "numeric",
    month: "short",
    day: "numeric",
    hour: "numeric",
    minute: "2-digit",
    timeZoneName: "short",
  }).format(date);
}

export function PageHeader({ kicker, title, description, actions }) {
  return (
    <div className="page-heading analytics-page-heading">
      <div><div className="eyebrow page-kicker">{kicker}</div><h1>{title}</h1><p>{description}</p></div>
      {actions && <div className="heading-actions">{actions}</div>}
    </div>
  );
}

export function RangePicker({ value, onChange }) {
  return (
    <label className="range-picker-label">
      <span className="sr-only">Date range</span>
      <select className="secondary-button range-picker" value={value} onChange={(event) => onChange(Number(event.target.value))}>
        <option value={7}>Last 7 days</option>
        <option value={30}>Last 30 days</option>
        <option value={365}>Last 1 year</option>
        <option value={730}>Last 2 years</option>
        <option value={1825}>Last 5 years</option>
      </select>
    </label>
  );
}

export function PlatformPicker({ value, onChange, accounts = [], platforms = PLATFORM_OPTIONS }) {
  const connected = new Set(accounts.map((account) => account.platform));
  return (
    <label className="range-picker-label platform-picker-label">
      <span className="sr-only">Platform data view</span>
      <select className="secondary-button range-picker platform-picker" value={value} onChange={(event) => onChange(event.target.value)}>
        <option value="all">Workspace overview</option>
        {platforms.map(({ key, label }) => (
          <option value={key} key={key}>{label}{connected.has(key) ? "" : " (not connected)"}</option>
        ))}
      </select>
    </label>
  );
}

export function MetricTile({ label, value, helper, icon: Icon, tone = "violet" }) {
  return (
    <article className="metric-card analytics-metric-card">
      <div className="metric-heading"><span>{label}</span><span className={`metric-icon metric-icon-${tone}`}>{Icon && <Icon size={17} />}</span></div>
      <div className="metric-value">{value}</div>
      <div className="metric-foot"><span>{helper}</span></div>
    </article>
  );
}

export function ConnectionNotice({ data, refresh }) {
  const { activeWorkspace } = useAuth();
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");
  const accounts = data?.connection?.accounts || [];
  const youtube = accounts.find((account) => account.platform === "youtube");
  const isCreator = activeWorkspace?.workspace_type === "creator";

  async function sync() {
    if (!youtube) return;
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const result = await api.syncYoutube(youtube.id, data?.range_days || 30);
      setNotice(result.warnings?.length ? `Sync finished. ${result.warnings.join(" ")}` : "Your YouTube analytics are up to date.");
      await refresh();
    } catch (syncError) {
      setError(syncError.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      {!youtube ? (
        <div className="creator-notice creator-notice-connect">
          <span className="creator-notice-icon"><Sparkles size={17} /></span>
 <div><strong>{isCreator ? "Your insights are waiting for a channel" : "No creator channel has been shared yet"}</strong><p>{isCreator ? "Connect a social account to bring real views, engagement, audience, and content data into this workspace." : "Ask a creator to share their workspace, or accept a creator's invitation, to view their analytics here."}</p></div>
 <Link className="primary-button notice-action" to={isCreator ? "/settings#connections" : "/workspace"}>{isCreator ? "Connect a channel" : "Team & access"} <ArrowRight size={15} /></Link>
        </div>
      ) : (
        <div className="creator-notice creator-notice-connected">
          <span className="creator-notice-icon"><Sparkles size={17} /></span>
          <div><strong>{data?.trend?.length ? isCreator ? "Your creator data is connected" : "Shared creator data is ready" : isCreator ? "Channel connected — ready for your first sync" : "Shared channel — ready for its first sync"}</strong><p>{youtube.display_name}{youtube.last_synced_at ? ` · Last synced ${formatDateTime(youtube.last_synced_at)}` : " · Sync to load analytics for the selected date range"}{isCreator ? " · Sync at least monthly to keep long-range history available." : youtube.can_sync ? " · This workspace has permission to sync." : " · Read-only access; ask the creator to allow syncing."}</p></div>
          {youtube.can_sync ? <button className="secondary-button notice-action" type="button" onClick={sync} disabled={busy}><RefreshCw size={14} className={busy ? "spin-icon" : ""} />{busy ? "Syncing…" : "Sync now"}</button> : <span className="workspace-readonly-chip">Read only</span>}
        </div>
      )}
      {notice && <div className="inline-feedback success-feedback" role="status">{notice}</div>}
      {error && <div className="inline-feedback error-feedback" role="alert">{error}</div>}
    </>
  );
}

export function LoadingState({ label = "Loading your creator insights…" }) {
  return <div className="loading-panel"><span className="loader" /> {label}</div>;
}

export function EmptyPanel({ title, children }) {
  return <div className="analytics-empty"><span className="empty-sparkle"><Sparkles size={19} /></span><strong>{title}</strong><p>{children}</p></div>;
}

export function UnavailableCard({ title, detail, tag = "NOT IN THIS API" }) {
  return <article className="unavailable-card"><span className="unavailable-tag">{tag}</span><strong>{title}</strong><p>{detail}</p></article>;
}

export function PercentBar({ label, value, meta }) {
  const width = Math.min(Math.max(Number(value) || 0, 0), 100);
  return (
    <div className="percent-row">
      <div className="percent-row-top"><strong>{label}</strong><span>{value === null || value === undefined ? "—" : `${Number(value).toFixed(1)}%`}</span></div>
      <div className="percent-track"><span style={{ width: `${width}%` }} /></div>
      {meta && <small>{meta}</small>}
    </div>
  );
}
