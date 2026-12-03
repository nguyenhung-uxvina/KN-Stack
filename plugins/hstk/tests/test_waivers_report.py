from __future__ import annotations

from audit_helpers import PACK_NAMES, REPO_PACKS, audit_fake, approved_pack_dir, pending_pack_dir
from fake_dossier import make_fake_dossier

from hstk.contracts import Clause, Finding, Locator, Result, SafeState, Severity
from hstk.engine import AuditResult
from hstk.report import counts, render_markdown, write_run
from hstk.rulepack import load_packs
from hstk.waivers import add_waiver, apply_waivers, load_waivers


def _packs(pack_dir=REPO_PACKS):
    return load_packs(pack_dir, PACK_NAMES)


def _fails(result):
    return [f for f in result.findings if f.result.value == "FAIL"]


def test_waiver_roundtrip_and_apply(tmp_path):
    result = audit_fake(tmp_path, retired_term=2)
    fails = _fails(result)
    assert fails
    target = fails[0].finding_id
    w = add_waiver(tmp_path, target, "CEO giữ nguyên", "CEO")
    assert load_waivers(tmp_path) == [w]
    result.findings = apply_waivers(result.findings, load_waivers(tmp_path))
    hit = [f for f in result.findings if f.finding_id == target]
    assert hit and all(f.waived and f.waiver_reason == "CEO giữ nguyên" for f in hit)
    c = counts(result, _packs(), "T")
    assert c.machine_waived == len(hit)
    add_waiver(tmp_path, target, "lý do mới")  # replaces, does not duplicate
    assert [x.reason for x in load_waivers(tmp_path)] == ["lý do mới"]


def test_all_waived_means_machine_open_zero(tmp_path):
    result = audit_fake(tmp_path, retired_term=2)
    ids = {f.finding_id for f in _fails(result)}
    for i in ids:
        add_waiver(tmp_path, i, "ok")
    result.findings = apply_waivers(result.findings, load_waivers(tmp_path))
    c = counts(result, _packs(), "T")
    assert c.machine_open == 0
    assert c.machine_waived == len(_fails(result)) >= 1


def test_waiver_for_unknown_finding_kept_but_reported(tmp_path):
    result = audit_fake(tmp_path / "a")
    profile = make_fake_dossier(tmp_path / "b")
    add_waiver(tmp_path / "b", "deadbeef0000", "cũ")
    waivers = load_waivers(tmp_path / "b")
    md = render_markdown(profile, result, "r1", _packs(), waivers)
    assert "Quyết định không còn khớp phát hiện nào" in md
    assert "deadbeef0000" in md
    assert len(waivers) == 1


def test_counts_machine_human_and_pending(tmp_path):
    result = audit_fake(tmp_path, retired_term=2)  # all clauses approved in memory
    packs = _packs(approved_pack_dir(tmp_path / "ap"))
    c = counts(result, packs, "T")
    assert c.machine_open == len(_fails(result)) >= 1
    assert c.human_open == 17 == len(result.human_items)
    assert c.pending_machine == 0
    # a pack with every clause PENDING: all 22 machine clauses reported as not yet run
    pending = counts(result, _packs(pending_pack_dir(tmp_path / "pp")), "T")
    assert pending.pending_machine == 22 and pending.pending_human == 17
    assert c.pending_human == 0


def test_write_run_paths(tmp_path):
    result = audit_fake(tmp_path / "a", retired_term=2)
    profile = make_fake_dossier(tmp_path / "b")
    paths = write_run(profile, [], result, "r1", _packs(), [])
    assert all(p.is_file() for p in paths.values())
    assert paths["report"].name == "AUDIT_r1.md"
    assert paths["findings"].parent.name == "phat_hien"
    assert paths["facts"].parent.name == "du_kien"


def _f(fid, sev=Severity.MAJOR, sheet=1, result=Result.FAIL, state=SafeState.NEEDS_HUMAN_RELEASE,
       clause="C:X"):
    return Finding(finding_id=fid, clause_id=clause, rule_id=None, rule_version=None, result=result,
                   severity=sev, state=state, message=f"msg {fid}", fact_ids=[],
                   locators=[Locator(document="d.dxf", sheet=sheet)], created_by="t")


def test_waiver_applies_only_to_fail_findings(tmp_path):
    fail = _f("aaaa00000001")
    indet = _f("bbbb00000002", result=Result.INDETERMINATE, state=SafeState.NEEDS_EVIDENCE)
    add_waiver(tmp_path, "aaaa00000001", "ok")
    add_waiver(tmp_path, "bbbb00000002", "sai chỗ")
    waivers = load_waivers(tmp_path)
    out = apply_waivers([fail, indet], waivers)
    assert out[0].waived is True and out[1].waived is False
    profile = make_fake_dossier(tmp_path / "p")
    md = render_markdown(profile, AuditResult(out, [], [], 1), "r", _packs(), waivers)
    tail = md.split("## Quyết định không áp dụng được")[1]
    assert "bbbb00000002" in tail and "aaaa00000001" not in tail
    assert "Quyết định không còn khớp phát hiện nào" in tail


def test_counts_need_evidence_and_crashed_rule():
    ev = _f("e1", result=Result.INDETERMINATE, state=SafeState.NEEDS_EVIDENCE, clause="C:E")
    crashed = _f("e2", result=Result.INDETERMINATE, state=SafeState.NEEDS_RULE_REVIEW, clause="C:CRASH")
    unr_f = _f("e3", result=Result.INDETERMINATE, state=SafeState.NEEDS_RULE_REVIEW, clause="C:U")
    unruled = Clause.model_validate(
        {**_packs()[0].clauses[0].model_dump(mode="json"), "clause_id": "C:U", "rule_id": "khong_co"})
    c = counts(AuditResult([ev, crashed, unr_f], [], [unruled], 1), _packs(), "T")
    assert c.need_evidence == 1
    assert c.unruled == 2  # one unruled clause + one crashed rule, no double count
    assert c.machine_open == 0


def test_table_sorted_by_severity_then_sheet(tmp_path):
    fs = [_f("id3", Severity.MINOR, 1), _f("id2", Severity.MAJOR, 5), _f("id1", Severity.MAJOR, 2),
          _f("id0", Severity.BLOCKER, 9)]
    profile = make_fake_dossier(tmp_path)
    md = render_markdown(profile, AuditResult(fs, [], [], 4), "r", _packs(), [])
    pos = [md.index(f"| id{i} |") for i in range(4)]
    assert pos == sorted(pos)


def test_summary_label_names_broken_rules():
    from hstk.report import Counts, summary_lines

    line = summary_lines(Counts(0, 0, 0, 2, 0))[0]
    assert "Điều khoản chưa có luật hoặc luật lỗi: 2" in line


# ---- B1: the report shows what was not applicable, and warns when nothing was checked -------------

def _clause_with(base: Clause, cid: str, **params) -> Clause:
    data = base.model_dump(mode="json")
    return Clause.model_validate({**data, "clause_id": cid, "params": {**data["params"], **params}})


def test_totals_and_section_list_not_applicable_clauses(tmp_path):
    from hstk.report import banner, status_lines

    packs = _packs(approved_pack_dir(tmp_path))
    base = packs[0].clauses[0]
    na = [(_clause_with(base, "C:NA1", requires_profile="documents"), "documents"),
          (_clause_with(base, "C:NA2", requires_profile="combined"), "combined")]
    result = AuditResult([], [], [], 3, na, 3, 1)
    c = counts(result, packs, "T")
    assert c.not_applicable == 2
    assert "Điều khoản không áp dụng vì bản khai chưa khai: 2" in status_lines(c, result.clauses_run)[0]
    assert banner(c, result.clauses_run) is None  # one clause did produce a result
    md = render_markdown(make_fake_dossier(tmp_path / "d"), result, "r", packs, [])
    section = md[md.index("## Điều khoản không áp dụng vì bản khai hồ sơ chưa khai"):]
    section = section[: section.find(chr(10) + "## ", 5)]
    assert "C:NA1" in section and "«documents»" in section and "C:NA2" in section and "«combined»" in section


def test_banner_fires_when_approved_clauses_produced_no_result(tmp_path):
    from hstk.report import banner

    packs = _packs(approved_pack_dir(tmp_path))
    base = packs[0].clauses[0]
    na = [(_clause_with(base, "C:NA1", requires_profile="documents"), "documents")]
    result = AuditResult([], [], [], 0, na, 1, 0)  # approved, none checked
    c = counts(result, packs, "T")
    text = banner(c, result.clauses_run)
    assert text and "CHƯA CÓ LUẬT MÁY NÀO KIỂM ĐƯỢC HỒ SƠ" in text and "1 không áp dụng" in text
    md = render_markdown(make_fake_dossier(tmp_path / "d"), result, "r", packs, [])
    assert "**CHƯA CÓ LUẬT MÁY NÀO KIỂM ĐƯỢC HỒ SƠ" in md
    assert banner(counts(AuditResult([], [], [], 0, [], 0, 0), packs, "T"), 0) is None  # nothing approved: no banner


def test_banner_with_all_clauses_short_of_evidence(tmp_path):
    from hstk.report import banner

    packs = _packs(approved_pack_dir(tmp_path))
    ev = _f("e1", result=Result.INDETERMINATE, state=SafeState.NEEDS_EVIDENCE, clause="C:E")
    result = AuditResult([ev], [], [], 1, [], 1, 0)
    c = counts(result, packs, "T")
    assert "1 thiếu dữ kiện" in banner(c, result.clauses_run)
