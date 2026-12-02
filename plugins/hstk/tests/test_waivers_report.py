from __future__ import annotations

from audit_helpers import REPO_PACKS, audit_fake, approved_pack_dir
from fake_dossier import make_fake_dossier

from hstk.report import counts, render_markdown, write_run
from hstk.rulepack import load_active, load_packs
from hstk.waivers import add_waiver, apply_waivers, load_waivers


def _packs(pack_dir=REPO_PACKS):
    return load_packs(pack_dir, load_active(pack_dir))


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


def test_counts_three_numbers(tmp_path):
    result = audit_fake(tmp_path, retired_term=2)  # all clauses approved in memory
    packs = _packs(approved_pack_dir(tmp_path / "ap"))
    c = counts(result, packs, "T")
    assert c.machine_open == len(_fails(result)) >= 1
    assert c.human_open == 17 == len(result.human_items)
    assert c.pending_machine == 0
    # repo packs are PENDING: all 17 machine clauses reported as not yet run
    assert counts(result, _packs(), "T").pending_machine == 17


def test_write_run_paths(tmp_path):
    result = audit_fake(tmp_path / "a", retired_term=2)
    profile = make_fake_dossier(tmp_path / "b")
    paths = write_run(profile, [], result, "r1", _packs(), [])
    assert all(p.is_file() for p in paths.values())
    assert paths["report"].name == "AUDIT_r1.md"
    assert paths["findings"].parent.name == "phat_hien"
    assert paths["facts"].parent.name == "du_kien"
