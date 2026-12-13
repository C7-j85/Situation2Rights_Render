import { motion } from "framer-motion";
import type { ActionItem } from "../types";

/** Vertical flow diagram: START -> step 1 -> step 2 ... -> GET HELP. Works on every screen size. */
export default function StepFlow({ steps, endNote }: { steps: ActionItem[]; endNote?: string }) {
  const Node = ({ children, tone }: { children: React.ReactNode; tone: string }) => (
    <div className={`mx-auto w-fit rounded-full px-5 py-2 text-sm font-bold shadow-soft ${tone}`}>{children}</div>
  );
  const Arrow = () => <div aria-hidden className="mx-auto flex h-7 w-6 flex-col items-center"><div className="w-0.5 flex-1 bg-indigo2-500/50" /><div className="h-0 w-0 border-x-[6px] border-t-[8px] border-x-transparent border-t-indigo2-500/70" /></div>;
  return (
    <ol className="mx-auto max-w-2xl" aria-label="Step-by-step plan">
      <li><Node tone="bg-midnight-800 text-white">📍 You are here</Node><Arrow /></li>
      {steps.map((s, i) => (
        <motion.li key={i} initial={{ opacity: 0, y: 12 }} whileInView={{ opacity: 1, y: 0 }} viewport={{ once: true, margin: "-20px" }} transition={{ delay: Math.min(i, 5) * 0.06 }}>
          <div className="card flex items-start gap-4 p-4">
            <span className="grid h-9 w-9 shrink-0 place-items-center rounded-full bg-gradient-to-br from-indigo2-500 to-teal2-500 text-sm font-extrabold text-white">{i + 1}</span>
            <div className="min-w-0">
              <p className="text-[15px] font-medium leading-snug text-midnight-900">{s.text}</p>
              <span className={`mt-1 inline-block rounded px-2 py-0.5 text-[11px] font-semibold ${s.basis === "statutory" ? "bg-indigo2-100 text-indigo-900" : "bg-slate-100 text-slate-600"}`}>
                {s.basis === "statutory" ? "Based on the cited law" : "General suggestion"}
              </span>
            </div>
          </div>
          <Arrow />
        </motion.li>
      ))}
      <li><Node tone="bg-teal2-500 text-white">🤝 {endNote || "Talk to a legal professional or legal-aid service"}</Node></li>
    </ol>
  );
}
