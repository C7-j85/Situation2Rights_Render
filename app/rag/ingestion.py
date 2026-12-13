"""Ingestion CLI.

    python -m app.rag.ingestion --constitution [PDF]     parse + chunk + index the Constitution
    python -m app.rag.ingestion --collect-official-sources
    python -m app.rag.ingestion --set-url KEY URL        record a verified direct URL for a target
    python -m app.rag.ingestion --status
Options: --backend auto|pymupdf|pypdfium2   --no-vectors
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

from app.config import get_settings
from app.rag.bm25 import BM25Index
from app.rag.chunker import chunk_all
from app.rag.extraction import extract_pdf
from app.rag.legal_parser import parse_constitution
from app.rag.metadata import DocumentMeta
from app.versioning.document_manager import DocumentManager

DOC_ID = "constitution-of-india"
OCR_CACHE = lambda: get_settings().data_dir / "processed" / "ocr_cache"
DEFAULT_PDF = "data/raw/constitution/constitution-of-india__2026-05-01__4c8e9368.pdf"
MIN_ARTICLES_PARSED_RATIO = 0.99


def slug(version_id: str) -> str:
    return re.sub(r"[^A-Za-z0-9_.-]+", "__", version_id)


def detect_edition(pages) -> str:
    m = re.search(r"As on (\d{1,2})\w*\s+([A-Za-z]+),?\s+(\d{4})", pages[0].raw)
    if not m:
        return ""
    from datetime import datetime
    try:
        return datetime.strptime(f"{m.group(1)} {m.group(2)} {m.group(3)}", "%d %B %Y").date().isoformat()
    except ValueError:
        return ""


def validate_constitution(report, chunks, provisions) -> dict:
    problems = []
    ratio = report.parsed_articles / max(1, report.contents_articles)
    if report.missing_articles:
        problems.append(f"articles listed in contents but not found: {report.missing_articles}")
    if ratio < MIN_ARTICLES_PARSED_RATIO:
        problems.append(f"only {ratio:.1%} of contents articles parsed")
    if not report.preamble_found:
        problems.append("preamble not found")
    if report.schedules_missing:
        problems.append(f"schedules missing: {report.schedules_missing}")
    by_parent: dict[str, list] = {}
    for c in chunks:
        by_parent.setdefault(c.parent_id, []).append(c)
    for p in provisions:
        ch = by_parent.get(p.id)
        if not ch:
            problems.append(f"no chunks for {p.id}"); continue
        joined = "".join(re.sub(r"\s+", "", c.text) for c in ch)
        if joined != re.sub(r"\s+", "", p.text):
            problems.append(f"chunks do not reconstruct {p.id}")
    return {"passed": not problems, "problems": problems[:50], "articles_parsed_ratio": round(ratio, 4),
            "parse_report": report.to_dict()}


def ingest_constitution(pdf: Path, backend: str, vectors: bool, log=print) -> dict:
    s = get_settings()
    dm = DocumentManager()
    pdf = Path(pdf)
    log(f"[1/6] extracting {pdf.name} (backend={backend})")
    pages, used = extract_pdf(pdf, backend, ocr_cache=OCR_CACHE())
    edition = detect_edition(pages)
    first = pages[0].raw
    if "CONSTITUTION OF INDIA" not in first.upper():
        raise SystemExit("File does not look like the Constitution of India (title page mismatch).")
    rec = dm.register_version(
        DOC_ID, "constitution", pdf, title="The Constitution of India", jurisdiction="India (Union)",
        source_authority="Legislative Department, Ministry of Law and Justice, Government of India (per title page)",
        source_url="https://www.legislative.gov.in/documents", edition_as_on=edition,
        commencement_date="1950-01-26", file_origin="user_supplied")
    meta = DocumentMeta(DOC_ID, rec["version_id"], "Constitution of India", "constitution", "India (Union)",
                        rec["source_authority"], rec["source_url"], rec["sha256"], edition_as_on=edition,
                        commencement_date="1950-01-26", file_origin="user_supplied", local_path=rec["path"])
    sl = slug(rec["version_id"])
    s.extracted_dir.mkdir(parents=True, exist_ok=True)
    (s.extracted_dir / f"{sl}.json").write_text(json.dumps(
        {"backend": used, "pages": [p.to_dict() for p in pages]}, ensure_ascii=False), encoding="utf-8")
    log(f"      {len(pages)} pages, backend={used}, OCR pages={sum(p.ocr for p in pages)}, edition as on {edition}")

    log("[2/6] parsing legal structure")
    provs, report = parse_constitution(pages)
    log(f"      contents={report.contents_articles} parsed={report.parsed_articles} missing={report.missing_articles} "
        f"omitted-without-text={report.absent_omitted}")
    s.structured_dir.mkdir(parents=True, exist_ok=True)
    (s.structured_dir / f"{sl}.json").write_text(json.dumps(
        {"meta": meta.to_dict(), "parse_report": report.to_dict(), "provisions": [p.to_dict() for p in provs]},
        ensure_ascii=False, indent=1), encoding="utf-8")

    log("[3/6] chunking (parent-child)")
    chunks = chunk_all(provs, meta, s.child_chunk_min_tokens, s.child_chunk_max_tokens)
    s.chunks_dir.mkdir(parents=True, exist_ok=True)
    with open(s.chunks_dir / f"{sl}.jsonl", "w", encoding="utf-8") as f:
        for c in chunks:
            f.write(json.dumps(c.to_dict(), ensure_ascii=False) + "\n")
    log(f"      {len(provs)} parents -> {len(chunks)} child chunks")

    log("[4/6] validating")
    val = validate_constitution(report, chunks, provs)
    dm.record_validation(rec["version_id"], val, val["passed"]) if rec["status"] == "registered" else None
    log(f"      validation passed={val['passed']} problems={val['problems'][:3]}")

    log("[5/6] building BM25 index")
    idx = BM25Index.build([c.chunk_id for c in chunks], [c.embed_text for c in chunks])
    s.bm25_dir.mkdir(parents=True, exist_ok=True)
    idx.save(s.bm25_dir / f"{sl}.json")
    log(f"      BM25 backend={idx.backend}, docs={len(idx.ids)}")

    vec_status = "skipped (--no-vectors)"
    if vectors:
        log("[6/6] embedding + ChromaDB")
        try:
            from app.rag.embeddings import embed_documents
            from app.rag.vector_store import rebuild
            vecs = embed_documents([c.embed_text for c in chunks])
            vec_status = f"ok ({rebuild(chunks, vecs)} vectors)"
        except Exception as exc:
            vec_status = f"UNAVAILABLE - {type(exc).__name__}: {exc}"
    log(f"      vector index: {vec_status}")

    if val["passed"] and dm.get(rec["version_id"])[1]["status"] == "validated":
        dm.activate(rec["version_id"])
        log(f"      activated {rec['version_id']}")
    return {"version_id": rec["version_id"], "validation": val, "chunks": len(chunks), "vector_index": vec_status}


def ingest_act(spec, backend: str, log=print, label: str = "user-copy", auto_activate: bool = True) -> dict:
    """Parse + chunk + BM25 for one Act/Rules document from the catalogue."""
    from app.legal_knowledge.document_catalog import DocSpec  # noqa
    from app.rag.act_parser import parse_sections
    s = get_settings()
    dm = DocumentManager()
    pdf = s.raw_dir / spec.file
    if not pdf.exists():
        log(f"  [skip] {spec.doc_id}: file not found ({spec.file})")
        return {"doc_id": spec.doc_id, "status": "missing_file"}
    log(f"== {spec.doc_id}")
    pages, used = extract_pdf(pdf, backend, ocr_cache=OCR_CACHE())
    ocr_pages = sum(p.ocr for p in pages)
    rec = dm.register_version(spec.doc_id, spec.doc_type, pdf, title=spec.title, jurisdiction=spec.jurisdiction,
                              source_authority=spec.authority, source_url=spec.source_url, file_origin="user_supplied",
                              label=label)
    out = {"doc_id": spec.doc_id, "version_id": rec["version_id"], "pages": len(pages), "ocr_pages": ocr_pages,
           "backend": used, "indexed": False}
    if not spec.index:
        out["status"] = "registered_not_indexed"; out["note"] = spec.note
        log(f"  registered, NOT indexed: {spec.note}")
        return out
    provs, rep = parse_sections(pages, spec.doc_id, spec.unit)
    meta = DocumentMeta(spec.doc_id, rec["version_id"], spec.short, spec.doc_type, spec.jurisdiction, spec.authority,
                        spec.source_url, rec["sha256"], file_origin="user_supplied", local_path=rec["path"])
    sl = slug(rec["version_id"])
    chunks = chunk_all(provs, meta, s.child_chunk_min_tokens, s.child_chunk_max_tokens)
    val = {"passed": bool(provs), "parse_report": rep.to_dict(), "problems": [] if provs else rep.notes,
           "coverage_note": "partial" if rep.quality == "review" else "ok"}
    joined_ok = True
    by: dict = {}
    for c in chunks: by.setdefault(c.parent_id, []).append(c)
    for p in provs:
        if "".join(re.sub(r"\s+", "", c.text) for c in by.get(p.id, [])) != re.sub(r"\s+", "", p.text):
            joined_ok = False
    if not joined_ok:
        val["passed"] = False; val["problems"].append("chunks do not reconstruct provisions")
    for d in (s.structured_dir, s.chunks_dir, s.bm25_dir):
        d.mkdir(parents=True, exist_ok=True)
    (s.structured_dir / f"{sl}.json").write_text(json.dumps(
        {"meta": meta.to_dict(), "parse_report": rep.to_dict(), "doc_note": spec.note,
         "provisions": [p.to_dict() for p in provs]}, ensure_ascii=False, indent=1), encoding="utf-8")
    with open(s.chunks_dir / f"{sl}.jsonl", "w", encoding="utf-8") as f:
        for c in chunks:
            f.write(json.dumps(c.to_dict(), ensure_ascii=False) + "\n")
    if provs:
        BM25Index.build([c.chunk_id for c in chunks], [c.embed_text for c in chunks]).save(s.bm25_dir / f"{sl}.json")
    cur = dm.get(rec["version_id"])[1]
    if cur["status"] == "registered":
        dm.record_validation(rec["version_id"], val, val["passed"])
        if val["passed"] and auto_activate:
            dm.activate(rec["version_id"])
    out.update(indexed=bool(provs), sections=len(provs), chunks=len(chunks), quality=rep.quality,
               skipped=rep.skipped_numbers[:20], notes=rep.notes, status=dm.get(rec["version_id"])[1]["status"])
    log(f"  sections={len(provs)} chunks={len(chunks)} quality={rep.quality} status={out['status']} skipped={rep.skipped_numbers[:10]}")
    return out


def rebuild_vectors(log=print) -> str:
    """(Re)build the Chroma index over every ACTIVE document's chunks."""
    from app.rag.service import load_active_chunks
    try:
        from app.rag.embeddings import embed_documents
        from app.rag.vector_store import rebuild
        chunks = load_active_chunks()
        vecs = embed_documents([c["embed_text"] for c in chunks])
        class _C:  # adapt dict to the attributes vector_store reads
            def __init__(self, d): self.__dict__.update(d)
        return f"ok ({rebuild([_C(c) for c in chunks], vecs)} vectors)"
    except Exception as exc:
        return f"UNAVAILABLE - {type(exc).__name__}: {exc}"


def ingest_all(backend: str, vectors: bool, log=print) -> list[dict]:
    from app.legal_knowledge.document_catalog import CATALOG
    results = [ingest_constitution(Path(get_settings().root / DEFAULT_PDF), backend, False, log)]
    for spec in CATALOG:
        results.append(ingest_act(spec, backend, log))
    if vectors:
        log("vector index: " + rebuild_vectors(log))
    return results


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m app.rag.ingestion")
    ap.add_argument("--constitution", nargs="?", const=DEFAULT_PDF, metavar="PDF")
    ap.add_argument("--ingest-all", action="store_true", help="ingest the Constitution and every catalogued Act/Rule")
    ap.add_argument("--collect-official-sources", action="store_true")
    ap.add_argument("--set-url", nargs=2, metavar=("KEY", "URL"))
    ap.add_argument("--status", action="store_true")
    ap.add_argument("--backend", default=get_settings().extraction_backend, choices=["auto", "pymupdf", "pypdfium2"])
    ap.add_argument("--no-vectors", action="store_true")
    a = ap.parse_args(argv)
    if a.constitution:
        out = ingest_constitution(Path(a.constitution), a.backend, not a.no_vectors)
        return 0 if out["validation"]["passed"] else 2
    if a.ingest_all:
        res = ingest_all(a.backend, not a.no_vectors)
        from app.rag.reporting import write_collection_report
        write_collection_report([])
        return 0
    if a.collect_official_sources:
        from app.rag.source_collector import collect
        from app.rag.reporting import write_collection_report
        res = collect()
        path = write_collection_report(res)
        n = {k: sum(r["status"] == k for r in res) for k in ("downloaded", "pending", "failed", "blocked")}
        print(f"\nSummary: {n}\nReport written to {path}")
        return 0
    if a.set_url:
        from app.rag.source_collector import set_direct_url
        set_direct_url(*a.set_url); print("recorded"); return 0
    if a.status:
        dm = DocumentManager()
        print(json.dumps({k: {"active": v["active"], "versions": [(x["version_id"], x["status"]) for x in v["versions"]]}
                          for k, v in dm.state["documents"].items()}, indent=2))
        return 0
    ap.print_help(); return 1


if __name__ == "__main__":
    sys.exit(main())
