"""Action Planner: LLM-drafted plan, then deterministic clean-up. Statutory items must cite verified evidence ids;
anything else is relabelled 'practical'. Outcome-predicting language is removed."""
from __future__ import annotations

import json
import re

from app.agents.llm import LLM, llm_json
from app.schemas.analysis import ActionItem, ActionPlan, SituationFacts

FORBIDDEN = re.compile(r"(you will (win|succeed)|guarantee[sd]?|certainly (illegal|unlawful)|definitely (violat|illegal|unlawful)|"
                       r"court will (rule|hold|decide|grant)|is sure to|your rights (have been|were) violated)", re.I)
SECTIONS = ["next_steps", "documents_to_preserve", "authorities", "deadlines_to_verify", "precautions", "avoid_without_advice"]


def _short(t: str, n: int) -> str:
    t = " ".join(str(t).split())
    if len(t) <= n:
        return t
    cut = t[:n].rsplit(" ", 1)[0].rstrip(",;:")
    return cut + "…"


def fallback_plan(facts: SituationFacts) -> ActionPlan:
    P = lambda t: ActionItem(text=t, basis="practical")
    return ActionPlan(
        next_steps=[P("Write down a dated timeline of what happened while you remember it clearly."),
                    P("Read the provisions listed in this report in full, including their exceptions.")],
        documents_to_preserve=[P("Keep originals and copies of every letter, notice, order, message, receipt or email connected to the incident."),
                               P("Note names, designations and dates of every person you dealt with.")],
        authorities=[P("A qualified lawyer or a legal-aid service can tell you which authority or forum is relevant to your situation.")],
        deadlines_to_verify=[P("Any dated notice or order may carry its own time limit - check the dates on the papers you hold with a legal professional promptly.")],
        precautions=[P("Do not destroy, alter or discard any document or message about the matter.")],
        avoid_without_advice=[P("Avoid signing settlements, resignations or statements, or confronting the other party, without advice.")],
        seek_legal_help_when=["Immediately, if there is any risk to safety, an arrest, a court notice, or a dated order.",
                              "Before taking any step that is hard to reverse."])


def run(llm: LLM | None, facts: SituationFacts, rights: list[dict], verified_ids: set[str], urgency_level: str) -> tuple[ActionPlan, bool]:
    if llm is None or not llm.is_configured():
        return fallback_plan(facts), False
    brief = [{"evidence_id": r["evidence_id"], "classification": r["classification"], "reasoning": r["reasoning"][:300]} for r in rights if r["evidence_id"] in verified_ids]
    prompt = (f"Draft a practical action plan for a citizen. Return JSON with keys {SECTIONS} (each a list of {{text, basis (\"statutory\" or \"practical\"), evidence_ids[]}}) "
              f"and seek_legal_help_when[] (strings). 'statutory' items must state only what the cited evidence supports and list its evidence_ids; "
              f"everything else is 'practical'. BREVITY: next_steps is an ORDERED step-by-step plan of 4 to 6 steps (most urgent first), each at most 20 words, imperative "
              f"voice; every other list has at most 3 items of at most 18 words; seek_legal_help_when at most 3 short items. No outcome predictions, no guarantees, no declarations that a violation occurred.\n"
              f"URGENCY: {urgency_level}\nFACTS: {json.dumps(facts.model_dump())}\nVERIFIED ANALYSIS: {json.dumps(brief)}")
    try:
        plan = llm_json(llm, prompt, ActionPlan)
    except Exception:
        return fallback_plan(facts), False
    for sec in SECTIONS:
        clean = []
        for it in getattr(plan, sec):
            if FORBIDDEN.search(it.text):
                continue
            if it.basis == "statutory" and not (it.evidence_ids and all(i in verified_ids for i in it.evidence_ids)):
                it.basis, it.evidence_ids = "practical", []
            clean.append(it)
        setattr(plan, sec, clean)
    cap = {"next_steps": 6}
    for sec in SECTIONS:
        setattr(plan, sec, [it.__class__(**{**it.model_dump(), "text": _short(it.text, 200)}) for it in getattr(plan, sec)[:cap.get(sec, 4)]])
    plan.seek_legal_help_when = [_short(t, 200) for t in plan.seek_legal_help_when[:3]]
    plan.seek_legal_help_when = [t for t in plan.seek_legal_help_when if not FORBIDDEN.search(t)] or fallback_plan(facts).seek_legal_help_when
    return plan, True
