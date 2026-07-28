import { TrendingUp, Database, FileCheck, Wand2, Brain, Activity, ArrowUpRight } from "lucide-react";

const stats = [
  { label: "Datasets Cleaned", value: "1,284", change: "+12%", icon: Database, color: "cyan" },
  { label: "Dashboards Generated", value: "349", change: "+8%", icon: TrendingUp, color: "blue" },
  { label: "Files Validated", value: "2,091", change: "+23%", icon: FileCheck, color: "emerald" },
  { label: "AI Queries Answered", value: "8,762", change: "+41%", icon: Brain, color: "purple" },
];

const recentJobs = [
  { name: "sales_q4_2024.xlsx", type: "Data Cleaning", status: "success", time: "2m ago", kpis: 7 },
  { name: "customer_data.csv", type: "S2T Validation", status: "warning", time: "15m ago", kpis: 0 },
  { name: "products_db.json", type: "BI Dashboard", status: "success", time: "1h ago", kpis: 12 },
  { name: "orders_2024.xlsx", type: "Data Cleaning", status: "success", time: "3h ago", kpis: 9 },
  { name: "schema_docs.pdf", type: "ER Extraction", status: "success", time: "5h ago", kpis: 0 },
];

const colorMap = {
  cyan: "from-cyan-400/20 to-cyan-600/5 border-cyan-500/20 text-cyan-400",
  blue: "from-blue-400/20 to-blue-600/5 border-blue-500/20 text-blue-400",
  emerald: "from-emerald-400/20 to-emerald-600/5 border-emerald-500/20 text-emerald-400",
  purple: "from-purple-400/20 to-purple-600/5 border-purple-500/20 text-purple-400",
};

export default function Dashboard() {
  return (
    <div className="p-8">
      <div className="mb-8">
        <h1 className="text-2xl font-bold text-white tracking-tight">Pulse</h1>
        <p className="text-white/40 text-sm mt-1">AI-Powered Data Intelligence & BI Automation Platform</p>
      </div>

      {/* Stats Grid */}
      <div className="grid grid-cols-4 gap-4 mb-8">
        {stats.map(({ label, value, change, icon: Icon, color }) => (
          <div key={label} className={`bg-gradient-to-br ${colorMap[color]} border rounded-xl p-5`}>
            <div className="flex items-start justify-between mb-4">
              <Icon size={18} className={colorMap[color].split(" ").find(c => c.startsWith("text-"))} />
              <span className="text-[11px] text-emerald-400 bg-emerald-400/10 px-2 py-0.5 rounded-full flex items-center gap-1">
                <ArrowUpRight size={10} />{change}
              </span>
            </div>
            <p className="text-2xl font-bold text-white">{value}</p>
            <p className="text-xs text-white/40 mt-1">{label}</p>
          </div>
        ))}
      </div>

      <div className="grid grid-cols-3 gap-6">
        {/* Recent Jobs */}
        <div className="col-span-2 bg-white/[0.03] border border-white/5 rounded-xl p-6">
          <div className="flex items-center justify-between mb-5">
            <h2 className="text-sm font-semibold text-white/80 flex items-center gap-2">
              <Activity size={14} className="text-cyan-400" /> Recent Processing Jobs
            </h2>
            <button className="text-xs text-cyan-400 hover:text-cyan-300 transition-colors">View all</button>
          </div>
          <div className="space-y-2">
            {recentJobs.map((job, i) => (
              <div key={i} className="flex items-center gap-4 py-3 border-b border-white/5 last:border-0">
                <div className={`w-2 h-2 rounded-full shrink-0 ${job.status === "success" ? "bg-emerald-400" : "bg-amber-400"}`} />
                <div className="flex-1 min-w-0">
                  <p className="text-sm text-white/80 truncate">{job.name}</p>
                  <p className="text-xs text-white/30">{job.type}</p>
                </div>
                {job.kpis > 0 && (
                  <span className="text-[10px] bg-blue-500/10 border border-blue-500/20 text-blue-400 px-2 py-0.5 rounded">
                    {job.kpis} KPIs
                  </span>
                )}
                <span className="text-xs text-white/30 shrink-0">{job.time}</span>
              </div>
            ))}
          </div>
        </div>

        {/* Quick Start */}
        <div className="bg-white/[0.03] border border-white/5 rounded-xl p-6">
          <h2 className="text-sm font-semibold text-white/80 mb-5">Quick Start</h2>
          <div className="space-y-3">
            {[
              { icon: Wand2, label: "Clean a Dataset", desc: "Upload CSV/Excel/JSON", color: "cyan" },
              { icon: Brain, label: "Ask Your Data", desc: "RAG-powered Q&A", color: "purple" },
              { icon: FileCheck, label: "Validate Excel", desc: "S2T compliance check", color: "emerald" },
            ].map(({ icon: Icon, label, desc, color }) => (
              <div key={label} className="flex items-center gap-3 p-3 rounded-lg bg-white/[0.03] border border-white/5 cursor-pointer hover:border-white/10 transition-colors">
                <div className={`w-8 h-8 rounded-lg bg-${color}-500/10 border border-${color}-500/20 flex items-center justify-center`}>
                  <Icon size={14} className={`text-${color}-400`} />
                </div>
                <div>
                  <p className="text-sm text-white/70">{label}</p>
                  <p className="text-xs text-white/30">{desc}</p>
                </div>
              </div>
            ))}
          </div>

          <div className="mt-5 p-4 rounded-lg bg-gradient-to-br from-cyan-500/5 to-blue-500/5 border border-cyan-500/10">
            <p className="text-xs text-cyan-400 font-semibold mb-1">Platform Status</p>
            <div className="space-y-2 mt-2">
              {["GPT-4 API", "FAISS Index", "PostgreSQL"].map(s => (
                <div key={s} className="flex items-center justify-between">
                  <span className="text-[11px] text-white/40">{s}</span>
                  <div className="flex items-center gap-1.5">
                    <div className="w-1.5 h-1.5 rounded-full bg-emerald-400 animate-pulse" />
                    <span className="text-[11px] text-emerald-400">Online</span>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
