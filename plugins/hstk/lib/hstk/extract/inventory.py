"""File inventory: which sheet numbers have a DXF / PDF, and stray temp directories."""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

from hstk.contracts import Fact, Locator

EXTRACTOR = "inventory@0.1.0"


@dataclass
class SheetFiles:
    dxf: str | None = None  # first file by sorted path
    pdf: str | None = None
    dxf_duplicates: list[str] = field(default_factory=list)
    pdf_duplicates: list[str] = field(default_factory=list)


def _group(root: Path, pattern: str, number_re: re.Pattern[str]) -> dict[int, list[str]]:
    found: dict[int, list[str]] = {}
    if not pattern:
        return found
    for p in sorted(root.glob(pattern)):
        m = number_re.match(p.name) if p.is_file() else None
        if m:
            found.setdefault(int(m.group(1)), []).append(p.relative_to(root).as_posix())
    return found


def discover_sheets(profile) -> dict[int, SheetFiles]:
    """Sheet number -> files; extra files with the same number are recorded as duplicates."""
    root = Path(profile.root)
    number_re = re.compile(profile.sheet_number_regex)
    dxfs = _group(root, profile.sheet_dxf_glob, number_re)
    pdfs = _group(root, profile.sheet_pdf_glob, number_re)
    out: dict[int, SheetFiles] = {}
    for n in sorted(set(dxfs) | set(pdfs)):
        d, p = dxfs.get(n, []), pdfs.get(n, [])
        out[n] = SheetFiles(d[0] if d else None, p[0] if p else None, d[1:], p[1:])
    return out


def extract_inventory(profile) -> list[Fact]:
    root = Path(profile.root)
    facts: list[Fact] = []
    for n, sf in discover_sheets(profile).items():
        doc = sf.dxf or sf.pdf
        facts.append(
            Fact(
                fact_id=f"sheet_file:{doc}:{n}",
                kind="sheet_file",
                locator=Locator(document=doc, sheet=n),
                value={"sheet": n, "dxf": sf.dxf, "pdf": sf.pdf},
                extractor=EXTRACTOR,
            )
        )
        files = []
        if sf.dxf_duplicates:
            files += [sf.dxf, *sf.dxf_duplicates]
        if sf.pdf_duplicates:
            files += [sf.pdf, *sf.pdf_duplicates]
        if files:
            facts.append(
                Fact(
                    fact_id=f"duplicate_sheet:{doc}:{n}",
                    kind="duplicate_sheet",
                    locator=Locator(document=doc, sheet=n),
                    value={"sheet": n, "files": sorted(files)},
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
