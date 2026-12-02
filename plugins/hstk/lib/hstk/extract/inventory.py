"""File inventory: which sheet numbers have a DXF / PDF, and stray temp directories."""
from __future__ import annotations

import re
from pathlib import Path

from hstk.contracts import Fact, Locator

EXTRACTOR = "inventory@0.1.0"


def _by_sheet(root: Path, pattern: str, number_re: re.Pattern[str]) -> dict[int, str]:
    found: dict[int, str] = {}
    if not pattern:
        return found
    for p in sorted(root.glob(pattern)):
        if not p.is_file():
            continue
        m = number_re.match(p.name)
        if not m:
            continue
        found.setdefault(int(m.group(1)), p.relative_to(root).as_posix())
    return found


def extract_inventory(profile) -> list[Fact]:
    root = Path(profile.root)
    number_re = re.compile(profile.sheet_number_regex)
    dxfs = _by_sheet(root, profile.sheet_dxf_glob, number_re)
    pdfs = _by_sheet(root, profile.sheet_pdf_glob, number_re)
    facts: list[Fact] = []
    for n in sorted(set(dxfs) | set(pdfs)):
        doc = dxfs.get(n) or pdfs[n]
        facts.append(
            Fact(
                fact_id=f"sheet_file:{doc}:{n}",
                kind="sheet_file",
                locator=Locator(document=doc, sheet=n),
                value={"sheet": n, "dxf": dxfs.get(n), "pdf": pdfs.get(n)},
                extractor=EXTRACTOR,
            )
        )
    names = set(profile.temp_dir_names)
    for p in sorted(root.rglob("*")):
        if p.is_dir() and p.name in names:
            rel = p.relative_to(root).as_posix()
            facts.append(
                Fact(
                    fact_id=f"temp_dir:{rel}:{rel}",
                    kind="temp_dir",
                    locator=Locator(document=rel),
                    value={"path": rel},
                    extractor=EXTRACTOR,
                )
            )
    return sorted(facts, key=lambda f: f.fact_id)
