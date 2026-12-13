"""Polite, allow-listed downloader: robots.txt check, rate limit, size cap, SHA-256, honest errors."""
from __future__ import annotations

import time
import urllib.robotparser
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

from app.legal_knowledge.source_registry import is_allowed_url, authority_for
from app.versioning.document_manager import sha256_file

USER_AGENT = "Situation2Rights-collector/0.1 (educational legal-awareness project; respects robots.txt)"
MAX_BYTES = 150 * 1024 * 1024
MIN_DELAY_S = 3.0
_last_hit: dict[str, float] = {}
_robots: dict[str, urllib.robotparser.RobotFileParser | None] = {}


@dataclass
class DownloadResult:
    url: str
    status: str                 # downloaded | failed | blocked
    reason: str = ""
    path: str = ""
    sha256: str = ""
    bytes: int = 0
    content_type: str = ""
    authority: str = ""
    downloaded_at: str = ""
    http_status: int | None = None

    def to_dict(self) -> dict:
        return asdict(self)


def _robots_ok(url: str, session) -> tuple[bool, str]:
    host = urlparse(url)
    base = f"{host.scheme}://{host.netloc}"
    if base not in _robots:
        rp = urllib.robotparser.RobotFileParser()
        try:
            r = session.get(base + "/robots.txt", timeout=20, headers={"User-Agent": USER_AGENT})
            if r.status_code == 200:
                rp.parse(r.text.splitlines()); _robots[base] = rp
            else:
                _robots[base] = None  # no robots.txt published -> nothing disallowed
        except Exception as exc:
            return False, f"could not read robots.txt ({type(exc).__name__}); not fetching"
    rp = _robots[base]
    if rp is not None and not rp.can_fetch(USER_AGENT, url):
        return False, "disallowed by robots.txt"
    return True, ""


def polite_get(url: str, session, **kw):
    host = urlparse(url).netloc
    wait = MIN_DELAY_S - (time.time() - _last_hit.get(host, 0))
    if wait > 0:
        time.sleep(wait)
    _last_hit[host] = time.time()
    return session.get(url, timeout=60, headers={"User-Agent": USER_AGENT}, stream=True, **kw)


def download(url: str, dest_dir: Path, filename: str, session=None) -> DownloadResult:
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    if not is_allowed_url(url):
        return DownloadResult(url, "blocked", "domain is not on the official-source allow-list", downloaded_at=now)
    try:
        import requests
    except Exception as exc:
        return DownloadResult(url, "failed", f"requests not installed: {exc}", downloaded_at=now)
    session = session or requests.Session()
    ok, why = _robots_ok(url, session)
    if not ok:
        return DownloadResult(url, "blocked", why, authority=authority_for(url), downloaded_at=now)
    try:
        resp = polite_get(url, session)
    except Exception as exc:
        return DownloadResult(url, "failed", f"{type(exc).__name__}: {exc}", authority=authority_for(url), downloaded_at=now)
    ctype = resp.headers.get("Content-Type", "")
    if resp.status_code != 200:
        return DownloadResult(url, "failed", f"HTTP {resp.status_code}", authority=authority_for(url),
                              downloaded_at=now, http_status=resp.status_code, content_type=ctype)
    if "pdf" not in ctype.lower() and "html" not in ctype.lower():
        return DownloadResult(url, "failed", f"unsupported content type {ctype!r}", authority=authority_for(url),
                              downloaded_at=now, http_status=200, content_type=ctype)
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest = dest_dir / filename
    total = 0
    with open(dest, "wb") as f:
        for block in resp.iter_content(1 << 16):
            total += len(block)
            if total > MAX_BYTES:
                f.close(); dest.unlink(missing_ok=True)
                return DownloadResult(url, "failed", "file exceeds size cap", downloaded_at=now)
            f.write(block)
    if "pdf" in ctype.lower() and not dest.read_bytes()[:5].startswith(b"%PDF"):
        dest.unlink(missing_ok=True)
        return DownloadResult(url, "failed", "response claimed PDF but is not a PDF", downloaded_at=now)
    return DownloadResult(url, "downloaded", path=str(dest), sha256=sha256_file(dest), bytes=total,
                          content_type=ctype, authority=authority_for(url), downloaded_at=now, http_status=200)
