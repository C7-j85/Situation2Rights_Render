"""Finds candidate document links on an allow-listed official page (no crawling beyond one page)."""
from __future__ import annotations

from urllib.parse import urljoin

from app.legal_knowledge.source_registry import is_allowed_url
from app.rag.cleaning import normalise_for_compare
from app.rag.document_downloader import USER_AGENT, polite_get, _robots_ok


def extract_candidates(html: str, base_url: str, must_match: list[str]) -> list[dict]:
    """Return links whose visible text contains ALL required phrases and that stay on the allow-list."""
    from bs4 import BeautifulSoup

    out = []
    for a in BeautifulSoup(html, "lxml").find_all("a", href=True):
        text = normalise_for_compare(a.get_text(" ", strip=True))
        url = urljoin(base_url, a["href"])
        if all(normalise_for_compare(m) in text for m in must_match) and is_allowed_url(url):
            out.append({"text": a.get_text(" ", strip=True), "url": url, "is_pdf": url.lower().split("?")[0].endswith(".pdf")})
    return out


def discover(page_url: str, must_match: list[str], session=None) -> tuple[list[dict], str]:
    """Fetch ONE official page and return (candidates, error)."""
    if not is_allowed_url(page_url):
        return [], "discovery page is not on the allow-list"
    import requests

    session = session or requests.Session()
    ok, why = _robots_ok(page_url, session)
    if not ok:
        return [], why
    try:
        r = polite_get(page_url, session)
        if r.status_code != 200:
            return [], f"HTTP {r.status_code}"
        html = r.content.decode(r.encoding or "utf-8", errors="replace")
    except Exception as exc:
        return [], f"{type(exc).__name__}: {exc}"
    return extract_candidates(html, page_url, must_match), ""
