"""Fact extraction. extract_all runs every extractor available so far."""
from __future__ import annotations

from pathlib import Path

from hstk.contracts import Fact
from hstk.extract.bom import extract_bom
from hstk.extract.combined import extract_combined
from hstk.extract.dxf_sheet import extract_sheet
from hstk.extract.inventory import discover_sheets, extract_inventory
from hstk.extract.pdf import extract_pdf_pages
from hstk.extract.tree import extract_tree


def extract_all(profile) -> list[Fact]:
    root = Path(profile.root)
    facts = extract_inventory(profile)
    tree = extract_tree(profile)
    facts.extend(tree)
    bom_sheets = {f.value["sheet"] for f in tree if f.kind == "tree_sheet" and f.value["doc_type"] == "BK"}
    for n, sf in discover_sheets(profile).items():
        if sf.dxf:
            facts.extend(extract_sheet(profile, root / sf.dxf, n))
            if n in bom_sheets:
                facts.extend(extract_bom(profile, root / sf.dxf, n))
    facts.extend(extract_pdf_pages(profile))
    facts.extend(extract_combined(profile))
    return sorted(facts, key=lambda f: f.fact_id)
