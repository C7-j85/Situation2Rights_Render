"""Situation Understanding Agent: ordinary language -> SituationFacts (LLM, validated) with a clearly-labelled heuristic fallback."""
from __future__ import annotations

import re

from app.agents.llm import LLM, LLMError, llm_json
from app.legal_knowledge.query_expansion import tags_from_text
from app.schemas.analysis import DateFact, SituationFacts

PUBLIC_RX = re.compile(r"\b(government|govt|department|ministry|municipal|corporation of|police|public sector|state-run|panchayat|board of)\b", re.I)
PRIVATE_RX = re.compile(r"\b(private (company|employer|school|firm)|my company|multinational|startup)\b", re.I)
DATE_RX = re.compile(r"\b(\d{4}-\d{2}-\d{2}|\d{1,2}[/-]\d{1,2}[/-]\d{4})\b")


def heuristic(description: str, jurisdiction: str) -> SituationFacts:
    org = "public" if PUBLIC_RX.search(description) and not PRIVATE_RX.search(description) else \
          "private" if PRIVATE_RX.search(description) else "unknown"
    return SituationFacts(
        summary=description.strip()[:400], incident_nature="", organisation_type=org,
        dates=[DateFact(label="mentioned date", value=d) for d in DATE_RX.findall(description)],
        state=jurisdiction, domain_tags=tags_from_text(description),
        assumptions=["Keyword-based extraction was used because the language model was unavailable; details may be incomplete."])


def run(llm: LLM | None, description: str, jurisdiction: str, incident_date: str, qa: list[dict], asked_keys: list[str]) -> tuple[SituationFacts, bool, str]:
    """Returns (facts, llm_used, note)."""
    if llm is None or not llm.is_configured():
        return heuristic(description, jurisdiction), False, "Gemini is not configured: using keyword extraction only; no clarification questions can be generated."
    answers = "\n".join(f"- Q: {x['question']}\n  A (user): {x['answer']}" for x in qa) or "(none yet)"
    prompt = f"""Extract structured facts from the citizen's description.
USER DESCRIPTION (verbatim): {description}
JURISDICTION CHOSEN BY USER: {jurisdiction}
INCIDENT DATE GIVEN BY USER: {incident_date or 'not given'}
CLARIFICATION ANSWERS SO FAR:
{answers}

Return JSON with keys: summary, incident_nature, parties[], organisation_type ("public"|"private"|"unknown"), dates[{{label,value}}],
location, state, actions_taken[], documents_received[], domain_tags[] (from: education, public employment, private employment, arrest,
police, assembly, expression, discrimination, life and liberty), missing_facts[{{key, question, answer_type ("yes_no"|"text"|"date"|"choice"), options[], essential}}],
assumptions[].
Keep `summary` to 1-2 short plain-language sentences. Rules: facts must come from the user's words only; put anything you infer in assumptions. missing_facts must list ONLY facts that would
materially change which legal provisions apply (max 3, only the most important), phrased as short simple questions, and must NOT repeat these already-asked keys: {asked_keys}."""
    try:
        facts = llm_json(llm, prompt, SituationFacts)
    except Exception as exc:  # LLMError or provider failure
        return heuristic(description, jurisdiction), False, f"Language model unavailable ({type(exc).__name__}: {str(exc)[:200]}); using keyword extraction."
    facts.missing_facts = [m for m in facts.missing_facts if m.key not in asked_keys][:3]
    if qa:   # the citizen has already answered questions: fold the answers in and stop asking (bounded clarification, faster result)
        facts.missing_facts = []
    if not facts.domain_tags:
        facts.domain_tags = tags_from_text(description + " " + answers)
    return facts, True, ""
