import { useRef, useState } from "react";
import { api } from "../api";

const TYPE_STYLES = {
  pdf: "dl-tag-red",
  docx: "dl-tag-blue",
  pptx: "dl-tag-amber",
  md: "dl-tag-green",
  txt: "bg-[#f4f4f4] text-[#53565A] border border-[#d0d0ce]",
};

const TYPE_LABELS = {
  pdf: "PDF",
  docx: "Word",
  pptx: "PowerPoint",
  md: "Notes",
  txt: "Text",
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
          ? ` Safety notice: ${res.warnings.join(" ")}`
          : "";
      setStatusMsg({
        type: res.warnings?.length ? "warn" : "success",
        text: `Added '${res.filename}' (${res.chunk_count} searchable sections).${warnNote}`,
      });
      await onRefresh();
    } catch (err) {
      if (err.status === 401) return onAuthExpired();
      setStatusMsg({ type: "error", text: err.message });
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
        text: `Removed '${filename}' permanently from your workspace.`,
      });
      await onRefresh();
    } catch (err) {
      if (err.status === 401) return onAuthExpired();
      setStatusMsg({ type: "error", text: err.message });
    } finally {
      setDeletingId(null);
    }
  }

  const filteredDocs = documents.filter((d) =>
    d.filename.toLowerCase().includes(query.trim().toLowerCase())
  );

  return (
    <section className="dl-card border-t-[3px] border-t-black p-5 flex flex-col gap-4">
      <div className="flex items-center justify-between gap-2 pb-3 border-b border-[#e6e6e6]">
        <div>
          <p className="dl-label text-[#53565A]">Company Library</p>
          <h2 className="text-base font-bold text-black mt-0.5">
            1. Upload Documents
          </h2>
        </div>
        <span className="dl-label px-2 py-1 rounded-sm dl-tag-green tabular-nums">
          {documents.length} {documents.length === 1 ? "file" : "files"}
        </span>
      </div>

      {/* Upload Zone */}
      <div
        onDragOver={(e) => { e.preventDefault(); setDragging(true); }}
        onDragLeave={() => setDragging(false)}
        onDrop={(e) => {
          e.preventDefault();
          setDragging(false);
          processUpload(e.dataTransfer.files?.[0]);
        }}
        onClick={() => !uploading && fileInputRef.current?.click()}
        className={`group cursor-pointer border border-dashed rounded-sm p-4 text-center dl-interactive dl-ring ${
          dragging
            ? "border-[#86BC25] bg-[#86BC25]/10 scale-[1.01] dl-ring-active"
            : documents.length === 0
            ? "border-[#b8b8b6] dl-subcard dl-ring-active"
            : "border-[#b8b8b6] dl-subcard"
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
            e.target.blur();
          }}
        />
        <div className="mx-auto mb-2 w-8 h-8 rounded-sm bg-black text-[#86BC25] flex items-center justify-center transition duration-200 group-hover:scale-110 group-hover:shadow-[0_0_12px_rgba(134,188,37,0.45)]">
          {uploading ? (
            <span className="w-4 h-4 border-2 border-[#86BC25] border-t-transparent rounded-full animate-spin" />
          ) : (
            <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
              <path strokeLinecap="round" strokeLinejoin="round" d="M4 16v2a2 2 0 002 2h12a2 2 0 002-2v-2M12 4v12m0-12l-4 4m4-4l4 4" />
            </svg>
          )}
        </div>
        <p className="text-xs font-bold text-black">
          {uploading ? "Reading & preparing document..." : "Drop document or click to upload"}
        </p>
        <p className="text-[11px] text-[#53565A] mt-0.5">
          PDF · Word · PowerPoint · Notes & Text · Up to 15 MB
        </p>
      </div>

      {statusMsg && (
        <div
          className={`p-3 rounded-sm text-xs font-semibold flex items-start justify-between gap-2 ${
            statusMsg.type === "error"
              ? "dl-tag-red"
              : statusMsg.type === "warn"
              ? "dl-tag-amber"
              : "dl-tag-green"
          }`}
        >
          <span>{statusMsg.text}</span>
          <button type="button" onClick={() => setStatusMsg(null)} className="opacity-70 hover:opacity-100">
            ✕
          </button>
        </div>
      )}

      {documents.length > 0 && (
        <div className="space-y-1.5">
          <div className="flex items-center gap-2">
            <div className="dl-ring rounded-sm flex-1">
              <input
                type="text"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder="Search uploaded files..."
                className="w-full px-3 py-1.5 text-xs dl-input"
              />
            </div>
            {selectedDocIds.length > 0 && (
              <button
                type="button"
                onClick={onClearSelection}
                className="dl-label px-2.5 py-1.5 dl-btn-outline dl-btn-state dl-ring whitespace-nowrap"
              >
                Clear ({selectedDocIds.length})
              </button>
            )}
          </div>
          <p className="text-[11px] text-[#53565A]">
            {selectedDocIds.length > 0
              ? `Answers will focus on the ${selectedDocIds.length} selected file(s).`
              : "Select files below to narrow where answers come from."}
          </p>
        </div>
      )}

      {/* Document Rows */}
      <div className="space-y-2 max-h-[430px] overflow-y-auto pr-1">
        {documents.length === 0 ? (
          <p className="text-xs text-[#53565A] italic py-6 text-center dl-subcard">
            No documents uploaded yet. Add files above to get started.
          </p>
        ) : filteredDocs.length === 0 ? (
          <p className="text-xs text-[#53565A] py-4 text-center">No files match "{query}".</p>
        ) : (
          filteredDocs.map((doc, idx) => {
            const checked = selectedDocIds.includes(doc.doc_id);
            const extStyle = TYPE_STYLES[doc.file_type] || TYPE_STYLES.txt;
            return (
              <div
                key={doc.doc_id}
                className={`p-3 rounded-sm border dl-interactive dl-ring ${
                  checked
                    ? "bg-[#f3f9e8] border-[#86BC25] border-l-4 dl-ring-active"
                    : "dl-subcard"
                }`}
              >
                <div className="flex items-start justify-between gap-2">
                  <label className="flex items-start gap-2.5 cursor-pointer min-w-0 flex-1">
                    <input
                      type="checkbox"
                      checked={checked}
                      onChange={() => onToggleSelect(doc.doc_id)}
                      className="mt-0.5 accent-[#86BC25]"
                    />
                    <div className="min-w-0 space-y-1">
                      <div className="flex flex-wrap items-center gap-1.5">
                        <span className="font-mono text-[10px] uppercase text-[#53565A]">
                          #{String(idx + 1).padStart(2, "0")} · {doc.chunk_count} sections · {(doc.file_size_bytes / 1024).toFixed(1)} KB
                        </span>
                        {checked && (
                          <span className="dl-label px-1.5 py-0.2 bg-[#86BC25] text-black rounded-sm">
                            Selected
                          </span>
                        )}
                      </div>
                      <p className="text-xs font-bold text-black truncate" title={doc.filename}>
                        {doc.filename}
                      </p>
                      <span className={`inline-block dl-label px-1.5 py-0.2 rounded-sm ${extStyle}`}>
                        {TYPE_LABELS[doc.file_type] || doc.file_type}
                      </span>
                    </div>
                  </label>
                  <button
                    type="button"
                    disabled={deletingId === doc.doc_id}
                    onClick={() => handleDelete(doc.doc_id, doc.filename)}
                    className="text-[11px] font-semibold px-2.5 py-1 dl-btn-danger dl-btn-state dl-ring disabled:opacity-40"
                  >
                    {deletingId === doc.doc_id ? "..." : "Delete"}
                  </button>
                </div>
              </div>
            );
          })
        )}
      </div>
    </section>
  );
}
