import { motion } from "framer-motion";
import type { UrgencyAssessment } from "../types";
import UrgencyBadge from "./UrgencyBadge";

/** Shown as soon as the first response arrives - before any legal analysis. */
export default function EmergencyBanner({ u }: { u: UrgencyAssessment }) {
  if (!u || !u.level || u.level === "GREEN") return null;
  const red = u.level === "RED";
  return (
    <motion.section initial={{ opacity: 0, scale: 0.98 }} animate={{ opacity: 1, scale: 1 }} role="alert"
      className={`rounded-2xl border-2 p-5 ${red ? "border-red-500 bg-red-50" : "border-amber-400 bg-amber-50"}`}>
      <UrgencyBadge level={u.level} />
      <p className="mt-3 font-semibold text-slate-900">{u.guidance}</p>
      {u.resources?.length > 0 && (
        <ul className="mt-2 list-disc pl-5 text-sm">{u.resources.map((r) => (<li key={r.name}>{r.name}: {r.contact} (<a className="underline" href={r.source_url}>source</a>)</li>))}</ul>
      )}
      {u.resources_note && <p className="mt-2 text-sm text-slate-700">{u.resources_note}</p>}
    </motion.section>
  );
}
