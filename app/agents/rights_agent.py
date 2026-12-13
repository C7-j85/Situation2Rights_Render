"""Rights Applicability Agent. The LLM classifies; deterministic code enforces that quotes are verbatim
and that 'applicable' is never asserted without a verified quotation from the evidence."""
from __future__ import annotations

import json

from app.agents.llm import LLM, llm_json
from app.schemas.analysis import RightsItem, RightsResult, SituationFacts
from app.verification.quotation_validator import verify_quotation

ACTOR_NOTE = ("Provisions in Part III of the Constitution are primarily directed at 'the State' (see Article 12 in the evidence "
              "if present). Check whether the other party is a public authority; do not assume a Part III right operates against a private party.")


def _prompt(facts: SituationFacts, evidence: list[dict], feedback: str = "") -> str:
    ev = [{"evidence_id": e["evidence_id"], "citation": e["citation"], "heading": e["heading"], "jurisdiction": e["jurisdiction"],
           "text": e["parent_text"][:2200]} for e in evidence]
    return f"""Classify how each numbered provision relates to the facts.
FACTS (user-stated unless under assumptions): {json.dumps(facts.model_dump(), ensure_ascii=False)}
ACTOR GUIDANCE: {ACTOR_NOTE}
EVIDENCE: {json.dumps(ev, ensure_ascii=False)}
{('REVIEWER FEEDBACK TO FIX: ' + feedback) if feedback else ''}
Return JSON {{"items":[{{evidence_id, classification ("applicable"|"conditionally_applicable"|"not_applicable"|"insufficient_information"),
reasoning, plain_explanation, conditions[], exceptions[], missing_facts[], supporting_quote}}]}}.
BREVITY (the reader is a layperson who will not read long text): reasoning at most 25 words; plain_explanation at most 30 words in
simple everyday language (start with what the provision means for this person); conditions and exceptions at most 2 items of at most 15 words each;
missing_facts at most 2 items. Rules: one item per evidence_id; supporting_quote must be copied EXACTLY (a contiguous substring, at least 5 words) from that evidence text,
or empty; never classify as not_applicable merely because a fact is unknown (use insufficient_information); mention exceptions/provisos
present in the text; do not state that a violation occurred; do not predict outcomes."""


def sanitize(result: RightsResult, evidence: list[dict]) -> list[dict]:
    by_id = {e["evidence_id"]: e for e in evidence}
    out, seen = [], set()
    for it in result.items:
        e = by_id.get(it.evidence_id)
        if not e or it.evidence_id in seen:
            continue
        seen.add(it.evidence_id)
        d = it.model_dump()
        d["quote_check"] = "none"
        if it.supporting_quote:
            qc = verify_quotation(it.supporting_quote, e["parent_text"], min_words=5)
            d["quote_check"] = qc.verdict
            if not qc.ok:
                d["supporting_quote"] = ""
        if d["classification"] in ("applicable", "conditionally_applicable") and d["quote_check"] not in ("exact", "normalised_match"):
            d["classification"] = "conditionally_applicable" if d["classification"] == "applicable" else d["classification"]
            d["conditions"] = d["conditions"] + ["No verifiable supporting quotation was produced; applicability is unconfirmed."]
            if it.classification == "applicable":
                d["downgraded"] = True
        out.append(d)
    for e in evidence:  # never silently drop an evidence item
        if e["evidence_id"] not in seen:
            out.append(RightsItem(evidence_id=e["evidence_id"], classification="insufficient_information",
                                  reasoning="This provision was retrieved but not assessed.").model_dump() | {"quote_check": "none"})
    return out


def run(llm: LLM | None, facts: SituationFacts, evidence: list[dict], feedback: str = "") -> tuple[list[dict], bool, str]:
    if not evidence:
        return [], False, "No evidence retrieved."
    if llm is None or not llm.is_configured():
        items = [RightsItem(evidence_id=e["evidence_id"], classification="insufficient_information",
                            reasoning="Applicability analysis requires the language model (Gemini), which is not configured. "
                                      "The provision text is shown for reference only.").model_dump() | {"quote_check": "none"} for e in evidence]
        return items, False, "Gemini not configured: provisions listed without applicability analysis."
    try:
        return sanitize(llm_json(llm, _prompt(facts, evidence, feedback), RightsResult), evidence), True, ""
    except Exception as exc:
        items = [RightsItem(evidence_id=e["evidence_id"], classification="insufficient_information",
                            reasoning="Applicability analysis failed; text shown for reference only.").model_dump() | {"quote_check": "none"} for e in evidence]
        return items, False, f"Rights analysis unavailable ({type(exc).__name__}: {str(exc)[:200]})."
