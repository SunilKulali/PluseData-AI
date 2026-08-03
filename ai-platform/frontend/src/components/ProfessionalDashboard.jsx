import { useState } from "react";
import { ChevronDown, TrendingUp, DollarSign, BarChart3, PieChart as PieChartIcon } from "lucide-react";

/**
 * Professional Dashboard Component
 * Displays KPIs, filters, charts, and data tables
 */

const KPICard = ({ label, value, format = "number", color = "cyan", icon: Icon, reason }) => {
  const colors = {
    cyan: "from-cyan-500/20 border-cyan-500/30",
    blue: "from-blue-500/20 border-blue-500/30",
    purple: "from-purple-500/20 border-purple-500/30",
    emerald: "from-emerald-500/20 border-emerald-500/30",
  };

  const formattedValue = 
    format === "currency" ? `$${parseFloat(value).toLocaleString('en-US', { maximumFractionDigits: 2 })}` :
    format === "number" ? parseInt(value).toLocaleString() :
    value;

  return (
    <div className={`bg-gradient-to-br ${colors[color]} border rounded-xl p-5 min-w-[180px]`}>
      <p className="text-sm text-white/60 font-medium mb-2">{label}</p>
      <div className="flex items-end justify-between">
        <div className="text-3xl font-bold text-white">{formattedValue}</div>
        {Icon && <Icon size={24} className={`text-${color}-400 opacity-50`} />}
      </div>
    </div>
  );
};

const FilterDropdown = ({ label, options, value, onChange }) => {
  const [isOpen, setIsOpen] = useState(false);

  return (
    <div className="relative">
      <button
        onClick={() => setIsOpen(!isOpen)}
        className="w-48 px-4 py-2.5 bg-white/[0.03] border border-white/10 rounded-lg text-white text-sm font-medium hover:bg-white/[0.05] transition-colors flex items-center justify-between"
      >
        <span className="truncate">{label}</span>
        <ChevronDown size={16} className={`transition-transform ${isOpen ? "rotate-180" : ""}`} />
      </button>

      {isOpen && (
        <div className="absolute top-full left-0 mt-2 w-48 bg-gradient-to-b from-slate-900 to-slate-950 border border-white/10 rounded-lg shadow-xl z-10 py-2">
          {options.map((opt) => (
            <label key={opt} className="flex items-center gap-3 px-4 py-2.5 hover:bg-white/5 cursor-pointer transition-colors">
              <input
                type="checkbox"
                className="w-4 h-4 rounded border-white/20 bg-white/5 text-cyan-500 cursor-pointer"
                defaultChecked
              />
              <span className="text-sm text-white/70">{opt}</span>
            </label>
          ))}
        </div>
      )}
    </div>
  );
};

const SimpleChart = ({ title, type, data, colors }) => {
  return (
    <div className="bg-white/[0.03] border border-white/5 rounded-xl p-5">
      <h3 className="text-sm font-bold text-white/80 mb-4">{title}</h3>

      {type === "pie" && (
        <svg viewBox="0 0 200 200" className="w-full h-48">
          {/* Pie Chart Background */}
          <circle cx="100" cy="100" r="80" fill="none" stroke="rgba(255,255,255,0.05)" strokeWidth="60" />
          
          {/* Animated Pie Segments */}
          {data.map((item, idx) => {
            const angle = (item.percentage / 100) * 360;
            const offset = data.slice(0, idx).reduce((sum, d) => sum + (d.percentage / 100) * 360, 0);
            const rad1 = ((offset) * Math.PI) / 180;
            const rad2 = ((offset + angle) * Math.PI) / 180;
            const x1 = 100 + 80 * Math.cos(rad1);
            const y1 = 100 + 80 * Math.sin(rad1);
            const x2 = 100 + 80 * Math.cos(rad2);
            const y2 = 100 + 80 * Math.sin(rad2);
            const largeArc = angle > 180 ? 1 : 0;

            return (
              <path
                key={idx}
                d={`M 100 100 L ${x1} ${y1} A 80 80 0 ${largeArc} 1 ${x2} ${y2} Z`}
                fill={colors[idx] || `hsl(${idx * 60}, 70%, 50%)`}
                opacity="0.7"
              />
            );
          })}
        </svg>
      )}

      {type === "bar" && (
        <div className="flex items-end justify-around h-40 gap-2">
          {data.map((item, idx) => (
            <div key={idx} className="flex flex-col items-center gap-2 flex-1">
              <div
                className="w-full bg-gradient-to-t from-cyan-500 to-blue-500 rounded-t-sm transition-all hover:from-cyan-400 hover:to-blue-400"
                style={{ height: `${(item.value / Math.max(...data.map(d => d.value))) * 100}%` }}
              />
              <span className="text-xs text-white/60 text-center truncate">{item.label}</span>
            </div>
          ))}
        </div>
      )}

      {type === "line" && (
        <svg viewBox="0 0 400 150" className="w-full h-32">
          <polyline
            points={data.map((item, idx) => `${(idx / (data.length - 1)) * 400},${150 - (item.value / 100) * 100}`).join(" ")}
            fill="none"
            stroke="url(#gradient)"
            strokeWidth="2"
          />
          <defs>
            <linearGradient id="gradient" x1="0%" y1="0%" x2="100%" y2="0%">
              <stop offset="0%" stopColor="rgba(6, 182, 212, 1)" />
              <stop offset="100%" stopColor="rgba(59, 130, 246, 1)" />
            </linearGradient>
          </defs>
          {data.map((item, idx) => (
            <circle
              key={idx}
              cx={(idx / (data.length - 1)) * 400}
              cy={150 - (item.value / 100) * 100}
              r="3"
              fill="rgba(6, 182, 212, 0.8)"
            />
          ))}
        </svg>
      )}

      <div className="grid grid-cols-2 gap-2 mt-4 pt-4 border-t border-white/5">
        {data.slice(0, 4).map((item, idx) => (
          <div key={idx} className="text-xs">
            <p className="text-white/50">{item.label}</p>
            <p className="text-white font-semibold">{item.value}</p>
          </div>
        ))}
      </div>
    </div>
  );
};

const DataTable = ({ title, columns, data, summary }) => {
  return (
    <div className="bg-white/[0.03] border border-white/5 rounded-xl p-5 overflow-x-auto">
      <h3 className="text-sm font-bold text-white/80 mb-4">{title}</h3>
      
      <table className="w-full text-sm">
        <thead>
          <tr className="border-b border-white/5">
            {columns.map((col) => (
              <th key={col} className="text-left py-3 px-2 text-white/60 font-medium text-xs">
                {col}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {data.map((row, idx) => (
            <tr key={idx} className="border-b border-white/[0.02] hover:bg-white/[0.02] transition-colors">
              {columns.map((col) => (
                <td key={col} className="py-2.5 px-2 text-white/70">
                  {col === "Sum of Net Amount" ? `$${parseFloat(row[col]).toLocaleString('en-US', { maximumFractionDigits: 2 })}` : row[col]}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>

      {summary && (
        <div className="mt-4 pt-4 border-t border-white/5 flex justify-end gap-8">
          {Object.entries(summary).map(([key, value]) => (
            <div key={key}>
              <p className="text-xs text-white/50">{key}</p>
              <p className="text-white font-bold">{key === "Total" ? `$${value.toLocaleString('en-US', { maximumFractionDigits: 2 })}` : value}</p>
            </div>
          ))}
        </div>
      )}
    </div>
  );
};

export default function ProfessionalDashboard({ title = "Executive Summary", subtitle = "Data Analysis Report", data = null }) {
  const validation = data?.stats?.validation;
  const executiveSummary = data?.kpis?.executive_summary || data?.dashboard_payload?.executive_summary;
  const confidenceText = validation
    ? (() => {
        const rows = validation.total_rows || 0;
        const missing = validation.missing_values_pct ?? 0;
        const score = validation.quality_score ?? 0;
        const duplicatesRemoved = validation.duplicates_removed || 0;
        const columnsWithMissing = validation.columns_with_missing_before_cleaning || 0;
        const confidenceLabel = score >= 95 ? "Excellent confidence" : score >= 85 ? "Strong confidence" : score >= 70 ? "Moderate confidence" : "Needs attention";
        return `Computed from ${rows.toLocaleString()} rows, ${missing.toFixed(1)}% missing, ${confidenceLabel.toLowerCase()}. ${duplicatesRemoved > 0 ? `${duplicatesRemoved.toLocaleString()} duplicate rows were removed and ${columnsWithMissing} columns had missing values before cleaning.` : "The dataset was cleaned without removing duplicates."}`;
      })()
    : "The dataset quality summary will appear here after processing is complete.";

  // Demo data
  const backendKPIs = Array.isArray(data?.kpis) ? data.kpis : [];
  const demoKPIs = [
    { label: "Total Events", value: 48, color: "cyan", icon: BarChart3 },
    { label: "Unique Securities", value: 47, color: "blue", icon: TrendingUp },
    { label: "Total Financial Value", value: 1000000, format: "currency", color: "purple", icon: DollarSign },
  ];
  const visibleKPIs = backendKPIs.length > 0 ? backendKPIs : demoKPIs;

  const eventStatusData = [
    { label: "Payment Released", value: 32, percentage: 65.31 },
    { label: "Payment Notifica...", value: 6, percentage: 12.24 },
    { label: "Confirmed", value: 5, percentage: 10.2 },
    { label: "No Responses Req...", value: 2, percentage: 4.08 },
    { label: "Unconfirmed", value: 2, percentage: 4.08 },
    { label: "Deadline Approac...", value: 1, percentage: 2.04 },
  ];

  const eventTypeData = [
    { label: "CASH DIVID...", value: 37 },
    { label: "MERGER", value: 4 },
    { label: "FEE ONLY", value: 2 },
    { label: "GENERAL C...", value: 1 },
    { label: "MATURITY", value: 1 },
    { label: "OFFSIDE SPL", value: 1 },
    { label: "RIGHTS EXE", value: 1 },
    { label: "Other", value: 1 },
  ];

  const payDayData = [
    { label: "10", value: 19 },
    { label: "20", value: 1 },
    { label: "30", value: 32 },
  ];

  const recordDateData = [
    { label: "Jan 2025", value: 10 },
    { label: "Feb 2025", value: 25 },
    { label: "Mar 2025", value: 65 },
  ];

  const tableData = [
    { "Account Number": "065470916-07", "Sum of Net Amount": -3400.00, "Count of Event Id": 1 },
    { "Account Number": "065399941-07", "Sum of Net Amount": -1654.90, "Count of Event Id": 1 },
    { "Account Number": "065469512-07", "Sum of Net Amount": -1418.00, "Count of Event Id": 3 },
    { "Account Number": "065453342-07", "Sum of Net Amount": -1077.36, "Count of Event Id": 2 },
    { "Account Number": "065453375-07", "Sum of Net Amount": -1042.34, "Count of Event Id": 2 },
    { "Account Number": "065464653-07", "Sum of Net Amount": -105.66, "Count of Event Id": 1 },
    { "Account Number": "065448714-07", "Sum of Net Amount": -54.86, "Count of Event Id": 2 },
  ];

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="bg-gradient-to-r from-cyan-600 to-blue-600 rounded-xl p-6 shadow-lg">
        <h1 className="text-3xl font-bold text-white">{title}</h1>
        <p className="text-cyan-100 mt-1">{subtitle}</p>
      </div>

      {/* KPI Cards */}
      <div className="flex gap-4 overflow-x-auto pb-2">
        {visibleKPIs.map((kpi, idx) => (
          <KPICard
            key={kpi.name || kpi.label || idx}
            label={kpi.label || kpi.name}
            value={kpi.raw ?? kpi.value}
            format={kpi.kind === "currency" ? "currency" : kpi.kind === "percentage" ? "number" : "number"}
            color={kpi.color || "cyan"}
            icon={kpi.icon === "DollarSign" ? DollarSign : kpi.icon === "BarChart3" ? BarChart3 : kpi.icon === "TrendingUp" ? TrendingUp : BarChart3}
            reason={kpi.reason}
          />
        ))}
      </div>

      {executiveSummary && (
        <div className="rounded-xl border border-cyan-400/20 bg-cyan-500/10 px-4 py-3 text-sm text-cyan-50/90 shadow-sm">
          <p className="text-[11px] uppercase tracking-[0.2em] text-cyan-200/70">Executive summary</p>
          <p className="mt-1 leading-6">“{executiveSummary}”</p>
        </div>
      )}

      <div className="inline-flex items-center gap-2 rounded-full border border-cyan-400/20 bg-cyan-500/10 px-3 py-1.5 text-sm text-cyan-100/90">
        <span className="h-2 w-2 rounded-full bg-emerald-400" />
        <span>{confidenceText}</span>
      </div>

      {/* Filters */}
      <div className="flex gap-4 pb-4 border-b border-white/5">
        <FilterDropdown
          label="Event Types"
          options={["CASH DIVIDEND", "FEE ONLY", "GENERAL CORPORATE ACTION", "MERGER", "MATURITY"]}
          value="all"
        />
        <FilterDropdown
          label="Event Status"
          options={["Confirmed", "Deadline Approaching", "No Responses Required", "Payment Released"]}
          value="all"
        />
        <FilterDropdown
          label="Country"
          options={["BR", "CA", "GB", "US", "AU", "DE"]}
          value="all"
        />
      </div>

      {/* Charts Grid */}
      <div className="grid grid-cols-2 gap-6">
        <SimpleChart
          title="Count of Event Id by Event Status"
          type="pie"
          data={eventStatusData}
          colors={["#0ea5e9", "#3b82f6", "#8b5cf6", "#ec4899", "#f59e0b", "#ef4444"]}
        />
        <SimpleChart
          title="Count of Event Id by Event Types"
          type="bar"
          data={eventTypeData}
          colors={["#0ea5e9"]}
        />
        <SimpleChart
          title="Count of Event Id by Pay Day"
          type="line"
          data={payDayData}
          colors={["#0ea5e9"]}
        />
        <SimpleChart
          title="Count of Event Id by Record Date"
          type="line"
          data={recordDateData}
          colors={["#0ea5e9"]}
        />
      </div>

      {/* Data Table */}
      <DataTable
        title="Account Summary"
        columns={["Account Number", "Sum of Net Amount", "Count of Event Id"]}
        data={tableData}
        summary={{
          "Total": 1467325.62,
          "Count": 48,
        }}
      />

      {/* Export Options */}
      <div className="flex gap-4 pt-4">
        <button className="px-6 py-2.5 rounded-lg bg-gradient-to-r from-cyan-500 to-blue-500 text-white font-semibold hover:shadow-lg hover:shadow-cyan-500/50 transition-all active:scale-95">
          📊 Export to Power BI
        </button>
        <button className="px-6 py-2.5 rounded-lg bg-white/5 border border-white/10 text-white/70 font-semibold hover:text-white hover:bg-white/[0.08] transition-all">
          💾 Download Excel
        </button>
        <button className="px-6 py-2.5 rounded-lg bg-white/5 border border-white/10 text-white/70 font-semibold hover:text-white hover:bg-white/[0.08] transition-all">
          📄 Export PDF
        </button>
      </div>
    </div>
  );
}
