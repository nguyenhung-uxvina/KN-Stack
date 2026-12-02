"""Results of the checks a person does, stored in <root>/_hstk/phat_hien/kiem_nguoi.json."""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict

from hstk.contracts import CheckKind, RulePack
from hstk.packcheck import clause_sha256
from hstk.rulepack import runnable_clauses

CHECK_FILE = Path("_hstk") / "phat_hien" / "kiem_nguoi.json"


class HumanCheck(BaseModel):
    model_config = ConfigDict(extra="forbid")

    clause_id: str
    result: Literal["DAT", "KHONG_DAT"]
    checked_by: str
    checked_on: str
    note: str
    # the check is about one edition of one clause: a record without these fields, or with other values than the
    # runnable clause now has, is not counted (the person looked at a different text)
    pack_edition: str = ""
    clause_sha256: str = ""


def _path(root: Path) -> Path:
    return Path(root) / CHECK_FILE


def load_checks(root: Path) -> list[HumanCheck]:
    path = _path(root)
    if not path.is_file():
        return []
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, list):
        raise ValueError("nội dung phải là một danh sách")
    return [HumanCheck.model_validate(x) for x in data]


def _save(root: Path, checks: list[HumanCheck]) -> None:
    path = _path(root)
    path.parent.mkdir(parents=True, exist_ok=True)
    rows = [c.model_dump(mode="json") for c in sorted(checks, key=lambda c: c.clause_id)]
    path.write_text(json.dumps(rows, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")


def clause_bindings(packs: list[RulePack], mark: str) -> dict[str, tuple[str, str]]:
    """clause_id -> (pack edition, clause hash) of each runnable HUMAN clause: what a stored check must match."""
    out = {}
    for p in packs:
        for c in runnable_clauses([p], mark):
            if c.check_kind == CheckKind.HUMAN:
                out[c.clause_id] = (p.edition, clause_sha256(c.model_dump(mode="json")))
    return out


def check_applies(check: HumanCheck, bindings: dict[str, tuple[str, str]]) -> bool:
    """True when the check was recorded for the clause exactly as it runs now (same edition and clause hash)."""
    bound = bindings.get(check.clause_id)
    return (bound is not None and bool(check.pack_edition) and bool(check.clause_sha256)
            and (check.pack_edition, check.clause_sha256) == bound)


def human_clause_ids(packs: list[RulePack], mark: str) -> set[str]:
    """Ids of the HUMAN clauses that are approved, in an active pack and apply to the mark."""
    return {c.clause_id for c in runnable_clauses(packs, mark) if c.check_kind == CheckKind.HUMAN}


def record_check(root: Path, clause_id: str, result: str, checked_by: str, note: str,
                 packs: list[RulePack] | None = None) -> HumanCheck:
    """Write (replacing any earlier record of the same clause) the result of a person's check.

    Raises ValueError when the clause is not a runnable HUMAN clause of the dossier's profile,
    when the result is not DAT/KHONG_DAT, or when checked_by or note is blank.
    packs: the active packs of the profile; read from the repo when None.
    """
    clause_id, checked_by, note = clause_id.strip(), checked_by.strip(), note.strip()
    if result not in ("DAT", "KHONG_DAT"):
        raise ValueError(f"Kết quả phải là DAT hoặc KHONG_DAT, không phải «{result}».")
    if not checked_by:
        raise ValueError("Cần ghi tên người kiểm (--by).")
    if not note:
        raise ValueError("Cần ghi chú (--note) không để trống.")
    from hstk.profile import load_profile

    profile = load_profile(Path(root))
    if packs is None:
        from hstk.rulepack import default_pack_dir, load_packs

        packs = load_packs(default_pack_dir(), list(profile.active_packs))
    if clause_id not in human_clause_ids(packs, profile.mark):
        raise ValueError(f"«{clause_id}» không phải điều khoản kiểm có người đang bật "
                         "(đã duyệt, thuộc gói đang dùng, áp dụng cho dấu của hồ sơ).")
    edition, digest = clause_bindings(packs, profile.mark)[clause_id]
    check = HumanCheck(clause_id=clause_id, result=result, checked_by=checked_by,
                       checked_on=date.today().isoformat(), note=note, pack_edition=edition, clause_sha256=digest)
    kept = [c for c in load_checks(root) if c.clause_id != clause_id]
    _save(root, [*kept, check])
    return check
