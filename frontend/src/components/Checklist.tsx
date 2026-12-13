import { useState } from "react";

export default function Checklist({ items }: { items: string[] }) {
  const [done, setDone] = useState<Record<number, boolean>>({});
  return (
    <ul className="space-y-2">
      {items.map((t, i) => (
        <li key={i}>
          <label className="flex cursor-pointer items-start gap-2 text-sm">
            <input type="checkbox" className="mt-1 h-4 w-4 accent-teal-600" checked={!!done[i]} onChange={() => setDone({ ...done, [i]: !done[i] })} />
            <span className={done[i] ? "text-slate-400 line-through" : "text-slate-800"}>{t}</span>
          </label>
        </li>
      ))}
    </ul>
  );
}
