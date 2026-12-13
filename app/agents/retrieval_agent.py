"""Legal Retrieval Agent: multi-query hybrid retrieval, fused across queries, with jurisdiction filter."""
from __future__ import annotations

from app.legal_knowledge.query_expansion import expand
from app.rag.hybrid_search import reciprocal_rank_fusion
from app.rag.service import RetrievalService
from app.schemas.analysis import SituationFacts


def build_queries(description: str, qa: list[dict], facts: SituationFacts) -> list[str]:
    answers = " ".join(x["answer"] for x in qa if x.get("answer"))
    qs = [(description + " " + answers).strip()[:700]]
    focus = " ".join([facts.incident_nature, " ".join(facts.domain_tags), " ".join(facts.actions_taken[:3]),
                      " ".join(facts.documents_received[:3])]).strip()
    if focus:
        qs.append(focus)
    qs += expand(facts.domain_tags)
    seen, out = set(), []
    for q in qs:
        if q and q not in seen:
            seen.add(q); out.append(q)
    return out[:6]


def run(service: RetrievalService, description: str, qa: list[dict], facts: SituationFacts, jurisdiction: str, top_k: int = 6) -> dict:
    queries = build_queries(description, qa, facts)
    rankings, by_parent, dense_ok = [], {}, True
    for q in queries:
        pkg = service.search(q, top_k=top_k, jurisdiction=jurisdiction)
        dense_ok = dense_ok and pkg.dense_available
        rankings.append([i.parent_id for i in pkg.items])
        for it in pkg.items:
            by_parent.setdefault(it.parent_id, it)
    fused = reciprocal_rank_fusion(rankings, k=60)[:top_k]
    items = []
    for n, (pid, score) in enumerate(fused, start=1):
        d = by_parent[pid].to_dict()
        d["evidence_id"], d["rrf_score"] = f"E{n}", round(score, 5)
        items.append(d)
    return {"queries": queries, "items": items, "dense_available": dense_ok}
