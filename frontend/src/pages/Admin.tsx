import { useCallback, useEffect, useState } from "react";
import { motion } from "framer-motion";
import { admin, ApiError } from "../services/api";
import type { AdminDoc } from "../types";

export default function Admin() {
  const [secret, setSecret] = useState(() => sessionStorage.getItem("s2r_admin") ?? "");
  const [authed, setAuthed] = useState(false);
  const [docs, setDocs] = useState<AdminDoc[]>([]);
  const [status, setStatus] = useState<{ running: boolean; error: string | null; logs: { ts: string; doc_id: string; level: string; message: string }[] } | null>(null);
  const [msg, setMsg] = useState("");
  const [cmp, setCmp] = useState<{ added: string[]; removed: string[]; changed: { id: string; similarity: number }[]; unchanged: number } | null>(null);

  const load = useCallback(async () => {
    try { setDocs((await admin.documents(secret)).documents); setStatus(await admin.status(secret)); setAuthed(true); setMsg(""); }
    catch (e) { setAuthed(false); setMsg(e instanceof ApiError ? e.message : "Failed"); }
  }, [secret]);

  useEffect(() => { if (secret) load(); }, []); // eslint-disable-line
  useEffect(() => { if (!authed) return; const t = setInterval(() => admin.status(secret).then(setStatus).catch(() => undefined), 3000); return () => clearInterval(t); }, [authed, secret]);

  const act = async (fn: () => Promise<unknown>, ok: string) => { try { await fn(); setMsg(ok); await load(); } catch (e) { setMsg(e instanceof ApiError ? e.message : "Failed"); } };
  const upload = async (e: React.FormEvent<HTMLFormElement>) => {
    e.preventDefault(); const fd = new FormData(e.currentTarget);
    await act(async () => { const r = await admin.upload(secret, fd); setMsg(`Uploaded: status ${r.status}, ${r.sections ?? 0} provisions parsed (quality: ${r.quality ?? "n/a"}). Review, then activate.`); }, "");
  };

  if (!authed) return (
    <div className="mx-auto max-w-md px-4 py-20">
      <h1 className="text-2xl font-extrabold text-midnight-900">Administration</h1>
      <form className="card mt-5 space-y-3 p-5" onSubmit={(e) => { e.preventDefault(); sessionStorage.setItem("s2r_admin", secret); load(); }}>
        <label htmlFor="sec" className="font-semibold">Admin secret</label>
        <input id="sec" type="password" value={secret} onChange={(e) => setSecret(e.target.value)} className="w-full rounded-xl border border-lav-200 p-3" autoComplete="off" />
        <button className="btn-primary w-full">Sign in</button>
        {msg && <p role="alert" className="text-sm text-red-700">{msg}</p>}
        <p className="text-xs text-slate-500">The secret is the ADMIN_SECRET value in the backend .env. It is kept only in this browser tab's session storage.</p>
      </form>
    </div>);

  return (
    <div className="mx-auto max-w-6xl px-4 py-10">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-3xl font-extrabold text-midnight-900">Legal source management</h1>
        <div className="flex gap-2"><button className="btn-primary" disabled={status?.running} onClick={() => act(() => admin.ingest(secret), "Ingestion started (all documents).")}>{status?.running ? "Ingestion running…" : "Re-ingest all & rebuild indexes"}</button>
          <button className="btn-ghost" onClick={() => { sessionStorage.removeItem("s2r_admin"); setAuthed(false); setSecret(""); }}>Sign out</button></div>
      </div>
      {msg && <motion.p initial={{ opacity: 0 }} animate={{ opacity: 1 }} role="status" className="mt-4 rounded-lg bg-lav-100 p-3 text-sm">{msg}</motion.p>}

      <h2 className="mt-8 text-xl font-bold">Documents and versions</h2>
      <div className="mt-3 space-y-4">{docs.map((d) => (
        <div key={d.doc_id} className="card p-4">
          <div className="flex flex-wrap items-start justify-between gap-2"><div><h3 className="font-bold">{d.title}</h3><p className="text-xs text-slate-500">{d.doc_id} · {d.doc_type} · active: {d.active ?? "none"}</p></div>
            <div className="flex gap-2"><button className="btn-ghost px-3 py-1 text-sm" onClick={() => act(() => admin.ingest(secret, d.doc_id), `Re-ingesting ${d.doc_id}…`)}>Re-ingest</button>
              <button className="btn-ghost px-3 py-1 text-sm" onClick={() => confirm("Roll back to the previous validated version?") && act(() => admin.rollback(secret, d.doc_id), "Rolled back.")}>Roll back</button></div></div>
          {d.index === false && <p className="mt-2 rounded bg-amber-50 p-2 text-sm text-amber-900">{d.note}</p>}
          <div className="mt-3 overflow-x-auto"><table className="w-full text-left text-sm"><thead><tr className="text-slate-500"><th className="py-1 pr-3">Version</th><th className="pr-3">Status</th><th className="pr-3">Registered</th><th className="pr-3">SHA-256</th><th>Actions</th></tr></thead>
            <tbody>{d.versions.map((v, i) => (
              <tr key={v.version_id} className="border-t border-lav-100 align-top"><td className="py-2 pr-3"><code className="break-all">{v.version_id}</code>{v.problems.length > 0 && <div className="text-xs text-red-700">{v.problems.join("; ")}</div>}{v.notes.slice(0, 2).map((n) => <div key={n} className="text-xs text-amber-800">{n}</div>)}</td>
                <td className="pr-3"><span className="rounded-full bg-lav-100 px-2 py-0.5 text-xs font-bold">{v.status}</span></td><td className="pr-3">{v.registered_at.slice(0, 19)}</td><td className="pr-3"><code>{v.sha256.slice(0, 12)}…</code></td>
                <td className="space-x-2 whitespace-nowrap">
                  {v.status === "validated" && <button className="text-indigo2-600 underline" onClick={() => act(() => admin.activate(secret, v.version_id), `Activated ${v.version_id}`)}>Activate</button>}
                  {i > 0 && <button className="text-indigo2-600 underline" onClick={async () => { try { setCmp(await admin.compare(secret, d.versions[i - 1].version_id, v.version_id)); } catch (e) { setMsg(e instanceof ApiError ? e.message : "Compare failed"); } }}>Compare with previous</button>}
                </td></tr>))}</tbody></table></div>
        </div>))}</div>

      {cmp && <motion.div initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} className="card mt-5 p-5 text-sm"><h3 className="font-bold">Version comparison</h3>
        <p>Added: {cmp.added.length} · Removed: {cmp.removed.length} · Changed: {cmp.changed.length} · Unchanged: {cmp.unchanged}</p>
        {cmp.changed.slice(0, 40).map((c) => <div key={c.id}>{c.id} (similarity {c.similarity})</div>)}<button className="btn-ghost mt-2 px-3 py-1" onClick={() => setCmp(null)}>Close</button></motion.div>}

      <h2 className="mt-10 text-xl font-bold">Upload a new / updated legal PDF</h2>
      <form onSubmit={upload} className="card mt-3 grid gap-3 p-5 sm:grid-cols-2">
        <input name="doc_id" required pattern="[a-z0-9][a-z0-9\-]{2,60}" placeholder="doc id (existing id = new version), e.g. rte-act-2009" className="rounded-xl border border-lav-200 p-3" />
        <input name="title" required placeholder="Title" className="rounded-xl border border-lav-200 p-3" />
        <select name="doc_type" className="rounded-xl border border-lav-200 bg-white p-3"><option value="central_act">Central Act</option><option value="karnataka_act">Karnataka Act</option><option value="rule">Rules</option><option value="notification">Notification</option></select>
        <select name="jurisdiction" className="rounded-xl border border-lav-200 bg-white p-3"><option>India (Union)</option><option>Karnataka</option></select>
        <select name="unit" className="rounded-xl border border-lav-200 bg-white p-3"><option value="section">Numbered sections</option><option value="rule">Numbered rules</option></select>
        <input name="file" type="file" accept="application/pdf" required className="rounded-xl border border-lav-200 p-2" />
        <button className="btn-primary sm:col-span-2">Upload, parse and validate</button>
        <p className="text-xs text-slate-500 sm:col-span-2">Uploads are parsed and validated but only become active after you press Activate. Earlier versions are preserved and can be rolled back. Rebuild the vector index with “Re-ingest” after activation.</p>
      </form>

      <h2 className="mt-10 text-xl font-bold">Ingestion log</h2>
      <div className="card mt-3 max-h-72 overflow-auto p-4 font-mono text-xs">{status?.logs.length ? status.logs.map((l, i) => <div key={i} className={l.level === "error" ? "text-red-700" : ""}>{l.ts.slice(11, 19)} [{l.doc_id}] {l.message}</div>) : "No log entries yet."}</div>
      {status?.error && <p className="mt-2 text-sm text-red-700">Last error: {status.error}</p>}
    </div>
  );
}
