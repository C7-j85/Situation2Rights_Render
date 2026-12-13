"""Parser for Acts, Codes and Rules (sections / rules), including OCR'd Gazette scans.

Strategy: find the longest *sequential* chain of section numbers (1, 2, 2A, 3, ...) whose starts look
like real headings, so the 'arrangement of sections' table of contents and numbered lists are not
mistaken for the body. Every parse returns a report with gaps; nothing is silently dropped.
Known limits: marginal side-notes of Gazette layouts are merged into the text by OCR/extraction;
Schedules, tables and Statements of Objects after the last section are cut off, not parsed.
"""
from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field, asdict

from .cleaning import normalise_for_compare
from .extraction import PageRecord
from .legal_parser import Provision, _make

DASHES = "\u2014\u2013\u2e3a\u23af"
CHAPTER_RX = re.compile(r"^CHAPTER\s+([IVXLC]+[A-Z]?)\b\.?\s*(.*)$", re.I)
TAIL_STOP = re.compile(r"^(THE\s+)?([A-Z]+\s+)?SCHEDULE\b|^STATEMENT OF OBJECTS|^_{5,}|^SCHEDULE\b", re.I)
_SUFFIX = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"


@dataclass
class ActParseReport:
    sections_found: int = 0
    first: str = ""
    last: str = ""
    skipped_numbers: list[str] = field(default_factory=list)
    chain_candidates: int = 0
    notes: list[str] = field(default_factory=list)
    quality: str = "ok"      # ok | review

    def to_dict(self) -> dict:
        return asdict(self)


def _split_num(n: str) -> tuple[int, str]:
    m = re.fullmatch(r"(\d+)([A-Z]*)", n)
    return int(m.group(1)), m.group(2)


def _next_numbers(cur: str) -> list[str]:
    base, suf = _split_num(cur)
    nxt_suf = (suf[:-1] + _SUFFIX[_SUFFIX.index(suf[-1]) + 1]) if suf and suf[-1] != "Z" else (suf + "A" if False else "")
    out = []
    if suf == "":
        out.append(f"{base}A")
    elif nxt_suf:
        out.append(f"{base}{nxt_suf}")
    out += [str(base + 1), str(base + 2), str(base + 3)]
    return out


def _lines(pages: list[PageRecord]) -> list[tuple[str, int]]:
    """Body lines with repeated running headers/footers removed."""
    n = len(pages)
    counts: Counter = Counter()
    for p in pages:
        seen = {re.sub(r"\d+", "#", l.strip()) for l in p.body.split("\n") if l.strip()}
        counts.update(seen)
    thr = max(3, int(0.25 * n)) if n > 6 else 10 ** 9
    drop = {k for k, v in counts.items() if v >= thr and len(k) < 90 and not re.match(r"^#\.", k)}
    out: list[tuple[str, int]] = []
    for p in pages:
        for l in p.body.split("\n"):
            t = l.rstrip()
            if re.sub(r"\d+", "#", t.strip()) in drop and t.strip():
                continue
            out.append((t, p.page))
    return out


def _candidate(lines, idx: int, number: str) -> tuple[bool, str, str]:
    """Is lines[idx] the start of section `number`? returns (ok, heading_hint, how)."""
    raw = lines[idx][0].strip()
    if not raw:
        return False, "", ""
    n = re.escape(number)
    m = re.match(rf"^(?:\d{{1,3}}\s?\[|\[|\*+)?\s?{n}\.\s*(.*)$", raw)
    hint = ""
    if not m:
        m2 = re.match(rf"^(.{{3,70}}?)\s{n}\.\s+(\(1\)|\[?\(1\))", raw)  # marginal note merged before the number
        if m2:
            return True, m2.group(1).strip(), "marginal"
        return False, "", ""
    rest = m.group(1).strip()
    nxt = " ".join(l[0].strip() for l in lines[idx + 1: idx + 3])
    window = rest + " " + nxt
    if re.match(r"^\[?(x\s*x\s*x|Omitted|Repealed|\.\.\.)", rest, re.I):
        return True, "", "omitted"
    if rest.startswith("(1)") or rest.startswith("(a)"):
        return True, "", "clause"
    if re.search(rf"[{DASHES}]|\.\s?-|:\s?-", window[:240]) and re.match(r"^[A-Z\[\u201c\"'(]", rest or "x"):
        return True, rest.split("—")[0], "dash"
    if rest and len(rest) < 110 and rest[0].isupper() and not rest.endswith(":"):
        nl = lines[idx + 1][0].strip() if idx + 1 < len(lines) else ""
        if re.match(rf"^{n}\.\s|^\(1\)", nl):
            return True, rest, "heading-then-text"
        if idx + 1 < len(lines) and len(rest.split()) <= 14 and not re.search(r"[;,]$", rest) and not rest.endswith(" and"):
            if not re.search(r"\d|ibid|\bSubs\.|\bIns\.|\bOmitted\b|w\.e\.f", rest):
                return True, rest, "short-heading"
    return False, "", ""


def _weak(lines, idx: int, number: str) -> bool:
    """Plain 'N. Capitalised text' line (no dash/heading evidence). Only used when no strong candidate exists."""
    raw = lines[idx][0].strip()
    m = re.match(rf"^(?:\d{{1,3}}\s?\[|\[|\*+)?\s?{re.escape(number)}\.\s+([A-Z(\[\u201c\"].*)$", raw)
    if not m:
        # Gazette side-note merged in front of the number: "Duties of 8. The appropriate Government ..."
        mm = re.match(rf"^((?:[A-Z][\w'-]*|of|to|and|the|for|in|on|by)(?:\s+(?:[A-Z][\w'-]*|of|to|and|the|for|in|on|by)){{0,4}})\s+{re.escape(number)}\.\s+[A-Z(\[]", raw)
        return bool(mm)
    prev = lines[idx - 1][0].strip() if idx else ""
    return not re.search(r"\b(section|sections|article|articles|clause|rule|rules|sub-section|and|or|of|to|under|in)$", prev, re.I)


def _stop_index(lines, start: int) -> int:
    """First schedule/statement heading after the body starts: numbered rows beyond it are NOT sections."""
    for i in range(start + 25, len(lines)):
        t = re.sub(r"[\[(].*", "", lines[i][0].strip()).strip()
        if t and len(t) < 40 and t.isupper() and re.match(r"^(THE\s+)?([A-Z]+\s+)?SCHEDULES?$", t):
            return i
    return len(lines)


def _chain(lines, start: int, first: str = "1") -> list[tuple[str, int, str]]:
    stop = _stop_index(lines, start)
    lines = lines[:stop]
    chain = [(first, start, "")]
    cur, pos = first, start
    while True:
        nums = _next_numbers(cur)
        strong: dict[str, tuple[int, str]] = {}
        for rank, num in enumerate(nums):
            lim = min(len(lines), pos + (1500 if rank < 2 else 700))
            for i in range(pos + 1, lim):
                ok, hint, _ = _candidate(lines, i, num)
                if ok:
                    strong[num] = (i, hint); break
        plus1 = next((n for n in nums if n.isdigit()), None)
        choice = None
        if plus1 in strong:
            # nearest valid heading wins (a later "+1" is more likely a list item than a skipped-number gap)
            n_best = min(strong, key=lambda n: (strong[n][0], 0 if n == plus1 else 1))
            choice = (n_best, *strong[n_best])
        else:
            suf = [n for n in nums if not n.isdigit() and n in strong]
            weak = None
            digit_nums = [n for n in nums if n.isdigit()]
            for i in range(pos + 1, min(len(lines), pos + 1500)):
                hit = next((n for n in digit_nums if _weak(lines, i, n)), None)
                if hit:
                    weak = (hit, i, ""); break
            cands = [(n, *strong[n]) for n in suf] + ([weak] if weak else [])
            later = [(n, *strong[n]) for n in nums if n.isdigit() and n in strong]
            if cands:
                choice = min(cands, key=lambda c: c[1])
                if later and min(l[1] for l in later) < choice[1]:
                    choice = min(later, key=lambda c: c[1])
            elif later:
                choice = min(later, key=lambda c: c[1])
        if not choice:
            break
        chain.append(choice); cur, pos = choice[0], choice[1]
    return chain


def parse_sections(pages: list[PageRecord], doc_id: str, kind: str = "section") -> tuple[list[Provision], ActParseReport]:
    lines = _lines(pages)
    rep = ActParseReport()
    starts = []   # (line index, first section number); the body may begin at 2-5 if the PDF lost its first sections
    for first in ("1", "2", "3", "4", "5"):
        found = [i for i in range(len(lines)) if _candidate(lines, i, first)[0]] or [i for i in range(len(lines)) if _weak(lines, i, first)]
        starts += [(i, first) for i in found[:15]]
    def body_score(c) -> int:
        """Number of sections followed by real text (>=80 chars) - a table of contents scores ~0."""
        return sum(1 for k in range(len(c) - 1)
                   if sum(len(lines[j][0]) for j in range(c[k][1], c[k + 1][1])) >= 80)

    best: list = []
    for s, first in starts:
        c = _chain(lines, s, first)
        if (body_score(c), len(c)) > ((body_score(best), len(best)) if best else (-1, -1)):
            best = c
    rep.chain_candidates = len(starts)
    if best and best[0][0] != "1":
        rep.notes.append(f"Sections before {best[0][0]} were not found in the PDF text; the document starts mid-way.")
    if len(best) < 3:
        rep.quality = "review"
        rep.notes.append("Could not find a reliable sequence of section headings; document NOT indexed.")
        return [], rep
    provs: list[Provision] = []
    chapter = ""
    for k, (num, idx, hint) in enumerate(best):
        end = best[k + 1][1] if k + 1 < len(best) else len(lines)
        seg = list(lines[idx:end])
        # trailing chapter headings belong to the next section
        removed: list[str] = []
        while seg:
            t = seg[-1][0].strip()
            if t == "" or CHAPTER_RX.match(t) or (t.isupper() and len(t) < 120 and not re.match(r"^\d", t)):
                removed.insert(0, seg.pop()[0].strip())
            else:
                break
        if k + 1 == len(best):  # last section: cut at schedules / statements
            for j, (t, _) in enumerate(seg):
                if j > 0 and TAIL_STOP.match(t.strip()):
                    rep.notes.append(f"Text after '{t.strip()[:40]}' (schedule/statement) not parsed.")
                    seg = seg[:j]; break
        for t in removed:
            m = CHAPTER_RX.match(t)
            if m:
                chapter = f"CHAPTER {m.group(1)}" + (f" - {m.group(2)}" if m.group(2) else "")
        if not seg:
            continue
        first = seg[0][0].strip()
        m = re.match(rf"^(?:\d{{1,3}}\s?\[|\[|\*+)?\s?{re.escape(num)}\.\s*(.*)$", first)
        rest = m.group(1) if m else first
        heading = hint or (re.split(rf"[{DASHES}]|\.\s?-|:\s?-", rest)[0].strip(" .:") if re.search(rf"[{DASHES}]|\.\s?-|:\s?-", rest) else "")
        if not heading and rest and len(rest) < 110 and not rest.startswith("("):
            heading = rest.strip(" .")
        head_text = " ".join(x[0].strip() for x in seg[:6])
        status = "omitted" if re.search(r"\b(Omitted|Repealed)\b", head_text[:220]) else "in_force"
        p = _make(seg, "article", num, heading[:140], None, "", status, pid=f"{doc_id}:{'sec' if kind == 'section' else 'rule'}:{num}")
        p.kind, p.chapter = kind, chapter
        provs.append(p)
        if chapter and k < len(best) - 1:
            pass
    # truncation check: do higher-numbered section headings exist after the chain ended?
    last_num, last_idx = best[-1][0], best[-1][1]
    lb = _split_num(last_num)[0]
    later = []
    for i in range(last_idx + 1, len(lines)):
        for n in range(lb + 1, lb + 40):
            if _candidate(lines, i, str(n))[0]:
                later.append(n); break
    if later:
        rep.quality = "review"
        rep.notes.append(f"POSSIBLE TRUNCATION: section headings up to {max(later)} appear after section {last_num}, "
                         "but could not be chained. Sections beyond the last parsed one are NOT indexed.")
    nums = [p.number for p in provs]
    rep.sections_found = len(provs)
    rep.first, rep.last = nums[0], nums[-1]
    allb = {_split_num(n)[0] for n in nums}
    rep.skipped_numbers = [str(i) for i in range(1, max(allb) + 1) if i not in allb][:80]
    if rep.skipped_numbers:
        rep.quality = "review"
        rep.notes.append(f"{len(rep.skipped_numbers)} section number(s) not located (may be missing from the PDF or mis-detected).")
    return provs, rep
