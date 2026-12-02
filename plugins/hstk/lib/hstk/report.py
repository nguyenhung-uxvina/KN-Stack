"""Audit report: counts, Markdown rendering, and the three per-run files."""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import hstk
from hstk.contracts import (ApprovalStatus, CheckKind, Fact, Finding, Result, RulePack,
                            SafeState, Waiver)
from hstk.engine import AuditResult
from hstk.humancheck import HumanCheck, check_applies, clause_bindings
from hstk.profile import PROFILE_DIR, DossierProfile, undeclared_word_files
from hstk.rulepack import source_unverified

_SEVERITY_ORDER = {"BLOCKER": 0, "MAJOR": 1, "MINOR": 2}


@dataclass
class Counts:
    machine_open: int
    machine_waived: int
    human_open: int
    unruled: int
    need_evidence: int
    pending_machine: int = 0
    pending_human: int = 0
    human_done: int = 0
    human_failed: int = 0
    pending_source: int = 0
    not_applicable: int = 0  # approved machine clauses skipped because the profile does not declare what they need
    approved_machine: int = 0  # approved machine clauses of the mark
    checked: int = 0  # of those, the ones that produced a result


def _checks_by_open_clause(result: AuditResult, checks: list[HumanCheck] | None,
                           packs: list[RulePack], mark: str) -> dict[str, HumanCheck]:
    """Recorded checks that count: the clause is among the human items of this run and the check was recorded for
    this edition and this text of it (the others no longer apply)."""
    ids = {h.clause_id for h in result.human_items}
    bindings = clause_bindings(packs, mark)
    return {c.clause_id: c for c in checks or [] if c.clause_id in ids and check_applies(c, bindings)}


def pending_source_clauses(packs: list[RulePack], mark: str) -> list:
    """Clauses of source-verified packs that apply to the mark and whose source is not yet verified."""
    return [c for p in packs if p.requires_source_verification for c in p.clauses
            if mark in c.applies_to_marks and source_unverified(c)]


def counts(result: AuditResult, packs: list[RulePack], mark: str,
           checks: list[HumanCheck] | None = None) -> Counts:
    fails = [f for f in result.findings if f.result == Result.FAIL]
    done = _checks_by_open_clause(result, checks, packs, mark)
    unruled_ids = {c.clause_id for c in result.unruled}
    crashed = [f for f in result.findings
               if f.state == SafeState.NEEDS_RULE_REVIEW and f.clause_id not in unruled_ids]
    def pending(kind: CheckKind) -> int:
        return sum(1 for p in packs for c in p.clauses
                   if c.check_kind == kind and c.approval_status != ApprovalStatus.APPROVED
                   and mark in c.applies_to_marks)

    return Counts(
        machine_open=sum(1 for f in fails if not f.waived),
        machine_waived=sum(1 for f in fails if f.waived),
        human_open=len(result.human_items) - len(done),
        human_done=sum(1 for c in done.values() if c.result == "DAT"),
        human_failed=sum(1 for c in done.values() if c.result == "KHONG_DAT"),
        unruled=len(result.unruled) + len(crashed),
        need_evidence=sum(1 for f in result.findings if f.state == SafeState.NEEDS_EVIDENCE),
        pending_machine=pending(CheckKind.MACHINE),
        pending_human=pending(CheckKind.HUMAN),
        pending_source=len(pending_source_clauses(packs, mark)),
        not_applicable=len(result.not_applicable),
        approved_machine=result.machine_clauses,
        checked=result.clauses_checked,
    )


def summary_lines(c: Counts) -> list[str]:
    return [
        f"Phát hiện của luật máy: {c.machine_open + c.machine_waived} (đã giữ nguyên: {c.machine_waived})"
        f" · Mục kiểm có người còn mở: {c.human_open}"
        f" · đã kiểm đạt: {c.human_done}"
        f" · đã kiểm không đạt: {c.human_failed}"
        f" · Điều khoản chưa có luật hoặc luật lỗi: {c.unruled}"
        f" · Thiếu dữ kiện: {c.need_evidence}"
        f" · Điều khoản không áp dụng vì bản khai chưa khai: {c.not_applicable}"
        f" · Luật máy chưa duyệt: {c.pending_machine}"
        f" · Mục kiểm có người chưa duyệt: {c.pending_human}"
        + (f" · Điều khoản chờ đối chiếu nguồn: {c.pending_source}" if c.pending_source else "")
    ]


def banner(c: Counts, clauses_run: int) -> str | None:
    """«Nothing was checked» warnings: no rule ran for lack of approval, or approved rules produced no result
    (all skipped as not applicable or short of evidence)."""
    unchecked = (f"{c.approved_machine} luật máy đã duyệt nhưng không có luật nào cho kết quả "
                 f"({c.not_applicable} không áp dụng vì bản khai chưa khai, {c.need_evidence} thiếu dữ kiện)")
    if clauses_run == 0 and (c.pending_machine > 0 or c.pending_source > 0):
        source = f"; {c.pending_source} điều khoản chờ đối chiếu nguồn" if c.pending_source else ""
        extra = f"; {unchecked}" if c.approved_machine > 0 else ""
        return (f"CHƯA CÓ LUẬT NÀO CHẠY — {c.pending_machine} luật máy và {c.pending_human} mục kiểm có người "
                f"chưa được duyệt{source}{extra}. Kết quả dưới đây không nói lên hồ sơ đạt hay không.")
    if c.approved_machine > 0 and c.checked == 0:
        return (f"CHƯA CÓ LUẬT MÁY NÀO KIỂM ĐƯỢC HỒ SƠ — {unchecked}. "
                "Kết quả dưới đây không nói lên hồ sơ đạt hay không.")
    return None


def pending_note(c: Counts, clauses_run: int) -> str | None:
    if banner(c, clauses_run) or not (c.pending_machine or c.pending_human):
        return None
    return (f"{c.pending_machine} luật máy chưa được duyệt nên chưa chạy; "
            f"{c.pending_human} mục kiểm có người chưa được duyệt")


def status_lines(c: Counts, clauses_run: int) -> list[str]:
    """What the CLI prints: banner (if any), totals line, partial-pending note (if any)."""
    b, n = banner(c, clauses_run), pending_note(c, clauses_run)
    return [*([b] if b else []), *summary_lines(c), *([n] if n else [])]


def validate_run_id(run_id: str) -> None:
    bad = (not run_id or any(ch in '/\\:*?"<>|' or ord(ch) < 32 for ch in run_id)
           or run_id != run_id.strip() or run_id[0] == "." or run_id[-1] == ".")
    if bad:
        raise ValueError(f"Mã lần chạy không hợp lệ: {run_id!r} (không rỗng, không chứa / \\ : * ? \" < > |, "
                         "không có ký tự điều khiển, không bắt đầu hoặc kết thúc bằng dấu chấm hay khoảng trắng).")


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


def _table(findings: list[Finding], basis: dict[str, str]) -> list[str]:
    rows = ["| Mức | Tờ/tài liệu | Điều khoản | Căn cứ | Nội dung | Mã phát hiện |", "|---|---|---|---|---|---|"]
    for f in sorted(findings, key=_sort_key):
        rows.append(f"| {f.severity.value} | {_cell(_where(f))} | {f.clause_id} | {_cell(basis.get(f.clause_id, ''))} | "
                    f"{_cell(f.message)} | {f.finding_id} |")
    return rows


def render_markdown(profile: DossierProfile, result: AuditResult, run_id: str,
                    packs: list[RulePack], waivers: list[Waiver],
                    checks: list[HumanCheck] | None = None, origins: dict[str, str] | None = None) -> str:
    c = counts(result, packs, profile.mark, checks)
    ban = banner(c, result.clauses_run)
    out = [f"# Báo cáo rà soát hồ sơ — {run_id}", "", *([f"**{ban}**", ""] if ban else []),
           "| Mục | Giá trị |", "|---|---|",
           f"| Sản phẩm | {_cell(profile.product_name)} |",
           f"| Dấu | {profile.mark} |",
           f"| Văn bản áp dụng | {profile.regulation} |",
           f"| Phiên bản hstk | {hstk.__version__} |"]
    for p in packs:
        machine = [x for x in p.clauses if x.check_kind == CheckKind.MACHINE]
        ok = sum(1 for x in machine if x.approval_status == ApprovalStatus.APPROVED)
        sources = (f"; nguồn đã đối chiếu {sum(1 for x in p.clauses if not source_unverified(x))}/{len(p.clauses)}"
                   if p.requires_source_verification else "")
        origin = f"; tệp gói {origins[p.pack_id]}" if origins and p.pack_id in origins else ""
        out.append(f"| Gói luật | {p.pack_id} edition {p.edition} (luật máy đã duyệt {ok}/{len(machine)}{sources}{origin}) |")
    out += ["", *summary_lines(c)]
    if (n := pending_note(c, result.clauses_run)):
        out += ["", n]
    out.append("")

    basis = {x.clause_id: x.source_ref or "" for p in packs for x in p.clauses}
    fails = [f for f in result.findings if f.result == Result.FAIL]
    open_fails = [f for f in fails if not f.waived]
    waived = [f for f in fails if f.waived]
    out += ["## Phát hiện của luật máy còn mở", ""]
    if any(loc.paragraph is not None for f in result.findings for loc in f.locators):
        out += ["Ghi chú: «đoạn n» là số thứ tự đọc của đoạn trong tệp Word, đếm từ 0, tính cả đoạn rỗng và ô bảng.", ""]
    out += _table(open_fails, basis) if open_fails else ["Không có."]

    other = [f for f in result.findings
             if f.state in (SafeState.NEEDS_EVIDENCE, SafeState.NEEDS_RULE_REVIEW)]
    done = _checks_by_open_clause(result, checks, packs, profile.mark)
    by_clause = {h.clause_id: h for h in result.human_items}

    def _checked(c: HumanCheck) -> str:
        return (f"- {c.clause_id} — {by_clause[c.clause_id].scope} — kiểm bởi {_cell(c.checked_by)}, "
                f"ngày {c.checked_on}: {_cell(c.note)}")

    failed = [c for _, c in sorted(done.items()) if c.result == "KHONG_DAT"]
    passed = [c for _, c in sorted(done.items()) if c.result == "DAT"]
    out += ["", "## Mục kiểm có người: không đạt", ""]
    out += [_checked(c) for c in failed] or ["Không có."]
    out += ["", "## Thiếu dữ kiện hoặc cần xem lại luật", ""]
    out += _table(other, basis) if other else ["Không có."]

    out += ["", "## Mục kiểm có người còn mở", ""]
    out += [f"- {h.clause_id} — {h.scope}" for h in result.human_items if h.clause_id not in done] or ["Không có."]

    out += ["", "## Điều khoản không áp dụng vì bản khai hồ sơ chưa khai", "",
            "Điều khoản đã duyệt nhưng không chạy được vì bản khai khuôn chưa khai mục nó cần (không phải hồ sơ đạt):", ""]
    out += [f"- {x.clause_id} — chưa khai «{path}»" for x, path in result.not_applicable] or ["Không có."]

    out += ["", "## Điều khoản chờ đối chiếu nguồn", "",
            "Điều khoản của gói đang bật có trích dẫn chưa đối chiếu với văn bản gốc; chưa được duyệt để chạy:", ""]
    out += [f"- {x.clause_id} — {_cell(x.source_ref or '')} — trang {x.source_page} — {_cell(x.source_verified)}"
            for x in pending_source_clauses(packs, profile.mark)] or ["Không có."]

    out += ["", "## Tệp Word chưa khai trong bản khai (không được kiểm)", "",
            "Thông báo, không phải phát hiện: các tệp .docx dưới đây không được `documents` khai nên không được kiểm. "
            "Ở các tệp đã khai, chú thích chân trang (footnote), chú thích cuối bài (endnote), bình luận (comment) "
            "và chữ trong SmartArt không được đọc.", ""]
    out += [f"- {rel}" for rel in undeclared_word_files(profile)] or ["Không có."]

    out += ["", "## Mục kiểm có người đã kiểm: đạt", ""]
    out += [_checked(c) for c in passed] or ["Không có."]

    no_longer_applicable = [c for c in checks or [] if done.get(c.clause_id) is not c]
    out += ["", "## Kết quả kiểm có người không còn áp dụng", "",
            "Điều khoản không còn chạy, hoặc đã đổi nội dung hay ấn bản sau khi kiểm (hoặc kết quả ghi trước khi có "
            "ràng buộc này), kết quả không được tính:", ""]
    out += [f"- {c.clause_id}: {c.result} — {_cell(c.checked_by)}, {c.checked_on}: {_cell(c.note)}" for c in no_longer_applicable] or ["Không có."]

    out += ["", "## Phát hiện đã giữ nguyên", ""]
    by_id = {w.finding_id: w for w in waivers}
    out += [f"- {f.finding_id} ({f.clause_id}): {f.message} — lý do: {f.waiver_reason}"
            f" ({by_id[f.finding_id].decided_by}, {by_id[f.finding_id].decided_on})"
            for f in sorted(waived, key=_sort_key)] or ["Không có."]

    known = {f.finding_id for f in fails}
    stale = [w for w in waivers if w.finding_id not in known]
    out += ["", "## Quyết định không áp dụng được", "",
            "Quyết định không còn khớp phát hiện nào, hoặc khớp phát hiện không phải lỗi:", ""]
    out += [f"- {w.finding_id}: {w.reason} ({w.decided_by}, {w.decided_on})" for w in stale] or ["Không có."]
    return "\n".join(out) + "\n"


def _jsonl(rows: list[dict]) -> str:
    return "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in rows)


def write_run(profile: DossierProfile, facts: list[Fact], result: AuditResult, run_id: str,
              packs: list[RulePack], waivers: list[Waiver],
              checks: list[HumanCheck] | None = None, origins: dict[str, str] | None = None) -> dict[str, Path]:
    validate_run_id(run_id)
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
        encoding="utf-8", newline="\n")
    paths["findings"].write_text(
        _jsonl([f.model_dump(mode="json") for f in result.findings]), encoding="utf-8", newline="\n")
    paths["report"].write_text(render_markdown(profile, result, run_id, packs, waivers, checks, origins),
                               encoding="utf-8", newline="\n")
    return paths
