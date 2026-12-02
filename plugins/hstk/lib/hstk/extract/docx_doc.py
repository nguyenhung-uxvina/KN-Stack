"""Word facts: doc_file, doc_para, doc_code, doc_symbol from the .docx files declared in the profile.

One pass over word/document.xml, then word/header*.xml, then word/footer*.xml, with xml.etree only.
Text boxes are found by descendant search (mc:Choice and legacy VML alike); mc:Fallback is never read.
"""
from __future__ import annotations

import re
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

import pymupdf as fitz

from hstk.contracts import Fact, Locator
from hstk.extract.errors import describe
from hstk.text import nfc

EXTRACTOR = "docx_doc@0.2.0"

_W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
_MC = "{http://schemas.openxmlformats.org/markup-compatibility/2006}"
_SUFFIXES = "BV|ĐK|ĐS|TM|HS|TH|DS|PM|TT"
_PART_NAME = re.compile(r"^word/(header|footer)\d*\.xml$")

_P, _TBL, _TR, _TC = _W + "p", _W + "tbl", _W + "tr", _W + "tc"
_SDT, _SDT_CONTENT, _INS = _W + "sdt", _W + "sdtContent", _W + "ins"
_TXBX_CONTENT, _DEL, _FALLBACK = _W + "txbxContent", _W + "del", _MC + "Fallback"
_SPACE_TAGS = {_W + "tab", _W + "br", _W + "cr"}


def _fact(kind: str, doc: str, key: str, value: dict, paragraph: int | None = None,
          quality: str = "CLEAN") -> Fact:
    return Fact(fact_id=f"{kind}:{doc}:{key}", kind=kind, locator=Locator(document=doc, paragraph=paragraph),
                value=value, extractor=EXTRACTOR, quality=quality)


def file_fact(entry, *, exists: bool, pdf_exists: bool | None, pdf_pages: int | None,
              paragraphs: int, error: str | None = None) -> Fact:
    value = {"doc_type": entry.doc_type, "role": entry.role, "docx": entry.docx, "pdf": entry.pdf,
             "pdf_pages": pdf_pages, "paragraphs": paragraphs, "exists": exists, "pdf_exists": pdf_exists}
    if error is not None:
        value["error"] = error
    return _fact("doc_file", entry.docx, f"{entry.doc_type}:{entry.role}", value,
                 quality="UNREADABLE" if error is not None else "CLEAN")


def unreadable_file(profile, entry, exc: BaseException) -> Fact:
    root = Path(profile.root)
    return file_fact(entry, exists=(root / entry.docx).is_file(), pdf_exists=_pdf_exists(root, entry),
                     pdf_pages=None, paragraphs=0, error=describe(exc, root))


def _pdf_exists(root: Path, entry) -> bool | None:
    return None if not entry.pdf else (root / entry.pdf).is_file()


def _pdf_pages(root: Path, entry) -> int | None:
    if not entry.pdf or not (root / entry.pdf).is_file():
        return None
    try:
        with fitz.open(root / entry.pdf) as doc:
            return doc.page_count
    except Exception:
        return None


class _Reader:
    """Numbers paragraphs in reading order and collects (n, part, raw text)."""

    def __init__(self) -> None:
        self.n = 0
        self.rows: list[tuple[int, str, str]] = []

    def blocks(self, parent: ET.Element, part: str) -> None:
        for child in parent:
            if child.tag == _P:
                self.paragraph(child, part)
            elif child.tag == _TBL:
                cell_part = "table" if part == "body" else part
                for tr in (c for c in child if c.tag == _TR):
                    for tc in (c for c in tr if c.tag == _TC):
                        self.blocks(tc, cell_part)
            elif child.tag == _SDT:
                for content in (c for c in child if c.tag == _SDT_CONTENT):
                    self.blocks(content, part)
            elif child.tag == _INS:
                self.blocks(child, part)

    def paragraph(self, p: ET.Element, part: str) -> None:
        n = self.n
        self.n += 1
        pieces: list[str] = []
        boxes: list[ET.Element] = []
        self._collect(p, pieces, boxes)
        self.rows.append((n, part, "".join(pieces)))
        for box in boxes:
            self.blocks(box, "textbox")

    def _collect(self, el: ET.Element, pieces: list[str], boxes: list[ET.Element]) -> None:
        for child in el:
            tag = child.tag
            if tag == _FALLBACK or tag == _DEL:
                continue
            if tag == _TXBX_CONTENT:
                boxes.append(child)
            elif tag == _W + "t":
                pieces.append(child.text or "")
            elif tag in _SPACE_TAGS:
                pieces.append(" ")
            elif tag == _W + "noBreakHyphen":
                pieces.append("-")
            else:
                self._collect(child, pieces, boxes)


def _read_parts(path: Path) -> list[tuple[int, str, str]]:
    with zipfile.ZipFile(path) as zf:
        names = set(zf.namelist())
        if "word/document.xml" not in names:
            raise ValueError("thiếu word/document.xml trong tệp .docx")
        reader = _Reader()
        body = ET.fromstring(zf.read("word/document.xml")).find(_W + "body")
        if body is None:
            raise ValueError("word/document.xml không có phần thân w:body")
        reader.blocks(body, "body")
        for kind in ("header", "footer"):
            for name in sorted(x for x in names if (m := _PART_NAME.match(x)) and m.group(1) == kind):
                reader.blocks(ET.fromstring(zf.read(name)), kind)
        return reader.rows


def _symbol_pattern(profile):
    if not profile.industry_code or not profile.product_symbol:
        return None
    return re.compile(
        re.escape(profile.industry_code) + r"\." + re.escape(profile.product_symbol)
        + r"(?P<groups>(?:\.[0-9A-ZĐ\-]+)*)(?P<sep>[  \t]+)(?P<suffix>" + _SUFFIXES + r")"
        + r"(?![0-9A-Za-zÀ-ỹ])")


def extract_document(profile, entry) -> list[Fact]:
    root = Path(profile.root)
    path = root / entry.docx
    pdf_exists = _pdf_exists(root, entry)
    if not path.is_file():
        return [file_fact(entry, exists=False, pdf_exists=pdf_exists, pdf_pages=_pdf_pages(root, entry),
                          paragraphs=0, error="không thấy tệp")]
    try:
        rows = _read_parts(path)
        code_re = re.compile(profile.code_regex) if profile.code_regex else None
        symbol_re = _symbol_pattern(profile)
        facts: list[Fact] = []
        for n, part, raw in rows:
            raw = nfc(raw)
            text = " ".join(raw.split())
            if not text:
                continue
            base = {"doc_type": entry.doc_type, "role": entry.role}
            facts.append(_fact("doc_para", entry.docx, f"p{n:05d}", {**base, "text": text, "part": part}, n))
            if code_re:
                for k, m in enumerate(code_re.finditer(text)):
                    facts.append(_fact("doc_code", entry.docx, f"p{n:05d}#{k}", {**base, "code": m.group(0)}, n))
            if symbol_re:
                for k, m in enumerate(symbol_re.finditer(raw)):
                    code = raw[m.start():m.start("sep")]
                    facts.append(_fact("doc_symbol", entry.docx, f"p{n:05d}#{k}", {
                        **base, "symbol": m.group(0), "code": code, "groups": m.group("groups"),
                        "sep": m.group("sep"), "doc_suffix": m.group("suffix")}, n))
        facts.append(file_fact(entry, exists=True, pdf_exists=pdf_exists, pdf_pages=_pdf_pages(root, entry),
                               paragraphs=len(rows)))
        return facts
    except Exception as exc:  # corrupt, locked, truncated: one UNREADABLE fact, never a crash
        return [unreadable_file(profile, entry, exc)]
