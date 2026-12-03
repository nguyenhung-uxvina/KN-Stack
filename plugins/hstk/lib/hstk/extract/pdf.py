"""PDF facts: first-page size of each per-sheet PDF; combined PDF page count and pixel comparison."""
from __future__ import annotations

from pathlib import Path

import pymupdf as fitz

from hstk.contracts import Fact, Locator
from hstk.extract.errors import describe
from hstk.extract.inventory import discover_sheets

EXTRACTOR = "pdf@0.1.0"
_PT_TO_MM = 25.4 / 72.0


def _samples(pdf: Path, page: int, dpi: int):
    with fitz.open(pdf) as doc:
        pix = doc[page].get_pixmap(dpi=dpi)
        return pix.width, pix.height, bytes(pix.samples)


def pages_equal(pdf_a: Path, page_a: int, pdf_b: Path, page_b: int, dpi: int = 60) -> bool:
    """Render both (0-based) pages at dpi and compare raw samples; different sizes -> False."""
    wa, ha, sa = _samples(Path(pdf_a), page_a, dpi)
    wb, hb, sb = _samples(Path(pdf_b), page_b, dpi)
    return (wa, ha) == (wb, hb) and sa == sb


def _fact(kind: str, doc: str, sheet: int | None, key: str, value: dict, quality: str = "CLEAN") -> Fact:
    return Fact(fact_id=f"{kind}:{doc}:{key}", kind=kind, locator=Locator(document=doc, sheet=sheet),
                value=value, extractor=EXTRACTOR, quality=quality)


def extract_pdf_pages(profile) -> list[Fact]:
    root = Path(profile.root)
    facts: list[Fact] = []
    sheet_pdfs: list[tuple[int, Path | None]] = []  # every discovered sheet, ascending; None = no PDF
    for n, sf in discover_sheets(profile).items():
        sheet_pdfs.append((n, root / sf.pdf if sf.pdf else None))
        if not sf.pdf:
            continue
        path = root / sf.pdf
        try:
            with fitz.open(path) as doc:
                rect = doc[0].rect
                facts.append(_fact("pdf_page", sf.pdf, n, str(n), {
                    "sheet": n, "width_mm": round(rect.width * _PT_TO_MM),
                    "height_mm": round(rect.height * _PT_TO_MM), "pages": doc.page_count}))
        except Exception as e:  # unreadable PDF: report, never raise
            facts.append(_fact("pdf_page", sf.pdf, n, str(n),
                               {"sheet": n, "error": describe(e, root)}, quality="UNREADABLE"))
    comb = profile.combined
    if comb is None:
        return facts
    cpath = root / comb.pdf
    if not cpath.is_file():
        facts.append(_fact("combined_pdf", comb.pdf, None, "combined_pdf",
                           {"pages": 0, "mismatch_pages": [], "missing": True}))
        return facts
    sheet_pdfs.sort(key=lambda t: t[0])  # page k of the combined PDF belongs to the k-th sheet
    try:
        with fitz.open(cpath) as doc:
            pages = doc.page_count
        mismatch = [k for k in range(1, min(pages, len(sheet_pdfs)) + 1)
                    if sheet_pdfs[k - 1][1] is None or not pages_equal(cpath, k - 1, sheet_pdfs[k - 1][1], 0)]
    except Exception as e:  # unreadable combined (or sheet) PDF: report, never raise
        facts.append(_fact("combined_pdf", comb.pdf, None, "combined_pdf",
                           {"pages": 0, "mismatch_pages": [], "error": describe(e, root)},
                           quality="UNREADABLE"))
        return facts
    facts.append(_fact("combined_pdf", comb.pdf, None, "combined_pdf",
                       {"pages": pages, "mismatch_pages": mismatch}))
    return facts
