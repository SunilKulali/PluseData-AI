/**
 * Auto Process Component
 * One-click upload → automatic cleaning → validation → dashboard generation
 */

import { useState, useEffect, useRef } from "react";
import {
  Upload,
  Loader2,
  CheckCircle,
  AlertCircle,
  Download,
  Clock,
  Bolt,
  BarChart3,
  Shield,
  Database,
  X,
  Sparkles,
  Send,
  Zap,
} from "lucide-react";
import ChatbotIcon from "./ChatbotIcon";
import { FileDropzone, ProgressBar } from "./ui";
import { getApiUrl } from "../utils/api";
import { saveLastProcessedDataset, clearLastProcessedDataset } from "../utils/lastDataset";

const STEPS = [
  { id: "queued", label: "Queued", icon: Clock },
  { id: "cleaning", label: "Cleaning", icon: Database },
  { id: "validating", label: "Validating", icon: Shield },
  { id: "generating", label: "Dashboard", icon: BarChart3 },
  { id: "completed", label: "Complete", icon: CheckCircle },
];

export default function AutoProcess() {
  const [file, setFile] = useState(null);
  const [jobId, setJobId] = useState(null);
  const [jobStatus, setJobStatus] = useState(null);
  const [error, setError] = useState(null);
  const [isPolling, setIsPolling] = useState(false);
  const [chatOpen, setChatOpen] = useState(false);
  const [chatMessages, setChatMessages] = useState([
    {
      id: 1,
      role: "ai",
      text: "Hi! Upload a file and I'll help you analyze, clean, and visualize your data.",
    },
  ]);
  const [chatInput, setChatInput] = useState("");
  const [chatLoading, setChatLoading] = useState(false);
  const pollIntervalRef = useRef(null);

  const stopPolling = () => {
    if (pollIntervalRef.current) {
      clearInterval(pollIntervalRef.current);
      pollIntervalRef.current = null;
    }
  };

  const handleToggleChat = () => setChatOpen((prev) => !prev);

  const handleSendChat = async () => {
    const message = chatInput.trim();
    if (!message) return;

    const userMessage = { id: Date.now(), role: "user", text: message };
    const history = chatMessages.map((msg) => ({
      role: msg.role,
      content: msg.text,
    }));

    setChatMessages((prev) => [...prev, userMessage]);
    setChatInput("");
    setChatLoading(true);

    try {
      const res = await fetch(getApiUrl("/chat"), {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          message,
          history: [...history, { role: "user", content: message }],
        }),
      });

      if (!res.ok) {
        const errorData = await res.json().catch(() => null);
        throw new Error(errorData?.detail || "The assistant could not respond right now.");
      }

      const data = await res.json();
      const assistantText = data?.response || "The assistant returned an empty response.";

      setChatMessages((prev) => [
        ...prev,
        {
          id: Date.now() + 1,
          role: "ai",
          text: assistantText,
        },
      ]);
    } catch (err) {
      setChatMessages((prev) => [
        ...prev,
        {
          id: Date.now() + 1,
          role: "ai",
          text: `Sorry, I couldn't reach the assistant. ${err.message}`,
        },
      ]);
    } finally {
      setChatLoading(false);
    }
  };

  // Poll for job status
  useEffect(() => {
    if (!jobId || !isPolling) return;

    const poll = async () => {
      try {
        const res = await fetch(getApiUrl(`/auto-process/${jobId}`));
        if (!res.ok) throw new Error("Failed to fetch job status");

        const status = await res.json();
        setJobStatus(status);

        // Stop polling immediately when the backend reports a terminal state.
        if (status.status === "completed") {
          saveLastProcessedDataset({
            filename: status.filename || file?.name || "processed_dataset",
            source: "quick-start",
            jobId: status.id || jobId,
            status: "ready",
            processedAt: Date.now(),
          });
          stopPolling();
          setIsPolling(false);
          return;
        }

        if (status.status === "failed") {
          clearLastProcessedDataset();
          stopPolling();
          setIsPolling(false);
          return;
        }
      } catch (err) {
        console.error("Polling error:", err);
        setError(err.message);
      }
    };

    poll();
    pollIntervalRef.current = setInterval(poll, 1000);

    return () => {
      stopPolling();
    };
  }, [jobId, isPolling]);

  const handleFileSelect = (selectedFile) => {
    setFile(selectedFile);
    setError(null);
    setJobId(null);
    setJobStatus(null);
  };

  const handleAutoProcess = async () => {
    if (!file) return;

    setError(null);
    const formData = new FormData();
    formData.append("file", file);

    try {
      const res = await fetch(getApiUrl("/auto-process"), {
        method: "POST",
        body: formData,
      });

      if (!res.ok) {
        const data = await res.json();
        throw new Error(data.detail || "Failed to start processing");
      }

      const data = await res.json();
      setJobId(data.job_id);
      saveLastProcessedDataset({
        filename: file.name,
        source: "quick-start",
        jobId: data.job_id,
        status: "processing",
        processedAt: Date.now(),
      });
      setIsPolling(true);
    } catch (err) {
      console.error("Upload error:", err);
      setError(err.message || "Upload failed");
    }
  };

  const handleDownload = async (type) => {
    if (!jobId) return;

    try {
      const endpoint =
        type === "cleaned"
          ? `/auto-process/${jobId}/download/cleaned`
          : `/auto-process/${jobId}/download/dashboard`;

      const res = await fetch(getApiUrl(endpoint));
      if (!res.ok) throw new Error("Download failed");

      const blob = await res.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = type === "cleaned" ? "cleaned_dataset.xlsx" : "dashboard.xlsx";
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      URL.revokeObjectURL(url);
    } catch (err) {
      console.error("Download error:", err);
      setError(err.message || "Download failed");
    }
  };

  const handleReset = () => {
    setFile(null);
    setJobId(null);
    setJobStatus(null);
    setError(null);
    setIsPolling(false);
    clearLastProcessedDataset();
  };

  const currentStepIndex = jobStatus
    ? STEPS.findIndex((s) => s.id === jobStatus.status)
    : -1;

  return (
    <div className="relative space-y-6">
      {/* Header */}
      <div className="text-center">
        <div className="flex items-center justify-center gap-2 mb-2">
          <Bolt size={24} className="text-[#EF9F27]" />
          <h1 className="text-3xl font-bold text-white">Quick Start</h1>
        </div>
        <p className="text-sm text-[#8899aa]">
          Upload any file and automatically check, polish, and generate a dashboard
        </p>
      </div>

      {/* Main Content */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Upload Section */}
        <div className="lg:col-span-1 space-y-4">
          <div className="bg-white/5 border border-white/10 rounded-xl p-6">
            <h2 className="text-lg font-semibold text-white mb-4">1. Upload File</h2>

            <FileDropzone
              accept=".csv,.xlsx,.json,.txt"
              onFile={handleFileSelect}
              file={file}
              label="Drop your file here"
              description="CSV, Excel, JSON, or TXT"
              color="cyan"
            />

            {file && (
              <div className="mt-4 p-3 bg-cyan-500/10 border border-cyan-500/20 rounded-lg">
                <p className="text-sm text-white">
                  <strong>File:</strong> {file.name}
                </p>
                <p className="text-sm text-white/60">
                  {(file.size / 1024).toFixed(1)} KB
                </p>
              </div>
            )}

            <button
              onClick={handleAutoProcess}
              disabled={!file || jobId || isPolling}
              className="w-full mt-4 px-4 py-2 btn-auto-process disabled:opacity-50 disabled:cursor-not-allowed flex items-center justify-center gap-2"
            >
              {isPolling ? (
                <>
                  <Loader2 size={18} className="animate-spin" />
                  Processing...
                </>
              ) : (
                <>
                  <Zap size={18} />
                  Start Auto Process
                </>
              )}
            </button>

            {jobId && (
              <button
                onClick={handleReset}
                className="w-full mt-2 px-4 py-2 bg-white/10 hover:bg-white/20 text-white rounded-lg transition-colors"
              >
                New Upload
              </button>
            )}
          </div>
        </div>

        {/* Processing Timeline & Results */}
        <div className="lg:col-span-2 space-y-4">
          {/* Status Timeline */}
          {jobStatus && (
            <div className="bg-white/5 border border-white/10 rounded-xl p-6">
              <h2 className="text-lg font-semibold text-white mb-4">Processing Pipeline</h2>

              {/* Progress Bar */}
              <div className="mb-6">
                <div className="flex items-center justify-between mb-2">
                  <span className="text-sm text-white/60">Overall Progress</span>
                  <span className="text-sm font-semibold text-cyan-400">
                    {jobStatus.progress}%
                  </span>
                </div>
                <ProgressBar value={jobStatus.progress} max={100} />
              </div>

              {/* Step Timeline */}
              <div className="space-y-3">
                {STEPS.map((step, index) => {
                  const isActive = index <= currentStepIndex;
                  const isCurrent = step.id === jobStatus.status;
                  const isComplete =
                    index < currentStepIndex || jobStatus.status === "completed";
                  const Icon = step.icon;

                  return (
                    <div
                      key={step.id}
                      className={`flex items-center gap-3 p-3 rounded-lg transition-all ${
                        isActive
                          ? "bg-cyan-500/10 border border-cyan-500/20"
                          : "bg-white/5 border border-white/10"
                      }`}
                    >
                      <div
                        className={`flex-shrink-0 w-10 h-10 rounded-full flex items-center justify-center ${
                          isComplete
                            ? "bg-emerald-500"
                            : isCurrent
                            ? "bg-cyan-500 animate-pulse"
                            : "bg-white/10"
                        }`}
                      >
                        {isComplete ? (
                          <CheckCircle size={20} className="text-white" />
                        ) : (
                          <Icon
                            size={20}
                            className={
                              isCurrent
                                ? "text-white animate-spin"
                                : "text-white/40"
                            }
                          />
                        )}
                      </div>
                      <span
                        className={`flex-1 font-medium ${
                          isActive ? "text-white" : "text-white/40"
                        }`}
                      >
                        {step.label}
                      </span>
                      {isCurrent && (
                        <span className="text-xs text-cyan-400 font-semibold">
                          IN PROGRESS
                        </span>
                      )}
                    </div>
                  );
                })}
              </div>

              {/* Status Message */}
              <div className="mt-4 p-3 bg-white/5 border border-white/10 rounded-lg">
                <p className="text-sm text-white/70">{jobStatus.message}</p>
              </div>
            </div>
          )}

          {/* Statistics */}
          {jobStatus && jobStatus.stats && (
            <div className="grid grid-cols-2 gap-4">
              {/* Validation Stats */}
              {jobStatus.stats.validation && (
                <div className="bg-white/5 border border-white/10 rounded-xl p-4">
                  <h3 className="text-sm font-semibold text-white mb-3">
                    Data Quality
                  </h3>
                  <div className="space-y-2 text-sm">
                    <div className="flex justify-between">
                      <span className="text-white/60">Quality Score</span>
                      <span
                        className={`font-semibold ${
                          jobStatus.stats.validation.quality_score >= 85
                            ? "text-emerald-400"
                            : jobStatus.stats.validation.quality_score >= 70
                            ? "text-yellow-400"
                            : "text-red-400"
                        }`}
                      >
                        {jobStatus.stats.validation.quality_score}%
                      </span>
                    </div>
                    <div className="flex justify-between text-white/60">
                      <span>Rows:</span>
                      <span>{jobStatus.stats.validation.total_rows}</span>
                    </div>
                    <div className="flex justify-between text-white/60">
                      <span>Columns:</span>
                      <span>{jobStatus.stats.validation.total_columns}</span>
                    </div>
                    <div className="flex justify-between text-white/60">
                      <span>Missing:</span>
                      <span>
                        {jobStatus.stats.validation.missing_values_pct.toFixed(1)}%
                      </span>
                    </div>
                    <div className="pt-2 mt-2 border-t border-white/10">
                      <p className="text-[11px] leading-5 text-cyan-200/90">
                        {(() => {
                          const validation = jobStatus.stats.validation;
                          const rows = validation.total_rows || 0;
                          const missing = validation.missing_values_pct ?? 0;
                          const score = validation.quality_score ?? 0;
                          const duplicatesRemoved = validation.duplicates_removed || 0;
                          const columnsWithMissing = validation.columns_with_missing_before_cleaning || 0;
                          const confidenceLabel = score >= 95 ? "Excellent confidence" : score >= 85 ? "Strong confidence" : score >= 70 ? "Moderate confidence" : "Needs attention";
                          return `Computed from ${rows.toLocaleString()} rows, ${missing.toFixed(1)}% missing, ${confidenceLabel.toLowerCase()}. ${duplicatesRemoved > 0 ? `${duplicatesRemoved.toLocaleString()} duplicate rows were removed and ${columnsWithMissing} columns had missing values before cleaning.` : "The dataset was cleaned without removing duplicates."}`;
                        })()}
                      </p>
                    </div>
                  </div>
                </div>
              )}

              {/* Dashboard Stats */}
              {jobStatus.stats.kpis_count && (
                <div className="bg-white/5 border border-white/10 rounded-xl p-4">
                  <h3 className="text-sm font-semibold text-white mb-3">Dashboard</h3>
                  <div className="space-y-2 text-sm">
                    <div className="flex justify-between">
                      <span className="text-white/60">KPIs Generated</span>
                      <span className="font-semibold text-cyan-400">
                        {jobStatus.stats.kpis_count}
                      </span>
                    </div>
                    <div className="mt-3 text-xs text-white/40">
                      Ready to download when complete
                    </div>
                  </div>
                </div>
              )}
            </div>
          )}

          {/* Download & Error */}
          {jobStatus && jobStatus.status === "completed" && (
            <div className="bg-emerald-500/10 border border-emerald-500/20 rounded-xl p-4 space-y-4">
              <div className="flex items-center gap-2">
                <CheckCircle size={20} className="text-emerald-400" />
                <span className="font-semibold text-white">
                  Processing Complete!
                </span>
              </div>

              <div className="grid grid-cols-2 gap-3">
                <button
                  onClick={() => handleDownload("cleaned")}
                  className="px-4 py-2 bg-cyan-500 hover:bg-cyan-600 text-white rounded-lg font-semibold flex items-center justify-center gap-2 transition-colors"
                >
                  <Download size={16} />
                  Cleaned Data
                </button>
                <button
                  onClick={() => handleDownload("dashboard")}
                  className="px-4 py-2 bg-purple-500 hover:bg-purple-600 text-white rounded-lg font-semibold flex items-center justify-center gap-2 transition-colors"
                >
                  <Download size={16} />
                  Dashboard
                </button>
              </div>
            </div>
          )}

          {jobStatus && jobStatus.status === "failed" && (
            <div className="bg-red-500/10 border border-red-500/20 rounded-xl p-4">
              <div className="flex items-center gap-2 mb-2">
                <AlertCircle size={20} className="text-red-400" />
                <span className="font-semibold text-white">Processing Failed</span>
              </div>
              <p className="text-sm text-red-400">{jobStatus.error}</p>
            </div>
          )}

          {error && (
            <div className="bg-red-500/10 border border-red-500/20 rounded-xl p-4">
              <div className="flex items-center gap-2 mb-2">
                <AlertCircle size={20} className="text-red-400" />
                <span className="font-semibold text-white">Error</span>
              </div>
              <p className="text-sm text-red-400">{error}</p>
            </div>
          )}
        </div>
      </div>

      {/* Feature Highlights */}
      {!jobId && (
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          <div className="feature-card">
            <div className="feature-card-strip" style={{ '--feature-start': '#1D9E75', '--feature-end': '#34D399' }} />
            <div className="p-4">
              <div className="flex items-center gap-3 mb-2">
                <Database size={20} className="text-[#1D9E75]" />
                <h3 className="font-semibold text-white">Auto Cleaning</h3>
              </div>
              <p className="text-sm text-white/60">
                Removes duplicates, fills nulls, detects types, normalizes text
              </p>
            </div>
          </div>

          <div className="feature-card">
            <div className="feature-card-strip" style={{ '--feature-start': '#EF9F27', '--feature-end': '#D85A30' }} />
            <div className="p-4">
              <div className="flex items-center gap-3 mb-2">
                <Shield size={20} className="text-[#EF9F27]" />
                <h3 className="font-semibold text-white">Validation</h3>
              </div>
              <p className="text-sm text-white/60">
                Calculates quality score, detects missing values & duplicates
              </p>
            </div>
          </div>

          <div className="feature-card">
            <div className="feature-card-strip" style={{ '--feature-start': '#7F77DD', '--feature-end': '#D4537E' }} />
            <div className="p-4">
              <div className="flex items-center gap-3 mb-2">
                <BarChart3 size={20} className="text-[#7F77DD]" />
                <h3 className="font-semibold text-white">Dashboard</h3>
              </div>
              <p className="text-sm text-white/60">
                Generates KPIs, charts, and Power BI-ready Excel automatically
              </p>
            </div>
          </div>
        </div>
      )}

      <div className="fixed bottom-6 right-6 z-50 group">
        <div className="pointer-events-none absolute -top-12 left-1/2 z-10 -translate-x-1/2 rounded-full bg-black/75 px-3 py-1 text-xs text-white opacity-0 shadow-lg transition-all duration-200 group-hover:opacity-100">
          Ask AI Assistant
        </div>
        <button
          onClick={handleToggleChat}
          className="chatbot-ring"
          aria-label="Open chat"
        >
          <span className="chatbot-button-inner">
            <ChatbotIcon className="chatbot-icon w-10 h-10" />
          </span>
        </button>
      </div>

      {chatOpen && (
        <div className="fixed bottom-6 right-6 z-50 w-[400px] max-w-[calc(100vw-32px)] rounded-3xl border border-white/10 bg-[#131929] shadow-[0_20px_80px_rgba(0,0,0,0.45)]">
          <div className="flex items-center justify-between rounded-t-3xl bg-[#1D9E75] px-4 py-3">
            <div className="flex items-center gap-2 text-white">
              <Sparkles size={18} />
              <div>
                <p className="font-semibold">Ask DataIntel AI</p>
                <p className="text-xs text-white/80">Upload your data and get intelligent guidance.</p>
              </div>
            </div>
            <button onClick={handleToggleChat} className="rounded-full bg-white/10 p-2 text-white hover:bg-white/15">
              <X size={16} />
            </button>
          </div>
          <div className="max-h-[420px] overflow-y-auto px-4 py-4 space-y-3">
            {chatMessages.map((message) => (
              <div key={message.id} className={`${message.role === "user" ? "justify-end" : "justify-start"} flex`}> 
                <div className={`max-w-[82%] rounded-3xl px-4 py-3 text-sm leading-6 ${message.role === "user" ? "bg-[#1e2a40] text-white" : "bg-[#131929] text-white border-l-4 border-[#1D9E75]"}`}>
                  {message.text}
                </div>
              </div>
            ))}
            {chatLoading && (
              <div className="flex justify-start">
                <div className="max-w-[82%] rounded-3xl bg-[#131929] border-l-4 border-[#1D9E75] px-4 py-3 text-sm text-white/70">
                  Thinking...
                </div>
              </div>
            )}
          </div>
          <div className="rounded-b-3xl border-t border-white/10 bg-[#0F172A] p-4">
            <label className="sr-only" htmlFor="chat-input">Chat input</label>
            <div className="flex gap-3">
              <input
                id="chat-input"
                value={chatInput}
                onChange={(e) => setChatInput(e.target.value)}
                placeholder="Ask anything about your data..."
                className="flex-1 rounded-2xl border border-white/10 bg-[#0b1222] px-4 py-3 text-sm text-white placeholder:text-white/40 focus:border-[#1D9E75] focus:outline-none"
                onKeyDown={(e) => e.key === "Enter" && handleSendChat()}
              />
              <button
                onClick={handleSendChat}
                disabled={chatLoading}
                className="inline-flex h-12 w-12 items-center justify-center rounded-2xl bg-[#1D9E75] text-white transition hover:bg-[#22b884] disabled:cursor-not-allowed disabled:opacity-60"
              >
                <Send size={18} />
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
