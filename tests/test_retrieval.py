import tempfile
from pathlib import Path

from app.rag.bm25 import BM25Index
from app.rag.evidence_builder import build_evidence
from app.rag.hybrid_search import hybrid_search, reciprocal_rank_fusion
from tests.helpers import corpus


def _index():
    *_, chunks, store = corpus()
    return BM25Index.build([c.chunk_id for c in chunks], [c.embed_text for c in chunks]), store


def test_bm25_finds_exact_legal_terms():
    idx, store = _index()
    top = [store.chunks[i]["parent_id"] for i, _ in idx.search("equality of opportunity public employment", 5)]
    assert "constitution:art:16" in top
    top = [store.chunks[i]["parent_id"] for i, _ in idx.search("protection against arrest and detention", 3)]
    assert "constitution:art:22" in top


def test_bm25_persistence_roundtrip():
    idx, _ = _index()
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        idx.save(Path(d) / "i.json")
        assert BM25Index.load(Path(d) / "i.json").search("untouchability", 3) == idx.search("untouchability", 3)


def test_rrf_math_and_ordering():
    r = dict(reciprocal_rank_fusion([["a", "b", "c"], ["b", "a", "d"]], k=60))
    assert abs(r["a"] - (1/61 + 1/62)) < 1e-12 and abs(r["b"] - (1/62 + 1/61)) < 1e-12
    assert r["a"] > r["c"] and r["b"] > r["d"]
    assert reciprocal_rank_fusion([["x", "y"], ["y", "z"]])[0][0] == "y"


def test_hybrid_reports_dense_unavailable_honestly():
    idx, _ = _index()
    rep = hybrid_search("untouchability abolished", lambda q, k: idx.search(q, k), None)
    assert rep.dense_available is False and rep.notes and rep.results


def test_hybrid_fuses_two_rankers():
    rep = hybrid_search("q", lambda q, k: [("a", 3), ("b", 2)], lambda q, k: [("b", .9), ("c", .8)])
    assert rep.dense_available and rep.results[0].chunk_id == "b"


def test_dense_failure_falls_back_with_error_recorded():
    def boom(q, k): raise RuntimeError("no model")
    rep = hybrid_search("q", lambda q, k: [("a", 1)], boom)
    assert not rep.dense_available and "RuntimeError" in rep.dense_error and rep.results[0].chunk_id == "a"


def test_evidence_has_source_metadata_and_verbatim_parent():
    idx, store = _index()
    rep = hybrid_search("untouchability is abolished", lambda q, k: idx.search(q, k), None, top_k=5)
    pkg = build_evidence("untouchability", rep, store)
    it = next(i for i in pkg.items if i.provision_number == "17")
    assert it.parent_text == store.provisions["constitution:art:17"]["text"]
    assert it.page_start and it.version_id and it.source_url and it.jurisdiction == "India (Union)"
