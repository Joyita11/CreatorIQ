import { useCallback, useEffect, useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";
import { PLATFORM_OPTIONS } from "../platforms";

const VALID_PLATFORMS = new Set(["all", ...PLATFORM_OPTIONS.map(({ key }) => key)]);

function storageKey(workspaceId) {
  return `creatoriq.analytics-platform.${workspaceId || "default"}`;
}

function readPlatform(key) {
  try {
    const saved = window.localStorage.getItem(key);
    return VALID_PLATFORMS.has(saved) ? saved : "all";
  } catch {
    return "all";
  }
}

export function useAnalyticsPlatform() {
  const { activeWorkspaceId } = useAuth();
  const location = useLocation();
  const navigate = useNavigate();
  const key = storageKey(activeWorkspaceId);
  const [platform, setPlatform] = useState(() => readPlatform(key));

  useEffect(() => {
    setPlatform(readPlatform(key));
  }, [key]);

  useEffect(() => {
    const requested = new URLSearchParams(location.search).get("platform");
    if (!VALID_PLATFORMS.has(requested) || requested === null) return;
    setPlatform(requested);
    try {
      window.localStorage.setItem(key, requested);
    } catch {
      // Keep the selected platform for this page when browser storage is unavailable.
    }
  }, [key, location.search]);

  const selectPlatform = useCallback((value) => {
    const next = VALID_PLATFORMS.has(value) ? value : "all";
    setPlatform(next);
    try {
      window.localStorage.setItem(key, next);
    } catch {
      // The in-memory selection still works if browser storage is unavailable.
    }

    const params = new URLSearchParams(location.search);
    if (params.has("platform")) {
      params.delete("platform");
      const query = params.toString();
      navigate(`${location.pathname}${query ? `?${query}` : ""}${location.hash}`, { replace: true });
    }
  }, [key, location.hash, location.pathname, location.search, navigate]);

  return [platform, selectPlatform];
}
