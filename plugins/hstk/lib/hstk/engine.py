"""Deterministic rule engine: registry, context, run_audit."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, Iterable

import hstk
from hstk.contracts import (
    CheckKind,
    Clause,
    Fact,
    Finding,
    Result,
    RulePack,
    SafeState,
    make_finding_id,
)
from hstk.profile import DossierProfile
from hstk.rulepack import runnable_clauses


class NeedEvidence(Exception):
    """Raised by a rule that cannot decide without evidence it does not have."""


@dataclass
class Violation:
    message: str
    facts: list[Fact] = field(default_factory=list)


class RuleContext:
    def __init__(self, profile: DossierProfile, facts: list[Fact]):
        self.profile = profile
        self._by_kind: dict[str, list[Fact]] = {}
        for f in sorted(facts, key=lambda f: f.fact_id):
            self._by_kind.setdefault(f.kind, []).append(f)

    def facts(self, kind: str) -> list[Fact]:
        return list(self._by_kind.get(kind, []))

    def has(self, kind: str) -> bool:
        return bool(self._by_kind.get(kind))


RuleFn = Callable[[RuleContext, Clause], Iterable[Violation]]
REGISTRY: dict[str, tuple[RuleFn, str]] = {}


def rule(rule_id: str, version: str) -> Callable[[RuleFn], RuleFn]:
    def deco(fn: RuleFn) -> RuleFn:
        if rule_id in REGISTRY:
            raise ValueError(f"Luật {rule_id} đã được đăng ký")
        REGISTRY[rule_id] = (fn, version)
        return fn

    return deco


@dataclass
class AuditResult:
    findings: list[Finding]
    human_items: list[Clause]
    unruled: list[Clause]
    clauses_run: int
    # (clause, dotted profile path that is empty) for each approved clause skipped by requires_profile
    not_applicable: list[tuple[Clause, str]] = field(default_factory=list)
    machine_clauses: int = 0  # approved MACHINE clauses of the mark, whether or not they could run
    clauses_checked: int = 0  # of those, the ones that produced a result (not skipped, not short of evidence)


def _finding(clause: Clause, result: Result, state: SafeState, message: str,
             facts: list[Fact] | None = None) -> Finding:
    facts = facts or []
    entry = REGISTRY.get(clause.rule_id) if clause.rule_id else None
    fact_ids = [f.fact_id for f in facts]
    return Finding(
        finding_id=make_finding_id(clause.clause_id, fact_ids, message),
        clause_id=clause.clause_id,
        rule_id=clause.rule_id if entry else None,
        rule_version=entry[1] if entry else None,
        result=result,
        severity=clause.severity,
        state=state,
        message=message,
        fact_ids=fact_ids,
        locators=[f.locator for f in facts],
        created_by=f"engine@{hstk.__version__}",
    )


def _empty_required(profile: DossierProfile, clause: Clause) -> str | None:
    """None when the clause applies; else the (dotted) part of its requires_profile path that is None or an empty
    list/str/dict. ValueError when the path names no field."""
    path = clause.params.get("requires_profile")
    if not path:
        return None
    node, walked = profile, []
    for part in str(path).split("."):
        if not hasattr(node, part):
            raise ValueError(f"requires_profile «{path}»: không có trường «{part}» trên hồ sơ")
        node = getattr(node, part)
        walked.append(part)
        if node is None:
            return ".".join(walked)
    return ".".join(walked) if isinstance(node, (list, tuple, str, dict, set)) and len(node) == 0 else None


def run_audit(profile: DossierProfile, facts: list[Fact], packs: list[RulePack]) -> AuditResult:
    ctx = RuleContext(profile, facts)
    findings: list[Finding] = []
    human: list[Clause] = []
    unruled: list[Clause] = []
    skipped: list[tuple[Clause, str]] = []
    run = machine = checked = 0
    for clause in runnable_clauses(packs, profile.mark):
        if clause.check_kind == CheckKind.HUMAN:
            human.append(clause)
            continue
        machine += 1
        try:
            empty = _empty_required(profile, clause)
            if empty is not None:
                skipped.append((clause, empty))
                continue
        except ValueError as exc:  # a typo in the path must not silently disable the clause
            findings.append(_finding(
                clause, Result.INDETERMINATE, SafeState.NEEDS_RULE_REVIEW,
                f"Điều khoản {clause.clause_id}: {exc}"))
            continue
        entry = REGISTRY.get(clause.rule_id or "")
        if entry is None:
            unruled.append(clause)
            findings.append(_finding(
                clause, Result.INDETERMINATE, SafeState.NEEDS_RULE_REVIEW,
                f"Điều khoản {clause.clause_id}: chưa có luật «{clause.rule_id}» để kiểm."))
            continue
        missing = [k for k in clause.required_fact_kinds if not ctx.has(k)]
        if missing:
            findings.append(_finding(
                clause, Result.INDETERMINATE, SafeState.NEEDS_EVIDENCE,
                f"Điều khoản {clause.clause_id}: thiếu dữ kiện loại {', '.join(missing)}."))
            continue
        run += 1
        try:
            violations = list(entry[0](ctx, clause))
            for v in violations:
                if not isinstance(v, Violation):
                    raise TypeError(f"luật trả về {type(v).__name__}, cần Violation")
        except NeedEvidence as exc:
            findings.append(_finding(
                clause, Result.INDETERMINATE, SafeState.NEEDS_EVIDENCE,
                f"Điều khoản {clause.clause_id}: {exc}"))
            continue
        except Exception as exc:  # noqa: BLE001 - isolate faulty rules
            findings.append(_finding(
                clause, Result.INDETERMINATE, SafeState.NEEDS_RULE_REVIEW,
                f"Luật {clause.rule_id} lỗi khi chạy: {type(exc).__name__}: {exc}"))
            continue
        checked += 1
        for v in violations:
            findings.append(_finding(
                clause, Result.FAIL, SafeState.NEEDS_HUMAN_RELEASE, v.message, v.facts))
    findings.sort(key=lambda f: (f.clause_id, f.finding_id))
    human.sort(key=lambda c: c.clause_id)
    unruled.sort(key=lambda c: c.clause_id)
    skipped.sort(key=lambda x: x[0].clause_id)
    return AuditResult(findings, human, unruled, run, skipped, machine, checked)
