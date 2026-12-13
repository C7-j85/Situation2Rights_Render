"""Deterministic first-pass urgency screen. Keyword based: it can miss cases and is NOT a substitute for judgment.

RED = immediate danger / serious ongoing harm; AMBER = urgent deadline, notice or imminent adverse action;
GREEN = nothing detected; UNCERTAIN = too little information.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field, asdict

RED_PATTERNS = {
    "physical violence or threat": r"\b(beat(ing|en)?|hit|hitting|assault(ed)?|attack(ed)?|stabb?(ed|ing)|threaten(ed|ing|s)?|kill(ing)?|rape[d]?|acid|beaten up|violen(t|ce))\b",
    "unlawful confinement": r"\b(locked (me|him|her|them) (in|up)|confined|kidnap(ped)?|held against (my|his|her|their) will|illegally detained|wrongfully confined|not allowed to leave)\b",
    "danger to a child": r"\b(child|son|daughter|baby|minor)\b.{0,60}\b(abused|beaten|in danger|unsafe|missing|abducted|trafficked)\b",
    "self-harm / suicide risk": r"\b(suicid(e|al)|kill myself|end my life|want to die)\b",
}
AMBER_PATTERNS = {
    "imminent eviction / demolition": r"\b(evict(ed|ion)|demolition|demolish(ed)?|vacate (the )?(house|premises)|bulldoz(er|ed))\b",
    "court notice or hearing": r"\b(court (notice|summons|hearing|date)|summons|hearing (is )?(on|tomorrow|next)|show[- ]cause notice|warrant)\b",
    "approaching deadline": r"\b(deadline|last date|within \d+ (days?|weeks?|months?)|time limit|expires?)\b",
    "arrest / detention in progress": r"\b(arrest(ed)?|detained|taken to (the )?police station|custody|remand)\b",
    "adverse order or termination": r"\b(terminated|cancelled|cancellation order|dismissed from service|suspended|notice period)\b",
}
NEGATION = re.compile(r"\b(no|not|never|without|nobody|none|nothing|n't)\b\s+(\w+\s+){0,2}$", re.I)


@dataclass
class Indicator:
    level: str
    category: str
    matched: str

    def to_dict(self) -> dict:
        return asdict(self)


def _scan(text: str, patterns: dict[str, str], level: str) -> list[Indicator]:
    found = []
    for cat, rx in patterns.items():
        for m in re.finditer(rx, text, re.I | re.S):
            if NEGATION.search(text[max(0, m.start() - 20):m.start()]):
                continue  # e.g. "no threat", "not beaten"
            found.append(Indicator(level, cat, m.group(0)[:60]))
            break
    return found


def detect(text: str) -> list[Indicator]:
    return _scan(text, RED_PATTERNS, "RED") + _scan(text, AMBER_PATTERNS, "AMBER")
