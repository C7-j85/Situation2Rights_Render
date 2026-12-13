import { useEffect, useMemo, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { motion } from "framer-motion";
import { api, ApiError, DISCLAIMER } from "../services/api";
import type { Report } from "../types";
import UrgencyBadge from "../components/UrgencyBadge";
import EmergencyBanner from "../components/EmergencyBanner";
import ProvisionCard, { CLS } from "../components/ProvisionCard";
import StepFlow from "../components/StepFlow";
import Checklist from "../components/Checklist";

const STATUS_LABEL: Record<string, { t: string; cls: string }> = {
  within_time: { t: "Within time", cls: "bg-emerald-100 text-emerald-900" },
  approaching: { t: "Approaching", cls: "bg-amber-100 text-amber-900" },
  apparently_expired_review_required: { t: "May have expired - get advice", cls: "bg-red-100 text-red-900" },
  cannot_calculate: { t: "Deadline can't be calculated", cls: "bg-slate-200 text-slate-800" },
};
const SHOW_FIRST = 5;

function H({ icon, children, sub }: { icon: string; children: React.ReactNode; sub?: string }) {
  return (
    <motion.div initial={{ opacity: 0, y: 14 }} whileInView={{ opacity: 1, y: 0 }} viewport={{ once: true }} className="mb-4 mt-12">
      <h2 className="flex items-center gap-2 text-2xl font-extrabold text-midnight-900"><span aria-hidden>{icon}</span>{children}</h2>
      {sub && <p className="mt-1 text-sm text-slate-500">{sub}</p>}
    </motion.div>
  );
}

function Panel({ icon, title, tone, children }: { icon: string; title: string; tone: string; children: React.ReactNode }) {
  return (
    <motion.div initial={{ opacity: 0, y: 14 }} whileInView={{ opacity: 1, y: 0 }} viewport={{ once: true }} whileHover={{ y: -2 }} className={`rounded-2xl border p-5 shadow-soft ${tone}`}>
      <h3 className="mb-3 flex items-center gap-2 font-bold text-midnight-900"><span aria-hidden>{icon}</span>{title}</h3>
      {children}
    </motion.div>
  );
}

export default function ReportPage() {
  const { id } = useParams();
  const [r, setR] = useState<Report | null>(null);
  const [timings, setTimings] = useState<Record<string, number>>({});
  const [err, setErr] = useState("");
  const [all, setAll] = useState(false);
  const [copied, setCopied] = useState(false);
  useEffect(() => {
    api.session(id!).then((s) => { setTimings(s.timings ?? {}); s.report ? setR(s.report) : setErr("This analysis is not finished yet."); })
      .catch((e) => setErr(e instanceof ApiError ? e.message : "Failed to load"));
  }, [id]);

  const counts = useMemo(() => {
    const c = { applicable: 0, conditionally_applicable: 0, insufficient_information: 0, not_applicable: 0 };
    r?.provisions.forEach((p) => { c[p.classification] += 1; });
    return c;
  }, [r]);

  if (err) return <div className="mx-auto max-w-xl px-4 py-24 text-center"><p>{err}</p><Link to="/analyze" className="btn-primary mt-4">Start a new analysis</Link></div>;
  if (!r) return <div className="py-24 text-center text-slate-500" role="status">Loading report…</div>;

  const f = r.situation.facts;
  const plan = r.action_plan;
  const shown = all ? r.provisions : r.provisions.slice(0, SHOW_FIRST);
  const relevant = counts.applicable + counts.conditionally_applicable;
  const lim = r.limitation.filter((l) => l.status !== "cannot_calculate" || r.limitation.length === 1);
  const summaryText = () => [
    `Situation2Rights summary`, r.situation.summary || r.situation.user_description, "",
    "Provisions that may be relevant:", ...r.provisions.filter((p) => p.classification !== "not_applicable").slice(0, SHOW_FIRST).map((p) => `- ${p.citation}: ${p.plain_explanation || p.reasoning}`), "",
    "Steps:", ...(plan.next_steps ?? []).map((s, i) => `${i + 1}. ${s.text}`), "", DISCLAIMER,
  ].join("\n");

  return (
    <div className="mx-auto max-w-4xl px-4 pb-16 pt-8">
      <div className="rounded-lg border border-amber-300 bg-amber-50 px-3 py-2 text-xs text-amber-900" role="note">{DISCLAIMER}</div>

      <div className="mt-4"><EmergencyBanner u={r.urgency} /></div>

      {/* HERO SUMMARY */}
      <motion.section initial={{ opacity: 0, y: 16 }} animate={{ opacity: 1, y: 0 }} className="relative mt-4 overflow-hidden rounded-3xl bg-gradient-to-br from-midnight-900 via-midnight-700 to-indigo2-600 p-6 text-white shadow-soft sm:p-8">
        <div aria-hidden className="pointer-events-none absolute -right-16 -top-16 h-56 w-56 rounded-full bg-teal2-400/25 blur-3xl" />
        <p className="text-xs font-bold uppercase tracking-widest text-teal2-400">Your situation</p>
        <h1 className="mt-2 text-2xl font-extrabold leading-snug sm:text-3xl">{r.situation.summary || r.situation.user_description}</h1>
        <div className="mt-5 flex flex-wrap items-center gap-3">
          <UrgencyBadge level={r.urgency.level} />
          <span className="rounded-full bg-white/15 px-3 py-1.5 text-sm font-semibold">📍 {r.jurisdiction}</span>
          <span className="rounded-full bg-white/15 px-3 py-1.5 text-sm font-semibold">⚖️ {relevant} provision{relevant === 1 ? "" : "s"} may be relevant</span>
        </div>
        <div className="mt-5 flex gap-2 text-xs">
          <a href="#plan" className="rounded-lg bg-white px-3 py-2 font-bold text-midnight-900 hover:bg-lav-100">Jump to action plan ↓</a>
          <a href="#rights" className="rounded-lg bg-white/15 px-3 py-2 font-bold hover:bg-white/25">Your rights ↓</a>
        </div>
      </motion.section>

      {r.notes.length > 0 && (
        <details className="mt-4 rounded-xl border border-lav-200 bg-white p-3 text-sm">
          <summary className="cursor-pointer font-semibold text-midnight-800">⚠️ About this analysis ({r.notes.length})</summary>
          <ul className="mt-2 list-disc space-y-1 pl-5 text-slate-700">{r.notes.map((n, i) => <li key={i}>{n}</li>)}</ul>
        </details>
      )}

      {/* RIGHTS AT A GLANCE */}
      <div id="rights" className="scroll-mt-24" />
      <H icon="🛡️" sub="Short explanations - tap “Details” on a card for conditions, exceptions and the exact wording of the law.">Your rights at a glance</H>
      <div className="mb-4 flex flex-wrap gap-2 text-xs font-semibold">
        {(Object.keys(CLS) as (keyof typeof CLS)[]).filter((k) => counts[k] > 0).map((k) => <span key={k} className={`rounded-full px-3 py-1 ${CLS[k].chip}`}>{CLS[k].icon} {counts[k]} {CLS[k].label.toLowerCase()}</span>)}
        {r.withheld_count > 0 && <span className="rounded-full bg-red-100 px-3 py-1 text-red-900">{r.withheld_count} withheld (failed verification)</span>}
      </div>
      {r.provisions.length === 0 ? <p className="card p-5 text-sm">No verified provisions were found in the indexed sources for this description.</p> : (
        <div className="grid gap-4 md:grid-cols-2">{shown.map((p, i) => <ProvisionCard key={p.evidence_id} p={p} index={i} />)}</div>
      )}
      {r.provisions.length > SHOW_FIRST && <div className="mt-4 text-center"><button className="btn-ghost" onClick={() => setAll(!all)}>{all ? "Show fewer" : `Show ${r.provisions.length - SHOW_FIRST} more`}</button></div>}

      {/* STEP BY STEP */}
      <div id="plan" className="scroll-mt-24" />
      <H icon="🧭" sub="Do these in order. They are general suggestions, not legal advice.">Your step-by-step plan</H>
      {plan.next_steps?.length ? <StepFlow steps={plan.next_steps} endNote={plan.seek_legal_help_when?.[0]} /> : <p className="card p-5 text-sm">No plan could be generated.</p>}

      {/* QUICK PANELS */}
      <div className="mt-10 grid gap-4 md:grid-cols-2">
        {plan.documents_to_preserve?.length > 0 && <Panel icon="🗂️" title="Keep safe" tone="border-teal2-100 bg-white"><Checklist items={plan.documents_to_preserve.map((x) => x.text)} /></Panel>}
        {(lim.length > 0 || plan.deadlines_to_verify?.length > 0) && (
          <Panel icon="⏰" title="Watch the clock" tone="border-amber-200 bg-amber-50/60">
            <ul className="space-y-2 text-sm">
              {lim.map((l, i) => { const st = STATUS_LABEL[l.status] ?? { t: l.status, cls: "bg-slate-200" }; return (
                <li key={i}><span className={`mr-2 rounded-full px-2 py-0.5 text-xs font-bold ${st.cls}`}>{st.t}</span>{l.remedy_name || l.remedy_id}{l.deadline && <strong> - by {l.deadline}</strong>}</li>); })}
              {plan.deadlines_to_verify?.map((x, i) => <li key={`d${i}`} className="flex gap-2"><span aria-hidden>•</span><span>{x.text}</span></li>)}
            </ul>
          </Panel>
        )}
        {plan.authorities?.length > 0 && <Panel icon="🏛️" title="Who may help" tone="border-indigo2-100 bg-white"><div className="flex flex-wrap gap-2">{plan.authorities.map((x, i) => <span key={i} className="rounded-xl bg-lav-100 px-3 py-2 text-sm text-midnight-800">{x.text}</span>)}</div></Panel>}
        {(plan.avoid_without_advice?.length > 0 || plan.precautions?.length > 0) && (
          <Panel icon="🚫" title="Be careful" tone="border-red-100 bg-red-50/50">
            <ul className="space-y-2 text-sm">{[...(plan.avoid_without_advice ?? []), ...(plan.precautions ?? [])].map((x, i) => <li key={i} className="flex gap-2"><span aria-hidden>•</span><span>{x.text}</span></li>)}</ul>
          </Panel>
        )}
      </div>

      {plan.seek_legal_help_when?.length > 0 && (
        <div className="mt-6 rounded-2xl bg-gradient-to-r from-teal2-600 to-indigo2-600 p-5 text-white shadow-soft">
          <h3 className="font-bold">👩‍⚖️ Get qualified legal help when…</h3>
          <ul className="mt-2 space-y-1 text-sm">{plan.seek_legal_help_when.map((t, i) => <li key={i}>→ {t}</li>)}</ul>
        </div>
      )}

      {/* MORE DETAIL (collapsed) */}
      <H icon="🔎" sub="Everything the analysis used. Collapsed to keep the page short.">More detail</H>
      <div className="space-y-3">
        <details className="card p-4"><summary className="cursor-pointer font-semibold text-midnight-800">Facts we understood</summary>
          <div className="mt-3 grid gap-3 text-sm sm:grid-cols-2">
            {([["What happened", f.incident_nature], ["Organisation", f.organisation_type], ["Parties", (f.parties || []).join(", ")], ["Where", [f.location, f.state].filter(Boolean).join(", ")],
              ["Actions taken", (f.actions_taken || []).join("; ")], ["Papers received", (f.documents_received || []).join("; ")], ["Dates", (f.dates || []).map((d: any) => `${d.label}: ${d.value}`).join("; ")]] as [string, string][])
              .map(([k, v]) => <div key={k}><div className="font-semibold text-midnight-800">{k}</div><div className="text-slate-700">{v || "-"}</div></div>)}
          </div>
          {r.situation.clarifications.length > 0 && <ul className="mt-3 list-disc pl-5 text-sm">{r.situation.clarifications.map((c, i) => <li key={i}>{c.question} - <strong>{c.answer}</strong></li>)}</ul>}
          {(f.assumptions || []).length > 0 && <p className="mt-3 rounded bg-amber-50 p-2 text-xs text-amber-900"><strong>AI assumptions (not stated by you):</strong> {f.assumptions.join("; ")}</p>}
          {(f.missing_facts || []).length > 0 && <p className="mt-3 text-sm"><strong>Still unknown:</strong> {f.missing_facts.map((m: any) => m.question).join(" · ")}</p>}
        </details>
        <details className="card p-4"><summary className="cursor-pointer font-semibold text-midnight-800">Urgency screen & verification</summary>
          <div className="mt-3 text-sm text-slate-700">
            <p>{r.urgency.guidance}</p>
            {r.urgency.indicators.length > 0 && <ul className="ml-5 mt-2 list-disc">{r.urgency.indicators.map((i, k) => <li key={k}>{i.category} (“{i.matched}”)</li>)}</ul>}
            <p className="mt-2 text-xs text-slate-500">Keyword-based screen - it can miss situations. If in doubt, seek help.</p>
            <p className="mt-2">Verification: {Object.entries(r.verification_summary).map(([k, v]) => `${k}: ${v}`).join(" · ") || "n/a"}</p>
          </div>
        </details>
        <details className="card p-4"><summary className="cursor-pointer font-semibold text-midnight-800">Sources searched (coverage is partial)</summary>
          <ul className="ml-5 mt-3 list-disc text-sm text-slate-700">{r.coverage.map((c, i) => <li key={i}>{c}</li>)}</ul>
          <p className="mt-2 text-xs text-slate-500">Language model {r.engine.llm_used ? "used" : "NOT used"} · semantic search {r.engine.dense_retrieval ? "on" : "off"} · {r.engine.orchestrator}
            {Object.keys(timings).length > 0 && <> · time per stage (s): {Object.entries(timings).map(([k, v]) => `${k} ${v}`).join(", ")}</>}</p>
        </details>
      </div>

      <div className="mt-8 rounded-xl border border-amber-300 bg-amber-50 p-4 text-sm" role="note"><strong>Disclaimer.</strong> {r.disclaimer}</div>
      <div className="mt-6 flex flex-wrap gap-3">
        <Link to="/analyze" className="btn-primary">New analysis</Link>
        <button className="btn-ghost" onClick={() => window.print()}>🖨️ Print</button>
        <button className="btn-ghost" onClick={() => { navigator.clipboard?.writeText(summaryText()); setCopied(true); setTimeout(() => setCopied(false), 2000); }}>{copied ? "✓ Copied" : "📋 Copy summary"}</button>
      </div>
    </div>
  );
}
