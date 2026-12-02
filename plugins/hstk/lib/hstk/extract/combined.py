"""Combined drawing set: entity counts per cell, and DWG round-trip through ODA File Converter."""
from __future__ import annotations

import os
import subprocess
import tempfile
from collections import Counter
from pathlib import Path

import ezdxf
from ezdxf import bbox

from hstk.contracts import Fact, Locator
from hstk.extract.inventory import discover_sheets

EXTRACTOR = "combined@0.1.0"
DEFAULT_ODA = r"C:\Program Files\ODA\ODAFileConverter\ODAFileConverter.exe"


def _fact(kind: str, doc: str, sheet: int | None, key: str, value: dict) -> Fact:
    return Fact(fact_id=f"{kind}:{doc}:{key}", kind=kind, locator=Locator(document=doc, sheet=sheet),
                value=value, extractor=EXTRACTOR)


def _converter() -> Path | None:
    for cand in (os.environ.get("HSTK_ODA"), DEFAULT_ODA):
        if cand and Path(cand).is_file():
            return Path(cand)
    return None


def _roundtrip(profile, doc_types: Counter) -> dict:
    exe = _converter()
    if exe is None:
        return {"available": False, "by_type_equal": None}
    src = Path(profile.root) / profile.combined.dwg
    try:
        with tempfile.TemporaryDirectory(prefix="hstk_oda_") as tmp:
            tin, tout = Path(tmp) / "in", Path(tmp) / "out"
            tin.mkdir()
            tout.mkdir()
            (tin / src.name).write_bytes(src.read_bytes())
            subprocess.run([str(exe), str(tin), str(tout), "ACAD2018", "DXF", "0", "1", "*.DWG"],
                           check=True, capture_output=True, timeout=300)
            out = next(tout.glob("*.dxf"))
            back = Counter(e.dxftype() for e in ezdxf.readfile(str(out)).modelspace())
        return {"available": True, "by_type_equal": back == doc_types}
    except Exception as e:  # converter failure is reported, never raised
        return {"available": True, "by_type_equal": None, "error": str(e)}


def extract_combined(profile) -> list[Fact]:
    comb = profile.combined
    if comb is None:
        return []
    root = Path(profile.root)
    msp = ezdxf.readfile(str(root / comb.dxf)).modelspace()
    sheets = discover_sheets(profile)
    cells = {n: comb.origin(n) for n in range(1, max(sheets, default=0) + 1)}
    in_cell: Counter[int] = Counter()
    types: Counter[str] = Counter()
    total = unassigned = no_extent = 0
    for e in msp:
        total += 1
        types[e.dxftype()] += 1
        box = bbox.extents([e])
        if not box.has_data:
            no_extent += 1
            continue
        cx, cy = box.center.x, box.center.y
        for n, (ox, oy) in cells.items():
            if (ox <= cx < ox + comb.cell_dx
                    and oy - comb.cell_y_margin <= cy < oy + comb.cell_dy - comb.cell_y_margin):
                in_cell[n] += 1
                break
        else:
            unassigned += 1
    facts = [_fact("combined_cell", comb.dxf, n, str(n), {"sheet": n, "total": in_cell[n]})
             for n, sf in sheets.items() if sf.dxf]
    facts.append(_fact("combined_total", comb.dxf, None, "combined_total",
                       {"total": total, "unassigned": unassigned, "no_extent": no_extent}))
    if comb.dwg:
        facts.append(_fact("dwg_roundtrip", comb.dwg, None, "dwg_roundtrip", _roundtrip(profile, types)))
    return sorted(facts, key=lambda f: f.fact_id)
