import { useState } from "react";
import { CheckSquare, Upload, AlertTriangle, XCircle, CheckCircle, Loader2 } from "lucide-react";
import { getApiUrl } from "../utils/api";

function HealthGauge({ score }) {
  const pct = Math.max(0, Math.min(100, score || 0));
  const radius = 44;
  const stroke = 10;
  const normalizedRadius = radius - stroke * 0.5;
  const circumference = normalizedRadius * 2 * Math.PI;
  const dash = (pct / 100) * circumference;
  const color = pct >= 90 ? "#10B981" : pct >= 70 ? "#06B6D4" : pct >= 50 ? "#F59E0B" : "#EF4444";
  return (
    <div className="flex items-center gap-4">
      <svg height={radius * 2} width={radius * 2} className="mx-4">
        <defs />
        <g transform={`translate(${radius},${radius})`}>
          <circle r={normalizedRadius} stroke="#ffffff19" strokeWidth={stroke} fill="transparent" />
          <circle
            r={normalizedRadius}
            stroke={color}
            strokeWidth={stroke}
            strokeLinecap="round"
            fill="transparent"
            strokeDasharray={`${dash} ${circumference - dash}`}
            transform="rotate(-90)"
          />
        </g>
      </svg>
      <div>
        <p className="text-3xl font-bold text-white">{pct}%</p>
        <p className="text-xs text-white/50">Data Health Score</p>
      </div>
    </div>
  );
}

export default function S2TValidator() {
  const [file, setFile] = useState(null);
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState(null);

  const handleValidate = async () => {
    if (!file) return;
    setLoading(true);
    setResult(null);

    const formData = new FormData();
    formData.append("file", file);

    try {
      const res = await fetch(getApiUrl("/validate-excel"), { method: "POST", body: formData });
      const data = await res.json();
      setResult(data);
    } catch {
      // Demo fallback
      setResult({
        summary: { errors: 3, warnings: 7, valid: 42, total: 52 },
        errors: [
          { row: 4, col: "Revenue", issue: "Invalid format: expected numeric, got 'N/A'", severity: "error" },
          { row: 12, col: "CustomerID", issue: "Duplicate value detected: 'CUST-001'", severity: "error" },
          { row: 28, col: "OrderDate", issue: "Invalid date format: '31-13-2024'", severity: "error" },
        ],
        warnings: [
          { row: 3, col: "Email", issue: "Missing value (nullable column)", severity: "warning" },
          { row: 9, col: "Region", issue: "Non-standard value: 'APAC-1' (expected: APAC)", severity: "warning" },
          { row: 15, col: "ProductName", issue: "Exceeds max length (255 chars)", severity: "warning" },
          { row: 21, col: "Status", issue: "Case inconsistency: 'active' vs 'Active'", severity: "warning" },
          { row: 33, col: "Phone", issue: "Invalid phone format", severity: "warning" },
        ],
        ai_suggestions: "1. Replace all 'N/A' strings with NULL for proper numeric handling.\n2. Enforce UNIQUE constraint on CustomerID before import.\n3. Standardize date format to ISO 8601 (YYYY-MM-DD) across all date columns.\n4. Create an ENUM or lookup table for Region and Status columns to prevent future inconsistencies.",
      });
    }
    setLoading(false);
  };

  const applyFix = async (item) => {
    if (!result || !result.session_id) return;
    const payload = {
      session_id: result.session_id,
      row: item.row,
      col: item.col,
      new_value: item.suggested_fix,
    };
    try {
      const res = await fetch(getApiUrl("/apply-fix"), { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload) });
      const data = await res.json();
      setResult(data);
    } catch (e) {
      console.error(e);
    }
  };

  const applyAllWarnings = async () => {
    if (!result || !result.session_id) return;
    const payload = { session_id: result.session_id };
    try {
      const res = await fetch(getApiUrl("/apply-all-warnings"), { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload) });
      const data = await res.json();
      setResult(data);
    } catch (e) {
      console.error(e);
    }
  };

  const { summary, errors = [], warnings = [], ai_suggestions } = result || {};

  return (
    <div className="p-8">
      <h1 className="text-xl font-bold text-white flex items-center gap-2 mb-1">
        <CheckSquare size={20} className="text-emerald-400" /> Data Checker
      </h1>
      <p className="text-white/40 text-xs mb-8">Validate Excel files against Source-to-Target mapping rules</p>

      {/* Upload */}
      <label className="block mb-6 cursor-pointer">
        <div className={`border-2 border-dashed rounded-xl p-8 text-center transition-all duration-200
          ${file ? "border-emerald-500/40 bg-emerald-500/5" : "border-white/10 hover:border-white/20 bg-white/[0.02]"}`}>
          <Upload size={28} className={`mx-auto mb-3 ${file ? "text-emerald-400" : "text-white/20"}`} />
          <p className="text-sm text-white/60">{file ? file.name : "Drop Excel (.xlsx) file here or click to browse"}</p>
          <p className="text-xs text-white/30 mt-1">Supports .xlsx only</p>
        </div>
        <input type="file" accept=".xlsx" className="hidden" onChange={e => { setFile(e.target.files[0]); setResult(null); }} />
      </label>

      <button
        onClick={handleValidate}
        disabled={!file || loading}
        className="flex items-center gap-2 px-6 py-2.5 rounded-lg bg-emerald-500/10 border border-emerald-500/20 text-emerald-400 text-sm hover:bg-emerald-500/20 disabled:opacity-40 disabled:cursor-not-allowed transition-colors mb-8"
      >
        {loading ? <Loader2 size={14} className="animate-spin" /> : <CheckSquare size={14} />}
        {loading ? "Validating..." : "Run Validation"}
      </button>

      {result && (
        <div className="space-y-6">
          {/* Summary */}
          <div className="grid grid-cols-4 gap-4">
            <div className="col-span-2 bg-white/[0.03] border border-white/5 rounded-xl p-4">
              <HealthGauge score={result.health_score} />
            </div>
            {[
              { label: "Total Cells", value: summary.total, icon: CheckSquare, color: "text-white/60" },
              { label: "Valid", value: summary.valid, icon: CheckCircle, color: "text-emerald-400" },
              { label: "Warnings", value: summary.warnings, icon: AlertTriangle, color: "text-amber-400" },
              { label: "Errors", value: summary.errors, icon: XCircle, color: "text-red-400" },
            ].map(({ label, value, icon: Icon, color }, idx) => (
              <div key={label} className="bg-white/[0.03] border border-white/5 rounded-xl p-4 text-center">
                <Icon size={20} className={`mx-auto mb-2 ${color}`} />
                <p className="text-2xl font-bold text-white">{value}</p>
                <p className="text-xs text-white/40 mt-1">{label}</p>
              </div>
            ))}
          </div>

          {/* Issues Table */}
          {[...errors, ...warnings].length > 0 && (
            <div className="bg-white/[0.03] border border-white/5 rounded-xl overflow-hidden">
              <div className="px-5 py-3 border-b border-white/5">
                <div className="flex items-center justify-between">
                  <h3 className="text-sm font-semibold text-white/70">Validation Issues</h3>
                  <div className="flex items-center gap-2">
                    <button onClick={applyAllWarnings} className="text-xs px-3 py-1 rounded bg-emerald-500/10 border border-emerald-500/20 text-emerald-400">Apply All Warnings</button>
                  </div>
                </div>
              </div>
              <table className="w-full text-sm">
                <thead>
                  <tr className="border-b border-white/5">
                    {["Severity", "Row", "Column", "Issue", "Suggested Fix", "Action"].map(h => (
                      <th key={h} className="text-left px-5 py-3 text-xs text-white/30 font-semibold uppercase tracking-wider">{h}</th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {[...errors, ...warnings].map((item, i) => (
                    <tr key={i} className="border-b border-white/[0.03] hover:bg-white/[0.02]">
                      <td className="px-5 py-3">
                        <span className={`text-[10px] font-bold px-2 py-0.5 rounded uppercase tracking-wider
                          ${item.severity === "error" ? "bg-red-500/10 border border-red-500/20 text-red-400" : "bg-amber-500/10 border border-amber-500/20 text-amber-400"}`}>
                          {item.severity}
                        </span>
                      </td>
                      <td className="px-5 py-3 text-white/50">{item.row}</td>
                      <td className="px-5 py-3 text-white/70 font-mono text-xs">{item.col}</td>
                      <td className="px-5 py-3 text-white/50 text-xs">{item.issue}</td>
                      <td className="px-5 py-3 text-white/50 text-xs">{item.suggested_fix !== null ? String(item.suggested_fix) : (item.fixable === false ? "Manual review needed" : "—")}</td>
                      <td className="px-5 py-3">
                        {item.fixable ? (
                          <button onClick={() => applyFix(item)} className="text-xs px-3 py-1 rounded bg-cyan-500/10 border border-cyan-500/20 text-cyan-400">Apply</button>
                        ) : (
                          <span className="text-xs text-white/30">—</span>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          {/* AI Suggestions */}
          {ai_suggestions && (
            <div className="bg-purple-500/[0.05] border border-purple-500/20 rounded-xl p-5">
              <p className="text-xs font-semibold text-purple-400 mb-3 flex items-center gap-2">
                <span className="w-4 h-4 rounded-full bg-purple-500/20 flex items-center justify-center text-[10px]">AI</span>
                GPT-4 Suggestions
              </p>
              <pre className="text-xs text-white/50 whitespace-pre-wrap leading-relaxed font-sans">{ai_suggestions}</pre>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
