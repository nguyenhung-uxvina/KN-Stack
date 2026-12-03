"""Data contracts shared by every hstk module."""
from __future__ import annotations

import hashlib
from enum import Enum
from typing import Any

from pydantic import BaseModel, ConfigDict, field_validator, model_validator

VALID_MARKS = {"T", "A", "B"}


class SafeState(str, Enum):
    NEEDS_EVIDENCE = "NEEDS_EVIDENCE"
    NEEDS_RECOGNITION_REVIEW = "NEEDS_RECOGNITION_REVIEW"
    NEEDS_RULE_REVIEW = "NEEDS_RULE_REVIEW"
    NEEDS_CONTEXT = "NEEDS_CONTEXT"
    CONTESTED = "CONTESTED"
    NEEDS_HUMAN_RELEASE = "NEEDS_HUMAN_RELEASE"
    RELEASED = "RELEASED"
    REWORK = "REWORK"
    ABSTAINED = "ABSTAINED"


class Result(str, Enum):
    PASS = "PASS"
    FAIL = "FAIL"
    INDETERMINATE = "INDETERMINATE"


class Severity(str, Enum):
    BLOCKER = "BLOCKER"
    MAJOR = "MAJOR"
    MINOR = "MINOR"


class ApprovalStatus(str, Enum):
    PENDING = "PENDING"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"


class CheckKind(str, Enum):
    MACHINE = "MACHINE"
    HUMAN = "HUMAN"


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Locator(_Model):
    document: str  # path relative to dossier root, '/' separators
    sheet: int | None = None
    handle: str | None = None
    page: int | None = None
    paragraph: int | None = None


class Fact(_Model):
    fact_id: str  # f"{kind}:{locator.document}:{own key}", stable across runs
    kind: str
    locator: Locator
    value: dict[str, Any]
    unit: str | None = None
    extractor: str  # e.g. "dxf_sheet@0.1.0"
    quality: str = "CLEAN"  # CLEAN | MISSING_FRAME | UNREADABLE


class Clause(_Model):
    clause_id: str
    issuing_authority: str
    standard_code: str
    edition: str
    effective_date: str
    scope: str
    check_kind: CheckKind
    rule_id: str | None  # required when check_kind == MACHINE
    severity: Severity
    required_fact_kinds: list[str] = []
    params: dict[str, Any] = {}
    source_quote: str
    source_verified: str
    applies_to_marks: list[str]  # non-empty subset of ["T", "A", "B"]
    test_cases: list[dict[str, Any]] = []
    approval_status: ApprovalStatus = ApprovalStatus.PENDING
    approved_by: str | None = None
    source_ref: str | None = None  # e.g. "Điều 17 khoản 3"
    source_page: int | None = None
    revised_in: str | None = None  # edition in which the clause last changed (set only when it changed)

    @field_validator("applies_to_marks")
    @classmethod
    def _marks(cls, v: list[str]) -> list[str]:
        if not v:
            raise ValueError("applies_to_marks must not be empty")
        bad = set(v) - VALID_MARKS
        if bad:
            raise ValueError(f"invalid marks: {sorted(bad)}")
        return v

    @model_validator(mode="after")
    def _machine_needs_rule(self) -> "Clause":
        if self.check_kind == CheckKind.MACHINE and not self.rule_id:
            raise ValueError("rule_id is required when check_kind is MACHINE")
        return self


class RulePack(_Model):
    pack_id: str
    pack_title: str
    edition: str
    owner: str
    requires_source_verification: bool = False
    clauses: list[Clause]


class Finding(_Model):
    finding_id: str
    clause_id: str
    rule_id: str | None
    rule_version: str | None
    result: Result
    severity: Severity
    state: SafeState
    message: str  # Vietnamese
    fact_ids: list[str]
    locators: list[Locator]
    created_by: str  # "engine@0.1.0"
    waived: bool = False
    waiver_reason: str | None = None


class Waiver(_Model):
    finding_id: str
    decided_by: str
    decided_on: str
    reason: str


def make_finding_id(clause_id: str, fact_ids: list[str], message: str) -> str:
    """sha1(clause_id|sorted(fact_ids)|message)[:12]; order of fact_ids is irrelevant."""
    raw = clause_id + "|" + ",".join(sorted(fact_ids)) + "|" + message
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()[:12]
