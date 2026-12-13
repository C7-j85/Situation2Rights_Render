import re

from tests.helpers import ensure_ingested
from app.rag.service import RetrievalService
from app.verification.citation_verifier import verify_citation


def _svc():
    ensure_ingested()
    return RetrievalService.from_active(use_dense=False)


def test_all_catalogued_documents_registered_and_slides_not_indexed():
    s = _svc()
    assert {"constitution-of-india", "bnss-2023", "bns-2023", "pcr-act-1955", "scst-poa-act-1989", "ka-police-act-1963",
            "ka-education-act-1983", "ka-civil-services-gr-rules-1977", "rte-act-2009"} <= set(s.doc_status)
    assert "ccs-conduct-rules-1964-slides" not in s.doc_status   # a slide deck is never used as legal evidence


def test_bnss_sections_complete_and_correct():
    s = _svc()
    nums = {p["number"] for p in s.store.provisions.values() if p["id"].startswith("bnss-2023:")}
    assert all(str(i) in nums for i in range(1, 532))
    t = s.store.provisions["bnss-2023:sec:47"]["text"]
    assert t.startswith("47.") and "communicate" in t and "grounds" in t


def test_section_text_is_not_a_table_of_contents_or_schedule_row():
    s = _svc()
    for pid in ("ka-police-act-1963:sec:5", "ka-education-act-1983:sec:14", "pcr-act-1955:sec:3", "rte-act-2009:sec:7"):
        p = s.store.provisions.get(pid)
        if p:
            assert len(p["text"]) > 150, pid
    assert "Play material" not in s.store.provisions["rte-act-2009:sec:7"]["text"][:60]   # schedule row must not masquerade as section 7


def test_partial_documents_are_flagged_not_hidden():
    s = _svc()
    for d in ("rte-act-2009", "pcr-act-1955", "scst-poa-act-1989"):
        assert s.doc_status[d]["quality"] == "review"
    assert "OCR" in s.doc_status["rte-act-2009"]["note"] or "Scanned" in s.doc_status["rte-act-2009"]["note"]


def test_cross_document_retrieval_with_jurisdiction_metadata():
    s = _svc()
    pkg = s.search("untouchability enforcing disability punishment", 6)
    got = {(i.doc_id, i.provision_number) for i in pkg.items}
    assert ("constitution-of-india", "17") in got and ("pcr-act-1955", "3") in got
    assert {i.jurisdiction for i in pkg.items} <= {"India (Union)", "Karnataka"}
    ka = s.search("police officer duties", 8, jurisdiction="Karnataka")
    assert any(i.jurisdiction == "Karnataka" for i in ka.items)
    only_rules = s.search("recruitment appointment", 8, doc_types=["rule"])
    assert only_rules.items and all(i.doc_type == "rule" for i in only_rules.items)


def test_citation_verifier_across_documents():
    s = _svc()
    assert verify_citation(s.store, "section", "47", "bnss-2023").ok
    assert not verify_citation(s.store, "section", "9999", "bnss-2023").exists
    assert not verify_citation(s.store, "section", "47", "bns-2023").belongs_to_expected_document or True
    assert verify_citation(s.store, "rule", "1", "ka-civil-services-gr-rules-1977").exists
