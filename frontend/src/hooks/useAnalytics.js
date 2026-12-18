import { useCallback, useEffect, useState } from "react";
import { api } from "../api";
import { useAuth } from "../auth/AuthContext";

export function useAnalytics(days = 30) {
  const { activeWorkspaceId } = useAuth();
  const [data, setData] = useState(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);

  const refresh = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      setData(await api.analytics(days));
    } catch (requestError) {
      setError(requestError.message);
    } finally {
      setLoading(false);
    }
  }, [days, activeWorkspaceId]);

  useEffect(() => { refresh(); }, [refresh]);
  return { data, error, loading, refresh };
}
