const API_BASE = import.meta.env.VITE_API_BASE_URL || "/api";

async function request(path, options = {}) {
  const headers = new Headers(options.headers || {});
  headers.set("Accept", "application/json");
  if (options.body) headers.set("Content-Type", "application/json");

  const token = localStorage.getItem("creatoriq_token");
  if (token) {
    headers.set("Authorization", "Bearer " + token);
    const workspaceId = localStorage.getItem("creatoriq_workspace_id");
    if (workspaceId && !path.startsWith("/auth/")) headers.set("X-Workspace-ID", workspaceId);
  }

  let response;
  try {
    response = await fetch(API_BASE + path, { ...options, headers });
  } catch {
    throw new Error("CreatorIQ could not reach its local API route. Keep the frontend running and make sure the backend is running at localhost:8000.");
  }

  const payload = await response.json().catch(() => ({}));
  if (!response.ok) {
    const detail = payload.detail;
    if (!detail && response.status >= 500) {
      throw new Error(`CreatorIQ's backend returned HTTP ${response.status}. Check the backend terminal for the error.`);
    }
    const message = Array.isArray(detail)
      ? detail.map((item) => item.msg).join(" ")
      : detail || "Something went wrong. Please try again.";
    throw new Error(message);
  }
  return payload;
}

async function download(path) {
  const headers = new Headers();
  const token = localStorage.getItem("creatoriq_token");
  if (token) {
    headers.set("Authorization", "Bearer " + token);
    const workspaceId = localStorage.getItem("creatoriq_workspace_id");
    if (workspaceId) headers.set("X-Workspace-ID", workspaceId);
  }
  const response = await fetch(API_BASE + path, { headers });
  if (!response.ok) {
    const payload = await response.json().catch(() => ({}));
    throw new Error(payload.detail || "The report could not be downloaded.");
  }
  return response.blob();
}

export const api = {
  register: (payload) =>
    request("/auth/register", { method: "POST", body: JSON.stringify(payload) }),
  login: (payload) => request("/auth/login", { method: "POST", body: JSON.stringify(payload) }),
  forgotPassword: (email) => request("/auth/forgot-password", { method: "POST", body: JSON.stringify({ email }) }),
  resetPassword: (token, password) => request("/auth/reset-password", { method: "POST", body: JSON.stringify({ token, password }) }),
  me: () => request("/auth/me"),
  dashboard: () => request("/dashboard/overview"),
  analytics: (days = 30) => request("/analytics/overview?days=" + days),
  marketingCampaigns: (days = 30) => request("/campaigns?days=" + days),
  createMarketingCampaign: (payload) => request("/campaigns", { method: "POST", body: JSON.stringify(payload) }),
  deleteMarketingCampaign: (campaignId) => request("/campaigns/" + campaignId, { method: "DELETE" }),
  collaborations: () => request("/collaborations"),
  createCollaboration: (payload) => request("/collaborations", { method: "POST", body: JSON.stringify(payload) }),
  updateCollaboration: (id, status) => request("/collaborations/" + id, { method: "PATCH", body: JSON.stringify({ status }) }),
  revenue: (currency) => request("/revenue" + (currency ? "?currency=" + encodeURIComponent(currency) : "")),
  createRevenue: (payload) => request("/revenue", { method: "POST", body: JSON.stringify(payload) }),
  updateRevenue: (recordId, payload) => request("/revenue/" + recordId, { method: "PATCH", body: JSON.stringify(payload) }),
  deleteRevenue: (recordId) => request("/revenue/" + recordId, { method: "DELETE" }),
  notifications: () => request("/notifications"),
  readNotification: (id) => request("/notifications/" + id + "/read", { method: "PATCH" }),
  readAllNotifications: () => request("/notifications/read-all", { method: "PATCH" }),
  reportTypes: () => request("/reports/types"),
  reportSchedules: () => request("/reports/schedules"),
  createReportSchedule: (payload) => request("/reports/schedules", { method: "POST", body: JSON.stringify(payload) }),
  updateReportSchedule: (id, is_active) => request("/reports/schedules/" + id, { method: "PATCH", body: JSON.stringify({ is_active }) }),
  deleteReportSchedule: (id) => request("/reports/schedules/" + id, { method: "DELETE" }),
  runReport: (payload) => request("/reports/runs", { method: "POST", body: JSON.stringify(payload) }),
  runScheduledReport: (id) => request("/reports/schedules/" + id + "/run-now", { method: "POST" }),
  reportRuns: () => request("/reports/runs"),
  downloadReport: (id) => download("/reports/runs/" + id + "/download"),
  integrationStatus: () => request("/integrations/status"),
  youtubeConnectUrl: () => request("/integrations/youtube/connect-url", { method: "POST" }),
  syncYoutube: (accountId, days = 30) => request("/integrations/youtube/" + accountId + "/sync?days=" + days, { method: "POST" }),
  disconnectYoutube: (accountId) => request("/integrations/youtube/" + accountId, { method: "DELETE" }),
  connectProvider: (provider, platform) => request(
    "/integrations/" + provider + "/connect-url" + (platform ? "?platform=" + encodeURIComponent(platform) : ""),
    { method: "POST" },
  ),
  syncProviderAccount: (accountId) => request("/integrations/accounts/" + accountId + "/sync", { method: "POST" }),
  disconnectProviderAccount: (accountId) => request("/integrations/accounts/" + accountId, { method: "DELETE" }),
  updateProfile: (payload) =>
    request("/users/me", { method: "PATCH", body: JSON.stringify(payload) }),
  users: () => request("/admin/users"),
  updateRole: (userId, role) =>
    request("/admin/users/" + userId + "/role", {
      method: "PATCH",
      body: JSON.stringify({ role }),
    }),
  deleteUser: (userId) => request("/admin/users/" + userId, { method: "DELETE" }),
  workspaces: () => request("/workspaces"),
  createWorkspace: (payload) => request("/workspaces", { method: "POST", body: JSON.stringify(payload) }),
  workspaceAccess: () => request("/workspaces/current/access"),
  renameWorkspace: (name) => request("/workspaces/current", { method: "PATCH", body: JSON.stringify({ name }) }),
  createWorkspaceInvitation: (payload) => request("/workspaces/current/invitations", { method: "POST", body: JSON.stringify(payload) }),
  invitationTargets: (email) => request("/workspaces/current/invitation-targets?email=" + encodeURIComponent(email)),
  acceptWorkspaceInvitation: (code, can_sync, can_view_revenue) => request("/workspaces/invitations/accept", { method: "POST", body: JSON.stringify({ code, can_sync, can_view_revenue }) }),
  updateRevenueSharing: (grantId, can_view_revenue) => request("/workspaces/current/access/" + grantId, { method: "PATCH", body: JSON.stringify({ can_view_revenue }) }),
  revokeWorkspaceAccess: (grantId) => request("/workspaces/current/access/" + grantId, { method: "DELETE" }),
  removeWorkspaceMember: (membershipId) => request("/workspaces/current/members/" + membershipId, { method: "DELETE" }),
  updateWorkspaceMemberRole: (membershipId, role) => request("/workspaces/current/members/" + membershipId + "/role", { method: "PATCH", body: JSON.stringify({ role }) }),
};
