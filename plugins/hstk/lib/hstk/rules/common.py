"""Helpers shared by the rule modules."""
from __future__ import annotations

import bisect
import re

from hstk.contracts import Fact
from hstk.engine import RuleContext
from hstk.text import nfc


def sheet_facts(ctx: RuleContext, kind: str) -> list[Fact]:
    """Facts of a kind from the drawing sheets only (reference documents excluded)."""
    return [f for f in ctx.facts(kind) if not f.value.get("reference")]


def where(f: Fact) -> str:
    """Place of a fact: «Tờ n» for a sheet, the file for a reference document."""
    n = f.locator.sheet
    return f"Tờ {n}" if n is not None else f"Tài liệu tham khảo {f.locator.document}"


def code_known(code: str, known: set[str]) -> bool:
    """A code is known when it is in the tree, or its variant suffix «-n» cut off leaves a code in the tree."""
    base = re.sub(r"-\d+$", "", code)
    return code in known or (base != code and base in known)


def retired_terms_in(text: str, terms) -> list[str]:
    """Retired terms found in text (NFC, case-folded substring match), in profile order, each listed once."""
    folded = nfc(text).casefold()
    return [t for t in dict.fromkeys(terms) if t and nfc(t).casefold() in folded]


def absent_patterns_in(text: str, patterns) -> list[str]:
    """Absent-document patterns (regex, NFC, case-insensitive) that match text, in profile order, each once."""
    return [p for p in dict.fromkeys(patterns) if p and re.search(nfc(p), nfc(text), re.IGNORECASE)]


SNIPPET_WIDTH = 60
_PART_LABELS = {"body": "thân", "table": "bảng", "textbox": "khung chữ", "header": "đầu trang", "footer": "chân trang"}


def snippet(text: str, start: int | None = None, end: int | None = None, width: int = SNIPPET_WIDTH) -> str:
    """At most `width` characters of text with runs of whitespace collapsed, centred on text[start:end] (the start
    of the paragraph when there is no match), «…» on each side where text was cut."""
    chars: list[str] = []
    origin: list[int] = []  # raw index of each collapsed character
    for i, ch in enumerate(text):
        if ch.isspace():
            if chars and chars[-1] != " ":
                chars.append(" ")
                origin.append(i)
        else:
            chars.append(ch)
            origin.append(i)
    if chars and chars[-1] == " ":
        chars.pop()
        origin.pop()
    flat = "".join(chars)
    if start is None or end is None or not flat:
        lo = 0
    else:
        a = min(bisect.bisect_left(origin, start), len(flat) - 1)
        b = max(a, min(bisect.bisect_left(origin, end), len(flat)) - 1)
        lo = max(0, min((a + b) // 2 - width // 2, len(flat) - width))
    hi = min(len(flat), lo + width)
    return ("…" if lo > 0 else "") + flat[lo:hi] + ("…" if hi < len(flat) else "")


def part_label(para: Fact) -> str:
    """«thân», «bảng», «khung chữ», «đầu trang» or «chân trang» (a table or text box inside a header or footer
    says so) for a doc_para fact."""
    part, container = para.value.get("part", "body"), para.value.get("container", "body")
    label = _PART_LABELS.get(part, str(part))
    if part in ("table", "textbox") and container in ("header", "footer"):
        label += f" trong {_PART_LABELS[container]}"
    return label


def _found_in(text: str, match) -> tuple[int, int] | None:
    if match is None:
        return None
    if isinstance(match, re.Pattern):
        m = match.search(text)
    else:
        needle = " ".join(nfc(str(match)).split())
        m = re.search(re.escape(needle), text, re.IGNORECASE) if needle else None
    return m.span() if m else None


def doc_place(doc: str, para: Fact | None, n: int | None, match=None, *, with_doc: bool = True) -> str:
    """Where a finding in a Word document is: «<tệp>, <phần>, đoạn n («<đoạn trích ≤ 60 ký tự>»)».

    para is the doc_para fact of the paragraph (None when unknown: then no part and no snippet), n its number
    (reading order from 0), match the literal (case-insensitive) or compiled regex the snippet is centred on
    (the paragraph start when absent or not found). with_doc=False leaves the file out."""
    head = [doc] if with_doc else []
    if para is not None:
        head.append(part_label(para))
    head.append(f"đoạn {n}")
    place = ", ".join(head)
    if para is None:
        return place
    text = para.value["text"]
    span = _found_in(text, match)
    return f"{place} («{snippet(text, *(span or (None, None)))}»)"
