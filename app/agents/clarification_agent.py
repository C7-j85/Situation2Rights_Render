"""Adaptive Clarification Agent: picks ONE next question; bounded; never repeats."""
from __future__ import annotations

from app.schemas.analysis import MissingFact, SituationFacts

MAX_QUESTIONS = 3


def next_question(facts: SituationFacts, asked_keys: list[str]) -> MissingFact | None:
    if len(asked_keys) >= MAX_QUESTIONS:
        return None
    pool = [m for m in facts.missing_facts if m.key not in asked_keys]
    pool.sort(key=lambda m: (not m.essential,))
    return pool[0] if pool else None


def question_payload(q: MissingFact, asked: int) -> dict:
    options = q.options or (["Yes", "No", "I am not sure"] if q.answer_type == "yes_no" else [])
    return {"key": q.key, "question": q.question, "answer_type": q.answer_type, "options": options,
            "progress": {"asked": asked, "max": MAX_QUESTIONS}}
