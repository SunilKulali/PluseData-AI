/**
 * Custom React hooks for PulseData AI API calls
 * Provides loading states, error handling, and abort support
 */

import { useState, useCallback, useRef } from "react";
import { loadVisitorSession } from "../utils/session";
import { getApiUrl } from "../utils/api";

// ── Generic fetch hook ────────────────────────────────────────────

export function useApi() {
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const abortRef = useRef(null);

  const call = useCallback(async (endpoint, options = {}) => {
    abortRef.current?.abort();
    abortRef.current = new AbortController();

    setLoading(true);
    setError(null);

    const visitorSession = loadVisitorSession();
    const headers = {
      ...(options.headers || {}),
      ...(visitorSession?.email ? { "X-Visitor-Email": visitorSession.email } : {}),
      ...(visitorSession?.username ? { "X-Visitor-Name": visitorSession.username } : {}),
    };

    try {
      const res = await fetch(getApiUrl(endpoint), {
        ...options,
        headers,
        signal: abortRef.current.signal,
      });

      if (!res.ok) {
        const err = await res.json().catch(() => ({ detail: res.statusText }));
        throw new Error(err.detail || `HTTP ${res.status}`);
      }

      const contentType = res.headers.get("content-type") || "";
      if (contentType.includes("application/json")) {
        return await res.json();
      }
      return await res.blob();
    } catch (e) {
      if (e.name !== "AbortError") {
        setError(e.message);
        throw e;
      }
    } finally {
      setLoading(false);
    }
  }, []);

  const cancel = useCallback(() => abortRef.current?.abort(), []);

  return { call, loading, error, cancel };
}


// ── File upload hook ──────────────────────────────────────────────

export function useFileUpload() {
  const { call, loading, error } = useApi();
  const [progress, setProgress] = useState(0);

  const upload = useCallback(async (endpoint, file, extraFields = {}) => {
    const formData = new FormData();
    formData.append("file", file);
    Object.entries(extraFields).forEach(([k, v]) => formData.append(k, v));

    setProgress(10);
    const result = await call(endpoint, { method: "POST", body: formData });
    setProgress(100);
    return result;
  }, [call]);

  return { upload, loading, error, progress };
}


// ── Data cleaning hook ────────────────────────────────────────────

export function useDataCleaner() {
  const { upload, loading: cleanLoading, error: cleanError } = useFileUpload();
  const { call, loading: dashLoading, error: dashError } = useApi();
  const [cleanResult, setCleanResult] = useState(null);
  const [kpis, setKpis] = useState(null);

  const cleanDataset = useCallback(async (file) => {
    const result = await upload("/clean-data", file);
    setCleanResult(result);
    return result;
  }, [upload]);

  const generateDashboard = useCallback(async () => {
    const result = await call("/generate-dashboard", { method: "POST" });
    setKpis(result?.kpis || []);
    return result;
  }, [call]);

  const downloadFile = useCallback(async (type) => {
    const endpoint = type === "data" ? "/download-clean-data" : "/download-dashboard";
    const blob = await call(endpoint);
    if (!blob) return;
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = type === "data" ? "cleaned_dataset.xlsx" : "dataintel_dashboard.pbix";
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }, [call]);

  return {
    cleanDataset, generateDashboard, downloadFile,
    cleanResult, kpis,
    cleanLoading, dashLoading,
    cleanError, dashError,
  };
}


// ── Chat hook ─────────────────────────────────────────────────────

export function useChat() {
  const { call, loading, error } = useApi();
  const { upload } = useFileUpload();
  const [messages, setMessages] = useState([
    {
      role: "assistant",
      content: "Hello! I'm your AI data analyst powered by GPT-4 + RAG. Upload a dataset and ask me anything about it.",
      time: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
    },
  ]);

  const sendMessage = useCallback(async (content) => {
    const userMsg = {
      role: "user", content,
      time: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
    };
    setMessages(prev => [...prev, userMsg]);

    try {
      const result = await call("/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ message: content, history: messages }),
      });
      if (result) {
        setMessages(prev => [...prev, {
          role: "assistant",
          content: result.response,
          sources: result.sources,
          time: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
        }]);
      }
    } catch {
      setMessages(prev => [...prev, {
        role: "assistant",
        content: "⚠️ Could not reach backend. Start FastAPI on port 8000.",
        time: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
      }]);
    }
  }, [call, messages]);

  const indexDataset = useCallback(async (file) => {
    return upload("/upload-dataset", file);
  }, [upload]);

  return { messages, sendMessage, indexDataset, loading, error };
}


// ── Job polling hook ──────────────────────────────────────────────

export function useJobPoller() {
  const { call } = useApi();
  const [job, setJob] = useState(null);
  const intervalRef = useRef(null);

  const pollJob = useCallback((jobId, onComplete) => {
    const stopPolling = () => {
      if (intervalRef.current) {
        clearInterval(intervalRef.current);
        intervalRef.current = null;
      }
    };

    intervalRef.current = setInterval(async () => {
      try {
        const result = await call(`/jobs/${jobId}`);
        if (result) {
          setJob(result);
          if (result.status === "success" || result.status === "failed") {
            stopPolling();
            onComplete?.(result);
          }
        }
      } catch {
        stopPolling();
      }
    }, 1500);
  }, [call]);

  const stopPolling = useCallback(() => {
    clearInterval(intervalRef.current);
  }, []);

  return { job, pollJob, stopPolling };
}
