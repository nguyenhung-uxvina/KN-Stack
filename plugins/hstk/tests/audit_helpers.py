"""Shared helper: build the fake dossier, extract, run the repo rule packs in memory."""
from __future__ import annotations

import contextlib
import io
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


NOI_BO_HISTORIC_EDITION = "2026.1"  # the approvals edition the repo started with (34 decisions, older than the pack)


def _historic_noi_bo_approvals() -> Path:
    """The NOI_BO_WX approvals file of edition 2026.1: the live file while it is still that edition, otherwise the
    copy `luat approve` archived in approvals/_lich_su when it moved the live file to the pack's own edition."""
    import json

    live = REPO_PACKS / "approvals" / "NOI_BO_WX.json"
    archived = REPO_PACKS / "approvals" / "_lich_su" / f"NOI_BO_WX-{NOI_BO_HISTORIC_EDITION}.json"
    for f in (live, archived):
        if f.is_file() and json.loads(f.read_text(encoding="utf-8")).get("edition") == NOI_BO_HISTORIC_EDITION:
            return f
    raise AssertionError(f"no NOI_BO_WX approvals of edition {NOI_BO_HISTORIC_EDITION} in {live} or {archived}")


def pristine_pack_dir(dest: Path) -> Path:
    """Copy of the repo packs in the state they were first shipped, whatever governance the repo packs have since
    been through: every source entry UNVERIFIED, no TT05 approvals, no approvals history, NOI_BO_WX approvals of
    edition 2026.1 (older than the pack, so nothing is approved), and both pack files regenerated from the
    generators so every clause is PENDING and every source label is the generator's unverified one."""
    import json
    import shutil

    noi_bo, tt05, packgen = _generators()
    dest = Path(dest)
    shutil.copytree(REPO_PACKS, dest)
    approvals = dest / "approvals"
    (approvals / "TT05_2026.json").unlink(missing_ok=True)
    shutil.rmtree(approvals / "_lich_su", ignore_errors=True)
    shutil.copyfile(_historic_noi_bo_approvals(), approvals / "NOI_BO_WX.json")
    src_path = dest / "sources" / "TT05_2026.json"
    sources = json.loads(src_path.read_text(encoding="utf-8"))
    for e in sources["entries"]:
        e.update(status="UNVERIFIED", verified_by=None, verified_on=None, verified_sha256=None, note="")
    src_path.write_text(json.dumps(sources, ensure_ascii=False, indent=2) + "\n",
                          encoding="utf-8", newline="\n")
    with contextlib.redirect_stderr(io.StringIO()):  # the generator warns that the 2026.1 approvals are older
        packgen.dump(noi_bo.build(approvals / "NOI_BO_WX.json"), dest / "NOI_BO_WX.json")
        packgen.dump(tt05.build(approvals / "TT05_2026.json", src_path), dest / "TT05_2026.json")
    return dest


_SHARED_PRISTINE: Path | None = None


def shared_pristine_dir() -> Path:
    """One read-only pristine_pack_dir per test process (built on first use, removed at exit)."""
    global _SHARED_PRISTINE
    if _SHARED_PRISTINE is None:
        import atexit
        import shutil
        import tempfile

        root = Path(tempfile.mkdtemp(prefix="hstk_pristine_"))
        atexit.register(shutil.rmtree, root, ignore_errors=True)
        _SHARED_PRISTINE = pristine_pack_dir(root / "packs")
    return _SHARED_PRISTINE


def consistent_pack_dir(dest: Path, *, approve: bool = True, rule_99: bool = False, mutate=None) -> Path:
    """Copy the pristine repo packs (pristine_pack_dir) into dest and, through the generators, make them consistent: every TT05 source
    VERIFIED (hash bound to its content), the CEO's decision for every clause written with the clause hash
    (approvals file of the pack's own edition), both pack files regenerated (repo untouched).

    approve=False leaves the pristine packs (all PENDING). rule_99 adds industry code 99 of the fake
    dossier to the PL3 list, so a clean dossier yields no finding (the tmp pack is then not byte-identical to the
    generator output). mutate(pack_dict) may edit a generated pack before its decisions are recorded."""
    import json

    noi_bo, tt05, packgen = _generators()
    dest = pristine_pack_dir(dest)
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
    """tmp_path/packs_pending: the pristine packs (every clause PENDING, every source UNVERIFIED; repo untouched)."""
    return consistent_pack_dir(Path(tmp_path) / "packs_pending", approve=False)


def verified_pack_dir(tmp_path: Path) -> Path:
    """tmp_path/packs_verified: like approved_pack_dir plus industry code 99 in the PL3 list. Use it read-only
    (the `verified_packs` session fixture builds it once)."""
    return consistent_pack_dir(Path(tmp_path) / "packs_verified", rule_99=True)
