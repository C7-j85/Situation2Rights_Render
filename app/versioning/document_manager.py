"""Document registry + version lifecycle (registered -> validated -> active, with rollback).

Historical files are never overwritten: every version is stored under a hash-qualified file name
and recorded in ``data/manifests/versions.json``.
"""
from __future__ import annotations

import hashlib
import json
import shutil
from datetime import datetime, timezone
from pathlib import Path

from app.config import get_settings

TYPE_DIRS = {"constitution": "constitution", "central_act": "central_acts", "karnataka_act": "karnataka_acts",
             "rule": "rules", "notification": "notifications", "judgment": "judgments"}
ALLOWED_TRANSITIONS = {"registered": {"validated", "rejected"}, "validated": {"active", "rejected"},
                       "active": {"superseded", "rolled_back"}, "superseded": {"active"},
                       "rolled_back": {"active"}, "rejected": set()}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class VersionError(Exception):
    pass


class DocumentManager:
    def __init__(self, data_dir: Path | None = None):
        self.data_dir = Path(data_dir) if data_dir else get_settings().data_dir
        self.path = self.data_dir / "manifests" / "versions.json"
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.state = json.loads(self.path.read_text("utf-8")) if self.path.exists() else {"documents": {}}

    def _save(self) -> None:
        self.path.write_text(json.dumps(self.state, indent=2, ensure_ascii=False), encoding="utf-8")

    # ------------------------------------------------------------------ registration
    def register_version(self, doc_id: str, doc_type: str, src_file: Path, *, title: str, jurisdiction: str,
                         source_authority: str, source_url: str = "", edition_as_on: str = "",
                         publication_date: str = "", commencement_date: str = "",
                         file_origin: str = "downloaded", label: str | None = None) -> dict:
        src_file = Path(src_file)
        digest = sha256_file(src_file)
        doc = self.state["documents"].setdefault(doc_id, {"doc_type": doc_type, "title": title, "versions": [], "active": None})
        for v in doc["versions"]:
            if v["sha256"] == digest:
                return v  # identical bytes already registered - never duplicate
        label = label or edition_as_on or digest[:8]
        version_id = f"{doc_id}@{label}"
        if any(v["version_id"] == version_id for v in doc["versions"]):
            version_id = f"{version_id}+{digest[:8]}"
        dest_dir = self.data_dir / "raw" / TYPE_DIRS[doc_type]
        dest_dir.mkdir(parents=True, exist_ok=True)
        dest = dest_dir / f"{doc_id}__{label}__{digest[:8]}{src_file.suffix.lower()}"
        raw_root = (self.data_dir / "raw").resolve()
        if src_file.resolve().is_relative_to(raw_root):
            dest = src_file.resolve()          # already stored under data/raw: register in place, no duplicate copy
        elif src_file.resolve() != dest.resolve() and not dest.exists():
            shutil.copy2(src_file, dest)
        rec = {"version_id": version_id, "sha256": digest, "path": str(dest.relative_to(self.data_dir.resolve())),
               "registered_at": now_iso(), "title": title, "jurisdiction": jurisdiction,
               "source_authority": source_authority, "source_url": source_url,
               "edition_as_on": edition_as_on, "publication_date": publication_date,
               "commencement_date": commencement_date, "file_origin": file_origin,
               "status": "registered", "validation": None, "history": [{"at": now_iso(), "to": "registered"}]}
        doc["versions"].append(rec)
        self._save()
        return rec

    # ------------------------------------------------------------------ lifecycle
    def get(self, version_id: str) -> tuple[dict, dict]:
        for doc in self.state["documents"].values():
            for v in doc["versions"]:
                if v["version_id"] == version_id:
                    return doc, v
        raise VersionError(f"unknown version {version_id}")

    def _move(self, v: dict, to: str, note: str = "") -> None:
        if to not in ALLOWED_TRANSITIONS.get(v["status"], set()):
            raise VersionError(f"illegal transition {v['status']} -> {to}")
        v["status"] = to
        v["history"].append({"at": now_iso(), "to": to, "note": note})

    def record_validation(self, version_id: str, report: dict, passed: bool) -> None:
        _, v = self.get(version_id)
        v["validation"] = {**report, "passed": passed, "at": now_iso()}
        self._move(v, "validated" if passed else "rejected", "validation " + ("passed" if passed else "failed"))
        self._save()

    def activate(self, version_id: str) -> None:
        doc, v = self.get(version_id)
        if v["status"] not in ("validated", "superseded", "rolled_back"):
            raise VersionError("only a validated version can be activated")
        if v["status"] in ("superseded", "rolled_back") and not (v.get("validation") or {}).get("passed"):
            raise VersionError("version has no passing validation")
        prev = next((x for x in doc["versions"] if x["version_id"] == doc["active"]), None)
        if prev and prev is not v:
            self._move(prev, "superseded", f"replaced by {version_id}")
        self._move(v, "active", "activated")
        doc["active"] = version_id
        self._save()

    def rollback(self, doc_id: str) -> str:
        doc = self.state["documents"][doc_id]
        cur = next((x for x in doc["versions"] if x["version_id"] == doc["active"]), None)
        cands = [x for x in doc["versions"] if x["status"] == "superseded" and (x.get("validation") or {}).get("passed")]
        if not cur or not cands:
            raise VersionError("no earlier validated version to roll back to")
        target = sorted(cands, key=lambda x: x["registered_at"])[-1]
        self._move(cur, "rolled_back", f"rolled back to {target['version_id']}")
        self._move(target, "active", "restored by rollback")
        doc["active"] = target["version_id"]
        self._save()
        return target["version_id"]

    def active_version(self, doc_id: str) -> dict | None:
        doc = self.state["documents"].get(doc_id)
        return next((v for v in doc["versions"] if v["version_id"] == doc["active"]), None) if doc else None
