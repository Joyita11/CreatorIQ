import { ShieldCheck, Trash2, Users } from "lucide-react";
import { useEffect, useState } from "react";
import { api } from "../api";
import { useAuth } from "../auth/AuthContext";

const roleOptions = ["creator", "agency", "marketing", "admin"];

export default function AdminUsersPage() {
  const { user: currentUser } = useAuth();
  const [users, setUsers] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [savedId, setSavedId] = useState(null);
  const [deletingId, setDeletingId] = useState(null);

  async function loadUsers() {
    setError("");
    try {
      setUsers(await api.users());
    } catch (requestError) {
      setError(requestError.message);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => { loadUsers(); }, []);

  async function changeRole(id, role) {
    setSavedId(null);
    setError("");
    try {
      const updated = await api.updateRole(id, role);
      setUsers((current) => current.map((user) => user.id === id ? updated : user));
      setSavedId(id);
      window.setTimeout(() => setSavedId((current) => current === id ? null : current), 2200);
    } catch (requestError) {
      setError(requestError.message);
      loadUsers();
    }
  }

  async function deleteUser(member) {
    if (member.id === currentUser?.id) return;
    const confirmed = window.confirm(
      `Permanently delete ${member.full_name} (${member.email})? This also removes their owned workspaces, connected social accounts and tokens, synced analytics, memberships, invitations, and campaigns they created. This cannot be undone.`,
    );
    if (!confirmed) return;

    setError("");
    setDeletingId(member.id);
    try {
      await api.deleteUser(member.id);
      setUsers((current) => current.filter((user) => user.id !== member.id));
    } catch (requestError) {
      setError(requestError.message);
    } finally {
      setDeletingId(null);
    }
  }

  return (
    <div className="admin-page">
      <div className="page-heading settings-heading">
        <div><div className="eyebrow page-kicker">ADMINISTRATION</div><h1>Platform users</h1><p>Review accounts, assign account types, and remove accounts when needed.</p></div>
      </div>
      <section className="panel admin-panel">
        <div className="admin-panel-heading"><div className="admin-heading-icon"><Users size={19} /></div><div><h2>CreatorIQ accounts</h2><p>{users.length} registered {users.length === 1 ? "account" : "accounts"}</p></div><span className="admin-secure"><ShieldCheck size={15} /> Administrator only</span></div>
        {error && <div className="form-error admin-error" role="alert">{error}</div>}
        {loading ? <div className="loading-panel"><span className="loader" /> Loading members…</div> : users.length === 0 ? <div className="empty-state">No accounts yet.</div> : (
          <div className="admin-table-wrap">
            <table className="content-table admin-table">
              <thead><tr><th>ACCOUNT</th><th>ACCOUNT TYPE</th><th>STATUS</th><th>JOINED</th><th>ACTIONS</th></tr></thead>
              <tbody>{users.map((member) => (
                <tr key={member.id}>
                  <td><div className="member-cell"><span className="avatar avatar-small">{member.full_name.split(" ").map((part) => part[0]).slice(0, 2).join("").toUpperCase()}</span><span><strong>{member.full_name}</strong><small>{member.email}</small></span></div></td>
                  <td><select className="role-select" aria-label={"Role for " + member.full_name} value={member.role} disabled={deletingId !== null} onChange={(event) => changeRole(member.id, event.target.value)}>{roleOptions.map((role) => <option key={role} value={role}>{role}</option>)}</select>{savedId === member.id && <span className="role-saved">Saved</span>}</td>
                  <td><span className={"status-pill " + (member.is_active ? "status-active" : "status-inactive")}>{member.is_active ? "Active" : "Inactive"}</span></td>
                  <td className="table-muted">{new Date(member.created_at).toLocaleDateString()}</td>
                  <td><button className="icon-button danger-icon" type="button" onClick={() => deleteUser(member)} disabled={member.id === currentUser?.id || deletingId !== null} title={member.id === currentUser?.id ? "You cannot delete the administrator account you are using" : "Delete account"} aria-label={member.id === currentUser?.id ? "Cannot delete your own account" : `Delete ${member.full_name}`}><Trash2 size={16} /></button></td>
                </tr>
              ))}</tbody>
            </table>
          </div>
        )}
      </section>
      <div className="admin-note"><ShieldCheck size={16} /> Workspace membership is managed in each workspace. Platform administrator status does not grant access to creator analytics or tokens.</div>
    </div>
  );
}
