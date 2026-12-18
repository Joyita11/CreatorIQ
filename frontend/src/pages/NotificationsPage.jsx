import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Bell, Check, CheckCheck, CircleAlert, FileBarChart, WalletCards } from "lucide-react";
import { api } from "../api";
import { useAuth } from "../auth/AuthContext";
import { LoadingState, PageHeader } from "../components/AnalyticsComponents";

function iconFor(category) {
  if (category === "report") return FileBarChart;
  if (category.startsWith("revenue")) return WalletCards;
  return CircleAlert;
}

function readableDate(value) {
  if (!value) return "";
  return new Date(value).toLocaleString("en-IN", { dateStyle: "medium", timeStyle: "short" });
}

export default function NotificationsPage() {
  const { activeWorkspaceId } = useAuth();
  const navigate = useNavigate();
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  async function load() {
    setError("");
    try { setData(await api.notifications()); }
    catch (problem) { setError(problem.message); }
    finally { setLoading(false); }
  }

  useEffect(() => { setLoading(true); load(); }, [activeWorkspaceId]);

  function changed() {
    window.dispatchEvent(new Event("creatoriq:notifications-updated"));
  }

  async function markAll() {
    try {
      await api.readAllNotifications();
      await load();
      changed();
    } catch (problem) { setError(problem.message); }
  }

  async function openNotification(item) {
    if (!item.is_read) {
      try { await api.readNotification(item.id); }
      catch (problem) { setError(problem.message); }
    }
    changed();
    if (item.href) navigate(item.href);
    else await load();
  }

  if (loading && !data) return <LoadingState label="Loading notifications…" />;
  return (
    <div className="analytics-page m3-page">
      <PageHeader
        kicker="WORKSPACE ACTIVITY"
        title="Notifications"
        description={`${data?.unread_count || 0} unread notifications in this workspace.`}
        actions={data?.unread_count > 0 && <button className="secondary-button" type="button" onClick={markAll}><CheckCheck size={15} />Mark all read</button>}
      />
      {error && <div className="form-error" role="alert">{error}</div>}
      <section className="panel m3-list-panel m3-notification-panel">
        {data?.items?.length ? <div className="m3-notification-list">{data.items.map((item) => {
          const Icon = iconFor(item.category);
          return <button type="button" className={`m3-notification-row${item.is_read ? " is-read" : " is-unread"}`} onClick={() => openNotification(item)} key={item.id}>
            <span className={`m3-notification-icon m3-notification-${item.category}`}><Icon size={17} /></span>
            <span className="m3-notification-copy"><strong>{item.title}</strong><span>{item.message}</span><small>{readableDate(item.created_at)}</small></span>
            {item.is_read ? <Check size={15} className="m3-read-mark" /> : <i className="m3-unread-dot" />}
          </button>;
        })}</div> : <div className="m3-empty-state"><Bell size={22} /><strong>You’re all caught up</strong><span>Payment reminders and scheduled report updates will appear here.</span></div>}
      </section>
    </div>
  );
}
