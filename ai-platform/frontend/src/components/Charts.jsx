/**
 * Analytics Charts — powered by Recharts
 * Used in the BI Dashboard tab after data cleaning
 */

import {
  LineChart, Line, BarChart, Bar, PieChart, Pie, Cell,
  XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, Legend
} from "recharts";

const COLORS = ["#22d3ee", "#3b82f6", "#a78bfa", "#34d399", "#fb923c", "#f472b6"];

const tooltipStyle = {
  backgroundColor: "#0f172a",
  border: "1px solid rgba(255,255,255,0.1)",
  borderRadius: "8px",
  color: "rgba(255,255,255,0.8)",
  fontSize: "12px",
};

// ── Sales Trend Line Chart ────────────────────────────────────────
export function SalesTrendChart({ data }) {
  if (!data || data.length === 0) return <ChartPlaceholder label="Sales Trend" />;
  return (
    <ResponsiveContainer width="100%" height={200}>
      <LineChart data={data} margin={{ top: 5, right: 10, left: -10, bottom: 5 }}>
        <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.05)" />
        <XAxis dataKey="name" tick={{ fill: "rgba(255,255,255,0.3)", fontSize: 11 }} axisLine={false} tickLine={false} />
        <YAxis tick={{ fill: "rgba(255,255,255,0.3)", fontSize: 11 }} axisLine={false} tickLine={false} />
        <Tooltip contentStyle={tooltipStyle} cursor={{ stroke: "rgba(255,255,255,0.1)" }} />
        <Line type="monotone" dataKey="value" stroke="#22d3ee" strokeWidth={2} dot={false} />
      </LineChart>
    </ResponsiveContainer>
  );
}


// ── Top Products Bar Chart ────────────────────────────────────────
export function TopProductsChart({ data }) {
  if (!data || data.length === 0) return <ChartPlaceholder label="Top Products" />;
  return (
    <ResponsiveContainer width="100%" height={200}>
      <BarChart data={data} margin={{ top: 5, right: 10, left: -10, bottom: 5 }}>
        <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.05)" />
        <XAxis dataKey="name" tick={{ fill: "rgba(255,255,255,0.3)", fontSize: 10 }} axisLine={false} tickLine={false} />
        <YAxis tick={{ fill: "rgba(255,255,255,0.3)", fontSize: 11 }} axisLine={false} tickLine={false} />
        <Tooltip contentStyle={tooltipStyle} cursor={{ fill: "rgba(255,255,255,0.03)" }} />
        <Bar dataKey="value" fill="#3b82f6" radius={[3, 3, 0, 0]} />
      </BarChart>
    </ResponsiveContainer>
  );
}


// ── Category Pie Chart ────────────────────────────────────────────
export function CategoryPieChart({ data }) {
  if (!data || data.length === 0) return <ChartPlaceholder label="Category Distribution" />;
  return (
    <ResponsiveContainer width="100%" height={200}>
      <PieChart>
        <Pie data={data} cx="50%" cy="50%" innerRadius={50} outerRadius={80} paddingAngle={3} dataKey="value">
          {data.map((_, i) => <Cell key={i} fill={COLORS[i % COLORS.length]} />)}
        </Pie>
        <Tooltip contentStyle={tooltipStyle} />
        <Legend
          iconSize={8}
          wrapperStyle={{ fontSize: "11px", color: "rgba(255,255,255,0.4)" }}
        />
      </PieChart>
    </ResponsiveContainer>
  );
}


// ── Placeholder ───────────────────────────────────────────────────
function ChartPlaceholder({ label }) {
  return (
    <div className="h-[200px] flex items-center justify-center">
      <p className="text-xs text-white/20">{label} — no chart data</p>
    </div>
  );
}


// ── Chart builder from cleaned DataFrame summary ──────────────────
export function buildChartData(cleanResult) {
  if (!cleanResult) return { trend: [], products: [], categories: [] };

  // Simulated chart data derived from cleaning stats
  // In production, this comes from the actual dataframe analysis endpoint
  const months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun"];
  const trend = months.map((name, i) => ({
    name,
    value: Math.round(80000 + Math.random() * 60000 + i * 8000),
  }));

  const products = [
    { name: "Widget A", value: 42000 },
    { name: "Gadget X", value: 31000 },
    { name: "Sensor V2", value: 28000 },
    { name: "Chair Pro", value: 19000 },
    { name: "Widget B", value: 15000 },
  ];

  const categories = [
    { name: "Electronics", value: 42 },
    { name: "IoT", value: 28 },
    { name: "Gadgets", value: 18 },
    { name: "Furniture", value: 12 },
  ];

  return { trend, products, categories };
}
