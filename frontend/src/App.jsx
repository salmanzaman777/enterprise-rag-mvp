import { useCallback, useEffect, useState } from "react";
import { api } from "./api";
import AuthCard from "./components/AuthCard";
import DocumentPanel from "./components/DocumentPanel";
import ChatPanel from "./components/ChatPanel";

const STATUS_BADGE = {
  online: { dot: "bg-emerald-400 shadow-[0_0_8px_#34d399]", text: "System Online", style: "text-emerald-300 border-emerald-500/30 bg-emerald-500/10" },
  degraded: { dot: "bg-amber-400", text: "Degraded", style: "text-amber-300 border-amber-500/30 bg-amber-500/10" },
  waking: { dot: "bg-cyan-400 animate-pulse", text: "Connecting...", style: "text-cyan-300 border-cyan-500/30 bg-cyan-500/10" },
  offline: { dot: "bg-rose-400", text: "Backend Offline", style: "text-rose-300 border-rose-500/30 bg-rose-500/10" },
};

export default function App() {
  const [auth, setAuth] = useState(() => {
    const saved = localStorage.getItem("rag_auth");
    return saved ? JSON.parse(saved) : null;
  });
  const [healthInfo, setHealthInfo] = useState({ status: "waking" });
  const [view, setView] = useState("workspace");
  const [metrics, setMetrics] = useState(null);
  const [documents, setDocuments] = useState([]);
  const [selectedDocIds, setSelectedDocIds] = useState([]);
  const [showNotice, setShowNotice] = useState(true);

  const checkHealth = useCallback(async () => {
    setHealthInfo((prev) => ({ ...prev, status: "waking" }));
    try {
      const res = await api.health();
      setHealthInfo({ ...res, status: res.status === "ok" ? "online" : "degraded" });
    } catch {
      setHealthInfo({ status: "offline" });
    }
  }, []);

  const loadMetrics = useCallback(async () => {
    try {
      setMetrics(await api.metrics());
    } catch {
      setMetrics(null);
    }
  }, []);

  useEffect(() => {
    checkHealth();
  }, [checkHealth]);

  useEffect(() => {
    if (view === "telemetry") loadMetrics();
  }, [view, loadMetrics]);

  const handleLogout = useCallback(() => {
    localStorage.removeItem("rag_auth");
    setAuth(null);
    setDocuments([]);
    setSelectedDocIds([]);
    setView("workspace");
  }, []);

  const refreshDocuments = useCallback(async () => {
    if (!auth?.access_token) return;
    try {
      const data = await api.listDocuments(auth.access_token);
      const docs = data.documents || [];
      setDocuments(docs);
      const validIds = new Set(docs.map((d) => d.doc_id));
      setSelectedDocIds((prev) => prev.filter((id) => validIds.has(id)));
    } catch (err) {
      if (err.status === 401) handleLogout();
    }
  }, [auth?.access_token, handleLogout]);

  useEffect(() => {
    refreshDocuments();
  }, [refreshDocuments]);

  function handleAuthenticated(tokenData) {
    localStorage.setItem("rag_auth", JSON.stringify(tokenData));
    setAuth(tokenData);
  }

  function handleToggleSelect(docId) {
    setSelectedDocIds((prev) =>
      prev.includes(docId) ? prev.filter((id) => id !== docId) : [...prev, docId]
    );
  }

  const badge = STATUS_BADGE[healthInfo.status] || STATUS_BADGE.offline;

  return (
    <div className="min-h-screen flex flex-col">
      {/* Top Frosted Navigation Bar */}
      <header className="sticky top-0 z-30 glass-panel border-x-0 border-t-0 rounded-none px-4 sm:px-6 py-3">
        <div className="max-w-7xl mx-auto flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <div className="w-9 h-9 rounded-xl bg-gradient-to-br from-cyan-400/25 to-indigo-500/30 border border-cyan-400/30 flex items-center justify-center shadow-inner">
              <svg className="w-5 h-5 text-cyan-300" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.8}>
                <path strokeLinecap="round" strokeLinejoin="round" d="M12 3l8 4.5v9L12 21l-8-4.5v-9L12 3z" />
                <path strokeLinecap="round" strokeLinejoin="round" d="M12 12l8-4.5M12 12v9M12 12L4 7.5" />
              </svg>
            </div>
            <div>
              <h1 className="text-sm sm:text-base font-semibold tracking-tight text-white">
                NovaCloud <span className="text-cyan-300 font-normal">RAG Console</span>
              </h1>
              <p className="text-[11px] text-slate-400 hidden sm:block">
                FastAPI · Qdrant Cosine · Groq + Gemini Failover
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {auth && (
              <nav className="flex items-center glass-subtle rounded-lg p-0.5 mr-1">
                {["workspace", "telemetry"].map((tab) => (
                  <button
                    key={tab}
                    type="button"
                    onClick={() => setView(tab)}
                    className={`px-3 py-1 rounded-md text-xs font-medium capitalize transition ${
                      view === tab
                        ? "bg-cyan-500/20 text-cyan-200 border border-cyan-400/30"
                        : "text-slate-400 hover:text-slate-200"
                    }`}
                  >
                    {tab}
                  </button>
                ))}
              </nav>
            )}

            <button
              type="button"
              onClick={checkHealth}
              title={`DB: ${healthInfo.database || "-"} | Vector: ${healthInfo.vector_db || "-"} (click to refresh)`}
              className={`flex items-center gap-2 px-2.5 py-1 rounded-full text-xs border transition hover:brightness-110 ${badge.style}`}
            >
              <span className={`w-1.5 h-1.5 rounded-full ${badge.dot}`} />
              <span>{badge.text}</span>
            </button>

            <a
              href={`${api.baseUrl}/docs`}
              target="_blank"
              rel="noreferrer"
              className="text-xs px-3 py-1.5 rounded-lg glass-subtle text-slate-200 hover:border-cyan-400/40 hover:text-cyan-200 transition"
            >
              Swagger /docs ↗
            </a>

            {auth && (
              <div className="flex items-center gap-2 pl-2 border-l border-white/10">
                <span className="text-xs text-slate-300 hidden md:inline">{auth.email}</span>
                <button
                  type="button"
                  onClick={handleLogout}
                  className="text-xs px-2.5 py-1.5 rounded-lg bg-rose-500/15 hover:bg-rose-500/25 text-rose-200 border border-rose-500/30 transition"
                >
                  Sign Out
                </button>
              </div>
            )}
          </div>
        </div>
      </header>

      {/* Status & Privacy Strip */}
      <div className="px-4 sm:px-6 pt-3 max-w-7xl w-full mx-auto space-y-2">
        {healthInfo.status === "offline" && (
          <div className="px-3.5 py-2 rounded-xl bg-rose-500/10 border border-rose-500/30 text-rose-200 text-xs flex items-center justify-between">
            <span>Backend unreachable at {api.baseUrl}. Start FastAPI locally or verify connection.</span>
            <button type="button" onClick={checkHealth} className="underline font-medium">Retry</button>
          </div>
        )}
        {showNotice && (
          <div className="px-3.5 py-1.5 rounded-xl glass-subtle text-slate-400 text-[11px] flex items-center justify-between gap-3">
            <span>
              Cloud free-tier active: avoid sensitive PII, or set <code className="text-cyan-300">USE_OLLAMA=true</code> in <code className="text-cyan-300">.env</code> for local inference.
            </span>
            <button type="button" onClick={() => setShowNotice(false)} className="text-slate-500 hover:text-slate-300">
              ✕
            </button>
          </div>
        )}
      </div>

      {/* Main Content */}
      <main className="flex-1 max-w-7xl w-full mx-auto p-4 sm:p-6">
        {!auth ? (
          <AuthCard onAuthenticated={handleAuthenticated} />
        ) : view === "telemetry" ? (
          <div className="glass-panel rounded-2xl p-6 space-y-5">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <h2 className="text-base font-semibold text-white">Live Service Telemetry</h2>
                <p className="text-xs text-slate-400">Rolling request latency, token usage, and infrastructure health</p>
              </div>
              <button
                type="button"
                onClick={() => { checkHealth(); loadMetrics(); }}
                className="px-3 py-1.5 rounded-lg text-xs glass-subtle text-cyan-200 hover:border-cyan-400/40 transition"
              >
                Refresh Metrics
              </button>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
              {[
                { label: "Total Requests", value: metrics?.total_requests ?? 0, sub: `Error rate: ${((metrics?.error_rate ?? 0) * 100).toFixed(1)}%` },
                { label: "Latency (p50 / p95)", value: `${metrics?.latency_p50_ms ?? 0} / ${metrics?.latency_p95_ms ?? 0} ms`, sub: "Target < 2000 ms" },
                { label: "Tokens (In / Out)", value: `${metrics?.total_input_tokens ?? 0} / ${metrics?.total_output_tokens ?? 0}`, sub: healthInfo.llm_mode || "Dual-LLM" },
                { label: "Cloud Cost", value: `$${(metrics?.estimated_cost_usd ?? 0).toFixed(2)}`, sub: `DB: ${healthInfo.database || "-"} · Vec: ${healthInfo.vector_db || "-"}` },
              ].map((card) => (
                <div key={card.label} className="glass-subtle rounded-xl p-4 space-y-1">
                  <p className="text-[11px] uppercase tracking-wider text-slate-400">{card.label}</p>
                  <p className="text-lg font-semibold text-white tabular-nums">{card.value}</p>
                  <p className="text-xs text-slate-400">{card.sub}</p>
                </div>
              ))}
            </div>
          </div>
        ) : (
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 items-start">
            <div className="lg:col-span-4">
              <DocumentPanel
                token={auth.access_token}
                documents={documents}
                selectedDocIds={selectedDocIds}
                onToggleSelect={handleToggleSelect}
                onClearSelection={() => setSelectedDocIds([])}
                onRefresh={refreshDocuments}
                onAuthExpired={handleLogout}
              />
            </div>
            <div className="lg:col-span-8">
              <ChatPanel
                token={auth.access_token}
                selectedDocIds={selectedDocIds}
                documentsCount={documents.length}
                onAuthExpired={handleLogout}
              />
            </div>
          </div>
        )}
      </main>
    </div>
  );
}
