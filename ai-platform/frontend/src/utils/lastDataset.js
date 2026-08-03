const STORAGE_KEY = "pulseDataLastDataset";

export function loadLastProcessedDataset() {
  if (typeof window === "undefined") return null;

  try {
    const raw = window.localStorage.getItem(STORAGE_KEY);
    if (!raw) return null;

    const parsed = JSON.parse(raw);
    if (!parsed || typeof parsed !== "object" || !parsed.filename) {
      window.localStorage.removeItem(STORAGE_KEY);
      return null;
    }

    return parsed;
  } catch {
    window.localStorage.removeItem(STORAGE_KEY);
    return null;
  }
}

export function saveLastProcessedDataset(dataset) {
  if (typeof window === "undefined") return null;

  try {
    const payload = {
      filename: dataset?.filename || null,
      source: dataset?.source || "unknown",
      jobId: dataset?.jobId || null,
      status: dataset?.status || "ready",
      processedAt: dataset?.processedAt || Date.now(),
    };
    window.localStorage.setItem(STORAGE_KEY, JSON.stringify(payload));
    return payload;
  } catch {
    return null;
  }
}

export function clearLastProcessedDataset() {
  if (typeof window === "undefined") return;
  window.localStorage.removeItem(STORAGE_KEY);
}
