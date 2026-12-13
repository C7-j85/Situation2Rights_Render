"""ChromaDB persistent vector store (cosine)."""
from __future__ import annotations

from app.config import get_settings
from app.rag.chunker import Chunk

COLLECTION = "legal_chunks"


import threading

_lock = threading.Lock()
_cache: dict = {"client": None, "col": None}


def _client():
    """One shared PersistentClient. Creating a new client per query (the old behaviour) re-opened the SQLite store and
    reloaded the HNSW index every time, which made each analysis (up to 6 queries) very slow."""
    import chromadb

    with _lock:
        if _cache["client"] is None:
            path = get_settings().chroma_dir
            path.mkdir(parents=True, exist_ok=True)
            _cache["client"] = chromadb.PersistentClient(path=str(path))
        return _cache["client"]


def _collection():
    with _lock:
        col = _cache["col"]
    if col is None:
        col = _client().get_collection(COLLECTION)
        with _lock:
            _cache["col"] = col
    return col


def _meta(c: Chunk) -> dict:
    return {"parent_id": c.parent_id, "doc_id": c.doc_id, "version_id": c.version_id, "doc_type": c.doc_type,
            "jurisdiction": c.jurisdiction, "provision_number": c.provision_number, "heading": c.heading,
            "page_start": c.page_start, "page_end": c.page_end, "status": c.status}


def rebuild(chunks: list[Chunk], vectors: list[list[float]]) -> int:
    client = _client()
    _cache["col"] = None
    try:
        client.delete_collection(COLLECTION)
    except Exception:
        pass
    col = client.create_collection(COLLECTION, metadata={"hnsw:space": "cosine"})
    B = 256
    for i in range(0, len(chunks), B):
        part = chunks[i:i + B]
        col.add(ids=[c.chunk_id for c in part], embeddings=vectors[i:i + B],
                documents=[c.text for c in part], metadatas=[_meta(c) for c in part])
    return col.count()


def dense_search(query_vec: list[float], k: int = 20, where: dict | None = None) -> list[tuple[str, float]]:
    col = _collection()
    r = col.query(query_embeddings=[query_vec], n_results=k, where=where)
    return [(i, 1.0 - d) for i, d in zip(r["ids"][0], r["distances"][0])]
