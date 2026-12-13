"""Structure-aware parser for the Constitution of India (Legislative Department edition).

Strategy
--------
1. Parse the printed CONTENTS pages into an ordered checklist of Articles with Part / Chapter /
   cross-heading context. This list is independent evidence of what the document contains.
2. Walk the body pages and locate each expected Article heading *in order* (number + fuzzy title
   match + em-dash check). Anything not found is reported, never silently dropped.
3. Cut each Article at the next Article, stripping the next Article's Part/Chapter/cross-heading
   lines from the tail of the previous one.
4. Parse the Preamble and the Schedules as separate provisions.

The parser reports ``missing_articles`` and ``unexpected`` so ingestion can fail loudly rather
than quietly indexing a damaged document.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field, asdict
from difflib import SequenceMatcher

from .cleaning import reflow_paragraphs, normalise_for_compare
from .extraction import PageRecord

DASH = "\u2014\u2013\u2e3a\u23af"
ART_LINE = re.compile(r"^\[?(\d{1,3}(?:-?[A-Z]){0,3})\s?\.\s+(\S.*)$")  # contents pages (strict)
PART_LINE = re.compile(r"^\[?PART\s+([IVXLC]+[A-Z]?)\s*$")
CHAPTER_LINE = re.compile(r"^CHAPTER\s+([IVXLC]+[A-Z]?)\.?\s*[\u2e3a\u2014\u23af\-–]*\s*(.*)$")
SCHEDULE_FALLBACK = {"SECOND": r"^\[Articles 59\(3\)"}
SCHEDULE_NAMES = ["FIRST", "SECOND", "THIRD", "FOURTH", "FIFTH", "SIXTH", "SEVENTH", "EIGHTH",
                  "NINTH", "TENTH", "ELEVENTH", "TWELFTH"]


@dataclass
class ContentsEntry:
    number: str
    title: str
    omitted: bool
    part_no: str = ""
    part_title: str = ""
    chapter: str = ""
    context_lines: list[str] = field(default_factory=list)  # headings printed just before it


@dataclass
class Provision:
    id: str
    kind: str                      # article | preamble | schedule
    number: str
    heading: str
    part_no: str
    part_title: str
    chapter: str
    crosshead: str
    status: str                    # in_force | omitted
    paragraphs: list[str]
    paragraph_pages: list[int]
    page_start: int
    page_end: int

    @property
    def text(self) -> str:
        return "\n".join(self.paragraphs)

    def to_dict(self) -> dict:
        d = asdict(self)
        d["text"] = self.text
        return d


@dataclass
class ParseReport:
    contents_articles: int = 0
    parsed_articles: int = 0
    missing_articles: list[str] = field(default_factory=list)   # in contents, not found, NOT marked omitted
    absent_omitted: list[str] = field(default_factory=list)     # in contents as omitted, no body text exists
    unlisted_candidates: list[str] = field(default_factory=list)  # body headings not in contents (review)
    low_confidence_titles: list[str] = field(default_factory=list)
    schedules_found: list[str] = field(default_factory=list)
    schedules_missing: list[str] = field(default_factory=list)
    preamble_found: bool = False
    notes: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)


def _key(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", s.lower())


def _num_rx(number: str) -> str:
    """Regex for an article number, tolerating a stray hyphen before letters ('371I' ~ '371-I')."""
    m = re.fullmatch(r"(\d+)([A-Z]*)", number)
    return re.escape(m.group(1)) + (r"\s?" if m.group(2) else "") + "".join("-?" + c for c in m.group(2)) if m else re.escape(number)


def _title_of(text_after_number: str) -> str:
    """Heading = text up to the first dash that ends it (``.—`` / ``—``)."""
    m = re.search(r"\.?\]?\.?\s*(?:[" + DASH + r"]|(?<=\.)-)", text_after_number)
    return (text_after_number[: m.start()] if m else text_after_number).strip(" .")


# --------------------------------------------------------------------------- contents
def parse_contents(pages: list[PageRecord]) -> list[ContentsEntry]:
    start = next(i for i, p in enumerate(pages) if "CONTENTS" in p.raw[:400])
    end = next(i for i, p in enumerate(pages) if "WE, THE PEOPLE OF INDIA" in p.raw)
    lines: list[str] = []
    for p in pages[start:end]:
        lines.extend(l.strip() for l in p.raw.split("\n") if l.strip())

    entries: list[ContentsEntry] = []
    part_no = part_title = chapter = ""
    pending_ctx: list[str] = []
    cur: ContentsEntry | None = None
    cur_open = False  # current article title still wrapping onto next line
    queue: list[str] = []
    i = 0
    while i < len(lines):
        line = lines[i]
        if re.match(r"^(SCHEDULES|APPENDIX)\b", line) and entries:
            break
        pm = PART_LINE.match(line)
        if pm:
            cur_open = False
            part_no = pm.group(1)
            title_parts = []
            j = i + 1
            while j < len(lines) and lines[j].isupper() and not PART_LINE.match(lines[j]) \
                    and not CHAPTER_LINE.match(lines[j]) and not ART_LINE.match(lines[j]):
                title_parts.append(lines[j]); j += 1
            part_title = " ".join(title_parts)
            chapter = ""
            pending_ctx = [line] + title_parts
            i = j
            continue
        cm = CHAPTER_LINE.match(line)
        if cm and line.upper() == line:
            cur_open = False
            chapter = f"CHAPTER {cm.group(1)}. {cm.group(2)}".strip()
            pending_ctx.append(line)
            i += 1
            continue
        nm = re.match(r"^\[?(\d{1,3}(?:-?[A-Z]){0,3})\s?\.\s*$", line)
        if nm and not cur_open:   # number printed alone; its title follows in a separate block
            queue.append(nm.group(1).replace("-", "")); i += 1; continue
        if queue and not ART_LINE.match(line):
            title_lines = [line]
            while not (title_lines[-1].rstrip().endswith((".", "]"))) and i + 1 < len(lines):
                i += 1; title_lines.append(lines[i])
            full = " ".join(title_lines)
            cur = ContentsEntry(queue.pop(0), _title_of(full), "omitted" in full.lower(), part_no, part_title, chapter, pending_ctx)
            pending_ctx = []
            entries.append(cur); cur_open = False; i += 1
            continue
        am = ART_LINE.match(line)
        if am and not cur_open:
            num, rest = am.group(1).replace("-", ""), am.group(2)
            omitted = "omitted" in line.lower()
            cur = ContentsEntry(num, _title_of(rest), omitted, part_no, part_title, chapter, pending_ctx)
            pending_ctx = []
            entries.append(cur)
            cur_open = not (rest.rstrip().endswith(".") or rest.rstrip().endswith("]"))
            i += 1
            continue
        if cur_open and cur is not None:  # wrapped title continuation
            cur.title = (cur.title + " " + _title_of(line)).strip()
            cur.omitted = cur.omitted or "omitted" in line.lower()
            cur_open = not (line.rstrip().endswith(".") or line.rstrip().endswith("]"))
            i += 1
            continue
        pending_ctx.append(line)  # cross-heading such as "Right to Equality"
        i += 1
    return entries


# --------------------------------------------------------------------------- body
def _body_lines(pages: list[PageRecord], first: int, last: int) -> list[tuple[str, int]]:
    out: list[tuple[str, int]] = []
    for p in pages:
        if first <= p.page <= last:
            for l in p.body.split("\n"):
                out.append((l.rstrip(), p.page))
    return out


def _strip_tail_context(seg: list[tuple[str, int]], ctx_norm: set[str]) -> list[tuple[str, int]]:
    seg = list(seg)
    while seg:
        t = seg[-1][0].strip()
        n = normalise_for_compare(t)
        if t == "" or re.fullmatch(r"\d{1,3}", t) or n in ctx_norm or PART_LINE.match(t) \
                or CHAPTER_LINE.match(t) or (t.isupper() and len(t) < 90):
            seg.pop()
            continue
        break
    return seg


def _find_article(lines: list[tuple[str, int]], cursor: int, entry: ContentsEntry) -> tuple[int, float] | None:
    glued = r"|\d{1,3}" if entry.omitted else ""
    pat = re.compile(r"^(?:[\d*]{1,4}\s?\[|\[" + glued + r")?\s?" + _num_rx(entry.number) + r"\.\s*[A-Z\[\u201c\"(\d]")
    want = _key(entry.title)
    best: tuple[int, float] | None = None
    for idx in range(cursor, len(lines)):
        l = lines[idx][0].strip()
        if not pat.match(l):
            continue
        window = " ".join(x[0].strip() for x in lines[idx: idx + 4])
        if not re.search("[" + DASH + r"]|\.-", window):
            continue
        m = re.match(r"^(?:[\d*]{1,4}\s?\[|\[" + glued + r")?\s?" + _num_rx(entry.number) + r"\.\s*(.*)$", window)
        got = _key(re.sub(r"\d{1,3}\s*\[", "", _title_of(m.group(1)))) if m else ""
        score = SequenceMatcher(None, want, got).ratio() if want else 0.0
        if score >= 0.6:
            return idx, score
        if best is None or score > best[1]:
            best = (idx, score)
        if idx - cursor > 400:  # stay local; articles are sequential
            break
    if best is not None and (best[1] >= 0.45 or best[0] - cursor < 150):
        return best  # accepted with low confidence; flagged by the caller
    return None


def _split_inline(lines: list[tuple[str, int]], cursor: int, entry: ContentsEntry) -> int | None:
    """Some headings start mid-line (e.g. '...census.] 1[330A. Reservation ...'). Split such a line in place."""
    words = [w for w in re.split(r"\s+", entry.title) if w][:3]
    if len(words) < 2:
        return None
    rx = re.compile(r"(?:\d{1,3}\[|\[)?" + _num_rx(entry.number) + r"\.\s+" + r"\s+".join(map(re.escape, words)))
    for idx in range(cursor, min(len(lines), cursor + 400)):
        l, pg = lines[idx]
        m = rx.search(l)
        if m and m.start() > 0:
            lines[idx] = (l[: m.start()].rstrip(), pg)
            lines.insert(idx + 1, (l[m.start():], pg))
            return idx + 1
    return None


def parse_constitution(pages: list[PageRecord]) -> tuple[list[Provision], ParseReport]:
    report = ParseReport()
    contents = parse_contents(pages)
    report.contents_articles = len(contents)

    pre_page = next(p.page for p in pages if "WE, THE PEOPLE OF INDIA" in p.raw)
    sched_page = next(p.page for p in pages if re.search(r"FIRST SCHEDULE", p.raw[:200]) and p.page > pre_page + 50)
    app_page = next((p.page for p in pages if p.page > sched_page and p.raw.lstrip().startswith("APPENDIX I")), len(pages) + 1)

    lines = _body_lines(pages, pre_page, sched_page - 1)
    starts: list[tuple[ContentsEntry, int]] = []
    cursor = 0
    for e in contents:
        found = _find_article(lines, cursor, e)
        if not found:
            at = _split_inline(lines, cursor, e)
            if at is not None:
                found = (at, 1.0)
        if not found:
            (report.absent_omitted if e.omitted else report.missing_articles).append(e.number)
            continue
        idx, score = found
        if score < 0.6:
            report.low_confidence_titles.append(f"{e.number} ({score:.2f})")
        starts.append((e, idx))
        cursor = idx + 1

    provisions: list[Provision] = []
    all_ctx = {normalise_for_compare(c) for e in contents for c in e.context_lines}

    # Body-driven heading state. (The contents pages' text-layer order is not always visual order,
    # so Part / Chapter / cross-heading context is taken from the headings printed in the body.)
    state = {"part_no": "", "part_title": "", "chapter": "", "crosshead": "", "signal": False}
    prev_contents_part = {"v": ""}

    def absorb(removed: list[tuple[str, int]]) -> None:
        texts = [r[0].strip() for r in removed if r[0].strip() and not re.fullmatch(r"\d{1,3}", r[0].strip())]
        k = 0
        while k < len(texts):
            t = texts[k]
            pm = PART_LINE.match(t)
            if pm:
                state.update(part_no=pm.group(1), chapter="", crosshead="", signal=True)
                title = []
                while k + 1 < len(texts) and texts[k + 1].isupper() and not PART_LINE.match(texts[k + 1]) \
                        and not CHAPTER_LINE.match(texts[k + 1]):
                    k += 1; title.append(texts[k])
                state["part_title"] = " ".join(title)
            elif CHAPTER_LINE.match(t) and t.isupper():
                state.update(chapter=t, crosshead="")
            elif not t.isupper():
                state["crosshead"] = t
            k += 1

    def mk(seg, e):
        if not state["signal"] and e.part_no and e.part_no != prev_contents_part["v"]:
            # no PART line in the body before this article (e.g. Part VIII's number is not printed);
            # fall back to the contents pages, which saw a Part change here
            state.update(part_no=e.part_no, part_title=e.part_title, chapter="", crosshead="")
        state["signal"] = False
        prev_contents_part["v"] = e.part_no
        d = _make(seg, "article", e.number, e.title, None, state["crosshead"], "omitted" if e.omitted else "in_force")
        d.part_no, d.part_title, d.chapter = state["part_no"] or e.part_no, state["part_title"] or e.part_title, state["chapter"] or e.chapter
        return d

    # Preamble: from "PREAMBLE" up to the start of Article 1's context
    if starts:
        first_idx = starts[0][1]
        pre_seg = _strip_tail_context(lines[:first_idx], all_ctx)
        absorb(lines[:first_idx][len(pre_seg):])
        pre_lines = [l for l in pre_seg if l[0].strip() not in ("THE CONSTITUTION OF INDIA", "PREAMBLE")]
        if pre_lines:
            report.preamble_found = True
            provisions.append(_make(pre_lines, "preamble", "Preamble", "Preamble", None, "", ""))

    for n, (e, idx) in enumerate(starts):
        end = starts[n + 1][1] if n + 1 < len(starts) else len(lines)
        seg = lines[idx:end]
        removed: list[tuple[str, int]] = []
        if n + 1 < len(starts):
            kept = _strip_tail_context(seg, all_ctx)
            removed = seg[len(kept):]
            seg = kept
        provisions.append(mk(seg, e))
        absorb(removed)  # applies to the NEXT article
    listed = {e.number for e in contents}
    heading_rx = re.compile(r"^(?:[\d*]{1,4}\s?\[|\[)?\s?(\d{1,3}[A-Z]{0,2})\.\s*[A-Z\[\u201c\"(\d].{0,160}?[" + DASH + "]")
    for l, pg in lines:
        m = heading_rx.match(l.strip())
        if m and m.group(1) not in listed and len(l.strip()) > 20:
            report.unlisted_candidates.append(f"{m.group(1)} (p{pg})")
    report.parsed_articles = sum(1 for p in provisions if p.kind == "article")

    # Schedules
    slines = _body_lines(pages, sched_page, app_page - 1)
    sidx: list[tuple[str, int]] = []
    cur = 0
    for name in SCHEDULE_NAMES:
        rx = re.compile(r"^(?:\d{1,3}\s?)?\[?\s?" + name + r"\s+SCHEDULE\b")
        fallback = SCHEDULE_FALLBACK.get(name)
        for k in range(cur, len(slines)):
            if rx.match(slines[k][0].strip()):
                sidx.append((name, k)); cur = k + 1; break
        else:
            hit = next((k for k in range(cur, len(slines)) if fallback and re.match(fallback, slines[k][0].strip())), None)
            if hit is not None:
                sidx.append((name, hit)); cur = hit + 1
                report.notes.append(f"{name.title()} Schedule heading is absent from the PDF text layer; located by its article-reference line.")
            else:
                report.schedules_missing.append(name)
    for n, (name, k) in enumerate(sidx):
        end = sidx[n + 1][1] if n + 1 < len(sidx) else len(slines)
        report.schedules_found.append(name)
        provisions.append(_make(slines[k:end], "schedule", name.title(), f"{name.title()} Schedule", None, "", ""))
    if app_page <= len(pages):
        report.notes.append(f"Appendices (pages {app_page}-{len(pages)}) are not parsed in this version.")
    return provisions, report


def _make(seg: list[tuple[str, int]], kind: str, number: str, heading: str,
          entry: ContentsEntry | None, crosshead: str, status: str, pid: str | None = None) -> Provision:
    texts = [s[0] for s in seg]
    paras = reflow_paragraphs(texts)
    # map each paragraph to the page where it starts (by walking the raw lines)
    para_pages, li = [], 0
    clean = [(t.strip(), pg) for t, pg in seg if t.strip()]
    for para in paras:
        while li < len(clean) and not para.replace(" ", "").startswith(clean[li][0].replace(" ", "")[:12]):
            li += 1
        para_pages.append(clean[min(li, len(clean) - 1)][1] if clean else seg[0][1])
        li += 1
    pages_used = [pg for _, pg in seg] or [0]
    if pid:
        pass
    elif kind == "article":
        pid = f"constitution:art:{number}"
    elif kind == "schedule":
        pid = f"constitution:sch:{number.lower()}"
    else:
        pid = "constitution:preamble"
    return Provision(
        id=pid, kind=kind, number=number, heading=heading,
        part_no=entry.part_no if entry else "", part_title=entry.part_title if entry else "",
        chapter=entry.chapter if entry else "", crosshead=crosshead,
        status=status or "in_force", paragraphs=paras,
        paragraph_pages=para_pages, page_start=min(pages_used), page_end=max(pages_used),
    )


# --------------------------------------------------------------------------- clause detection
CLAUSE_RX = re.compile(r"^(?:\d{0,3}\[)?\((\d+)([A-Z]{0,2})\)")
FIRST_CLAUSE_IN_HEADING = re.compile(
    r"^(?:[\d*]*\[?\d{1,3}[A-Z]{0,2}\.\s*\[?\((\d+)([A-Z]{0,2})\)"
    r"|[\d*]*\[?\d{1,3}[A-Z]{0,2}\.\s*.*?[" + DASH + r"]\s*(?:\d{0,3}\[)?\((\d+)([A-Z]{0,2})\))"
)


def clause_labels(paragraphs: list[str]) -> list[str | None]:
    """Label each paragraph with the numbered clause it belongs to (None = before any clause).

    Only monotonically increasing numeric labels start a new clause, which protects against
    cross-references such as '(2) of article 55' that happen to start a wrapped line.
    """
    labels: list[str | None] = []
    cur: str | None = None
    last_base = 0
    for i, p in enumerate(paragraphs):
        m = CLAUSE_RX.match(p)
        if i == 0 and not m:
            m = FIRST_CLAUSE_IN_HEADING.match(p)
        if m:
            g = [x for x in m.groups() if x is not None]
            base, suf = int(g[0]), (g[1] if len(g) > 1 else "")
            if base > last_base or (base == last_base and suf):
                cur, last_base = f"{base}{suf}", base
        labels.append(cur)
    return labels
