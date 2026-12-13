"""BAAI/bge-small-en-v1.5 embeddings through FastEmbed (384-dim).
"""
from __future__ import annotations

from functools import lru_cache

from app.config import get_settings

BGE_QUERY_PREFIX = "Represent this sentence for searching relevant passages: "


@lru_cache(maxsize=1)
def _model():
    from fastembed import TextEmbedding

    return TextEmbedding(model_name=get_settings().embedding_model)


def embed_documents(texts: list[str]) -> list[list[float]]:
    return [list(map(float, v)) for v in _model().embed(texts)]


@lru_cache(maxsize=512)
def _embed_query_cached(query: str) -> tuple:
    return tuple(map(float, next(iter(_model().embed([BGE_QUERY_PREFIX + query])))))


def embed_query(query: str) -> list[float]:
    return list(_embed_query_cached(query))
