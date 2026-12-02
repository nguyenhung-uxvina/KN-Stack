import json
import random

import pytest

import hstk
from hstk import engine
from hstk.contracts import (
    ApprovalStatus, CheckKind, Clause, Fact, Locator, Result, RulePack, SafeState, Severity,
)
from hstk.engine import Violation, rule, run_audit
from hstk.profile import DossierProfile
from hstk.rulepack import default_pack_dir, load_packs, runnable_clauses


@pytest.fixture(autouse=True)
def _isolate_registry():
    saved = dict(engine.REGISTRY)
    yield
    engine.REGISTRY.clear()
    engine.REGISTRY.update(saved)


def _profile(mark="T"):
    return DossierProfile(
        product_name="Sản phẩm giả 99", mark=mark, regulation="TT05_2026", classified_ok=True,
        hstk_version="0.1.0", active_packs=["P.json"], root=".",
        sheet_dxf_glob="*.dxf", sheet_pdf_glob="*.pdf", frame_block_prefix="KHUNG",
        title_block_region={"y_max": 0.21, "x_min_landscape": 0.5}, code_regex=r"99\.XX-00\.\d\d",
    )


def _clause(cid="C1", rule_id="r.test", kind=CheckKind.MACHINE, marks=("T", "A", "B"),
            approval=ApprovalStatus.APPROVED, requires=(), severity=Severity.MAJOR):
    return Clause(
        clause_id=cid, issuing_authority="X", standard_code="S", edition="1", effective_date="2026-01-01",
        scope="s", check_kind=kind, rule_id=rule_id if kind == CheckKind.MACHINE else None,
        severity=severity, required_fact_kinds=list(requires), source_quote="q", source_verified="v",
        applies_to_marks=list(marks), approval_status=approval,
    )


def _pack(*clauses):
    return RulePack(pack_id="P", pack_title="P", edition="1", owner="o", clauses=list(clauses))


def _fact(n, kind="k"):
    return Fact(fact_id=f"{kind}:d.dxf:{n}", kind=kind,
                locator=Locator(document="d.dxf", sheet=n, handle=f"H{n}"),
                value={}, extractor="t@0")


def test_pending_clause_not_run():
    called = []

    @rule("r.test", "1")
    def r(ctx, clause):
        called.append(1)
        return []

    res = run_audit(_profile(), [], [_pack(_clause(approval=ApprovalStatus.PENDING))])
    assert called == [] and res.clauses_run == 0 and res.findings == []


def test_mark_filter():
    called = []

    @rule("r.test", "1")
    def r(ctx, clause):
        called.append(1)
        return []

    pack = _pack(_clause(marks=("A", "B")))
    run_audit(_profile("T"), [], [pack])
    assert called == []
    run_audit(_profile("A"), [], [pack])
    assert called == [1]


def test_violation_becomes_fail_finding():
    @rule("r.test", "2.1")
    def r(ctx, clause):
        f = ctx.facts("k")[0]
        yield Violation("Sai chữ", [f])

    res = run_audit(_profile(), [_fact(1)], [_pack(_clause(severity=Severity.BLOCKER))])
    assert res.clauses_run == 1
    (f,) = res.findings
    assert f.result == Result.FAIL and f.state == SafeState.NEEDS_HUMAN_RELEASE
    assert f.severity == Severity.BLOCKER
    assert f.rule_id == "r.test" and f.rule_version == "2.1"
    assert f.locators == [Locator(document="d.dxf", sheet=1, handle="H1")]
    assert f.fact_ids == ["k:d.dxf:1"]
    assert f.created_by == f"engine@{hstk.__version__}"


def test_missing_facts_needs_evidence():
    called = []

    @rule("r.test", "1")
    def r(ctx, clause):
        called.append(1)
        return []

    res = run_audit(_profile(), [], [_pack(_clause(requires=["bom_row"]))])
    (f,) = res.findings
    assert called == [] and res.clauses_run == 0
    assert f.result == Result.INDETERMINATE and f.state == SafeState.NEEDS_EVIDENCE
    assert "bom_row" in f.message and f.fact_ids == [] and f.locators == []


def test_unknown_rule_id_goes_to_unruled():
    c = _clause(rule_id="r.nope")
    res = run_audit(_profile(), [], [_pack(c)])
    assert res.unruled == [c]
    (f,) = res.findings
    assert f.result == Result.INDETERMINATE and f.state == SafeState.NEEDS_RULE_REVIEW
    assert f.rule_id is None and f.rule_version is None


def test_rule_exception_isolated():
    @rule("r.bad", "1")
    def bad(ctx, clause):
        raise ValueError("hỏng")

    @rule("r.good", "1")
    def good(ctx, clause):
        yield Violation("Lỗi thật", [])

    res = run_audit(_profile(), [], [_pack(_clause("C1", "r.bad"), _clause("C2", "r.good"))])
    by = {f.clause_id: f for f in res.findings}
    assert by["C1"].state == SafeState.NEEDS_RULE_REVIEW and by["C1"].result == Result.INDETERMINATE
    assert "r.bad" in by["C1"].message and "hỏng" in by["C1"].message
    assert by["C2"].result == Result.FAIL and by["C2"].message == "Lỗi thật"
    assert res.clauses_run == 2


def test_human_clause_listed_not_found():
    c = _clause(kind=CheckKind.HUMAN)
    res = run_audit(_profile(), [], [_pack(c)])
    assert res.human_items == [c] and res.findings == [] and res.clauses_run == 0


def test_deterministic_order():
    @rule("r.test", "1")
    def r(ctx, clause):
        for f in ctx.facts("k"):
            yield Violation(f"Lỗi {f.fact_id}", [f])

    facts = [_fact(n) for n in range(1, 8)]
    pack = _pack(_clause("C2"), _clause("C1"))
    first = run_audit(_profile(), facts, [pack])
    shuffled = facts[:]
    random.Random(3).shuffle(shuffled)
    second = run_audit(_profile(), shuffled, [pack])
    ids = [f.finding_id for f in first.findings]
    assert ids == [f.finding_id for f in second.findings]
    assert [f.clause_id for f in first.findings] == sorted(f.clause_id for f in first.findings)


def test_load_packs(tmp_path, monkeypatch):
    pack = _pack(_clause())
    pending = _pack(_clause(approval=ApprovalStatus.PENDING))
    (tmp_path / "P.json").write_text(pending.model_dump_json(), encoding="utf-8")
    assert load_packs(tmp_path, ["P.json"]) == [pending]
    (tmp_path / "P.json").write_text(pack.model_dump_json(), encoding="utf-8")  # APPROVED by hand: refused (A3)
    with pytest.raises(ValueError, match="C1"):
        load_packs(tmp_path, ["P.json"])
    with pytest.raises(FileNotFoundError, match="Q.json"):
        load_packs(tmp_path, ["Q.json"])
    assert [c.clause_id for c in runnable_clauses([pack], "T")] == ["C1"]
    monkeypatch.setenv("HSTK_PACK_DIR", str(tmp_path))
    assert default_pack_dir() == tmp_path
    monkeypatch.delenv("HSTK_PACK_DIR")
    assert default_pack_dir().name == "rulepacks"
    assert (default_pack_dir() / "NOI_BO_WX.json").is_file()
    assert not (default_pack_dir() / "active.json").exists()  # the profile's active_packs is the only source


def test_generator_rule_raising_midway_is_isolated():
    @rule("r.gen", "1")
    def gen(ctx, clause):
        yield Violation("một phần", [])
        raise ValueError("vỡ giữa chừng")

    @rule("r.ok", "1")
    def ok(ctx, clause):
        yield Violation("Lỗi thật", [])

    res = run_audit(_profile(), [], [_pack(_clause("C1", "r.gen"), _clause("C2", "r.ok"))])
    c1 = [f for f in res.findings if f.clause_id == "C1"]
    assert len(c1) == 1
    assert c1[0].result == Result.INDETERMINATE and c1[0].state == SafeState.NEEDS_RULE_REVIEW
    assert "r.gen" in c1[0].message and "vỡ giữa chừng" in c1[0].message
    assert [f.result for f in res.findings if f.clause_id == "C2"] == [Result.FAIL]


def test_non_violation_item_is_isolated():
    @rule("r.str", "1")
    def bad(ctx, clause):
        return ["not a violation"]

    res = run_audit(_profile(), [], [_pack(_clause("C1", "r.str"))])
    (f,) = res.findings
    assert f.result == Result.INDETERMINATE and f.state == SafeState.NEEDS_RULE_REVIEW
    assert "r.str" in f.message


def test_duplicate_rule_id_rejected():
    @rule("r.dup", "1")
    def a(ctx, clause):
        return []

    with pytest.raises(ValueError, match="r.dup"):
        rule("r.dup", "2")(a)


# ---- NeedEvidence and requires_profile --------------------------------------

def _with_params(clause, **params):
    clause.params = params
    return clause


def test_need_evidence_isolated_and_counted():
    @rule("r.need", "1")
    def need(ctx, clause):
        raise engine.NeedEvidence("thiếu bộ chuyển")

    @rule("r.ok", "1")
    def ok(ctx, clause):
        yield Violation("vi phạm")

    pack = _pack(_clause("C1", "r.need"), _clause("C2", "r.ok"))
    res = run_audit(_profile(), [], [pack])
    assert res.clauses_run == 2
    need_f = [f for f in res.findings if f.clause_id == "C1"]
    assert len(need_f) == 1
    assert need_f[0].result == Result.INDETERMINATE and need_f[0].state == SafeState.NEEDS_EVIDENCE
    assert need_f[0].severity == Severity.MAJOR and "thiếu bộ chuyển" in need_f[0].message
    assert [f.result for f in res.findings if f.clause_id == "C2"] == [Result.FAIL]


def _comb(dwg=None):
    from hstk.profile import CombinedSet
    return CombinedSet(dxf="a.dxf", pdf="a.pdf", dwg=dwg, cell_dx=1, cell_dy=1, columns=1)


def test_requires_profile_one_level():
    called = []

    @rule("r.test", "1")
    def r(ctx, clause):
        called.append(1)
        return [Violation("x")]

    clause = _with_params(_clause(requires=["never_present"]), requires_profile="combined")
    res = run_audit(_profile(), [], [_pack(clause)])  # combined is None
    assert called == [] and res.findings == [] and res.clauses_run == 0 and res.unruled == []
    p = _profile()
    p.combined = _comb()
    res = run_audit(p, [], [_pack(clause)])  # applicable: now reaches the fact check
    assert [f.state for f in res.findings] == [SafeState.NEEDS_EVIDENCE]


def test_requires_profile_two_level():
    @rule("r.test", "1")
    def r(ctx, clause):
        return [Violation("x")]

    clause = _with_params(_clause(), requires_profile="combined.dwg")
    p = _profile()
    assert run_audit(p, [], [_pack(clause)]).clauses_run == 0
    p.combined = _comb(dwg=None)
    res = run_audit(p, [], [_pack(clause)])
    assert res.findings == [] and res.clauses_run == 0
    p.combined = _comb(dwg="a.dwg")
    res = run_audit(p, [], [_pack(clause)])
    assert res.clauses_run == 1 and len(res.findings) == 1


def test_requires_profile_empty_list_skips():
    called = []

    @rule("r.test", "1")
    def r(ctx, clause):
        called.append(1)
        return [Violation("x")]

    clause = _with_params(_clause(requires=["never_present"]), requires_profile="retired_terms")
    p = _profile()
    p.retired_terms = []
    res = run_audit(p, [], [_pack(clause)])
    assert called == [] and res.findings == [] and res.clauses_run == 0 and res.unruled == []
    p.retired_terms = ["x"]  # a non-empty list is applicable: now reaches the fact check
    res = run_audit(p, [], [_pack(clause)])
    assert [f.state for f in res.findings] == [SafeState.NEEDS_EVIDENCE]


def test_requires_profile_skips_unruled_clause():
    clause = _with_params(_clause(rule_id="r.missing"), requires_profile="combined")
    res = run_audit(_profile(), [], [_pack(clause)])
    assert res.findings == [] and res.unruled == []


def test_requires_profile_typo_is_not_silently_skipped():
    @rule("r.test", "1")
    def r(ctx, clause):
        return []

    for path in ("combinde", "combined.dwgg"):
        p = _profile()
        p.combined = _comb(dwg="a.dwg")
        clause = _with_params(_clause(), requires_profile=path)
        res = run_audit(p, [], [_pack(clause)])
        assert len(res.findings) == 1 and res.findings[0].state == SafeState.NEEDS_RULE_REVIEW
        assert path in res.findings[0].message


# ---- B1: clauses skipped by requires_profile are recorded, not silently dropped -------------------

def test_not_applicable_clauses_are_recorded_with_the_empty_profile_path():
    @rule("r.test", "1")
    def r(ctx, clause):
        return [Violation("x")]

    c1 = _with_params(_clause("C1"), requires_profile="combined.dwg")
    c2 = _with_params(_clause("C2"), requires_profile="retired_terms")
    c3 = _clause("C3")
    res = run_audit(_profile(), [], [_pack(c1, c2, c3)])
    assert [(c.clause_id, path) for c, path in res.not_applicable] == [("C1", "combined"), ("C2", "retired_terms")]
    assert res.clauses_run == 1 and res.machine_clauses == 3 and res.clauses_checked == 1
    p = _profile()
    p.combined = _comb(dwg=None)
    res = run_audit(p, [], [_pack(c1)])
    assert [(c.clause_id, path) for c, path in res.not_applicable] == [("C1", "combined.dwg")]


def test_checked_counts_only_clauses_that_produced_a_result():
    from hstk.engine import NeedEvidence

    @rule("r.ev", "1")
    def r(ctx, clause):
        raise NeedEvidence("thiếu")

    res = run_audit(_profile(), [], [_pack(_clause("C1", rule_id="r.ev"), _clause("C2", requires=["khong_co"]))])
    assert res.machine_clauses == 2 and res.clauses_checked == 0 and res.not_applicable == []
