"""Shared helper: build the fake dossier, extract, run the repo rule packs in memory."""
from __future__ import annotations

from pathlib import Path
from typing import Callable

import hstk.rules  # noqa: F401 - registers the rules
from hstk.contracts import ApprovalStatus
from hstk.engine import AuditResult, run_audit
from hstk.extract import extract_all
from hstk.profile import DossierProfile
from hstk.rulepack import load_active, load_packs
from fake_dossier import make_fake_dossier

REPO_PACKS = Path(__file__).resolve().parents[1] / "rulepacks"  # never HSTK_PACK_DIR


def audit_fake(tmp_path: Path, approve_all: bool = True,
               mutate: Callable[[DossierProfile], None] | None = None, **defects) -> AuditResult:
    profile = make_fake_dossier(tmp_path, **defects)
    if mutate:
        mutate(profile)
    facts = extract_all(profile)
    pack_dir = REPO_PACKS
    packs = load_packs(pack_dir, load_active(pack_dir))
    if approve_all:  # in memory only; the repo file stays PENDING
        for p in packs:
            for c in p.clauses:
                c.approval_status = ApprovalStatus.APPROVED
    return run_audit(profile, facts, packs)
