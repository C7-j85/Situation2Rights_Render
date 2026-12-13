from datetime import date

from app.emergency.urgency_classifier import classify
from app.limitation.limitation_engine import add_months, assess

SYNTH = [{"rule_id": "SYNTHETIC-TEST", "remedy_id": "demo", "trigger_event": "date of order", "verified": True,
          "source": "synthetic test fixture - not a real legal rule", "period": {"value": 3, "unit": "months"}}]


def test_no_rule_means_cannot_calculate():
    r = assess("anything", date(2026, 1, 1), date(2026, 2, 1), rules=[])
    assert r.status == "cannot_calculate" and "cannot be reliably calculated" in r.reason


def test_shipped_rules_file_invents_nothing():
    assert assess("constitution-art-226", date(2026, 1, 1), date(2026, 2, 1)).status == "cannot_calculate"


def test_unverified_rule_ignored():
    bad = [{**SYNTH[0], "verified": False}]
    assert assess("demo", date(2026, 1, 1), date(2026, 2, 1), rules=bad).status == "cannot_calculate"


def test_statuses():
    assert assess("demo", date(2026, 1, 10), date(2026, 1, 20), rules=SYNTH).status == "within_time"
    assert assess("demo", date(2026, 1, 10), date(2026, 4, 5), rules=SYNTH).status == "approaching"
    r = assess("demo", date(2026, 1, 10), date(2026, 5, 1), rules=SYNTH)
    assert r.status.startswith("apparently_expired") and r.days_remaining < 0
    assert any("does not mean the underlying constitutional right" in n for n in r.notes)


def test_unknown_trigger_date():
    assert assess("demo", None, date(2026, 1, 1), rules=SYNTH).status == "cannot_calculate"


def test_month_end_clamping_and_exclusion():
    assert add_months(date(2026, 11, 30), 3) == date(2027, 2, 28)
    assert assess("demo", date(2026, 1, 10), date(2026, 1, 11), excluded_days=10, rules=SYNTH).deadline == "2026-04-20"


def test_emergency_levels():
    assert classify("My landlord threatened to beat me and locked me in the room").level == "RED"
    assert classify("I received a notice that I must vacate the house within 7 days").level == "AMBER"
    assert classify("I would like to understand my rights about school fee structure").level == "GREEN"
    assert classify("help").level == "UNCERTAIN"


def test_red_gives_guidance_and_no_invented_numbers():
    a = classify("He attacked me yesterday and still threatens to kill me")
    assert a.level == "RED" and "immediate danger" in a.guidance and a.resources == [] and a.resources_note
    assert not any(ch.isdigit() for ch in a.guidance)


def test_negation_not_red():
    assert classify("There was no threat and nobody was beaten, I only want information about admission rules").level != "RED"
