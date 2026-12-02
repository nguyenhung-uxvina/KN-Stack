"""Group B rules: bill-of-materials table against the product tree."""
from __future__ import annotations

from hstk.contracts import Clause, Fact
from hstk.engine import RuleContext, Violation, rule

V = "0.1.0"


def _present(item: str, cells: list[str]) -> bool:
    """Item equals a cell, or is a substring of the cells joined by ' | '."""
    return item in cells or item in " | ".join(cells)


def _needed(row: Fact) -> list[tuple[str, str]]:
    v = row.value
    items = [("tên", v["name"])]
    if v["code"] is not None:
        items.append(("ký hiệu", v["code"]))
    items.extend(("số lượng", q) for q in v["qty"])
    if v["note"] is not None:
        items.append(("chú thích", v["note"]))
    if v["position"] is not None:
        items.append(("vị trí", v["position"]))
    return items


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
            cells = d[i].value["cells"]
            missing = [f"{label} «{item}»" for label, item in _needed(t[i]) if not _present(item, cells)]
            if missing:
                yield Violation(f"Tờ {n}: dòng bảng kê {i + 1} thiếu so với cây: " + "; ".join(missing) + ".",
                                [d[i], t[i]])
