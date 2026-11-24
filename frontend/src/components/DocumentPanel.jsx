import { useRef, useState } from "react";
import { api } from "../api";

export default function DocumentPanel({
  token,
  documents,
  selectedDocIds,
  onToggleSelect,
  onRefresh,
  onAuthExpired,
}) {
  const fileInputRef = useRef(null);
  const [dragging, setDragging] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [statusMsg, setStatusMsg] = useState(null);

  async function processUpload(file) {
    if (!file) return;
    setUploading(true);
    setStatusMsg(null);
    try {
      const res = await api.uploadDocument(file, token);
      const warnNote =
        res.warnings && res.warnings.length > 0
          ? ` (Guardrail note: ${res.warnings.join(" ")})`
          : "";
      setStatusMsg({
        type: "success",
        text: `HTTP 201: Uploaded '${res.filename}' (${res.chunk_count} chunks)${warnNote}`,
      });
      await onRefresh();
    } catch (err) {
      if (err.status === 401) {
        onAuthExpired();
        return;
      }
      setStatusMsg({
        type: "error",
        text: `HTTP ${err.status || 400}: ${err.message}`,
      });
    } finally {
      setUploading(false);
    }
  }

  async function handleDelete(docId, filename) {
    setStatusMsg(null);
    try {
      await api.deleteDocument(docId, token);
      setStatusMsg({
        type: "success",
        text: `HTTP 204: Deleted '${filename}' and purged all Qdrant vectors.`,
      });
      await onRefresh();
    } catch (err) {
      if (err.status === 401) {
        onAuthExpired();
        return;
      }
      setStatusMsg({ type: "error", text: `HTTP ${err.status || 500}: ${err.message}` });
    }
  }

  return (
    <div className="bg-white rounded-xl shadow-sm border border-slate-200 p-5 flex flex-col gap-4">
      <div>
        <h2 className="text-base font-bold text-slate-800">1. Knowledge Base Documents</h2>
        <p className="text-xs text-slate-500">
          Supported: PDF, DOCX, PPTX, MD, TXT (Max 15 MB / 50 PDF pages)
        </p>
      </div>

      {/* Drag-and-Drop Zone */}
      <div
        onDragOver={(e) => {
          e.preventDefault();
          setDragging(true);
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={(e) => {
          e.preventDefault();
          setDragging(false);
          const dropped = e.dataTransfer.files?.[0];
          processUpload(dropped);
        }}
        onClick={() => fileInputRef.current?.click()}
        className={`cursor-pointer border-2 border-dashed rounded-lg p-5 text-center transition ${
          dragging ? "border-blue-500 bg-blue-50" : "border-slate-300 hover:border-blue-400 bg-slate-50"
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
        <p className="text-sm font-medium text-slate-700">
          {uploading ? "Parsing, Chunking & Embedding..." : "Drop a file here or click to upload"}
        </p>
        <p className="text-xs text-slate-400 mt-1">SHA-256 duplicate & hidden injection checks run automatically</p>
      </div>

      {statusMsg && (
        <div
          className={`p-3 rounded-lg text-xs border ${
            statusMsg.type === "error"
              ? "bg-red-50 border-red-200 text-red-700"
              : "bg-emerald-50 border-emerald-200 text-emerald-800"
          }`}
        >
          {statusMsg.text}
        </div>
      )}

      {/* Document List */}
      <div className="space-y-2 max-h-[380px] overflow-y-auto">
        <div className="flex justify-between items-center text-xs font-semibold text-slate-500 uppercase tracking-wider">
          <span>Your Documents ({documents.length})</span>
          {selectedDocIds.length > 0 && (
            <span className="text-blue-600">{selectedDocIds.length} filtered</span>
          )}
        </div>

        {documents.length === 0 ? (
          <p className="text-xs text-slate-400 italic py-4 text-center">
            No documents uploaded yet. Upload your files above to begin.
          </p>
        ) : (
          documents.map((doc) => {
            const checked = selectedDocIds.includes(doc.doc_id);
            return (
              <div
                key={doc.doc_id}
                className="flex items-start justify-between gap-2 p-2.5 rounded-lg border border-slate-200 bg-slate-50/60"
              >
                <label className="flex items-start gap-2 cursor-pointer min-w-0 flex-1">
                  <input
                    type="checkbox"
                    checked={checked}
                    onChange={() => onToggleSelect(doc.doc_id)}
                    className="mt-1 rounded text-blue-600"
                  />
                  <div className="min-w-0">
                    <p className="text-xs font-semibold text-slate-800 truncate" title={doc.filename}>
                      {doc.filename}
                    </p>
                    <p className="text-[11px] text-slate-500">
                      {doc.file_type.toUpperCase()} · {doc.chunk_count} chunks ·{" "}
                      {(doc.file_size_bytes / 1024).toFixed(1)} KB
                    </p>
                  </div>
                </label>
                <button
                  type="button"
                  onClick={() => handleDelete(doc.doc_id, doc.filename)}
                  className="text-xs px-2 py-1 rounded text-red-600 hover:bg-red-50 border border-transparent hover:border-red-200"
                >
                  Delete
                </button>
              </div>
            );
          })
        )}
      </div>
    </div>
  );
}
