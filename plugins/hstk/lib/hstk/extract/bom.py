"""Bill-of-materials rows drawn on the BOM sheet (table area given by profile.bom_table_y_range)."""
from __future__ import annotations

from pathlib import Path

import ezdxf

from hstk.contracts import Fact, Locator
from hstk.extract.dxf_sheet import _find_frame, _rel, _text_of

EXTRACTOR = "bom@0.1.0"


def extract_bom(profile, dxf_path: Path, sheet: int) -> list[Fact]:
    rng = profile.bom_table_y_range
    if rng is None:
        return []
    try:
        msp = ezdxf.readfile(str(dxf_path)).modelspace()
    except Exception:  # unreadable sheet is already reported by extract_sheet
        return []
    frame, problem = _find_frame(profile, msp)
    if frame is None or problem is not None:
        return []
    extmin, extmax, _, upm = frame
    height = extmax.y - extmin.y
    cells = []  # (y_mm, x, text, handle)
    for e in msp.query("MTEXT TEXT"):
        plain, _, pt = _text_of(e)
        rel = (pt.y - extmin.y) / height
        text = " ".join(plain.split())
        if rng[0] <= rel <= rng[1] and text:
            cells.append((float(pt.y) / upm, float(pt.x), text, e.dxf.handle))
    cells.sort(key=lambda c: (-c[0], c[1]))
    rows: list[list[tuple]] = []
    for c in cells:
        if rows and abs(rows[-1][0][0] - c[0]) < 1.0:
            rows[-1].append(c)
        else:
            rows.append([c])
    kept = [sorted(r, key=lambda c: c[1]) for r in rows]
    kept = [r for r in kept if not (len(r) == 1 and not ("0" <= r[0][2][0] <= "9"))]
    doc = _rel(profile, dxf_path)
    return [
        Fact(fact_id=f"bom_row:{doc}:row{i:03d}", kind="bom_row",
             locator=Locator(document=doc, sheet=sheet, handle=r[0][3]),
             value={"index": i, "cells": [c[2] for c in r]}, extractor=EXTRACTOR)
        for i, r in enumerate(kept)
    ]
