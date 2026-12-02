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
               pack_dir: Path | None = None, pack_names: list[str] | None = None,
               approve_only: set[str] | None = None, **defects) -> AuditResult:
    profile = make_fake_dossier(tmp_path, with_docs=with_docs, **defects)
    if mutate:
        mutate(profile)
    facts = extract_all(profile)
    packs = load_packs(pack_dir or REPO_PACKS, pack_names or PACK_NAMES)
    if approve_all:  # in memory only; the repo file is not touched
        for p in packs:
            if approve_only is not None and p.pack_id not in approve_only:
                continue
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


def verified_pack_dir(tmp_path: Path) -> Path:
    """Copy the repo packs into tmp_path/packs_verified: every TT05 source VERIFIED (hash bound to its content),
    every clause of both packs APPROVED, the TT05 pack regenerated through its generator (repo untouched).

    The tmp pack is deliberately NOT byte-identical to the generator output: industry code 99 of the fake
    dossier is added to the PL3 list so that a clean dossier yields no finding. Use it read-only (the
    `verified_packs` session fixture builds it once)."""
    import json
    import shutil
    import sys

    tools = str(REPO_PACKS.parent / "tools")
    if tools not in sys.path:
        sys.path.insert(0, tools)
    import build_tt05_pack
    import packgen

    dest = Path(tmp_path) / "packs_verified"
    shutil.copytree(REPO_PACKS, dest)
    src_path = dest / "sources" / "TT05_2026.json"
    sources = json.loads(src_path.read_text(encoding="utf-8"))
    for e in sources["entries"]:
        e.update(status="VERIFIED", verified_by="Người đối chiếu giả", verified_on="2026-12-03",
                 verified_sha256=e["content_sha256"])
    src_path.write_text(json.dumps(sources, ensure_ascii=False, indent=2), encoding="utf-8")
    decisions = [{"clause_id": e["clause_id"], "status": "APPROVED", "approved_by": "CEO giả",
                  "decided_on": "2026-12-03"} for e in sources["entries"]]
    approvals = dest / "approvals" / "TT05_2026.json"
    approvals.parent.mkdir(exist_ok=True)
    approvals.write_text(json.dumps({"pack_id": "TT05_2026", "edition": build_tt05_pack.EDITION,
                                     "decisions": decisions}, ensure_ascii=False, indent=2), encoding="utf-8")
    pack = build_tt05_pack.build(approvals, src_path)
    for c in pack["clauses"]:  # the fake dossier uses industry code 99, which Phụ lục III does not list
        if c["rule_id"] == "INDUSTRY_CODE_LISTED":
            c["params"] = {**c["params"], "codes": [*c["params"]["codes"], "99"]}  # never edit the shared dict
    packgen.dump(pack, dest / "TT05_2026.json")
    noi_bo = dest / "NOI_BO_WX.json"
    data = json.loads(noi_bo.read_text(encoding="utf-8"))
    for c in data["clauses"]:
        c["approval_status"] = "APPROVED"
    noi_bo.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return dest
