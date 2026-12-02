"""Load rule packs and select the clauses that may run."""
from __future__ import annotations

import os
from pathlib import Path

from hstk.contracts import ApprovalStatus, Clause, RulePack


def default_pack_dir() -> Path:
    env = os.environ.get("HSTK_PACK_DIR")
    if env:
        return Path(env)
    return Path(__file__).resolve().parents[2] / "rulepacks"


def load_packs(pack_dir: Path, active: list[str]) -> list[RulePack]:
    packs: list[RulePack] = []
    for name in active:
        path = Path(pack_dir) / name
        if not path.is_file():
            raise FileNotFoundError(f"Không tìm thấy gói luật: {name}")
        pack = RulePack.model_validate_json(path.read_text(encoding="utf-8"))
        _refuse_unverified_approvals(pack)
        packs.append(pack)
    return packs


def source_unverified(clause: Clause) -> bool:
    """True when the clause's source is not verified: a label that is empty, «CHƯA ĐỐI CHIẾU…» or «LỆCH…»."""
    label = clause.source_verified.strip()
    return not label or label.startswith(("CHƯA ĐỐI CHIẾU", "LỆCH"))


def _refuse_unverified_approvals(pack: RulePack) -> None:
    """Fail closed: in a pack that requires source verification no APPROVED clause may carry an unverified source."""
    if not pack.requires_source_verification:
        return
    bad = [c.clause_id for c in pack.clauses
           if c.approval_status == ApprovalStatus.APPROVED
           and source_unverified(c)]
    if bad:
        raise ValueError(f"Gói {pack.pack_id} có điều khoản đã duyệt nhưng nguồn trích dẫn chưa đối chiếu: "
                         f"{', '.join(bad)}. Không chạy gói này; sinh lại gói sau khi đối chiếu nguồn.")


def runnable_clauses(packs: list[RulePack], mark: str) -> list[Clause]:
    """Clauses that are APPROVED and apply to the dossier mark."""
    return [
        c
        for p in packs
        for c in p.clauses
        if c.approval_status == ApprovalStatus.APPROVED and mark in c.applies_to_marks
    ]
