"""Bill-of-materials rows drawn on the BOM sheet (table area given by profile.bom_table_y_range)."""
from __future__ import annotations

import bisect
from pathlib import Path

import ezdxf
from ezdxf import bbox

from hstk.contracts import Fact, Locator
from hstk.extract.dxf_sheet import find_frame, _rel, text_of

EXTRACTOR = "bom@0.2.0"


def _rule_lines(msp, y_lo: float, y_hi: float):
    """Horizontal and vertical LINEs of the table area: ([y of row lines], [(x, y_min, y_max) of column lines]).

    Row lines are horizontal lines at least half as long as the longest one in the area (the full-width rules of
    the table); y values closer than 0.5 % of the area height are one line."""
    hs, vs = [], []
    for e in msp.query("LINE"):
        a, b = e.dxf.start, e.dxf.end
        if abs(a.y - b.y) < 1e-6 and y_lo <= a.y <= y_hi:
            hs.append((float(a.y), abs(float(b.x - a.x))))
        elif abs(a.x - b.x) < 1e-6:
            lo, hi = sorted((float(a.y), float(b.y)))
            if hi > y_lo and lo < y_hi:
                vs.append((float(a.x), lo, hi))
    if not hs:
        return [], vs
    longest = max(length for _, length in hs)
    ys: list[float] = []
    for y in sorted(y for y, length in hs if length >= 0.5 * longest):
        if not ys or y - ys[-1] > 0.005 * (y_hi - y_lo):
            ys.append(y)
    return ys, vs


def _rows_by_rules(cells, ys, vs) -> list[list[tuple]]:
    """Rows between consecutive row lines; inside a row, texts of one column (between column lines crossing the
    row) are one cell, read top to bottom. A text belongs to the band holding the centre of its box."""
    bands: dict[int, list[tuple]] = {}
    for c in cells:
        bands.setdefault(bisect.bisect_left(ys, c[4]), []).append(c)
    rows = []
    for k in sorted(bands, reverse=True):  # top row first
        lo = ys[k - 1] if k > 0 else float("-inf")
        hi = ys[k] if k < len(ys) else float("inf")
        mid = (lo + hi) / 2 if k not in (0, len(ys)) else (bands[k][0][4])
        cols = sorted({x for x, a, b in vs if a <= mid <= b})
        by_col: dict[int, list[tuple]] = {}
        for c in bands[k]:
            by_col.setdefault(bisect.bisect_right(cols, c[1]), []).append(c)
        row = []
        for col in sorted(by_col):
            texts = sorted(by_col[col], key=lambda c: (-c[0], c[1]))
            row.append((texts[0][0], texts[0][1], " ".join(t[2] for t in texts), texts[0][3]))
        rows.append(row)
    return rows


def extract_bom(profile, dxf_path: Path, sheet: int) -> list[Fact]:
    """Rows of the bill table. When the table area has at least two full-width row lines, a row is the band
    between two of them (a cell written over several text lines stays one cell); otherwise texts whose y differ
    by less than 1 mm on paper make one row. A row with one cell not starting with a digit (section title) is
    dropped."""
    rng = profile.bom_table_y_range
    if rng is None:
        return []
    try:
        msp = ezdxf.readfile(str(dxf_path)).modelspace()
    except Exception:  # unreadable sheet is already reported by extract_sheet
        return []
    frame, problem = find_frame(profile, msp)
    if frame is None or problem is not None:
        return []
    extmin, extmax, _, upm = frame
    height = extmax.y - extmin.y
    cells = []  # (y_mm, x, text, handle, y_centre in drawing units)
    for e in msp.query("MTEXT TEXT"):
        plain, _, pt = text_of(e)
        rel = (pt.y - extmin.y) / height
        text = " ".join(plain.split())
        if rng[0] <= rel <= rng[1] and text:
            box = bbox.extents([e])
            yc = float(box.center.y) if box.has_data else float(pt.y)
            cells.append((float(pt.y) / upm, float(pt.x), text, e.dxf.handle, yc))
    ys, vs = _rule_lines(msp, extmin.y + rng[0] * height, extmin.y + rng[1] * height)
    if len(ys) >= 2:
        kept = _rows_by_rules(cells, ys, vs)
    else:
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
