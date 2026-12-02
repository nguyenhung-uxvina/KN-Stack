"""Shared helper: build the fake dossier, extract, run the repo rule packs in memory."""
from __future__ import annotations

from pathlib import Path
from typing import Callable

import hstk.rules  # noqa: F401 - registers the rules
from hstk.contracts import ApprovalStatus
from hstk.engine import AuditResult, run_audit
from hstk.extract import extract_all
from hstk.profile import DossierProfile
from hstk.rulepack import load_packs
from fake_dossier import make_fake_dossier

REPO_PACKS = Path(__file__).resolve().parents[1] / "rulepacks"  # never HSTK_PACK_DIR
PACK_NAMES = ["NOI_BO_WX.json"]  # what the profile's active_packs lists


def audit_fake(tmp_path: Path, approve_all: bool = True,
               mutate: Callable[[DossierProfile], None] | None = None, with_docs: bool = False,
               **defects) -> AuditResult:
    profile = make_fake_dossier(tmp_path, with_docs=with_docs, **defects)
    if mutate:
        mutate(profile)
    facts = extract_all(profile)
    pack_dir = REPO_PACKS
    packs = load_packs(pack_dir, PACK_NAMES)
    if approve_all:  # in memory only; the repo file is not touched
        for p in packs:
            for c in p.clauses:
                c.approval_status = ApprovalStatus.APPROVED
    return run_audit(profile, facts, packs)


def approved_pack_dir(tmp_path: Path) -> Path:
    """Copy the repo packs into tmp_path/packs_approved with every clause APPROVED (repo untouched)."""
    import json
    import shutil

    dest = Path(tmp_path) / "packs_approved"
    shutil.copytree(REPO_PACKS, dest)
    for f in dest.glob("*.json"):
        data = json.loads(f.read_text(encoding="utf-8"))
        for c in data["clauses"]:
            c["approval_status"] = "APPROVED"
        f.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return dest


def pending_pack_dir(tmp_path: Path) -> Path:
    """Copy the repo packs into tmp_path/packs_pending with every clause PENDING (repo untouched)."""
    import json
    import shutil

    dest = Path(tmp_path) / "packs_pending"
    shutil.copytree(REPO_PACKS, dest)
    for f in dest.glob("*.json"):
        data = json.loads(f.read_text(encoding="utf-8"))
        for c in data["clauses"]:
            c["approval_status"] = "PENDING"
            c["approved_by"] = None
        f.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return dest
