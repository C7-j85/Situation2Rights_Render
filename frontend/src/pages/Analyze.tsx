import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { AnimatePresence, motion } from "framer-motion";
import { api, ApiError } from "../services/api";
import type { Question, SessionView, UrgencyAssessment } from "../types";
import EmergencyBanner from "../components/EmergencyBanner";

const EXAMPLES = [
  "I received a government appointment letter, joined the department, but my appointment was cancelled without giving me a proper explanation.",
  "My 8-year-old child was refused admission to the nearby school and we were told to pay a large donation first.",
  "The police arrested me yesterday and did not tell me why, and I have not been taken before a magistrate.",
  "We held a peaceful gathering to express our opinion about a local issue and police asked us to disperse without any written order.",
];

function Spinner() {
  return <motion.span aria-hidden className="inline-block h-4 w-4 rounded-full border-2 border-white border-t-transparent" animate={{ rotate: 360 }} transition={{ repeat: Infinity, duration: 0.8, ease: "linear" }} />;
}

function ClarifyCard({ q, busy, onAnswer, onSkip }: { q: Question; busy: boolean; onAnswer: (a: string) => void; onSkip: () => void }) {
  const [text, setText] = useState("");
  const pct = Math.round((q.progress.asked / q.progress.max) * 100);
  return (
    <motion.div key={q.key} initial={{ opacity: 0, x: 40 }} animate={{ opacity: 1, x: 0 }} exit={{ opacity: 0, x: -40 }} className="card p-6">
      <div className="mb-4" aria-label={`Question ${q.progress.asked + 1} of up to ${q.progress.max}`}>
        <div className="flex justify-between text-xs text-slate-500"><span>Question {q.progress.asked + 1} (up to {q.progress.max})</span><span>{pct}%</span></div>
        <div className="mt-1 h-2 overflow-hidden rounded-full bg-lav-100"><motion.div className="h-full bg-teal2-500" animate={{ width: `${Math.max(pct, 6)}%` }} /></div>
      </div>
      <p className="text-xl font-semibold text-midnight-900">{q.question}</p>
      <div className="mt-5 flex flex-wrap gap-3">
        {q.options.length > 0 && q.options.map((o) => (<button key={o} disabled={busy} className="btn-ghost" onClick={() => onAnswer(o)}>{o}</button>))}
      </div>
      {q.options.length === 0 && (
        <form className="mt-4 flex flex-col gap-3 sm:flex-row" onSubmit={(e) => { e.preventDefault(); if (text.trim()) onAnswer(text.trim()); }}>
          <input aria-label="Your answer" type={q.answer_type === "date" ? "date" : "text"} value={text} onChange={(e) => setText(e.target.value)} maxLength={300}
            className="flex-1 rounded-xl border border-lav-200 px-4 py-3 focus:border-indigo2-500 focus:shadow-glow focus:outline-none" />
          <button className="btn-primary" disabled={busy || !text.trim()}>{busy ? <Spinner /> : "Submit answer"}</button>
        </form>
      )}
      <button className="mt-5 text-sm text-slate-500 underline" onClick={onSkip} disabled={busy}>Skip remaining questions and continue</button>
    </motion.div>
  );
}

export default function Analyze() {
  const nav = useNavigate();
  const [desc, setDesc] = useState("");
  const [juris, setJuris] = useState("Karnataka");
  const [date, setDate] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const [session, setSession] = useState<SessionView | null>(null);
  const tooShort = desc.trim().length < 15;
  const [secs, setSecs] = useState(0);
  useEffect(() => {
    if (!busy) { setSecs(0); return; }
    const t = setInterval(() => setSecs((x) => x + 1), 1000);
    return () => clearInterval(t);
  }, [busy]);

  const handle = (s: SessionView) => {
    setSession(s);
    if (s.status === "completed") nav(`/report/${s.session_id}`);
  };
  const run = async (fn: () => Promise<SessionView>) => {
    setBusy(true); setErr("");
    try { handle(await fn()); } catch (e) { setErr(e instanceof ApiError ? e.message : "Something went wrong."); } finally { setBusy(false); }
  };

  return (
    <div className="mx-auto max-w-3xl px-4 py-12">
      <h1 className="text-3xl font-extrabold text-midnight-900">Describe your situation</h1>
      <p className="mt-2 text-slate-600">Write what happened in your own words - who was involved, what they did, what papers you received, and when. Please avoid sharing sensitive personal identifiers.</p>

      {session?.urgency && "level" in session.urgency && <div className="mt-6"><EmergencyBanner u={session.urgency as UrgencyAssessment} /></div>}

      <AnimatePresence mode="wait">
        {session?.status === "needs_clarification" && session.question ? (
          <div className="mt-6"><ClarifyCard q={session.question} busy={busy} onAnswer={(a) => run(() => api.answer(session.session_id, session.question!.key, a))} onSkip={() => run(() => api.skip(session.session_id))} /></div>
        ) : session?.status === "out_of_scope" ? (
          <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} className="card mt-6 p-6"><p className="font-semibold">We can't analyse this request.</p><p className="mt-1 text-slate-700">{session.stop_reason}</p>
            <button className="btn-ghost mt-4" onClick={() => setSession(null)}>Start again</button></motion.div>
        ) : (
          <motion.form key="form" initial={{ opacity: 0 }} animate={{ opacity: 1 }} className="card mt-6 space-y-5 p-6"
            onSubmit={(e) => { e.preventDefault(); if (!tooShort) run(() => api.analyze(desc.trim(), juris, date)); }}>
            <div>
              <label htmlFor="desc" className="font-semibold text-midnight-800">What happened?</label>
              <textarea id="desc" value={desc} onChange={(e) => setDesc(e.target.value)} rows={7} maxLength={6000} aria-describedby="desc-help"
                className="mt-2 w-full rounded-xl border border-lav-200 p-4 focus:border-indigo2-500 focus:shadow-glow focus:outline-none" placeholder="e.g. I received a government appointment letter, joined the department, but my appointment was cancelled without a proper explanation…" />
              <p id="desc-help" className={`mt-1 text-xs ${tooShort && desc ? "text-red-600" : "text-slate-500"}`}>{tooShort && desc ? "Please write at least a sentence (15+ characters)." : `${desc.length}/6000`}</p>
            </div>
            <div className="grid gap-4 sm:grid-cols-2">
              <div><label htmlFor="j" className="font-semibold text-midnight-800">Jurisdiction</label>
                <select id="j" value={juris} onChange={(e) => setJuris(e.target.value)} className="mt-2 w-full rounded-xl border border-lav-200 bg-white p-3">
                  <option>Karnataka</option><option disabled>Other states - not yet covered</option></select></div>
              <div><label htmlFor="d" className="font-semibold text-midnight-800">Incident date <span className="font-normal text-slate-500">(optional)</span></label>
                <input id="d" type="date" value={date} max={new Date().toISOString().slice(0, 10)} onChange={(e) => setDate(e.target.value)} className="mt-2 w-full rounded-xl border border-lav-200 p-3" /></div>
            </div>
            {err && <p role="alert" className="rounded-lg bg-red-50 p-3 text-sm text-red-800">{err}</p>}
            <button className="btn-primary w-full sm:w-auto" disabled={busy || tooShort}>{busy ? (<><Spinner /> Analysing… {secs}s (usually 10-30 s)</>) : "Analyse My Situation"}</button>
          </motion.form>
        )}
      </AnimatePresence>
      {err && session && <p role="alert" className="mt-4 rounded-lg bg-red-50 p-3 text-sm text-red-800">{err}</p>}

      {!session && (
        <div className="mt-10">
          <h2 className="font-semibold text-midnight-800">Example situations</h2>
          <div className="mt-3 grid gap-3">{EXAMPLES.map((ex) => (
            <motion.button key={ex} whileHover={{ x: 4 }} className="card p-4 text-left text-sm text-slate-700" onClick={() => setDesc(ex)}>{ex}</motion.button>))}</div>
        </div>
      )}
    </div>
  );
}
