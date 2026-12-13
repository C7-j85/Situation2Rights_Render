"""Central configuration. Secrets are read from the environment only (never hard-coded)."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

try:  # python-dotenv is optional at import time so deterministic tools still run without it
    from dotenv import load_dotenv

    load_dotenv(Path(__file__).resolve().parents[1] / ".env")
except Exception:  # pragma: no cover
    pass

ROOT = Path(__file__).resolve().parents[1]


def _p(env: str, default: Path) -> Path:
    return Path(os.getenv(env, str(default)))


@dataclass(frozen=True)
class Settings:
    root: Path = ROOT
    data_dir: Path = field(default_factory=lambda: _p("S2R_DATA_DIR", ROOT / "data"))

    # --- Gemini (key is read lazily by the service; never logged) ---
    gemini_model: str = os.getenv("GEMINI_MODEL", "gemini-3.5-flash")

    # --- Retrieval ---
    embedding_model: str = "BAAI/bge-small-en-v1.5"
    embedding_dim: int = 384
    child_chunk_min_tokens: int = 250
    child_chunk_max_tokens: int = 450
    rrf_k: int = 60

    # --- Extraction ---
    extraction_backend: str = os.getenv("S2R_EXTRACTION_BACKEND", "auto")  # auto|pymupdf|pypdfium2

    # --- Admin ---
    admin_secret_env: str = "ADMIN_SECRET"

    @property
    def raw_dir(self) -> Path: return self.data_dir / "raw"
    @property
    def extracted_dir(self) -> Path: return self.data_dir / "processed" / "extracted"
    @property
    def structured_dir(self) -> Path: return self.data_dir / "processed" / "structured"
    @property
    def chunks_dir(self) -> Path: return self.data_dir / "processed" / "chunks"
    @property
    def bm25_dir(self) -> Path: return self.data_dir / "indexes" / "bm25"
    @property
    def chroma_dir(self) -> Path: return self.data_dir / "indexes" / "chroma"
    @property
    def manifests_dir(self) -> Path: return self.data_dir / "manifests"
    @property
    def rules_dir(self) -> Path: return self.data_dir / "legal_rules"


def get_settings() -> Settings:
    return Settings()
