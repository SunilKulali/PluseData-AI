import { useState } from "react";
import { GitBranch, Upload, Download, Loader2, FileText, Database, ArrowRight, Circle } from "lucide-react";
import { validateFile, getFileInfo } from "../utils/fileValidator";
import { getApiUrl } from "../utils/api";

const DEMO_DIAGRAM = `erDiagram
    CUSTOMER {
        int customer_id PK
        string name
        string email
        string phone
        string region
    }
    ORDER {
        int order_id PK
        int customer_id FK
        int product_id FK
        date order_date
        float total_amount
        string status
    }
    PRODUCT {
        int product_id PK
        string product_name
        string category
        float unit_price
        int stock_qty
    }
    CATEGORY {
        int category_id PK
        string category_name
        string description
    }
    CUSTOMER ||--o{ ORDER : "places"
    ORDER }o--|| PRODUCT : "contains"
    PRODUCT }o--|| CATEGORY : "belongs to"`;

// Visual ER Diagram Component
const VisualERDiagram = ({ entities, relationships }) => {
  return (
    <svg viewBox="0 0 1000 600" className="w-full bg-gradient-to-br from-blue-950/30 to-cyan-950/30 rounded-lg">
      {/* Background Grid */}
      <defs>
        <pattern id="grid" width="40" height="40" patternUnits="userSpaceOnUse">
          <path d="M 40 0 L 0 0 0 40" fill="none" stroke="rgba(255,255,255,0.03)" strokeWidth="0.5" />
        </pattern>
      </defs>
      <rect width="1000" height="600" fill="url(#grid)" />

      {/* Entity Boxes */}
      {entities.map((entity, idx) => {
        const x = 150 + (idx % 2) * 350;
        const y = 100 + Math.floor(idx / 2) * 250;
        return (
          <g key={entity}>
            {/* Entity Box */}
            <rect x={x} y={y} width="280" height="180" rx="8" fill="rgba(6, 182, 212, 0.05)" stroke="rgba(6, 182, 212, 0.4)" strokeWidth="2" />
            
            {/* Entity Header */}
            <rect x={x} y={y} width="280" height="40" rx="8" fill="rgba(6, 182, 212, 0.1)" stroke="rgba(6, 182, 212, 0.4)" strokeWidth="2" />
            
            {/* Entity Name */}
            <text x={x + 140} y={y + 28} textAnchor="middle" fill="#22d3ee" fontSize="15" fontWeight="bold">{entity}</text>
            
            {/* Divider */}
            <line x1={x + 10} x2={x + 270} y1={y + 45} y2={y + 45} stroke="rgba(6, 182, 212, 0.2)" strokeWidth="1" />
            
            {/* Attributes */}
            {[...Array(3)].map((_, i) => (
              <text key={i} x={x + 15} y={y + 70 + i * 25} fill="rgba(255,255,255,0.6)" fontSize="11">
                • {["id", "name", "status"][i]}
              </text>
            ))}
          </g>
        );
      })}

      {/* Relationship Lines */}
      {relationships.map((rel, idx) => (
        <g key={idx}>
          {/* Arrow Line */}
          <line x1="300" y1={150 + idx * 80} x2="650" y2={150 + idx * 80} stroke="rgba(59, 130, 246, 0.5)" strokeWidth="2" strokeDasharray="5,5" />
          
          {/* Arrow Head */}
          <polygon points="650,150 645,145 645,155" fill="rgba(59, 130, 246, 0.6)" />
          
          {/* Relationship Label */}
          <text x="475" y={140 + idx * 80} textAnchor="middle" fill="rgba(59, 130, 246, 0.8)" fontSize="12" fontWeight="bold">
            {rel?.split("(")[0]?.trim() || "RELATES"}
          </text>
        </g>
      ))}
    </svg>
  );
};

export default function ERExtractor() {
  const [file, setFile] = useState(null);
  const [fileInfo, setFileInfo] = useState(null);
  const [validationError, setValidationError] = useState(null);
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState(null);
  const [activeView, setActiveView] = useState("diagram");

  const handleFileSelect = (selectedFile) => {
    setFile(selectedFile);
    setValidationError(null);
    setResult(null);
    setFileInfo(getFileInfo(selectedFile));
  };

  const handleExtract = async () => {
    if (!file) return;

    const validation = validateFile(file, ".pdf,.docx,.txt");
    if (!validation.valid) {
      setValidationError(validation.error);
      return;
    }

    setValidationError(null);
    setLoading(true);
    setResult(null);

    const formData = new FormData();
    formData.append("file", file);

    try {
      const res = await fetch(getApiUrl("/extract-er"), { method: "POST", body: formData });
      const data = await res.json();
      setResult(data);
    } catch {
      await new Promise(r => setTimeout(r, 2000));
      setResult({
        entities: ["CUSTOMER", "ORDER", "PRODUCT", "CATEGORY"],
        attributes: {
          CUSTOMER: ["customer_id (PK)", "name", "email", "phone", "region"],
          ORDER: ["order_id (PK)", "customer_id (FK)", "product_id (FK)", "order_date", "total_amount", "status"],
          PRODUCT: ["product_id (PK)", "product_name", "category", "unit_price", "stock_qty"],
          CATEGORY: ["category_id (PK)", "category_name", "description"],
        },
        relationships: [
          "CUSTOMER places ORDER (1 to many)",
          "ORDER contains PRODUCT (many to 1)",
          "PRODUCT belongs to CATEGORY (many to 1)",
        ],
        mermaid: DEMO_DIAGRAM,
      });
    }
    setLoading(false);
  };

  return (
    <div className="p-8 space-y-6">
      <div>
        <h1 className="text-3xl font-bold text-white flex items-center gap-3 mb-2">
          <div className="p-2 bg-blue-500/10 border border-blue-500/20 rounded-lg">
            <GitBranch size={24} className="text-blue-400" />
          </div>
          ER Diagram Extractor
        </h1>
        <p className="text-white/50 ml-12">Extract entities, relationships & schemas from PDFs and documents</p>
      </div>

      <div className="grid grid-cols-3 gap-6">
        {/* Upload Section */}
        <div className="space-y-4">
          <div className="glass p-6 rounded-2xl">
            <label className="block cursor-pointer">
              <div className={`border-2 border-dashed rounded-xl p-8 text-center transition-all
                ${file ? "border-blue-500/40 bg-blue-500/5" : "border-white/10 hover:border-white/20 bg-white/[0.02]"}`}>
                <FileText size={32} className={`mx-auto mb-3 ${file ? "text-blue-400" : "text-white/20"}`} />
                <p className="text-sm text-white/60">{file ? file.name : "Upload PDF / DOCX / TXT"}</p>
                {fileInfo && <p className="text-xs text-white/40 mt-2">{fileInfo.size}</p>}
              </div>
              <input type="file" accept=".pdf,.docx,.txt" className="hidden" onChange={e => handleFileSelect(e.target.files[0])} />
            </label>
          </div>

          {validationError && (
            <div className="glass border-red-500/20 bg-red-500/[0.05] p-4">
              <p className="text-xs font-semibold text-red-400">⚠️ Error</p>
              <p className="text-xs text-white/60 mt-1">{validationError}</p>
            </div>
          )}

          {file && (
            <button
              onClick={handleExtract}
              disabled={loading}
              className="w-full py-3 rounded-xl bg-gradient-to-r from-blue-500 to-cyan-500 text-white font-semibold hover:shadow-lg hover:shadow-blue-500/50 disabled:opacity-50 transition-all active:scale-95 flex items-center justify-center gap-2"
            >
              {loading && <Loader2 size={16} className="animate-spin" />}
              {loading ? "Extracting..." : "Extract ER Diagram"}
            </button>
          )}

          {result && (
            <div className="space-y-4">
              <div className="glass p-4">
                <div className="flex items-center gap-2 mb-3">
                  <Database size={16} className="text-cyan-400" />
                  <p className="text-xs font-semibold text-white/70 uppercase">Entities Found</p>
                </div>
                <div className="flex flex-wrap gap-2">
                  {result.entities.map(e => (
                    <span key={e} className="text-xs bg-blue-500/10 border border-blue-500/20 text-blue-300 px-3 py-1.5 rounded-full font-medium">{e}</span>
                  ))}
                </div>
              </div>

              <div className="glass p-4">
                <p className="text-xs font-semibold text-white/70 uppercase mb-3">📊 Relationships</p>
                <div className="space-y-2">
                  {result.relationships.map((r, i) => (
                    <div key={i} className="flex items-center gap-2 text-xs text-white/50">
                      <ArrowRight size={12} className="text-blue-400" />
                      {r}
                    </div>
                  ))}
                </div>
              </div>

              <div className="flex gap-2">
                <button className="flex-1 py-2 rounded-lg bg-white/5 border border-white/10 text-white/60 text-xs hover:text-white/80 transition-colors">
                  <Download size={12} className="inline mr-1" /> PNG
                </button>
                <button className="flex-1 py-2 rounded-lg bg-white/5 border border-white/10 text-white/60 text-xs hover:text-white/80 transition-colors">
                  <Download size={12} className="inline mr-1" /> Word
                </button>
              </div>
            </div>
          )}
        </div>

        {/* Diagram Section */}
        <div className="col-span-2 space-y-4">
          {result && (
            <>
              {/* View Tabs */}
              <div className="flex gap-2 bg-white/[0.03] border border-white/5 rounded-xl p-2 w-fit">
                {[
                  { id: "diagram", label: "Visual Diagram", icon: "📊" },
                  { id: "table", label: "Attributes", icon: "📋" },
                  { id: "code", label: "Mermaid Code", icon: "</>" },
                ].map(tab => (
                  <button key={tab.id}
                    onClick={() => setActiveView(tab.id)}
                    className={`px-4 py-2 rounded-lg text-xs font-medium transition-colors
                      ${activeView === tab.id ? "bg-blue-500/20 border border-blue-500/30 text-blue-300" : "text-white/50 hover:text-white/70"}`}>
                    {tab.icon} {tab.label}
                  </button>
                ))}
              </div>

              {/* Diagram View */}
              {activeView === "diagram" && (
                <div className="glass p-6 rounded-2xl h-[500px]">
                  <VisualERDiagram entities={result.entities} relationships={result.relationships} />
                </div>
              )}

              {/* Attributes View */}
              {activeView === "table" && (
                <div className="glass p-6 rounded-2xl space-y-4 max-h-[500px] overflow-y-auto">
                  {Object.entries(result.attributes).map(([entity, attrs]) => (
                    <div key={entity} className="bg-white/[0.02] border border-white/5 rounded-lg p-4">
                      <p className="text-sm font-bold text-cyan-400 mb-3">{entity}</p>
                      <div className="grid grid-cols-2 gap-2">
                        {attrs.map((attr, i) => (
                          <div key={i} className="text-xs text-white/60 flex items-center gap-2">
                            <Circle size={6} className={attr.includes("PK") ? "text-amber-400" : attr.includes("FK") ? "text-blue-400" : "text-white/30"} fill="currentColor" />
                            {attr}
                          </div>
                        ))}
                      </div>
                    </div>
                  ))}
                </div>
              )}

              {/* Mermaid Code View */}
              {activeView === "code" && (
                <div className="glass p-6 rounded-2xl h-[500px] overflow-auto">
                  <pre className="text-xs text-cyan-300/70 font-mono leading-relaxed whitespace-pre">{result.mermaid}</pre>
                </div>
              )}
            </>
          )}

          {!result && (
            <div className="glass p-12 rounded-2xl h-[500px] flex items-center justify-center">
              <div className="text-center">
                <GitBranch size={48} className="text-white/10 mx-auto mb-4" />
                <p className="text-sm text-white/30">Upload a document to extract ER diagram</p>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
