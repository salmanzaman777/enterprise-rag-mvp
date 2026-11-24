import { useCallback, useEffect, useState } from "react";
import { api } from "./api";
import AuthCard from "./components/AuthCard";
import DocumentPanel from "./components/DocumentPanel";
import ChatPanel from "./components/ChatPanel";

export default function App() {
  const [auth, setAuth] = useState(() => {
    const saved = localStorage.getItem("rag_auth");
    return saved ? JSON.parse(saved) : null;
  });
  const [backendStatus, setBackendStatus] = useState("waking");
  const [documents, setDocuments] = useState([]);
  const [selectedDocIds, setSelectedDocIds] = useState([]);

  useEffect(() => {
    let active = true;
    api
      .health()
      .then((res) => active && setBackendStatus(res.status === "ok" ? "online" : "degraded"))
      .catch(() => active && setBackendStatus("offline"));
    return () => {
      active = false;
    };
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
      if (err.status === 401) {
        handleLogout();
      }
    }
  }, [auth?.access_token]);

  useEffect(() => {
    refreshDocuments();
  }, [refreshDocuments]);

  function handleAuthenticated(tokenData) {
    localStorage.setItem("rag_auth", JSON.stringify(tokenData));
    setAuth(tokenData);
  }

  function handleLogout() {
    localStorage.removeItem("rag_auth");
    setAuth(null);
    setDocuments([]);
    setSelectedDocIds([]);
  }

  function handleToggleSelect(docId) {
    setSelectedDocIds((prev) =>
      prev.includes(docId) ? prev.filter((id) => id !== docId) : [...prev, docId]
    );
  }

  return (
    <div className="min-h-screen flex flex-col">
      {/* Header */}
      <header className="bg-slate-900 text-white px-6 py-3.5 flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-lg font-bold tracking-tight">NovaCloud Production RAG Service</h1>
          <p className="text-xs text-slate-300">
            Zero-Cost Enterprise Stack · FastAPI · Qdrant Cosine · Groq + Gemini Failover
          </p>
        </div>

        <div className="flex items-center gap-3">
          <a
            href={`${api.baseUrl}/docs`}
            target="_blank"
            rel="noreferrer"
            className="text-xs px-3 py-1.5 rounded bg-slate-800 hover:bg-slate-700 text-slate-200"
          >
            Swagger /docs
          </a>
          {auth && (
            <div className="flex items-center gap-2 text-xs">
              <span className="text-slate-300">{auth.email}</span>
              <button
                type="button"
                onClick={handleLogout}
                className="px-2.5 py-1 rounded bg-red-600 hover:bg-red-700 text-white font-medium"
              >
                Logout
              </button>
            </div>
          )}
        </div>
      </header>

      {/* Free-tier Wake-up & PII Banners */}
      <div className="px-6 pt-3 max-w-7xl w-full mx-auto space-y-2">
        {backendStatus === "waking" && (
          <div className="px-3.5 py-2 rounded-lg bg-blue-50 border border-blue-200 text-blue-800 text-xs">
            Connecting to backend (/health)... Free-tier Render instances may take ~30s on cold start.
          </div>
        )}
        {backendStatus === "offline" && (
          <div className="px-3.5 py-2 rounded-lg bg-red-50 border border-red-200 text-red-700 text-xs">
            Backend unreachable at {api.baseUrl}. Start FastAPI locally or check deployment URL.
          </div>
        )}
        <div className="px-3.5 py-1.5 rounded-lg bg-slate-100 border border-slate-200 text-slate-600 text-[11px]">
          Privacy Notice: Free cloud LLM APIs are active. Do not upload sensitive PII; toggle{" "}
          <code>USE_OLLAMA=true</code> in <code>.env</code> for 100% local private inference.
        </div>
      </div>

      {/* Main Content */}
      <main className="flex-1 max-w-7xl w-full mx-auto p-6">
        {!auth ? (
          <AuthCard onAuthenticated={handleAuthenticated} />
        ) : (
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
            <div className="lg:col-span-4">
              <DocumentPanel
                token={auth.access_token}
                documents={documents}
                selectedDocIds={selectedDocIds}
                onToggleSelect={handleToggleSelect}
                onRefresh={refreshDocuments}
                onAuthExpired={handleLogout}
              />
            </div>
            <div className="lg:col-span-8">
              <ChatPanel
                token={auth.access_token}
                selectedDocIds={selectedDocIds}
                onAuthExpired={handleLogout}
              />
            </div>
          </div>
        )}
      </main>
    </div>
  );
}
