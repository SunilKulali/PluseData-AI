import { useState } from "react";
import { Wand2, Download, Loader2, AlertCircle, CheckCircle, Upload } from "lucide-react";
import { FileDropzone, ProgressBar } from "../components/ui";
import EmbeddedDashboard from "../components/EmbeddedDashboard";
import { validateFile, getFileInfo, estimateProcessingTime } from "../utils/fileValidator";
import { getApiUrl } from "../utils/api";


export default function DataCleaner() {
  const [file, setFile] = useState(null);
  const [fileInfo, setFileInfo] = useState(null);
  const [validationError, setValidationError] = useState(null);
  const [step, setStep] = useState("idle"); // idle | validated | cleaning | cleaned | generating | done
  const [cleanResult, setCleanResult] = useState(null);
  const [dashboardData, setDashboardData] = useState(null);
  const [processingTime, setProcessingTime] = useState(0);

  const handleFileSelect = (selectedFile) => {
    setFile(selectedFile);
    setValidationError(null);
    setStep("idle");
    setCleanResult(null);
    setDashboardData(null);
    setFileInfo(getFileInfo(selectedFile));
    setProcessingTime(estimateProcessingTime(selectedFile));
  };

  const handleValidate = () => {
    if (!file) return;
    
    const validation = validateFile(file, ".csv,.xlsx,.json,.txt");
    
    if (!validation.valid) {
      setValidationError(validation.error);
      return;
    }
    
    setValidationError(null);
    setStep("validated");
  };

  const handleClean = async () => {
    if (!file) return;
    setStep("cleaning");
    setCleanResult(null);
    setDashboardData(null);

    const formData = new FormData();
    formData.append("file", file);

    try {
      const res = await fetch(getApiUrl("/clean-data"), { method: "POST", body: formData });
      const data = await res.json().catch(() => ({}));

      if (!res.ok) {
        throw new Error(data.detail || "Data cleaning failed.");
      }

      setValidationError(null);
      setCleanResult({
        duplicates_removed: 0,
        nulls_filled: 0,
        types_fixed: 0,
        text_normalized: 0,
        ...data,
      });
      setStep("cleaned");
    } catch (error) {
      console.error("Cleaning failed:", error);
      setValidationError(error.message || "Data cleaning failed.");
      setStep("validated");
    }
  };

  const handleGenerateDashboard = async () => {
    setStep("generating");
    try {
      const res = await fetch(getApiUrl("/generate-dashboard"), { method: "POST" });
      const data = await res.json().catch(() => ({}));

      if (!res.ok) {
        throw new Error(data.detail || "Dashboard generation failed.");
      }

      setValidationError(null);
      setDashboardData(data);
      setStep("done");
    } catch (error) {
      console.error("Dashboard generation failed:", error);
      setValidationError(error.message || "Dashboard generation failed.");
      setStep("cleaned");
    }
  };

  const handleDownload = async (type) => {
    try {
      const endpoint = type === "data" ? "/download-clean-data" : "/download-dashboard";
      const res = await fetch(getApiUrl(endpoint));
      const blob = await res.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = type === "data" ? "cleaned_data.xlsx" : "dashboard.xlsx";
      a.click();
    } catch {
      alert(`Backend not running. In production, this downloads the ${type === "data" ? "cleaned .xlsx" : ".pbix dashboard"} file.`);
    }
  };

  return (
    <div className="p-8 space-y-6">
      <div>
        <h1 className="text-3xl font-bold text-white flex items-center gap-3 mb-2">
          <div className="p-2 bg-cyan-500/10 border border-cyan-500/20 rounded-lg">
            <Wand2 size={24} className="text-cyan-400" />
          </div>
          Auto Data Cleaner & BI Dashboard
        </h1>
        <p className="text-white/50 ml-12">Upload → Validate → Clean → Generate Professional Dashboard</p>
      </div>

      {/* Step Indicator */}
      <div className="flex items-center gap-0 bg-white/[0.03] border border-white/5 rounded-xl p-6">
        {[
          { label: "Upload", step: "idle", done: step !== "idle" },
          { label: "Validate", step: "validated", done: step !== "idle" && step !== "validated" },
          { label: "Clean", step: "cleaned", done: step === "cleaning" || step === "cleaned" || step === "generating" || step === "done" },
          { label: "Dashboard", step: "done", done: step === "done" },
        ].map((item, idx) => (
          <div key={item.step} className="flex-1 flex items-center">
            <div className={`flex items-center justify-center w-10 h-10 rounded-full border-2 transition-all
              ${item.done ? "bg-emerald-500/20 border-emerald-500/50 text-emerald-400" : 
                step === item.step ? "bg-cyan-500/20 border-cyan-500/50 text-cyan-400" : 
                "bg-white/5 border-white/10 text-white/40"}`}>
              {item.done ? <CheckCircle size={18} /> : idx + 1}
            </div>
            <p className={`flex-1 ml-3 text-sm font-medium transition-colors
              ${item.done || step === item.step ? "text-white" : "text-white/40"}`}>
              {item.label}
            </p>
            {idx < 3 && <div className={`h-0.5 flex-1 mx-2 ${item.done ? "bg-emerald-500/30" : "bg-white/10"}`} />}
          </div>
        ))}
      </div>

      {/* Upload Section */}
      {step === "idle" && (
        <div className="space-y-6">
          <div className="glass p-8 rounded-2xl">
            <FileDropzone
              accept=".csv,.xlsx,.json,.txt"
              onFile={handleFileSelect}
              file={file}
              label="Drop your CSV, Excel, JSON, or TXT file"
              description="Analyze up to 100MB | Supports: CSV, XLSX, JSON, TXT"
              color="cyan"
            />
          </div>

          {file && fileInfo && (
            <div className="glass p-5">
              <div className="grid grid-cols-2 gap-4">
                <div>
                  <p className="text-xs text-white/50 uppercase font-semibold">File Name</p>
                  <p className="text-sm text-white mt-1 break-all">{fileInfo.name}</p>
                </div>
                <div>
                  <p className="text-xs text-white/50 uppercase font-semibold">File Size</p>
                  <p className="text-sm text-white mt-1">{fileInfo.size}</p>
                </div>
                <div>
                  <p className="text-xs text-white/50 uppercase font-semibold">Type</p>
                  <p className="text-sm text-white mt-1">{fileInfo.type || "Unknown"}</p>
                </div>
                <div>
                  <p className="text-xs text-white/50 uppercase font-semibold">Processing Time</p>
                  <p className="text-sm text-cyan-400 mt-1">~{processingTime}s</p>
                </div>
              </div>
            </div>
          )}

          {validationError && (
            <div className="glass border-red-500/20 bg-red-500/[0.05] p-4 flex items-start gap-3">
              <AlertCircle size={18} className="text-red-400 shrink-0 mt-0.5" />
              <div>
                <p className="text-sm font-semibold text-red-400">Validation Error</p>
                <p className="text-sm text-white/60 mt-1">{validationError}</p>
              </div>
            </div>
          )}

          {file && (
            <button
              onClick={handleValidate}
              className="w-full py-3 rounded-xl bg-gradient-to-r from-cyan-500 to-blue-500 text-white font-semibold hover:shadow-lg hover:shadow-cyan-500/50 transition-all active:scale-95"
            >
              Validate & Continue
            </button>
          )}
        </div>
      )}

      {/* Validation Success & Cleaning */}
      {step === "validated" && file && (
        <div className="space-y-6">
          <div className="glass border-emerald-500/20 bg-emerald-500/[0.05] p-5 flex items-start gap-3">
            <CheckCircle size={20} className="text-emerald-400 shrink-0 mt-0.5" />
            <div className="flex-1">
              <p className="font-semibold text-emerald-400">File Validated</p>
              <p className="text-sm text-white/60 mt-1">Your file is ready for cleaning. Proceed to automatically clean and generate insights.</p>
            </div>
          </div>

          <div className="grid grid-cols-2 gap-4">
            <button
              onClick={() => setStep("idle")}
              className="py-3 rounded-xl border border-white/10 text-white/70 hover:text-white hover:bg-white/5 font-semibold transition-all"
            >
              Choose Different File
            </button>
            <button
              onClick={handleClean}
              disabled={step === "cleaning"}
              className="py-3 rounded-xl bg-gradient-to-r from-cyan-500 to-blue-500 text-white font-semibold hover:shadow-lg hover:shadow-cyan-500/50 disabled:opacity-50 transition-all active:scale-95 flex items-center justify-center gap-2"
            >
              {step === "cleaning" && <Loader2 size={16} className="animate-spin" />}
              {step === "cleaning" ? "Cleaning Data..." : "Start Cleaning"}
            </button>
          </div>

          {step === "cleaning" && (
            <div className="glass p-6">
              <ProgressBar value={Math.random() * 80 + 10} label="Cleaning progress" color="cyan" />
              <p className="text-sm text-white/60 mt-4">Processing your data...</p>
            </div>
          )}
        </div>
      )}

      {/* Results */}
      {cleanResult && step === "cleaned" && (
        <div className="space-y-6">
          <div className="glass p-6 border-emerald-500/20 bg-emerald-500/[0.05] space-y-4">
            <div className="flex items-start gap-4">
              <CheckCircle size={24} className="text-emerald-400 shrink-0 mt-1" />
              <div className="flex-1">
                <p className="font-bold text-emerald-300 mb-1">✅ Data Cleaned Successfully</p>
                <div className="text-sm text-white/70 space-y-1">
                  <p>• Domain detected: <span className="text-cyan-300 font-semibold capitalize">{cleanResult?.dataset_domain || "generic"}</span></p>
                  <p>• Removed {(cleanResult?.duplicates_removed ?? 0).toLocaleString()} duplicate rows</p>
                  <p>• Filled {(cleanResult?.nulls_filled ?? 0).toLocaleString()} null values</p>
                  <p>• Fixed {cleanResult?.types_fixed ?? 0} data type mismatches</p>
                  <p>• Normalized {(cleanResult?.text_normalized ?? 0).toLocaleString()} text entries</p>
                </div>
              </div>
            </div>
            {cleanResult?.summary && <p className="text-sm text-white/65">{cleanResult.summary}</p>}
            {cleanResult?.schema && (
              <div className="grid grid-cols-2 md:grid-cols-4 gap-3 text-xs">
                <div className="rounded-lg bg-white/5 p-3 border border-white/5">
                  <p className="text-white/40 uppercase">Measures</p>
                  <p className="text-white font-semibold mt-1">{cleanResult.schema.numeric_columns?.length || 0}</p>
                </div>
                <div className="rounded-lg bg-white/5 p-3 border border-white/5">
                  <p className="text-white/40 uppercase">Dimensions</p>
                  <p className="text-white font-semibold mt-1">{cleanResult.schema.categorical_columns?.length || 0}</p>
                </div>
                <div className="rounded-lg bg-white/5 p-3 border border-white/5">
                  <p className="text-white/40 uppercase">Date Fields</p>
                  <p className="text-white font-semibold mt-1">{cleanResult.schema.date_columns?.length || 0}</p>
                </div>
                <div className="rounded-lg bg-white/5 p-3 border border-white/5">
                  <p className="text-white/40 uppercase">Identifiers</p>
                  <p className="text-white font-semibold mt-1">{cleanResult.schema.id_columns?.length || 0}</p>
                </div>
              </div>
            )}
          </div>

          <button
            onClick={handleGenerateDashboard}
            disabled={step === "generating"}
            className="w-full py-4 rounded-xl bg-gradient-to-r from-cyan-500 via-blue-500 to-purple-500 text-white font-bold text-lg hover:shadow-2xl hover:shadow-cyan-500/50 disabled:opacity-50 transition-all active:scale-95 flex items-center justify-center gap-2"
          >
            {step === "generating" && <Loader2 size={20} className="animate-spin" />}
            {step === "generating" ? "Generating Professional Dashboard..." : "📊 Generate Executive Dashboard"}
          </button>
        </div>
      )}

      {step === "done" && dashboardData && (
        <EmbeddedDashboard 
          title="Data Intelligence Executive Summary"
          subtitle="Professional Dashboard Generated from Your Dataset"
          dashboard={dashboardData}
        />
      )}

      {step === "done" && (
        <div className="flex gap-4 pt-8 border-t border-white/5">
          <button onClick={() => handleDownload("data")} className="flex-1 py-3 rounded-xl bg-emerald-500/10 border border-emerald-500/20 text-emerald-400 font-semibold hover:bg-emerald-500/20 transition-all flex items-center justify-center gap-2">
            <Download size={18} /> Download Cleaned Data (.xlsx)
          </button>
          <button onClick={() => handleDownload("dashboard")} className="flex-1 py-3 rounded-xl bg-purple-500/10 border border-purple-500/20 text-purple-400 font-semibold hover:bg-purple-500/20 transition-all flex items-center justify-center gap-2">
            <Download size={18} /> Download Power BI Workbook (.xlsx)
          </button>
          <button onClick={() => { setFile(null); setStep("idle"); setCleanResult(null); setDashboardData(null); setValidationError(null); }} className="flex-1 py-3 rounded-xl bg-cyan-500/10 border border-cyan-500/20 text-cyan-400 font-semibold hover:bg-cyan-500/20 transition-all flex items-center justify-center gap-2">
            <Upload size={18} /> Process New File
          </button>
        </div>
      )}
    </div>
  );
}
