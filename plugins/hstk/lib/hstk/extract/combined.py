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
import re

from hstk.extract.dxf_sheet import has_extent, print_frame_match
from hstk.extract.errors import describe, scrub
from hstk.extract.inventory import discover_sheets

EXTRACTOR = "combined@0.2.0"
DEFAULT_ODA = r"C:\Program Files\ODA\ODAFileConverter\ODAFileConverter.exe"


def _fact(kind: str, doc: str, sheet: int | None, key: str, value: dict, quality: str = "CLEAN") -> Fact:
    return Fact(fact_id=f"{kind}:{doc}:{key}", kind=kind, locator=Locator(document=doc, sheet=sheet),
                value=value, extractor=EXTRACTOR, quality=quality)


def _converter() -> Path | None:
    for cand in (os.environ.get("HSTK_ODA"), DEFAULT_ODA):
        if not cand:
            continue
        c = Path(cand)
        if c.is_dir():
            c = c / "ODAFileConverter.exe"
        if c.is_file():
            return c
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
                           check=True, capture_output=True, timeout=300, stdin=subprocess.DEVNULL)
            out = next(tout.glob("*.dxf"), None)
            if out is None:
                return {"available": True, "by_type_equal": None, "error": "bộ chuyển không tạo ra tệp DXF"}
            back = Counter(e.dxftype() for e in ezdxf.readfile(str(out)).modelspace())
        return {"available": True, "by_type_equal": back == doc_types}
    except subprocess.CalledProcessError as e:
        tail = (e.stderr or b"").decode("utf-8", "replace").strip()[-300:]
        return {"available": True, "by_type_equal": None,
                "error": f"bộ chuyển thoát với mã {e.returncode}: {scrub(tail, profile.root)}"}
    except Exception as e:  # converter failure is reported, never raised
        return {"available": True, "by_type_equal": None, "error": describe(e, profile.root)}


def frame_cells(profile, msp) -> dict[int, tuple[float, float, float, float]]:
    """Layout «frames»: sheet number -> (xmin, ymin, xmax, ymax) of its print-frame INSERT in the combined DXF
    (declared title blocks excluded; a block naming its paper wins, then the first in drawing order)."""
    rx = re.compile(profile.combined.frame_name_regex)
    found: dict[int, list[tuple[bool, tuple[float, float, float, float]]]] = {}
    for ins in msp.query("INSERT"):
        m = rx.match(ins.dxf.name)
        if not m:
            continue
        is_frame, token = print_frame_match(profile, ins.dxf.name[m.end():])
        box = bbox.extents([ins])
        if is_frame and box.has_data:
            found.setdefault(int(m.group(1)), []).append(
                (token is None, (float(box.extmin.x), float(box.extmin.y), float(box.extmax.x), float(box.extmax.y))))
    # as on a sheet: a block naming its paper wins; then the first in drawing order
    return {n: min(c, key=lambda t: t[0])[1] for n, c in found.items()}


def _grid_cell(comb, cells: dict, cx: float, cy: float) -> int | None:
    for n, (ox, oy) in cells.items():
        if (ox <= cx < ox + comb.cell_dx
                and oy - comb.cell_y_margin <= cy < oy + comb.cell_dy - comb.cell_y_margin):
            return n
    return None


def _frame_cell(cells: dict, cx: float, cy: float) -> int | None:
    inside = [(n, (b[2] - b[0]) * (b[3] - b[1])) for n, b in cells.items()
              if b[0] <= cx <= b[2] and b[1] <= cy <= b[3]]
    return min(inside, key=lambda t: (t[1], t[0]))[0] if inside else None


def extract_combined(profile) -> list[Fact]:
    comb = profile.combined
    if comb is None:
        return []
    root = Path(profile.root)
    try:
        msp = ezdxf.readfile(str(root / comb.dxf)).modelspace()
    except Exception as e:  # missing or corrupt combined DXF: report, never raise
        return [_fact("combined_total", comb.dxf, None, "combined_total",
                      {"error": describe(e, root)}, quality="UNREADABLE")]
    sheets = discover_sheets(profile)
    if comb.layout == "frames":
        cells = frame_cells(profile, msp)
        locate = _frame_cell
    else:
        cells = {n: comb.origin(n) for n in range(1, max(sheets, default=0) + 1)}
        locate = lambda c, x, y: _grid_cell(comb, c, x, y)  # noqa: E731
    in_cell: Counter[int] = Counter()
    types: Counter[str] = Counter()
    total = unassigned = no_extent = 0
    for e in msp:
        total += 1
        types[e.dxftype()] += 1
        if not has_extent(e):
            no_extent += 1
            continue
        box = bbox.extents([e])
        n = locate(cells, float(box.center.x), float(box.center.y))
        if n is None:
            unassigned += 1
        else:
            in_cell[n] += 1
    facts = [_fact("combined_cell", comb.dxf, n, str(n), {"sheet": n, "total": in_cell[n]})
             for n, sf in sheets.items() if sf.dxf and n in cells]
    facts.append(_fact("combined_total", comb.dxf, None, "combined_total",
                       {"total": total, "unassigned": unassigned, "no_extent": no_extent}))
    if comb.dwg:
        facts.append(_fact("dwg_roundtrip", comb.dwg, None, "dwg_roundtrip", _roundtrip(profile, types)))
    return sorted(facts, key=lambda f: f.fact_id)
