import type { Urgency } from "../types";

const STYLE: Record<Urgency, { bg: string; ring: string; label: string; icon: string }> = {
  RED: { bg: "bg-red-600 text-white", ring: "ring-red-300", label: "RED - immediate danger or serious ongoing harm", icon: "⚠" },
  AMBER: { bg: "bg-amber-500 text-black", ring: "ring-amber-300", label: "AMBER - urgent deadline, notice or imminent action", icon: "⏱" },
  GREEN: { bg: "bg-emerald-600 text-white", ring: "ring-emerald-300", label: "GREEN - nothing urgent detected", icon: "✓" },
  UNCERTAIN: { bg: "bg-slate-500 text-white", ring: "ring-slate-300", label: "UNCERTAIN - not enough information", icon: "?" },
};

export default function UrgencyBadge({ level }: { level: Urgency }) {
  const s = STYLE[level] ?? STYLE.UNCERTAIN;
  return <span className={`inline-flex items-center gap-2 rounded-full px-4 py-1.5 text-sm font-bold ring-4 ${s.bg} ${s.ring}`} role="status"><span aria-hidden>{s.icon}</span>{s.label}</span>;
}
