import { useEffect, useMemo, useState } from "react";
import { BadgeCheck, BriefcaseBusiness, CalendarDays, Check, CircleDollarSign, Handshake, Plus, X } from "lucide-react";
import { api } from "../api";
import { useAuth } from "../auth/AuthContext";
import { EmptyPanel, LoadingState, MetricTile, PageHeader } from "../components/AnalyticsComponents";

const currencyOptions = ["INR", "USD", "EUR", "GBP"];
const statusLabels = { proposed: "Needs creator response", accepted: "Accepted", declined: "Declined", in_progress: "In progress", completed: "Completed", cancelled: "Cancelled" };

function money(value, currency) {
  try { return new Intl.NumberFormat("en-IN", { style: "currency", currency, maximumFractionDigits: 0 }).format(value || 0); }
  catch { return `${currency} ${Number(value || 0).toLocaleString("en-IN")}`; }
}

function dateLabel(value) {
  if (!value) return "No due date";
  return new Date(`${value}T00:00:00`).toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" });
}

export default function CollaborationsPage() {
  const { activeWorkspace } = useAuth();
  const isCreator = activeWorkspace?.workspace_type === "creator";
  const [data, setData] = useState(null);
  const [form, setForm] = useState({ creator_workspace_id: "", title: "", brand_name: activeWorkspace?.name || "", campaign_name: "", deliverables: "", compensation: "", currency: "INR", due_date: "" });
  const [showForm, setShowForm] = useState(false);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  async function load() {
    setLoading(true);
    setError("");
    try { setData(await api.collaborations()); }
    catch (problem) { setError(problem.message); }
    finally { setLoading(false); }
  }

  useEffect(() => {
    setForm((current) => ({ ...current, creator_workspace_id: "", brand_name: activeWorkspace?.name || "" }));
    load();
  }, [activeWorkspace?.id]);

  const deals = data?.collaborations || [];
  const metrics = useMemo(() => [
    { label: "Total proposals", value: deals.length, helper: "sponsorship collaborations", icon: Handshake, tone: "views" },
    { label: "Awaiting response", value: deals.filter((deal) => deal.status === "proposed").length, helper: "sent to shared creators", icon: CalendarDays, tone: "engagement" },
    { label: "Active partnerships", value: deals.filter((deal) => ["accepted", "in_progress"].includes(deal.status)).length, helper: "accepted or underway", icon: BadgeCheck, tone: "followers" },
    { label: "Completed", value: deals.filter((deal) => deal.status === "completed").length, helper: "finished collaborations", icon: Check, tone: "rate" },
  ], [deals]);

  async function createDeal(event) {
    event.preventDefault();
    setSaving(true);
    setError("");
    setNotice("");
    try {
      await api.createCollaboration({ ...form, creator_workspace_id: Number(form.creator_workspace_id), compensation: Number(form.compensation), campaign_name: form.campaign_name || null, due_date: form.due_date || null });
      setForm((current) => ({ ...current, title: "", campaign_name: "", deliverables: "", compensation: "", due_date: "" }));
      setShowForm(false);
      setNotice("Sponsorship proposal sent to the creator workspace.");
      await load();
    } catch (problem) { setError(problem.message); }
    finally { setSaving(false); }
  }

  async function changeStatus(deal, status) {
    setError("");
    setNotice("");
    try {
      await api.updateCollaboration(deal.id, status);
      setNotice(`“${deal.title}” is now ${status.replaceAll("_", " ")}.`);
      await load();
    } catch (problem) { setError(problem.message); }
  }

  if (loading && !data) return <LoadingState label="Loading sponsorship collaborations…" />;
  return (
    <div className="analytics-page collaboration-page">
      <PageHeader kicker={isCreator ? "CREATOR · SPONSORSHIP INBOX" : "PARTNERSHIPS · CREATOR RELATIONSHIPS"} title={isCreator ? "Sponsorship collaborations" : "Creator collaborations"} description={isCreator ? "Review proposals, deliverables, payment terms, and due dates in one place." : "Send structured sponsorship proposals to creator workspaces you can access."} actions={!isCreator && data?.can_edit && <button className="primary-button" type="button" onClick={() => setShowForm((value) => !value)}><Plus size={15} />{showForm ? "Close form" : "New proposal"}</button>} />
      {error && <div className="form-error" role="alert">{error}</div>}
      {notice && <div className="form-success" role="status"><Check size={15} />{notice}</div>}
      <section className="metric-grid" aria-label="Collaboration KPIs">{metrics.map((metric) => <MetricTile key={metric.label} {...metric} />)}</section>

      {showForm && !isCreator && <section className="panel collaboration-form-panel">
        <div className="panel-heading"><div><span className="eyebrow">NEW SPONSORSHIP</span><h2>Prepare a proposal</h2><p>The creator will see the offer in their collaboration inbox.</p></div></div>
        {!data?.creator_targets?.length ? <div className="workspace-readonly-note">No creator workspace is currently shared with this team. Ask a creator to share access from Team & access first.</div> : <form className="collaboration-form" onSubmit={createDeal}>
          <label className="m3-field"><span>Creator workspace</span><select required value={form.creator_workspace_id} onChange={(event) => setForm((current) => ({ ...current, creator_workspace_id: event.target.value }))}><option value="">Choose a creator</option>{data.creator_targets.map((target) => <option key={target.id} value={target.id}>{target.name}</option>)}</select></label>
          <label className="m3-field"><span>Proposal title</span><input required minLength={2} maxLength={160} value={form.title} onChange={(event) => setForm((current) => ({ ...current, title: event.target.value }))} placeholder="Spring product partnership" /></label>
          <label className="m3-field"><span>Brand / sponsor</span><input required minLength={2} maxLength={160} value={form.brand_name} onChange={(event) => setForm((current) => ({ ...current, brand_name: event.target.value }))} /></label>
          <label className="m3-field"><span>Campaign</span><input maxLength={160} value={form.campaign_name} onChange={(event) => setForm((current) => ({ ...current, campaign_name: event.target.value }))} placeholder="Optional" /></label>
          <label className="m3-field m3-field-wide"><span>Deliverables</span><textarea required minLength={2} maxLength={3000} rows={3} value={form.deliverables} onChange={(event) => setForm((current) => ({ ...current, deliverables: event.target.value }))} placeholder="For example: one short-form video and two story frames" /></label>
          <label className="m3-field"><span>Compensation</span><input type="number" min="0.01" step="0.01" required value={form.compensation} onChange={(event) => setForm((current) => ({ ...current, compensation: event.target.value }))} /></label>
          <label className="m3-field"><span>Currency</span><select value={form.currency} onChange={(event) => setForm((current) => ({ ...current, currency: event.target.value }))}>{currencyOptions.map((currency) => <option key={currency}>{currency}</option>)}</select></label>
          <label className="m3-field"><span>Target date</span><input type="date" value={form.due_date} onChange={(event) => setForm((current) => ({ ...current, due_date: event.target.value }))} /></label>
          <div className="m3-form-actions"><button className="primary-button" disabled={saving}>{saving ? "Sending…" : "Send proposal"}</button></div>
        </form>}
      </section>}

      <section className="panel content-panel collaboration-list-panel">
        <div className="panel-heading"><div><span className="eyebrow">SPONSORSHIP PIPELINE</span><h2>{isCreator ? "Your proposals" : "Creator proposals"}</h2><p>Each proposal keeps deliverables, compensation, status, and date together.</p></div><span className="tiny-sticker">{deals.length} total</span></div>
        {deals.length ? <div className="collaboration-list">{deals.map((deal) => {
          const actions = isCreator
            ? deal.status === "proposed" ? [["accepted", "Accept proposal"], ["declined", "Decline"]] : []
            : deal.status === "proposed" ? [["cancelled", "Cancel proposal"]] : deal.status === "accepted" ? [["in_progress", "Start work"], ["cancelled", "Cancel"]] : deal.status === "in_progress" ? [["completed", "Mark completed"], ["cancelled", "Cancel"]] : [];
          return <article className="collaboration-card" key={deal.id}>
            <div className="collaboration-card-head"><div><span className={`campaign-status collaboration-status-${deal.status}`}>{statusLabels[deal.status] || deal.status}</span><h3>{deal.title}</h3><p>{isCreator ? `From ${deal.partner_name || deal.brand_name}` : `${deal.brand_name} · ${deal.creator_name}`}{deal.campaign_name ? ` · ${deal.campaign_name}` : ""}</p></div><strong className="collaboration-amount"><CircleDollarSign size={17} />{money(deal.compensation, deal.currency)}</strong></div>
            <div className="collaboration-details"><div><small>DELIVERABLES</small><p>{deal.deliverables}</p></div><div><small>TARGET DATE</small><p>{dateLabel(deal.due_date)}</p></div></div>
            {actions.length > 0 && data?.can_edit && <div className="collaboration-actions">{actions.map(([status, label]) => <button key={status} className={status === "accepted" || status === "completed" || status === "in_progress" ? "primary-button" : "secondary-button"} type="button" onClick={() => changeStatus(deal, status)}>{status === "declined" || status === "cancelled" ? <X size={14} /> : status === "completed" ? <Check size={14} /> : status === "accepted" ? <Check size={14} /> : <BriefcaseBusiness size={14} />}{label}</button>)}</div>}
          </article>;
        })}</div> : <EmptyPanel title={isCreator ? "No sponsorship proposals yet" : "Your collaboration pipeline is clear"}>{isCreator ? "New proposals from agencies and marketing teams will appear here." : "Create a proposal for a creator workspace that has shared access with your team."}</EmptyPanel>}
      </section>
    </div>
  );
}
