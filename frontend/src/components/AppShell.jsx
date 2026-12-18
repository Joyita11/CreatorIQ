import {
  Activity,
  BarChart3,
  Bell,
  BriefcaseBusiness,
  Camera,
  ChevronDown,
  FileBarChart,
  Home,
  Handshake,
  Hash,
  LogOut,
  Moon,
  Play,
  Settings,
  Sparkles,
  Sun,
  Users,
  WalletCards,
} from "lucide-react";
import { useEffect, useState } from "react";
import { NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";
import { api } from "../api";

const creatorLinks = [
  { to: "/dashboard", label: "Overview", icon: Home, end: true },
  { to: "/analytics", label: "Content analytics", icon: BarChart3 },
  { to: "/audience", label: "Audience insights", icon: Users },
  { to: "/growth", label: "Growth & trends", icon: Sparkles },
];

const utilityLinks = [
  { to: "/reports", label: "Reports", icon: FileBarChart },
  { to: "/notifications", label: "Notifications", icon: Bell },
];

export default function AppShell() {
  const { user, activeWorkspace, activeWorkspaceId, selectWorkspace, signOut } = useAuth();
  const isAdmin = user?.role === "admin";
  const [connectedPlatforms, setConnectedPlatforms] = useState([]);
  const [unreadCount, setUnreadCount] = useState(0);
  const [darkMode, setDarkMode] = useState(() => localStorage.getItem("creatoriq_theme") === "dark");
  const navigate = useNavigate();
  const location = useLocation();
  const initials = user?.full_name
    ?.split(" ")
    .map((part) => part[0])
    .slice(0, 2)
    .join("")
    .toUpperCase();

  useEffect(() => {
    if (!user || isAdmin) return;
    api.integrationStatus().then((status) => {
      setConnectedPlatforms([...new Set((status.accounts || []).map((account) => account.platform))]);
    }).catch(() => setConnectedPlatforms([]));
  }, [user, activeWorkspaceId, isAdmin]);

  useEffect(() => {
    if (!user || isAdmin) return undefined;
    let mounted = true;
    const refresh = () => api.notifications().then((result) => {
      if (mounted) setUnreadCount(result.unread_count || 0);
    }).catch(() => {});
    const onChange = () => refresh();
    refresh();
    const timer = window.setInterval(refresh, 60000);
    window.addEventListener("creatoriq:notifications-updated", onChange);
    return () => {
      mounted = false;
      window.clearInterval(timer);
      window.removeEventListener("creatoriq:notifications-updated", onChange);
    };
  }, [user, activeWorkspaceId, location.pathname, isAdmin]);

  const workspaceType = isAdmin ? "admin" : activeWorkspace?.workspace_type || user?.role || "creator";
  useEffect(() => {
    document.documentElement.dataset.theme = darkMode ? "dark" : "light";
    localStorage.setItem("creatoriq_theme", darkMode ? "dark" : "light");
  }, [darkMode]);
  const workspaceLabels = { creator: "Creator workspace", agency: "Agency portfolio", marketing: "Marketing workspace", admin: "Platform admin" };
  const primaryLinks = isAdmin
    ? [{ to: "/admin/users", label: "User access", icon: Users }]
    : workspaceType === "marketing"
    ? [
      { to: "/dashboard", label: "Overview", icon: Home, end: true },
      { to: "/campaigns", label: "Campaigns", icon: BriefcaseBusiness },
      { to: "/analytics", label: "Creator content", icon: BarChart3 },
      { to: "/audience", label: "Audience insights", icon: Users },
      { to: "/growth", label: "Creator trends", icon: Sparkles },
      { to: "/hashtags", label: "Hashtag analysis", icon: Hash },
      { to: "/collaborations", label: "Collaborations", icon: Handshake },
    ]
    : workspaceType === "agency"
      ? [
        { to: "/dashboard", label: "Overview", icon: Home, end: true },
        { to: "/analytics", label: "Creator portfolio", icon: BarChart3 },
        { to: "/audience", label: "Audience mix", icon: Users },
        { to: "/growth", label: "Creator growth", icon: Sparkles },
        { to: "/hashtags", label: "Hashtag analysis", icon: Hash },
        { to: "/collaborations", label: "Collaborations", icon: Handshake },
      ]
      : [...creatorLinks, { to: "/hashtags", label: "Hashtag analysis", icon: Hash }, { to: "/collaborations", label: "Collaborations", icon: Handshake }];
  const breadcrumbSection = location.pathname.includes("settings") ? "Settings" : location.pathname.includes("admin") ? "Platform users" : location.pathname.includes("workspace") ? "Team & access" : location.pathname.includes("collaborations") ? "Collaborations" : location.pathname.includes("hashtags") ? "Hashtag analysis" : location.pathname.includes("campaigns") ? "Campaigns" : location.pathname.includes("revenue") ? "Revenue" : location.pathname.includes("reports") ? "Reports" : location.pathname.includes("notifications") ? "Notifications" : location.pathname.includes("analytics") ? (workspaceType === "agency" ? "Creator portfolio" : workspaceType === "marketing" ? "Creator content" : "Content analytics") : location.pathname.includes("audience") ? "Audience insights" : location.pathname.includes("growth") ? (workspaceType === "marketing" ? "Creator trends" : "Growth & trends") : "Overview";

  function handleSignOut() {
    signOut();
    navigate("/login");
  }

  return (
    <div className="app-shell">
      <aside className="sidebar" aria-label="Application sidebar">
        <NavLink className="brand" to="/dashboard">
          <span className="brand-mark"><Activity size={20} strokeWidth={2.5} /></span>
          <span>creator<span className="brand-iq">iq</span></span>
        </NavLink>

        {!isAdmin && <label className="workspace-switch-wrap" title="Switch workspace">
          <span className="workspace-avatar">{workspaceType === "agency" ? "A" : workspaceType === "marketing" ? "M" : "C"}</span>
          <span className="workspace-copy"><span className="eyebrow">WORKSPACE</span>
            <select className="workspace-select" value={activeWorkspaceId} onChange={(event) => selectWorkspace(event.target.value)} aria-label="Active workspace">
              {(user?.workspaces || []).map((workspace) => <option value={workspace.id} key={workspace.id}>{workspace.name}</option>)}
            </select>
          </span>
          <ChevronDown size={16} className="muted-icon" />
        </label>}

        <div className="nav-section-label">{isAdmin ? "PLATFORM" : "WORKSPACE"}</div>
        <nav className="main-nav" aria-label="Main navigation">
          {primaryLinks.map(({ to, label, icon: Icon, end }) => (
            <NavLink key={to} to={to} end={end} aria-label={label} title={label} className={({ isActive }) => "nav-link" + (isActive ? " active" : "")}>
              <Icon size={18} />
              <span>{label}</span>
            </NavLink>
          ))}
          {!isAdmin && <NavLink to="/workspace" aria-label="Team and access" title="Team and access" className={({ isActive }) => "nav-link" + (isActive ? " active" : "")}>
            <Users size={18} />
            <span>Team & access</span>
          </NavLink>}
          {!isAdmin && (workspaceType === "creator" || workspaceType === "marketing") && (
            <NavLink to="/revenue" aria-label="Revenue" title="Revenue" className={({ isActive }) => "nav-link" + (isActive ? " active" : "")}>
              <WalletCards size={18} />
              <span>{workspaceType === "marketing" ? "Revenue tracking" : "Revenue"}</span>
            </NavLink>
          )}
          {!isAdmin && utilityLinks.map(({ to, label, icon: Icon }) => (
            <NavLink to={to} aria-label={label} title={label} className={({ isActive }) => "nav-link" + (isActive ? " active" : "")} key={to}>
              <Icon size={18} />
              <span>{label}</span>
              {label === "Notifications" && unreadCount > 0 && <span className="sidebar-unread-count">{unreadCount > 9 ? "9+" : unreadCount}</span>}
            </NavLink>
          ))}
        </nav>

        <div className="sidebar-bottom">
          {!isAdmin && <>
          <div className="nav-section-label">CHANNELS</div>
          {[
            { key: "youtube", label: "YouTube", icon: <Play size={15} />, className: "youtube" },
            { key: "instagram", label: "Instagram", icon: <Camera size={15} />, className: "instagram" },
            { key: "facebook", label: "Facebook", icon: "f", className: "facebook" },
            { key: "linkedin", label: "LinkedIn", icon: "in", className: "linkedin" },
          ].map((channel) => <NavLink className="channel-link" to={`/analytics?platform=${channel.key}`} key={channel.key} title={`View ${channel.label} data`}>
            <span className={`channel-icon ${channel.className}`}>{channel.icon}</span>{channel.label}
            <span className={`channel-status${connectedPlatforms.includes(channel.key) ? " channel-status-live" : ""}`} />
          </NavLink>)}
          <div className="connect-hint">{workspaceType === "creator" ? "Connect more channels in Settings" : "Only shared creator channels appear here"}</div>
          </>}

          <NavLink to="/settings" aria-label="Settings" title="Settings" className={({ isActive }) => "nav-link settings-link" + (isActive ? " active" : "")}>
            <Settings size={18} />
            <span>Settings</span>
          </NavLink>
          <button className="nav-link signout-link" onClick={handleSignOut} aria-label="Sign out" title="Sign out">
            <LogOut size={18} />
            <span>Sign out</span>
          </button>
        </div>

        <div className="sidebar-user">
          <div className="avatar">{initials || "C"}</div>
          <div className="user-copy">
            <strong>{user?.full_name}</strong>
            <span>{user?.role === "admin" ? "Platform administrator" : `${workspaceLabels[workspaceType]} · ${activeWorkspace?.membership_role || "member"}`}</span>
          </div>
          <button className="icon-button" onClick={() => navigate("/settings")} aria-label="Open settings">
            <Settings size={16} />
          </button>
        </div>
      </aside>

      <div className="main-frame">
        <header className="topbar">
          <div className="breadcrumb">
            <span>{workspaceLabels[workspaceType]}</span>
            <span className="breadcrumb-separator">/</span>
            <strong>{breadcrumbSection}</strong>
          </div>
          <div className="topbar-actions">
            <button className="icon-button theme-toggle" type="button" onClick={() => setDarkMode((value) => !value)} aria-label={`Switch to ${darkMode ? "light" : "dark"} mode`} title={`Switch to ${darkMode ? "light" : "dark"} mode`}>
              {darkMode ? <Sun size={18} /> : <Moon size={18} />}
            </button>
            {!isAdmin && <NavLink to="/notifications" className="notification-bell" aria-label={`${unreadCount} unread notifications`} title="Notifications">
              <Bell size={18} />
              {unreadCount > 0 && <span>{unreadCount > 9 ? "9+" : unreadCount}</span>}
            </NavLink>}
            <button className="topbar-user" type="button" onClick={() => navigate("/settings")} aria-label="Open account settings" title="Account settings">
              <span className="avatar avatar-small">{initials || "C"}</span>
              <ChevronDown size={15} className="muted-icon" />
            </button>
          </div>
        </header>
        <main className="page-content"><Outlet /></main>
        <footer className="page-footer">
          <span>© 2026 CreatorIQ</span>
          <span>{isAdmin ? "Platform administration." : "Creator analytics, all in one place."}</span>
        </footer>
      </div>
    </div>
  );
}
