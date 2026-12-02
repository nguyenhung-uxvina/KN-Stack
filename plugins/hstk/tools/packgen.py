"""Shared pieces of the rule-pack generators: merge source quotes, merge the CEO's decisions, write the file."""
import hashlib
import json
import sys
from pathlib import Path

NOT_VERIFIED = "CHƯA ĐỐI CHIẾU"
DIFF_LABEL = "LỆCH BẢN GỐC, chưa đối chiếu lại"
STATUSES = ("UNVERIFIED", "VERIFIED", "DIFF")


def read_json(path: Path) -> dict | None:
    """The JSON object at path, or None when the file does not exist."""
    path = Path(path)
    if not path.is_file():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def quote_sha256(quote: str) -> str:
    return hashlib.sha256(quote.encode("utf-8")).hexdigest()


def _entries_by_clause(sources: dict) -> dict:
    by_id: dict = {}
    for e in sources.get("entries", []):
        cid = e["clause_id"]
        if cid in by_id:
            raise ValueError(f"Nguồn trích dẫn có hai mục cho điều khoản {cid}")
        if e.get("status") not in STATUSES:
            raise ValueError(f"Trạng thái nguồn không hợp lệ cho {cid}: {e.get('status')}")
        if e.get("quote_sha256") != quote_sha256(e["quote"]):
            raise ValueError(f"Trích dẫn của {cid} đã bị sửa: quote_sha256 không khớp với nội dung. "
                             "Chỉ sửa trích dẫn khi đối chiếu lại bản gốc, rồi tính lại quote_sha256.")
        by_id[cid] = e
    return by_id


def merge_sources(pack: dict, sources: dict) -> None:
    """Give every clause its quote, reference, page and verification label from the source registry."""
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
        if e["status"] == "VERIFIED":
            clause["source_verified"] = f"{e['verified_by']}, {e['verified_on']}"
        elif e["status"] == "DIFF":
            clause["source_verified"] = DIFF_LABEL
        else:
            clause["source_verified"] = NOT_VERIFIED


def merge_approvals(pack: dict, approvals: dict | None, sources: dict | None = None,
                    label: str = "Tệp duyệt") -> None:
    """Merge the CEO's recorded decisions (data, never a hand edit of the pack) into the clauses.

    A pack with requires_source_verification accepts APPROVED only for a clause whose source is VERIFIED."""
    if approvals is None:
        return  # no decisions recorded: every clause stays PENDING
    if approvals.get("pack_id") != pack["pack_id"]:
        raise ValueError(f"{label} thuộc gói {approvals.get('pack_id')}, không phải gói {pack['pack_id']}")
    if approvals.get("edition") != pack["edition"]:
        # a new edition never inherits the decisions of an older one: everything waits for a fresh approval
        print(f"Cảnh báo: {label} thuộc ấn bản {approvals.get('edition')}, gói là ấn bản {pack['edition']}; "
              "mọi điều khoản về PENDING và chờ CEO duyệt lại.", file=sys.stderr)
        return
    status_of = {e["clause_id"]: e["status"] for e in (sources or {}).get("entries", [])}
    by_id = {c["clause_id"]: c for c in pack["clauses"]}
    for d in approvals.get("decisions", []):
        clause = by_id.get(d["clause_id"])
        if clause is None:
            raise ValueError(f"Quyết định duyệt cho điều khoản không có trong gói: {d['clause_id']}")
        if d["status"] not in ("APPROVED", "REJECTED"):
            raise ValueError(f"Trạng thái duyệt không hợp lệ cho {d['clause_id']}: {d['status']}")
        if d["status"] == "APPROVED" and pack.get("requires_source_verification"):
            state = status_of.get(d["clause_id"], "không có mục nguồn")
            if state != "VERIFIED":
                raise ValueError(f"Không thể duyệt {d['clause_id']}: nguồn trích dẫn chưa được đối chiếu "
                                 f"(trạng thái {state}, cần VERIFIED).")
        clause["approval_status"] = d["status"]
        clause["approved_by"] = f"{d['approved_by']}, {d['decided_on']}"


def dump(pack: dict, path: Path) -> None:
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(pack, ensure_ascii=False, indent=2) + "\n")
