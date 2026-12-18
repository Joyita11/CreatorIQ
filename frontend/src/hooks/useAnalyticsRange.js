import { useCallback, useState } from "react";

const STORAGE_KEY = "creatoriq.analytics-range-days";
const VALID_RANGES = new Set([7, 30, 365, 730, 1825]);

function readSavedRange() {
  try {
    const saved = Number(window.localStorage.getItem(STORAGE_KEY));
    return VALID_RANGES.has(saved) ? saved : 30;
  } catch {
    return 30;
  }
}

export function useAnalyticsRange() {
  const [days, setDays] = useState(readSavedRange);

  const updateDays = useCallback((value) => {
    const next = VALID_RANGES.has(Number(value)) ? Number(value) : 30;
    try {
      window.localStorage.setItem(STORAGE_KEY, String(next));
    } catch {
      // Keep the selected range for this page even when browser storage is unavailable.
    }
    setDays(next);
  }, []);

  return [days, updateDays];
}
