import os
import tempfile
from pathlib import Path

from app.legal_knowledge.source_registry import is_allowed_url
from app.rag.web_source_connector import extract_candidates
from app.services.gemini_service import GeminiService, GeminiUnavailable
from app.versioning.document_manager import DocumentManager, VersionError
from app.versioning.version_comparator import compare_provisions


def _reg(dm, d, name, content, label):
    f = Path(d) / name
    f.write_bytes(content)
    return dm.register_version("demo-act", "central_act", f, title="Demo Act", jurisdiction="India (Union)",
                               source_authority="test", edition_as_on=label)


def test_version_lifecycle_and_rollback():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        dm = DocumentManager(Path(d) / "data")
        v1 = _reg(dm, d, "a.pdf", b"%PDF v1", "2025-01-01")
        try:
            dm.activate(v1["version_id"]); assert False
        except VersionError:
            pass  # cannot activate before validation
        dm.record_validation(v1["version_id"], {}, True); dm.activate(v1["version_id"])
        v2 = _reg(dm, d, "b.pdf", b"%PDF v2", "2026-01-01")
        dm.record_validation(v2["version_id"], {}, True); dm.activate(v2["version_id"])
        assert dm.active_version("demo-act")["version_id"] == v2["version_id"]
        assert (Path(d) / "data" / v1["path"]).exists()  # history preserved
        assert dm.rollback("demo-act") == v1["version_id"]
        assert DocumentManager(Path(d) / "data").active_version("demo-act")["version_id"] == v1["version_id"]


def test_identical_bytes_not_duplicated_and_failed_validation_blocks_activation():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        dm = DocumentManager(Path(d) / "data")
        a = _reg(dm, d, "a.pdf", b"%PDF same", "x"); b = _reg(dm, d, "a2.pdf", b"%PDF same", "y")
        assert a["version_id"] == b["version_id"]
        dm.record_validation(a["version_id"], {"why": "bad"}, False)
        try:
            dm.activate(a["version_id"]); assert False
        except VersionError:
            pass


def test_version_comparison_detects_changes():
    old = [{"id": "p1", "text": "alpha  beta", "status": "in_force"}, {"id": "p2", "text": "gone", "status": "in_force"}]
    new = [{"id": "p1", "text": "alpha beta", "status": "in_force"}, {"id": "p3", "text": "new", "status": "in_force"}]
    r = compare_provisions(old, new)
    assert r["added"] == ["p3"] and r["removed"] == ["p2"] and r["changed"] == [] and r["unchanged"] == 1
    new[0]["text"] = "alpha gamma"
    assert compare_provisions(old, new)["changed"][0]["id"] == "p1"


def test_allowlist():
    assert is_allowed_url("https://www.indiacode.nic.in/x.pdf") and is_allowed_url("https://karnatakajudiciary.kar.nic.in/")
    assert not is_allowed_url("https://some-legal-blog.com/act.pdf") and not is_allowed_url("ftp://www.sci.gov.in/a")


def test_link_discovery_requires_all_phrases_and_allowlisted_host():
    html = ('<a href="/a.pdf">Right of Children to Free and Compulsory Education Act, 2009</a>'
            '<a href="https://evil.example/b.pdf">Right of Children to Free and Compulsory Education Act</a>'
            '<a href="/c.pdf">Some other Act</a>')
    c = extract_candidates(html, "https://www.indiacode.nic.in/", ["right of children to free and compulsory education"])
    assert [x["url"] for x in c] == ["https://www.indiacode.nic.in/a.pdf"]


def test_missing_gemini_key_is_graceful():
    old = os.environ.pop("GEMINI_API_KEY", None)
    try:
        g = GeminiService()
        assert not g.is_configured()
        try:
            g.generate_json("hi"); assert False
        except GeminiUnavailable as e:
            assert "GEMINI_API_KEY" in str(e)
        os.environ["GEMINI_API_KEY"] = "YOUR_GOOGLE_AI_STUDIO_API_KEY"
        assert not g.is_configured()
    finally:
        os.environ.pop("GEMINI_API_KEY", None)
        if old: os.environ["GEMINI_API_KEY"] = old
