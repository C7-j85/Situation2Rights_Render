"""RetrievalService: loads the ACTIVE version of each document and answers hybrid queries."""
from __future__ import annotations

import json
from pathlib import Path

from app.config import get_settings
from app.rag.bm25 import BM25Index
from app.rag.evidence_builder import KnowledgeStore, build_evidence, EvidencePackage
from app.rag.hybrid_search import hybrid_search
from app.versioning.document_manager import DocumentManager


def _slug(v: str) -> str:
    import re
    return re.sub(r"[^A-Za-z0-9_.-]+", "__", v)


def load_active_chunks() -> list[dict]:
    st = get_settings()
    out = []
    dm = DocumentManager()
    for doc_id in dm.state["documents"]:
        v = dm.active_version(doc_id)
        if not v:
            continue
        f = st.chunks_dir / f"{_slug(v['version_id'])}.jsonl"
        if f.exists():
            out += [json.loads(l) for l in f.read_text("utf-8").splitlines() if l.strip()]
    return out


class RetrievalService:
    def __init__(self, store: KnowledgeStore, bm25: BM25Index, use_dense: bool = True, doc_status: dict | None = None):
        self.store, self.bm25, self.use_dense = store, bm25, use_dense
        self.doc_status = doc_status or {}

    @classmethod
    def from_active(cls, use_dense: bool = True) -> "RetrievalService":
        s = get_settings()
        dm = DocumentManager()
        provs, chunks, ids, toks, status = [], [], [], [], {}
        for doc_id in dm.state["documents"]:
            v = dm.active_version(doc_id)
            if not v:
                continue
            sl = _slug(v["version_id"])
            sp, cp, bp = s.structured_dir / f"{sl}.json", s.chunks_dir / f"{sl}.jsonl", s.bm25_dir / f"{sl}.json"
            if not (sp.exists() and cp.exists() and bp.exists()):
                continue
            d = json.loads(sp.read_text("utf-8"))
            provs += d["provisions"]
            chunks += [json.loads(l) for l in cp.read_text("utf-8").splitlines() if l.strip()]
            b = json.loads(bp.read_text("utf-8")); ids += b["ids"]; toks += b["tokens"]
            status[doc_id] = {"version_id": v["version_id"], "title": v["title"], "sections": len(d["provisions"]),
                              "quality": d.get("parse_report", {}).get("quality", "ok"), "note": d.get("doc_note", ""),
                              "notes": d.get("parse_report", {}).get("notes", [])}
        if not chunks:
            raise FileNotFoundError("No active documents. Run: python -m app.rag.ingestion --ingest-all")
        return cls(KnowledgeStore(provs, chunks), BM25Index(ids, toks), use_dense, status)

    def _dense(self):
        if not self.use_dense:
            return None
        def run(q: str, k: int):
            from app.rag.embeddings import embed_query
            from app.rag.vector_store import dense_search
            return dense_search(embed_query(q), k)
        return run

    def search(self, query: str, top_k: int = 8, doc_types: list[str] | None = None, jurisdiction: str | None = None) -> EvidencePackage:
        allow = None
        if doc_types or jurisdiction:
            def allow(cid: str) -> bool:
                c = self.store.chunks[cid]
                return (not doc_types or c["doc_type"] in doc_types) and (not jurisdiction or c["jurisdiction"] in (jurisdiction, "India (Union)"))
        rep = hybrid_search(query, lambda q, k: self.bm25.search(q, k), self._dense(), top_k=top_k * 3,
                            rrf_k=get_settings().rrf_k, allow=allow)
        pkg = build_evidence(query, rep, self.store)
        pkg.items = pkg.items[:top_k]
        return pkg
