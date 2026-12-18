import { createContext, useContext, useEffect, useMemo, useState } from "react";
import { api } from "../api";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [authReady, setAuthReady] = useState(false);
  const [activeWorkspaceId, setActiveWorkspaceId] = useState(() => localStorage.getItem("creatoriq_workspace_id") || "");

  async function refreshUser() {
    const profile = await api.me();
    setUser(profile);
    const storedId = localStorage.getItem("creatoriq_workspace_id");
    const selected = profile.workspaces?.find((workspace) => String(workspace.id) === storedId)
      || profile.workspaces?.[0];
    const nextId = selected ? String(selected.id) : "";
    if (nextId) localStorage.setItem("creatoriq_workspace_id", nextId);
    else localStorage.removeItem("creatoriq_workspace_id");
    setActiveWorkspaceId(nextId);
    return profile;
  }

  function selectWorkspace(workspaceId) {
    const nextId = String(workspaceId || "");
    if (!nextId) return;
    localStorage.setItem("creatoriq_workspace_id", nextId);
    setActiveWorkspaceId(nextId);
  }

  useEffect(() => {
    if (!localStorage.getItem("creatoriq_token")) {
      setAuthReady(true);
      return;
    }
    refreshUser()
      .catch(() => {
        localStorage.removeItem("creatoriq_token");
        setUser(null);
      })
      .finally(() => setAuthReady(true));
  }, []);

  async function signIn(credentials) {
    const result = await api.login(credentials);
    localStorage.setItem("creatoriq_token", result.access_token);
    try {
      return await refreshUser();
    } catch (error) {
      localStorage.removeItem("creatoriq_token");
      throw error;
    }
  }

  async function signUp(details) {
    await api.register(details);
    return signIn({ email: details.email, password: details.password });
  }

  function signOut() {
    localStorage.removeItem("creatoriq_token");
    localStorage.removeItem("creatoriq_workspace_id");
    setUser(null);
    setActiveWorkspaceId("");
  }

  const value = useMemo(
    () => ({
      user,
      authReady,
      activeWorkspaceId,
      activeWorkspace: user?.workspaces?.find((workspace) => String(workspace.id) === activeWorkspaceId) || user?.workspaces?.[0] || null,
      selectWorkspace,
      signIn,
      signUp,
      signOut,
      refreshUser,
    }),
    [user, authReady, activeWorkspaceId],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) throw new Error("useAuth must be used within AuthProvider.");
  return context;
}
