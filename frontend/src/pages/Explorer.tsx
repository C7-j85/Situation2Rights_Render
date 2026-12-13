import { useEffect, useState } from "react";
import { AnimatePresence, motion } from "framer-motion";
import { api, ApiError } from "../services/api";

const TYPES = [["", "All types"], ["constitution", "Constitution"], ["central_act", "Central Acts"], ["karnataka_act", "Karnataka Acts"], ["rule", "Rules"]];

export default function Explorer() {
  const [q, setQ] = useState("");
  const [type, setType] = useState("");
  const [hits, setHits] = useState<any[]>([]);
  const [notes, setNotes] = useState<string[]>([]);
  const [open, setOpen] = useState<any | null>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const [cov, setCov] = useState<Record<string, { title: string; sections: number; quality: string; note: string }>>({});

  useEffect(() => { api.coverage().then((c) => setCov(c.documents)).catch(() => undefined); }, []);

  const search = async (e: React.FormEvent) => {
    e.preventDefault(); if (q.trim().length < 2) return;
    setBusy(true); setErr("");
    try { const r = await api.search(q.trim(), type); setHits(r.items); setNotes(r.notes); } catch (x) { setErr(x instanceof ApiError ? x.message : "Search failed"); } finally { setBusy(false); }
  };

  return (
    <div className="mx-auto max-w-5xl px-4 py-12">
      <h1 className="text-3xl font-extrabold text-midnight-900">Legal knowledge explorer</h1>
      <p className="mt-2 text-slate-600">Search the indexed Articles and sections with ordinary words or exact legal terms. Text is shown exactly as extracted from the source documents.</p>
      <form onSubmit={search} className="card mt-6 flex flex-col gap-3 p-4 sm:flex-row">
        <input aria-label="Search" value={q} onChange={(e) => setQ(e.target.value)} placeholder="e.g. right to education, grounds of arrest, Article 21A, Section 47…" className="flex-1 rounded-xl border border-lav-200 px-4 py-3 focus:border-indigo2-500 focus:outline-none" />
        <select aria-label="Document type" value={type} onChange={(e) => setType(e.target.value)} className="rounded-xl border border-lav-200 bg-white px-3 py-3">{TYPES.map(([v, l]) => <option key={v} value={v}>{l}</option>)}</select>
        <button className="btn-primary" disabled={busy}>{busy ? "Searching…" : "Search"}</button>
      </form>
      {err && <p role="alert" className="mt-4 rounded-lg bg-red-50 p-3 text-sm text-red-800">{err}</p>}
      {notes.map((n) => <p key={n} className="mt-3 text-sm text-amber-800">{n}</p>)}

      <div className="mt-6 space-y-3">
        {hits.map((h, i) => (
          <motion.button key={h.chunk_id} initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: i * 0.03 }} whileHover={{ x: 3 }} onClick={() => setOpen(h)} className="card w-full p-4 text-left">
            <div className="flex flex-wrap justify-between gap-2"><span className="font-bold text-midnight-900">{h.citation}{h.heading ? ` - ${h.heading}` : ""}</span><span className="text-xs text-slate-500">{h.jurisdiction} · pp. {h.page_start}-{h.page_end}</span></div>
            <p className="mt-1 line-clamp-2 text-sm text-slate-600">{h.matched_text}</p>
          </motion.button>))}
      </div>

      <h2 className="mt-12 text-xl font-bold text-midnight-900">What is indexed</h2>
      <div className="mt-3 grid gap-3 sm:grid-cols-2">{Object.entries(cov).map(([id, d]) => (
        <div key={id} className="card p-4 text-sm"><div className="font-semibold">{d.title}</div><div className="text-slate-600">{d.sections} provisions · {d.quality === "ok" ? "parse complete" : <span className="font-semibold text-amber-700">partial / needs review</span>}</div>{d.note && <div className="mt-1 text-xs text-slate-500">{d.note}</div>}</div>))}</div>

      <AnimatePresence>
        {open && (
          <motion.div className="fixed inset-0 z-40 grid place-items-center bg-black/50 p-4" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} onClick={() => setOpen(null)} role="dialog" aria-modal="true" aria-label={open.citation}>
            <motion.div initial={{ scale: 0.95, y: 20 }} animate={{ scale: 1, y: 0 }} exit={{ scale: 0.95, y: 20 }} onClick={(e) => e.stopPropagation()} className="max-h-[85vh] w-full max-w-3xl overflow-auto rounded-2xl bg-white p-6">
              <div className="flex items-start justify-between gap-4"><h2 className="text-xl font-bold">{open.citation}{open.heading ? ` - ${open.heading}` : ""}</h2><button className="btn-ghost px-3 py-1" onClick={() => setOpen(null)} aria-label="Close">✕</button></div>
              <p className="mt-1 text-sm text-slate-600">{open.jurisdiction} · {open.part} · pages {open.page_start}-{open.page_end} · version <code>{open.version_id}</code> · status {open.status}</p>
              <div className="legal-text mt-4">{open.parent_text}</div>
              <p className="mt-3 text-xs text-slate-500">Source: {open.source_url || "file supplied by the operator"}</p>
            </motion.div>
          </motion.div>)}
      </AnimatePresence>
    </div>
  );
}
