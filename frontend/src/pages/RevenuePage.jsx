import { useEffect, useMemo, useState } from "react";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Check, CircleDollarSign, Clock3, Download, Plus, Trash2, WalletCards } from "lucide-react";
import { api } from "../api";
import { useAuth } from "../auth/AuthContext";
import { LoadingState, MetricTile, PageHeader } from "../components/AnalyticsComponents";

const sourceOptions = [
  ["brand_deal", "Brand partnership"],
  ["ads", "Platform ads"],
  ["affiliate", "Affiliate"],
  ["subscription", "Subscriptions"],
  ["campaign", "Campaign revenue"],
  ["sponsorship", "Sponsorship income"],
  ["other", "Other"],
];
const currencyOptions = ["INR", "USD", "EUR", "GBP"];

function money(value, currency) {
  try {
    return new Intl.NumberFormat("en-IN", { style: "currency", currency, maximumFractionDigits: 0 }).format(value || 0);
  } catch {
    return `${currency} ${Number(value || 0).toLocaleString("en-IN")}`;
  }
}

function displayDate(value) {
  if (!value) return "—";
  return new Date(`${value}T00:00:00`).toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" });
}

function saveBlob(blob, filename) {
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  link.click();
  URL.revokeObjectURL(url);
}

export default function RevenuePage() {
  const { activeWorkspaceId, activeWorkspace } = useAuth();
  const isMarketing = activeWorkspace?.workspace_type === "marketing";
  const [currency, setCurrency] = useState("INR");
  const [data, setData] = useState(null);
  const [form, setForm] = useState({ description: "", source: "brand_deal", partner_name: "", campaign_name: "", amount: "", currency: "INR", status: "expected", expected_on: "", received_on: "" });
  const [showForm, setShowForm] = useState(false);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  async function load(selectedCurrency = currency) {
    setLoading(true);
    setError("");
    try {
      const result = await api.revenue(selectedCurrency);
      setData(result);
      if (result.currency !== currency) setCurrency(result.currency);
      setForm((current) => ({ ...current, currency: result.currency }));
    } catch (problem) {
      setError(problem.message);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => { load(currency); }, [currency, activeWorkspaceId]);

  const metrics = useMemo(() => {
    const current = data?.summary || {};
    const result = [
      { label: "Received", value: money(current.received, data?.currency || currency), helper: isMarketing ? "Paid marketing income" : "Paid creator income", icon: CircleDollarSign, tone: "followers" },
      { label: "Expected", value: money(current.expected, data?.currency || currency), helper: "Upcoming payments", icon: Clock3, tone: "views" },
      { label: "Overdue", value: money(current.overdue, data?.currency || currency), helper: "Past the expected date", icon: WalletCards, tone: "engagement" },
      { label: "Revenue records", value: current.record_count || 0, helper: `${data?.currency || currency} selected`, icon: Check, tone: "rate" },
    ];
    if (isMarketing) {
      const sharedByCurrency = Object.entries(data?.shared_summary_by_currency || {}).filter(([, summary]) => summary.record_count > 0);
      const sharedValues = sharedByCurrency.map(([code, summary]) => `${code} ${money(summary.received, code)}`);
      const sharedDetails = (data?.shared_summary_by_creator_currency || []).map((summary) => `${summary.creator_workspace_name} · ${summary.currency}: ${money(summary.received, summary.currency)} received · ${money(summary.expected, summary.currency)} expected · ${money(summary.overdue, summary.currency)} overdue`);
      if (sharedValues.length) result.push({ label: "Shared creator revenue", value: sharedValues.length > 1 ? `${sharedValues.length} currencies` : sharedValues[0], helper: sharedDetails.join(" · "), icon: CircleDollarSign, tone: "followers" });
    }
    return result;
  }, [data, currency, isMarketing]);

  function updateForm(event) {
    setForm((current) => ({ ...current, [event.target.name]: event.target.value }));
  }

  async function submit(event) {
    event.preventDefault();
    setSaving(true);
    setError("");
    setNotice("");
    try {
      await api.createRevenue({
        ...form,
        amount: Number(form.amount),
        partner_name: form.partner_name || null,
        campaign_name: form.campaign_name || null,
        expected_on: form.expected_on || null,
        received_on: form.status === "received" ? (form.received_on || new Date().toISOString().slice(0, 10)) : null,
      });
      const savedCurrency = form.currency;
      setCurrency(savedCurrency);
      setForm((current) => ({ ...current, description: "", partner_name: "", campaign_name: "", amount: "", status: "expected", expected_on: "", received_on: "" }));
      setNotice("Revenue record added.");
      setShowForm(false);
      await load(savedCurrency);
    } catch (problem) {
      setError(problem.message);
    } finally {
      setSaving(false);
    }
  }

  async function markReceived(record) {
    setError("");
    try {
      await api.updateRevenue(record.id, { status: "received", received_on: new Date().toISOString().slice(0, 10) });
      setNotice("Payment marked as received.");
      await load();
    } catch (problem) { setError(problem.message); }
  }

  async function removeRecord(record) {
    if (!window.confirm(`Delete the revenue record “${record.description}”?`)) return;
    setError("");
    try {
      await api.deleteRevenue(record.id);
      setNotice("Revenue record deleted.");
      await load();
    } catch (problem) { setError(problem.message); }
  }

  async function exportRevenue() {
    setError("");
    try {
      const run = await api.runReport({ name: isMarketing ? "Marketing revenue" : "Creator revenue", report_type: "revenue" });
      saveBlob(await api.downloadReport(run.id), run.file_name);
    } catch (problem) { setError(problem.message); }
  }

  if (loading && !data) return <LoadingState label="Loading revenue records…" />;
  return (
    <div className="analytics-page m3-page">
      <PageHeader
        kicker={isMarketing ? "MARKETING WORKSPACE · FINANCIAL TRACKING" : "CREATOR WORKSPACE · FINANCIAL TRACKING"}
        title="Revenue"
        description={isMarketing ? "Track campaign and sponsorship income, expected payments, and received revenue for this marketing workspace." : "Track brand deals, platform earnings, affiliate income, and payment status."}
        actions={<label className="m3-currency-picker"><span>Currency</span><select value={currency} onChange={(event) => setCurrency(event.target.value)}>{(data?.currencies || currencyOptions).map((item) => <option key={item}>{item}</option>)}</select></label>}
      />
      {error && <div className="form-error" role="alert">{error}</div>}
      {notice && <div className="form-success" role="status"><Check size={15} />{notice}</div>}
      <section className="metric-grid" aria-label="Revenue summary">{metrics.map((metric) => <MetricTile key={metric.label} {...metric} />)}</section>

      <section className="m3-revenue-grid">
        <article className="panel m3-chart-panel">
          <div className="panel-heading"><div><span className="eyebrow">PAID INCOME</span><h2>Revenue received</h2><p>Received payments by month · last six months</p></div></div>
          <div className="m3-chart-area">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data?.monthly || []} margin={{ top: 12, right: 12, left: 0, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#eceef2" />
                <XAxis dataKey="month" tickLine={false} axisLine={false} tick={{ fill: "#858b99", fontSize: 11 }} />
                <YAxis tickLine={false} axisLine={false} tick={{ fill: "#858b99", fontSize: 10 }} tickFormatter={(value) => new Intl.NumberFormat("en", { notation: "compact" }).format(value)} />
                <Tooltip formatter={(value) => money(value, data?.currency || currency)} />
                <Bar dataKey="amount" fill="#2da995" radius={[5, 5, 0, 0]} maxBarSize={44} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </article>
        <article className="panel m3-actions-panel">
          <div className="panel-heading"><div><span className="eyebrow">RECORDS</span><h2>Income sources</h2><p>Review the types of revenue you track.</p></div></div>
          <div className="m3-source-list">{sourceOptions.map(([key, label]) => {
            const count = (data?.records || []).filter((record) => record.source === key).length;
            return <div className="m3-source-row" key={key}><span>{label}</span><b>{count}</b></div>;
          })}</div>
          <button className="secondary-button m3-export-button" onClick={exportRevenue} type="button"><Download size={15} /> Export CSV</button>
        </article>
      </section>

      <section className="panel m3-records-panel">
        <div className="panel-heading m3-section-heading">
          <div><span className="eyebrow">PAYMENT TRACKER</span><h2>Revenue records</h2><p>Amounts stay grouped by currency so totals remain comparable.</p></div>
          {data?.can_edit && <button className="primary-button" type="button" onClick={() => setShowForm((value) => !value)}><Plus size={15} />{showForm ? "Close form" : "Add revenue"}</button>}
        </div>
        {showForm && <form className="m3-form" onSubmit={submit}>
          <label className="m3-field m3-field-wide"><span>Description</span><input name="description" value={form.description} onChange={updateForm} placeholder="e.g. June skincare partnership" required minLength={2} maxLength={180} /></label>
          <label className="m3-field"><span>Income source</span><select name="source" value={form.source} onChange={updateForm}>{sourceOptions.map(([value, label]) => <option value={value} key={value}>{label}</option>)}</select></label>
          <label className="m3-field"><span>Amount</span><input type="number" name="amount" value={form.amount} onChange={updateForm} min="0.01" step="0.01" required /></label>
          <label className="m3-field"><span>Currency</span><select name="currency" value={form.currency} onChange={updateForm}>{[...new Set([...currencyOptions, ...(data?.currencies || [])])].map((item) => <option key={item}>{item}</option>)}</select></label>
          <label className="m3-field"><span>Status</span><select name="status" value={form.status} onChange={updateForm}><option value="expected">Expected</option><option value="received">Received</option></select></label>
          <label className="m3-field"><span>Partner</span><input name="partner_name" value={form.partner_name} onChange={updateForm} maxLength={160} /></label>
          <label className="m3-field"><span>Campaign</span><input name="campaign_name" value={form.campaign_name} onChange={updateForm} maxLength={160} /></label>
          <label className="m3-field"><span>Expected date</span><input type="date" name="expected_on" value={form.expected_on} onChange={updateForm} /></label>
          {form.status === "received" && <label className="m3-field"><span>Received date</span><input type="date" name="received_on" value={form.received_on} onChange={updateForm} /></label>}
          <div className="m3-form-actions"><button className="primary-button" disabled={saving}>{saving ? "Saving…" : "Save record"}</button></div>
        </form>}
        {(data?.records || []).length === 0 ? <div className="m3-empty-state"><WalletCards size={22} /><strong>No revenue records in {data?.currency || currency}</strong><span>{isMarketing ? "Add a payment to start tracking campaign income." : "Add a payment to start tracking creator income."}</span></div> : (
          <div className="m3-table-wrap"><table className="m3-table"><thead><tr><th>DESCRIPTION</th><th>SOURCE</th><th>PARTNER / CAMPAIGN</th><th>AMOUNT</th><th>DATE</th><th>STATUS</th>{data?.can_edit && <th />}</tr></thead><tbody>
            {data.records.map((record) => <tr key={record.id}>
              <td><strong>{record.description}</strong></td>
              <td>{sourceOptions.find(([value]) => value === record.source)?.[1] || record.source}</td>
              <td>{[record.partner_name, record.campaign_name].filter(Boolean).join(" · ") || "—"}</td>
              <td className="table-number">{money(record.amount, record.currency)}</td>
              <td>{record.status === "received" ? displayDate(record.received_on) : displayDate(record.expected_on)}</td>
              <td><span className={`m3-status m3-status-${record.status}`}>{record.status}</span></td>
              {data.can_edit && <td className="m3-row-actions">{record.status !== "received" && <button type="button" onClick={() => markReceived(record)} aria-label={`Mark ${record.description} received`} title="Mark received"><Check size={15} /></button>}<button type="button" onClick={() => removeRecord(record)} aria-label={`Delete ${record.description}`} title="Delete record"><Trash2 size={15} /></button></td>}
            </tr>)}
          </tbody></table></div>
        )}
      </section>

      {isMarketing && Number(data?.shared_record_count) > 0 && <section className="panel m3-records-panel shared-revenue-panel">
        <div className="panel-heading m3-section-heading"><div><span className="eyebrow">CREATOR-SHARED REVENUE</span><h2>Shared creator revenue</h2><p>Read-only records shown in each creator’s original currency.</p></div><span className="tiny-sticker">{data.shared_record_count} records</span></div>
        <div className="m3-table-wrap"><table className="m3-table"><thead><tr><th>CREATOR WORKSPACE</th><th>DESCRIPTION</th><th>SOURCE</th><th>CAMPAIGN</th><th>AMOUNT</th><th>DATE</th><th>STATUS</th></tr></thead><tbody>{data.shared_records.map((record) => <tr key={`shared-${record.id}`}><td><strong>{record.creator_workspace_name}</strong></td><td>{record.description}</td><td>{sourceOptions.find(([value]) => value === record.source)?.[1] || record.source}</td><td>{record.campaign_name || "—"}</td><td className="table-number">{money(record.amount, record.currency)}</td><td>{record.status === "received" ? displayDate(record.received_on) : displayDate(record.expected_on)}</td><td><span className={`m3-status m3-status-${record.status}`}>{record.status}</span></td></tr>)}</tbody></table></div>
      </section>}
    </div>
  );
}
