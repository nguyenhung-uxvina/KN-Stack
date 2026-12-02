import pytest
from pydantic import ValidationError

from hstk.contracts import (
    ApprovalStatus,
    CheckKind,
    Clause,
    Fact,
    Finding,
    Locator,
    Result,
    SafeState,
    Severity,
    make_finding_id,
)


def _clause(**over):
    base = dict(
        clause_id="C1",
        issuing_authority="WX",
        standard_code="NB-01",
        edition="1",
        effective_date="2026-01-01",
        scope="sheet",
        check_kind=CheckKind.MACHINE,
        rule_id="r1",
        severity=Severity.MAJOR,
        source_quote="q",
        source_verified="2026-01-01",
        applies_to_marks=["T", "A"],
    )
    base.update(over)
    return Clause(**base)


def _finding(fact_ids):
    return Finding(
        finding_id=make_finding_id("C1", fact_ids, "msg"),
        clause_id="C1",
        rule_id="r1",
        rule_version="1",
        result=Result.FAIL,
        severity=Severity.MAJOR,
        state=SafeState.NEEDS_HUMAN_RELEASE,
        message="msg",
        fact_ids=fact_ids,
        locators=[Locator(document="a/b.dxf")],
        created_by="engine@0.1.0",
    )


def test_finding_id_is_stable():
    a = _finding(["f:1", "f:2"])
    b = _finding(["f:2", "f:1"])
    assert a.finding_id == b.finding_id
    assert len(a.finding_id) == 12


def test_machine_clause_requires_rule_id():
    with pytest.raises(ValidationError):
        _clause(check_kind=CheckKind.MACHINE, rule_id=None)
    assert _clause(check_kind=CheckKind.HUMAN, rule_id=None).rule_id is None
    assert _clause().approval_status == ApprovalStatus.PENDING


def test_marks_validated():
    with pytest.raises(ValidationError):
        _clause(applies_to_marks=["X"])
    with pytest.raises(ValidationError):
        _clause(applies_to_marks=[])


def test_extra_fields_forbidden():
    with pytest.raises(ValidationError):
        Fact(
            fact_id="k:d:1",
            kind="k",
            locator=Locator(document="d"),
            value={},
            extractor="x@0.1.0",
            foo=1,
        )
