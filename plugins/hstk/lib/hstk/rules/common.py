"""Helpers shared by the rule modules."""
from __future__ import annotations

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
    """Retired terms found in text (NFC, case-folded substring match), in profile order."""
    folded = nfc(text).casefold()
    return [t for t in terms if t and nfc(t).casefold() in folded]


def absent_patterns_in(text: str, patterns) -> list[str]:
    """Absent-document patterns (regex, NFC, case-insensitive) that match text, in profile order."""
    return [p for p in patterns if p and re.search(nfc(p), nfc(text), re.IGNORECASE)]
