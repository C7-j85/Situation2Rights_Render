import type { AdminDoc, SessionView } from "../types";

export const DISCLAIMER =
  "Situation2Rights is an educational legal-awareness system. It does not provide legal advice, determine whether a legal violation has occurred, guarantee a legal remedy, or predict a court's decision. Consult a qualified legal professional for advice about your circumstances.";

export class ApiError extends Error {
  constructor(public status: number, message: string) { super(message); }
}

// Request routing: relative URLs first (works through the Vite proxy in development and when FastAPI serves the built UI).
// If that fails (backend on another host/port, proxy not running) we retry once directly against the backend.
const DIRECT = (import.meta.env.VITE_API_BASE as string | undefined) || "http://127.0.0.1:8000";
const UNREACHABLE = "Cannot reach the Situation2Rights server. Start the backend (python -m uvicorn app.main:app --port 8000) and try again.";

async function attempt(base: string, url: string, init?: RequestInit): Promise<Response> {
  const res = await fetch(base + url, init);
  // The Vite dev server answers unknown paths with index.html (HTML) when the proxy is missing - treat that as "unreachable".
  if ((res.headers.get("content-type") || "").includes("text/html") && !url.startsWith("/docs")) throw new TypeError("html response");
  return res;
}

async function call<T>(url: string, init?: RequestInit): Promise<T> {
  let res: Response;
  try { res = await attempt("", url, init); }
  catch {
    try { res = await attempt(DIRECT, url, init); } catch { throw new ApiError(0, UNREACHABLE); }
  }
  if (!res.ok) {
    let msg = res.statusText;
    try { const b = await res.json(); msg = typeof b.detail === "string" ? b.detail : JSON.stringify(b.detail ?? b); } catch { /* keep status text */ }
    throw new ApiError(res.status, msg);
  }
  return res.json() as Promise<T>;
}
const json = (body: unknown): RequestInit => ({ method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });

export const api = {
  health: () => call<{ status: string; gemini_configured: boolean; index_loaded: boolean; documents: number; dense_retrieval: boolean; dense_error: string | null }>("/health"),
  llmCheck: () => call<{ ok: boolean; model?: string; error?: string }>("/api/llm-check"),
  coverage: () => call<{ documents: Record<string, { title: string; sections: number; quality: string; note: string }>; statement: string }>("/api/coverage"),
  analyze: (description: string, jurisdiction: string, incident_date: string) => call<SessionView>("/api/analyze", json({ description, jurisdiction, incident_date })),
  answer: (session_id: string, key: string, answer: string) => call<SessionView>("/api/clarification", json({ session_id, key, answer })),
  skip: (session_id: string) => call<SessionView>("/api/clarification", json({ session_id, skip: true })),
  session: (id: string) => call<SessionView>(`/api/session/${id}`),
  search: (q: string, doc_type: string) => call<{ items: any[]; dense_available: boolean; notes: string[] }>(`/api/legal-provisions?q=${encodeURIComponent(q)}&top_k=12${doc_type ? `&doc_type=${doc_type}` : ""}`),
  browse: (doc_id: string, q: string) => call<{ total: number; items: { id: string; kind: string; number: string; heading: string; status: string; pages: number[] }[] }>(`/api/legal-provisions/browse?doc_id=${doc_id}&q=${encodeURIComponent(q)}`),
  provision: (id: string) => call<any>(`/api/legal-provisions/item?id=${encodeURIComponent(id)}`),
  versions: () => call<{ documents: Record<string, { title: string; active: string | null }> }>("/api/versions"),
};

const adminHeaders = (secret: string) => ({ "X-Admin-Secret": secret });
export const admin = {
  documents: (s: string) => call<{ documents: AdminDoc[] }>("/admin/documents", { headers: adminHeaders(s) }),
  status: (s: string) => call<{ running: boolean; error: string | null; last: any[] | null; logs: { ts: string; doc_id: string; level: string; message: string }[] }>("/admin/ingestion-status", { headers: adminHeaders(s) }),
  ingest: (s: string, doc_id?: string) => call<{ started: boolean }>("/admin/ingest", { ...json(doc_id ? { doc_id } : {}), headers: { "Content-Type": "application/json", ...adminHeaders(s) } }),
  compare: (s: string, o: string, n: string) => call<{ added: string[]; removed: string[]; changed: { id: string; similarity: number }[]; unchanged: number }>(`/admin/compare?old=${encodeURIComponent(o)}&new=${encodeURIComponent(n)}`, { headers: adminHeaders(s) }),
  activate: (s: string, version_id: string) => call<{ activated: string }>("/admin/activate", { ...json({ version_id }), headers: { "Content-Type": "application/json", ...adminHeaders(s) } }),
  rollback: (s: string, doc_id: string) => call<{ active: string }>("/admin/rollback", { ...json({ doc_id }), headers: { "Content-Type": "application/json", ...adminHeaders(s) } }),
  upload: (s: string, form: FormData) => call<any>("/admin/upload", { method: "POST", body: form, headers: adminHeaders(s) }),
};
