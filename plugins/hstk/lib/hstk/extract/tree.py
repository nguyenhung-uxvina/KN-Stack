"""Product-tree JSON (schema wx_v1) -> facts. Never raises: problems become one tree_error fact."""
from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path
from typing import Any

from hstk.contracts import Fact, Locator

EXTRACTOR = "tree@0.1.0"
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
    slots = Counter(f.value["sheet"] for f in facts if f.kind == "tree_sheet")
    dups = sorted(s for s, c in slots.items() if c > 1)
    if dups:
        raise _SchemaError("trùng số tờ (slot) trong cây: " + ", ".join(str(s) for s in dups))
    try:
        code_re = re.compile(profile.code_regex) if profile.code_regex else None
    except re.error as e:
        raise _SchemaError(f"code_regex không hợp lệ: {e}") from e
    codes = sorted({m.group(0) for s in _strings(data) for m in code_re.finditer(s)}) if code_re else []
    facts.extend(_fact(doc, "tree_code", c, {"code": c}) for c in codes)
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
    try:
        return _build(profile, data, doc)
    except (_SchemaError, TypeError, AttributeError, KeyError) as e:
        return err(f"Sai sơ đồ wx_v1: {e}")
