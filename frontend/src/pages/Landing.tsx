import { motion } from "framer-motion";
import { Link } from "react-router-dom";
import { DISCLAIMER } from "../services/api";

const features = [
  ["Describe it in plain words", "No need to know Articles or sections. Just explain what happened."],
  ["Asks what matters, one question at a time", "Missing facts are requested before any legal reading is attempted."],
  ["Constitution + Central + Karnataka sources", "Hybrid keyword and semantic search over the indexed documents."],
  ["Applicable, conditional, or not", "Every provision is classified with reasons, exceptions and a counter-analysis."],
  ["Exact wording, shown as written", "Legal text always comes from the source document, never from AI memory."],
  ["Independently verified", "Citations and quotations are checked against the source before you see them."],
  ["Time-aware", "Remedy-specific deadlines are calculated only from verified rules - or marked 'cannot calculate'."],
  ["Urgency first", "Signs of danger are flagged immediately, before any lengthy analysis."],
];
const steps = ["Describe your situation", "Answer a few questions", "We retrieve and verify provisions", "Read your awareness report"];

export default function Landing() {
  return (
    <div>
      <section className="relative overflow-hidden bg-gradient-to-br from-midnight-950 via-midnight-800 to-indigo2-600 text-white">
        <motion.div aria-hidden className="absolute -left-24 top-10 h-72 w-72 rounded-full bg-teal2-500/30 blur-3xl" animate={{ y: [0, 24, 0] }} transition={{ duration: 9, repeat: Infinity }} />
        <motion.div aria-hidden className="absolute -right-16 bottom-0 h-80 w-80 rounded-full bg-indigo2-500/40 blur-3xl" animate={{ y: [0, -28, 0] }} transition={{ duration: 11, repeat: Infinity }} />
        <div className="relative mx-auto max-w-6xl px-4 py-24 sm:py-32">
          <motion.p initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} className="mb-3 inline-block rounded-full bg-white/10 px-3 py-1 text-sm text-teal2-400">Educational legal-awareness · Karnataka & India</motion.p>
          <motion.h1 initial={{ opacity: 0, y: 20 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: 0.1 }} className="max-w-3xl text-4xl font-extrabold leading-tight sm:text-6xl">
            From “what happened to me” to the rights that may matter.
          </motion.h1>
          <motion.p initial={{ opacity: 0, y: 20 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: 0.2 }} className="mt-5 max-w-2xl text-lg text-lav-100">
            Situation2Rights turns an everyday description into an evidence-backed report: relevant provisions with their exact text, what may or may not apply, urgency, time limits and practical next steps.
          </motion.p>
          <motion.div initial={{ opacity: 0, y: 20 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: 0.3 }} className="mt-8 flex flex-wrap gap-3">
            <Link to="/analyze" className="btn-primary text-lg">Analyse My Situation →</Link>
            <Link to="/explorer" className="btn bg-white/10 text-white hover:bg-white/20">Browse legal sources</Link>
          </motion.div>
        </div>
      </section>

      <section className="mx-auto max-w-6xl px-4 py-16">
        <h2 className="text-center text-3xl font-bold text-midnight-900">What makes it different</h2>
        <div className="mt-10 grid gap-5 sm:grid-cols-2 lg:grid-cols-4">
          {features.map(([t, d], i) => (
            <motion.div key={t} initial={{ opacity: 0, y: 24 }} whileInView={{ opacity: 1, y: 0 }} viewport={{ once: true }} transition={{ delay: (i % 4) * 0.07 }} whileHover={{ y: -4 }} className="card p-5">
              <div className="mb-3 grid h-10 w-10 place-items-center rounded-xl bg-teal2-100 font-bold text-teal2-600">{i + 1}</div>
              <h3 className="font-bold text-midnight-900">{t}</h3><p className="mt-1 text-sm text-slate-600">{d}</p>
            </motion.div>
          ))}
        </div>
      </section>

      <section className="bg-white py-16">
        <div className="mx-auto max-w-6xl px-4">
          <h2 className="text-center text-3xl font-bold text-midnight-900">How it works</h2>
          <ol className="mt-10 grid gap-4 md:grid-cols-4">
            {steps.map((s, i) => (
              <motion.li key={s} initial={{ opacity: 0, x: -16 }} whileInView={{ opacity: 1, x: 0 }} viewport={{ once: true }} transition={{ delay: i * 0.1 }} className="rounded-2xl bg-lav-50 p-5">
                <span className="text-3xl font-extrabold text-indigo2-500">0{i + 1}</span><p className="mt-2 font-semibold text-midnight-800">{s}</p>
              </motion.li>
            ))}
          </ol>
        </div>
      </section>

      <section className="mx-auto max-w-4xl px-4 py-14">
        <div className="rounded-2xl border border-amber-300 bg-amber-50 p-6 text-sm text-amber-950" role="note"><strong>Important.</strong> {DISCLAIMER}</div>
      </section>
    </div>
  );
}
