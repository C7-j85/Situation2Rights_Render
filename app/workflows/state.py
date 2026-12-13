"""Shared analysis state: a plain JSON-serialisable dict (so it can be stored and passed through LangGraph)."""
from __future__ import annotations


def new_state(description: str, jurisdiction: str = "Karnataka", incident_date: str = "") -> dict:
    return {"id": "", "status": "in_progress", "description": description.strip(), "jurisdiction": jurisdiction or "Karnataka",
            "incident_date": incident_date or "", "qa": [], "asked_keys": [], "pending_question": None, "scope": {}, "urgency": {},
            "facts": {}, "evidence": [], "rights": [], "counter": [], "limitation": [], "verification": {}, "action_plan": {},
            "report": {}, "notes": [], "llm_used": False, "dense_available": False, "queries": [], "regen_attempts": 0,
            "orchestrator": "sequential", "stop_reason": ""}
