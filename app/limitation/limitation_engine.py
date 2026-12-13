"""Remedy-specific limitation assessment (deterministic; no LLM date arithmetic).

Rules are read from data/legal_rules/limitation_rules.json and ONLY rules with ``"verified": true``
and a ``source`` are used. The shipped file contains NO rules, so every assessment currently returns
"cannot_calculate". No generic deadlines are invented.
"""
from __future__ import annotations

import calendar
import json
from dataclasses import dataclass, field, asdict
from datetime import date, timedelta
from pathlib import Path

from app.config import get_settings

WITHIN, APPROACHING, EXPIRED, CANNOT = "within_time", "approaching", "apparently_expired_review_required", "cannot_calculate"
EXPLAINER = ("Expiry of the limitation period for one remedy does not mean the underlying constitutional "
             "right has expired; other remedies and the effect of delay may still need review.")


def add_months(d: date, months: int) -> date:
    y, m = divmod(d.month - 1 + months, 12)
    y, m = d.year + y, m + 1
    return date(y, m, min(d.day, calendar.monthrange(y, m)[1]))


def add_period(start: date, value: int, unit: str) -> date:
    if unit == "days":
        return start + timedelta(days=value)
    if unit == "weeks":
        return start + timedelta(weeks=value)
    if unit == "months":
        return add_months(start, value)
    if unit == "years":
        return add_months(start, 12 * value)
    raise ValueError(f"unsupported unit {unit}")


@dataclass
class LimitationAssessment:
    remedy_id: str
    status: str
    rule_id: str = ""
    deadline: str = ""
    days_remaining: int | None = None
    trigger_event: str = ""
    trigger_date: str = ""
    period: str = ""
    excluded_days: int = 0
    reason: str = ""
    source: str = ""
    notes: list[str] = field(default_factory=lambda: [EXPLAINER])

    def to_dict(self) -> dict:
        return asdict(self)


def load_rules(path: Path | None = None) -> list[dict]:
    p = path or (get_settings().rules_dir / "limitation_rules.json")
    if not p.exists():
        return []
    rules = json.loads(p.read_text("utf-8")).get("rules", [])
    return [r for r in rules if r.get("verified") is True and r.get("source")]


def assess(remedy_id: str, trigger_date: date | None, today: date | None = None,
           excluded_days: int = 0, rules: list[dict] | None = None) -> LimitationAssessment:
    today = today or date.today()
    rules = load_rules() if rules is None else [r for r in rules if r.get("verified") is True and r.get("source")]
    rule = next((r for r in rules if r["remedy_id"] == remedy_id), None)
    if rule is None:
        return LimitationAssessment(remedy_id, CANNOT, reason="No verified limitation rule is on record for this remedy; "
                                    "the deadline cannot be reliably calculated.")
    if trigger_date is None:
        return LimitationAssessment(remedy_id, CANNOT, rule_id=rule["rule_id"], trigger_event=rule["trigger_event"],
                                    reason=f"The date of the triggering event ({rule['trigger_event']}) is not known.",
                                    source=rule["source"])
    p = rule["period"]
    deadline = add_period(trigger_date, int(p["value"]), p["unit"]) + timedelta(days=max(0, excluded_days))
    left = (deadline - today).days
    threshold = max(7, round(0.25 * (deadline - trigger_date).days))
    status = EXPIRED if left < 0 else APPROACHING if left <= threshold else WITHIN
    return LimitationAssessment(remedy_id, status, rule["rule_id"], deadline.isoformat(), left, rule["trigger_event"],
                                trigger_date.isoformat(), f"{p['value']} {p['unit']}", max(0, excluded_days),
                                source=rule["source"],
                                reason=rule.get("exclusions_note", ""))
