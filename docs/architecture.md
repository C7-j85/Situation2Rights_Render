# Architecture (as built)

```
PDF -> extraction (pypdfium2 | PyMuPDF; OCR cache) -> parser (Constitution: contents-validated; Acts/Rules: sequential section chain)
    -> chunker (parent = provision, child = clause pack, verbatim slices) -> BM25 (+ FastEmbed/Chroma) -> hybrid RRF
    -> evidence builder (child hit + full verbatim parent + source/version metadata)

Citizen text -> [scope] -> [emergency] -> [situation] -> [clarification loop, max 5, one question at a time]
   -> [retrieval: multi-query + RRF across queries] -> [rights applicability] -> [limitation/remedy (deterministic)]
   -> [counter-analysis] -> [independent verification (+1 bounded regeneration, else withhold)] -> [action plan] -> report
```
* Stage functions live in `app/workflows/analysis_graph.py` and are wired into LangGraph, with a sequential fallback.
* The LLM only classifies/explains; **legal wording is always copied from the indexed store** and every quotation the LLM offers must be a verbatim substring or it is discarded.
* Anything failing verification is withheld from the report (count shown).
* Versioning: `data/manifests/versions.json` (registered -> validated -> active, rollback). Raw files are never overwritten.
* Persistence: SQLite (`data/situation2rights.sqlite3`): sessions, agent logs, ingestion logs. No API key is stored.
* Parser quirks handled for the Constitution are listed in the module docstrings of `legal_parser.py`; Act-parser limits in `act_parser.py`.
