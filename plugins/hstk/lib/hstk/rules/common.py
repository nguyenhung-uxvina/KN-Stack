"""Helpers shared by the rule modules."""
from __future__ import annotations

from hstk.contracts import Fact
from hstk.engine import RuleContext


def sheet_facts(ctx: RuleContext, kind: str) -> list[Fact]:
    """Facts of a kind from the drawing sheets only (reference documents excluded)."""
    return [f for f in ctx.facts(kind) if not f.value.get("reference")]


def where(f: Fact) -> str:
    """Place of a fact: «Tờ n» for a sheet, the file for a reference document."""
    n = f.locator.sheet
    return f"Tờ {n}" if n is not None else f"Tài liệu tham khảo {f.locator.document}"
