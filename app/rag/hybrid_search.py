"""Hybrid retrieval: dense (optional) + BM25, fused with Reciprocal Rank Fusion."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, Sequence


def reciprocal_rank_fusion(rankings: Sequence[Sequence[str]], k: int = 60) -> list[tuple[str, float]]:
    """RRF: score(d) = sum over rankings of 1 / (k + rank(d)), rank starting at 1."""
    scores: dict[str, float] = {}
    for ranking in rankings:
        seen: set[str] = set()
        for rank, doc_id in enumerate(ranking, start=1):
            if doc_id in seen:
                continue
            seen.add(doc_id)
            scores[doc_id] = scores.get(doc_id, 0.0) + 1.0 / (k + rank)
    return sorted(scores.items(), key=lambda kv: (-kv[1], kv[0]))


@dataclass
class HybridResult:
    chunk_id: str
    rrf_score: float
    dense_rank: int | None
    bm25_rank: int | None


@dataclass
class HybridReport:
    results: list[HybridResult]
    dense_available: bool
    dense_error: str = ""
    notes: list[str] = field(default_factory=list)


def hybrid_search(
    query: str,
    bm25_search: Callable[[str, int], list[tuple[str, float]]],
    dense_search: Callable[[str, int], list[tuple[str, float]]] | None,
    top_k: int = 10,
    candidates: int = 30,
    rrf_k: int = 60,
    allow: Callable[[str], bool] | None = None,
) -> HybridReport:
    """Run both retrievers, fuse with RRF. If dense retrieval is unavailable the report says so
    explicitly instead of silently pretending a hybrid search happened."""
    bm = [cid for cid, _ in bm25_search(query, candidates)]
    dense_ids: list[str] = []
    dense_ok, err = dense_search is not None, ""
    if dense_search is not None:
        try:
            dense_ids = [cid for cid, _ in dense_search(query, candidates)]
        except Exception as exc:  # embedding model / chroma unavailable
            dense_ok, err = False, f"{type(exc).__name__}: {exc}"
    elif dense_search is None:
        err = "dense retriever not configured"
    if allow:
        bm = [c for c in bm if allow(c)]
        dense_ids = [c for c in dense_ids if allow(c)]
    fused = reciprocal_rank_fusion([r for r in (dense_ids, bm) if r], rrf_k)[:top_k]
    d_rank = {c: i for i, c in enumerate(dense_ids, 1)}
    b_rank = {c: i for i, c in enumerate(bm, 1)}
    res = [HybridResult(c, s, d_rank.get(c), b_rank.get(c)) for c, s in fused]
    notes = [] if dense_ok else ["Dense retrieval unavailable - results are BM25-only."]
    return HybridReport(res, dense_ok, err, notes)
