"""Audit report: counts, Markdown rendering, and the three per-run files."""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import hstk
from hstk.contracts import (ApprovalStatus, CheckKind, Fact, Finding, Result, RulePack,
                            SafeState, Waiver)
from hstk.engine import AuditResult
from hstk.profile import PROFILE_DIR, DossierProfile

_SEVERITY_ORDER = {"BLOCKER": 0, "MAJOR": 1, "MINOR": 2}


@dataclass
class Counts:
    machine_open: int
    machine_waived: int
    human_open: int
    unruled: int
    need_evidence: int
    pending_machine: int = 0


def counts(result: AuditResult, packs: list[RulePack], mark: str) -> Counts:
    fails = [f for f in result.findings if f.result == Result.FAIL]
    unruled_ids = {c.clause_id for c in result.unruled}
    crashed = [f for f in result.findings
               if f.state == SafeState.NEEDS_RULE_REVIEW and f.clause_id not in unruled_ids]
    pending = sum(
        1 for p in packs for c in p.clauses
        if c.check_kind == CheckKind.MACHINE and c.approval_status != ApprovalStatus.APPROVED
        and mark in c.applies_to_marks
    )
    return Counts(
        machine_open=sum(1 for f in fails if not f.waived),
        machine_waived=sum(1 for f in fails if f.waived),
        human_open=len(result.human_items),
        unruled=len(result.unruled) + len(crashed),
        need_evidence=sum(1 for f in result.findings if f.state == SafeState.NEEDS_EVIDENCE),
        pending_machine=pending,
    )


def summary_lines(c: Counts) -> list[str]:
    lines = [
        f"Phát hiện của luật máy: {c.machine_open + c.machine_waived} (đã giữ nguyên: {c.machine_waived})"
        f" · Mục kiểm có người còn mở: {c.human_open}"
        f" · Điều khoản chưa có luật: {c.unruled}"
        f" · Thiếu dữ kiện: {c.need_evidence}"
    ]
    if c.pending_machine:
        lines.append(f"{c.pending_machine} luật máy chưa được duyệt nên chưa chạy.")
    return lines


def _where(f: Finding) -> str:
    if not f.locators:
        return "—"
    loc = f.locators[0]
    return f"{loc.document} (tờ {loc.sheet})" if loc.sheet is not None else loc.document


def _sort_key(f: Finding) -> tuple:
    loc = f.locators[0] if f.locators else None
    return (_SEVERITY_ORDER[f.severity.value],
            loc.sheet if loc and loc.sheet is not None else 10**9,
            loc.document if loc else "", f.finding_id)


def _cell(text: str) -> str:
    return text.replace("|", "\\|").replace("\n", " ")


def _table(findings: list[Finding]) -> list[str]:
    rows = ["| Mức | Tờ/tài liệu | Điều khoản | Nội dung | Mã phát hiện |", "|---|---|---|---|---|"]
    for f in sorted(findings, key=_sort_key):
        rows.append(f"| {f.severity.value} | {_cell(_where(f))} | {f.clause_id} | "
                    f"{_cell(f.message)} | {f.finding_id} |")
    return rows


def render_markdown(profile: DossierProfile, result: AuditResult, run_id: str,
                    packs: list[RulePack], waivers: list[Waiver]) -> str:
    c = counts(result, packs, profile.mark)
    out = [f"# Báo cáo rà soát hồ sơ — {run_id}", "",
           "| Mục | Giá trị |", "|---|---|",
           f"| Sản phẩm | {_cell(profile.product_name)} |",
           f"| Dấu | {profile.mark} |",
           f"| Văn bản áp dụng | {profile.regulation} |",
           f"| Phiên bản hstk | {hstk.__version__} |"]
    for p in packs:
        machine = [x for x in p.clauses if x.check_kind == CheckKind.MACHINE]
        ok = sum(1 for x in machine if x.approval_status == ApprovalStatus.APPROVED)
        out.append(f"| Gói luật | {p.pack_id} edition {p.edition} (luật máy đã duyệt {ok}/{len(machine)}) |")
    out += ["", *summary_lines(c), ""]

    fails = [f for f in result.findings if f.result == Result.FAIL]
    open_fails = [f for f in fails if not f.waived]
    waived = [f for f in fails if f.waived]
    out += ["## Phát hiện của luật máy còn mở", ""]
    out += _table(open_fails) if open_fails else ["Không có."]

    other = [f for f in result.findings
             if f.state in (SafeState.NEEDS_EVIDENCE, SafeState.NEEDS_RULE_REVIEW)]
    out += ["", "## Thiếu dữ kiện hoặc cần xem lại luật", ""]
    out += _table(other) if other else ["Không có."]

    out += ["", "## Mục kiểm có người còn mở", ""]
    out += [f"- {h.clause_id} — {h.scope}" for h in result.human_items] or ["Không có."]

    out += ["", "## Phát hiện đã giữ nguyên", ""]
    by_id = {w.finding_id: w for w in waivers}
    out += [f"- {f.finding_id} ({f.clause_id}): {f.message} — lý do: {f.waiver_reason}"
            f" ({by_id[f.finding_id].decided_by}, {by_id[f.finding_id].decided_on})"
            for f in sorted(waived, key=_sort_key)] or ["Không có."]

    known = {f.finding_id for f in result.findings}
    stale = [w for w in waivers if w.finding_id not in known]
    out += ["", "## Quyết định không còn khớp phát hiện nào", ""]
    out += [f"- {w.finding_id}: {w.reason} ({w.decided_by}, {w.decided_on})" for w in stale] or ["Không có."]
    return "\n".join(out) + "\n"


def _jsonl(rows: list[dict]) -> str:
    return "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in rows)


def write_run(profile: DossierProfile, facts: list[Fact], result: AuditResult, run_id: str,
              packs: list[RulePack], waivers: list[Waiver]) -> dict[str, Path]:
    base = Path(profile.root) / PROFILE_DIR
    paths = {
        "facts": base / "du_kien" / f"{run_id}.jsonl",
        "findings": base / "phat_hien" / f"{run_id}.jsonl",
        "report": base / "bao_cao" / f"AUDIT_{run_id}.md",
    }
    for p in paths.values():
        p.parent.mkdir(parents=True, exist_ok=True)
    paths["facts"].write_text(
        _jsonl([f.model_dump(mode="json") for f in sorted(facts, key=lambda f: f.fact_id)]),
        encoding="utf-8")
    paths["findings"].write_text(
        _jsonl([f.model_dump(mode="json") for f in result.findings]), encoding="utf-8")
    paths["report"].write_text(render_markdown(profile, result, run_id, packs, waivers),
                               encoding="utf-8")
    return paths
