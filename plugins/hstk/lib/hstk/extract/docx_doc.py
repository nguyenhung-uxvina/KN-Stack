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

EXTRACTOR = "docx_doc@0.2.1"

_W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
_MC = "{http://schemas.openxmlformats.org/markup-compatibility/2006}"
_SUFFIXES = "BV|ĐK|ĐS|TM|HS|TH|DS|PM|TT"
_PART_NAME = re.compile(r"^word/(header|footer)\d*\.xml$")

_P, _TBL, _TXBX_CONTENT = _W + "p", _W + "tbl", _W + "txbxContent"
_SPACE_TAGS = {_W + "br", _W + "cr"}  # a line break reads as one space; w:tab is a tab (see _collect)


def _fact(kind: str, doc: str, key: str, value: dict, paragraph: int | None = None,
          quality: str = "CLEAN") -> Fact:
    return Fact(fact_id=f"{kind}:{doc}:{key}", kind=kind, locator=Locator(document=doc, paragraph=paragraph),
                value=value, extractor=EXTRACTOR, quality=quality)


def file_fact(entry, *, exists: bool, pdf_exists: bool | None, pdf_pages: int | None,
              paragraphs: int, error: str | None = None, pdf_error: str | None = None) -> Fact:
    value = {"doc_type": entry.doc_type, "role": entry.role, "docx": entry.docx, "pdf": entry.pdf,
             "pdf_pages": pdf_pages, "paragraphs": paragraphs, "exists": exists, "pdf_exists": pdf_exists,
             "pdf_error": pdf_error}
    if error is not None:
        value["error"] = error
    return _fact("doc_file", entry.docx, f"{entry.doc_type}:{entry.role}", value,
                 quality="UNREADABLE" if error is not None else "CLEAN")


def _is_file(path: Path) -> tuple[bool, BaseException | None]:
    """is_file that never raises: an OSError (permission, bad path) counts as 'not present'."""
    try:
        return path.is_file(), None
    except OSError as exc:
        return False, exc


def _pdf_info(root: Path, entry) -> tuple[bool | None, int | None, str | None]:
    """(pdf_exists, pdf_pages, pdf_error); pdf_error is set when the PDF cannot be probed or opened."""
    if not entry.pdf:
        return None, None, None
    present, exc = _is_file(root / entry.pdf)
    if exc is not None:
        return False, None, describe(exc, root)
    if not present:
        return False, None, None
    try:
        with fitz.open(root / entry.pdf) as doc:
            return True, doc.page_count, None
    except Exception as exc:
        return True, None, describe(exc, root)


def unreadable_file(profile, entry, exc: BaseException) -> Fact:
    root = Path(profile.root)
    present, _ = _is_file(root / entry.docx)
    pdf_exists, pdf_pages, pdf_error = _pdf_info(root, entry)
    return file_fact(entry, exists=present, pdf_exists=pdf_exists, pdf_pages=pdf_pages, paragraphs=0,
                     error=describe(exc, root), pdf_error=pdf_error)


# Never entered: deleted text, moved-away text, mc:Fallback, and property elements.
_SKIP = {_W + x for x in ("del", "moveFrom", "pPr", "rPr", "tblPr", "tblGrid", "trPr", "tcPr", "sectPr",
                          "tblPrEx", "sdtPr", "sdtEndPr")} | {_MC + "Fallback"}


class ParagraphRef:
    """One numbered paragraph: its element, the zip member holding it, and its text segments.

    segments are (text, w:t element or None) in reading order; None marks a tab or a space made by a break."""

    def __init__(self, n: int, member: str, element: ET.Element, segments: list[tuple[str, ET.Element | None]]):
        self.n, self.member, self.element, self.segments = n, member, element, segments

    @property
    def raw(self) -> str:
        return "".join(text for text, _ in self.segments)


class _Reader:
    """Numbers paragraphs in reading order and collects (n, part, container, raw text)."""

    def __init__(self, parse=ET.fromstring) -> None:
        self.n = 0
        self.container = "body"
        self.member = "word/document.xml"
        self.parse = parse
        self.rows: list[tuple[int, str, str, str]] = []
        self.refs: list[ParagraphRef] = []
        self.roots: dict[str, ET.Element] = {}

    def blocks(self, parent: ET.Element, part: str) -> None:
        """Any element that is not a paragraph or skipped is a transparent container (w:sdt at block, row
        or cell level, w:customXml, w:smartTag, w:ins, w:moveTo...); mc:AlternateContent walks Choice only."""
        for child in parent:
            tag = child.tag
            if tag in _SKIP:
                continue
            if tag == _P:
                self.paragraph(child, part)
            elif tag == _MC + "AlternateContent":
                for choice in (c for c in child if c.tag == _MC + "Choice"):
                    self.blocks(choice, part)
            else:
                self.blocks(child, "table" if tag == _TBL and part == "body" else part)

    def paragraph(self, p: ET.Element, part: str) -> None:
        n = self.n
        self.n += 1
        pieces: list[tuple[str, ET.Element | None]] = []
        boxes: list[ET.Element] = []
        self._collect(p, pieces, boxes)
        self.rows.append((n, part, self.container, "".join(text for text, _ in pieces)))
        self.refs.append(ParagraphRef(n, self.member, p, pieces))
        for box in boxes:
            self.blocks(box, "textbox")

    def _collect(self, el: ET.Element, pieces: list[tuple[str, ET.Element | None]],
                 boxes: list[ET.Element]) -> None:
        for child in el:
            tag = child.tag
            if tag in _SKIP:
                continue
            if tag == _TXBX_CONTENT:
                boxes.append(child)
            elif tag == _W + "t":
                pieces.append((child.text or "", child))
            elif tag == _W + "tab":
                pieces.append((chr(9), None))  # a tab stays a tab so that the symbol separator check can see it
            elif tag in _SPACE_TAGS:
                pieces.append((" ", None))
            elif tag == _W + "noBreakHyphen":
                pieces.append(("-", None))
            else:
                self._collect(child, pieces, boxes)


def read_paragraphs(path: Path, parse=ET.fromstring) -> _Reader:
    """Walk the .docx in the extractor's own order. parse turns member bytes into an element tree (the seeding
    tool passes lxml's parser to keep namespace prefixes when it writes a member back)."""
    with zipfile.ZipFile(path) as zf:
        names = set(zf.namelist())
        if "word/document.xml" not in names:
            raise ValueError("thiếu word/document.xml trong tệp .docx")
        reader = _Reader(parse)
        root = parse(zf.read("word/document.xml"))
        reader.roots["word/document.xml"] = root
        body = root.find(_W + "body")
        if body is None:
            raise ValueError("word/document.xml không có phần thân w:body")
        reader.blocks(body, "body")
        for kind in ("header", "footer"):
            for name in sorted(x for x in names if (m := _PART_NAME.match(x)) and m.group(1) == kind):
                reader.container, reader.member = kind, name
                reader.roots[name] = parse(zf.read(name))
                reader.blocks(reader.roots[name], kind)
        return reader


def _read_parts(path: Path) -> list[tuple[int, str, str, str]]:
    return read_paragraphs(path).rows


def symbol_pattern(profile):
    if not profile.industry_code or not profile.product_symbol:
        return None
    return re.compile(
        r"(?<![0-9A-Za-zÀ-ỹ])" + re.escape(profile.industry_code) + r"\." + re.escape(profile.product_symbol)
        + r"(?P<groups>(?:\.[0-9A-ZĐ\-]+)*)(?P<sep>[ \u00a0\t]+)(?P<suffix>" + _SUFFIXES + r")"
        + r"(?![0-9A-Za-zÀ-ỹ])")


def extract_document(profile, entry) -> list[Fact]:
    root = Path(profile.root)
    # Compiled outside the per-file try: the profile validator rejects bad regexes; if one still fails it
    # raises, and extract_all records one UNREADABLE fact instead of blaming the file.
    code_re = re.compile(profile.code_regex) if profile.code_regex else None
    symbol_re = symbol_pattern(profile)
    present, probe_exc = _is_file(root / entry.docx)
    pdf_exists, pdf_pages, pdf_error = _pdf_info(root, entry)
    if probe_exc is not None or not present:
        error = describe(probe_exc, root) if probe_exc is not None else "không thấy tệp"
        return [file_fact(entry, exists=False, pdf_exists=pdf_exists, pdf_pages=pdf_pages, paragraphs=0,
                          error=error, pdf_error=pdf_error)]
    try:
        rows = _read_parts(root / entry.docx)
        facts: list[Fact] = []
        for n, part, container, raw in rows:
            raw = nfc(raw)
            text = " ".join(raw.split())
            if not text:
                continue
            base = {"doc_type": entry.doc_type, "role": entry.role}
            facts.append(_fact("doc_para", entry.docx, f"p{n:05d}",
                               {**base, "text": text, "part": part, "container": container}, n))
            if code_re:
                for k, m in enumerate(code_re.finditer(text)):
                    facts.append(_fact("doc_code", entry.docx, f"p{n:05d}#{k}", {**base, "code": m.group(0)}, n))
            if symbol_re:
                for k, m in enumerate(symbol_re.finditer(raw)):
                    code = raw[m.start():m.start("sep")]
                    facts.append(_fact("doc_symbol", entry.docx, f"p{n:05d}#{k}", {
                        **base, "symbol": m.group(0), "code": code, "groups": m.group("groups"),
                        "sep": m.group("sep"), "doc_suffix": m.group("suffix")}, n))
        facts.append(file_fact(entry, exists=True, pdf_exists=pdf_exists, pdf_pages=pdf_pages,
                               paragraphs=len(rows), pdf_error=pdf_error))
        return facts
    except Exception as exc:  # corrupt, locked, truncated: one UNREADABLE fact, never a crash
        return [unreadable_file(profile, entry, exc)]
