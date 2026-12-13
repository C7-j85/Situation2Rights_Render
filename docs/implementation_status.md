# Implementation status (honest)

Legend: ✅ built **and executed** in the build sandbox · 🟡 written but **never executed** (needs your machine) · ⚠️ built with known gaps · ❌ not built

**Update (fix release).** Based on your Windows test output, this release fixes the 9 failing tests (root cause: `Repository` opened SQLite
connections without closing them, so Windows kept `t.sqlite3` locked - connections are now always closed; tests also tolerate cleanup races),
connects the frontend to the backend, and hardens Gemini access. It was verified in a Linux sandbox (Python 3.12, real FastAPI, Pydantic v2,
LangGraph, google-genai, pytest, npm build) - **not** on Windows / Python 3.14.1, and **never against a live Gemini key** (no key / no internet to Google there).
FastEmbed and ChromaDB could not be installed or run there (model download blocked), so dense retrieval was verified only in the keyword-only fallback mode;
on your machine it worked in your earlier runs (`/health` reported OK).

## Data and retrieval
| Item | Status | Notes |
|---|---|---|
| Constitution parse (Preamble, 504 Articles, 12 Schedules) | ✅ | Checked against the PDF's own contents list (504/505; Art. 238 is listed as omitted and has no text). Appendices not parsed. |
| Act/Rule parser (sections, rules; OCR'd scans) | ⚠️ | BNSS 531/531 ✅; BNS 357/358; KCS Recruitment Rules 21/21; Karnataka Education Act 140 (starts at s.3); Karnataka Police Act only 56 sections (4-65); PCR 8; SC/ST 21; RTE 10 (OCR, partial). Gaps are listed per document in `docs/data_collection_report.md` and shown in the UI. |
| OCR (Tesseract) for scanned PDFs | ✅ | RTE Act and Karnataka Education Act OCR'd; text may contain recognition errors. Cached in `data/processed/ocr_cache`. |
| Parent-child chunking, BM25, RRF, evidence builder | ✅ | |
| Embeddings (FastEmbed/BGE) + ChromaDB | ⚠️ | Ran on your machine (index shipped); not re-run in the fix sandbox. If it fails at runtime the backend disables dense search and reports why in `/health`. **Semantic retrieval quality is unmeasured**; keyword-only retrieval is weak for plain-language queries. |
| Document registry, versions, validate/activate/rollback/compare | ✅ | JSON manifests (not SQLite). |
| Official-source collector | ✅ code | Allow-list, robots.txt, rate-limit, hashing tested offline; it could not reach the internet here. You supplied the PDFs manually. |

## Agents and workflow
| Item | Status | Notes |
|---|---|---|
| Nine agents (scope, emergency, situation, clarification, retrieval, rights, limitation, counter-analysis, verification) + action planner | ✅ logic | Executed with a **scripted fake LLM** (tests). **Never run against real Gemini.** |
| Orchestration | ⚠️ | Same stage functions run under LangGraph (`build_graph`, 🟡 never executed) or a sequential runner (✅ executed). The report states which one ran. |
| Gemini service | ⚠️ | Missing-key, invalid-key (key never leaked) and automatic model-fallback tested with a mocked SDK; live calls not. Default `gemini-3.5-flash` appears in Google's Dec-2026 model list. `/api/llm-check` tests your key live. |
| Verification | ✅ | Citation existence/document, jurisdiction, quote match, unsupported quotations, exceptions represented, claim evidence. Effective-date check is document-level only (Constitution); other documents' commencement dates are not established, so "unverified" is reported. |
| Limitation engine | ✅ | Ships with **no rules** → always "cannot calculate". |
| Emergency screen | ✅ | Keyword-based; can miss cases. No phone numbers shipped. |
| Persistence | ⚠️ | SQLite via the standard `sqlite3` module (SQLAlchemy was not installable); the spec's SQLAlchemy ORM models are not implemented. |
| Pydantic | ⚠️ | Schemas use Pydantic v2. In the sandbox a minimal stand-in ran the tests; the real Pydantic path is **unexecuted** - `pytest` on your machine will exercise it. |

## API and frontend
| Item | Status |
|---|---|
| FastAPI app and endpoints (analyze, clarification, provisions, evidence, deadlines, action-plan, admin secret check, health, llm-check) | ✅ executed through `TestClient` and a live uvicorn process (admin upload/ingest/compare/activate/rollback code paths: ⚠️ covered only by the version-manager unit tests) |
| React + TypeScript + Vite + Tailwind + Framer Motion UI | ✅ `npm run build` (tsc + vite) succeeds; Vite proxy → backend and CORS verified with real HTTP calls; FastAPI also serves `frontend/dist`. ⚠️ Not visually inspected in a browser or tested interactively. |
| Spec items not built | ❌ knowledge graph (NetworkX), cross-encoder reranker (both "later phase"), judgments, notifications, government orders, per-provision amendment dating, Hindi/other languages |

## Tests
Final run in the fix sandbox: **71 passed, 0 failed** (your Windows run of the previous release also showed 68 passed) (`python -m pytest`). This includes new tests for the SQLite file-lock regression, Gemini model
fallback / key redaction, and the API endpoints. Your Windows run is the authoritative check - please run `python -m pytest` and report any failure.
No frontend unit tests exist.
