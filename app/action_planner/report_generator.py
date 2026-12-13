"""Assembles the final report. Legal wording is copied from the indexed store - never from the LLM."""
from __future__ import annotations

from app.constants import DISCLAIMER


def _short(t, n: int) -> str:
    t = " ".join(str(t or "").split())
    if len(t) <= n:
        return t
    cut = t[:n]
    for sep in (". ", "; ", ", ", " "):
        i = cut.rfind(sep)
        if i > n * 0.5:
            return cut[:i].rstrip(".,;:") + "…"
    return cut + "…"


def _list(xs, n: int = 3, w: int = 140) -> list:
    return [_short(x, w) for x in (xs or [])[:n] if str(x).strip()]


def build_report(state: dict, doc_status: dict) -> dict:
    ev = {e["evidence_id"]: e for e in state.get("evidence", [])}
    ver = state.get("verification", {}).get("per_item", {})
    counter: dict[str, list] = {}
    for p in state.get("counter", []):
        counter.setdefault(p["evidence_id"], []).append(p)
    provisions = []
    for r in state.get("rights", []):
        e = ev.get(r["evidence_id"])
        v = ver.get(r["evidence_id"], {"status": "unverified", "checks": {}, "warnings": []})
        if not e or v["status"] == "rejected":
            continue  # withheld: failed independent verification
        provisions.append({
            "evidence_id": e["evidence_id"], "citation": e["citation"], "heading": e["heading"], "part": e["part"],
            "document": e["source_title"], "doc_type": e["doc_type"], "jurisdiction": e["jurisdiction"],
            "unit": e["provision_kind"], "number": e["provision_number"], "version_id": e["version_id"],
            "source_url": e["source_url"], "pages": [e["page_start"], e["page_end"]], "status_in_edition": e["status"],
            "exact_text": e["parent_text"], "matched_clauses": e["clauses"], "matched_text": e["matched_text"],
            "classification": r["classification"], "reasoning": _short(r["reasoning"], 260), "plain_explanation": _short(r.get("plain_explanation", ""), 240),
            "conditions": _list(r.get("conditions")), "exceptions": _list(r.get("exceptions")), "missing_facts": _list(r.get("missing_facts"), 2),
            "supporting_quote": r.get("supporting_quote", ""), "counter_points": [{**c, "argument": _short(c.get("argument", ""), 200)} for c in counter.get(e["evidence_id"], [])[:2]],
            "verification": v,
        })
    order = {"applicable": 0, "conditionally_applicable": 1, "insufficient_information": 2, "not_applicable": 3}
    provisions.sort(key=lambda p: order.get(p["classification"], 9))   # most relevant first (stable sort keeps retrieval rank)
    withheld = [i for i, v in ver.items() if v["status"] == "rejected"]
    coverage = [f"{d['title']}: {d['sections']} provisions indexed" + (" (PARTIAL - see data notes)" if d["quality"] == "review" else "")
                + (f" - {d['note']}" if d.get("note") else "") for d in doc_status.values()]
    return {
        "disclaimer": DISCLAIMER, "session_id": state["id"], "jurisdiction": state["jurisdiction"],
        "situation": {"summary": _short(state["facts"].get("summary", ""), 300), "facts": state["facts"], "user_description": state["description"],
                      "clarifications": state.get("qa", [])},
        "urgency": state.get("urgency", {}), "provisions": provisions, "withheld_count": len(withheld),
        "limitation": state.get("limitation", []), "action_plan": state.get("action_plan", {}),
        "verification_summary": state.get("verification", {}).get("summary", {}),
        "notes": state.get("notes", []), "coverage": coverage,
        "engine": {"llm_used": state.get("llm_used", False), "dense_retrieval": state.get("dense_available", False),
                   "orchestrator": state.get("orchestrator", "sequential"), "queries": state.get("queries", [])},
    }
