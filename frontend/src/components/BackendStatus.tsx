import { useEffect, useState } from "react";
import { api } from "../services/api";

type H = Awaited<ReturnType<typeof api.health>>;

/** Small live indicator so it is obvious whether the frontend is really talking to the backend. */
export default function BackendStatus() {
  const [h, setH] = useState<H | null>(null);
  const [down, setDown] = useState(false);
  useEffect(() => {
    let stop = false;
    const tick = () => api.health().then((x) => { if (!stop) { setH(x); setDown(false); } }).catch(() => { if (!stop) setDown(true); });
    tick();
    const t = setInterval(tick, 15000);
    return () => { stop = true; clearInterval(t); };
  }, []);
  if (down) return <div role="alert" className="bg-red-600 px-4 py-2 text-center text-sm text-white">Backend not reachable. Start it with <code>python -m uvicorn app.main:app --port 8000</code> (see README).</div>;
  if (!h) return null;
  const warn = !h.gemini_configured ? "Gemini key not set - analysis will run without the language model."
    : !h.index_loaded ? "Legal index not loaded - run the ingestion command (see README)." : "";
  return warn ? <div role="status" className="bg-amber-100 px-4 py-2 text-center text-sm text-amber-900">{warn}</div> : null;
}
