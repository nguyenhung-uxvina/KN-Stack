"""The trust chain of a rule pack: hashes of what a person approved or verified, and the run-time cross-check.

One definition for the generators (tools/packgen.py imports from here) and for load_packs: a clause of a pack
file may run as APPROVED only when the approvals file and, where required, the source registry in the same
pack directory vouch for exactly the clause as it is loaded. Nothing here reads a dossier."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

NO_PERSON = "thiếu người/ngày đối chiếu"
CHANGED = "nội dung đã đổi sau lần đối chiếu"
CLAUSE_HASH_KEYS = (("kind", "check_kind"), ("rule_id", "rule_id"), ("params", "params"), ("severity", "severity"),
                    ("marks", "applies_to_marks"), ("scope", "scope"), ("required_fact_kinds", "required_fact_kinds"),
                    ("source_ref", "source_ref"), ("source_page", "source_page"), ("source_quote", "source_quote"))


def content_sha256(source_ref: str, page: int, quote: str, segments: list | None = None) -> str:
    """Hash of everything a verifier checks against the original: reference, page, quote and the
    reference and page of each segment, in order (an entry without segments hashes the first three only)."""
    text = source_ref + "\n" + str(page) + "\n" + quote
    for seg in segments or []:
        text += "\n" + str(seg["ref"]) + "\n" + str(seg["page"])
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def clause_sha256(clause: dict) -> str:
    """Hash of what a CEO approval covers: the generated clause's kind, rule, parameters, severity, marks, scope,
    required fact kinds and source (not its approval state, test cases or verification label)."""
    material = {name: clause.get(key) for name, key in CLAUSE_HASH_KEYS}
    text = json.dumps(material, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def verified_problem(entry: dict) -> str | None:
    """For a VERIFIED entry: None when the verification is valid, else why it is void. Not for other statuses."""
    if not str(entry.get("verified_by") or "").strip() or not str(entry.get("verified_on") or "").strip():
        return NO_PERSON
    if entry.get("verified_sha256") != entry.get("content_sha256"):
        return CHANGED
    return None


def file_sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _read(path: Path, what: str) -> dict:
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    except (ValueError, OSError):
        raise ValueError(f"{what} không đọc được hoặc không phải JSON hợp lệ") from None
    if not isinstance(data, dict):
        raise ValueError(f"{what} phải là một đối tượng JSON")
    return data


def _clause_dict(clause) -> dict:
    return clause.model_dump(mode="json") if hasattr(clause, "model_dump") else dict(clause)


def _approval_problem(clause: dict, decisions: dict) -> str | None:
    d = decisions.get(clause["clause_id"])
    if d is None:
        return "không có quyết định duyệt trong tệp duyệt"
    if d.get("status") != "APPROVED":
        return f"quyết định trong tệp duyệt là {d.get('status')}, không phải APPROVED"
    if not d.get("clause_sha256"):
        return "quyết định duyệt không ghi băm điều khoản (clause_sha256)"
    if d["clause_sha256"] != clause_sha256(clause):
        return "nội dung điều khoản không còn khớp băm trong quyết định duyệt"
    return None


def _source_problem(clause: dict, entry: dict | None) -> str | None:
    if entry is None:
        return "không có mục nguồn trích dẫn"
    if entry.get("status") != "VERIFIED":
        return f"nguồn có trạng thái {entry.get('status')}, chưa VERIFIED"
    problem = verified_problem(entry)
    if problem is not None:
        return f"nguồn VERIFIED nhưng {problem}"
    try:
        recomputed = content_sha256(entry["source_ref"], entry["page"], entry["quote"], entry.get("segments"))
    except (KeyError, TypeError):
        return "mục nguồn thiếu tham chiếu, trang hoặc trích dẫn"
    if recomputed != entry.get("verified_sha256"):
        return "nội dung mục nguồn không khớp băm đã đối chiếu"
    if entry["quote"] != clause.get("source_quote"):
        return "trích dẫn của điều khoản khác trích dẫn đã đối chiếu"
    if entry["source_ref"] != clause.get("source_ref") or entry["page"] != clause.get("source_page"):
        return "căn cứ hoặc trang của điều khoản khác mục nguồn đã đối chiếu"
    return None


def _by_clause(rows) -> dict:
    if not isinstance(rows, list):
        return {}
    return {r["clause_id"]: r for r in rows if isinstance(r, dict) and "clause_id" in r}


def check_approved_clauses(pack, pack_dir: Path) -> None:
    """Raise ValueError (one Vietnamese line, naming the clause and the reason) unless every APPROVED clause of
    the loaded pack is vouched for by the approvals file and, when needed, the source registry beside it."""
    approved = [c for c in pack.clauses if getattr(c.approval_status, "value", c.approval_status) == "APPROVED"]
    if not approved:
        return
    pack_dir = Path(pack_dir)

    def refuse(cid: str, why: str) -> ValueError:
        return ValueError(f"Gói {pack.pack_id}: điều khoản {cid} ghi APPROVED nhưng {why}. "
                          "Không chạy gói này; sinh lại gói bằng bộ sinh.")

    first = approved[0].clause_id
    approvals_path = pack_dir / "approvals" / f"{pack.pack_id}.json"
    if not approvals_path.is_file():
        raise refuse(first, f"không có tệp duyệt approvals/{approvals_path.name}")
    try:
        approvals = _read(approvals_path, f"tệp duyệt {approvals_path.name}")
    except ValueError as exc:
        raise refuse(first, str(exc)) from None
    if approvals.get("pack_id") != pack.pack_id or approvals.get("edition") != pack.edition:
        raise refuse(first, f"tệp duyệt thuộc gói {approvals.get('pack_id')} ấn bản {approvals.get('edition')}, "
                            f"không phải gói {pack.pack_id} ấn bản {pack.edition}")
    decisions = _by_clause(approvals.get("decisions"))
    sources_path = pack_dir / "sources" / f"{pack.pack_id}.json"
    need_sources = bool(pack.requires_source_verification) or sources_path.is_file()
    entries: dict = {}
    if need_sources:
        if not sources_path.is_file():
            raise refuse(first, f"gói đòi đối chiếu nguồn nhưng không có tệp nguồn sources/{sources_path.name}")
        try:
            sources = _read(sources_path, f"tệp nguồn {sources_path.name}")
        except ValueError as exc:
            raise refuse(first, str(exc)) from None
        entries = _by_clause(sources.get("entries"))
    for c in approved:
        data = _clause_dict(c)
        why = _approval_problem(data, decisions)
        if why is None and need_sources:
            why = _source_problem(data, entries.get(c.clause_id))
        if why is not None:
            raise refuse(c.clause_id, why)
