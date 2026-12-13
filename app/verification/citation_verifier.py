"""Does a cited Article / Schedule exist, in the expected document, in force?"""
from __future__ import annotations

from dataclasses import dataclass

from app.rag.evidence_builder import KnowledgeStore


@dataclass
class CitationCheck:
    exists: bool
    belongs_to_expected_document: bool
    in_force: bool
    provision_id: str
    detail: str

    @property
    def ok(self) -> bool:
        return self.exists and self.belongs_to_expected_document and self.in_force


def verify_citation(store: KnowledgeStore, kind: str, number: str, expected_doc_id: str = "constitution-of-india") -> CitationCheck:
    number = number.strip().upper() if kind in ("article", "section", "rule") else number.strip()
    prov = store.get_provision(kind, number, expected_doc_id)
    if prov is None:
        return CitationCheck(False, False, False, "", f"{kind} {number} does not exist in the indexed document")
    doc_ids = {c["doc_id"] for c in store.chunks.values() if c["parent_id"] == prov["id"]}
    belongs = expected_doc_id in doc_ids
    in_force = prov["status"] == "in_force"
    detail = "ok" if belongs and in_force else ("provision is omitted/repealed in this edition" if not in_force else "belongs to a different document")
    return CitationCheck(True, belongs, in_force, prov["id"], detail)
