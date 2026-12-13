from datetime import date

from app.verification.citation_verifier import verify_citation
from app.verification.claim_verifier import Claim, verify_claims
from app.verification.effective_date_validator import check_effective
from app.verification.quotation_validator import verify_quotation
from tests.helpers import corpus


def test_valid_article_accepted():
    *_, store = corpus()
    assert verify_citation(store, "article", "21a").ok


def test_invalid_article_rejected():
    *_, store = corpus()
    for bad in ("999", "21AA", "0", "14B"):
        r = verify_citation(store, "article", bad)
        assert not r.exists and not r.ok


def test_wrong_document_rejected():
    *_, store = corpus()
    assert not verify_citation(store, "article", "21", expected_doc_id="rte-act-2009").ok


def test_omitted_article_not_ok():
    *_, store = corpus()
    r = verify_citation(store, "article", "31")
    assert r.exists and not r.in_force and not r.ok


def test_quotation_exact_and_tampered():
    *_, store = corpus()
    text = store.provisions["constitution:art:14"]["text"]
    assert verify_quotation("The State shall not deny to any person equality before the law", text).verdict == "exact"
    assert not verify_quotation("The State shall deny to any person equality before the law", text).ok


def test_quotation_normalised():
    assert verify_quotation("equality  before the\nlaw or the equal protection", "equality before the law or the equal protection of the laws").ok


def test_claims_need_evidence():
    ev = {"E1": "No person shall be deprived of his life or personal liberty except according to procedure established by law."}
    r = verify_claims([Claim("a", []), Claim("b", ["E9"]), Claim("c", ["E1"], quote="deprived of his life or personal liberty"),
                       Claim("d", ["E1"], quote="invented words that are not there")], ev)
    assert [x.supported for x in r] == [False, False, True, False]


def test_effective_date_checks():
    assert check_effective(date(1949, 1, 1), "1950-01-26", "2026-05-01").status == "not_yet_in_force"
    assert check_effective(date(2020, 1, 1), "1950-01-26", "2026-05-01").status == "verified_in_range"
    assert check_effective(date(2030, 1, 1), "1950-01-26", "2026-05-01").status == "after_edition"
