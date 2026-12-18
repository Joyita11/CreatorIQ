import { Check, Copy, Plus, RefreshCw, ShieldCheck, Trash2, Users } from "lucide-react";
import { useEffect, useState } from "react";
import { api } from "../api";
import { useAuth } from "../auth/AuthContext";

const workspaceLabels = { creator: "Creator", agency: "Agency", marketing: "Marketing team" };
const memberRoleLabels = { owner: "Owner", manager: "Manager", analyst: "Analyst" };

export default function WorkspacePage() {
  const { user, activeWorkspace, activeWorkspaceId, selectWorkspace, refreshUser } = useAuth();
  const [access, setAccess] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);
  const [busyMember, setBusyMember] = useState(null);
  const [invite, setInvite] = useState({ email: "", purpose: "team_member", member_role: "analyst", can_sync: false, can_view_revenue: false });
  const [inviteCode, setInviteCode] = useState("");
  const [targetWorkspaces, setTargetWorkspaces] = useState([]);
  const [targetMessage, setTargetMessage] = useState("");
  const [findingTargets, setFindingTargets] = useState(false);
  const [acceptCode, setAcceptCode] = useState("");
  const [approveSync, setApproveSync] = useState(false);
  const [approveRevenue, setApproveRevenue] = useState(true);
  const [workspaceName, setWorkspaceName] = useState(activeWorkspace?.name || "");
  const [newWorkspace, setNewWorkspace] = useState({ name: "", workspace_type: "creator" });

  const canManage = ["owner", "manager"].includes(activeWorkspace?.membership_role);
  const isCreator = activeWorkspace?.workspace_type === "creator";
  const isMarketing = activeWorkspace?.workspace_type === "marketing";
  const isAdmin = user?.role === "admin";
  const canShareRevenue = isMarketing || (isCreator && targetWorkspaces.some((workspace) => workspace.id === invite.recipient_workspace_id && workspace.workspace_type === "marketing"));

  async function loadAccess() {
    setLoading(true);
    setError("");
    try {
      setAccess(await api.workspaceAccess());
    } catch (loadError) {
      setError(loadError.message);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    setWorkspaceName(activeWorkspace?.name || "");
    setInvite((current) => ({ ...current, purpose: "team_member", can_sync: false, can_view_revenue: false }));
    setApproveRevenue(true);
    setInviteCode("");
    setTargetWorkspaces([]);
    setTargetMessage("");
    loadAccess();
  }, [activeWorkspaceId]);

  async function saveWorkspace(event) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      await api.renameWorkspace(workspaceName);
      await refreshUser();
      setNotice("Workspace name saved.");
      await loadAccess();
    } catch (saveError) {
      setError(saveError.message);
    } finally {
      setBusy(false);
    }
  }

  async function createInvitation(event) {
    event.preventDefault();
    setBusy(true);
    setError("");
    setNotice("");
    setInviteCode("");
    try {
      const result = await api.createWorkspaceInvitation(invite);
      setInviteCode(result.code);
      setNotice(`Invitation code created for ${result.email}. It expires in seven days.`);
      setInvite((current) => ({ ...current, email: "", purpose: "team_member", recipient_workspace_id: null, can_sync: false, can_view_revenue: false }));
      setTargetWorkspaces([]);
      setTargetMessage("");
      await loadAccess();
    } catch (inviteError) {
      setError(inviteError.message);
    } finally {
      setBusy(false);
    }
  }

  async function findInvitationTargets() {
    setTargetMessage("");
    setTargetWorkspaces([]);
    setInvite((current) => ({ ...current, recipient_workspace_id: null }));
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(invite.email.trim())) {
      setTargetMessage("Enter the email address for an existing organization account first.");
      return;
    }
    setFindingTargets(true);
    try {
      const result = await api.invitationTargets(invite.email.trim());
      setTargetWorkspaces(result.workspaces || []);
      setTargetMessage(result.workspaces?.length ? "Choose the exact organization workspace that should receive access." : "No agency or marketing workspace was found for that email. Ask the organization to create an account first.");
    } catch (lookupError) {
      setTargetMessage(lookupError.message);
    } finally {
      setFindingTargets(false);
    }
  }

  async function acceptInvitation(event) {
    event.preventDefault();
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const result = await api.acceptWorkspaceInvitation(acceptCode, approveSync, approveRevenue);
      setNotice(`Invitation accepted. ${result.workspace_type === "creator" ? "Creator" : result.workspace_type === "agency" ? "Agency" : "Marketing"} workspace access is now active.`);
      setAcceptCode("");
      await refreshUser();
      selectWorkspace(result.workspace_id);
      await loadAccess();
    } catch (acceptError) {
      setError(acceptError.message);
    } finally {
      setBusy(false);
    }
  }

  async function addWorkspace(event) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      const created = await api.createWorkspace(newWorkspace);
      await refreshUser();
      selectWorkspace(created.id);
      setNewWorkspace((current) => ({ ...current, name: "" }));
      setNotice(`${workspaceLabels[created.workspace_type]} workspace created.`);
    } catch (createError) {
      setError(createError.message);
    } finally {
      setBusy(false);
    }
  }

  async function revokeAccess(grantId) {
    if (!window.confirm("Remove this workspace's access to creator analytics?")) return;
    setBusy(true);
    setError("");
    try {
      await api.revokeWorkspaceAccess(grantId);
      setNotice("Workspace access removed.");
      await loadAccess();
    } catch (revokeError) {
      setError(revokeError.message);
    } finally {
      setBusy(false);
    }
  }

  async function updateRevenueSharing(grant, value) {
    setBusy(true);
    setError("");
    try {
      await api.updateRevenueSharing(grant.id, value);
      setAccess((current) => ({
        ...current,
        creator_access: current.creator_access.map((item) => item.id === grant.id ? { ...item, can_view_revenue: value } : item),
      }));
      setNotice(value ? `Revenue sharing enabled for ${grant.workspace_name}.` : `Revenue sharing disabled for ${grant.workspace_name}.`);
    } catch (permissionError) {
      setError(permissionError.message);
      await loadAccess();
    } finally {
      setBusy(false);
    }
  }

  async function removeMember(member) {
    if (!window.confirm(`Remove ${member.full_name} from this workspace?`)) return;
    setBusy(true);
    setError("");
    try {
      await api.removeWorkspaceMember(member.id);
      setNotice(`${member.full_name} was removed from this workspace.`);
      await loadAccess();
    } catch (removeError) {
      setError(removeError.message);
    } finally {
      setBusy(false);
    }
  }

  async function changeMemberRole(member, role) {
    setBusyMember(member.id);
    setError("");
    try {
      await api.updateWorkspaceMemberRole(member.id, role);
      setAccess((current) => ({
        ...current,
        members: current.members.map((item) => item.id === member.id ? { ...item, role } : item),
      }));
      setNotice(`${member.full_name}'s workspace role is now ${memberRoleLabels[role]}.`);
    } catch (roleError) {
      setError(roleError.message);
      await loadAccess();
    } finally {
      setBusyMember(null);
    }
  }

  async function copyInviteCode() {
    try {
      await navigator.clipboard.writeText(inviteCode);
      setNotice("Invitation code copied. Send it to the invited person through your usual channel.");
    } catch {
      setNotice("Copy the invitation code below and send it to the invited person through your usual channel.");
    }
  }

  const grantAction = isCreator ? "Share creator analytics" : "Request creator access";
  const invitePurpose = isCreator ? "creator_share" : "creator_access";

  return (
    <div className="workspace-page">
      <div className="page-heading settings-heading">
        <div><div className="eyebrow page-kicker">COLLABORATION</div><h1>Team & access</h1><p>{isCreator ? "Choose which agency or marketing workspace can view your connected channel analytics." : isMarketing ? "Invite creators to share approved channel analytics for your brand and campaign work." : "Build a creator portfolio from the channels creators have chosen to share with your agency."}</p></div>
      </div>
      {error && <div className="form-error" role="alert">{error}</div>}
      {notice && <div className="form-success" role="status"><Check size={16} />{notice}</div>}

      <section className="workspace-summary panel">
        <span className="workspace-summary-icon"><Users size={20} /></span>
        <div className="workspace-summary-copy"><span className="eyebrow">ACTIVE WORKSPACE</span><h2>{activeWorkspace?.name || "Workspace"}</h2><p>{workspaceLabels[activeWorkspace?.workspace_type] || "Workspace"} · {memberRoleLabels[activeWorkspace?.membership_role] || "Member"}{isAdmin ? " · Platform administrator" : ""}</p></div>
        <label className="workspace-summary-switch"><span>Switch workspace</span><select value={activeWorkspaceId} onChange={(event) => selectWorkspace(event.target.value)} aria-label="Switch workspace">{(user?.workspaces || []).map((workspace) => <option key={workspace.id} value={workspace.id}>{workspace.name}</option>)}</select></label>
        <span className="workspace-secure"><ShieldCheck size={15} /> Scoped access</span>
      </section>

      <div className="workspace-page-grid">
        <section className="settings-card panel">
          <div className="settings-card-heading"><div><h2>{isCreator ? "Share with an agency or marketing team" : isMarketing ? "Invite a creator to campaign planning" : "Invite a creator to your portfolio"}</h2><p>{isCreator ? "Choose a specific workspace. Analytics stay read-only unless you also allow that team to sync." : isMarketing ? "Ask a creator to share their workspace. They approve access, then you can use approved posts in campaign groups." : "Ask a creator to share their workspace with your organization. They approve access from their creator workspace."}</p></div></div>
          {!canManage && <div className="workspace-readonly-note">A workspace owner or manager can send invitations and change access.</div>}
          <form className="settings-form" onSubmit={createInvitation}>
            <label className="field-label">Their account email<input type="email" required value={invite.email} onChange={(event) => { setInvite((current) => ({ ...current, email: event.target.value, recipient_workspace_id: null })); setTargetWorkspaces([]); setTargetMessage(""); }} placeholder="person@example.com" /></label>
            <div className="workspace-invite-options">
              <label className="field-label">Invitation type<select value={invite.purpose} onChange={(event) => { setInvite((current) => ({ ...current, purpose: event.target.value, recipient_workspace_id: null, can_sync: false, can_view_revenue: isMarketing && event.target.value === "creator_access" })); setTargetWorkspaces([]); setTargetMessage(""); }} disabled={!canManage}>
                <option value="team_member">Add a teammate</option><option value={invitePurpose} disabled={isCreator && activeWorkspace?.membership_role !== "owner"}>{grantAction}</option>
              </select></label>
              {invite.purpose === "team_member" ? <label className="field-label">Workspace role<select value={invite.member_role} onChange={(event) => setInvite((current) => ({ ...current, member_role: event.target.value }))} disabled={!canManage}><option value="manager">Manager</option><option value="analyst">Analyst (read-only)</option></select></label> : <div className="workspace-share-permissions">
                <label className="workspace-checkbox"><input type="checkbox" checked={invite.can_sync} onChange={(event) => setInvite((current) => ({ ...current, can_sync: event.target.checked }))} disabled={!canManage} /><span>{isCreator ? "Allow this team to sync shared channel data" : "Request permission to sync (creator must approve)"}</span></label>
                {canShareRevenue && <label className="workspace-checkbox"><input type="checkbox" checked={invite.can_view_revenue} onChange={(event) => setInvite((current) => ({ ...current, can_view_revenue: event.target.checked }))} disabled={!canManage || (isCreator && activeWorkspace?.membership_role !== "owner")} /><span>{isCreator ? "Share my revenue records with this marketing team" : "Request creator revenue access (creator must approve)"}</span></label>}
              </div>}
            </div>
            {invite.purpose === "creator_share" && <div className="workspace-target-picker"><button className="secondary-button" type="button" onClick={findInvitationTargets} disabled={!canManage || findingTargets}>{findingTargets ? "Finding workspaces…" : "Find their organization workspace"}</button>{targetWorkspaces.length > 0 && <label className="field-label">Share with<select required value={invite.recipient_workspace_id || ""} onChange={(event) => { const target = targetWorkspaces.find((workspace) => workspace.id === Number(event.target.value)); setInvite((current) => ({ ...current, recipient_workspace_id: target?.id || null, can_view_revenue: target?.workspace_type === "marketing" })); }}><option value="">Choose an organization</option>{targetWorkspaces.map((workspace) => <option key={workspace.id} value={workspace.id}>{workspace.name} · {workspaceLabels[workspace.workspace_type]}</option>)}</select></label>}{targetMessage && <small>{targetMessage}</small>}</div>}
            <button className="primary-button" type="submit" disabled={!canManage || busy || (invite.purpose === "creator_share" && !invite.recipient_workspace_id)}><Plus size={16} />{busy ? "Working…" : "Create invitation code"}</button>
          </form>
          {inviteCode && <div className="invitation-code-box"><div><strong>One-time invitation code</strong><small>It is shown once. The invited person signs in, switches to the matching workspace, then enters it below.</small></div><code>{inviteCode}</code><button className="secondary-button" type="button" onClick={copyInviteCode}><Copy size={15} />Copy code</button></div>}
        </section>

        <section className="settings-card panel">
          <div className="settings-card-heading"><div><h2>Accept an invitation</h2><p>Use the code sent to your account email. Switch to your creator workspace to approve a request, or your agency/marketing workspace to accept a creator share.</p></div></div>
          <form className="settings-form" onSubmit={acceptInvitation}>
            <label className="field-label">Invitation code<input value={acceptCode} onChange={(event) => setAcceptCode(event.target.value)} placeholder="Paste the one-time code" required minLength={20} /></label>
            {isCreator && <div className="workspace-share-permissions"><label className="workspace-checkbox"><input type="checkbox" checked={approveSync} onChange={(event) => setApproveSync(event.target.checked)} /><span>Approve the requesting agency/marketing workspace to sync my connected channels</span></label><label className="workspace-checkbox"><input type="checkbox" checked={approveRevenue} onChange={(event) => setApproveRevenue(event.target.checked)} /><span>Approve creator revenue sharing if they requested it</span></label></div>}
            <button className="secondary-button" type="submit" disabled={busy}><Check size={15} />Accept invitation</button>
          </form>
        </section>
      </div>

      <section className="settings-card panel workspace-access-card">
        <div className="settings-card-heading"><div><h2>{isCreator ? "Teams with creator access" : isMarketing ? "Creators available for campaigns" : "Shared creator portfolio"}</h2><p>{isCreator ? "Revoke access whenever a collaboration ends." : isMarketing ? "Only creator workspaces shared with your marketing team appear in campaign planning." : "Only creator workspaces shared with your agency appear in portfolio analytics."}</p></div><button className="icon-button" type="button" onClick={loadAccess} aria-label="Refresh access list"><RefreshCw size={16} /></button></div>
        {loading ? <div className="integration-loading"><span className="loader" />Loading workspace access…</div> : access?.creator_access?.length ? <div className="workspace-access-list">{access.creator_access.map((grant) => <article className="workspace-access-row" key={grant.id}><div className="workspace-access-avatar">{grant.workspace_type === "agency" ? "A" : grant.workspace_type === "marketing" ? "M" : "C"}</div><div className="workspace-access-copy"><strong>{grant.workspace_name}</strong><span>{workspaceLabels[grant.workspace_type]} · Analytics {grant.can_view_analytics ? "enabled" : "off"} · Sync {grant.can_sync ? "allowed" : "not allowed"} · Revenue {grant.can_view_revenue ? "shared" : "private"}</span></div>{grant.can_manage_revenue && <label className="workspace-inline-permission"><input type="checkbox" checked={grant.can_view_revenue} onChange={(event) => updateRevenueSharing(grant, event.target.checked)} disabled={busy} /><span>Share revenue</span></label>}{grant.can_revoke && <button className="icon-button danger-icon" type="button" onClick={() => revokeAccess(grant.id)} disabled={busy} title="Revoke access" aria-label="Revoke workspace access"><Trash2 size={16} /></button>}</article>)}</div> : <div className="workspace-empty">No external workspace access yet. Invitations require both sides to accept.</div>}
      </section>

      <section className="settings-card panel workspace-access-card">
        <div className="settings-card-heading"><div><h2>Workspace teammates</h2><p>Owners and managers can manage access and permitted syncs. Analysts can view workspace analytics. Platform administrators are managed separately.</p></div></div>
        {loading ? <div className="integration-loading"><span className="loader" />Loading teammates…</div> : <div className="workspace-member-list">{(access?.members || []).map((member) => <article className="workspace-member-row" key={member.id}><div className="avatar avatar-small">{member.full_name.split(" ").map((part) => part[0]).slice(0, 2).join("").toUpperCase()}</div><div className="workspace-access-copy"><strong>{member.full_name}{member.user_id === user?.id ? " (you)" : ""}</strong><span>{member.email}</span></div>{canManage && member.user_id !== user?.id && !member.is_owner && !(activeWorkspace?.membership_role === "manager" && member.role === "manager") ? <><select className="workspace-role-select" value={member.role} disabled={busyMember === member.id} onChange={(event) => changeMemberRole(member, event.target.value)} aria-label={`Workspace role for ${member.full_name}`}>{activeWorkspace?.membership_role === "owner" && <option value="manager">Manager</option>}<option value="analyst">Analyst</option></select><button className="icon-button danger-icon" type="button" onClick={() => removeMember(member)} disabled={busy} title="Remove member" aria-label={`Remove ${member.full_name}`}><Trash2 size={16} /></button></> : <span className="status-pill status-active">{memberRoleLabels[member.role] || member.role}</span>}</article>)}</div>}
        {!!access?.pending_invitations?.length && <div className="workspace-pending"><strong>Pending invitations</strong>{access.pending_invitations.map((pending) => <div key={pending.id}><span>{pending.email}</span><small>{pending.purpose.replaceAll("_", " ")} · expires {new Date(pending.expires_at).toLocaleDateString()}</small></div>)}</div>}
      </section>

      <div className="workspace-page-grid">
        <section className="settings-card panel">
          <div className="settings-card-heading"><div><h2>Workspace details</h2><p>Rename this workspace. Its type and owner stay attached to its access rules.</p></div></div>
          <form className="settings-form" onSubmit={saveWorkspace}><label className="field-label">Workspace name<input value={workspaceName} onChange={(event) => setWorkspaceName(event.target.value)} required minLength={2} maxLength={160} /></label><button className="secondary-button" type="submit" disabled={!canManage || busy}>Save name</button></form>
        </section>
        <section className="settings-card panel">
          <div className="settings-card-heading"><div><h2>Add another workspace</h2><p>A person can own a creator space and also join an agency or marketing team.</p></div></div>
          <form className="settings-form" onSubmit={addWorkspace}><label className="field-label">Workspace name<input value={newWorkspace.name} onChange={(event) => setNewWorkspace((current) => ({ ...current, name: event.target.value }))} required minLength={2} maxLength={160} placeholder="e.g. North Star Creators" /></label><label className="field-label">Workspace type<select value={newWorkspace.workspace_type} onChange={(event) => setNewWorkspace((current) => ({ ...current, workspace_type: event.target.value }))}><option value="creator">Creator</option><option value="agency">Influencer agency</option><option value="marketing">Marketing team</option></select></label><button className="secondary-button" type="submit" disabled={busy}><Plus size={15} />Create workspace</button></form>
        </section>
      </div>

      <div className="workspace-permission-note"><ShieldCheck size={16} /><span>Platform administrator access manages accounts. It does not automatically expose creators’ social tokens or analytics; those remain protected by workspace sharing.</span></div>
    </div>
  );
}
