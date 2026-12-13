"""Counter-analysis Agent: argues why a provision may NOT apply. Evidence ids are validated; no new law is introduced."""
from __future__ import annotations

import json

from app.agents.llm import LLM, llm_json
from app.schemas.analysis import CounterResult, SituationFacts


def run(llm: LLM | None, facts: SituationFacts, evidence: list[dict], rights: list[dict]) -> tuple[list[dict], str]:
    if llm is None or not llm.is_configured() or not evidence:
        return [], "Counter-analysis skipped (language model unavailable)." if evidence else ""
    ev = [{"evidence_id": e["evidence_id"], "citation": e["citation"], "text": e["parent_text"][:1600]} for e in evidence]
    prompt = (f"Challenge the initial reading. For each provision list reasons it may NOT apply or may be limited: exceptions, restrictions, "
              f"conditions, territorial limits, public-vs-private actor distinctions, alternative readings. Be brief: at most 1 point per provision, each argument at most 20 words. Use only the evidence text; do not cite "
              f"other laws or cases. Return JSON {{\"points\":[{{evidence_id, kind, argument}}]}}.\nFACTS: {json.dumps(facts.model_dump())}\n"
              f"INITIAL CLASSIFICATIONS: {json.dumps([{'evidence_id': r['evidence_id'], 'classification': r['classification']} for r in rights])}\nEVIDENCE: {json.dumps(ev)}")
    try:
        res = llm_json(llm, prompt, CounterResult)
    except Exception as exc:
        return [], f"Counter-analysis unavailable ({type(exc).__name__})."
    valid = {e["evidence_id"] for e in evidence}
    return [p.model_dump() for p in res.points if p.evidence_id in valid], ""
