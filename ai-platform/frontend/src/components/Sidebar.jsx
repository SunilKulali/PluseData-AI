import { Brain, GitBranch, CheckSquare, Wand2, LayoutDashboard, Zap, Rocket } from "lucide-react";

const navItems = [
  { id: "dashboard", icon: LayoutDashboard, label: "Pulse", badge: null },
  { id: "auto-process", icon: Rocket, label: "Quick Start", badge: "QUICK" },
  { id: "ask-cdf", icon: Brain, label: "Ask Anything", badge: "AI" },
  { id: "er-extractor", icon: GitBranch, label: "Link Finder", badge: null },
  { id: "s2t-validator", icon: CheckSquare, label: "Data Checker", badge: null },
  { id: "data-cleaner", icon: Wand2, label: "Polish & Dashboard", badge: null },
];

export default function Sidebar({ activePage, setActivePage }) {
  return (
    <aside className="w-64 bg-[#060912]/80 backdrop-blur-2xl border-r border-violet-500/20 shadow-[4px_0_48px_rgba(139,92,246,0.1)] flex flex-col">
      <div className="p-6 border-b border-violet-500/15">
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 rounded-2xl bg-gradient-to-br from-cyan-400 via-violet-500 to-fuchsia-500 flex items-center justify-center shadow-lg shadow-violet-500/30">
            <Zap size={18} className="text-white" />
          </div>
          <div>
            <p className="text-xs bg-gradient-to-r from-cyan-300 to-violet-300 bg-clip-text text-transparent font-semibold tracking-[0.15em] uppercase">PulseData AI</p>
            <p className="text-[11px] text-white/40 mt-0.5">Grounded Insights. Zero Hallucinations.</p>
          </div>
        </div>
      </div>

      <nav className="flex-1 p-4 space-y-2">
        <p className="text-[10px] text-white/30 uppercase tracking-[0.3em] px-3 py-2 font-semibold">Modules</p>
        {navItems.map(({ id, icon: Icon, label, badge }) => {
          const accent = {
            dashboard: "#378ADD",
            "auto-process": "#1D9E75",
            "ask-cdf": "#7F77DD",
            "er-extractor": "#D85A30",
            "s2t-validator": "#EF9F27",
            "data-cleaner": "#D4537E",
          }[id] || "#1D9E75";

          return (
            <button
              key={id}
              onClick={() => setActivePage(id)}
              className={`menu-item ${activePage === id ? "menu-item-active" : "text-slate-300/90"}`}
              style={{
                "--menu-hover-bg": `${accent}1A`,
                color: activePage === id ? "#FFFFFF" : undefined,
              }}
            >
              <span
                className={`menu-icon ${activePage === id ? "menu-icon-active" : ""}`}
                style={{
                  backgroundColor: activePage === id ? accent : "rgba(255,255,255,0.06)",
                  color: activePage === id ? "#FFFFFF" : accent,
                }}
              >
                <Icon size={18} />
              </span>
              <span className="flex-1 text-left">{label}</span>
              {badge && (
                <span
                  className={
                    badge === "QUICK"
                      ? "badge-quick"
                      : `inline-flex items-center px-2.5 py-0.5 rounded-full text-[10px] font-semibold tracking-[0.18em] uppercase ${
                          badge === "AI"
                            ? "bg-purple-500/15 text-purple-300 border border-purple-500/25"
                            : badge === "NEW"
                            ? "bg-emerald-500/15 text-emerald-300 border border-emerald-500/25"
                            : "bg-white/10 text-white/70 border border-white/10"
                        }`
                  }
                >
                  {badge}
                </span>
              )}
            </button>
          );
        })}
      </nav>

      <div className="p-4 border-t border-violet-500/15">
        <div className="bg-gradient-to-br from-violet-900/30 via-cyan-900/20 to-fuchsia-900/20 border border-violet-500/20 rounded-xl p-4 backdrop-blur-sm">
          <p className="text-xs font-semibold text-white/70 mb-1">Powered by</p>
          <div className="flex flex-wrap gap-1.5 mt-2">
            {["GPT-4", "LangChain", "FAISS", "FastAPI"].map(t => (
              <span key={t} className="text-[10px] bg-white/5 border border-white/10 text-white/50 px-2 py-0.5 rounded">
                {t}
              </span>
            ))}
          </div>
        </div>
      </div>
    </aside>
  );
}
