const API_BASE = import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8000";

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
    const err = new Error(data?.detail || `HTTP ${resp.status} Error`);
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
