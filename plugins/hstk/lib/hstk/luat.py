"""Rule governance (`python -m hstk luat ...`): list clauses, diff against the approved edition, ask for and
import the verification of source quotes, record the CEO's approvals as data.

These commands work on the pack directory (default_pack_dir(), HSTK_PACK_DIR) and are used while developing a
pack. They never read or write a dossier. Every write command validates first, then writes the registry or the
approvals file and the regenerated pack together; on any failure the files are restored byte for byte."""
from __future__ import annotations

import contextlib
import importlib.util
import inspect
import io
import json
import re
import sys
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from hstk.rulepack import default_pack_dir

GENERATORS = {"NOI_BO_WX": "build_noi_bo_pack", "TT05_2026": "build_tt05_pack"}
VERDICTS = ("MATCH", "DIFF")
IMAGE_DPI = 200
REQUEST_FILE = "YEU_CAU_DOI_CHIEU.md"
SAMPLE_FILE = "ket_qua_mau.json"
HISTORY_DIR = "_lich_su"


class LuatError(Exception):
    """A refusal: printed as one Vietnamese line, exit code 2; nothing on disk has changed."""


def _oneline(exc: Exception, limit: int = 300) -> str:
    return " ".join(str(exc).split())[:limit]


# ---- locating things -------------------------------------------------------------------------------

def _plugin_dir() -> Path:
    return Path(__file__).resolve().parents[2]


def _repo_root() -> Path | None:
    here = _plugin_dir()
    for p in (here, *here.parents):
        if (p / ".git").exists():
            return p
    return None


def _load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    saved = list(sys.path)
    try:
        spec.loader.exec_module(module)
    finally:
        sys.path[:] = saved  # a generator puts tools/ on sys.path when imported; do not keep it
    return module


def _packgen():
    """tools/packgen.py, shared with the generators (they import it by the name «packgen»)."""
    if "packgen" not in sys.modules:
        path = _plugin_dir() / "tools" / "packgen.py"
        module = importlib.util.module_from_spec(importlib.util.spec_from_file_location("packgen", path))
        sys.modules["packgen"] = module
        try:
            module.__spec__.loader.exec_module(module)
        except BaseException:
            sys.modules.pop("packgen", None)
            raise
    return sys.modules["packgen"]


_generators: dict = {}


def _generator(name: str):
    if name not in _generators:
        _packgen()
        _generators[name] = _load_module(f"hstk_tools_{GENERATORS[name]}", _plugin_dir() / "tools" / f"{GENERATORS[name]}.py")
    return _generators[name]


@dataclass
class Paths:
    name: str
    pack: Path
    approvals: Path
    sources: Path
    history: Path


def _pack_name(arg: str, writable: bool = False) -> str:
    name = (arg or "").strip()
    if name.lower().endswith(".json"):
        name = name[:-5]
    if not name or name.startswith(".") or any(ch in name for ch in "/\\:"):
        raise LuatError(f"Tên gói không hợp lệ: «{arg}». Chỉ ghi tên gói, ví dụ TT05_2026.")
    if writable and name not in GENERATORS:
        raise LuatError(f"Gói «{name}» không có bộ sinh trong tools/; các gói biết: {', '.join(sorted(GENERATORS))}.")
    return name


def _paths(arg: str, writable: bool = False) -> Paths:
    name = _pack_name(arg, writable)
    pack_dir = default_pack_dir()
    paths = Paths(name, pack_dir / f"{name}.json", pack_dir / "approvals" / f"{name}.json",
                  pack_dir / "sources" / f"{name}.json", pack_dir / "approvals" / HISTORY_DIR)
    if not paths.pack.is_file():
        raise LuatError(f"Không tìm thấy gói {name} trong {pack_dir}.")
    return paths


def _read_json(path: Path, what: str) -> dict | None:
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except (ValueError, OSError) as exc:
        raise LuatError(f"{what} {path.name} không đọc được hoặc không phải JSON hợp lệ: {_oneline(exc)}") from None
    if not isinstance(data, dict):
        raise LuatError(f"{what} {path.name} phải là một đối tượng JSON.")
    return data


def _dump_bytes(data: dict) -> bytes:
    return (json.dumps(data, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


def _edition_key(edition: str) -> tuple:
    return tuple(int(n) for n in re.findall(r"\d+", str(edition)))


class _Txn:
    """Writes files and restores every one of them (or removes it when new) if something fails later."""

    def __init__(self) -> None:
        self.saved: dict[Path, bytes | None] = {}
        self.new_dirs: list[Path] = []

    def write(self, path: Path, data: bytes) -> None:
        if path not in self.saved:
            self.saved[path] = path.read_bytes() if path.exists() else None
        if not path.parent.exists():
            self.new_dirs.append(path.parent)
            path.parent.mkdir(parents=True)
        path.write_bytes(data)

    def rollback(self) -> None:
        for path, old in self.saved.items():
            if old is None:
                path.unlink(missing_ok=True)
            else:
                path.write_bytes(old)
        for d in reversed(self.new_dirs):
            with contextlib.suppress(OSError):
                d.rmdir()


def _build(paths: Paths, quiet: bool = False) -> dict:
    """The pack the generator makes from the files now on disk (in memory; nothing is written)."""
    module = _generator(paths.name)
    args = [paths.approvals]
    if "sources_path" in inspect.signature(module.build).parameters:
        args.append(paths.sources)
    try:
        with (contextlib.redirect_stderr(io.StringIO()) if quiet else contextlib.nullcontext()):
            return module.build(*args)
    except (ValueError, OSError, KeyError, TypeError) as exc:
        raise LuatError(f"Không sinh được gói {paths.name}: {_oneline(exc)}") from None


def _sources(paths: Paths) -> dict:
    data = _read_json(paths.sources, "Tệp nguồn")
    if data is None:
        raise LuatError(f"Gói {paths.name} chưa có tệp nguồn trích dẫn ({paths.sources.name}).")
    if data.get("pack_id") != paths.name or not isinstance(data.get("entries"), list):
        raise LuatError(f"Tệp nguồn {paths.sources.name} không thuộc gói {paths.name} hoặc thiếu «entries».")
    return data


def _pack_needs_sources(paths: Paths) -> bool:
    pack = _read_json(paths.pack, "Gói")
    return bool(pack.get("requires_source_verification"))


# ---- luat list -------------------------------------------------------------------------------------

def _source_state(clause: dict, needs_sources: bool) -> str:
    if not needs_sources:
        return "—"
    label = str(clause.get("source_verified") or "").strip()
    if label.startswith("LỆCH"):
        return "LỆCH"
    if not label or label.startswith("CHƯA ĐỐI CHIẾU"):
        return "CHƯA ĐỐI CHIẾU"
    return "ĐÃ ĐỐI CHIẾU"


def cmd_list(pack_arg: str | None) -> int:
    if pack_arg:
        names = [_pack_name(pack_arg)]
    else:
        names = sorted(p.stem for p in default_pack_dir().glob("*.json"))
        if not names:
            raise LuatError(f"Không có gói nào trong {default_pack_dir()}.")
    for name in names:
        paths = _paths(name)
        pack = _read_json(paths.pack, "Gói")
        clauses = pack.get("clauses", [])
        needs = bool(pack.get("requires_source_verification"))
        counts = {s: sum(1 for c in clauses if c.get("approval_status") == s) for s in ("APPROVED", "PENDING", "REJECTED")}
        print(f"Gói {pack.get('pack_id')} — ấn bản {pack.get('edition')} — {len(clauses)} điều khoản "
              f"(APPROVED {counts['APPROVED']}, PENDING {counts['PENDING']}, REJECTED {counts['REJECTED']})"
              f"{' — cần đối chiếu nguồn' if needs else ''}")
        for c in clauses:
            print(" | ".join([c["clause_id"], c["check_kind"], c["approval_status"], _source_state(c, needs),
                              c.get("source_ref") or "—"]))
    return 0


# ---- luat diff -------------------------------------------------------------------------------------

def _decision_rows(data: dict, f: Path) -> list[dict]:
    """The decisions of an approvals file, each a JSON object with a clause_id; a malformed file is refused."""
    rows = data.get("decisions", [])
    if not isinstance(rows, list) or not all(isinstance(d, dict) and isinstance(d.get("clause_id"), str) for d in rows):
        raise LuatError(f"Tệp duyệt {f.name} sai dạng: «decisions» phải là danh sách đối tượng, mỗi đối tượng có clause_id.")
    return rows


def _approvals_file(f: Path, name: str) -> tuple[dict, list[dict]]:
    """(data, decisions) of an approvals file of pack name; refused when malformed or of another pack."""
    data = _read_json(f, "Tệp duyệt")
    if data.get("pack_id") != name:
        raise LuatError(f"Tệp duyệt {f.name} thuộc gói {data.get('pack_id')}, không phải gói {name}.")
    if not isinstance(data.get("edition"), str) or not data["edition"].strip():
        raise LuatError(f"Tệp duyệt {f.name} thiếu «edition» (ấn bản).")
    return data, _decision_rows(data, f)


def _reference_decisions(paths: Paths, edition: str) -> tuple[str, list[dict], Path] | None:
    """The newest edition (numeric order) STRICTLY OLDER than edition with at least one APPROVED decision, searched
    in the approvals file and in the history folder: (edition, decisions, file)."""
    files = []
    if paths.approvals.is_file():
        files.append(paths.approvals)
    if paths.history.is_dir():
        files += sorted(paths.history.glob(f"{paths.name}-*.json"))
    best = None
    for f in files:
        data, decisions = _approvals_file(f, paths.name)
        if not any(d.get("status") == "APPROVED" for d in decisions):
            continue
        key = _edition_key(data["edition"])
        if key >= _edition_key(edition):
            continue
        if best is None or key > best[0]:
            best = (key, str(data["edition"]), decisions, f)
    return None if best is None else best[1:]


def classify_diff(clauses: list[dict], ref_edition: str | None, ref_decisions: list[dict]) -> list[tuple[str, str]]:
    """[(label, clause_id)] with label in «thêm», «đổi», «bỏ», «không đổi»."""
    pg = _packgen()
    by_ref = {d["clause_id"]: d for d in ref_decisions}
    out = []
    for c in clauses:
        d = by_ref.get(c["clause_id"])
        if d is None:
            label = "thêm"
        elif d.get("clause_sha256"):
            label = "không đổi" if d["clause_sha256"] == pg.clause_sha256(c) else "đổi"
        else:
            rev = c.get("revised_in")
            label = "đổi" if rev and _edition_key(rev) > _edition_key(ref_edition) else "không đổi"
        out.append((label, c["clause_id"]))
    present = {c["clause_id"] for c in clauses}
    out += [("bỏ", cid) for cid in sorted(set(by_ref) - present)]
    return out


def current_decision_state(clause: dict, decision: dict | None) -> str:
    """The CEO's decision on this edition of the clause: «chưa quyết», «đã duyệt», «đã bác» or «đổi sau khi duyệt»."""
    if decision is None:
        return "chưa quyết"
    if decision.get("clause_sha256") != _packgen().clause_sha256(clause):
        return "đổi sau khi duyệt"
    return "đã duyệt" if decision.get("status") == "APPROVED" else "đã bác"


def _current_decisions(paths: Paths, edition: str) -> dict[str, dict]:
    """Decisions recorded for exactly this edition (none when the approvals file is of another edition)."""
    if not paths.approvals.is_file():
        return {}
    data, decisions = _approvals_file(paths.approvals, paths.name)
    return {d["clause_id"]: d for d in decisions} if data["edition"] == edition else {}


def cmd_diff(pack_arg: str) -> int:
    paths = _paths(pack_arg)
    pack = _read_json(paths.pack, "Gói")
    edition = str(pack.get("edition"))
    ref = _reference_decisions(paths, edition)
    if ref is None:
        print(f"Gói {paths.name} ấn bản {edition}: chưa có ấn bản cũ hơn nào được duyệt; mọi điều khoản là «thêm».")
        result = classify_diff(pack.get("clauses", []), None, [])
    else:
        ref_edition, decisions, f = ref
        print(f"Gói {paths.name} ấn bản {edition} so với ấn bản cũ hơn đã duyệt gần nhất {ref_edition} ({f.name}).")
        result = classify_diff(pack.get("clauses", []), ref_edition, decisions)
    current = _current_decisions(paths, edition)
    by_id = {c["clause_id"]: c for c in pack.get("clauses", [])}
    print("So với ấn bản cũ | Điều khoản | Quyết định của CEO cho ấn bản này")
    for label, cid in result:
        state = current_decision_state(by_id[cid], current.get(cid)) if cid in by_id else "—"
        print(f"{label} | {cid} | {state}")
    tally = {k: sum(1 for lab, _ in result if lab == k) for k in ("thêm", "đổi", "bỏ", "không đổi")}
    print("Tổng: " + ", ".join(f"{k} {v}" for k, v in tally.items()))
    return 0


# ---- luat verify-request ---------------------------------------------------------------------------

def _entry_pages(entry: dict) -> list[int]:
    return [entry["page"], *[s["page"] for s in entry.get("segments") or []]]


def _request_text(pack_id: str, sources: dict, entries: list[dict], pdf_name: str, pages: int, today: str) -> str:
    sep = sources.get("segment_separator", " [...] ")
    sample = {"pack_id": pack_id, "results": [{"clause_id": entries[0]["clause_id"] if entries else "<mã điều khoản>",
                                               "content_sha256": "<chép từ mục>", "verdict": "MATCH hoặc DIFF",
                                               "corrected_quote": "", "note": ""}]}
    lines = [f"# Yêu cầu đối chiếu nguồn trích dẫn — gói {pack_id}", "",
             f"- Văn bản gốc: {sources.get('document', '')}",
             f"- Tệp PDF gốc: {pdf_name} ({pages} trang)",
             f"- Ngày lập yêu cầu: {today}", "",
             "## Việc cần làm", "",
             "Bạn là người đối chiếu độc lập. Với từng mục bên dưới, mở ảnh trang được nêu (chụp ở 200 dpi từ PDF gốc) "
             "và so **từng chữ** phần «Trích dẫn cần so» với chữ in trên ảnh: cả dấu câu, chữ hoa chữ thường, chữ số "
             "và dấu tiếng Việt. Với mỗi mục trả một trong hai kết luận:", "",
             "- `MATCH`: trích dẫn trùng từng chữ với ảnh.",
             "- `DIFF`: có chỗ khác. Ghi toàn bộ câu đúng như trên ảnh vào `corrected_quote` và nói chỗ khác trong `note`.", "",
             "Quy tắc:", "",
             "- Không suy diễn nội dung bị che, mờ, bị cắt hoặc ngoài khung ảnh; không chép từ trí nhớ. "
             "Không đọc chắc được thì kết luận `DIFF` và nói rõ trong `note`.",
             "- Chỉ bàn về chữ trên ảnh, không đánh giá luật hay ý nghĩa pháp lý.",
             f"- Mục có nhiều đoạn: các đoạn được nối bằng dấu phân cách `{sep.strip()}` (đó là dấu của bản trích, "
             "không phải chữ trên trang); so từng đoạn với trang của nó.",
             "- Không sửa tệp nào của gói luật; chỉ trả kết quả.", "",
             "## Cách trả kết quả", "",
             f"Điền `{SAMPLE_FILE}` (cùng thư mục với tệp này) hoặc trả một tệp JSON cùng dạng, giữ nguyên `clause_id` "
             "và `content_sha256` của từng mục. Dạng một kết quả:", "",
             "```json", json.dumps(sample, ensure_ascii=False, indent=2), "```", "",
             "## Các mục cần đối chiếu", ""]
    for i, e in enumerate(entries, 1):
        lines += [f"### {i}. {e['clause_id']}", "",
                  f"- clause_id: `{e['clause_id']}`",
                  f"- Căn cứ: {e['source_ref']}",
                  f"- Trang: {e['page']}",
                  f"- Ảnh trang: `trang-{e['page']}.png`",
                  f"- content_sha256: `{e['content_sha256']}`",
                  f"- Trạng thái hiện tại: {e['status']}"]
        segs = e.get("segments") or []
        if segs:
            lines.append("- Các đoạn (theo thứ tự trong trích dẫn):")
            for j, s in enumerate(segs, 1):
                lines.append(f"  {j}. {s['ref']} — trang {s['page']} — ảnh `trang-{s['page']}.png`")
        lines += ["- Trích dẫn cần so:", "", f"> {e['quote']}", ""]
    return "\n".join(lines)


def cmd_verify_request(pack_arg: str, pdf_arg: str, out_arg: str) -> int:
    paths = _paths(pack_arg, writable=True)
    if not _pack_needs_sources(paths):
        raise LuatError(f"Gói {paths.name} không đòi đối chiếu nguồn trích dẫn.")
    sources = _sources(paths)
    entries = sources["entries"]
    pdf = Path(pdf_arg)
    if not pdf.is_file():
        raise LuatError(f"Không thấy tệp PDF gốc: {pdf.name}.")
    out = Path(out_arg).resolve()
    root = _repo_root()
    if root is not None and (out == root or root in out.parents):
        raise LuatError("Thư mục --out nằm trong kho mã; chọn thư mục ngoài kho (ảnh trang văn bản gốc không được vào kho).")
    if out.exists() and not out.is_dir():
        raise LuatError(f"--out {out.name} đã có và không phải thư mục.")
    import pymupdf as fitz

    try:
        doc = fitz.open(str(pdf))
    except Exception as exc:  # unreadable PDF
        raise LuatError(f"Không mở được tệp PDF {pdf.name}: {_oneline(exc)}") from None
    with doc:
        count = doc.page_count
        needed: set[int] = set()
        for e in entries:
            for page in _entry_pages(e):
                if not isinstance(page, int) or page < 1 or page > count:
                    raise LuatError(f"Điều khoản {e['clause_id']} dẫn trang {page} nhưng PDF {pdf.name} chỉ có {count} trang.")
                needed.add(page)
        images = {p: doc[p - 1].get_pixmap(dpi=IMAGE_DPI).tobytes("png") for p in sorted(needed)}
    text = _request_text(paths.name, sources, entries, pdf.name, count, date.today().isoformat())
    sample = {"pack_id": paths.name,
              "results": [{"clause_id": e["clause_id"], "content_sha256": e["content_sha256"], "verdict": "",
                           "corrected_quote": "", "note": ""} for e in entries]}
    out.mkdir(parents=True, exist_ok=True)
    for page, data in images.items():
        (out / f"trang-{page}.png").write_bytes(data)
    (out / REQUEST_FILE).write_bytes(text.encode("utf-8"))
    (out / SAMPLE_FILE).write_bytes(_dump_bytes(sample))
    print(f"Đã ghi {len(images)} ảnh trang, {REQUEST_FILE} và {SAMPLE_FILE} vào {out}.")
    print("Đưa thư mục này cho người đối chiếu (Antigravity), rồi nhập kết quả bằng `luat verify-import`.")
    return 0


# ---- luat verify-import ----------------------------------------------------------------------------

def _validated_results(paths: Paths, data: dict, entries: dict[str, dict]) -> list[dict]:
    if data.get("pack_id") != paths.name:
        raise LuatError(f"Tệp kết quả thuộc gói {data.get('pack_id')}, không phải gói {paths.name}.")
    results = data.get("results")
    if not isinstance(results, list):
        raise LuatError("Tệp kết quả thiếu danh sách «results».")
    seen: set[str] = set()
    for r in results:
        if not isinstance(r, dict):
            raise LuatError("Mỗi kết quả phải là một đối tượng JSON.")
        cid = r.get("clause_id")
        if cid not in entries:
            raise LuatError(f"Kết quả có clause_id lạ (không có trong nguồn của gói): {cid}")
        if cid in seen:
            raise LuatError(f"Kết quả có hai mục cho điều khoản {cid}")
        seen.add(cid)
        if r.get("verdict") not in VERDICTS:
            raise LuatError(f"Kết luận của {cid} phải là MATCH hoặc DIFF, nhận được «{r.get('verdict')}».")
        if r.get("content_sha256") != entries[cid]["content_sha256"]:
            raise LuatError(f"Kết quả của {cid} thiếu content_sha256 hoặc làm cho văn bản khác với nguồn hiện hành; "
                            "lập lại yêu cầu đối chiếu.")
        if r["verdict"] == "DIFF" and not str(r.get("corrected_quote") or "").strip():
            raise LuatError(f"Kết quả DIFF của {cid} thiếu corrected_quote.")
    return results


def _write_regenerated(paths: Paths, txn: _Txn, writes: list[tuple[Path, bytes]], check=None) -> dict:
    """Write the given files, regenerate the pack from them and write it; restore everything on failure."""
    try:
        for path, data in writes:
            txn.write(path, data)
        pack = _build(paths)
        if check is not None:
            check(pack)
        txn.write(paths.pack, _dump_bytes(pack))
        return pack
    except BaseException:
        txn.rollback()
        raise


def cmd_verify_import(pack_arg: str, result_arg: str, by: str | None) -> int:
    paths = _paths(pack_arg, writable=True)
    if not (by or "").strip():
        raise LuatError("Thiếu --by: ghi tên người hoặc công cụ đã đối chiếu.")
    by = by.strip()
    if not _pack_needs_sources(paths):
        raise LuatError(f"Gói {paths.name} không đòi đối chiếu nguồn trích dẫn.")
    sources = _sources(paths)
    result_path = Path(result_arg)
    if not result_path.is_file():
        raise LuatError(f"Không thấy tệp kết quả: {result_path.name}.")
    data = _read_json(result_path, "Tệp kết quả")
    entries = {e["clause_id"]: e for e in sources["entries"]}
    results = _validated_results(paths, data, entries)
    today = date.today().isoformat()
    match = diff = 0
    for r in results:
        e = entries[r["clause_id"]]
        note = str(r.get("note") or "").strip()
        if r["verdict"] == "MATCH":
            e.update(status="VERIFIED", verified_by=by, verified_on=today, verified_sha256=e["content_sha256"], note=note)
            match += 1
        else:
            proposal = f"Đề xuất của {by}: {str(r['corrected_quote']).strip()}"
            e.update(status="DIFF", verified_by=None, verified_on=None, verified_sha256=None,
                     note=f"{proposal} — {note}" if note else proposal)
            diff += 1
    _write_regenerated(paths, _Txn(), [(paths.sources, _dump_bytes(sources))])
    print(f"Đã nhập kết quả của {by}: khớp {match}, lệch {diff}, chưa có kết quả {len(entries) - len(results)}.")
    if diff:
        print("Mục lệch giữ trạng thái DIFF; `quote` chưa được sửa. Trình CEO xem chỗ lệch trước khi sửa nguồn.")
    return 0


# ---- luat approve ----------------------------------------------------------------------------------

def cmd_approve(pack_arg: str, all_clauses: bool, clause_ids: list[str] | None, by: str | None,
                note: str | None, reject: bool) -> int:
    paths = _paths(pack_arg, writable=True)
    if not (by or "").strip():
        raise LuatError("Thiếu --by: ghi tên người duyệt.")
    if not (note or "").strip():
        raise LuatError("Thiếu --note: chép lời của CEO.")
    if all_clauses == bool(clause_ids):
        raise LuatError("Chọn đúng một trong --all hoặc --clause <mã> ...")
    by, note = by.strip(), note.strip()
    pg = _packgen()
    current = _build(paths, quiet=True)
    by_id = {c["clause_id"]: c for c in current["clauses"]}
    targets = list(by_id) if all_clauses else list(dict.fromkeys(clause_ids))
    unknown = [t for t in targets if t not in by_id]
    if unknown:
        raise LuatError(f"Điều khoản không có trong gói {paths.name}: {', '.join(unknown)}")
    if current.get("requires_source_verification") and not reject:
        entries = {e["clause_id"]: e for e in _sources(paths)["entries"]}
        bad = [f"{t} ({pg.source_state(entries.get(t))})" for t in targets if pg.source_state(entries.get(t)) != "VERIFIED"]
        if bad:
            raise LuatError("Không duyệt vì nguồn chưa được đối chiếu: " + "; ".join(bad) + ".")
    status = "REJECTED" if reject else "APPROVED"
    today = date.today().isoformat()
    new = {t: {"clause_id": t, "status": status, "approved_by": by, "decided_on": today, "note": note,
               "clause_sha256": pg.clause_sha256(by_id[t])} for t in targets}
    edition = current["edition"]
    existing = _read_json(paths.approvals, "Tệp duyệt")
    writes: list[tuple[Path, bytes]] = []
    if existing is not None and existing.get("pack_id") != paths.name:
        raise LuatError(f"Tệp duyệt {paths.approvals.name} thuộc gói {existing.get('pack_id')}, không phải gói {paths.name}.")
    if existing is not None and existing.get("edition") == edition:
        kept = {d["clause_id"]: d for d in existing.get("decisions", [])}
        kept.update(new)
        decisions = kept
    else:
        decisions = new
        if existing is not None:
            old = str(existing.get("edition"))
            if not re.fullmatch(r"[0-9A-Za-z._-]+", old):
                raise LuatError(f"Ấn bản «{old}» của tệp duyệt cũ không dùng được làm tên tệp lưu.")
            archive = paths.history / f"{paths.name}-{old}.json"
            old_bytes = paths.approvals.read_bytes()
            if archive.exists() and archive.read_bytes() != old_bytes:
                raise LuatError(f"Đã có {archive.name} trong {HISTORY_DIR} với nội dung khác tệp duyệt cũ; "
                                "không ghi đè bản lưu.")
            if not archive.exists():
                writes.append((archive, old_bytes))
    approvals = {"pack_id": paths.name, "edition": edition,
                 "decisions": [decisions[k] for k in sorted(decisions)]}
    writes.append((paths.approvals, _dump_bytes(approvals)))

    def check(pack: dict) -> None:
        got = {c["clause_id"]: c["approval_status"] for c in pack["clauses"]}
        wrong = [t for t in targets if got[t] != status]
        if wrong:
            raise LuatError(f"Sau khi sinh lại, điều khoản chưa ở trạng thái {status}: {', '.join(wrong)}; không ghi gì.")

    pack = _write_regenerated(paths, _Txn(), writes, check)
    n = {s: sum(1 for c in pack["clauses"] if c["approval_status"] == s) for s in ("APPROVED", "PENDING", "REJECTED")}
    print(f"Đã ghi {len(targets)} quyết định {status} của {by} cho ấn bản {edition} của gói {paths.name}. "
          f"Gói sau khi sinh lại: APPROVED {n['APPROVED']}, PENDING {n['PENDING']}, REJECTED {n['REJECTED']}.")
    return 0
