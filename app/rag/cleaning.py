"""Text cleaning helpers. Cleaning only re-flows line wraps; it never rewrites legal wording."""
from __future__ import annotations

import re
import unicodedata

PARA_START = re.compile(
    r"^(?:\d{0,3}\[)?(?:\(\d+[A-Z]{0,2}\)|\([a-z]{1,4}\)|\([ivxlc]+\)|Provided|Explanation|Illustration|Exception)"
)
_WS = re.compile(r"\s+")


def normalise_for_compare(text: str) -> str:
    """Whitespace/quote/dash-insensitive form used ONLY for comparisons (never for display)."""
    t = unicodedata.normalize("NFKC", text)
    t = t.replace("\u201c", '"').replace("\u201d", '"').replace("\u2018", "'").replace("\u2019", "'")
    t = t.replace("\u2014", "-").replace("\u2013", "-").replace("\u2e3a", "-")
    t = re.sub(r"-\s+(?=[a-z])", "-", t)  # line-wrap artefact after a hard hyphen
    return _WS.sub(" ", t).strip().lower()


def reflow_paragraphs(lines: list[str]) -> list[str]:
    """Join PDF line wraps into paragraphs. Returns a list of paragraphs (original wording)."""
    cleaned = [l.strip() for l in lines]
    cleaned = [l for l in cleaned if l != ""]
    # merge superscript-marker artefacts: "1" + "[text"  ->  "1[text" ; "... ; 1" + "[and]" -> "... ; 1[and]"
    merged: list[str] = []
    i = 0
    while i < len(cleaned):
        cur = cleaned[i]
        nxt = cleaned[i + 1] if i + 1 < len(cleaned) else ""
        if nxt.startswith("[") and re.fullmatch(r"\d{1,3}", cur):
            merged.append(cur + nxt); i += 2; continue
        if nxt.startswith("[") and re.search(r"\s\d{1,3}$", cur):
            merged.append(cur + nxt); i += 2; continue
        merged.append(cur); i += 1

    paras: list[str] = []
    for line in merged:
        if not paras or PARA_START.match(line):
            paras.append(line)
            continue
        prev = paras[-1]
        if prev.endswith("-") and line[:1].islower():
            paras[-1] = prev + line  # hard hyphen at wrap: "two-" + "thirds"
        else:
            paras[-1] = prev + " " + line
    return [_WS.sub(" ", p).strip() for p in paras]
