#!/usr/bin/env bash
# Render build script: Python deps, React UI, legal search indexes.
# S2R_DENSE=off (set this on small/free instances) skips the embedding model + ChromaDB and builds the keyword (BM25) index only.
set -euo pipefail
python -m pip install --upgrade pip
pip install -r requirements.txt
( cd frontend && npm ci --no-audit --no-fund && npm run build )
if [ "${S2R_DENSE:-auto}" = "off" ]; then
  python -m app.rag.ingestion --ingest-all --no-vectors
else
  python -m app.rag.ingestion --ingest-all
fi
