import {
  TrendingUp,
  PieChart as PieChartIcon,
  BarChart3,
  Calendar,
  Download,
  Share2,
  Filter,
  DollarSign,
  ShoppingCart,
  Target,
  Database,
  Activity,
} from "lucide-react";
import {
  ResponsiveContainer,
  LineChart,
  Line,
  BarChart,
  Bar,
  PieChart,
  Pie,
  Cell,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
} from "recharts";

const COLORS = ["#22d3ee", "#3b82f6", "#8b5cf6", "#34d399", "#f59e0b", "#f472b6"];

const colorClasses = {
  cyan: { bg: "from-cyan-500/20 border-cyan-500/30", text: "text-cyan-400", change: "text-cyan-300" },
  blue: { bg: "from-blue-500/20 border-blue-500/30", text: "text-blue-400", change: "text-blue-300" },
  purple: { bg: "from-purple-500/20 border-purple-500/30", text: "text-purple-400", change: "text-purple-300" },
  emerald: { bg: "from-emerald-500/20 border-emerald-500/30", text: "text-emerald-400", change: "text-emerald-300" },
  amber: { bg: "from-amber-500/20 border-amber-500/30", text: "text-amber-400", change: "text-amber-300" },
};

const iconMap = {
  TrendingUp,
  PieChart: PieChartIcon,
  PieChartIcon,
  BarChart3,
  Calendar,
  DollarSign,
  ShoppingCart,
  Target,
  Database,
  Activity,
  Package: BarChart3,
  CheckCircle: Activity,
};

const tooltipStyle = {
  backgroundColor: "#0f172a",
  border: "1px solid rgba(255,255,255,0.1)",
  borderRadius: "8px",
  color: "rgba(255,255,255,0.8)",
  fontSize: "12px",
};

function formatCellValue(key, value) {
  if (value === null || value === undefined || value === "") return "—";
  if (typeof value === "number") {
    if (/(amount|revenue|sales|profit|cost|value|price)/i.test(key)) {
      return `$${value.toLocaleString(undefined, { maximumFractionDigits: 2 })}`;
    }
    return value.toLocaleString(undefined, { maximumFractionDigits: 2 });
  }
  if (typeof value === "boolean") {
    return value ? "Yes" : "No";
  }
  return String(value);
}

function renderSummaryValue(key, value) {
  if (value === null || value === undefined || value === "") return "—";
  if (Array.isArray(value)) {
    if (value.length === 0) return "—";
    if (value.every((item) => item === null || typeof item !== "object")) {
      return value.join(", ");
    }
    return (
      <div className="space-y-2 mt-2">
        {value.map((item, index) => (
          <div key={index} className="rounded-lg bg-white/5 border border-white/10 p-3">
            {typeof item === "object" && item !== null ? (
              <div className="space-y-1 text-xs text-white/80">
                {Object.entries(item).map(([subKey, subValue]) => (
                  <div key={subKey} className="flex justify-between gap-2">
                    <span className="text-white/60">{subKey.replace(/_/g, " ")}:</span>
                    <span className="font-semibold">{formatCellValue(subKey, subValue)}</span>
                  </div>
                ))}
              </div>
            ) : (
              <span className="text-sm text-white/80">{String(item)}</span>
            )}
          </div>
        ))}
      </div>
    );
  }
  if (typeof value === "object") {
    return (
      <div className="text-xs text-white/80 space-y-1 mt-2">
        {Object.entries(value).map(([subKey, subValue]) => (
          <div key={subKey} className="flex justify-between gap-2">
            <span className="text-white/60">{subKey.replace(/_/g, " ")}:</span>
            <span className="font-semibold">{formatCellValue(subKey, subValue)}</span>
          </div>
        ))}
      </div>
    );
  }
  return <p className="text-sm text-white font-semibold mt-2">{formatCellValue(key, value)}</p>;
}

function StatCard({ metric }) {
  const Icon = iconMap[metric?.icon] || TrendingUp;
  const tone = colorClasses[metric?.color] || colorClasses.cyan;

  return (
    <div className={`bg-gradient-to-br ${tone.bg} border rounded-xl p-6 flex items-start justify-between`}>
      <div className="flex-1">
        <p className="text-sm text-white/60 font-medium mb-2">{metric?.label}</p>
        <p className={`text-3xl font-bold ${tone.text}`}>{metric?.value ?? "N/A"}</p>
        {metric?.formula && (
          <p className="text-[11px] text-white/45 mt-2">{metric.formula}</p>
        )}
        {metric?.change && metric.change !== "N/A" && (
          <p className={`text-xs ${tone.change} mt-2`}>{metric.change}</p>
        )}
      </div>
      <Icon size={28} className={`${tone.text} opacity-60`} />
    </div>
  );
}

function GenericChart({ chart }) {
  const data = chart?.data || [];
  if (!data.length) {
    return (
      <div className="bg-white/[0.03] border border-white/5 rounded-xl p-6 h-[320px] flex items-center justify-center text-white/35 text-sm">
        No data available for {chart?.title || "this visual"}
      </div>
    );
  }

  return (
    <div className="bg-white/[0.03] border border-white/5 rounded-xl p-6 h-[320px]">
      <div className="mb-4">
        <h3 className="text-sm font-bold text-white/80">{chart.title}</h3>
        <p className="text-[11px] text-white/40 mt-1">
          x: `{chart.x_axis}` · y: `{chart.y_axis}` · agg: `{chart.aggregation}`
        </p>
      </div>

      <ResponsiveContainer width="100%" height={220}>
        {chart.type === "line" ? (
          <LineChart data={data}>
            <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.05)" />
            <XAxis dataKey="name" tick={{ fill: "rgba(255,255,255,0.4)", fontSize: 11 }} axisLine={false} tickLine={false} />
            <YAxis tick={{ fill: "rgba(255,255,255,0.4)", fontSize: 11 }} axisLine={false} tickLine={false} />
            <Tooltip contentStyle={tooltipStyle} />
            <Line type="monotone" dataKey="value" stroke="#22d3ee" strokeWidth={3} dot={{ r: 3 }} />
          </LineChart>
        ) : chart.type === "donut" || chart.type === "pie" ? (
          <PieChart>
            <Pie data={data} dataKey="value" nameKey="name" innerRadius={chart.type === "donut" ? 50 : 0} outerRadius={80} paddingAngle={3}>
              {data.map((_, idx) => <Cell key={idx} fill={COLORS[idx % COLORS.length]} />)}
            </Pie>
            <Tooltip contentStyle={tooltipStyle} />
            <Legend wrapperStyle={{ fontSize: "11px", color: "rgba(255,255,255,0.6)" }} />
          </PieChart>
        ) : chart.type === "horizontal-bar" ? (
          <BarChart data={data} layout="vertical" margin={{ top: 5, right: 20, left: 20, bottom: 5 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.05)" />
            <XAxis type="number" tick={{ fill: "rgba(255,255,255,0.4)", fontSize: 11 }} axisLine={false} tickLine={false} />
            <YAxis type="category" dataKey="name" tick={{ fill: "rgba(255,255,255,0.4)", fontSize: 11 }} axisLine={false} tickLine={false} width={120} />
            <Tooltip contentStyle={tooltipStyle} />
            <Bar dataKey="value" fill="#3b82f6" radius={[0, 4, 4, 0]} />
          </BarChart>
        ) : chart.type === "stacked-bar" ? (
          <BarChart data={data} margin={{ top: 5, right: 20, left: 10, bottom: 5 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.05)" />
            <XAxis dataKey="name" tick={{ fill: "rgba(255,255,255,0.4)", fontSize: 11 }} axisLine={false} tickLine={false} />
            <YAxis tick={{ fill: "rgba(255,255,255,0.4)", fontSize: 11 }} axisLine={false} tickLine={false} />
            <Tooltip contentStyle={tooltipStyle} />
            {(chart.series || []).map((seriesName, idx) => (
              <Bar key={seriesName} dataKey={seriesName} stackId="stack" fill={COLORS[idx % COLORS.length]} />
            ))}
          </BarChart>
        ) : chart.type === "grouped-bar" ? (
          <BarChart data={data} margin={{ top: 5, right: 20, left: 10, bottom: 5 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.05)" />
            <XAxis dataKey="name" tick={{ fill: "rgba(255,255,255,0.4)", fontSize: 11 }} axisLine={false} tickLine={false} />
            <YAxis tick={{ fill: "rgba(255,255,255,0.4)", fontSize: 11 }} axisLine={false} tickLine={false} />
            <Tooltip contentStyle={tooltipStyle} />
            {(chart.series || []).map((seriesName, idx) => (
              <Bar key={seriesName} dataKey={seriesName} fill={COLORS[idx % COLORS.length]} />
            ))}
          </BarChart>
        ) : chart.type === "correlation-bar" ? (
          <BarChart data={data} margin={{ top: 5, right: 20, left: 10, bottom: 5 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.05)" />
            <XAxis dataKey="name" tick={{ fill: "rgba(255,255,255,0.4)", fontSize: 11 }} axisLine={false} tickLine={false} />
            <YAxis tick={{ fill: "rgba(255,255,255,0.4)", fontSize: 11 }} axisLine={false} tickLine={false} />
            <Tooltip contentStyle={tooltipStyle} />
            <Bar dataKey="value" fill="#34d399" radius={[4, 4, 0, 0]} />
          </BarChart>
        ) : (
          <BarChart data={data}>
            <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.05)" />
            <XAxis dataKey="name" tick={{ fill: "rgba(255,255,255,0.4)", fontSize: 11 }} axisLine={false} tickLine={false} />
            <YAxis tick={{ fill: "rgba(255,255,255,0.4)", fontSize: 11 }} axisLine={false} tickLine={false} />
            <Tooltip contentStyle={tooltipStyle} />
            <Bar dataKey="value" fill="#3b82f6" radius={[4, 4, 0, 0]} />
          </BarChart>
        )}
      </ResponsiveContainer>
    </div>
  );
}

export default function EmbeddedDashboard({ title = "Executive Summary", subtitle = "Data Intelligence Dashboard", dashboard }) {
  const config = dashboard?.dashboard_config || {};
  const metrics = dashboard?.kpis || [];
  const charts = config?.charts || [];
  const filters = config?.filters || [];
  const table = config?.table || { columns: [], data: [], totals: {} };
  const formulas = dashboard?.kpi_formulas || [];
  const timeIntelligence = dashboard?.time_intelligence || [];
  const datasetSummary = dashboard?.dataset_summary || {};
  const insights = dashboard?.insights || [];
  const cleanedColumns = dashboard?.cleaned_columns || [];

  return (
    <div className="w-full space-y-8">
      <div className="bg-gradient-to-r from-cyan-600 via-blue-600 to-purple-600 rounded-2xl p-8 shadow-2xl">
        <div className="flex items-start justify-between gap-4">
          <div>
            <h1 className="text-4xl font-bold text-white mb-2">{config.title || title}</h1>
            <p className="text-cyan-100 text-lg">{config.subtitle || subtitle}</p>
            {dashboard?.dataset_domain && (
              <p className="text-xs uppercase tracking-[0.2em] text-white/75 mt-3">
                Domain detected: {dashboard.dataset_domain}
              </p>
            )}
          </div>
          <div className="flex gap-3">
            <button className="p-3 rounded-lg bg-white/10 border border-white/20 text-white hover:bg-white/20 transition-all">
              <Share2 size={20} />
            </button>
            <button className="p-3 rounded-lg bg-white/10 border border-white/20 text-white hover:bg-white/20 transition-all">
              <Download size={20} />
            </button>
          </div>
        </div>
      </div>

      {filters.length > 0 && (
        <div className="bg-white/[0.03] border border-white/5 rounded-xl p-4">
          <p className="text-sm font-semibold text-white/80 flex items-center gap-2 mb-3">
            <Filter size={14} className="text-cyan-400" /> Recommended Filters
          </p>
          <div className="flex flex-wrap gap-2">
            {filters.map((filter) => (
              <span key={filter.field} className="px-3 py-1.5 rounded-full bg-cyan-500/10 border border-cyan-500/20 text-cyan-300 text-xs">
                {filter.label}
              </span>
            ))}
          </div>
        </div>
      )}

      {!!Object.keys(datasetSummary).length && (
        <div className="grid grid-cols-2 md:grid-cols-3 xl:grid-cols-6 gap-3">
          {Object.entries(datasetSummary).map(([key, value]) => (
            <div key={key} className="rounded-xl bg-white/[0.03] border border-white/5 p-4">
              <p className="text-[11px] uppercase tracking-wide text-white/45">{key.replace(/_/g, " ")}</p>
              {renderSummaryValue(key, value)}
            </div>
          ))}
        </div>
      )}

      <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-4 gap-4">
        {metrics.slice(0, 4).map((metric) => (
          <StatCard key={metric.label} metric={metric} />
        ))}
      </div>

      <div className="grid grid-cols-1 xl:grid-cols-2 gap-6">
        {charts.map((chart) => (
          <GenericChart key={chart.id} chart={chart} />
        ))}
      </div>

      <div className="bg-white/[0.03] border border-white/5 rounded-xl p-6">
        <h3 className="text-sm font-bold text-white/80 mb-4">{table.title || "Detailed View"}</h3>
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-white/5">
                {table.columns?.map((col) => (
                  <th key={col} className="text-left py-3 px-4 text-white/60 font-semibold text-xs uppercase">
                    {col}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {table.data?.map((row, idx) => (
                <tr key={idx} className="border-b border-white/[0.03] hover:bg-white/[0.02] transition-colors">
                  {table.columns.map((col) => (
                    <td key={col} className="py-3 px-4 text-white/75">
                      {formatCellValue(col, row[col])}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        {!!Object.keys(table.totals || {}).length && (
          <div className="mt-4 pt-4 border-t border-white/5 grid grid-cols-2 md:grid-cols-3 gap-4">
            {Object.entries(table.totals).map(([key, value]) => (
              <div key={key} className="rounded-lg bg-white/[0.03] p-3 border border-white/5">
                <p className="text-[11px] uppercase text-white/45">{key}</p>
                <p className="text-white font-semibold mt-1">{formatCellValue(key, value)}</p>
              </div>
            ))}
          </div>
        )}
      </div>

      {!!cleanedColumns.length && (
        <div className="bg-white/[0.03] border border-white/5 rounded-xl p-6">
          <h3 className="text-sm font-bold text-white/80 mb-4">Cleaned Columns</h3>
          <div className="flex flex-wrap gap-2">
            {cleanedColumns.map((column) => (
              <span
                key={column.name}
                className="px-3 py-2 rounded-lg bg-blue-500/10 border border-blue-500/20 text-blue-200 text-xs"
                title={`Type: ${column.type || "unknown"}`}
              >
                {column.name}
                <span className="text-white/45 ml-1">({column.type || "n/a"})</span>
              </span>
            ))}
          </div>
        </div>
      )}

      <div className="grid grid-cols-1 xl:grid-cols-2 gap-6">
        <div className="bg-white/[0.03] border border-white/5 rounded-xl p-6">
          <h3 className="text-sm font-bold text-white/80 mb-4">KPI Formulas</h3>
          <div className="space-y-3">
            {formulas.map((item) => (
              <div key={item.label} className="rounded-lg bg-white/[0.02] p-3 border border-white/5">
                <p className="text-sm text-white font-semibold">{item.label}</p>
                <p className="text-xs text-cyan-300 mt-1">{item.value}</p>
                <p className="text-xs text-white/50 mt-1">{item.formula}</p>
              </div>
            ))}
          </div>
        </div>

        <div className="bg-white/[0.03] border border-white/5 rounded-xl p-6">
          <h3 className="text-sm font-bold text-white/80 mb-4">Time Intelligence</h3>
          <div className="space-y-3">
            {timeIntelligence.map((item) => (
              <div key={item.label} className="rounded-lg bg-white/[0.02] p-3 border border-white/5">
                <div className="flex items-center justify-between gap-4">
                  <p className="text-sm text-white font-semibold">{item.label}</p>
                  <span className="text-cyan-300 text-sm font-semibold">{item.value}</span>
                </div>
                <p className="text-xs text-white/50 mt-1">{item.formula}</p>
                {item.change && item.change !== "N/A" && <p className="text-xs text-emerald-300 mt-1">{item.change}</p>}
              </div>
            ))}
          </div>
        </div>
      </div>

      {!!insights.length && (
        <div className="bg-white/[0.03] border border-white/5 rounded-xl p-6">
          <h3 className="text-sm font-bold text-white/80 mb-4">Executive Insights</h3>
          <div className="space-y-3">
            {insights.map((insight, index) => (
              <div key={`${index}-${insight}`} className="rounded-lg bg-white/[0.02] p-3 border border-white/5 text-sm text-white/80">
                <span className="text-cyan-300 font-semibold mr-2">#{index + 1}</span>
                {insight}
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
