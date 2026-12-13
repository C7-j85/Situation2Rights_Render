"""Turns retrieval hits into an evidence package: child hit + complete parent + source metadata.

The verbatim legal text is always read from the indexed store (parent_text), never generated.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, asdict, field
from pathlib import Path

from app.rag.hybrid_search import HybridReport


@dataclass
class EvidenceItem:
    evidence_id: str
    chunk_id: str
    parent_id: str
    provision_kind: str
    provision_number: str
    citation: str                 # e.g. "Constitution of India, Article 21A"
    heading: str
    part: str
    clauses: list[str]
    matched_text: str             # the matching child chunk (verbatim)
    parent_text: str              # complete provision (verbatim)
    page_start: int
    page_end: int
    status: str
    doc_id: str
    version_id: str
    doc_type: str
    jurisdiction: str
    source_title: str
    source_url: str
    rrf_score: float
    dense_rank: int | None
    bm25_rank: int | None

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class EvidencePackage:
    query: str
    items: list[EvidenceItem]
    dense_available: bool
    notes: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {"query": self.query, "dense_available": self.dense_available, "notes": self.notes,
                "items": [i.to_dict() for i in self.items]}


class KnowledgeStore:
    """In-memory view over processed chunks + structured provisions for one or more documents."""

    def __init__(self, provisions: list[dict], chunks: list[dict]):
        self.provisions = {p["id"]: p for p in provisions}
        self.chunks = {c["chunk_id"]: c for c in chunks}

    @classmethod
    def load(cls, structured_path: Path, chunks_path: Path) -> "KnowledgeStore":
        provs = json.loads(Path(structured_path).read_text(encoding="utf-8"))["provisions"]
        chunks = [json.loads(l) for l in Path(chunks_path).read_text(encoding="utf-8").splitlines() if l.strip()]
        return cls(provs, chunks)

    def get_provision(self, kind: str, number: str, doc_id: str = "constitution-of-india") -> dict | None:
        """Look up a provision by (document, kind, number). Constitution ids keep their legacy form."""
        if doc_id == "constitution-of-india":
            prefix = {"article": "art", "schedule": "sch", "preamble": "preamble"}.get(kind, kind)
            key = "constitution:preamble" if kind == "preamble" else f"constitution:{prefix}:{number.lower() if kind == 'schedule' else number}"
        else:
            key = f"{doc_id}:{'rule' if kind == 'rule' else 'sec'}:{number}"
        return self.provisions.get(key)


def citation_label(c: dict) -> str:
    kind, num = c["provision_kind"], c["provision_number"]
    base = {"article": f"Article {num}", "preamble": "Preamble", "schedule": f"{num} Schedule",
            "section": f"Section {num}", "rule": f"Rule {num}"}.get(kind, num)
    return f"{c['source_title']}, {base}"


def build_evidence(query: str, report: HybridReport, store: KnowledgeStore, per_parent: bool = True) -> EvidencePackage:
    items: list[EvidenceItem] = []
    seen_parents: set[str] = set()
    for n, r in enumerate(report.results, start=1):
        c = store.chunks.get(r.chunk_id)
        if not c:
            continue
        if per_parent and c["parent_id"] in seen_parents:
            continue
        seen_parents.add(c["parent_id"])
        p = store.provisions.get(c["parent_id"], {})
        items.append(EvidenceItem(
            evidence_id=f"E{len(items) + 1}", chunk_id=c["chunk_id"], parent_id=c["parent_id"],
            provision_kind=c["provision_kind"], provision_number=c["provision_number"],
            citation=citation_label(c), heading=c["heading"],
            part=(f"Part {c['part_no']} - {c['part_title']}" if c["part_no"] else ""),
            clauses=c["clauses"], matched_text=c["text"], parent_text=p.get("text", ""),
            page_start=p.get("page_start", c["page_start"]), page_end=p.get("page_end", c["page_end"]),
            status=c["status"], doc_id=c["doc_id"], version_id=c["version_id"], doc_type=c["doc_type"],
            jurisdiction=c["jurisdiction"], source_title=c["source_title"], source_url=c["source_url"],
            rrf_score=r.rrf_score, dense_rank=r.dense_rank, bm25_rank=r.bm25_rank,
        ))
    return EvidencePackage(query, items, report.dense_available, list(report.notes))
