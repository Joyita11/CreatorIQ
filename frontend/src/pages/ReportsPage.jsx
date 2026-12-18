import { useEffect, useState } from "react";
import { CalendarClock, Check, Download, FileBarChart, Pause, Play, Plus, Trash2 } from "lucide-react";
import { api } from "../api";
import { useAuth } from "../auth/AuthContext";
import { LoadingState, PageHeader } from "../components/AnalyticsComponents";

function readableDate(value) {
  if (!value) return "Not run yet";
  return new Date(value).toLocaleString("en-IN", { dateStyle: "medium", timeStyle: "short" });
}

export default function ReportsPage() {
  const { activeWorkspaceId } = useAuth();
  const [types, setTypes] = useState([]);
  const [schedules, setSchedules] = useState([]);
  const [runs, setRuns] = useState([]);
  const [canEdit, setCanEdit] = useState(false);
  const [form, setForm] = useState({ name: "Weekly content report", report_type: "content", cadence: "weekly" });
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  async function load() {
    setLoading(true);
    setError("");
    try {
      const [typeResult, scheduleResult, runResult] = await Promise.all([
        api.reportTypes(), api.reportSchedules(), api.reportRuns(),
      ]);
      setTypes(typeResult.types || []);
      setSchedules(scheduleResult.schedules || []);
      setCanEdit(scheduleResult.can_edit);
      setRuns(runResult.runs || []);
      if (!(typeResult.types || []).some((item) => item.id === form.report_type)) {
        setForm((current) => ({ ...current, report_type: typeResult.types?.[0]?.id || "content" }));
      }
    } catch (problem) { setError(problem.message); }
    finally { setLoading(false); }
  }

  useEffect(() => { load(); }, [activeWorkspaceId]);

  function dispatchNotificationRefresh() {
    window.dispatchEvent(new Event("creatoriq:notifications-updated"));
  }

  async function downloadRun(run) {
    setError("");
    try {
      const blob = await api.downloadReport(run.id);
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = run.file_name;
      link.click();
      URL.revokeObjectURL(url);
    } catch (problem) { setError(problem.message); }
  }

  async function createSchedule(event) {
    event.preventDefault();
    setSaving(true);
    setError("");
    setNotice("");
    try {
      await api.createReportSchedule(form);
      setNotice("Report schedule created.");
      await load();
    } catch (problem) { setError(problem.message); }
    finally { setSaving(false); }
  }

  async function runOnce() {
    setSaving(true);
    setError("");
    setNotice("");
    try {
      const run = await api.runReport({ name: `${types.find((item) => item.id === form.report_type)?.label || "CreatorIQ"} export`, report_type: form.report_type });
      setNotice("Your CSV export is ready.");
      dispatchNotificationRefresh();
      await downloadRun(run);
      await load();
    } catch (problem) { setError(problem.message); }
    finally { setSaving(false); }
  }

  async function runScheduled(schedule) {
    setSaving(true);
    setError("");
    try {
      const run = await api.runScheduledReport(schedule.id);
      await downloadRun(run);
      dispatchNotificationRefresh();
      setNotice("Scheduled report generated and downloaded.");
      await load();
    } catch (problem) { setError(problem.message); }
    finally { setSaving(false); }
  }

  async function toggleSchedule(schedule) {
    try {
      await api.updateReportSchedule(schedule.id, !schedule.is_active);
      await load();
    } catch (problem) { setError(problem.message); }
  }

  async function removeSchedule(schedule) {
    if (!window.confirm(`Delete the “${schedule.name}” schedule?`)) return;
    try {
      await api.deleteReportSchedule(schedule.id);
      setNotice("Report schedule deleted.");
      await load();
    } catch (problem) { setError(problem.message); }
  }

  if (loading && !types.length) return <LoadingState label="Loading report workspace…" />;
  return (
    <div className="analytics-page m3-page">
      <PageHeader kicker="WORKSPACE TOOLS · REPORTING" title="Reports" description="Export workspace data now or schedule recurring CSV reports." />
      {error && <div className="form-error" role="alert">{error}</div>}
      {notice && <div className="form-success" role="status"><Check size={15} />{notice}</div>}

      <section className="m3-report-grid">
        <article className="panel m3-report-action-card">
          <div className="panel-heading"><div><span className="eyebrow">ON-DEMAND</span><h2>Export a report</h2><p>Generate a workspace-scoped CSV file now.</p></div><span className="m3-card-icon"><Download size={18} /></span></div>
          <label className="m3-field"><span>Report type</span><select value={form.report_type} onChange={(event) => setForm((current) => ({ ...current, report_type: event.target.value }))}>{types.map((item) => <option key={item.id} value={item.id}>{item.label}</option>)}</select></label>
          <button className="primary-button m3-wide-button" type="button" onClick={runOnce} disabled={saving || !types.length}><Download size={15} />Create CSV</button>
        </article>

        {canEdit && <article className="panel m3-report-action-card">
          <div className="panel-heading"><div><span className="eyebrow">AUTOMATION</span><h2>Schedule a report</h2><p>CreatorIQ generates the CSV and adds a notification when it is ready.</p></div><span className="m3-card-icon"><CalendarClock size={18} /></span></div>
          <form className="m3-report-form" onSubmit={createSchedule}>
            <label className="m3-field"><span>Schedule name</span><input value={form.name} onChange={(event) => setForm((current) => ({ ...current, name: event.target.value }))} minLength={2} maxLength={160} required /></label>
            <div className="m3-form-row">
              <label className="m3-field"><span>Report type</span><select value={form.report_type} onChange={(event) => setForm((current) => ({ ...current, report_type: event.target.value }))}>{types.map((item) => <option key={item.id} value={item.id}>{item.label}</option>)}</select></label>
              <label className="m3-field"><span>Frequency</span><select value={form.cadence} onChange={(event) => setForm((current) => ({ ...current, cadence: event.target.value }))}><option value="weekly">Weekly</option><option value="monthly">Monthly</option></select></label>
            </div>
            <button className="primary-button m3-wide-button" disabled={saving}><Plus size={15} />{saving ? "Saving…" : "Save schedule"}</button>
          </form>
        </article>}
      </section>

      <section className="panel m3-list-panel">
        <div className="panel-heading"><div><span className="eyebrow">RECURRING</span><h2>Scheduled reports</h2><p>Schedules run automatically while the CreatorIQ API service is running.</p></div></div>
        {schedules.length ? <div className="m3-schedule-list">{schedules.map((item) => (
          <article className="m3-schedule-row" key={item.id}>
            <span className="m3-schedule-icon"><CalendarClock size={17} /></span>
            <div className="m3-schedule-copy"><strong>{item.name}</strong><span>{types.find((type) => type.id === item.report_type)?.label || item.report_type} · {item.cadence} · Next run {readableDate(item.next_run_at)}</span></div>
            <span className={`m3-status m3-status-${item.is_active ? "active" : "paused"}`}>{item.is_active ? "Active" : "Paused"}</span>
            <div className="m3-row-actions">
              <button type="button" title="Run now" aria-label={`Run ${item.name} now`} onClick={() => runScheduled(item)} disabled={saving}><Play size={15} /></button>
              {canEdit && <button type="button" title={item.is_active ? "Pause schedule" : "Resume schedule"} aria-label={`${item.is_active ? "Pause" : "Resume"} ${item.name}`} onClick={() => toggleSchedule(item)}>{item.is_active ? <Pause size={15} /> : <Play size={15} />}</button>}
              {canEdit && <button type="button" title="Delete schedule" aria-label={`Delete ${item.name}`} onClick={() => removeSchedule(item)}><Trash2 size={15} /></button>}
            </div>
          </article>
        ))}</div> : <div className="m3-empty-state"><CalendarClock size={22} /><strong>No recurring reports</strong><span>Create a schedule to get workspace CSVs on a weekly or monthly cadence.</span></div>}
      </section>

      <section className="panel m3-list-panel">
        <div className="panel-heading"><div><span className="eyebrow">EXPORT HISTORY</span><h2>Generated files</h2><p>Download recent report files from this workspace.</p></div></div>
        {runs.length ? <div className="m3-run-list">{runs.map((run) => (
          <article className="m3-run-row" key={run.id}>
            <span className="m3-schedule-icon"><FileBarChart size={17} /></span>
            <div className="m3-schedule-copy"><strong>{run.name}</strong><span>{readableDate(run.created_at)} · {run.file_name}</span>{run.error_message && <small>{run.error_message}</small>}</div>
            <span className={`m3-status m3-status-${run.status}`}>{run.status}</span>
            {run.status === "ready" && <button className="secondary-button m3-download-button" onClick={() => downloadRun(run)} type="button"><Download size={14} /> Download</button>}
          </article>
        ))}</div> : <div className="m3-empty-state"><FileBarChart size={22} /><strong>No reports generated yet</strong><span>Create an export above to see it here.</span></div>}
      </section>
    </div>
  );
}
