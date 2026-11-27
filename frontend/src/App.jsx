import { useCallback, useEffect, useState } from "react";
import { api } from "./api";
import AuthCard from "./components/AuthCard";
import DocumentPanel from "./components/DocumentPanel";
import ChatPanel from "./components/ChatPanel";

const HEALTH_MAP = {
  online: { dot: "dl-online-dot", label: "System Online", style: "text-white dl-ring dl-ring-online border-transparent" },
  degraded: { dot: "bg-amber-400 animate-pulse", label: "Limited Service", style: "text-amber-300 border-amber-400/50 dl-ring" },
  waking: { dot: "bg-[#0D8390] animate-pulse", label: "Connecting", style: "text-gray-200 border-gray-600 dl-ring" },
  offline: { dot: "bg-red-500", label: "Offline", style: "text-red-300 border-red-500/60 dl-ring" },
};

const NAV_TABS = [
  { id: "workspace", label: "Workspace" },
  { id: "telemetry", label: "Usage & Health" },
];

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
  const [telemetryPrompted, setTelemetryPrompted] = useState(false);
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
    setTelemetryPrompted(false);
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

  const badge = HEALTH_MAP[healthInfo.status] || HEALTH_MAP.offline;
  const errRate = metrics?.error_rate ?? 0;

  return (
    <div className="min-h-screen flex flex-col">
      {/* Official Deloitte-Style Pure Black Global Header */}
      <header className="sticky top-0 z-30 bg-black text-white border-b border-[#262626]">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 h-14 flex items-center justify-between gap-4">
          <div className="flex items-center gap-6 min-w-0">
            <div className="flex items-baseline gap-2.5 shrink-0 group">
              <span className="text-xl font-bold tracking-tight text-white">
                Sam's<span className="inline-block text-[#86BC25] transition duration-200 group-hover:scale-125 group-hover:drop-shadow-[0_0_8px_#00A3E0]">.</span>
              </span>
              <span className="hidden sm:inline text-xs text-gray-400 border-l border-gray-700 pl-2.5">
                Enterprise Knowledge Assistant
              </span>
            </div>

            {auth && (
              <nav className="flex items-center h-14 gap-3">
                {NAV_TABS.map((tab) => {
                  const highlightTab = tab.id === "telemetry" && telemetryPrompted && view !== "telemetry";
                  return (
                    <button
                      key={tab.id}
                      type="button"
                      data-active={view === tab.id}
                      onClick={() => {
                        setView(tab.id);
                        if (tab.id === "telemetry") setTelemetryPrompted(false);
                      }}
                      className={`dl-nav-tab dl-ring bg-transparent border border-transparent text-xs font-semibold px-2.5 py-1.5 rounded-none hover:-translate-y-[0.5px] hover:text-white active:scale-[0.99] focus-visible:outline-none transition ${
                        highlightTab ? "dl-ring-active text-white" : ""
                      } ${
                        view === tab.id
                          ? "text-white"
                          : "text-gray-300"
                      }`}
                    >
                      {tab.label}
                    </button>
                  );
                })}
              </nav>
            )}
          </div>

          <div className="flex items-center gap-2.5 shrink-0">
            <button
              type="button"
              onClick={checkHealth}
              title="Service connection status (click to refresh)"
              className={`bg-transparent flex items-center gap-2 px-2.5 py-1 text-xs font-semibold border rounded-none hover:-translate-y-[0.5px] active:scale-[0.99] focus-visible:outline-none transition ${badge.style}`}
            >
              <span className={`w-2 h-2 rounded-full ${badge.dot}`} />
              <span>{badge.label}</span>
            </button>

            <a
              href={`${api.baseUrl}/docs`}
              target="_blank"
              rel="noreferrer"
              className="hidden sm:inline-block dl-ring bg-transparent text-xs font-semibold px-2.5 py-1 border border-gray-700 text-gray-200 hover:text-white hover:-translate-y-[0.5px] active:scale-[0.99] focus-visible:outline-none rounded-none transition"
            >
              System Guide ↗
            </a>

            {auth && (
              <div className="flex items-center gap-2.5 pl-2.5 border-l border-gray-800">
                <span className="text-xs text-gray-300 hidden lg:inline">{auth.email}</span>
                <button
                  type="button"
                  onClick={handleLogout}
                  className="dl-ring bg-transparent text-xs font-semibold px-2.5 py-1 border border-red-500/50 text-red-300 hover:text-red-200 hover:-translate-y-[0.5px] active:scale-[0.99] focus-visible:outline-none rounded-none transition"
                >
                  Sign Out
                </button>
              </div>
            )}
          </div>
        </div>
      </header>

      {/* Slim Structural Status Strip */}
      <div className="px-4 sm:px-6 pt-3 max-w-7xl w-full mx-auto space-y-2">
        {healthInfo.status === "offline" && (
          <div className="px-4 py-2 dl-tag-red rounded-sm text-xs flex items-center justify-between">
            <span>Unable to connect to the assistant service right now. Please try again in a moment.</span>
            <button type="button" onClick={checkHealth} className="underline font-bold">Retry</button>
          </div>
        )}
        {showNotice && (
          <div className="px-4 py-2 dl-card border-l-4 border-l-[#86BC25] text-xs text-[#53565A] flex items-center justify-between gap-3">
            <span>
              <strong className="text-black">Privacy Notice:</strong> Please avoid uploading confidential personal or regulated customer information.
            </span>
            <button type="button" onClick={() => setShowNotice(false)} className="text-gray-400 hover:text-black">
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
          <div className="space-y-5 dl-enter">
            <section className="dl-card border-t-[3px] border-t-[#86BC25] p-6 space-y-5">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div>
                  <p className="dl-label text-[#26890D]">Platform Overview · Usage & Health</p>
                  <h2 className="text-2xl font-bold text-black mt-1">
                    Workspace Activity & Availability
                  </h2>
                  <p className="text-sm text-[#53565A] mt-0.5">
                    Live response speed, activity summary, and readiness across all workspace services.
                  </p>
                </div>
                <button
                  type="button"
                  onClick={() => { checkHealth(); loadMetrics(); }}
                  className="dl-btn-outline dl-btn-state dl-ring px-4 py-2 text-xs font-bold"
                >
                  ↻ Refresh Status
                </button>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
                {[
                  { label: "Questions & Actions", value: metrics?.total_requests ?? 0, sub: `${(errRate * 100).toFixed(1)}% failed` },
                  {
                    label: "Typical / Peak Speed",
                    value: `${((metrics?.latency_p50_ms ?? 0) / 1000).toFixed(2)}s / ${((metrics?.latency_p95_ms ?? 0) / 1000).toFixed(2)}s`,
                    sub: "Target under 2.0 seconds",
                  },
                  {
                    label: "Data Processed",
                    value: `${((metrics?.total_input_tokens ?? 0) + (metrics?.total_output_tokens ?? 0)).toLocaleString()} units`,
                    sub: "Total text reviewed & drafted",
                  },
                  { label: "Monthly Plan Cost", value: `$${(metrics?.estimated_cost_usd ?? 0).toFixed(2)}`, sub: "Included Complimentary Plan", accent: "text-[#046A38]" },
                ].map((card) => (
                  <div key={card.label} className="dl-subcard dl-interactive dl-ring border-t-2 border-t-black p-4 space-y-1">
                    <p className={`text-2xl font-bold tabular-nums ${card.accent || "text-black"}`}>{card.value}</p>
                    <p className="dl-label text-[#53565A]">{card.label}</p>
                    <p className="text-xs text-[#53565A]">{card.sub}</p>
                  </div>
                ))}
              </div>
            </section>

            <section className="dl-card p-6 overflow-x-auto">
              <h3 className="text-lg font-bold text-black mb-4">
                Service Availability
              </h3>
              <table className="w-full text-left text-xs border-collapse">
                <thead>
                  <tr className="border-b-2 border-black dl-label text-[#53565A]">
                    <th className="py-2.5 pr-4">Capability</th>
                    <th className="py-2.5 pr-4">Description</th>
                    <th className="py-2.5">Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#e6e6e6]">
                  {[
                    { layer: "Account & Document Vault", detail: "Private user accounts and uploaded document records", ok: Boolean(healthInfo.database) && healthInfo.status === "online" },
                    { layer: "Smart Document Search", detail: "Automated document reading and passage matching", ok: Boolean(healthInfo.vector_db) && healthInfo.status === "online" },
                    { layer: "AI Answer Assistant", detail: "Automated answer drafting with automatic backup failover", ok: healthInfo.status === "online" },
                    { layer: "Session Reliability", detail: `${metrics?.error_count ?? 0} recorded issue(s) across session`, ok: errRate < 0.05 },
                  ].map((row) => (
                    <tr key={row.layer}>
                      <td className="py-3 pr-4 font-bold text-black">{row.layer}</td>
                      <td className="py-3 pr-4 text-[#53565A]">{row.detail}</td>
                      <td className="py-3">
                        <span className={`dl-label inline-flex items-center gap-1.5 px-2 py-0.5 rounded-sm ${row.ok ? "dl-tag-green" : "dl-tag-amber"}`}>
                          <span className={`w-1.5 h-1.5 rounded-full ${row.ok ? "bg-[#26890D]" : "bg-amber-500"}`} />
                          {row.ok ? "Healthy" : "Check"}
                        </span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </section>
          </div>
        ) : (
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 items-start">
            <aside className="lg:col-span-4">
              <DocumentPanel
                token={auth.access_token}
                documents={documents}
                selectedDocIds={selectedDocIds}
                onToggleSelect={handleToggleSelect}
                onClearSelection={() => setSelectedDocIds([])}
                onRefresh={refreshDocuments}
                onAuthExpired={handleLogout}
              />
            </aside>
            <div className="lg:col-span-8">
              <ChatPanel
                token={auth.access_token}
                selectedDocIds={selectedDocIds}
                documentsCount={documents.length}
                onAnswerReady={() => setTelemetryPrompted(true)}
                onAuthExpired={handleLogout}
              />
            </div>
          </div>
        )}
      </main>
    </div>
  );
}
