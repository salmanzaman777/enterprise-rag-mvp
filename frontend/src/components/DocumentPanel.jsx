import { useRef, useState } from "react";
import { api } from "../api";

const TYPE_STYLES = {
  pdf: "bg-rose-500/15 text-rose-300 border-rose-500/30",
  docx: "bg-blue-500/15 text-blue-300 border-blue-500/30",
  pptx: "bg-amber-500/15 text-amber-300 border-amber-500/30",
  md: "bg-emerald-500/15 text-emerald-300 border-emerald-500/30",
  txt: "bg-slate-500/20 text-slate-300 border-slate-400/30",
};

export default function DocumentPanel({
  token,
  documents,
  selectedDocIds,
  onToggleSelect,
  onClearSelection,
  onRefresh,
  onAuthExpired,
}) {
  const fileInputRef = useRef(null);
  const [dragging, setDragging] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [deletingId, setDeletingId] = useState(null);
  const [query, setQuery] = useState("");
  const [statusMsg, setStatusMsg] = useState(null);

  async function processUpload(file) {
    if (!file) return;
    setUploading(true);
    setStatusMsg(null);
    try {
      const res = await api.uploadDocument(file, token);
      const warnNote =
        res.warnings && res.warnings.length > 0
          ? ` Guardrail: ${res.warnings.join(" ")}`
          : "";
      setStatusMsg({
        type: res.warnings?.length ? "warn" : "success",
        text: `HTTP 201 · Indexed '${res.filename}' (${res.chunk_count} chunks).${warnNote}`,
      });
      await onRefresh();
    } catch (err) {
      if (err.status === 401) return onAuthExpired();
      setStatusMsg({ type: "error", text: `HTTP ${err.status || 400} · ${err.message}` });
    } finally {
      setUploading(false);
    }
  }

  async function handleDelete(docId, filename) {
    setDeletingId(docId);
    setStatusMsg(null);
    try {
      await api.deleteDocument(docId, token);
      setStatusMsg({
        type: "success",
        text: `HTTP 204 · Deleted '${filename}' and purged its Qdrant vectors.`,
      });
      await onRefresh();
    } catch (err) {
      if (err.status === 401) return onAuthExpired();
      setStatusMsg({ type: "error", text: `HTTP ${err.status || 500} · ${err.message}` });
    } finally {
      setDeletingId(null);
    }
  }

  const filteredDocs = documents.filter((d) =>
    d.filename.toLowerCase().includes(query.trim().toLowerCase())
  );

  return (
    <section className="glass-panel rounded-2xl p-5 flex flex-col gap-4">
      <div className="flex items-center justify-between gap-2">
        <div>
          <h2 className="text-sm font-semibold text-white">1. Knowledge Base</h2>
          <p className="text-[11px] text-slate-400">PDF · DOCX · PPTX · MD · TXT (Max 15 MB)</p>
        </div>
        <span className="text-xs px-2.5 py-0.5 rounded-full glass-subtle text-cyan-300 tabular-nums">
          {documents.length} {documents.length === 1 ? "doc" : "docs"}
        </span>
      </div>

      {/* Drag-and-Drop Zone */}
      <div
        onDragOver={(e) => { e.preventDefault(); setDragging(true); }}
        onDragLeave={() => setDragging(false)}
        onDrop={(e) => {
          e.preventDefault();
          setDragging(false);
          processUpload(e.dataTransfer.files?.[0]);
        }}
        onClick={() => !uploading && fileInputRef.current?.click()}
        className={`cursor-pointer border border-dashed rounded-xl p-5 text-center transition ${
          dragging
            ? "border-cyan-400 bg-cyan-500/10 shadow-[0_0_25px_rgba(34,211,238,0.18)]"
            : "border-slate-500/40 hover:border-cyan-400/50 glass-subtle"
        }`}
      >
        <input
          ref={fileInputRef}
          type="file"
          className="hidden"
          accept=".pdf,.docx,.pptx,.md,.txt"
          onChange={(e) => {
            processUpload(e.target.files?.[0]);
            e.target.value = "";
          }}
        />
        <div className="mx-auto mb-2 w-8 h-8 rounded-lg bg-cyan-500/15 border border-cyan-400/30 flex items-center justify-center text-cyan-300">
          {uploading ? (
            <span className="w-4 h-4 border-2 border-cyan-300 border-t-transparent rounded-full animate-spin" />
          ) : (
            <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
              <path strokeLinecap="round" strokeLinejoin="round" d="M4 16v2a2 2 0 002 2h12a2 2 0 002-2v-2M12 4v12m0-12l-4 4m4-4l4 4" />
            </svg>
          )}
        </div>
        <p className="text-xs font-medium text-slate-200">
          {uploading ? "Parsing, Chunking & Embedding..." : "Drop a document here or click to upload"}
        </p>
        <p className="text-[11px] text-slate-400 mt-1">Auto SHA-256 deduplication & injection shield</p>
      </div>

      {statusMsg && (
        <div
          className={`p-3 rounded-xl text-xs border flex items-start justify-between gap-2 ${
            statusMsg.type === "error"
              ? "bg-rose-500/15 border-rose-500/30 text-rose-200"
              : statusMsg.type === "warn"
              ? "bg-amber-500/15 border-amber-500/30 text-amber-200"
              : "bg-emerald-500/15 border-emerald-500/30 text-emerald-200"
          }`}
        >
          <span>{statusMsg.text}</span>
          <button type="button" onClick={() => setStatusMsg(null)} className="opacity-70 hover:opacity-100">
            ✕
          </button>
        </div>
      )}

      {/* Search & Scope Filter Bar */}
      {documents.length > 0 && (
        <div className="space-y-2">
          <div className="flex items-center gap-2">
            <input
              type="text"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Filter uploaded files..."
              className="flex-1 px-3 py-1.5 rounded-lg text-xs glass-input"
            />
            {selectedDocIds.length > 0 && (
              <button
                type="button"
                onClick={onClearSelection}
                className="text-[11px] px-2.5 py-1.5 rounded-lg bg-cyan-500/15 text-cyan-200 border border-cyan-400/30 hover:bg-cyan-500/25 whitespace-nowrap"
              >
                Clear ({selectedDocIds.length})
              </button>
            )}
          </div>
          <p className="text-[11px] text-slate-400">
            {selectedDocIds.length > 0
              ? `Scoping Q&A to ${selectedDocIds.length} checked document(s).`
              : "Check documents below to restrict search scope (optional)."}
          </p>
        </div>
      )}

      {/* Document List */}
      <div className="space-y-2 max-h-[380px] overflow-y-auto pr-1">
        {documents.length === 0 ? (
          <p className="text-xs text-slate-400 italic py-6 text-center glass-subtle rounded-xl">
            No documents indexed yet. Upload files above to start asking grounded questions.
          </p>
        ) : filteredDocs.length === 0 ? (
          <p className="text-xs text-slate-400 py-4 text-center">No files match "{query}".</p>
        ) : (
          filteredDocs.map((doc) => {
            const checked = selectedDocIds.includes(doc.doc_id);
            const extStyle = TYPE_STYLES[doc.file_type] || TYPE_STYLES.txt;
            return (
              <div
                key={doc.doc_id}
                className={`flex items-start justify-between gap-2 p-3 rounded-xl border transition ${
                  checked
                    ? "bg-cyan-500/10 border-cyan-400/35"
                    : "glass-subtle hover:border-white/15"
                }`}
              >
                <label className="flex items-start gap-2.5 cursor-pointer min-w-0 flex-1">
                  <input
                    type="checkbox"
                    checked={checked}
                    onChange={() => onToggleSelect(doc.doc_id)}
                    className="mt-1 rounded border-slate-600 bg-slate-900 text-cyan-400 focus:ring-cyan-400"
                  />
                  <div className="min-w-0 space-y-1">
                    <p className="text-xs font-medium text-slate-100 truncate" title={doc.filename}>
                      {doc.filename}
                    </p>
                    <div className="flex flex-wrap items-center gap-1.5 text-[11px] text-slate-400 tabular-nums">
                      <span className={`px-1.5 py-0.2 rounded border text-[10px] font-semibold uppercase ${extStyle}`}>
                        {doc.file_type}
                      </span>
                      <span>{doc.chunk_count} chunks</span>
                      <span>·</span>
                      <span>{(doc.file_size_bytes / 1024).toFixed(1)} KB</span>
                    </div>
                  </div>
                </label>
                <button
                  type="button"
                  disabled={deletingId === doc.doc_id}
                  onClick={() => handleDelete(doc.doc_id, doc.filename)}
                  className="text-[11px] px-2.5 py-1 rounded-lg text-rose-300 hover:bg-rose-500/15 border border-transparent hover:border-rose-500/30 disabled:opacity-40 transition"
                >
                  {deletingId === doc.doc_id ? "..." : "Delete"}
                </button>
              </div>
            );
          })
        )}
      </div>
    </section>
  );
}
