import { useState, useRef, useEffect } from "react";
import { Send, Brain, Upload, Bot, User, Loader2, AlertCircle, CheckCircle2 } from "lucide-react";
import { getApiUrl } from "../utils/api";
import { loadLastProcessedDataset } from "../utils/lastDataset";

const INITIAL_MESSAGES = [
  {
    role: "assistant",
    content: "🤖 Hello! I'm your AI Data Analyst powered by GPT-4 + RAG.\n\n📚 **How it works:**\n1. Process a dataset through Quick Start first\n2. I'll use the most recently processed dataset automatically\n3. Ask me anything about your data — answers grounded ONLY in your data, no hallucinations!",
    time: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
  },
];

export default function AskCDF() {
  const [messages, setMessages] = useState(INITIAL_MESSAGES);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [uploadedFile, setUploadedFile] = useState(null);
  const [indexing, setIndexing] = useState(false);
  const [uploadError, setUploadError] = useState(null);
  const [activeDataset, setActiveDataset] = useState(() => loadLastProcessedDataset());
  const bottomRef = useRef(null);
  const fileRef = useRef(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  useEffect(() => {
    const persistedDataset = loadLastProcessedDataset();
    setActiveDataset(persistedDataset);

    if (persistedDataset?.filename) {
      setMessages((prev) => {
        const alreadyHasStatus = prev.some((msg) => msg.content.includes("using your most recently processed dataset"));
        if (alreadyHasStatus) return prev;
        return [
          ...prev,
          {
            role: "assistant",
            content: `✅ I'm using your most recently processed dataset: **${persistedDataset.filename}**. Ask me anything about it.`,
            time: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
          },
        ];
      });
    }
  }, []);

  const handleFileUpload = async (e) => {
    const file = e.target.files[0];
    if (!file) return;

    // Validate file type
    const allowed = [".csv", ".xlsx", ".json", ".txt", ".pdf"];
    const ext = file.name.substring(file.name.lastIndexOf(".")).toLowerCase();
    if (!allowed.includes(ext)) {
      setUploadError(`❌ Unsupported file type: ${ext}. Allowed: ${allowed.join(", ")}`);
      setMessages(prev => [...prev, {
        role: "assistant",
        content: `❌ File upload failed: Unsupported type "${ext}". Please upload: CSV, Excel, JSON, PDF, or TXT.`,
        time: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
      }]);
      return;
    }

    setUploadedFile(file);
    setIndexing(true);
    setUploadError(null);
    setMessages(prev => [...prev, {
      role: "assistant",
      content: `⏳ Uploading and indexing "${file.name}"... This may take a moment.`,
      time: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
    }]);

    try {
      const formData = new FormData();
      formData.append("file", file);

      const res = await fetch(getApiUrl("/upload-dataset"), {
        method: "POST",
        body: formData,
      });

      if (!res.ok) {
        const error = await res.json();
        throw new Error(error.detail || `Upload failed with status ${res.status}`);
      }

      const data = await res.json();
      setIndexing(false);
      setMessages(prev => [...prev, {
        role: "assistant",
        content: `✅ **${file.name}** successfully indexed!\n\n📊 **Stats:**\n• Documents loaded: ${data.documents_loaded}\n• Chunks created: ${data.chunks_indexed}\n• Status: Ready for queries\n\nYou can now ask questions about this dataset!`,
        time: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
      }]);
    } catch (error) {
      setIndexing(false);
      setUploadError(error.message);
      setMessages(prev => [...prev, {
        role: "assistant",
        content: `❌ Upload failed: ${error.message}\n\nPlease check if the backend is running on port 8000.`,
        time: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
      }]);
    }
  };

  const handleSend = async () => {
    if (!input.trim() || loading || !activeDataset?.filename) return;
    const userQuestion = input.trim();
    const userMsg = { role: "user", content: userQuestion, time: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }) };
    setMessages(prev => [...prev, userMsg]);
    setInput("");
    setLoading(true);

    try {
      const res = await fetch(getApiUrl("/chat"), {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ message: userQuestion, history: messages }),
      });

      if (!res.ok) {
        throw new Error(`Server error: ${res.status}`);
      }

      const data = await res.json();
      setMessages(prev => [...prev, {
        role: "assistant",
        content: data.response,
        sources: data.sources && data.sources.length > 0 ? data.sources : null,
        time: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
      }]);
    } catch (error) {
      setMessages(prev => [...prev, {
        role: "assistant",
        content: `❌ Error: ${error.message}\n\nMake sure the backend server is running on http://localhost:8000`,
        time: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
      }]);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="flex flex-col h-full bg-gradient-to-br from-slate-950 via-purple-900/30 to-slate-950">
      {/* Header */}
      <div className="flex items-center justify-between px-6 py-5 border-b border-white/10 bg-gradient-to-r from-black/40 to-purple-950/20 backdrop-blur-md">
        <div className="flex-1">
          <h1 className="text-2xl font-bold bg-gradient-to-r from-cyan-300 to-blue-400 bg-clip-text text-transparent flex items-center gap-3">
            <Brain size={28} className="text-cyan-400" /> Ask Anything
          </h1>
          <p className="text-white/50 text-sm mt-2">{activeDataset?.filename ? `GPT-4 + FAISS RAG • Using ${activeDataset.filename}` : "GPT-4 + FAISS RAG • Process a dataset first"}</p>
        </div>
        <button
          onClick={() => fileRef.current?.click()}
          disabled={indexing}
          className="flex items-center gap-2 px-6 py-3 rounded-xl bg-gradient-to-r from-cyan-500/30 to-blue-500/20 border border-cyan-500/50 text-cyan-200 text-sm font-semibold hover:from-cyan-500/40 hover:to-blue-500/30 hover:border-cyan-500/70 transition-all disabled:opacity-60 disabled:cursor-not-allowed shadow-lg hover:shadow-cyan-500/20"
        >
          {indexing ? (
            <>
              <Loader2 size={18} className="animate-spin" />
              <span>Indexing...</span>
            </>
          ) : (
            <>
              <Upload size={18} />
              {uploadedFile ? (
                <>
                  <CheckCircle2 size={18} className="text-green-400" />
                  <span>{uploadedFile.name.slice(0, 22)}</span>
                </>
              ) : (
                <span>Upload Dataset</span>
              )}
            </>
          )}
        </button>
        <input ref={fileRef} type="file" accept=".csv,.xlsx,.json,.txt,.pdf" className="hidden" onChange={handleFileUpload} />
      </div>

      {/* Messages Container */}
      <div className="flex-1 overflow-y-auto space-y-4 p-6 bg-gradient-to-b from-transparent via-slate-950/20 to-transparent">
        {messages.map((msg, i) => (
          <div key={i} className={`flex gap-4 ${msg.role === "user" ? "flex-row-reverse" : ""} animate-fade-in`}>
            {/* Avatar */}
            <div className={`w-10 h-10 rounded-full flex items-center justify-center shrink-0 mt-0.5 font-bold
              ${msg.role === "assistant" 
                ? "bg-gradient-to-br from-cyan-500/40 to-blue-500/30 border border-cyan-500/60 shadow-lg shadow-cyan-500/20" 
                : "bg-gradient-to-br from-green-500/40 to-emerald-500/30 border border-green-500/60 shadow-lg shadow-green-500/10"}`}>
              {msg.role === "assistant" ? <Bot size={20} className="text-cyan-200" /> : <User size={20} className="text-green-200" />}
            </div>

            {/* Message Content */}
            <div className={`max-w-[75%] flex flex-col gap-2`}>
              <div className={`px-5 py-3.5 rounded-2xl text-sm leading-relaxed backdrop-blur-md
                ${msg.role === "assistant"
                  ? "bg-gradient-to-r from-cyan-500/10 to-blue-500/5 border border-cyan-500/30 text-white/95 shadow-lg"
                  : "bg-gradient-to-r from-green-500/15 to-emerald-500/10 border border-green-500/40 text-white/98 shadow-lg"}`}>
                <div className="whitespace-pre-wrap">
                  {msg.content.split(/(\*\*.*?\*\*)|(\n)/g).map((part, idx) => {
                    if (!part) return null;
                    if (part.startsWith("**") && part.endsWith("**")) {
                      return <strong key={idx} className="font-bold text-white">{part.slice(2, -2)}</strong>;
                    }
                    if (part === "\n") return <br key={idx} />;
                    return <span key={idx}>{part}</span>;
                  })}
                </div>

                {/* Sources */}
                {msg.sources && msg.sources.length > 0 && (
                  <div className="mt-3 pt-3 border-t border-white/15">
                    <p className="text-[11px] font-semibold text-cyan-300/90 mb-2">📎 Sources:</p>
                    <div className="flex flex-wrap gap-1.5">
                      {msg.sources.map((source, idx) => (
                        <span key={idx} className="bg-cyan-500/25 border border-cyan-500/40 text-cyan-100 text-[10px] px-2.5 py-1 rounded-full font-medium">
                          {source}
                        </span>
                      ))}
                    </div>
                  </div>
                )}
              </div>
              <span className="text-[10px] text-white/30 px-2">{msg.time}</span>
            </div>
          </div>
        ))}

        {/* Loading Indicator */}
        {loading && (
          <div className="flex gap-4 animate-fade-in">
            <div className="w-9 h-9 rounded-full bg-gradient-to-br from-cyan-500/30 to-blue-500/30 border border-cyan-500/50 flex items-center justify-center">
              <Bot size={18} className="text-cyan-300" />
            </div>
            <div className="px-4 py-3 rounded-2xl bg-white/[0.08] border border-cyan-500/20">
              <div className="flex gap-1.5 items-center h-5">
                {[0, 150, 300].map(d => (
                  <div key={d} className="w-2 h-2 rounded-full bg-gradient-to-r from-cyan-400 to-blue-400 animate-bounce" style={{ animationDelay: `${d}ms` }} />
                ))}
              </div>
            </div>
          </div>
        )}

        <div ref={bottomRef} />
      </div>

      {/* Input Area */}
      <div className="border-t border-white/10 bg-gradient-to-t from-black/40 to-transparent p-4">
        <div className={`flex gap-3 rounded-2xl p-4 backdrop-blur-md transition-all shadow-lg ${activeDataset?.filename ? "bg-gradient-to-r from-white/[0.08] to-white/[0.05] border border-white/20 hover:border-white/40 focus-within:border-cyan-500/60 focus-within:bg-white/[0.12]" : "bg-white/[0.04] border border-white/10 opacity-70"}`}>
          <input
            value={input}
            onChange={e => setInput(e.target.value)}
            onKeyDown={e => e.key === "Enter" && !e.shiftKey && (e.preventDefault(), handleSend())}
            placeholder={activeDataset?.filename ? "Ask about your dataset... e.g., 'What is the total revenue by region?'" : "Process a dataset first via Quick Start, then ask questions here"}
            className="flex-1 bg-transparent text-sm text-white placeholder-white/40 outline-none font-medium disabled:cursor-not-allowed"
            disabled={!activeDataset?.filename}
          />
          <button
            onClick={handleSend}
            disabled={!input.trim() || loading || !activeDataset?.filename}
            className="px-4 py-2.5 rounded-lg bg-gradient-to-r from-cyan-500 to-blue-500 text-white font-semibold hover:from-cyan-400 hover:to-blue-400 disabled:from-white/20 disabled:to-white/10 disabled:text-white/40 disabled:cursor-not-allowed transition-all flex items-center gap-2 flex-shrink-0 shadow-md hover:shadow-lg hover:shadow-cyan-500/30"
            title="Send message (Enter)"
          >
            <Send size={16} />
            <span className="hidden sm:inline">Send</span>
          </button>
        </div>
        <p className="text-[11px] text-white/30 mt-2 px-2">{activeDataset?.filename ? "Press Enter or click Send • Shift+Enter for new line" : "Process a dataset first via Quick Start, then come back here to ask questions about it"}</p>
      </div>
    </div>
  );
}
