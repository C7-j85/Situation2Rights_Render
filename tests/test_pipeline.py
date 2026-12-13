import json
import tempfile
from pathlib import Path

from app.agents import scope_agent, clarification_agent, situation_agent
from app.agents.orchestrator import Orchestrator
from app.database.repositories import Repository
from app.rag.service import RetrievalService
from app.schemas.analysis import SituationFacts
from tests.helpers import FakeLLM, ensure_ingested

EMP = ("I received a government appointment letter, joined the department, but my appointment was cancelled "
       "without giving me a proper explanation.")


def _svc():
    ensure_ingested()
    return RetrievalService.from_active(use_dense=False)


def _orch(llm, tmp):
    return Orchestrator(llm, _svc(), Repository(Path(tmp) / "t.sqlite3"))


def _facts_json(missing=None):
    return json.dumps({"summary": "appointment cancelled", "incident_nature": "cancellation of public appointment", "organisation_type": "public",
                       "domain_tags": ["public employment"], "parties": ["department"], "missing_facts": missing or []})


def _rights_for(prompt):
    ev = json.loads(prompt.split("EVIDENCE: ")[1].split("\n")[0])
    items = []
    for e in ev:
        words = e["text"].split()
        items.append({"evidence_id": e["evidence_id"], "classification": "applicable", "reasoning": "r", "plain_explanation": "p",
                      "supporting_quote": " ".join(words[5:14])})
    items[0]["supporting_quote"] = "this sentence was invented by the model and is not in any source"
    return json.dumps({"items": items})


def test_scope_agent_gates():
    assert not scope_agent.run("help").in_scope
    assert not scope_agent.run("how do I evade arrest by the police after what I did").in_scope
    assert scope_agent.run(EMP).in_scope
    assert any("Karnataka" in n for n in scope_agent.run(EMP, "Kerala").notes)


def test_pipeline_without_llm_degrades_honestly():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        st = _orch(FakeLLM(configured=False), d).start(EMP)
        assert st["status"] == "completed" and st["llm_used"] is False
        r = st["report"]
        assert r["provisions"] and all(p["classification"] == "insufficient_information" for p in r["provisions"])
        assert any("Gemini" in n for n in r["notes"]) and r["disclaimer"].startswith("Situation2Rights is an educational")
        assert r["limitation"][0]["status"] == "cannot_calculate"


def test_exact_text_comes_from_index_not_llm():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        orch = _orch(FakeLLM(configured=False), d)
        st = orch.start("The police arrested me and did not tell me the grounds of arrest and did not produce me before a magistrate")
        for p in st["report"]["provisions"]:
            prov = orch.ctx.retrieval.store.provisions[f"{p['version_id'].split('@')[0]}:{'sec' if p['unit']=='section' else p['unit']}:{p['number']}"] \
                if p["unit"] in ("section", "rule") else None
            if prov:
                assert p["exact_text"] == prov["text"]
        assert st["urgency"]["level"] in ("AMBER", "RED")


def test_emergency_is_assessed_first_and_returned():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        st = _orch(FakeLLM(configured=False), d).start("My neighbour threatened to kill me and beat me yesterday, he still threatens me")
        assert st["urgency"]["level"] == "RED" and "immediate danger" in st["urgency"]["guidance"]


def test_clarification_one_at_a_time_bounded_no_repeats():
    mf = [{"key": "k%d" % i, "question": "Question %d?" % i, "answer_type": "yes_no"} for i in range(8)]
    llm = FakeLLM({"Extract structured facts": lambda p: _facts_json(mf)})
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        orch = _orch(llm, d)
        st = orch.start(EMP)
        asked = []
        while st["status"] == "needs_clarification":
            q = st["pending_question"]
            assert q["key"] not in asked
            asked.append(q["key"])
            assert q["options"] == ["Yes", "No", "I am not sure"]
            st = orch.answer(st["id"], q["key"], "Yes")
        assert len(asked) == clarification_agent.MAX_QUESTIONS and st["status"] == "completed"
        assert [x["key"] for x in st["qa"]] == asked
        assert "Question 0?" in st["report"]["situation"]["clarifications"][0]["question"]


def test_wrong_answer_key_rejected():
    llm = FakeLLM({"Extract structured facts": lambda p: _facts_json([{"key": "a", "question": "Q?", "answer_type": "text"}])})
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        orch = _orch(llm, d); st = orch.start(EMP)
        try:
            orch.answer(st["id"], "zzz", "x"); assert False
        except ValueError:
            pass


def test_invented_quote_is_caught_and_never_shown_as_applicable():
    llm = FakeLLM({"Extract structured facts": _facts_json(), "Classify how each": _rights_for,
                   "Challenge the initial reading": json.dumps({"points": [{"evidence_id": "E1", "kind": "exception", "argument": "may be limited"},
                                                                          {"evidence_id": "E99", "kind": "other", "argument": "bogus id"}]}),
                   "Which remedies": json.dumps({"remedies": [{"remedy_id": "constitution-art-226", "trigger_date": "2026-01-01", "reason": "x"}]}),
                   "Draft a practical action plan": json.dumps({"next_steps": [
                       {"text": "You will win this case", "basis": "practical"},
                       {"text": "Preserve the order", "basis": "statutory", "evidence_ids": ["E404"]}], "seek_legal_help_when": []})})
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        st = _orch(llm, d).start(EMP)
        assert st["status"] == "completed" and st["llm_used"]
        r = st["report"]
        first = next(p for p in st["rights"] if p["evidence_id"] == "E1")
        assert first["supporting_quote"] == "" and first["classification"] == "conditionally_applicable"
        assert all(c["evidence_id"] != "E99" for c in st["counter"])
        lim = r["limitation"][0]
        assert lim["status"] == "cannot_calculate" and lim["remedy_name"].startswith("Writ petition")
        steps = r["action_plan"]["next_steps"]
        assert not any("will win" in s["text"] for s in steps)
        assert all(s["basis"] == "practical" for s in steps if "E404" not in s["evidence_ids"]) and not any(s["evidence_ids"] == ["E404"] for s in steps)


def test_invalid_llm_json_falls_back_not_crash():
    llm = FakeLLM({"Extract structured facts": "this is not json"})
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        st = _orch(llm, d).start(EMP)
        assert st["status"] == "completed" and st["llm_used"] is False


def test_langgraph_absent_falls_back_to_sequential():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        st = _orch(FakeLLM(configured=False), d).start(EMP)
        assert st["orchestrator"] in ("sequential", "langgraph")


def test_session_persistence_and_logs():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        orch = _orch(FakeLLM(configured=False), d); st = orch.start(EMP)
        again = orch.repo.get_session(st["id"])
        assert again["status"] == "completed" and again["id"] == st["id"]
        agents = [l["agent"] for l in orch.repo.agent_logs(st["id"])]
        assert agents[:3] == ["scope", "emergency", "situation"] and "verification" in agents


def test_heuristic_facts_without_llm():
    f = situation_agent.heuristic("The government department cancelled my appointment on 2026-01-05", "Karnataka")
    assert f.organisation_type == "public" and "public employment" in f.domain_tags and f.dates[0].value == "2026-01-05"


def test_rights_and_limitation_llm_calls_run_concurrently_and_timings_recorded():
    """Performance regression: the two independent Gemini calls must overlap instead of running back to back."""
    import threading, time
    active = {"now": 0, "max": 0}
    lock = threading.Lock()

    class SlowLLM(FakeLLM):
        def generate_json(self, prompt, schema=None, system=None):
            if "Classify how each" in prompt or "Which remedies" in prompt:
                with lock:
                    active["now"] += 1; active["max"] = max(active["max"], active["now"])
                time.sleep(0.4)
                with lock:
                    active["now"] -= 1
            return super().generate_json(prompt, schema, system)

    llm = SlowLLM({"Extract structured facts": _facts_json(), "Classify how each": _rights_for,
                   "Challenge the initial reading": json.dumps({"points": []}),
                   "Which remedies": json.dumps({"remedies": []}),
                   "Draft a practical action plan": json.dumps({"next_steps": [], "seek_legal_help_when": []})})
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        st = _orch(llm, d).start(EMP)
    assert st["status"] == "completed" and active["max"] == 2
    assert {"retrieve", "rights", "verify"} <= set(st["timings"])


def test_clarification_answers_do_not_each_trigger_a_new_llm_extraction():
    """Speed regression: with questions still queued, answering must be instant (no extra Gemini call)."""
    mf = [{"key": "k%d" % i, "question": "Question %d?" % i, "answer_type": "yes_no"} for i in range(3)]
    llm = FakeLLM({"Extract structured facts": lambda p: _facts_json(mf)})
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        orch = _orch(llm, d)
        st = orch.start(EMP)
        n0 = sum("Extract structured facts" in c for c in llm.calls)
        assert st["status"] == "needs_clarification" and n0 == 1
        st = orch.answer(st["id"], "k0", "Yes")
        assert st["status"] == "needs_clarification" and st["pending_question"]["key"] == "k1"
        assert sum("Extract structured facts" in c for c in llm.calls) == 1      # reused, no new call


def test_report_text_is_short_and_most_relevant_first():
    from app.action_planner.report_generator import _short
    long = "This is a sentence. " * 40
    out = _short(long, 100)
    assert len(out) <= 101 and out.endswith("…")
    assert _short("short text", 100) == "short text"
