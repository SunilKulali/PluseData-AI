/**
 * Shared UI Components
 * FileDropzone, KPICard, StatusBadge, ProgressBar, EmptyState, Spinner
 */

import { useState, useCallback } from "react";
import { Upload, Loader2, ArrowUpRight } from "lucide-react";

// ── FileDropzone ──────────────────────────────────────────────────
export function FileDropzone({ accept, onFile, file, label, description, color = "cyan" }) {
  const [dragging, setDragging] = useState(false);

  const colorMap = {
    cyan: { border: "border-cyan-500/40", bg: "bg-cyan-500/5", icon: "text-cyan-400" },
    blue: { border: "border-blue-500/40", bg: "bg-blue-500/5", icon: "text-blue-400" },
    emerald: { border: "border-emerald-500/40", bg: "bg-emerald-500/5", icon: "text-emerald-400" },
    purple: { border: "border-purple-500/40", bg: "bg-purple-500/5", icon: "text-purple-400" },
  };
  const c = colorMap[color] || colorMap.cyan;

  const handleDrop = useCallback((e) => {
    e.preventDefault();
    setDragging(false);
    const dropped = e.dataTransfer.files[0];
    if (dropped) onFile(dropped);
  }, [onFile]);

  const isActive = !!file || dragging;
  return (
    <label
      className={`animated-dropzone block cursor-pointer rounded-xl p-8 text-center transition-all duration-200 ${
        isActive
          ? "border-[#7F77DD] bg-[#0A1628] shadow-[0_0_20px_rgba(29,158,117,0.12)]"
          : "hover:border-[#7F77DD] hover:bg-[#0A1628]"
      }`}
      onDragOver={e => { e.preventDefault(); setDragging(true); }}
      onDragLeave={() => setDragging(false)}
      onDrop={handleDrop}
    >
      <Upload size={28} className={`mx-auto mb-3 text-[#1D9E75]`} />
      <p className="text-sm text-white/70 truncate px-4">
        {file ? file.name : label || "Drop your file here or click to browse"}
      </p>
      {description && !file && (
        <p className="text-xs text-[#8899aa] mt-1">{description}</p>
      )}
      {file && (
        <p className="text-xs text-[#94f2d0] mt-1">
          {(file.size / 1024).toFixed(1)} KB — click to replace
        </p>
      )}
      <input
        type="file"
        accept={accept}
        className="hidden"
        onChange={e => e.target.files[0] && onFile(e.target.files[0])}
      />
    </label>
  );
}


// ── KPICard ───────────────────────────────────────────────────────
export function KPICard({ label, value, change, icon: Icon, color = "cyan" }) {
  const colors = {
    cyan: "from-cyan-400/10 border-cyan-500/20 text-cyan-400",
    blue: "from-blue-400/10 border-blue-500/20 text-blue-400",
    emerald: "from-emerald-400/10 border-emerald-500/20 text-emerald-400",
    purple: "from-purple-400/10 border-purple-500/20 text-purple-400",
    amber: "from-amber-400/10 border-amber-500/20 text-amber-400",
  };
  const c = colors[color] || colors.cyan;
  const iconColor = c.split(" ").find(cls => cls.startsWith("text-"));

  const isPositive = change && (change.startsWith("+") || parseFloat(change) > 0);

  return (
    <div className={`bg-gradient-to-br ${c.split(" ")[0]} to-transparent border ${c.split(" ")[1]} rounded-xl p-5`}>
      <div className="flex items-center justify-between mb-3">
        {Icon && <Icon size={16} className={iconColor} />}
        {change && (
          <span className={`text-[11px] px-2 py-0.5 rounded-full flex items-center gap-1
            ${isPositive ? "text-emerald-400 bg-emerald-400/10" : "text-red-400 bg-red-400/10"}`}>
            <ArrowUpRight size={10} className={!isPositive ? "rotate-180" : ""} />
            {change}
          </span>
        )}
      </div>
      <p className="text-2xl font-bold text-white tracking-tight">{value}</p>
      <p className="text-xs text-white/40 mt-1">{label}</p>
    </div>
  );
}


// ── StatusBadge ───────────────────────────────────────────────────
export function StatusBadge({ status }) {
  const map = {
    success: "bg-emerald-500/10 border-emerald-500/20 text-emerald-400",
    completed: "bg-emerald-500/10 border-emerald-500/20 text-emerald-400",
    error: "bg-red-500/10 border-red-500/20 text-red-400",
    failed: "bg-red-500/10 border-red-500/20 text-red-400",
    warning: "bg-amber-500/10 border-amber-500/20 text-amber-400",
    pending: "bg-white/5 border-white/10 text-white/40",
    running: "bg-blue-500/10 border-blue-500/20 text-blue-400",
  };
  const cls = map[status?.toLowerCase()] || map.pending;

  return (
    <span className={`text-[10px] font-bold px-2 py-0.5 rounded border uppercase tracking-wider ${cls}`}>
      {status}
    </span>
  );
}


// ── ProgressBar ───────────────────────────────────────────────────
export function ProgressBar({ value = 0, label, color = "cyan" }) {
  const colors = {
    cyan: "bg-cyan-500",
    blue: "bg-blue-500",
    emerald: "bg-emerald-500",
    purple: "bg-purple-500",
  };
  return (
    <div className="w-full">
      {label && (
        <div className="flex justify-between mb-1.5">
          <span className="text-xs text-white/50">{label}</span>
          <span className="text-xs text-white/50">{value}%</span>
        </div>
      )}
      <div className="w-full h-1.5 bg-white/5 rounded-full overflow-hidden">
        <div
          className={`h-full rounded-full transition-all duration-500 ${colors[color] || colors.cyan}`}
          style={{ width: `${value}%` }}
        />
      </div>
    </div>
  );
}


// ── EmptyState ────────────────────────────────────────────────────
export function EmptyState({ icon: Icon, title, description, children }) {
  return (
    <div className="border-2 border-dashed border-white/5 rounded-xl py-16 flex flex-col items-center text-center px-8">
      {Icon && <Icon size={40} className="text-white/10 mb-4" />}
      <p className="text-sm text-white/30 font-medium">{title}</p>
      {description && <p className="text-xs text-white/20 mt-1 max-w-xs">{description}</p>}
      {children && <div className="mt-4">{children}</div>}
    </div>
  );
}


// ── Spinner ───────────────────────────────────────────────────────
export function Spinner({ size = 16, className = "" }) {
  return <Loader2 size={size} className={`animate-spin ${className}`} />;
}


// ── Section ───────────────────────────────────────────────────────
export function Section({ title, icon: Icon, iconColor = "text-white/40", children, action }) {
  return (
    <div className="bg-white/[0.03] border border-white/5 rounded-xl overflow-hidden">
      <div className="flex items-center justify-between px-5 py-3.5 border-b border-white/5">
        <h3 className="text-sm font-semibold text-white/70 flex items-center gap-2">
          {Icon && <Icon size={14} className={iconColor} />}
          {title}
        </h3>
        {action}
      </div>
      <div className="p-5">{children}</div>
    </div>
  );
}


// ── ActionButton ──────────────────────────────────────────────────
export function ActionButton({ onClick, disabled, loading, icon: Icon, children, color = "cyan", className = "" }) {
  const colors = {
    cyan: "bg-cyan-500/10 border-cyan-500/20 text-cyan-400 hover:bg-cyan-500/20",
    blue: "bg-blue-500/10 border-blue-500/20 text-blue-400 hover:bg-blue-500/20",
    emerald: "bg-emerald-500/10 border-emerald-500/20 text-emerald-400 hover:bg-emerald-500/20",
    purple: "bg-purple-500/10 border-purple-500/20 text-purple-400 hover:bg-purple-500/20",
    red: "bg-red-500/10 border-red-500/20 text-red-400 hover:bg-red-500/20",
  };
  return (
    <button
      onClick={onClick}
      disabled={disabled || loading}
      className={`flex items-center gap-2 px-4 py-2.5 rounded-lg border text-sm transition-colors
        disabled:opacity-40 disabled:cursor-not-allowed
        ${colors[color] || colors.cyan} ${className}`}
    >
      {loading ? <Loader2 size={14} className="animate-spin" /> : Icon && <Icon size={14} />}
      {children}
    </button>
  );
}
