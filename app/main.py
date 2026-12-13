"""Situation2Rights API. Run: python -m uvicorn app.main:app --port 8000

If frontend/dist exists (npm run build) the same server also serves the web UI at http://127.0.0.1:8000/ ,
so the whole application works from a single process and a single URL."""
from __future__ import annotations

import hmac
import json
import os
import re
import threading
import time
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, File, Form, Header, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from app.agents.orchestrator import Orchestrator
from app.config import get_settings
from app.constants import DISCLAIMER
from app.database.repositories import Repository
from app.emergency.urgency_classifier import classify
from app.legal_knowledge.document_catalog import CATALOG, DocSpec
from app.rag.service import RetrievalService
from app.services.gemini_service import GeminiService
from app.versioning.document_manager import TYPE_DIRS, DocumentManager, VersionError
from app.versioning.version_comparator import compare_provisions

@asynccontextmanager
async def lifespan(_app):
    try:       # load indexes at startup so the first request is fast; never block startup on failure
        svc()
    except Exception:
        pass
    yield


app = FastAPI(title="Situation2Rights API", version="1.0.0", description=DISCLAIMER, lifespan=lifespan)
# CORS: any localhost / 127.0.0.1 port (Vite dev 5173, Vite preview 4173, or the backend itself).
app.add_middleware(CORSMiddleware, allow_origin_regex=r"^https?://(localhost|127\.0\.0\.1)(:\d+)?$",
                   allow_methods=["*"], allow_headers=["*"])

_state: dict = {"svc": None, "orch": None, "dense_error": None, "dense_checked": False}
_repo: Repository | None = None
_ingest = {"running": False, "started": None, "finished": None, "last": None, "error": None}
_lock = threading.Lock()


def repo() -> Repository:
    global _repo
    if _repo is None:
        _repo = Repository()
    return _repo


def _warm_dense(service: RetrievalService) -> None:
    """Load the embedding model + vector index once in the background. If it cannot work (model download blocked,
    Chroma problem...) switch dense retrieval off for this run and remember why, instead of failing every request."""
    if os.getenv("S2R_DENSE", "auto").lower() == "off":      # low-memory hosting (e.g. Render free): keyword (BM25) search only
        service.use_dense = False
        _state["dense_error"] = "disabled by S2R_DENSE=off (keyword search only)"
        _state["dense_checked"] = True
        return
    try:
        from app.rag.embeddings import embed_query
        from app.rag.vector_store import dense_search
        dense_search(embed_query("warm up"), 1)
        _state["dense_error"] = None
    except Exception as exc:
        service.use_dense = False
        _state["dense_error"] = f"{type(exc).__name__}: {str(exc)[:200]}"
    finally:
        _state["dense_checked"] = True


def svc() -> RetrievalService:
    if _state["svc"] is None:
        with _lock:
            if _state["svc"] is None:
                try:
                    service = RetrievalService.from_active()
                except FileNotFoundError as exc:
                    raise HTTPException(503, str(exc))
                _state["svc"], _state["dense_checked"] = service, False
                threading.Thread(target=_warm_dense, args=(service,), daemon=True).start()
    return _state["svc"]





def orch() -> Orchestrator:
    if _state["orch"] is None:
        _state["orch"] = Orchestrator(GeminiService(), svc(), repo())
    return _state["orch"]


def reload_index() -> None:
    _state["svc"] = _state["orch"] = None


def admin(x_admin_secret: str = Header(default="")):
    expected = os.getenv("ADMIN_SECRET", "")
    if not expected or expected == "change-me" or not hmac.compare_digest(x_admin_secret, expected):
        raise HTTPException(401, "Admin secret missing or incorrect (set ADMIN_SECRET in .env to something other than 'change-me').")


# ------------------------------------------------------------------ models
class AnalyzeIn(BaseModel):
    description: str = Field(min_length=15, max_length=6000)
    jurisdiction: str = "Karnataka"
    incident_date: str = Field(default="", pattern=r"^(\d{4}-\d{2}-\d{2})?$")


class ClarifyIn(BaseModel):
    session_id: str
    key: str = ""
    answer: str = Field(default="", max_length=500)
    skip: bool = False


def _view(state: dict) -> dict:
    pq = state.get("pending_question")
    return {"session_id": state["id"], "status": state["status"], "stop_reason": state.get("stop_reason", ""),
            "urgency": state.get("urgency", {}), "question": ({k: v for k, v in pq.items() if not k.startswith("_")} if pq else None),
            "notes": state.get("notes", []), "timings": state.get("timings", {}), "report": state.get("report") or None, "disclaimer": DISCLAIMER}


def _session(sid: str) -> dict:
    s = repo().get_session(sid)
    if s is None:
        raise HTTPException(404, "Unknown analysis id")
    return s


# ------------------------------------------------------------------ public
@app.get("/health")
def health():
    ready = _state["svc"] is not None
    return {"status": "ok", "gemini_configured": GeminiService().is_configured(), "index_loaded": ready,
            "documents": len(_state["svc"].doc_status) if ready else 0,
            "dense_retrieval": bool(ready and _state["svc"].use_dense), "dense_error": _state["dense_error"],
            "disclaimer": DISCLAIMER}


@app.get("/api/llm-check")
def llm_check():
    """Makes one tiny live Gemini call so you can see whether the key and model really work."""
    return GeminiService().probe()


@app.get("/api/versions")
def versions():
    dm = DocumentManager()
    return {"documents": {k: {"title": v["title"], "active": v["active"], "versions": [{"version_id": x["version_id"], "status": x["status"]} for x in v["versions"]]}
                          for k, v in dm.state["documents"].items()}}


@app.get("/api/coverage")
def coverage():
    s = svc()
    return {"documents": s.doc_status, "dense_retrieval_configured": s.use_dense,
            "statement": "Coverage is limited to the documents listed. It is NOT complete coverage of Indian or Karnataka law."}


@app.post("/api/analyze")
def analyze(body: AnalyzeIn):
    return _view(orch().start(body.description, body.jurisdiction, body.incident_date))


@app.post("/api/clarification")
def clarification(body: ClarifyIn):
    try:
        st = orch().skip_clarification(body.session_id) if body.skip else orch().answer(body.session_id, body.key, body.answer)
    except KeyError:
        raise HTTPException(404, "Unknown analysis id")
    except ValueError as exc:
        raise HTTPException(409, str(exc))
    return _view(st)


@app.get("/api/session/{sid}")
def session(sid: str):
    return _view(_session(sid))


@app.get("/api/legal-provisions")
def legal_provisions(q: str = Query(..., min_length=2), top_k: int = Query(8, ge=1, le=25), doc_type: str | None = None,
                     jurisdiction: str | None = None):
    pkg = svc().search(q, top_k, [doc_type] if doc_type else None, jurisdiction)
    return {**pkg.to_dict(), "disclaimer": DISCLAIMER}


@app.get("/api/legal-provisions/browse")
def browse(doc_id: str, q: str = "", limit: int = Query(60, ge=1, le=300)):
    ps = [p for p in svc().store.provisions.values() if p["id"].startswith(("constitution:" if doc_id == "constitution-of-india" else doc_id + ":"))]
    ql = q.lower().strip()
    if ql:
        ps = [p for p in ps if ql in p["heading"].lower() or ql == p["number"].lower() or ql in p["text"].lower()]
    return {"total": len(ps), "items": [{"id": p["id"], "kind": p["kind"], "number": p["number"], "heading": p["heading"], "status": p["status"],
                                        "pages": [p["page_start"], p["page_end"]]} for p in ps[:limit]]}


@app.get("/api/legal-provisions/item")
def provision(id: str):
    p = svc().store.provisions.get(id)
    if not p:
        raise HTTPException(404, "Provision not found in the indexed documents")
    c = next((c for c in svc().store.chunks.values() if c["parent_id"] == id), {})
    return {**p, "source_title": c.get("source_title"), "source_url": c.get("source_url"), "version_id": c.get("version_id"),
            "jurisdiction": c.get("jurisdiction"), "doc_type": c.get("doc_type")}


@app.get("/api/evidence/{sid}")
def evidence(sid: str):
    s = _session(sid)
    return {"evidence": s.get("evidence", []), "verification": s.get("verification", {}), "queries": s.get("queries", [])}


@app.get("/api/deadlines/{sid}")
def deadlines(sid: str):
    return {"deadlines": _session(sid).get("limitation", [])}


@app.get("/api/action-plan/{sid}")
def action_plan(sid: str):
    return {"action_plan": _session(sid).get("action_plan", {}), "urgency": _session(sid).get("urgency", {}), "disclaimer": DISCLAIMER}


@app.post("/api/urgency")
def urgency(body: dict):
    return classify(str(body.get("text", ""))).to_dict()


@app.get("/api/session/{sid}/logs")
def session_logs(sid: str):
    _session(sid)
    return {"logs": repo().agent_logs(sid)}


# ------------------------------------------------------------------ admin
def _structured(version_id: str) -> list[dict]:
    from app.rag.ingestion import slug
    f = get_settings().structured_dir / f"{slug(version_id)}.json"
    if not f.exists():
        raise HTTPException(404, f"No parsed data for {version_id}")
    return json.loads(f.read_text("utf-8"))["provisions"]


@app.get("/admin/documents", dependencies=[Depends(admin)])
def admin_documents():
    dm = DocumentManager()
    catalog = {d.doc_id: {"index": d.index, "note": d.note} for d in CATALOG}
    docs = []
    for doc_id, d in dm.state["documents"].items():
        docs.append({"doc_id": doc_id, "title": d["title"], "doc_type": d["doc_type"], "active": d["active"], **catalog.get(doc_id, {}),
                     "versions": [{k: v[k] for k in ("version_id", "status", "sha256", "registered_at", "edition_as_on", "file_origin", "path")}
                                  | {"validation_passed": (v.get("validation") or {}).get("passed"),
                                     "problems": (v.get("validation") or {}).get("problems", [])[:5],
                                     "notes": ((v.get("validation") or {}).get("parse_report") or {}).get("notes", [])} for v in d["versions"]]})
    return {"documents": docs}


@app.post("/admin/upload", dependencies=[Depends(admin)])
async def admin_upload(file: UploadFile = File(...), doc_id: str = Form(...), title: str = Form(...), doc_type: str = Form("central_act"),
                       jurisdiction: str = Form("India (Union)"), unit: str = Form("section")):
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{2,60}", doc_id):
        raise HTTPException(400, "doc_id must be lowercase letters, digits and hyphens")
    if doc_type not in TYPE_DIRS or doc_type == "constitution":
        raise HTTPException(400, "doc_type must be central_act, karnataka_act, rule, notification or judgment (Constitution updates use the CLI)")
    if not (file.filename or "").lower().endswith(".pdf"):
        raise HTTPException(400, "Only PDF files are accepted")
    data = await file.read()
    if not data.startswith(b"%PDF") or len(data) > 200 * 1024 * 1024:
        raise HTTPException(400, "File is not a valid PDF or is too large")
    ts = time.strftime("%Y%m%d%H%M%S")
    rel = f"{TYPE_DIRS[doc_type]}/{doc_id}__upload_{ts}.pdf"
    path = get_settings().raw_dir / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    spec = DocSpec(doc_id, rel, title, title, doc_type, jurisdiction, unit if unit in ("section", "rule") else "section",
                   "Uploaded by administrator", "", True, "Administrator upload")
    from app.rag.ingestion import ingest_act
    out = ingest_act(spec, get_settings().extraction_backend, log=lambda m: repo().log_ingestion(doc_id, "info", m), label=f"upload-{ts}", auto_activate=False)
    repo().log_ingestion(doc_id, "info", f"uploaded {file.filename}: {out.get('status')}")
    return out


@app.post("/admin/ingest", dependencies=[Depends(admin)])
def admin_ingest(body: dict | None = None):
    body = body or {}
    with _lock:
        if _ingest["running"]:
            raise HTTPException(409, "An ingestion run is already in progress")
        _ingest.update(running=True, started=time.time(), finished=None, error=None, last=None)
    backend = get_settings().extraction_backend

    def work():
        from app.rag.ingestion import ingest_act, ingest_all, rebuild_vectors
        try:
            log = lambda m: repo().log_ingestion(body.get("doc_id", "all"), "info", str(m))
            if body.get("doc_id"):
                spec = next((d for d in CATALOG if d.doc_id == body["doc_id"]), None)
                if not spec:
                    raise ValueError("doc_id is not in the catalogue (uploaded documents are ingested at upload time)")
                res = [ingest_act(spec, backend, log)]
                if body.get("vectors", True):
                    log("vector index: " + rebuild_vectors(log))
            else:
                res = ingest_all(backend, bool(body.get("vectors", True)), log)
            _ingest["last"] = [{k: r.get(k) for k in ("doc_id", "status", "sections", "chunks", "quality")} for r in res]
            reload_index()
        except Exception as exc:
            _ingest["error"] = f"{type(exc).__name__}: {exc}"
            repo().log_ingestion("all", "error", _ingest["error"])
        finally:
            _ingest.update(running=False, finished=time.time())

    threading.Thread(target=work, daemon=True).start()
    return {"started": True}


@app.get("/admin/ingestion-status", dependencies=[Depends(admin)])
def admin_ingestion_status():
    return {**_ingest, "logs": repo().ingestion_logs(60)}


@app.get("/admin/compare", dependencies=[Depends(admin)])
def admin_compare(old: str, new: str):
    return compare_provisions(_structured(old), _structured(new)) | {"old": old, "new": new}


@app.post("/admin/activate", dependencies=[Depends(admin)])
def admin_activate(body: dict):
    try:
        DocumentManager().activate(body["version_id"])
    except (VersionError, KeyError) as exc:
        raise HTTPException(409, str(exc))
    reload_index()
    repo().log_ingestion(body["version_id"], "info", "version activated")
    return {"activated": body["version_id"]}


@app.post("/admin/rollback", dependencies=[Depends(admin)])
def admin_rollback(body: dict):
    try:
        v = DocumentManager().rollback(body["doc_id"])
    except (VersionError, KeyError) as exc:
        raise HTTPException(409, str(exc))
    reload_index()
    repo().log_ingestion(body["doc_id"], "info", f"rolled back to {v}")
    return {"active": v}


# ------------------------------------------------------------------ built web UI (optional)
_DIST = get_settings().root / "frontend" / "dist"
if (_DIST / "index.html").exists():
    from fastapi.responses import FileResponse
    from fastapi.staticfiles import StaticFiles

    if (_DIST / "assets").exists():
        app.mount("/assets", StaticFiles(directory=_DIST / "assets"), name="assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    def spa(full_path: str):
        if full_path.startswith(("api/", "admin/", "docs", "openapi")):
            raise HTTPException(404, "Not found")
        f = (_DIST / full_path).resolve()
        if full_path and f.is_file() and _DIST.resolve() in f.parents:
            return FileResponse(f)
        return FileResponse(_DIST / "index.html")
