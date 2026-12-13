import { useState } from "react";
import { AnimatePresence, motion } from "framer-motion";
import type { Classification, Provision } from "../types";

export const CLS: Record<Classification, { label: string; short: string; icon: string; chip: string; bar: string }> = {
  applicable: { label: "Likely relevant", short: "Relevant to your facts", icon: "✅", chip: "bg-emerald-100 text-emerald-900", bar: "bg-emerald-500" },
  conditionally_applicable: { label: "Depends on facts", short: "May apply - depends", icon: "🟣", chip: "bg-indigo2-100 text-indigo-900", bar: "bg-indigo2-500" },
  insufficient_information: { label: "Need more info", short: "Not enough facts yet", icon: "❔", chip: "bg-amber-100 text-amber-900", bar: "bg-amber-400" },
  not_applicable: { label: "Probably not", short: "Does not seem to apply", icon: "⚪", chip: "bg-slate-200 text-slate-800", bar: "bg-slate-400" },
};

function Bullets({ title, items, tone }: { title: string; items: string[]; tone?: string }) {
  if (!items.length) return null;
  return (
    <div className={`rounded-xl p-3 ${tone ?? "bg-slate-50"}`}>
      <h5 className="text-xs font-bold uppercase tracking-wide text-slate-500">{title}</h5>
      <ul className="mt-1 space-y-1 text-sm text-slate-700">{items.map((x, i) => <li key={i} className="flex gap-2"><span aria-hidden>•</span><span>{x}</span></li>)}</ul>
    </div>
  );
}

/** Compact card: citation, one-line meaning, status chip. Everything else is behind "Details". */
export default function ProvisionCard({ p, index }: { p: Provision; index: number }) {
  const [open, setOpen] = useState(false);
  const [showText, setShowText] = useState(false);
  const c = CLS[p.classification];
  const gist = p.plain_explanation || p.reasoning;
  return (
    <motion.article layout initial={{ opacity: 0, y: 14 }} whileInView={{ opacity: 1, y: 0 }} viewport={{ once: true, margin: "-30px" }}
      transition={{ delay: Math.min(index, 5) * 0.05 }} whileHover={{ y: -2 }} className="card relative overflow-hidden p-5 pl-6">
      <span aria-hidden className={`absolute inset-y-0 left-0 w-1.5 ${c.bar}`} />
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h4 className="text-base font-bold text-midnight-900">{p.citation}</h4>
        <span className={`rounded-full px-3 py-1 text-xs font-bold ${c.chip}`}><span aria-hidden>{c.icon}</span> {c.label}</span>
      </div>
      {p.heading && <p className="mt-0.5 text-sm text-slate-500">{p.heading}</p>}
      <p className="mt-3 text-[15px] leading-relaxed text-slate-800">{gist}</p>
      <button className="mt-3 text-sm font-semibold text-indigo2-600 hover:underline" onClick={() => setOpen(!open)} aria-expanded={open}>
        {open ? "Hide details ▲" : "Details & exact wording ▼"}
      </button>
      <AnimatePresence initial={false}>
        {open && (
          <motion.div initial={{ opacity: 0, height: 0 }} animate={{ opacity: 1, height: "auto" }} exit={{ opacity: 0, height: 0 }} className="overflow-hidden">
            <div className="mt-3 space-y-3">
              {p.status_in_edition === "omitted" && <p className="rounded bg-amber-50 p-2 text-sm text-amber-900">Shown as omitted/repealed in the indexed edition.</p>}
              {p.plain_explanation && p.reasoning && <Bullets title="Why" items={[p.reasoning]} />}
              <Bullets title="Conditions" items={p.conditions} />
              <Bullets title="Exceptions" items={p.exceptions} tone="bg-amber-50" />
              <Bullets title="Facts still needed" items={p.missing_facts} />
              <Bullets title="Reasons it may not apply" items={p.counter_points.map((x) => x.argument)} tone="bg-lav-50" />
              <button className="btn-ghost w-full py-2 text-sm sm:w-auto" onClick={() => setShowText(!showText)} aria-expanded={showText}>{showText ? "Hide" : "Show"} exact original wording</button>
              {showText && (
                <div>
                  <p className="mb-1 text-xs font-semibold uppercase tracking-wide text-teal2-600">Exact text from the indexed source document</p>
                  <div className="legal-text max-h-80 overflow-auto">{p.exact_text}</div>
                </div>
              )}
              <p className="text-xs text-slate-500">{p.jurisdiction} · {p.document} · pages {p.pages[0]}{p.pages[1] !== p.pages[0] ? `-${p.pages[1]}` : ""} · version {p.version_id}
                {p.source_url ? <> · <a className="underline" href={p.source_url} target="_blank" rel="noreferrer">official source</a></> : " · file supplied by the operator"} · verification: {p.verification.status.replace(/_/g, " ")}</p>
              <p className="text-xs italic text-slate-400">The explanation above is AI-generated and is not the law itself; the exact wording is copied from the source document.</p>
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </motion.article>
  );
}
