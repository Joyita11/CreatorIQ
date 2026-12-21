import { lazy, Suspense } from "react";
import { Navigate, Outlet, Route, Routes } from "react-router-dom";
import AppShell from "./components/AppShell";
import ProtectedRoute from "./components/ProtectedRoute";
import { useAuth } from "./auth/AuthContext";

const AdminUsersPage = lazy(() => import("./pages/AdminUsersPage"));
const AuthPage = lazy(() => import("./pages/AuthPage"));
const AnalyticsPage = lazy(() => import("./pages/AnalyticsPage"));
const AudiencePage = lazy(() => import("./pages/AudiencePage"));
const DashboardPage = lazy(() => import("./pages/DashboardPage"));
const CampaignsPage = lazy(() => import("./pages/CampaignsPage"));
const GrowthPage = lazy(() => import("./pages/GrowthPage"));
const RevenuePage = lazy(() => import("./pages/RevenuePage"));
const ReportsPage = lazy(() => import("./pages/ReportsPage"));
const NotificationsPage = lazy(() => import("./pages/NotificationsPage"));
const SettingsPage = lazy(() => import("./pages/SettingsPage"));
const WorkspacePage = lazy(() => import("./pages/WorkspacePage"));
const HashtagAnalysisPage = lazy(() => import("./pages/HashtagAnalysisPage"));
const CollaborationsPage = lazy(() => import("./pages/CollaborationsPage"));
const PasswordResetPage = lazy(() => import("./pages/PasswordResetPage"));
const HomePage = lazy(() => import("./pages/HomePage"));

function page(element) {
  return <Suspense fallback={<div className="loading-panel"><span className="loader" /> Loading workspace…</div>}>{element}</Suspense>;
}

function WorkspaceUserRoute() {
  const { user } = useAuth();
  return user?.role === "admin" ? <Navigate to="/admin/users" replace /> : <Outlet />;
}

export default function App() {
  return (
    <Routes>
      <Route path="/" element={page(<HomePage />)} />
      <Route path="/login" element={page(<AuthPage key="login" mode="login" />)} />
      <Route path="/register" element={page(<AuthPage key="register" mode="register" />)} />
      <Route path="/forgot-password" element={page(<PasswordResetPage mode="forgot" />)} />
      <Route path="/reset-password" element={page(<PasswordResetPage mode="reset" />)} />
      <Route element={<ProtectedRoute />}>
        <Route element={<AppShell />}>
          <Route path="/settings" element={page(<SettingsPage />)} />
          <Route element={<WorkspaceUserRoute />}>
            <Route path="/dashboard" element={page(<DashboardPage />)} />
            <Route path="/analytics" element={page(<AnalyticsPage />)} />
            <Route path="/hashtags" element={page(<HashtagAnalysisPage />)} />
            <Route path="/collaborations" element={page(<CollaborationsPage />)} />
            <Route path="/audience" element={page(<AudiencePage />)} />
            <Route path="/growth" element={page(<GrowthPage />)} />
            <Route path="/campaigns" element={page(<CampaignsPage />)} />
            <Route path="/revenue" element={page(<RevenuePage />)} />
            <Route path="/reports" element={page(<ReportsPage />)} />
            <Route path="/notifications" element={page(<NotificationsPage />)} />
            <Route path="/workspace" element={page(<WorkspacePage />)} />
          </Route>
          <Route element={<ProtectedRoute roles={["admin"]} />}>
            <Route path="/admin/users" element={page(<AdminUsersPage />)} />
          </Route>
        </Route>
      </Route>
      <Route path="*" element={<Navigate to="/dashboard" replace />} />
    </Routes>
  );
}
