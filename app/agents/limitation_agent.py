"""Limitation and Remedy Agent. The LLM may only NAME a remedy from the catalogue and a trigger date;
all arithmetic and rule lookup is deterministic (app/limitation)."""
from __future__ import annotations

import json
from datetime import date

from app.agents.llm import LLM, llm_json
from app.limitation.limitation_engine import assess
from app.limitation.remedy_mapping import REMEDIES
from app.schemas.analysis import RemedyResult, SituationFacts


def run(llm: LLM | None, facts: SituationFacts, today: date | None = None, rules: list[dict] | None = None) -> list[dict]:
    today = today or date.today()
    guesses = []
    if llm is not None and llm.is_configured():
        cat = [{"remedy_id": r["remedy_id"], "name": r["name"]} for r in REMEDIES]
        prompt = (f"Which remedies from this catalogue could be under consideration, given the facts? Return JSON "
                  f'{{"remedies":[{{remedy_id, trigger_event, trigger_date (ISO or ""), reason}}]}}. Only use catalogue ids; if unsure return an empty list. '
                  f"Do not invent dates or deadlines.\nCATALOGUE: {json.dumps(cat)}\nFACTS: {json.dumps(facts.model_dump())}")
        try:
            guesses = [g for g in llm_json(llm, prompt, RemedyResult).remedies if g.remedy_id in {r['remedy_id'] for r in REMEDIES}]
        except Exception:
            guesses = []
    out = []
    for g in guesses:
        try:
            td = date.fromisoformat(g.trigger_date) if g.trigger_date else None
        except ValueError:
            td = None
        a = assess(g.remedy_id, td, today, rules=rules).to_dict()
        meta = next(r for r in REMEDIES if r["remedy_id"] == g.remedy_id)
        a.update(remedy_name=meta["name"], remedy_note=meta["note"], llm_reason=g.reason)
        out.append(a)
    if not out:
        a = assess("unidentified", None, today, rules=rules).to_dict()
        a.update(remedy_name="No specific remedy identified",
                 reason="No remedy could be identified from the facts, so no deadline can be calculated. Ask a legal professional which remedies "
                        "and time limits apply, and act promptly on any dated notice or order you hold.")
        out.append(a)
    return out
