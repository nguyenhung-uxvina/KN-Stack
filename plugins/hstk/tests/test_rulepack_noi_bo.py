import json
import re
from pathlib import Path

import pytest

import hstk.rules  # noqa: F401
from hstk.contracts import ApprovalStatus, CheckKind, RulePack
from hstk.engine import REGISTRY

from audit_helpers import shared_pristine_dir

PACK = Path(__file__).resolve().parents[1] / "rulepacks" / "NOI_BO_WX.json"  # live: only state-independent checks
PRISTINE_PACK = shared_pristine_dir() / "NOI_BO_WX.json"  # as first shipped: every clause PENDING


def test_pack_valid():
    text = PACK.read_text(encoding="utf-8")
    pack = RulePack.model_validate_json(text)
    machine = [c for c in pack.clauses if c.check_kind == CheckKind.MACHINE]
    assert len(machine) == 22
    for c in machine:
        assert c.rule_id in REGISTRY
        assert c.clause_id == f"NOI_BO_WX:{c.rule_id}"
        assert len(c.test_cases) >= 2
    assert not re.search(r"\d\d\.BM-", text)
    ids = {c.clause_id for c in pack.clauses}
    for code in ("A9", "B2", "B3", "C2", "D1", "D7", "E1", "E3", "F1", "F4"):
        assert f"NOI_BO_WX:HUMAN_{code}" in ids
    json.loads(text)


def test_pack_generator_reproduces_file(tmp_path):
    import sys
    sys.path.insert(0, str(PACK.parents[1] / "tools"))
    import build_noi_bo_pack

    out = tmp_path / "out.json"
    build_noi_bo_pack.main(out)
    assert out.read_text(encoding="utf-8").rstrip("\n") == PACK.read_text(encoding="utf-8").rstrip("\n")
    assert not re.search(r"\d\d\.BM-", Path(build_noi_bo_pack.__file__).read_text(encoding="utf-8"))


def test_scopes_state_what_is_checked():
    pack = RulePack.model_validate_json(PACK.read_text(encoding="utf-8"))
    by_rule = {c.rule_id: c for c in pack.clauses if c.rule_id}
    t, line = by_rule["TEXT_HEIGHT_STANDARD"], by_rule["LINE_STYLE_STANDARD"]
    assert "Chữ ngoài khoảng kiểm không được luật này kiểm." in t.scope
    assert "Chữ ngoài khoảng kiểm không được luật này kiểm." in t.source_quote
    assert "Nét khuất, đường tâm vẽ trên lớp khác không được luật này kiểm." in line.scope
    assert "Nét khuất, đường tâm vẽ trên lớp khác không được luật này kiểm." in line.source_quote


def test_every_test_case_names_an_existing_test():
    tests_dir = Path(__file__).resolve().parent
    defined = set()
    for p in tests_dir.glob("test_*.py"):
        defined |= set(re.findall(r"^def (test_\w+)\(", p.read_text(encoding="utf-8"), re.MULTILINE))
    pack = RulePack.model_validate_json(PACK.read_text(encoding="utf-8"))
    missing = [(c.clause_id, tc["name"]) for c in pack.clauses for tc in c.test_cases
               if tc["name"].split("[", 1)[0] not in defined]
    assert missing == []


def test_active_json_is_gone():
    import hstk.rulepack

    assert not (PACK.parent / "active.json").exists()
    assert not hasattr(hstk.rulepack, "load_active")


APPROVALS = shared_pristine_dir() / "approvals" / "NOI_BO_WX.json"  # the historical 2026.1 approvals


def _builder():
    import sys
    sys.path.insert(0, str(PACK.parents[1] / "tools"))
    import build_noi_bo_pack
    return build_noi_bo_pack


def _write_approvals(path, decisions, edition="2026.2"):
    path.write_text(json.dumps({"pack_id": "NOI_BO_WX", "edition": edition, "decisions": decisions},
                               ensure_ascii=False), encoding="utf-8")


def _clause_hash(cid):
    """Hash of the clause as the generator makes it (a stand-in for what `luat approve` records)."""
    import tempfile

    builder = _builder()
    with tempfile.TemporaryDirectory() as d:
        clauses = {c["clause_id"]: c for c in builder.build(Path(d) / "khong_co.json")["clauses"]}
    return builder.packgen.clause_sha256(clauses[cid]) if cid in clauses else "0" * 64


def _decision(cid, status="APPROVED", sha=True):
    d = {"clause_id": cid, "status": status, "approved_by": "CEO", "decided_on": "2026-12-02", "note": "x"}
    if sha:
        d["clause_sha256"] = _clause_hash(cid)
    return d


def test_repo_pack_is_2026_2_and_all_pending_because_approvals_are_2026_1():
    pack = RulePack.model_validate_json(PRISTINE_PACK.read_text(encoding="utf-8"))
    approvals = json.loads(APPROVALS.read_text(encoding="utf-8"))
    assert (pack.edition, approvals["edition"]) == ("2026.2", "2026.1")
    assert len(pack.clauses) == 39
    assert all(c.approval_status == ApprovalStatus.PENDING and c.approved_by is None for c in pack.clauses)


def test_ceo_approved_whole_pack_2026_1_on_2026_12_02():
    # the historical record of the 2026.1 approval; the 2026.2 pack waits for a new decision
    data = json.loads(APPROVALS.read_text(encoding="utf-8"))
    pack = RulePack.model_validate_json(PRISTINE_PACK.read_text(encoding="utf-8"))
    assert (data["pack_id"], data["edition"]) == (pack.pack_id, "2026.1")
    ids = [d["clause_id"] for d in data["decisions"]]
    new_in_2026_2 = {f"NOI_BO_WX:{r}" for r in ("DOC_READABLE", "DOC_CODE_IN_TREE", "DOC_RETIRED_TERM_ABSENT",
                                                 "DOC_ABSENT_DOC_REF", "COVER_SYMBOL_MATCH_BODY")}
    assert ids == sorted(ids) and len(ids) == 34
    assert set(ids) == {c.clause_id for c in pack.clauses} - new_in_2026_2
    for d in data["decisions"]:
        assert (d["status"], d["approved_by"], d["decided_on"]) == ("APPROVED", "CEO", "2026-12-02")


def test_generator_without_approvals_file_is_all_pending(tmp_path):
    pack = _builder().build(tmp_path / "khong_co.json")
    assert len(pack["clauses"]) == 39
    assert all(c["approval_status"] == "PENDING" and c["approved_by"] is None for c in pack["clauses"])


def test_generator_unknown_clause_fails(tmp_path):
    f = tmp_path / "a.json"
    _write_approvals(f, [_decision("NOI_BO_WX:KHONG_CO")])
    with pytest.raises(ValueError, match="KHONG_CO"):
        _builder().build(f)


def test_stale_approvals_make_pack_pending(tmp_path, capsys):
    f = tmp_path / "a.json"
    _write_approvals(f, [_decision("NOI_BO_WX:FRAME_PRESENT"), _decision("NOI_BO_WX:HUMAN_A9")], edition="2026.1")
    pack = _builder().build(f)
    assert pack["edition"] == "2026.2" and len(pack["clauses"]) == 39
    assert all(c["approval_status"] == "PENDING" and c["approved_by"] is None for c in pack["clauses"])
    err = capsys.readouterr().err
    assert "2026.1" in err and "2026.2" in err and "Cảnh báo" in err
    # the same decisions under the pack's own edition are applied as before, without a warning
    _write_approvals(f, [_decision("NOI_BO_WX:FRAME_PRESENT")], edition="2026.2")
    by_id = {c["clause_id"]: c for c in _builder().build(f)["clauses"]}
    assert by_id["NOI_BO_WX:FRAME_PRESENT"]["approval_status"] == "APPROVED"
    assert capsys.readouterr().err == ""


def test_stale_approvals_do_not_fail_on_unknown_clause(tmp_path, capsys):
    f = tmp_path / "a.json"
    _write_approvals(f, [_decision("NOI_BO_WX:DA_BI_BO")], edition="2026.1")
    assert all(c["approval_status"] == "PENDING" for c in _builder().build(f)["clauses"])


def test_generator_other_pack_approvals_fail(tmp_path):
    f = tmp_path / "a.json"
    f.write_text(json.dumps({"pack_id": "KHAC", "edition": "2026.2", "decisions": []}), encoding="utf-8")
    with pytest.raises(ValueError, match="KHAC"):
        _builder().build(f)


def test_generator_rejected_decision_yields_rejected(tmp_path):
    f = tmp_path / "a.json"
    _write_approvals(f, [_decision("NOI_BO_WX:FRAME_PRESENT", "REJECTED"), _decision("NOI_BO_WX:TREE_READABLE")])
    by_id = {c["clause_id"]: c for c in _builder().build(f)["clauses"]}
    assert by_id["NOI_BO_WX:FRAME_PRESENT"]["approval_status"] == "REJECTED"
    assert by_id["NOI_BO_WX:TREE_READABLE"]["approval_status"] == "APPROVED"
    assert by_id["NOI_BO_WX:TREE_READABLE"]["approved_by"] == "CEO, 2026-12-02"
    assert by_id["NOI_BO_WX:HUMAN_A9"]["approval_status"] == "PENDING"


def test_load_packs_ignores_approvals_folder(tmp_path):
    import shutil
    from hstk.rulepack import load_packs

    shutil.copytree(PACK.parent, tmp_path / "p")
    assert (tmp_path / "p" / "approvals" / "NOI_BO_WX.json").is_file()
    packs = load_packs(tmp_path / "p", ["NOI_BO_WX.json"])
    assert [p.pack_id for p in packs] == ["NOI_BO_WX"]


def test_sheet_ref_clause_scope_describes_n_of_m():
    pack = RulePack.model_validate_json(PACK.read_text(encoding="utf-8"))
    c = {x.clause_id: x for x in pack.clauses}["NOI_BO_WX:SHEET_REF_IN_RANGE"]
    assert "«tờ n/m»" in c.scope and "khớp số tờ của bản vẽ" in c.scope and "không kèm «/m»" in c.scope
    assert c.required_fact_kinds == ["sheet_file"]


def test_doc_clauses_in_pack():
    pack = RulePack.model_validate_json(PRISTINE_PACK.read_text(encoding="utf-8"))
    by_rule = {c.rule_id: c for c in pack.clauses if c.rule_id}
    for rid in ("DOC_READABLE", "DOC_CODE_IN_TREE", "DOC_RETIRED_TERM_ABSENT", "DOC_ABSENT_DOC_REF",
                "COVER_SYMBOL_MATCH_BODY"):
        c = by_rule[rid]
        assert c.params == {"requires_profile": "documents"}
        assert c.severity.value == "MAJOR" and c.check_kind == CheckKind.MACHINE
        assert c.approval_status == ApprovalStatus.PENDING
    human = {c.clause_id: c for c in pack.clauses}
    assert "ký hiệu ghi trong hình, ảnh chụp" in human["NOI_BO_WX:HUMAN_D1"].scope
    assert human["NOI_BO_WX:HUMAN_D2"].scope == "D2: Tên gọi trong tài liệu trùng tên trên bản vẽ"
    assert "tên sản phẩm, tên tài liệu trên bìa đúng" in human["NOI_BO_WX:HUMAN_E1"].scope


def test_sheet_ref_scope_says_when_m_is_compared_with_the_tree():
    pack = RulePack.model_validate_json(PACK.read_text(encoding="utf-8"))
    c = {x.clause_id: x for x in pack.clauses}["NOI_BO_WX:SHEET_REF_IN_RANGE"]
    assert "đứng trong 40 ký tự trước «tờ n/m»" in c.scope and "mã hiệu đó có trong cây" in c.scope
    assert "chỉ kiểm n không vượt m" in c.scope
