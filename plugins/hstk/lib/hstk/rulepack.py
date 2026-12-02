"""Load rule packs and select the clauses that may run."""
from __future__ import annotations

import json
import os
from pathlib import Path

from hstk.contracts import ApprovalStatus, Clause, RulePack

ACTIVE_FILE = "active.json"


def default_pack_dir() -> Path:
    env = os.environ.get("HSTK_PACK_DIR")
    if env:
        return Path(env)
    return Path(__file__).resolve().parents[2] / "rulepacks"


def load_active(pack_dir: Path) -> list[str]:
    path = Path(pack_dir) / ACTIVE_FILE
    data = json.loads(path.read_text(encoding="utf-8"))
    return list(data["active_packs"])


def load_packs(pack_dir: Path, active: list[str]) -> list[RulePack]:
    packs: list[RulePack] = []
    for name in active:
        path = Path(pack_dir) / name
        if not path.is_file():
            raise FileNotFoundError(f"Không tìm thấy gói luật: {name}")
        packs.append(RulePack.model_validate_json(path.read_text(encoding="utf-8")))
    return packs


def runnable_clauses(packs: list[RulePack], mark: str) -> list[Clause]:
    """Clauses that are APPROVED and apply to the dossier mark."""
    return [
        c
        for p in packs
        for c in p.clauses
        if c.approval_status == ApprovalStatus.APPROVED and mark in c.applies_to_marks
    ]
