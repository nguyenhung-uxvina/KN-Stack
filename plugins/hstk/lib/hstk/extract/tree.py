"""Product-tree JSON (schema wx_v1 or wx_v2) -> facts. Never raises: problems become one tree_error fact.

wx_v1: sheets listed per unit (`slot_bk`, `ban_ve_lap.cac_to`, `ban_ve_chi_tiet_rieng[].slot`).
wx_v2: one flat sheet list `danh_sach_to[]` (slot, ma, ten, kho_giay, to, tong_so_to, loai); units in
`don_vi_co_bang_ke[]` carry their bill rows and find their bill sheet as the `loai = BK` sheet of the same code.
"""
from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path
from typing import Any

from hstk.contracts import Fact, Locator

EXTRACTOR = "tree@0.2.0"
_ROOT_KEY = "don_vi_co_bang_ke"


class _SchemaError(Exception):
    pass


def _fact(doc: str, kind: str, key: str, value: dict[str, Any], *, sheet: int | None = None,
          quality: str = "CLEAN") -> Fact:
    return Fact(fact_id=f"{kind}:{doc}:{key}", kind=kind, locator=Locator(document=doc, sheet=sheet),
                value=value, extractor=EXTRACTOR, quality=quality)


def _need(entry: Any, where: str, *keys: str) -> None:
    if not isinstance(entry, dict):
        raise _SchemaError(f"{where} không phải đối tượng")
    for k in keys:
        if k not in entry:
            raise _SchemaError(f"{where} thiếu khoá {k}")


def _strings(node: Any):
    if isinstance(node, str):
        yield node
    elif isinstance(node, dict):
        for v in node.values():
            yield from _strings(v)
    elif isinstance(node, list):
        for v in node:
            yield from _strings(v)


def _position(v: Any) -> str | None:
    if isinstance(v, bool) or v is None:
        return None
    if isinstance(v, int):
        return f"{v:02d}"
    return str(v)


def _two(v: Any) -> str:
    if v == 0 or v is None:
        return "-"
    return f"{v:02d}" if isinstance(v, int) and not isinstance(v, bool) else str(v)


def _qty(q: Any) -> list[str]:
    if isinstance(q, bool) or q is None:
        return []
    if isinstance(q, int):
        return [f"{q:02d}"]
    if isinstance(q, dict):
        return [_two(v) for v in q.values()]
    return [str(q)]


def _sheet_fact(doc, sheet, code, name, paper, no, total, doc_type) -> Fact:
    return _fact(doc, "tree_sheet", str(sheet), {
        "sheet": sheet, "code": code, "name": name, "paper": paper,
        "sheet_no": no, "sheet_total": total, "doc_type": doc_type}, sheet=sheet)


def _build(profile, data: Any, doc: str) -> list[Fact]:
    _need(data, "cây", _ROOT_KEY)
    facts: list[Fact] = []
    cat = data.get("danh_muc_bang_ke")
    if cat is not None:
        _need(cat, "danh_muc_bang_ke", "slot", "ma", "ten", "kho_giay")
        facts.append(_sheet_fact(doc, cat["slot"], cat["ma"], cat["ten"], cat["kho_giay"], 1, 1, "DK"))
    if not isinstance(data[_ROOT_KEY], list):
        raise _SchemaError(f"khoá {_ROOT_KEY} không phải danh sách")
    for i, unit in enumerate(data[_ROOT_KEY]):
        where = f"{_ROOT_KEY}[{i}]"
        _need(unit, where, "slot_bk", "ma", "ten", "bang_ke_dong")
        slot = unit["slot_bk"]
        facts.append(_sheet_fact(doc, slot, unit["ma"], unit["ten"], unit.get("kho_giay", "A4"), 1, 1, "BK"))
        for j, row in enumerate(unit["bang_ke_dong"]):
            _need(row, f"{where}.bang_ke_dong[{j}]", "ten")
            facts.append(_fact(doc, "tree_bom_row", f"{slot}.{j:03d}", {
                "bom_sheet": slot, "index": j, "position": _position(row.get("vi_tri")),
                "code": row.get("ma") or None, "name": row["ten"], "qty": _qty(row.get("so_luong")),
                "note": row.get("chu_thich") or None}, sheet=slot))
        bl = unit.get("ban_ve_lap")
        if bl is not None:
            _need(bl, f"{where}.ban_ve_lap", "cac_to")
            for k, e in enumerate(bl["cac_to"]):
                w = f"{where}.ban_ve_lap.cac_to[{k}]"
                _need(e, w, "slot", "ten_to", "kho_giay", "to", "tong_so_to")
                code = e.get("ma", bl.get("ma"))
                if code is None:
                    raise _SchemaError(f"{w} thiếu khoá ma")
                facts.append(_sheet_fact(doc, e["slot"], code, e["ten_to"], e["kho_giay"],
                                         e["to"], e["tong_so_to"], "BL"))
    for i, e in enumerate(data.get("ban_ve_chi_tiet_rieng") or []):
        _need(e, f"ban_ve_chi_tiet_rieng[{i}]", "slot", "ma", "ten", "kho_giay")
        facts.append(_sheet_fact(doc, e["slot"], e["ma"], e["ten"], e["kho_giay"], 1, 1, "CT"))
    _check_slots(facts)
    facts.extend(_codes(profile, data, doc))
    return facts


_V2_KEYS = ("danh_sach_to", "don_vi_co_bang_ke")
_V2_CODE_SECTIONS = ("danh_sach_to", "don_vi_co_bang_ke", "ban_ve_chi_tiet_rieng")  # never bang_doi_ma: old codes


def _codes(profile, node: Any, doc: str) -> list[Fact]:
    try:
        code_re = re.compile(profile.code_regex) if profile.code_regex else None
    except re.error as e:
        raise _SchemaError(f"code_regex không hợp lệ: {e}") from e
    codes = sorted({m.group(0) for s in _strings(node) for m in code_re.finditer(s)}) if code_re else []
    return [_fact(doc, "tree_code", c, {"code": c}) for c in codes]


def _check_slots(facts: list[Fact]) -> None:
    slots = Counter(f.value["sheet"] for f in facts if f.kind == "tree_sheet")
    dups = sorted(s for s, c in slots.items() if c > 1)
    if dups:
        raise _SchemaError("trùng số tờ (slot) trong cây: " + ", ".join(str(s) for s in dups))


def _build_v2(profile, data: Any, doc: str) -> list[Fact]:
    _need(data, "cây", *_V2_KEYS)
    for key in _V2_KEYS:
        if not isinstance(data[key], list):
            raise _SchemaError(f"khoá {key} không phải danh sách")
    facts: list[Fact] = []
    bom_slot: dict[str, int] = {}
    for i, t in enumerate(data["danh_sach_to"]):
        _need(t, f"danh_sach_to[{i}]", "slot", "ma", "ten", "kho_giay", "to", "tong_so_to", "loai")
        facts.append(_sheet_fact(doc, t["slot"], t["ma"], t["ten"], t["kho_giay"], t["to"], t["tong_so_to"],
                                 t["loai"]))
        if t["loai"] == "BK":
            if t["ma"] in bom_slot:
                raise _SchemaError(f"hai tờ bảng kê (loai BK) cùng mã {t['ma']}")
            bom_slot[t["ma"]] = t["slot"]
    _check_slots(facts)
    for i, unit in enumerate(data["don_vi_co_bang_ke"]):
        where = f"don_vi_co_bang_ke[{i}]"
        _need(unit, where, "ma", "bang_ke_dong")
        slot = bom_slot.get(unit["ma"])
        if slot is None:
            raise _SchemaError(f"{where}: không có tờ bảng kê (loai BK) mã {unit['ma']} trong danh_sach_to")
        if not isinstance(unit["bang_ke_dong"], list):
            raise _SchemaError(f"{where}.bang_ke_dong không phải danh sách")
        for j, row in enumerate(unit["bang_ke_dong"]):
            _need(row, f"{where}.bang_ke_dong[{j}]", "ten")
            facts.append(_fact(doc, "tree_bom_row", f"{slot}.{j:03d}", {
                "bom_sheet": slot, "index": j, "position": _position(row.get("vi_tri")),
                "code": row.get("ma") or None, "name": row["ten"], "qty": _qty(row.get("so_luong")),
                "note": row.get("chu_thich") or None}, sheet=slot))
    facts.extend(_codes(profile, {k: data.get(k) for k in _V2_CODE_SECTIONS}, doc))
    return facts


def extract_tree(profile) -> list[Fact]:
    doc = profile.tree_json or ""

    def err(reason: str) -> list[Fact]:
        return [_fact(doc, "tree_error", "tree", {"reason": reason}, quality="UNREADABLE")]

    if not profile.tree_json:
        return err("Chưa khai tệp cây sản phẩm (tree_json).")
    path = Path(profile.root) / profile.tree_json
    if not path.is_file():
        return err(f"Không có tệp cây sản phẩm: {profile.tree_json}")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        return err(f"Không đọc được JSON cây sản phẩm: {e}")
    schema = getattr(profile, "tree_schema", "wx_v1")
    build = _build_v2 if schema == "wx_v2" else _build
    try:
        return build(profile, data, doc)
    except (_SchemaError, TypeError, AttributeError, KeyError) as e:
        hint = " (cây có khoá danh_sach_to: khai tree_schema = wx_v2)" if (
            schema == "wx_v1" and isinstance(data, dict) and "danh_sach_to" in data) else ""
        return err(f"Sai sơ đồ {schema}: {e}{hint}")
