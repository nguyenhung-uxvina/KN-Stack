"""Group B rules: bill-of-materials table against the product tree."""
from __future__ import annotations

from hstk.contracts import Clause, Fact
from hstk.engine import RuleContext, Violation, rule
from hstk.text import nfc

V = "0.1.0"


def _norm(s: str) -> str:
    return " ".join(nfc(s).split())


def _take(cells: list[str], pred) -> bool:
    """Consume the first cell satisfying pred; False when none is left."""
    for i, c in enumerate(cells):
        if pred(c):
            del cells[i]
            return True
    return False


def _is_code(cell: str, code: str) -> bool:
    """Cell equals the code, or starts with it followed by whitespace (document-type suffix)."""
    return cell == code or (cell.startswith(code) and cell[len(code)].isspace())


def _missing(tree: Fact, drawn_cells: list[str]) -> list[str]:
    """Items of the tree row not found in the drawn row. Position, code and quantities each consume
    one cell (position first), so a cell never satisfies two items; name and note are substring matches."""
    v = tree.value
    cells = [_norm(c) for c in drawn_cells]
    joined = " | ".join(cells)
    out = []
    if v["position"] is not None and not _take(cells, lambda c, p=_norm(v["position"]): c == p):
        out.append(f"vị trí «{v['position']}»")
    if v["code"] is not None and not _take(cells, lambda c, k=_norm(v["code"]): _is_code(c, k)):
        out.append(f"ký hiệu «{v['code']}»")
    for q in v["qty"]:
        if not _take(cells, lambda c, q=_norm(q): c == q):
            out.append(f"số lượng «{q}»")
    if _norm(v["name"]) not in joined:
        out.append(f"tên «{v['name']}»")
    if v["note"] is not None and _norm(v["note"]) not in joined:
        out.append(f"chú thích «{v['note']}»")
    return out


@rule("BOM_ROW_MATCH_TREE", V)
def bom_row_match_tree(ctx: RuleContext, clause: Clause):
    drawn: dict[int, dict[int, Fact]] = {}
    tree: dict[int, dict[int, Fact]] = {}
    for f in ctx.facts("bom_row"):
        drawn.setdefault(f.locator.sheet, {})[f.value["index"]] = f
    for f in ctx.facts("tree_bom_row"):
        tree.setdefault(f.value["bom_sheet"], {})[f.value["index"]] = f
    for n in sorted(set(drawn) | set(tree)):
        d, t = drawn.get(n, {}), tree.get(n, {})
        if len(d) != len(t):
            yield Violation(f"Tờ {n}: số dòng bảng kê khác cây (bản vẽ {len(d)}, cây {len(t)}).",
                            [*d.values(), *t.values()])
        for i in sorted(set(d) & set(t)):
            missing = _missing(t[i], d[i].value["cells"])
            if missing:
                yield Violation(f"Tờ {n}: dòng bảng kê {i + 1} thiếu so với cây: " + "; ".join(missing) + ".",
                                [d[i], t[i]])
