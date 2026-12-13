"""FastAPI endpoint tests (no network, no Gemini key needed)."""
import os

import pytest

pytest.importorskip("httpx")
from fastapi.testclient import TestClient

from app import main
from tests.helpers import ensure_ingested


@pytest.fixture(scope="module")
def client(monkeypatch_module=None):
    ensure_ingested()
    os.environ["GEMINI_API_KEY"] = ""
    main._state.update(svc=None, orch=None)
    with TestClient(main.app) as c:
        main._state["svc"].use_dense = False     # keep the API tests independent of the embedding model download
        yield c


def test_health_and_docs(client):
    r = client.get("/health").json()
    assert r["status"] == "ok" and r["index_loaded"] and r["documents"] >= 1
    assert client.get("/docs").status_code == 200


def test_cors_allows_vite_origin(client):
    r = client.get("/health", headers={"Origin": "http://localhost:5173"})
    assert r.headers["access-control-allow-origin"] == "http://localhost:5173"


def test_analyze_endpoint_and_session_endpoints(client):
    r = client.post("/api/analyze", json={"description": "The police arrested me and did not tell me the grounds of arrest."})
    assert r.status_code == 200
    d = r.json()
    assert d["status"] in ("completed", "needs_clarification") and d["disclaimer"].startswith("Situation2Rights is an educational")
    sid = d["session_id"]
    for path in ("evidence", "deadlines", "action-plan"):
        assert client.get(f"/api/{path}/{sid}").status_code == 200
    assert client.get("/api/session/doesnotexist").status_code == 404


def test_analyze_validation(client):
    assert client.post("/api/analyze", json={"description": "short"}).status_code == 422


def test_legal_provisions_search_returns_source_metadata(client):
    r = client.get("/api/legal-provisions", params={"q": "arrest grounds magistrate"}).json()
    assert r["items"] and all(i.get("source_url") or i.get("document") for i in r["items"])


def test_admin_requires_secret(client):
    assert client.get("/admin/documents").status_code == 401
    assert client.get("/admin/documents", headers={"X-Admin-Secret": "wrong"}).status_code == 401


def test_frontend_is_served_when_built(client):
    from app.config import get_settings
    if (get_settings().root / "frontend" / "dist" / "index.html").exists():
        r = client.get("/analyze")
        assert r.status_code == 200 and "<div id=\"root\">" in r.text
