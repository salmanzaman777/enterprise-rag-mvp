const API_BASE =
  import.meta.env.VITE_API_BASE_URL ??
  (import.meta.env.DEV ? "http://127.0.0.1:8000" : "");

function formatFriendlyError(status, detail) {
  const raw = Array.isArray(detail)
    ? detail.map((d) => d?.msg).filter(Boolean).join(" ")
    : typeof detail === "string"
    ? detail
    : "";

  if (/prompt injection|jailbreak|prompt guard 2|instruction override/i.test(raw)) {
    return "For security reasons, this request could not be processed. Please ask a question about your documents.";
  }
  if (/off-topic/i.test(raw)) {
    return "I can only answer questions related to your uploaded business documents.";
  }
  if (status === 413) {
    return "File exceeds the 4.5 MB hosted upload size limit. Please upload a smaller file.";
  }
  if (status === 415) {
    return "Unsupported file format. Please upload PDF, Word, PowerPoint, Markdown, or Text files.";
  }
  if (status === 429) {
    return "The assistant is receiving high volume right now. Please wait a few seconds and try again.";
  }
  if (status >= 500) {
    return "The service is temporarily unavailable. Please try again in a moment.";
  }
  return raw || "Unable to complete your request. Please try again.";
}

async function request(path, options = {}, token = null) {
  const headers = { ...(options.headers || {}) };
  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }
  const resp = await fetch(`${API_BASE}${path}`, { ...options, headers });

  if (resp.status === 204) {
    return null;
  }

  let data = null;
  try {
    data = await resp.json();
  } catch {
    data = null;
  }

  if (!resp.ok) {
    const err = new Error(formatFriendlyError(resp.status, data?.detail));
    err.status = resp.status;
    throw err;
  }
  return data;
}

export const api = {
  baseUrl: API_BASE,
  health: () => request("/health"),
  metrics: () => request("/metrics"),
  signup: (email, password) =>
    request("/auth/signup", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ email, password }),
    }),
  login: (email, password) =>
    request("/auth/login", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ email, password }),
    }),
  listDocuments: (token) => request("/documents", {}, token),
  uploadDocument: (file, token) => {
    const formData = new FormData();
    formData.append("file", file);
    return request("/documents", { method: "POST", body: formData }, token);
  },
  deleteDocument: (docId, token) =>
    request(`/documents/${docId}`, { method: "DELETE" }, token),
  ask: (question, docIds, token) =>
    request(
      "/ask",
      {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          question,
          doc_ids: docIds && docIds.length > 0 ? docIds : null,
        }),
      },
      token
    ),
};
