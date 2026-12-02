"""Shared pieces of the rule-pack generators: merge source quotes, merge the CEO's decisions, write the file."""
import hashlib
import json
import sys
from pathlib import Path

NOT_VERIFIED = "CHƯA ĐỐI CHIẾU"
CHANGED_LABEL = "CHƯA ĐỐI CHIẾU (nội dung đã đổi sau lần đối chiếu)"
NOBODY_LABEL = "CHƯA ĐỐI CHIẾU (thiếu người/ngày đối chiếu)"
DIFF_LABEL = "LỆCH BẢN GỐC, chưa đối chiếu lại"
STATUSES = ("UNVERIFIED", "VERIFIED", "DIFF")
ENTRY_KEYS = ("clause_id", "source_ref", "page", "quote", "content_sha256", "status")
DECISION_KEYS = ("clause_id", "status", "approved_by", "decided_on")
NO_PERSON = "thiếu người/ngày đối chiếu"
CHANGED = "nội dung đã đổi sau lần đối chiếu"


def read_json(path: Path) -> dict | None:
    """The JSON object at path, or None when the file does not exist."""
    path = Path(path)
    if not path.is_file():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def content_sha256(source_ref: str, page: int, quote: str, segments: list | None = None) -> str:
    """Hash of everything a verifier checks against the original: reference, page, quote and the
    reference and page of each segment, in order (an entry without segments hashes the first three only)."""
    text = source_ref + "\n" + str(page) + "\n" + quote
    for seg in segments or []:
        text += "\n" + str(seg["ref"]) + "\n" + str(seg["page"])
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


CLAUSE_HASH_KEYS = (("kind", "check_kind"), ("rule_id", "rule_id"), ("params", "params"), ("severity", "severity"),
                    ("marks", "applies_to_marks"), ("scope", "scope"), ("required_fact_kinds", "required_fact_kinds"),
                    ("source_ref", "source_ref"), ("source_page", "source_page"), ("source_quote", "source_quote"))


def clause_sha256(clause: dict) -> str:
    """Hash of what a CEO approval covers: the generated clause's kind, rule, parameters, severity, marks, scope,
    required fact kinds and source (not its approval state, test cases or verification label)."""
    material = {name: clause.get(key) for name, key in CLAUSE_HASH_KEYS}
    text = json.dumps(material, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _need(d: dict, keys: tuple, what: str) -> None:
    for key in keys:
        if key not in d:
            raise ValueError(f"{what} thiếu khoá bắt buộc «{key}»")


def verified_problem(entry: dict) -> str | None:
    """For a VERIFIED entry: None when the verification is valid, else why it is void. Not for other statuses."""
    if not str(entry.get("verified_by") or "").strip() or not str(entry.get("verified_on") or "").strip():
        return NO_PERSON
    if entry.get("verified_sha256") != entry["content_sha256"]:
        return CHANGED
    return None


def _entries_by_clause(sources: dict) -> dict:
    by_id: dict = {}
    for e in sources.get("entries", []):
        _need(e, ("clause_id",), "Mục nguồn trích dẫn")
        cid = e["clause_id"]
        _need(e, ENTRY_KEYS, f"Mục nguồn của {cid}")
        if cid in by_id:
            raise ValueError(f"Nguồn trích dẫn có hai mục cho điều khoản {cid}")
        if e["status"] not in STATUSES:
            raise ValueError(f"Trạng thái nguồn không hợp lệ cho {cid}: {e['status']}")
        if e["content_sha256"] != content_sha256(e["source_ref"], e["page"], e["quote"], e.get("segments")):
            raise ValueError(f"Nội dung nguồn của {cid} (tham chiếu, trang, trích dẫn, đoạn) không khớp content_sha256. "
                             "Chỉ sửa khi đối chiếu lại bản gốc, rồi tính lại content_sha256 và đối chiếu lại.")
        by_id[cid] = e
    return by_id


def merge_sources(pack: dict, sources: dict) -> None:
    """Give every clause its quote, reference, page and verification label from the source registry.

    A VERIFIED entry that is no longer bound to its content counts as not verified; a warning is printed
    and generation goes on (the approval gate then blocks the clause)."""
    if sources.get("pack_id") != pack["pack_id"]:
        raise ValueError(f"Tệp nguồn thuộc gói {sources.get('pack_id')}, không phải gói {pack['pack_id']}")
    by_id = _entries_by_clause(sources)
    ids = {c["clause_id"] for c in pack["clauses"]}
    stray = sorted(set(by_id) - ids)
    if stray:
        raise ValueError(f"Nguồn trích dẫn cho điều khoản không có trong gói: {', '.join(stray)}")
    for clause in pack["clauses"]:
        e = by_id.get(clause["clause_id"])
        if e is None:
            raise ValueError(f"Điều khoản {clause['clause_id']} chưa có mục nguồn trích dẫn")
        clause["source_quote"] = e["quote"]
        clause["source_ref"] = e["source_ref"]
        clause["source_page"] = e["page"]
        if e["status"] == "DIFF":
            clause["source_verified"] = DIFF_LABEL
        elif e["status"] == "UNVERIFIED":
            clause["source_verified"] = NOT_VERIFIED
        else:
            problem = verified_problem(e)
            if problem is None:
                clause["source_verified"] = f"{e['verified_by']}, {e['verified_on']}"
            else:
                clause["source_verified"] = NOBODY_LABEL if problem == NO_PERSON else CHANGED_LABEL
                print(f"Cảnh báo: nguồn của {clause['clause_id']} ghi VERIFIED nhưng {problem}; "
                      "coi như chưa đối chiếu.", file=sys.stderr)


def source_state(entry: dict | None) -> str:
    """'VERIFIED' when the entry counts as verified, otherwise a Vietnamese description of why not."""
    if entry is None:
        return "không có mục nguồn"
    if entry.get("status") != "VERIFIED":
        return f"trạng thái {entry.get('status')}"
    problem = verified_problem(entry)
    return "VERIFIED" if problem is None else f"VERIFIED nhưng {problem}"


def merge_approvals(pack: dict, approvals: dict | None, sources: dict | None = None,
                    label: str = "Tệp duyệt") -> None:
    """Merge the CEO's recorded decisions (data, never a hand edit of the pack) into the clauses.

    A pack with requires_source_verification accepts APPROVED only for a clause whose source entry counts as
    verified (status VERIFIED, person and date present, verified_sha256 equal to content_sha256)."""
    if approvals is None:
        return  # no decisions recorded: every clause stays PENDING
    if approvals.get("pack_id") != pack["pack_id"]:
        raise ValueError(f"{label} thuộc gói {approvals.get('pack_id')}, không phải gói {pack['pack_id']}")
    if approvals.get("edition") != pack["edition"]:
        # a new edition never inherits the decisions of an older one: everything waits for a fresh approval
        print(f"Cảnh báo: {label} thuộc ấn bản {approvals.get('edition')}, gói là ấn bản {pack['edition']}; "
              "mọi điều khoản về PENDING và chờ CEO duyệt lại.", file=sys.stderr)
        return
    entries = {e["clause_id"]: e for e in (sources or {}).get("entries", []) if "clause_id" in e}
    by_id = {c["clause_id"]: c for c in pack["clauses"]}
    for d in approvals.get("decisions", []):
        _need(d, ("clause_id",), f"Quyết định trong {label}")
        _need(d, DECISION_KEYS, f"Quyết định duyệt {d['clause_id']}")
        clause = by_id.get(d["clause_id"])
        if clause is None:
            raise ValueError(f"Quyết định duyệt cho điều khoản không có trong gói: {d['clause_id']}")
        if d["status"] not in ("APPROVED", "REJECTED"):
            raise ValueError(f"Trạng thái duyệt không hợp lệ cho {d['clause_id']}: {d['status']}")
        if d["status"] == "APPROVED" and d.get("clause_sha256") and d["clause_sha256"] != clause_sha256(clause):
            print(f"Cảnh báo: điều khoản {d['clause_id']} đã đổi nội dung sau quyết định duyệt (băm không khớp) "
                  "mà ấn bản không tăng; điều khoản về PENDING và chờ CEO duyệt lại.", file=sys.stderr)
            continue
        if d["status"] == "APPROVED" and pack.get("requires_source_verification"):
            state = source_state(entries.get(d["clause_id"]))
            if state != "VERIFIED":
                raise ValueError(f"Không thể duyệt {d['clause_id']}: nguồn trích dẫn chưa được đối chiếu "
                                 f"({state}; cần VERIFIED, có người, ngày và verified_sha256 khớp nội dung).")
        clause["approval_status"] = d["status"]
        clause["approved_by"] = f"{d['approved_by']}, {d['decided_on']}"


def dump(pack: dict, path: Path) -> None:
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(pack, ensure_ascii=False, indent=2) + "\n")
