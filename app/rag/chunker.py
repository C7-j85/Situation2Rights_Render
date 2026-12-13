"""Hierarchical parent-child chunking for legal provisions.

* Parent  = the complete Article / Preamble / Schedule (exact original text).
* Child   = one numbered clause (or a pack of consecutive short clauses) of ~250-450 estimated
            tokens. Provisos / Explanations / sub-clauses stay attached to the clause they
            qualify. Only when a single clause exceeds the maximum is it split further:
            first at sub-clause paragraphs, then (recursive fallback) at sentence boundaries.
* Children are exact slices of the parent text (start/end offsets), so no text is lost or altered;
  ``embed_text`` (header + text) is kept separate from ``text`` (verbatim).

Token counts are an estimate (words + punctuation marks); the real BGE tokenizer is not required.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field, asdict

from .legal_parser import Provision, clause_labels
from .metadata import DocumentMeta

_TOKEN_RX = re.compile(r"\w+|[^\w\s]")
_SENT_SPLIT = re.compile(r"(?<=[.;:])\s+(?=[A-Z(\[\u201c\"])")


def est_tokens(text: str) -> int:
    return len(_TOKEN_RX.findall(text))


@dataclass
class Chunk:
    chunk_id: str
    parent_id: str
    doc_id: str
    version_id: str
    doc_type: str
    jurisdiction: str
    provision_kind: str
    provision_number: str
    heading: str
    part_no: str
    part_title: str
    clauses: list[str]
    page_start: int
    page_end: int
    status: str
    has_proviso: bool
    has_explanation: bool
    start: int
    end: int
    token_estimate: int
    text: str                      # verbatim slice of the parent
    embed_text: str                # contextual header + text (for embeddings / BM25 only)
    source_url: str = ""
    source_title: str = ""

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class _Unit:
    start: int
    end: int
    label: str | None
    tokens: int
    attached: bool = False   # starts with a proviso/explanation: must stay with the preceding unit


def _paragraph_spans(paragraphs: list[str]) -> list[tuple[int, int]]:
    spans, pos = [], 0
    for p in paragraphs:
        spans.append((pos, pos + len(p)))
        pos += len(p) + 1  # "\n"
    return spans


def _hard_split(text: str, span: tuple[int, int], max_tokens: int) -> list[tuple[int, int]]:
    """Last-resort recursive fallback for list/table-like text with no sentence boundaries:
    split at ';' / ',' / line boundaries, then at word windows. Spans stay contiguous."""
    s, e = span
    if est_tokens(text[s:e]) <= max_tokens:
        return [span]
    out, cur = [], s
    for rx in (r"(?<=;)\s+", r"(?<=,)\s+", r"\s+"):
        cuts = [m.end() for m in re.finditer(rx, text[s:e])]
        if cuts:
            break
    acc_start, last_ok = s, s
    for c in cuts:
        pos = s + c
        if est_tokens(text[acc_start:pos]) > max_tokens and last_ok > acc_start:
            out.append((acc_start, last_ok)); acc_start = last_ok
        last_ok = pos
    out.append((acc_start, e))
    return out


def _split_oversize(text: str, base: int, label: str | None, max_tokens: int) -> list[_Unit]:
    """Recursive fallback for one clause larger than max_tokens: sentence-boundary packing."""
    pieces, pos = [], 0
    for m in _SENT_SPLIT.finditer(text):
        pieces.append((pos, m.start())); pos = m.end()
    pieces.append((pos, len(text)))
    pieces = [sp for piece in pieces for sp in _hard_split(text, piece, max_tokens)]
    units: list[_Unit] = []
    cur_s, cur_e, cur_t = None, None, 0
    for s, e in pieces:
        t = est_tokens(text[s:e])
        # never separate a "Provided that" sentence from the sentence it qualifies
        is_proviso = text[s:e].lstrip().startswith(("Provided", "Explanation"))
        if cur_s is not None and cur_t + t > max_tokens and not is_proviso:
            units.append(_Unit(base + cur_s, base + cur_e, label, cur_t)); cur_s, cur_e, cur_t = None, None, 0
        if cur_s is None:
            cur_s = s
        cur_e, cur_t = e, cur_t + t
    if cur_s is not None:
        units.append(_Unit(base + cur_s, base + cur_e, label, cur_t))
    return units


def build_units(prov: Provision, max_tokens: int) -> list[_Unit]:
    paras = prov.paragraphs
    spans = _paragraph_spans(paras)
    labels = clause_labels(paras) if prov.kind in ("article", "section", "rule") else [None] * len(paras)
    groups: list[tuple[str | None, int, int]] = []  # (label, first_para, last_para)
    for i, lab in enumerate(labels):
        if groups and groups[-1][0] == lab:
            groups[-1] = (lab, groups[-1][1], i)
        else:
            groups.append((lab, i, i))
    units: list[_Unit] = []
    full = prov.text
    for lab, a, b in groups:
        s, e = spans[a][0], spans[b][1]
        toks = est_tokens(full[s:e])
        if toks <= max_tokens:
            units.append(_Unit(s, e, lab, toks)); continue
        # split at paragraph boundaries (sub-clauses), keeping Provided/Explanation with their predecessor
        cur_s = cur_e = None; cur_t = 0
        for pi in range(a, b + 1):
            ps, pe = spans[pi]
            t = est_tokens(full[ps:pe])
            attached = paras[pi].startswith(("Provided", "Explanation"))
            if t > max_tokens:
                if cur_s is not None:
                    units.append(_Unit(cur_s, cur_e, lab, cur_t)); cur_s = None; cur_t = 0
                units.extend(_split_oversize(full[ps:pe], ps, lab, max_tokens)); continue
            if cur_s is not None and cur_t + t > max_tokens and not attached:
                units.append(_Unit(cur_s, cur_e, lab, cur_t)); cur_s = None; cur_t = 0
            if cur_s is None:
                cur_s = ps
            cur_e, cur_t = pe, cur_t + t
        if cur_s is not None:
            units.append(_Unit(cur_s, cur_e, lab, cur_t))
    for u in units:
        u.attached = full[u.start:u.end].lstrip().startswith(("Provided", "Explanation"))
    return units


def pack_units(units: list[_Unit], min_tokens: int, max_tokens: int) -> list[list[_Unit]]:
    packs: list[list[_Unit]] = []
    cur: list[_Unit] = []; cur_t = 0
    for u in units:
        if cur and u.attached:
            pass  # never separate a proviso/explanation from what it qualifies
        elif cur and cur_t >= min_tokens:
            packs.append(cur); cur, cur_t = [], 0
        elif cur and cur_t + u.tokens > max_tokens:
            packs.append(cur); cur, cur_t = [], 0
        cur.append(u); cur_t += u.tokens
    if cur:
        packs.append(cur)
    return packs


def chunk_provision(prov: Provision, meta: DocumentMeta, min_tokens: int = 250, max_tokens: int = 450) -> list[Chunk]:
    full = prov.text
    units = build_units(prov, max_tokens)
    packs = pack_units(units, min_tokens, max_tokens)
    spans = _paragraph_spans(prov.paragraphs)
    chunks: list[Chunk] = []
    for n, pack in enumerate(packs):
        s, e = pack[0].start, pack[-1].end
        text = full[s:e]
        labels = [u.label for u in pack if u.label]
        clause_list = list(dict.fromkeys(labels))
        pages = [prov.paragraph_pages[i] for i, (ps, pe) in enumerate(spans) if ps < e and pe > s] or [prov.page_start]
        ref = {"article": f"Article {prov.number}", "preamble": "Preamble",
               "schedule": f"{prov.number} Schedule", "section": f"Section {prov.number}",
               "rule": f"Rule {prov.number}"}.get(prov.kind, prov.number)
        header = f"{meta.title} | {ref}: {prov.heading}"
        if prov.part_no:
            header += f" | Part {prov.part_no} {prov.part_title}".rstrip()
        if clause_list:
            header += " | clause " + ", ".join(clause_list)
        chunks.append(Chunk(
            chunk_id=f"{prov.id}:c{n}", parent_id=prov.id, doc_id=meta.doc_id, version_id=meta.version_id,
            doc_type=meta.doc_type, jurisdiction=meta.jurisdiction, provision_kind=prov.kind,
            provision_number=prov.number, heading=prov.heading, part_no=prov.part_no, part_title=prov.part_title,
            clauses=clause_list, page_start=min(pages), page_end=max(pages), status=prov.status,
            has_proviso="Provided that" in text, has_explanation="Explanation" in text,
            start=s, end=e, token_estimate=est_tokens(text), text=text,
            embed_text=f"{header}\n{text}", source_url=meta.source_url, source_title=meta.title,
        ))
    return chunks


def chunk_all(provs: list[Provision], meta: DocumentMeta, min_tokens: int = 250, max_tokens: int = 450) -> list[Chunk]:
    out: list[Chunk] = []
    for p in provs:
        out.extend(chunk_provision(p, meta, min_tokens, max_tokens))
    return out
