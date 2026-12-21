import { Check, ExternalLink, Link2, Play, RefreshCw, Save, Unlink, UserRound } from "lucide-react";
import { useEffect, useState } from "react";
import { api } from "../api";
import { useAuth } from "../auth/AuthContext";
import { formatDateTime, formatNumber } from "../components/AnalyticsComponents";

export default function SettingsPage() {
  const { user, activeWorkspace, activeWorkspaceId, refreshUser } = useAuth();
  const [form, setForm] = useState({ full_name: "", handle: "", niche: "", bio: "", timezone: "UTC" });
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [integrations, setIntegrations] = useState(null);
  const [integrationError, setIntegrationError] = useState("");
  const [integrationMessage, setIntegrationMessage] = useState("");
  const [instagramFeedback, setInstagramFeedback] = useState("");
  const [busyAccount, setBusyAccount] = useState(null);
  const canConnectChannels = activeWorkspace?.workspace_type === "creator" && ["owner", "manager"].includes(activeWorkspace?.membership_role);
  const isMarketingWorkspace = activeWorkspace?.workspace_type === "marketing";
  const isAdmin = user?.role === "admin";
  const hasCreatorProfile = !isAdmin && activeWorkspace?.workspace_type === "creator";

  async function loadIntegrations() {
    setIntegrationError("");
    try {
      setIntegrations(await api.integrationStatus());
    } catch (loadError) {
      setIntegrationError(loadError.message);
    }
  }

  useEffect(() => {
    setForm({
      full_name: user?.full_name || "",
      handle: user?.creator_profile?.handle || "",
      niche: user?.creator_profile?.niche || "",
      bio: user?.creator_profile?.bio || "",
      timezone: user?.creator_profile?.timezone || "UTC",
    });
  }, [user]);

  useEffect(() => { if (!isAdmin) loadIntegrations(); }, [activeWorkspaceId, isAdmin]);

  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    const provider = ["youtube", "linkedin", "meta"].find((name) => params.has(name));
    const result = provider ? params.get(provider) : null;
    if (result === "connected") setIntegrationMessage(`${provider === "meta" ? "Meta accounts" : provider === "linkedin" ? "LinkedIn" : "YouTube"} connected. Sync the account to import available metrics.`);
    if (result === "no_accounts") {
      const platform = params.get("platform");
      const pages = params.get("pages");
      const selectedPages = params.get("selected_pages");
      const selectedInstagrams = params.get("selected_instagrams");
      const grantedScopes = params.get("granted_scopes");
      const instagramFound = params.get("instagram_found");
      const lookupError = params.get("lookup_error");
      if (platform === "instagram") {
        const pageSummary = pages == null ? "" : ` Meta returned ${pages} managed Page(s).`;
        const selectedSummary = selectedPages == null && selectedInstagrams == null ? "" : ` The token includes ${selectedPages || 0} selected Page ID(s) and ${selectedInstagrams || 0} selected Instagram ID(s).`;
        const scopeSummary = grantedScopes ? ` Granted permissions: ${grantedScopes}.` : "";
        const accountSummary = instagramFound === "false" ? " It did not return a linked Instagram account." : "";
        const errorSummary = lookupError ? ` Meta's response: ${lookupError}` : "";
        const message = `Facebook authorization completed, but Instagram was not saved.${pageSummary}${selectedSummary}${scopeSummary}${accountSummary}${errorSummary}`;
        setIntegrationError(message);
        setInstagramFeedback(message);
      } else {
        setIntegrationError("Facebook authorization completed, but Meta returned no managed Pages. Confirm that this Facebook profile has Page access, then reconnect.");
      }
    }
    if (result === "error") {
      const reason = params.get("reason");
      const detail = params.get("detail");
      const label = provider === "meta" ? "Meta" : provider === "linkedin" ? "LinkedIn" : "YouTube";
      const message = reason === "access_denied" && provider === "youtube"
        ? "Google did not authorize this account. If the OAuth app is in Testing, add this Google account under Google Auth Platform → Audience → Test users, then retry."
        : reason === "access_denied"
          ? `${label} access was cancelled. You can connect whenever you’re ready.`
          : detail ? `${label} connection failed: ${detail}` : `${label} could not complete the connection. Check its developer app setup and try again.`;
      setIntegrationError(message);
      if (provider === "meta" && params.get("platform") === "instagram") setInstagramFeedback(message);
    }
    if (result) window.history.replaceState({}, "", window.location.pathname + window.location.hash);
  }, []);

  function updateField(event) {
    setForm((current) => ({ ...current, [event.target.name]: event.target.value }));
    setMessage("");
  }

  async function saveProfile(event) {
    event.preventDefault();
    setSaving(true);
    setError("");
    setMessage("");
    try {
      await api.updateProfile(isAdmin ? { full_name: form.full_name } : form);
      await refreshUser();
      setMessage("Your profile has been saved.");
    } catch (saveError) {
      setError(saveError.message);
    } finally {
      setSaving(false);
    }
  }

  async function connectYoutube() {
    setBusyAccount("connect");
    setIntegrationError("");
    setIntegrationMessage("");
    try {
      const result = await api.youtubeConnectUrl();
      window.location.assign(result.url);
    } catch (connectError) {
      setIntegrationError(connectError.message);
      setBusyAccount(null);
    }
  }

  async function connectProvider(provider, platform) {
    setBusyAccount(`connect-${provider}`);
    setIntegrationError("");
    setIntegrationMessage("");
    try {
      const result = await api.connectProvider(provider, platform);
      window.location.assign(result.url);
    } catch (connectError) {
      setIntegrationError(connectError.message);
      setBusyAccount(null);
    }
  }

  async function syncYoutube(account) {
    setBusyAccount(account.id);
    setIntegrationError("");
    setIntegrationMessage("");
    try {
      const result = account.platform === "youtube"
        ? await api.syncYoutube(account.id, 30)
        : await api.syncProviderAccount(account.id);
      const suffix = account.platform === "youtube" ? ` across ${result.range_days} days` : " using current provider counters";
      const warningText = result.warnings?.length ? ` Notes: ${result.warnings.join(" ")}` : "";
      setIntegrationMessage(result.notice || `Sync ${result.status}: ${formatNumber(result.content_count, false)} posts checked${suffix}.${warningText}`);
      await loadIntegrations();
    } catch (syncError) {
      setIntegrationError(syncError.message);
    } finally {
      setBusyAccount(null);
    }
  }

  async function disconnectYoutube(account) {
    const label = account.platform[0].toUpperCase() + account.platform.slice(1);
    const confirmed = window.confirm(`Disconnect this ${label} account and delete its synced analytics from CreatorIQ?`);
    if (!confirmed) return;
    setBusyAccount(account.id);
    setIntegrationError("");
    try {
      if (account.platform === "youtube") await api.disconnectYoutube(account.id);
      else await api.disconnectProviderAccount(account.id);
      setIntegrationMessage(`${label} is disconnected and its synced analytics were removed.`);
      await loadIntegrations();
    } catch (disconnectError) {
      setIntegrationError(disconnectError.message);
    } finally {
      setBusyAccount(null);
    }
  }

  return (
    <div className="settings-page">
      <div className="page-heading settings-heading">
        <div><div className="eyebrow page-kicker">{isAdmin ? "ACCOUNT PREFERENCES" : "WORKSPACE PREFERENCES"}</div><h1>Settings</h1><p>{isAdmin ? "Manage your administrator account profile." : "Manage your account and creator profile."}</p></div>
      </div>
      <div className="settings-layout">
        <aside className="settings-nav panel">
          <div className="settings-nav-title">YOUR ACCOUNT</div>
          <div className="settings-nav-item selected"><UserRound size={17} /> Profile</div>
          {!isAdmin && <a className="settings-nav-item" href="#connections"><Link2 size={16} /> Connected accounts</a>}
          {!isAdmin && <div className="settings-nav-item disabled-setting">Notifications <span>Later</span></div>}
        </aside>
        <div className="settings-main-stack">
        <section className="settings-card panel">
          <div className="settings-card-heading"><div><h2>{isAdmin ? "Account profile" : hasCreatorProfile ? "Creator profile" : isMarketingWorkspace ? "Marketing profile" : "Agency profile"}</h2><p>{isAdmin ? "Update the name and time zone used for your administrator account." : hasCreatorProfile ? "This information helps organize your creator workspace." : "These details belong to your user account; they do not change the organization workspace."}</p></div><div className="profile-large-avatar">{user?.full_name?.charAt(0)?.toUpperCase() || "C"}</div></div>
          {error && <div className="form-error" role="alert">{error}</div>}
          {message && <div className="form-success" role="status"><Check size={16} />{message}</div>}
          <form className="settings-form" onSubmit={saveProfile}>
            <label className="field-label">Full name<input name="full_name" value={form.full_name} onChange={updateField} required minLength={2} maxLength={120} /></label>
            <label className="field-label">Email address<input value={user?.email || ""} readOnly disabled /></label>
            {hasCreatorProfile && <div className="field-row">
              <label className="field-label">Creator handle<input name="handle" value={form.handle} onChange={updateField} placeholder="@yourhandle" maxLength={80} /></label>
              <label className="field-label">Content niche<input name="niche" value={form.niche} onChange={updateField} placeholder="e.g. Food, travel, education" maxLength={80} /></label>
            </div>}
            {hasCreatorProfile && <label className="field-label">Short bio<textarea name="bio" value={form.bio} onChange={updateField} placeholder="A few words about your creator work" rows={4} maxLength={1000} /></label>}
            {!isAdmin && <label className="field-label">Time zone<select name="timezone" value={form.timezone} onChange={updateField}><option value="UTC">UTC</option><option value="Asia/Kolkata">Asia/Kolkata</option><option value="America/Los_Angeles">America/Los_Angeles</option><option value="America/New_York">America/New_York</option><option value="Europe/London">Europe/London</option></select></label>}
            <div className="settings-form-footer"><span>Account type: <strong>{user?.role}</strong>{!isAdmin && <> · Workspace membership: <strong>{activeWorkspace?.membership_role}</strong></>}</span><button className="primary-button" type="submit" disabled={saving}><Save size={16} />{saving ? "Saving…" : "Save changes"}</button></div>
          </form>
        </section>
        {!isAdmin && <>
        <section className="settings-card panel integration-settings-card" id="connections">
          <div className="settings-card-heading"><div><h2>{canConnectChannels ? "Connected channels" : isMarketingWorkspace ? "Campaign source channels" : "Shared creator channels"}</h2><p>{canConnectChannels ? "Authorize CreatorIQ to read creator analytics. Provider credentials stay on the backend; your social passwords are never shared with this app." : isMarketingWorkspace ? "Creators approve which channel analytics your team can view. Add posts from any shared, synced channel to campaigns; each platform keeps its own metric basis." : "Channels appear here only after a creator shares their workspace. Sync and disconnect actions depend on the permissions they grant."}</p></div><div className="connection-illustration"><Play size={21} /></div></div>
          {integrationError && <div className="form-error" role="alert">{integrationError}</div>}
          {integrationMessage && <div className="form-success" role="status"><Check size={16} />{integrationMessage}</div>}
          {!integrations ? <div className="integration-loading"><span className="loader" /> Checking channel connections…</div> : <>
             <div className="provider-grid">
               {[
                 { key: "youtube", title: "YouTube", glyph: "▶", configured: integrations.providers?.youtube ?? integrations.youtube_configured, route: "youtube", detail: "YouTube Analytics and daily reach reports", env: ["YOUTUBE_CLIENT_ID", "YOUTUBE_CLIENT_SECRET"], callback: integrations.redirect_uris?.youtube },
                 { key: "instagram", title: "Instagram", glyph: "◎", configured: integrations.providers?.instagram, route: "meta", detail: "Instagram Professional accounts linked to a Facebook Page", env: ["META_APP_ID", "META_APP_SECRET"], callback: integrations.redirect_uris?.instagram },
                 { key: "facebook", title: "Facebook Pages", glyph: "f", configured: integrations.providers?.facebook, route: "meta", detail: "Facebook Pages managed by your Meta account", env: ["META_APP_ID", "META_APP_SECRET"], callback: integrations.redirect_uris?.facebook },
                 { key: "linkedin", title: "LinkedIn", glyph: "in", configured: integrations.providers?.linkedin, route: "linkedin", detail: "Member profile; post analytics require restricted LinkedIn access", env: ["LINKEDIN_CLIENT_ID", "LINKEDIN_CLIENT_SECRET"], callback: integrations.redirect_uris?.linkedin },
               ].map((provider) => {
                 const accounts = integrations.accounts.filter((account) => account.platform === provider.key);
                 return <article className="integration-provider-card" key={provider.key}>
                   <div className="provider-heading"><span className="provider-logo provider-logo-multi">{provider.glyph}</span><div><strong>{provider.title}</strong><small>{provider.detail}</small></div><span className={provider.configured ? "provider-ready" : "provider-setup-needed"}>{provider.configured ? "READY" : "SETUP"}</span></div>
                   {provider.key === "instagram" && instagramFeedback && <div className="form-error" role="alert">{instagramFeedback}</div>}
                   {accounts.length ? <div className="connected-account-list">{accounts.map((account) => <div className="connected-account-row" key={account.id}>
                     <div className="connected-avatar">{account.avatar_url ? <img src={account.avatar_url} alt="" /> : <span>{provider.glyph}</span>}</div><div className="connected-account-copy"><strong>{account.display_name}</strong><span>{account.handle || provider.title} · {account.last_synced_at ? `Synced ${formatDateTime(account.last_synced_at)}` : "Never synced"}</span></div>
                     <button className="secondary-button compact-action" type="button" onClick={() => syncYoutube(account)} disabled={!account.can_sync || busyAccount === account.id} title={account.can_sync ? "Sync permitted channel data" : "The creator has not allowed this workspace to sync"}><RefreshCw size={14} className={busyAccount === account.id ? "spin-icon" : ""} />{busyAccount === account.id ? "Syncing…" : account.can_sync ? "Sync now" : "Read only"}</button>
                     {account.can_disconnect && <button className="icon-button disconnect-action" type="button" title={`Disconnect ${provider.title}`} aria-label={`Disconnect ${provider.title}`} onClick={() => disconnectYoutube(account)} disabled={busyAccount === account.id}><Unlink size={15} /></button>}
                   </div>)}</div> : canConnectChannels ? <div className="connect-youtube-prompt"><div><strong>{provider.configured ? `Connect your ${provider.title}` : "Add provider credentials"}</strong><p>{provider.configured ? "Authorize read-only access to import recent content and metrics." : `Set ${provider.env.join(" and ")} in the Render API service under Environment, then redeploy.`}</p></div><button className="primary-button" type="button" onClick={() => provider.key === "youtube" ? connectYoutube() : connectProvider(provider.route, provider.route === "meta" ? provider.key : undefined)} disabled={!provider.configured || busyAccount === (provider.key === "youtube" ? "connect" : `connect-${provider.route}`)}>{typeof busyAccount === "string" && busyAccount.startsWith("connect") ? "Opening…" : `Connect ${provider.title}`}</button></div> : <div className="connect-youtube-prompt"><div><strong>No shared {provider.title} channels</strong><p>Open Team & access to invite a creator or accept their workspace share.</p></div></div>}
                   {!provider.configured && canConnectChannels && <div className="oauth-setup-note"><strong>OAuth redirect URI</strong><code>{provider.callback || "Unavailable from API configuration"}</code><p>Register this exact callback URL in the provider developer console. Add these credentials to the Render API service under <strong>Environment</strong>, then redeploy:</p>{provider.env.map((name) => <code key={name}>{name}=your-app-value</code>)}<small>Keep provider credentials on the backend; do not add them to Vercel.</small></div>}
                 </article>;
               })}
             </div>
          </>}
        </section>
        </>}
        </div>
      </div>
    </div>
  );
}
