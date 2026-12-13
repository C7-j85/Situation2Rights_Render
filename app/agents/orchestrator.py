"""Orchestrator: owns sessions; starts analyses, accepts clarification answers, re-runs the workflow with new facts."""
from __future__ import annotations

from app.database.repositories import Repository
from app.workflows.analysis_graph import Ctx, run_pipeline
from app.workflows.state import new_state


class Orchestrator:
    def __init__(self, llm, retrieval, repo: Repository):
        self.repo = repo
        self.ctx = Ctx(llm, retrieval, repo.log_agent)

    def _run(self, state: dict) -> dict:
        state["status"] = "in_progress"
        state["notes"] = []   # notes are regenerated on every run
        try:
            state = run_pipeline(self.ctx, state)
        except Exception as exc:  # never lose the session; surface a safe error
            state["status"], state["stop_reason"] = "error", f"Analysis failed: {type(exc).__name__}"
            self.repo.log_agent(state["id"], "orchestrator", "error", f"{type(exc).__name__}: {str(exc)[:300]}")
        self.repo.save_session(state)
        return state

    def start(self, description: str, jurisdiction: str = "Karnataka", incident_date: str = "") -> dict:
        state = new_state(description, jurisdiction, incident_date)
        self.repo.new_session(state)
        return self._run(state)

    def answer(self, session_id: str, key: str, answer: str) -> dict:
        state = self.repo.get_session(session_id)
        if state is None:
            raise KeyError("unknown session")
        pq = state.get("pending_question")
        if state["status"] != "needs_clarification" or not pq or pq["key"] != key:
            raise ValueError("No matching clarification question is pending for this session.")
        state["qa"].append({"key": key, "question": pq.get("_question_text") or pq["question"], "answer": answer.strip()[:500]})
        state["asked_keys"].append(key)
        state["pending_question"] = None
        return self._run(state)

    def skip_clarification(self, session_id: str) -> dict:
        """Proceed with the facts known so far (the citizen chose not to answer more questions)."""
        state = self.repo.get_session(session_id)
        if state is None:
            raise KeyError("unknown session")
        state["asked_keys"] += ["__skipped__"] * 5
        state["pending_question"] = None
        return self._run(state)
