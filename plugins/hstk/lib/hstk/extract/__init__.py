"""Fact extraction. extract_all runs every extractor available so far."""
from __future__ import annotations

import re
from pathlib import Path

from hstk.contracts import Fact
from hstk.extract.dxf_sheet import extract_sheet
from hstk.extract.inventory import extract_inventory


def extract_all(profile) -> list[Fact]:
    root = Path(profile.root)
    number_re = re.compile(profile.sheet_number_regex)
    facts = extract_inventory(profile)
    sheets = []
    for p in sorted(root.glob(profile.sheet_dxf_glob)):
        m = number_re.match(p.name)
        if p.is_file() and m:
            sheets.append((int(m.group(1)), p))
    for n, p in sorted(sheets):
        facts.extend(extract_sheet(profile, p, n))
    return sorted(facts, key=lambda f: f.fact_id)
