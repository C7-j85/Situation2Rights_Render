from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from app.rag.chunker import chunk_all
from app.rag.evidence_builder import KnowledgeStore
from app.rag.extraction import extract_pdf
from app.rag.legal_parser import parse_constitution
from app.rag.metadata import DocumentMeta

PDF = Path(__file__).resolve().parents[1] / "data/raw/constitution/constitution-of-india__2026-05-01__4c8e9368.pdf"
META = DocumentMeta("constitution-of-india", "constitution-of-india@test", "Constitution of India", "constitution",
                    "India (Union)", "Legislative Department", "https://www.legislative.gov.in/documents", "x",
                    edition_as_on="2026-05-01", commencement_date="1950-01-26")


@lru_cache(maxsize=1)
def corpus():
    pages, backend = extract_pdf(PDF, "auto")
    provs, report = parse_constitution(pages)
    chunks = chunk_all(provs, META)
    store = KnowledgeStore([p.to_dict() for p in provs], [c.to_dict() for c in chunks])
    return pages, provs, report, chunks, store


def ensure_ingested():
    """Run ingestion once if the processed index is missing (fresh checkout)."""
    from app.versioning.document_manager import DocumentManager
    from app.rag.ingestion import ingest_all
    dm = DocumentManager()
    if not dm.active_version("constitution-of-india") or not dm.active_version("bnss-2023"):
        ingest_all("auto", False, log=lambda *_: None)


class FakeLLM:
    """Deterministic stand-in for Gemini used only in tests. `script` maps a marker found in the prompt to a JSON string/callable."""
    def __init__(self, script=None, configured=True):
        self.script, self.configured, self.calls = script or {}, configured, []

    def is_configured(self): return self.configured

    def generate_json(self, prompt, schema=None, system=None):
        self.calls.append(prompt)
        for marker, resp in self.script.items():
            if marker in prompt:
                return resp(prompt) if callable(resp) else resp
        raise RuntimeError("no scripted response")
