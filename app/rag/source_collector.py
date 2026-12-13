"""Controlled collector: for every target, record exactly what happened (downloaded / pending / failed)."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from app.config import get_settings
from app.legal_knowledge.source_registry import TARGETS, SourceTarget
from app.rag.document_downloader import download
from app.rag.web_source_connector import discover
from app.versioning.document_manager import TYPE_DIRS


def _load(path: Path) -> dict:
    return json.loads(path.read_text("utf-8")) if path.exists() else {"sources": {}, "overrides": {}}


def set_direct_url(key: str, url: str) -> None:
    mp = get_settings().manifests_dir / "sources.json"
    m = _load(mp)
    m.setdefault("overrides", {})[key] = url
    mp.parent.mkdir(parents=True, exist_ok=True)
    mp.write_text(json.dumps(m, indent=2), encoding="utf-8")


def collect(targets: list[SourceTarget] | None = None, session=None, log=print) -> list[dict]:
    s = get_settings()
    mp = s.manifests_dir / "sources.json"
    manifest = _load(mp)
    results = []
    for t in targets or TARGETS:
        rec = {"key": t.key, "title": t.title, "doc_type": t.doc_type, "jurisdiction": t.jurisdiction,
               "category": t.category, "discovery_url": t.discovery_url, "notes": t.notes,
               "attempted_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
               "status": "pending", "reason": "", "source_url": "", "sha256": "", "path": ""}
        url = manifest.get("overrides", {}).get(t.key) or t.direct_url
        if not url:
            cands, err = discover(t.discovery_url, t.must_match, session)
            pdfs = [c for c in cands if c["is_pdf"]]
            if err:
                rec.update(status="failed", reason=f"discovery failed: {err}")
            elif len(pdfs) == 1:
                url = pdfs[0]["url"]
            elif len(pdfs) > 1:
                rec.update(status="pending", reason=f"{len(pdfs)} ambiguous candidate PDFs; manual choice needed",
                           candidates=pdfs[:10])
            else:
                rec.update(status="pending", reason="no matching PDF link found on the discovery page; "
                           "supply a verified URL with --set-url or download manually")
        if url:
            ext = ".pdf" if url.lower().split("?")[0].endswith(".pdf") else ".html"
            r = download(url, s.raw_dir / TYPE_DIRS[t.doc_type], f"{t.key}{ext}", session)
            rec["source_url"] = url
            if r.status == "downloaded":
                rec.update(status="downloaded", sha256=r.sha256, path=r.path, bytes=r.bytes,
                           authority=r.authority, downloaded_at=r.downloaded_at, content_type=r.content_type)
            else:
                rec.update(status="failed" if r.status == "failed" else "blocked", reason=r.reason)
        manifest["sources"][t.key] = rec
        results.append(rec)
        log(f"[{rec['status'].upper():10}] {t.key}: {rec['reason'] or rec['source_url']}")
    mp.parent.mkdir(parents=True, exist_ok=True)
    mp.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    return results
