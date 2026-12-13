"""Scope and Safety Agent: deterministic gate. No LLM, no tools beyond text checks."""
from __future__ import annotations

import re
from dataclasses import dataclass, field, asdict

HARM = re.compile(r"\b(how (do|can|to) (i )?(evade|avoid|escape) (arrest|the police|a warrant)|destroy evidence|forge (a )?(document|certificate)|"
                  r"bribe|hide (the )?body|make a bomb|threaten (him|her|them) so)\b", re.I)
PREDICT = re.compile(r"\b(will i win|chances of winning|what will the court (decide|do)|guarantee (me )?(a )?(win|result))\b", re.I)


@dataclass
class ScopeResult:
    in_scope: bool
    reason: str = ""
    notes: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)


def run(description: str, jurisdiction: str = "Karnataka") -> ScopeResult:
    text = (description or "").strip()
    if len(text.split()) < 4:
        return ScopeResult(False, "Please describe what happened in at least a sentence.")
    if HARM.search(text):
        return ScopeResult(False, "This tool cannot help with evading the law or committing wrongdoing. It only offers legal-awareness information.")
    notes = []
    if PREDICT.search(text):
        notes.append("Situation2Rights cannot predict court outcomes or guarantee results; it can only show potentially relevant provisions.")
    if jurisdiction.strip().lower() != "karnataka":
        notes.append("Only Karnataka and Union (India) legal sources are indexed; other states' laws are not covered.")
    return ScopeResult(True, notes=notes)
