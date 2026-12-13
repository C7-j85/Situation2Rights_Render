"""Regression tests for the Windows file-lock bug and the Gemini model fallback."""
import os
import sys
import tempfile
import types
from pathlib import Path

from app.database.repositories import Repository
from app.services import gemini_service
from app.services.gemini_service import GeminiService, GeminiUnavailable


def test_repository_releases_sqlite_file_immediately():
    """On Windows an unclosed sqlite connection makes deleting the file fail (WinError 32). The file must be deletable at once."""
    d = tempfile.mkdtemp()
    repo = Repository(Path(d) / "t.sqlite3")
    sid = repo.new_session({"status": "new"})
    repo.log_agent(sid, "scope", "ok", {"a": 1})
    assert repo.get_session(sid)["id"] == sid and repo.agent_logs(sid)
    (Path(d) / "t.sqlite3").unlink()          # would raise PermissionError on Windows if a connection leaked
    os.rmdir(d)


def _fake_genai(monkeypatch, bad_models):
    calls = []

    class Models:
        def generate_content(self, model, contents, config):
            calls.append(model)
            if model in bad_models:
                raise RuntimeError("404 NOT_FOUND: model is not found for API version")
            return types.SimpleNamespace(text='{"ok": true}')

    class Client:
        def __init__(self, api_key): self.models = Models()

    google = types.ModuleType("google"); genai = types.ModuleType("google.genai")
    genai.Client = Client
    genai.types = types.SimpleNamespace(GenerateContentConfig=lambda **kw: kw)
    google.genai = genai
    monkeypatch.setitem(sys.modules, "google", google)
    monkeypatch.setitem(sys.modules, "google.genai", genai)
    return calls


def test_unknown_model_falls_back_to_a_working_one(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "test-key-not-real")
    monkeypatch.setattr(GeminiService, "_working_model", None)
    calls = _fake_genai(monkeypatch, bad_models={"gemini-does-not-exist"})
    out = GeminiService(model="gemini-does-not-exist").generate_json("hi")
    assert out == '{"ok": true}' and calls[0] == "gemini-does-not-exist" and len(calls) == 2
    assert GeminiService._working_model == calls[-1]


def test_invalid_key_error_is_clear_and_never_leaks_key(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "secret-key-123")
    monkeypatch.setattr(GeminiService, "_working_model", None)

    class Models:
        def generate_content(self, **kw): raise RuntimeError("400 API key not valid secret-key-123")

    class Client:
        def __init__(self, api_key): self.models = Models()

    google = types.ModuleType("google"); genai = types.ModuleType("google.genai")
    genai.Client = Client; genai.types = types.SimpleNamespace(GenerateContentConfig=lambda **kw: kw); google.genai = genai
    monkeypatch.setitem(sys.modules, "google", google); monkeypatch.setitem(sys.modules, "google.genai", genai)
    try:
        GeminiService().generate_json("hi")
        assert False, "should raise"
    except GeminiUnavailable as exc:
        assert "secret-key-123" not in str(exc) and "GEMINI_API_KEY" in str(exc)
