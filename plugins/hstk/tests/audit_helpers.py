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


def _generators():
    import sys

    tools = str(REPO_PACKS.parent / "tools")
    if tools not in sys.path:
        sys.path.insert(0, tools)
    import build_noi_bo_pack
    import build_tt05_pack
    import packgen

    return build_noi_bo_pack, build_tt05_pack, packgen


def consistent_pack_dir(dest: Path, *, approve: bool = True, rule_99: bool = False, mutate=None) -> Path:
    """Copy the repo packs into dest and, through the generators, make them consistent: every TT05 source
    VERIFIED (hash bound to its content), the CEO's decision for every clause written with the clause hash
    (approvals file of the pack's own edition), both pack files regenerated (repo untouched).

    approve=False leaves the packs as the repo has them (all PENDING). rule_99 adds industry code 99 of the fake
    dossier to the PL3 list, so a clean dossier yields no finding (the tmp pack is then not byte-identical to the
    generator output). mutate(pack_dict) may edit a generated pack before its decisions are recorded."""
    import json
    import shutil

    noi_bo, tt05, packgen = _generators()
    dest = Path(dest)
    shutil.copytree(REPO_PACKS, dest)
    if not approve:
        return dest
    src_path = dest / "sources" / "TT05_2026.json"
    sources = json.loads(src_path.read_text(encoding="utf-8"))
    for e in sources["entries"]:
        e.update(status="VERIFIED", verified_by="Người đối chiếu giả", verified_on="2026-12-03",
                 verified_sha256=e["content_sha256"])
    src_path.write_text(json.dumps(sources, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    nothing = dest / "approvals" / "_khong_co.json"
    for name, module in (("NOI_BO_WX", noi_bo), ("TT05_2026", tt05)):
        args = (nothing, src_path) if name == "TT05_2026" else (nothing,)
        pack = module.build(*args)
        for c in pack["clauses"]:
            if rule_99 and c["rule_id"] == "INDUSTRY_CODE_LISTED":
                c["params"] = {**c["params"], "codes": [*c["params"]["codes"], "99"]}
        if mutate:
            mutate(pack)
        decisions = [{"clause_id": c["clause_id"], "status": "APPROVED", "approved_by": "CEO giả",
                      "decided_on": "2026-12-03", "note": "giả", "clause_sha256": packgen.clause_sha256(c)}
                     for c in pack["clauses"]]
        approvals = {"pack_id": name, "edition": pack["edition"], "decisions": decisions}
        (dest / "approvals" / f"{name}.json").write_text(
            json.dumps(approvals, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
        packgen.merge_approvals(pack, approvals, sources if name == "TT05_2026" else None)
        packgen.dump(pack, dest / f"{name}.json")
    return dest


def approved_pack_dir(tmp_path: Path) -> Path:
    """tmp_path/packs_approved: every clause of both packs APPROVED, consistently (see consistent_pack_dir)."""
    return consistent_pack_dir(Path(tmp_path) / "packs_approved")


def pending_pack_dir(tmp_path: Path) -> Path:
    """tmp_path/packs_pending: the repo packs as they are (every clause PENDING; repo untouched)."""
    return consistent_pack_dir(Path(tmp_path) / "packs_pending", approve=False)


def verified_pack_dir(tmp_path: Path) -> Path:
    """tmp_path/packs_verified: like approved_pack_dir plus industry code 99 in the PL3 list. Use it read-only
    (the `verified_packs` session fixture builds it once)."""
    return consistent_pack_dir(Path(tmp_path) / "packs_verified", rule_99=True)
