from __future__ import annotations

from dataclasses import dataclass, field, asdict

from app.emergency.emergency_resources import load_verified_resources
from app.emergency.risk_detection import detect

SAFETY_RED = ("If you or someone else is in immediate danger, contact your local emergency services now, or move to a safe "
              "place and ask a trusted person nearby for help. Do not wait for the legal analysis.")


@dataclass
class UrgencyAssessment:
    level: str
    indicators: list[dict]
    guidance: str
    resources: list[dict] = field(default_factory=list)
    resources_note: str = ""

    def to_dict(self) -> dict:
        return asdict(self)


def classify(text: str, min_words: int = 6) -> UrgencyAssessment:
    if len((text or "").split()) < min_words:
        return UrgencyAssessment("UNCERTAIN", [], "Not enough information to judge urgency. Please describe what happened.")
    ind = detect(text)
    levels = {i.level for i in ind}
    level = "RED" if "RED" in levels else "AMBER" if "AMBER" in levels else "GREEN"
    guidance = {"RED": SAFETY_RED,
                "AMBER": "There may be an urgent notice, deadline or imminent action. Keep all documents and check the relevant "
                         "dates promptly with a qualified legal professional.",
                "GREEN": "No immediate danger or approaching deadline was detected from the text provided (keyword screen only)."}[level]
    res = load_verified_resources() if level == "RED" else []
    note = "" if res or level != "RED" else "No verified emergency contact details are configured in this installation."
    return UrgencyAssessment(level, [i.to_dict() for i in ind], guidance, res, note)
