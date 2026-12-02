"""Per-sheet DXF facts: frame, title block, texts, references, line styles, entity counts."""
from __future__ import annotations

import re
from collections import Counter
from pathlib import Path
from typing import Any

import ezdxf
from ezdxf import bbox

from hstk.contracts import Fact, Locator
from hstk.extract.errors import describe
from hstk.text import nfc

EXTRACTOR = "dxf_sheet@0.1.0"
_LINE_TYPES = {"LINE", "LWPOLYLINE", "POLYLINE", "ARC", "CIRCLE", "SPLINE", "ELLIPSE"}
_INT = re.compile(r"^\d+$")


def has_extent(entity) -> bool:
    """True when ezdxf can compute a bounding box for the entity."""
    return bool(bbox.extents([entity]).has_data)


def _rel(profile, dxf_path: Path) -> str:
    root = Path(profile.root).resolve()
    try:
        return Path(dxf_path).resolve().relative_to(root).as_posix()
    except ValueError:
        return Path(dxf_path).as_posix()


def _fact(kind: str, doc: str, sheet: int, key: str, value: dict[str, Any], *,
          handle: str | None = None, unit: str | None = None, quality: str = "CLEAN") -> Fact:
    return Fact(
        fact_id=f"{kind}:{doc}:{key}",
        kind=kind,
        locator=Locator(document=doc, sheet=sheet, handle=handle),
        value=value,
        unit=unit,
        extractor=EXTRACTOR,
        quality=quality,
    )


SHEET_REF_CODE_GAP = 40  # max characters between the end of a code and the «tờ n/m» that follows it


def _token(profile, name: str) -> str | None:
    """Paper key found as a whole token at the end of the block name, else None."""
    for key in profile.paper_sizes:
        if re.search(rf"(?:^|[\s_\-])({re.escape(key)})$", name, re.IGNORECASE):
            return key
    return None


def _close(a: float, b: float) -> bool:
    return abs(a - b) <= 0.01 * b


def find_frame(profile, msp):
    """Return ((extmin, extmax, paper, upm), None) or (None, (quality, value)); (None, None) if no frame block."""
    for ins in msp.query("INSERT"):
        name = ins.dxf.name
        if not name.startswith(profile.frame_block_prefix):
            continue
        box = bbox.extents([ins])
        if not box.has_data:
            continue
        w = float(box.extmax.x - box.extmin.x)
        h = float(box.extmax.y - box.extmin.y)
        info = {"block": name, "width": w, "height": h}
        if w <= 0 or h <= 0:
            return None, ("UNRECOGNIZED_FRAME", info)
        long_, short = max(w, h), min(w, h)
        upm = profile.units_per_mm

        def fits(key: str) -> bool:
            pw, ph = profile.paper_sizes[key]
            return _close(long_, max(pw, ph) * upm) and _close(short, min(pw, ph) * upm)

        token = _token(profile, name)
        if upm:
            if token:
                paper = token if fits(token) else None
            else:
                matches = [k for k in profile.paper_sizes if fits(k)]
                paper = matches[0] if len(matches) == 1 else None
            if paper is None:
                return None, ("AMBIGUOUS_PAPER", info)
            return (box.extmin, box.extmax, paper, float(upm)), None
        if not token:
            return None, ("AMBIGUOUS_PAPER", info)
        pw, ph = profile.paper_sizes[token]
        sx, sy = long_ / max(pw, ph), short / min(pw, ph)
        if not _close(sx, sy):
            return None, ("UNRECOGNIZED_FRAME", info)
        return (box.extmin, box.extmax, token, float(sx)), None
    return None, None


def text_of(e) -> tuple[str, float, Any]:
    if e.dxftype() == "MTEXT":
        return nfc(e.plain_text()), float(e.dxf.char_height), e.dxf.insert
    return nfc(e.dxf.text), float(e.dxf.height), e.dxf.insert


def in_title_block(profile, pt, extmin, extmax) -> bool:
    w = extmax.x - extmin.x
    h = extmax.y - extmin.y
    reg = profile.title_block_region
    if (pt.y - extmin.y) / h > reg["y_max"]:
        return False
    if w > h:  # landscape: the title block is only the right part
        return (pt.x - extmin.x) / w >= reg["x_min_landscape"]
    return True


def _dash_mm(doc, linetype: str, ltscale: float, upm: float) -> float | None:
    if linetype.upper() in ("CONTINUOUS", "BYLAYER", "BYBLOCK") or linetype not in doc.linetypes:
        return None
    dashes = [t.value for t in doc.linetypes.get(linetype).pattern_tags.tags if t.code == 49 and t.value > 0]
    if not dashes:
        return None
    return max(dashes) * ltscale / upm


def unreadable_frame(profile, dxf_path: Path, sheet: int | None, exc: BaseException) -> Fact:
    """The single fact reported for a sheet DXF that could not be processed."""
    return _fact("frame", _rel(profile, dxf_path), sheet, "frame",
                 {"error": describe(exc, profile.root)}, quality="UNREADABLE")


def extract_sheet(profile, dxf_path: Path, sheet: int) -> list[Fact]:
    doc_id = _rel(profile, dxf_path)
    try:
        doc = ezdxf.readfile(str(dxf_path))
    except Exception as e:  # unreadable file: report, never raise
        return [unreadable_frame(profile, dxf_path, sheet, e)]
    msp = doc.modelspace()
    frame, problem = find_frame(profile, msp)
    if problem is not None:
        return [_fact("frame", doc_id, sheet, "frame", problem[1], quality=problem[0])]
    if frame is None:
        return [_fact("frame", doc_id, sheet, "frame", {}, quality="MISSING_FRAME")]
    extmin, extmax, paper, upm = frame
    facts = [_fact("frame", doc_id, sheet, "frame", {
        "paper": paper, "landscape": bool((extmax.x - extmin.x) > (extmax.y - extmin.y)),
        "units_per_mm": upm})]

    code_re = re.compile(profile.code_regex)
    ref_re = re.compile(profile.sheet_ref_regex, re.IGNORECASE)
    tb_texts = []  # (plain, height_mm, point, dxftype)
    for e in msp.query("MTEXT TEXT"):
        plain, height, pt = text_of(e)
        inside = in_title_block(profile, pt, extmin, extmax)
        h = e.dxf.handle
        facts.append(_fact("text", doc_id, sheet, h,
                           {"text": plain, "height_mm": height / upm, "in_title_block": inside},
                           handle=h, unit="mm"))
        if inside:
            tb_texts.append((plain, height / upm, pt, e.dxftype()))
            continue
        for k, m in enumerate(code_re.finditer(plain)):
            facts.append(_fact("code_ref", doc_id, sheet, h if k == 0 else f"{h}#{k}",
                               {"code": m.group(0)}, handle=h))
        code_spans = [(c.start(), c.end(), c.group(0)) for c in code_re.finditer(plain)] if profile.code_regex else []
        for k, m in enumerate(ref_re.finditer(plain)):
            near = [c for c in code_spans if c[1] <= m.start() and m.start() - c[1] <= SHEET_REF_CODE_GAP]
            of = m.group(2) if len(m.groups()) >= 2 else None
            facts.append(_fact("sheet_ref", doc_id, sheet, h if k == 0 else f"{h}#{k}",
                               {"sheet": int(m.group(1)), "of": int(of) if of else None,
                                "code": near[-1][2] if near else None}, handle=h))

    code, code_text = None, None
    for plain, _, _, _ in sorted(tb_texts, key=lambda t: (t[2].y, t[2].x)):
        m = code_re.search(plain)
        if m:
            code, code_text = m.group(0), " ".join(plain.split())
            break
    name, name_h = "", 0.0
    if tb_texts:
        top = max(tb_texts, key=lambda t: t[1])
        name, name_h = " ".join(top[0].split()), top[1]
    ints = sorted((t for t in tb_texts if _INT.match(t[0].strip())), key=lambda t: t[2].x)[-2:]
    sheet_no = sheet_total = None
    if len(ints) == 2:
        sheet_no, sheet_total = int(ints[0][0]), int(ints[1][0])
    facts.append(_fact("title_block", doc_id, sheet, "title_block", {
        "code": code, "code_text": code_text, "name": name, "sheet_no": sheet_no, "sheet_total": sheet_total,
        "name_height_mm": name_h,
        "texts": [" ".join(t[0].split()) for t in sorted(tb_texts, key=lambda t: (-t[2].y, t[2].x))]},
        unit="mm"))

    listed = {ls.layer for ls in profile.line_styles}
    header_scale = float(doc.header.get("$LTSCALE", 1.0) or 1.0)
    groups: dict[str, Counter] = {}  # layer -> Counter[(linetype, dash_mm rounded to 0.01 | None)]
    counts: Counter[str] = Counter()
    with_extent = 0
    for e in msp:
        counts[e.dxftype()] += 1
        with_extent += has_extent(e)
        if e.dxftype() in _LINE_TYPES and e.dxf.layer in listed:
            lt = e.dxf.linetype
            if lt.upper() == "BYLAYER":
                lt = doc.layers.get(e.dxf.layer).dxf.linetype if e.dxf.layer in doc.layers else "CONTINUOUS"
            dash = _dash_mm(doc, lt, float(e.dxf.ltscale) * header_scale, upm)
            groups.setdefault(e.dxf.layer, Counter())[(lt, None if dash is None else round(dash, 2))] += 1
    for layer in sorted(groups):
        ordered = sorted(groups[layer].items(),
                         key=lambda kv: (-kv[1], kv[0][0], kv[0][1] is not None, kv[0][1] or 0.0))
        for k, ((lt, dash), n) in enumerate(ordered):
            facts.append(_fact("line_style", doc_id, sheet, f"{layer}#{k}", {
                "layer": layer, "linetype": lt, "dash_mm": dash, "count": n}))
    facts.append(_fact("entity_count", doc_id, sheet, "entity_count",
                       {"total": sum(counts.values()), "with_extent": with_extent, "by_type": dict(sorted(counts.items()))}))
    return facts
