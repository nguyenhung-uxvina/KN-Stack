"""Load rule packs and select the clauses that may run."""
from __future__ import annotations

import os
from pathlib import Path

from hstk.contracts import ApprovalStatus, Clause, RulePack
from hstk.packcheck import check_approved_clauses, file_sha256


def default_pack_dir() -> Path:
    env = os.environ.get("HSTK_PACK_DIR")
    if env:
        return Path(env)
    return plugin_pack_dir()


def plugin_pack_dir() -> Path:
    return Path(__file__).resolve().parents[2] / "rulepacks"


def pack_origin(pack_dir: Path, name: str) -> str:
    """«<12 hex đầu của sha256 tệp gói>, gói của plugin» or «…, GÓI NGOÀI PLUGIN (HSTK_PACK_DIR)»; no path."""
    path = Path(pack_dir) / name
    inside = os.path.normcase(str(Path(pack_dir).resolve())) == os.path.normcase(str(plugin_pack_dir().resolve()))
    where = "gói của plugin" if inside else "GÓI NGOÀI PLUGIN (HSTK_PACK_DIR)"
    return f"sha256 {file_sha256(path)[:12]}, {where}"


def load_packs(pack_dir: Path, active: list[str]) -> list[RulePack]:
    """Read the active packs. Fail closed: every APPROVED clause must be vouched for by the approvals file (and
    the source registry where required) in the same directory; otherwise ValueError, nothing runs."""
    packs: list[RulePack] = []
    for name in active:
        path = Path(pack_dir) / name
        if not path.is_file():
            raise FileNotFoundError(f"Không tìm thấy gói luật: {name}")
        pack = RulePack.model_validate_json(path.read_text(encoding="utf-8"))
        check_approved_clauses(pack, Path(pack_dir))
        packs.append(pack)
    return packs


def source_unverified(clause: Clause) -> bool:
    """True when the clause's source is not verified: a label that is empty, «CHƯA ĐỐI CHIẾU…» or «LỆCH…»."""
    label = clause.source_verified.strip()
    return not label or label.startswith(("CHƯA ĐỐI CHIẾU", "LỆCH"))


def runnable_clauses(packs: list[RulePack], mark: str) -> list[Clause]:
    """Clauses that are APPROVED and apply to the dossier mark."""
    return [
        c
        for p in packs
        for c in p.clauses
        if c.approval_status == ApprovalStatus.APPROVED and mark in c.applies_to_marks
    ]
