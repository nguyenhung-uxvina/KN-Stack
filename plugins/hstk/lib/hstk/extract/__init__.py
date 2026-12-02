"""Fact extraction. extract_all runs every extractor available so far."""
from __future__ import annotations

from pathlib import Path

from hstk.contracts import Fact
from hstk.extract.dxf_sheet import extract_sheet
from hstk.extract.inventory import discover_sheets, extract_inventory


def extract_all(profile) -> list[Fact]:
    root = Path(profile.root)
    facts = extract_inventory(profile)
    for n, sf in discover_sheets(profile).items():
        if sf.dxf:
            facts.extend(extract_sheet(profile, root / sf.dxf, n))
    return sorted(facts, key=lambda f: f.fact_id)
