"""PDF text extraction with page-number preservation.

Backends: PyMuPDF (the project's selected library) with pypdfium2 as a fallback.
Pages with (almost) no text layer are OCR'd with Tesseract *only if* available.
Footnotes are separated from body text so quoted legal wording is not polluted
by amendment annotations; footnotes are preserved per page, never discarded.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field, asdict
from pathlib import Path

FOOTNOTE_CUE = re.compile(
    r"Amendment\)|Amendment Act|w\.e\.f\.|w\.r\.e\.f\.|ibid|Constitution \(|notifn|Gazette|Order|s\.\s*\d+|Act,\s*\d{4}"
)


@dataclass
class PageRecord:
    page: int                      # 1-based PDF page index
    body: str                      # body text (footnotes removed), "\n" line endings
    footnotes: list[str] = field(default_factory=list)  # raw footnote lines, in order
    raw: str = ""                  # complete page text as extracted
    ocr: bool = False

    def to_dict(self) -> dict:
        return asdict(self)


def split_footnotes(text: str) -> tuple[str, list[str]]:
    """Split a page's text into (body, footnote_lines).

    Footnote numbering restarts at 1 on each page, so the footnote block starts at the first
    line beginning ``1.`` whose first two lines carry amendment-style cues.
    """
    lines = text.split("\n")
    for i, line in enumerate(lines):
        if re.match(r"^\*{1,5}\s+[A-Z]", line) and FOOTNOTE_CUE.search(" ".join(lines[i:i + 3])):
            return "\n".join(lines[:i]), [l for l in lines[i:] if l.strip()]  # asterisk-style footnotes
        if re.match(r"^1\.\s", line):
            probe = " ".join(lines[i:i + 2])
            if FOOTNOTE_CUE.search(probe):
                return "\n".join(lines[:i]), [l for l in lines[i:] if l.strip()]
    return text, []


def _norm(t: str) -> str:
    t = t.replace("\r\n", "\n").replace("\r", "\n").replace("\x0c", "").replace("\u00a0", " ")
    # PDFium emits U+FFFE for the hyphen glyph in compounds such as "Vice-President" / "two-thirds";
    # a private-use star (U+F02A) is the footnote asterisk.
    return t.replace("\ufffe", "-").replace("\uf02a", "*")


def _pages_pymupdf(path: Path) -> list[str]:
    try:
        import pymupdf as fitz  # current import name
    except ImportError:  # older releases
        import fitz

    with fitz.open(path) as doc:
        return [page.get_text("text") for page in doc]


def _pages_pypdfium2(path: Path) -> list[str]:
    import pypdfium2 as pdfium

    pdf = pdfium.PdfDocument(str(path))
    try:
        return [pdf[i].get_textpage().get_text_range() for i in range(len(pdf))]
    finally:
        pdf.close()


def _ocr_page(path: Path, page_no: int) -> str:
    """OCR one page with Tesseract (pytesseract if installed, else the CLI). Raises if unavailable."""
    import os, shutil, subprocess, tempfile
    import pypdfium2 as pdfium

    pdf = pdfium.PdfDocument(str(path))
    try:
        img = pdf[page_no - 1].render(scale=3.0).to_pil().convert("L")
    finally:
        pdf.close()
    cmd = os.getenv("TESSERACT_CMD") or shutil.which("tesseract") or r"C:\Program Files\Tesseract-OCR\tesseract.exe"
    if not Path(cmd).exists() and not shutil.which(cmd):
        raise RuntimeError("Tesseract is not installed (set TESSERACT_CMD or add it to PATH)")
    with tempfile.TemporaryDirectory() as d:
        png = Path(d) / "p.png"
        img.save(png)
        out = subprocess.run([cmd, str(png), "stdout", "-l", "eng", "--psm", "4"], capture_output=True, text=True, timeout=180)
    if out.returncode != 0:
        raise RuntimeError(out.stderr[:200])
    return out.stdout


def _ocr_cached(path: Path, page_no: int, cache_dir: Path | None) -> str:
    """OCR with an on-disk cache keyed by file hash, so a scanned PDF is OCR'd only once."""
    import hashlib, json
    if cache_dir is None:
        return _ocr_page(path, page_no)
    h = hashlib.sha256(path.read_bytes()).hexdigest()
    cf = cache_dir / f"{h}.json"
    cache = json.loads(cf.read_text("utf-8")) if cf.exists() else {}
    if str(page_no) not in cache:
        cache[str(page_no)] = _ocr_page(path, page_no)
        cache_dir.mkdir(parents=True, exist_ok=True)
        cf.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")
    return cache[str(page_no)]


def extract_pdf(path: str | Path, backend: str = "auto", ocr_min_chars: int = 25, ocr_cache: Path | None = None) -> tuple[list[PageRecord], str]:
    """Return (pages, backend_used)."""
    path = Path(path)
    order = {"auto": ["pypdfium2", "pymupdf"], "pymupdf": ["pymupdf"], "pypdfium2": ["pypdfium2"]}[backend]
    errors: list[str] = []
    raw_pages, used = None, ""
    for name in order:
        try:
            raw_pages = (_pages_pymupdf if name == "pymupdf" else _pages_pypdfium2)(path)
            used = name
            break
        except Exception as exc:  # backend missing or failed
            errors.append(f"{name}: {type(exc).__name__}: {exc}")
    if raw_pages is None:
        raise RuntimeError("No PDF backend could read the file. " + " | ".join(errors))

    pages: list[PageRecord] = []
    for i, raw in enumerate(raw_pages, start=1):
        text, ocr = _norm(raw), False
        if len(text.strip()) < ocr_min_chars:
            try:
                text, ocr = _norm(_ocr_cached(path, i, ocr_cache)), True
            except Exception:
                pass  # leave the (empty) text; ingestion reports pages with no text
        body, notes = split_footnotes(text)
        pages.append(PageRecord(page=i, body=body, footnotes=notes, raw=text, ocr=ocr))
    return pages, used
