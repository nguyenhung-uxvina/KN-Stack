#!/usr/bin/env python3
"""Count the interface registry and the integration-debt register of a project.

Reads <HS>/00_Phuong_phap/ICD.md and So_no_tich_hop.md (formats: helix-sync.md)
and prints the numbers a gate needs. With --gate, checks that gate's criteria:

  G1  G1-j every pair of disciplines has a stated interface or "Không có"
      G1-k no open CAO debt
  G2  G2-k no critical interface left "Chưa định"
      G2-l no open CAO debt
  G3  G3-h every critical interface "Chốt"
      G3-m at least 80% of interfaces "Chốt"
      G3-n no open CAO debt, fewer than 5 open items
  GR  GR-h all interfaces "Chốt"
      GR-i no open debt

Exit code 0 = no errors, 1 = a criterion failed or a file is malformed.
Standard library only.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
import unicodedata
from pathlib import Path

ICD_COLS = ("id", "ben_a", "ben_b", "loai", "thong_so", "toi_han", "trang_thai", "chu", "gia_dinh", "han_kiem")
DEBT_COLS = ("id", "mo_ta", "muc", "chu", "ngay_mo", "han", "nguon", "trang_thai")
EMPTY = {"", "-", "—", "–"}
FROZEN_MIN = 0.8
OPEN_MAX_G3 = 5


def norm(text: str) -> str:
    """Lower-case and strip Vietnamese marks, so 'Chốt' == 'chot'."""
    text = unicodedata.normalize("NFD", text.strip().lower().replace("đ", "d"))
    return "".join(c for c in text if unicodedata.category(c) != "Mn")


def split_row(line: str) -> list[str]:
    return [c.strip() for c in line.strip().strip("|").split("|")]


def table_rows(path: Path, prefix: str, cols: tuple[str, ...], errors: list[str]) -> list[dict]:
    """Rows of the first-column-prefixed table, as dicts keyed by `cols`."""
    rows: list[dict] = []
    for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.lstrip().startswith("|"):
            continue
        cells = split_row(line)
        if not cells or not cells[0].startswith(prefix):
            continue
        if len(cells) != len(cols):
            errors.append(f"{path.name}:{n}: {len(cells)} cells, expected {len(cols)}")
            continue
        rows.append(dict(zip(cols, cells), _line=n))
    return rows


def parse_date(text: str) -> dt.date | None:
    try:
        return dt.date.fromisoformat(text.strip())
    except ValueError:
        return None


def icd_metrics(rows: list[dict], today: dt.date) -> dict:
    live = [r for r in rows if norm(r["trang_thai"]) != "khong co"]
    frozen = [r for r in live if norm(r["trang_thai"]) == "chot"]
    critical = [r for r in live if norm(r["toi_han"]) == "c"]
    pairs: dict[tuple[str, str], bool] = {}
    for r in rows:
        key = tuple(sorted((r["ben_a"], r["ben_b"])))
        stated = norm(r["trang_thai"]) == "khong co" or r["thong_so"] not in EMPTY
        pairs[key] = pairs.get(key, False) or stated
    overdue = [
        r["id"] for r in live
        if r["gia_dinh"] not in EMPTY and norm(r["trang_thai"]) != "chot"
        and (parse_date(r["han_kiem"]) or today) < today
    ]
    return {
        "total": len(live),
        "frozen": len(frozen),
        "frozen_ratio": round(len(frozen) / len(live), 3) if live else None,
        "critical": len(critical),
        "critical_not_frozen": [r["id"] for r in critical if norm(r["trang_thai"]) != "chot"],
        "critical_undefined": [r["id"] for r in critical if norm(r["trang_thai"]) == "chua dinh"],
        "pairs_unstated": ["-".join(k) for k, ok in sorted(pairs.items()) if not ok],
        "assumptions_overdue": overdue,
    }


def debt_metrics(rows: list[dict], today: dt.date) -> dict:
    is_open = [r for r in rows if norm(r["trang_thai"]).startswith("mo")]
    high = [r["id"] for r in is_open if norm(r["muc"]) == "cao"]
    overdue = [r["id"] for r in is_open if (parse_date(r["han"]) or today) < today]
    return {"total": len(rows), "open": len(is_open), "open_high": high, "open_overdue": overdue}


def gate_errors(gate: str, icd: dict, debt: dict) -> list[str]:
    out: list[str] = []
    if gate == "G1" and icd["pairs_unstated"]:
        out.append(f"G1-j: pairs with no stated interface: {', '.join(icd['pairs_unstated'])}")
    if gate == "G2" and icd["critical_undefined"]:
        out.append(f"G2-k: critical interfaces still 'Chưa định': {', '.join(icd['critical_undefined'])}")
    if gate in ("G1", "G2", "G3") and debt["open_high"]:
        crit = {"G1": "G1-k", "G2": "G2-l", "G3": "G3-n"}[gate]
        out.append(f"{crit}: open CAO debt: {', '.join(debt['open_high'])}")
    if gate == "G3":
        if icd["critical_not_frozen"]:
            out.append(f"G3-h: critical interfaces not 'Chốt': {', '.join(icd['critical_not_frozen'])}")
        if icd["frozen_ratio"] is None or icd["frozen_ratio"] < FROZEN_MIN:
            out.append(f"G3-m: {icd['frozen']}/{icd['total']} interfaces 'Chốt', need >= {FROZEN_MIN:.0%}")
        if debt["open"] >= OPEN_MAX_G3:
            out.append(f"G3-n: {debt['open']} open debt items, need < {OPEN_MAX_G3}")
    if gate == "GR":
        if icd["total"] == 0 or icd["frozen"] != icd["total"]:
            out.append(f"GR-h: {icd['frozen']}/{icd['total']} interfaces 'Chốt', need all")
        if debt["open"]:
            out.append(f"GR-i: {debt['open']} open debt items, need 0")
    return out


def main(argv: list[str] | None = None) -> int:
    # Messages carry Vietnamese status names; a piped Windows console is not UTF-8 by default.
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--project", required=True, help="Dossier root <HS>")
    p.add_argument("--gate", choices=("G1", "G2", "G3", "GR"), help="Also check this gate's criteria")
    p.add_argument("--today", default="", help="YYYY-MM-DD, for overdue checks (default: today)")
    args = p.parse_args(argv)

    base = Path(args.project) / "00_Phuong_phap"
    today = parse_date(args.today) or dt.date.today()
    errors: list[str] = []
    files = {"icd": base / "ICD.md", "debt": base / "So_no_tich_hop.md"}
    for path in files.values():
        if not path.is_file():
            errors.append(f"missing {path}")
    if errors:
        print(json.dumps({"errors": errors}, ensure_ascii=False, indent=2))
        return 1

    icd = icd_metrics(table_rows(files["icd"], "IF-", ICD_COLS, errors), today)
    debt = debt_metrics(table_rows(files["debt"], "N-", DEBT_COLS, errors), today)
    if args.gate:
        errors += gate_errors(args.gate, icd, debt)
    print(json.dumps({"icd": icd, "debt": debt, "gate": args.gate, "errors": errors}, ensure_ascii=False, indent=2))
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
