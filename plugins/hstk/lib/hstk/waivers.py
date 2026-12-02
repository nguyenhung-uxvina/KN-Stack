"""CEO «giữ nguyên» decisions, stored in <root>/_hstk/phat_hien/giu_nguyen.json."""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path

from hstk.contracts import Finding, Waiver

WAIVER_FILE = Path("_hstk") / "phat_hien" / "giu_nguyen.json"


def _path(root: Path) -> Path:
    return Path(root) / WAIVER_FILE


def load_waivers(root: Path) -> list[Waiver]:
    path = _path(root)
    if not path.is_file():
        return []
    return [Waiver.model_validate(x) for x in json.loads(path.read_text(encoding="utf-8"))]


def _save(root: Path, waivers: list[Waiver]) -> None:
    path = _path(root)
    path.parent.mkdir(parents=True, exist_ok=True)
    rows = [w.model_dump(mode="json") for w in sorted(waivers, key=lambda w: w.finding_id)]
    path.write_text(json.dumps(rows, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def add_waiver(root: Path, finding_id: str, reason: str, decided_by: str = "CEO") -> Waiver:
    waiver = Waiver(finding_id=finding_id, decided_by=decided_by,
                    decided_on=date.today().isoformat(), reason=reason)
    kept = [w for w in load_waivers(root) if w.finding_id != finding_id]
    _save(root, [*kept, waiver])
    return waiver


def apply_waivers(findings: list[Finding], waivers: list[Waiver]) -> list[Finding]:
    by_id = {w.finding_id: w for w in waivers}
    return [
        f.model_copy(update={"waived": True, "waiver_reason": by_id[f.finding_id].reason})
        if f.finding_id in by_id else f
        for f in findings
    ]
