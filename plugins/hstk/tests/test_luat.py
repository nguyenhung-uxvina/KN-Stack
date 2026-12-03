"""Rule-governance commands `python -m hstk luat ...`. Every write test runs on a copy of the pack folder in tmp_path
(HSTK_PACK_DIR); the repo's own packs, registry and approvals are never written."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

from audit_helpers import pristine_pack_dir
from hstk import luat
from hstk.cli import main
from hstk.rulepack import load_packs

PLUGIN = Path(__file__).resolve().parents[1]
REPO_PACKS = PLUGIN / "rulepacks"
sys.path.insert(0, str(PLUGIN / "tools"))
import build_noi_bo_pack  # noqa: E402
import build_tt05_pack  # noqa: E402
import packgen  # noqa: E402

TT05 = "TT05_2026"
NOI_BO = "NOI_BO_WX"
SOURCE_PACK = "TT05_2026"
FIRST = "TT05:PL3_INDUSTRY_CODE"


# ---- helpers ---------------------------------------------------------------------------------------

@pytest.fixture
def packs(tmp_path, monkeypatch) -> Path:
    """The pristine packs (every clause PENDING, every source UNVERIFIED, NOI_BO_WX approvals of edition 2026.1),
    whatever governance the live repo packs have been through."""
    dest = pristine_pack_dir(tmp_path / "packs")
    monkeypatch.setenv("HSTK_PACK_DIR", str(dest))
    return dest


def run(args: list[str], capsys) -> tuple[int, str, str]:
    capsys.readouterr()
    code = main(["luat", *args])
    cap = capsys.readouterr()
    return code, cap.out, cap.err


def snapshot(folder: Path) -> dict[str, bytes]:
    return {str(p.relative_to(folder)): p.read_bytes() for p in sorted(folder.rglob("*")) if p.is_file()}


def sources_of(packs: Path) -> dict:
    return json.loads((packs / "sources" / f"{TT05}.json").read_text(encoding="utf-8"))


def entry_of(data: dict, clause_id: str) -> dict:
    return next(e for e in data["entries"] if e["clause_id"] == clause_id)


def pack_of(packs: Path, name: str = TT05) -> dict:
    return json.loads((packs / f"{name}.json").read_text(encoding="utf-8"))


def clause_of(packs: Path, clause_id: str, name: str = TT05) -> dict:
    return next(c for c in pack_of(packs, name)["clauses"] if c["clause_id"] == clause_id)


def result_file(tmp_path: Path, packs: Path, verdicts: dict[str, str] | None = None, *, default: str = "MATCH",
                name: str = "ket_qua.json", mutate=None) -> Path:
    """A result file for the registry in packs: verdict `default` for every entry, overridden per clause_id."""
    data = sources_of(packs)
    items = []
    for e in data["entries"]:
        v = (verdicts or {}).get(e["clause_id"], default)
        items.append({"clause_id": e["clause_id"], "content_sha256": e["content_sha256"], "verdict": v,
                      "corrected_quote": "chữ đúng theo ảnh" if v == "DIFF" else "", "note": f"ghi chú {v}"})
    doc = {"pack_id": TT05, "results": items}
    if mutate:
        mutate(doc)
    path = tmp_path / name
    path.write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
    return path


def verify_all(tmp_path: Path, packs: Path, capsys, by: str = "Gemini giả") -> None:
    code, _, _ = run(["verify-import", TT05, str(result_file(tmp_path, packs, name="tat_ca.json")), "--by", by], capsys)
    assert code == 0


def fake_pdf(path: Path, pages: int) -> Path:
    import pymupdf

    path.parent.mkdir(parents=True, exist_ok=True)
    doc = pymupdf.open()
    for i in range(pages):
        doc.new_page().insert_text((72, 72), f"Trang {i + 1}")
    doc.save(str(path))
    doc.close()
    return path


def edit_entry(packs: Path, clause_id: str, **fields) -> None:
    """A deliberate edit of a hashed field with content_sha256 recomputed, as a person fixing a quote would do."""
    data = sources_of(packs)
    e = entry_of(data, clause_id)
    e.update(fields)
    e["content_sha256"] = packgen.content_sha256(e["source_ref"], e["page"], e["quote"], e.get("segments"))
    (packs / "sources" / f"{TT05}.json").write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def labels(out: str) -> dict[str, str]:
    """clause_id -> label of the first column of the diff table (the header row has no clause id)."""
    found = {}
    for line in out.splitlines():
        cols = [c.strip() for c in line.split(" | ")]
        if len(cols) == 3 and ":" in cols[1]:
            found[cols[1]] = cols[0]
    return found


def decisions_col(out: str) -> dict[str, str]:
    """clause_id -> the CEO's decision on this edition (third column of the diff table)."""
    found = {}
    for line in out.splitlines():
        cols = [c.strip() for c in line.split(" | ")]
        if len(cols) == 3 and ":" in cols[1]:
            found[cols[1]] = cols[2]
    return found


# ---- luat list -------------------------------------------------------------------------------------

def test_list_shows_states(packs, tmp_path, capsys):
    code, out, _ = run(["list", TT05], capsys)
    assert code == 0
    assert "Gói TT05_2026 — ấn bản 2026.1" in out and "cần đối chiếu nguồn" in out
    row = next(line for line in out.splitlines() if line.startswith(FIRST))
    cols = [c.strip() for c in row.split(" | ")]
    assert cols[:4] == [FIRST, "MACHINE", "PENDING", "CHƯA ĐỐI CHIẾU"] and cols[4].startswith("Phụ lục")
    code, out, _ = run(["list", NOI_BO + ".json"], capsys)  # the .json suffix is accepted
    assert code == 0 and "ấn bản 2026.2" in out and "APPROVED 0, PENDING 39" in out
    row = next(line for line in out.splitlines() if line.startswith("NOI_BO_WX:HUMAN_D1"))
    assert [c.strip() for c in row.split(" | ")][:4] == ["NOI_BO_WX:HUMAN_D1", "HUMAN", "PENDING", "—"]
    # after verification the source state changes; a DIFF is shown as LỆCH
    verify_all(tmp_path, packs, capsys)
    run_code, out, _ = run(["list", TT05], capsys)
    assert out.count("ĐÃ ĐỐI CHIẾU") == 12
    run(["verify-import", TT05, str(result_file(tmp_path, packs, {FIRST: "DIFF"}, name="lech.json")), "--by", "G"], capsys)
    _, out, _ = run(["list", TT05], capsys)
    assert next(line for line in out.splitlines() if line.startswith(FIRST)).split(" | ")[3] == "LỆCH"


def test_list_without_pack_lists_top_level_packs_only(packs, capsys):
    (packs / "approvals" / "_lich_su").mkdir()
    (packs / "approvals" / "_lich_su" / "NOI_BO_WX-2026.1.json").write_text("{}", encoding="utf-8")
    code, out, _ = run(["list"], capsys)
    assert code == 0 and out.count("Gói ") == 2 and "NOI_BO_WX-2026.1" not in out


def test_list_refuses_unknown_or_path_like_pack(packs, capsys):
    code, out, _ = run(["list", "KHONG_CO"], capsys)
    assert code == 2 and "Không tìm thấy gói" in out
    for bad in ("../packs/NOI_BO_WX", "a/b", ".."):
        code, out, _ = run(["list", bad], capsys)
        assert code == 2 and "Tên gói không hợp lệ" in out


def test_history_folder_is_not_a_pack(packs, capsys):
    code, _, _ = run(["approve", NOI_BO, "--clause", "NOI_BO_WX:ABSENT_DOC_REF", "--by", "CEO", "--note", "ok"], capsys)
    assert code == 0 and (packs / "approvals" / "_lich_su" / "NOI_BO_WX-2026.1.json").is_file()
    assert [p.pack_id for p in load_packs(packs, ["NOI_BO_WX.json"])] == ["NOI_BO_WX"]
    assert not any("lich_su" in str(p) for p in packs.glob("*.json"))
    code, out, _ = run(["list"], capsys)
    assert out.count("Gói ") == 2 and "NOI_BO_WX-2026.1" not in out
    with pytest.raises(FileNotFoundError):  # a history file is not found as a pack
        load_packs(packs, ["NOI_BO_WX-2026.1.json"])


# ---- luat diff -------------------------------------------------------------------------------------

def test_diff_against_approved_edition(packs, capsys):
    code, out, _ = run(["diff", NOI_BO], capsys)
    got = labels(out)
    assert code == 0 and "2026.1" in out
    changed = {"NOI_BO_WX:SHEET_REF_IN_RANGE", "NOI_BO_WX:HUMAN_D1", "NOI_BO_WX:HUMAN_D2", "NOI_BO_WX:HUMAN_E1"}
    added = {f"NOI_BO_WX:{r}" for r in ("DOC_READABLE", "DOC_CODE_IN_TREE", "DOC_RETIRED_TERM_ABSENT",
                                         "DOC_ABSENT_DOC_REF", "COVER_SYMBOL_MATCH_BODY")}
    assert {c for c, v in got.items() if v == "đổi"} == changed
    assert {c for c, v in got.items() if v == "thêm"} == added
    assert {v for c, v in got.items() if c not in changed | added} == {"không đổi"}
    assert len(got) == 39 and "bỏ" not in got.values()
    assert "Tổng: thêm 5, đổi 4, bỏ 0, không đổi 30" in out


def test_diff_without_any_approved_edition(packs, capsys):
    code, out, _ = run(["diff", TT05], capsys)
    assert code == 0 and "chưa có ấn bản cũ hơn nào được duyệt" in out
    assert set(labels(out).values()) == {"thêm"} and len(labels(out)) == 12


def test_diff_reports_removed_clause(packs, capsys):
    path = packs / "NOI_BO_WX.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    data["clauses"] = [c for c in data["clauses"] if c["clause_id"] != "NOI_BO_WX:HUMAN_F4"]
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    code, out, _ = run(["diff", NOI_BO], capsys)
    assert labels(out)["NOI_BO_WX:HUMAN_F4"] == "bỏ" and "bỏ 1" in out


def _reference_file(packs: Path, edition: str, hashed: bool, where: str = "approvals") -> None:
    """An approvals file of an older edition approving every clause now in the pack (with its hash when hashed)."""
    pack = json.loads((packs / "NOI_BO_WX.json").read_text(encoding="utf-8"))
    rows = [{"clause_id": c["clause_id"], "status": "APPROVED", "approved_by": "CEO", "decided_on": "2026-12-03",
             "note": "x", **({"clause_sha256": packgen.clause_sha256(c)} if hashed else {})} for c in pack["clauses"]]
    data = json.dumps({"pack_id": NOI_BO, "edition": edition, "decisions": rows}, ensure_ascii=False)
    folder = packs / "approvals" if where == "approvals" else packs / "approvals" / "_lich_su"
    folder.mkdir(exist_ok=True)
    name = "NOI_BO_WX.json" if where == "approvals" else f"NOI_BO_WX-{edition}.json"
    (folder / name).write_text(data, encoding="utf-8")


def test_diff_uses_clause_hash_of_the_older_approved_edition(packs, capsys):
    _reference_file(packs, "2026.1", hashed=True)
    _, out, _ = run(["diff", NOI_BO], capsys)
    assert set(labels(out).values()) == {"không đổi"}
    path = packs / "NOI_BO_WX.json"  # an edit that the generator did not make: the hash no longer matches
    data = json.loads(path.read_text(encoding="utf-8"))
    next(c for c in data["clauses"] if c["clause_id"] == "NOI_BO_WX:HUMAN_F4")["scope"] += " (sửa)"
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    _, out, _ = run(["diff", NOI_BO], capsys)
    got = labels(out)
    assert got["NOI_BO_WX:HUMAN_F4"] == "đổi" and sum(v == "đổi" for v in got.values()) == 1


def test_diff_reference_is_older_than_the_pack_even_after_approving_the_pack_edition(packs, capsys):
    # A1: approving one clause of 2026.2 must not turn 2026.2 into its own reference
    code, _, _ = run(["approve", NOI_BO, "--clause", "NOI_BO_WX:ABSENT_DOC_REF", "--by", "CEO", "--note", "ok"], capsys)
    assert code == 0
    code, out, _ = run(["diff", NOI_BO], capsys)
    assert code == 0 and "ấn bản cũ hơn đã duyệt gần nhất 2026.1" in out
    assert "Tổng: thêm 5, đổi 4, bỏ 0, không đổi 30" in out
    col = decisions_col(out)
    assert col["NOI_BO_WX:ABSENT_DOC_REF"] == "đã duyệt"
    assert {v for k, v in col.items() if k != "NOI_BO_WX:ABSENT_DOC_REF"} == {"chưa quyết"}


def test_diff_second_column_rejected_and_changed_after_approval(packs, capsys):
    run(["approve", NOI_BO, "--clause", "NOI_BO_WX:HUMAN_F4", "--by", "CEO", "--note", "ok"], capsys)
    run(["approve", NOI_BO, "--clause", "NOI_BO_WX:HUMAN_F3", "--reject", "--by", "CEO", "--note", "bác"], capsys)
    path = packs / "NOI_BO_WX.json"  # a clause edited by hand after the CEO approved it
    data = json.loads(path.read_text(encoding="utf-8"))
    next(c for c in data["clauses"] if c["clause_id"] == "NOI_BO_WX:HUMAN_F4")["scope"] += " (sửa)"
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    _, out, _ = run(["diff", NOI_BO], capsys)
    col = decisions_col(out)
    assert col["NOI_BO_WX:HUMAN_F4"] == "đổi sau khi duyệt" and col["NOI_BO_WX:HUMAN_F3"] == "đã bác"
    assert col["NOI_BO_WX:HUMAN_F2"] == "chưa quyết"


def test_diff_edition_order_is_numeric(packs, capsys):
    _reference_file(packs, "2025.9", hashed=False)
    _reference_file(packs, "2025.10", hashed=False, where="_lich_su")  # string order would put 2025.9 last
    code, out, _ = run(["diff", NOI_BO], capsys)
    assert code == 0 and "ấn bản cũ hơn đã duyệt gần nhất 2025.10" in out


def test_diff_ignores_editions_not_older_than_the_pack(packs, capsys):
    _reference_file(packs, "2026.9", hashed=True)  # newer than the pack (2026.2): no reference
    _, out, _ = run(["diff", NOI_BO], capsys)
    assert "chưa có ấn bản cũ hơn nào được duyệt" in out and set(labels(out).values()) == {"thêm"}


def test_diff_revised_in_compared_numerically(packs, capsys):
    # reference 2025.9 without hashes; a clause revised in 2025.10 is newer than it (string order would say older)
    (packs / "approvals" / "NOI_BO_WX.json").write_text(json.dumps(
        {"pack_id": NOI_BO, "edition": "2025.9", "decisions": [
            {"clause_id": "NOI_BO_WX:HUMAN_F4", "status": "APPROVED", "approved_by": "CEO", "decided_on": "x", "note": "x"}]}),
        encoding="utf-8")
    path = packs / "NOI_BO_WX.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    next(c for c in data["clauses"] if c["clause_id"] == "NOI_BO_WX:HUMAN_F4")["revised_in"] = "2025.10"
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    _, out, _ = run(["diff", NOI_BO], capsys)
    assert labels(out)["NOI_BO_WX:HUMAN_F4"] == "đổi"


# ---- luat verify-request ---------------------------------------------------------------------------

def test_verify_request_writes_pages_and_task(packs, tmp_path, capsys):
    pdf = fake_pdf(tmp_path / "nguon_cong_khai" / "tt05_goc.pdf", 53)
    out = tmp_path / "ngoai_kho" / "doi_chieu"
    code, text, _ = run(["verify-request", TT05, "--pdf", str(pdf), "--out", str(out)], capsys)
    assert code == 0, text
    data = sources_of(packs)
    pages = {e["page"] for e in data["entries"]} | {s["page"] for e in data["entries"] for s in e.get("segments", [])}
    assert {p.name for p in out.glob("trang-*.png")} == {f"trang-{n}.png" for n in pages}
    assert (out / "trang-2.png").exists() is (2 in pages)
    import pymupdf

    pix = pymupdf.Pixmap(str(out / f"trang-{min(pages)}.png"))
    assert pix.width > 1500  # 200 dpi of an A4 page is about 1654 px wide
    request = (out / "YEU_CAU_DOI_CHIEU.md").read_text(encoding="utf-8")
    for e in data["entries"]:
        assert e["clause_id"] in request and e["source_ref"] in request and e["content_sha256"] in request
        assert e["quote"] in request and f"trang-{e['page']}.png" in request
    assert "từng chữ" in request and "MATCH" in request and "DIFF" in request and "corrected_quote" in request
    assert "tt05_goc.pdf" in request and "nguon_cong_khai" not in request and str(tmp_path) not in request
    multi = next(e for e in data["entries"] if e.get("segments"))
    assert multi["segments"][1]["ref"] in request and f"trang-{multi['segments'][1]['page']}.png" in request
    sample = json.loads((out / "ket_qua_mau.json").read_text(encoding="utf-8"))
    assert sample["pack_id"] == TT05 and len(sample["results"]) == len(data["entries"])
    assert set(sample["results"][0]) == {"clause_id", "content_sha256", "verdict", "corrected_quote", "note"}
    assert sample["results"][0]["verdict"] == ""


def test_verify_request_page_beyond_pdf_refused_and_nothing_written(packs, tmp_path, capsys):
    pdf = fake_pdf(tmp_path / "ba_trang.pdf", 3)
    out = tmp_path / "doi_chieu"
    before = snapshot(packs)
    code, text, _ = run(["verify-request", TT05, "--pdf", str(pdf), "--out", str(out)], capsys)
    assert code == 2 and "TT05:" in text and "dẫn trang" in text and "chỉ có 3 trang" in text
    assert not out.exists() and snapshot(packs) == before


def test_verify_request_out_inside_repo_refused(packs, tmp_path, capsys):
    pdf = fake_pdf(tmp_path / "goc.pdf", 53)
    inside = PLUGIN / "_khong_duoc_ghi_vao_day"
    code, text, _ = run(["verify-request", TT05, "--pdf", str(pdf), "--out", str(inside)], capsys)
    assert code == 2 and "ngoài kho" in text and not inside.exists()


def test_verify_request_refuses_pack_without_source_verification_and_bad_pdf(packs, tmp_path, capsys):
    pdf = fake_pdf(tmp_path / "goc.pdf", 3)
    code, text, _ = run(["verify-request", NOI_BO, "--pdf", str(pdf), "--out", str(tmp_path / "o")], capsys)
    assert code == 2 and "không đòi đối chiếu" in text and not (tmp_path / "o").exists()
    broken = tmp_path / "hong.pdf"
    broken.write_bytes(b"day khong phai PDF")
    code, text, _ = run(["verify-request", TT05, "--pdf", str(broken), "--out", str(tmp_path / "o")], capsys)
    assert code == 2 and "Không mở được" in text and not (tmp_path / "o").exists()
    code, text, _ = run(["verify-request", TT05, "--pdf", str(tmp_path / "khong_co.pdf"), "--out", str(tmp_path / "o")], capsys)
    assert code == 2 and "Không thấy tệp PDF" in text


# ---- luat verify-import ----------------------------------------------------------------------------

def test_verify_import_match_and_diff(packs, tmp_path, capsys):
    results = result_file(tmp_path, packs, {FIRST: "DIFF"})
    before_quote = entry_of(sources_of(packs), FIRST)["quote"]
    code, out, _ = run(["verify-import", TT05, str(results), "--by", "Gemini (Antigravity)"], capsys)
    assert code == 0 and "khớp 11, lệch 1, chưa có kết quả 0" in out
    data = sources_of(packs)
    ok = entry_of(data, "TT05:D8_K1C_COMPONENTS")
    assert ok["status"] == "VERIFIED" and ok["verified_by"] == "Gemini (Antigravity)"
    assert ok["verified_on"] and ok["verified_sha256"] == ok["content_sha256"]
    bad = entry_of(data, FIRST)
    assert bad["status"] == "DIFF" and bad["quote"] == before_quote
    assert bad["verified_by"] is None and bad["verified_on"] is None and bad["verified_sha256"] is None
    assert "Đề xuất của Gemini (Antigravity): chữ đúng theo ảnh" in bad["note"] and "ghi chú DIFF" in bad["note"]
    assert clause_of(packs, "TT05:D8_K1C_COMPONENTS")["source_verified"].startswith("Gemini (Antigravity), ")
    assert clause_of(packs, FIRST)["source_verified"].startswith("LỆCH")


def test_verify_import_leaves_clauses_without_result(packs, tmp_path, capsys):
    path = result_file(tmp_path, packs, mutate=lambda d: d.update(results=d["results"][:2]))
    code, out, _ = run(["verify-import", TT05, str(path), "--by", "G"], capsys)
    assert code == 0 and "khớp 2, lệch 0, chưa có kết quả 10" in out
    assert sorted(e["status"] for e in sources_of(packs)["entries"]).count("UNVERIFIED") == 10


def _bad_results():
    def alien(d):
        d["results"][0]["clause_id"] = "TT05:KHONG_CO"

    def other_pack(d):
        d["pack_id"] = "NOI_BO_WX"

    def dup(d):
        d["results"].append(dict(d["results"][0]))

    def verdict(d):
        d["results"][0]["verdict"] = "OK"

    def stale(d):
        d["results"][0]["content_sha256"] = "0" * 64

    def nohash(d):
        del d["results"][0]["content_sha256"]

    def diff_empty(d):
        d["results"][0].update(verdict="DIFF", corrected_quote="  ")

    def not_a_list(d):
        d["results"] = {}

    return {"clause_id_la": (alien, "lạ"), "pack_khac": (other_pack, "thuộc gói"), "trung_lap": (dup, "hai mục"),
            "verdict_la": (verdict, "MATCH hoặc DIFF"), "bam_cu": (stale, "content_sha256"),
            "thieu_bam": (nohash, "content_sha256"), "diff_thieu_quote": (diff_empty, "corrected_quote"),
            "results_khong_la_danh_sach": (not_a_list, "danh sách")}


@pytest.mark.parametrize("case", sorted(_bad_results()))
def test_verify_import_refusals_change_nothing(packs, tmp_path, capsys, case):
    mutate, fragment = _bad_results()[case]
    path = result_file(tmp_path, packs, mutate=mutate)
    before = snapshot(packs)
    code, out, _ = run(["verify-import", TT05, str(path), "--by", "G"], capsys)
    assert code == 2 and fragment in out and "Lỗi không lường trước" not in out and snapshot(packs) == before


def test_verify_import_alien_clause_message_names_it(packs, tmp_path, capsys):
    path = result_file(tmp_path, packs, mutate=_bad_results()["clause_id_la"][0])
    code, out, _ = run(["verify-import", TT05, str(path), "--by", "G"], capsys)
    assert code == 2 and "TT05:KHONG_CO" in out


def test_verify_import_blank_by_and_bad_file_refused(packs, tmp_path, capsys):
    path = result_file(tmp_path, packs)
    before = snapshot(packs)
    for extra in ([], ["--by", "   "]):
        code, out, _ = run(["verify-import", TT05, str(path), *extra], capsys)
        assert code == 2 and "--by" in out
    junk = tmp_path / "junk.json"
    junk.write_text("{khong phai json", encoding="utf-8")
    code, out, _ = run(["verify-import", TT05, str(junk), "--by", "G"], capsys)
    assert code == 2 and "JSON" in out
    code, out, _ = run(["verify-import", TT05, str(tmp_path / "khong_co.json"), "--by", "G"], capsys)
    assert code == 2 and "Không thấy tệp kết quả" in out
    code, out, _ = run(["verify-import", NOI_BO, str(path), "--by", "G"], capsys)  # no source verification there
    assert code == 2 and "không đòi đối chiếu" in out
    assert snapshot(packs) == before


def test_verify_import_rolls_back_when_generation_fails(packs, tmp_path, capsys, monkeypatch):
    before = snapshot(packs)

    def broken(paths, quiet=False):
        raise luat.LuatError("sinh gói hỏng")

    monkeypatch.setattr(luat, "_build", broken)
    code, out, _ = run(["verify-import", TT05, str(result_file(tmp_path, packs)), "--by", "G"], capsys)
    assert code == 2 and "sinh gói hỏng" in out and snapshot(packs) == before


# ---- verification is bound to the quote ------------------------------------------------------------

def test_quote_edit_resets_verification(packs, tmp_path, capsys):
    verify_all(tmp_path, packs, capsys)
    edit_entry(packs, FIRST, quote=entry_of(sources_of(packs), FIRST)["quote"] + " (đã sửa)")
    build_tt05_pack.main(packs / "TT05_2026.json", packs / "approvals" / "TT05_2026.json", packs / "sources" / "TT05_2026.json")
    assert clause_of(packs, FIRST)["source_verified"].startswith("CHƯA ĐỐI CHIẾU")
    assert clause_of(packs, "TT05:D8_K1C_COMPONENTS")["source_verified"].startswith("Gemini")  # others untouched
    before = snapshot(packs)
    code, out, _ = run(["approve", TT05, "--clause", FIRST, "--by", "CEO", "--note", "duyệt"], capsys)
    assert code == 2 and FIRST in out and snapshot(packs) == before


# ---- luat approve ----------------------------------------------------------------------------------

def test_approve_requires_verified_source_and_note(packs, tmp_path, capsys):
    before = snapshot(packs)
    code, out, _ = run(["approve", TT05, "--clause", FIRST, "--by", "CEO", "--note", "duyệt"], capsys)
    assert code == 2 and FIRST in out and "chưa được đối chiếu" in out and snapshot(packs) == before
    verify_all(tmp_path, packs, capsys)
    before = snapshot(packs)
    for extra in ([], ["--note", "  "]):  # note missing / blank
        code, out, _ = run(["approve", TT05, "--clause", FIRST, "--by", "CEO", *extra], capsys)
        assert code == 2 and "--note" in out
    for extra in (["--note", "duyệt"], ["--by", " ", "--note", "duyệt"]):  # no --by / blank
        code, out, _ = run(["approve", TT05, "--clause", FIRST, *extra], capsys)
        assert code == 2 and "--by" in out
    assert snapshot(packs) == before
    code, out, _ = run(["approve", TT05, "--clause", FIRST, "--by", "CEO", "--note", "Duyệt điều khoản này"], capsys)
    assert code == 0 and "APPROVED 1, PENDING 11, REJECTED 0" in out
    approvals = json.loads((packs / "approvals" / "TT05_2026.json").read_text(encoding="utf-8"))
    assert (approvals["pack_id"], approvals["edition"]) == (TT05, "2026.1")
    d, = approvals["decisions"]
    assert (d["clause_id"], d["status"], d["approved_by"], d["note"]) == (FIRST, "APPROVED", "CEO", "Duyệt điều khoản này")
    assert d["decided_on"] and d["clause_sha256"] == packgen.clause_sha256(clause_of(packs, FIRST))
    assert clause_of(packs, FIRST)["approval_status"] == "APPROVED" and clause_of(packs, FIRST)["approved_by"].startswith("CEO, ")
    assert clause_of(packs, "TT05:D8_K1C_COMPONENTS")["approval_status"] == "PENDING"


def test_approve_argument_errors_change_nothing(packs, tmp_path, capsys):
    verify_all(tmp_path, packs, capsys)
    before = snapshot(packs)
    for args, fragment in ((["--by", "CEO", "--note", "x"], "đúng một"),  # neither --all nor --clause
                           (["--all", "--clause", FIRST, "--by", "CEO", "--note", "x"], "đúng một"),  # both
                           (["--clause", "TT05:KHONG_CO", "--by", "CEO", "--note", "x"], "không có trong gói")):
        code, out, _ = run(["approve", TT05, *args], capsys)
        assert code == 2 and fragment in out and "Lỗi không lường trước" not in out
    code, out, _ = run(["approve", "KHONG_CO", "--all", "--by", "CEO", "--note", "x"], capsys)
    assert code == 2 and "không có bộ sinh" in out
    assert snapshot(packs) == before


def test_approve_all_with_one_unverified_source_changes_nothing(packs, tmp_path, capsys):
    path = result_file(tmp_path, packs, {FIRST: "DIFF"})
    run(["verify-import", TT05, str(path), "--by", "G"], capsys)
    before = snapshot(packs)
    code, out, _ = run(["approve", TT05, "--all", "--by", "CEO", "--note", "duyệt cả gói"], capsys)
    assert code == 2 and FIRST in out and snapshot(packs) == before
    assert not (packs / "approvals" / "TT05_2026.json").exists()


def test_approve_all_verified_then_reject(packs, tmp_path, capsys):
    verify_all(tmp_path, packs, capsys)
    code, out, _ = run(["approve", TT05, "--all", "--by", "CEO", "--note", "duyệt cả gói"], capsys)
    assert code == 0 and "APPROVED 12, PENDING 0, REJECTED 0" in out
    code, out, _ = run(["approve", TT05, "--clause", FIRST, "--by", "CEO", "--note", "bỏ", "--reject"], capsys)
    assert code == 0 and "APPROVED 11, PENDING 0, REJECTED 1" in out
    assert clause_of(packs, FIRST)["approval_status"] == "REJECTED"
    decisions = json.loads((packs / "approvals" / "TT05_2026.json").read_text(encoding="utf-8"))["decisions"]
    assert [d["clause_id"] for d in decisions] == sorted(d["clause_id"] for d in decisions) and len(decisions) == 12


def test_reject_needs_no_verified_source(packs, capsys):
    code, out, _ = run(["approve", TT05, "--clause", FIRST, "--by", "CEO", "--note", "không dùng", "--reject"], capsys)
    assert code == 0 and "REJECTED 1" in out and clause_of(packs, FIRST)["approval_status"] == "REJECTED"


def test_approve_pack_without_source_verification(packs, capsys):
    code, out, _ = run(["approve", NOI_BO, "--clause", "NOI_BO_WX:ABSENT_DOC_REF", "NOI_BO_WX:HUMAN_F4",
                        "--by", "CEO", "--note", "duyệt hai điều khoản"], capsys)
    assert code == 0 and "APPROVED 2, PENDING 37" in out


def test_approve_new_edition_does_not_inherit(packs, capsys):
    old = (packs / "approvals" / "NOI_BO_WX.json").read_bytes()
    code, out, _ = run(["approve", NOI_BO, "--clause", "NOI_BO_WX:ABSENT_DOC_REF", "--by", "CEO", "--note", "duyệt 2026.2"], capsys)
    assert code == 0 and "APPROVED 1, PENDING 38" in out  # the 34 decisions of 2026.1 are not inherited
    assert (packs / "approvals" / "_lich_su" / "NOI_BO_WX-2026.1.json").read_bytes() == old
    new = json.loads((packs / "approvals" / "NOI_BO_WX.json").read_text(encoding="utf-8"))
    assert new["edition"] == "2026.2" and [d["clause_id"] for d in new["decisions"]] == ["NOI_BO_WX:ABSENT_DOC_REF"]
    assert set(new["decisions"][0]) == {"clause_id", "status", "approved_by", "decided_on", "note", "clause_sha256"}
    # a second approval in the same edition keeps the first and does not touch the archive
    code, out, _ = run(["approve", NOI_BO, "--clause", "NOI_BO_WX:HUMAN_F4", "--by", "CEO", "--note", "thêm"], capsys)
    assert code == 0 and "APPROVED 2, PENDING 37" in out
    assert (packs / "approvals" / "_lich_su" / "NOI_BO_WX-2026.1.json").read_bytes() == old


def test_approve_archive_conflict_refused(packs, capsys):
    archive = packs / "approvals" / "_lich_su" / "NOI_BO_WX-2026.1.json"
    archive.parent.mkdir()
    archive.write_text('{"khac": true}', encoding="utf-8")
    before = snapshot(packs)
    code, out, _ = run(["approve", NOI_BO, "--clause", "NOI_BO_WX:ABSENT_DOC_REF", "--by", "CEO", "--note", "x"], capsys)
    assert code == 2 and "NOI_BO_WX-2026.1.json" in out and snapshot(packs) == before
    archive.write_bytes((packs / "approvals" / "NOI_BO_WX.json").read_bytes())  # identical archive is fine
    assert run(["approve", NOI_BO, "--clause", "NOI_BO_WX:ABSENT_DOC_REF", "--by", "CEO", "--note", "x"], capsys)[0] == 0


def test_approve_rolls_back_when_regeneration_fails(packs, tmp_path, capsys, monkeypatch):
    before = snapshot(packs)
    real = luat._build
    calls = []

    def second_call_fails(paths, quiet=False):
        calls.append(1)
        if len(calls) > 1:
            raise luat.LuatError("sinh gói hỏng")
        return real(paths, quiet)

    monkeypatch.setattr(luat, "_build", second_call_fails)
    code, out, _ = run(["approve", NOI_BO, "--all", "--by", "CEO", "--note", "x"], capsys)
    assert code == 2 and "sinh gói hỏng" in out
    assert snapshot(packs) == before and not (packs / "approvals" / "_lich_su").exists()


def test_approve_pack_argument_accepts_json_suffix(packs, capsys):
    code, _, _ = run(["approve", "NOI_BO_WX.json", "--clause", "NOI_BO_WX:HUMAN_F4", "--by", "CEO", "--note", "x"], capsys)
    assert code == 0


# ---- the decision is bound to the clause content (packgen) -----------------------------------------

def test_decision_with_stale_clause_hash_is_pending_with_warning(packs, capsys):
    run(["approve", NOI_BO, "--clause", "NOI_BO_WX:HUMAN_F4", "NOI_BO_WX:HUMAN_F3", "--by", "CEO", "--note", "x"], capsys)
    path = packs / "approvals" / "NOI_BO_WX.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    next(d for d in data["decisions"] if d["clause_id"] == "NOI_BO_WX:HUMAN_F4")["clause_sha256"] = "0" * 64
    path.write_text(json.dumps(data), encoding="utf-8")
    capsys.readouterr()
    pack = build_noi_bo_pack.build(path)
    err = capsys.readouterr().err
    status = {c["clause_id"]: c["approval_status"] for c in pack["clauses"]}
    assert status["NOI_BO_WX:HUMAN_F4"] == "PENDING" and status["NOI_BO_WX:HUMAN_F3"] == "APPROVED"
    assert "NOI_BO_WX:HUMAN_F4" in err and "PENDING" in err


def test_decision_without_clause_hash_fails_generation(packs):
    pack = build_noi_bo_pack.build(packs / "approvals" / "NOI_BO_WX.json")  # historical file, other edition
    assert {c["approval_status"] for c in pack["clauses"]} == {"PENDING"}  # a stale file is not read per decision
    old = json.loads((packs / "approvals" / "NOI_BO_WX.json").read_text(encoding="utf-8"))
    old["edition"] = "2026.2"  # same edition: every decision must now carry the clause hash
    tmp = packs / "approvals" / "x.json"
    tmp.write_text(json.dumps(old), encoding="utf-8")
    with pytest.raises(ValueError, match=r"NOI_BO_WX:ABSENT_DOC_REF.*clause_sha256"):
        build_noi_bo_pack.build(tmp)


# ---- repo state and generators ---------------------------------------------------------------------

def test_pristine_packs_are_the_shipped_state(packs):
    """The helper's pristine copy: nothing approved, nothing verified, the 2026.1 NOI_BO_WX approvals, no TT05
    approvals and no history, whatever state the live repo packs are in."""
    for name in (NOI_BO, TT05):
        assert {c["approval_status"] for c in pack_of(packs, name)["clauses"]} == {"PENDING"}
    assert {c["approved_by"] for c in pack_of(packs)["clauses"]} == {None}
    assert {e["status"] for e in sources_of(packs)["entries"]} == {"UNVERIFIED"}
    assert all(e["verified_by"] is None and e["verified_on"] is None and e["verified_sha256"] is None
               and e["note"] == "" for e in sources_of(packs)["entries"])
    assert {c["source_verified"] for c in pack_of(packs)["clauses"]} == {packgen.NOT_VERIFIED}
    old = json.loads((packs / "approvals" / "NOI_BO_WX.json").read_text(encoding="utf-8"))
    assert old["edition"] == "2026.1" and len(old["decisions"]) == 34
    assert not (packs / "approvals" / "TT05_2026.json").exists() and not (packs / "approvals" / "_lich_su").exists()


def test_live_repo_packs_are_consistent_in_any_governance_state():
    """What must hold for the live packs whether pristine, source-verified or approved: they load (trust chain:
    every APPROVED clause has its decision and a VERIFIED source), every VERIFIED source is bound to its content
    and has a person and a date. (That the generators reproduce the committed pack files byte for byte is checked
    by the reproduction tests named at the end.)"""
    from hstk.packcheck import content_sha256

    load_packs(REPO_PACKS, [f"{NOI_BO}.json", f"{TT05}.json"])  # raises on any broken trust chain
    sources = json.loads((REPO_PACKS / "sources" / f"{TT05}.json").read_text(encoding="utf-8"))
    for e in sources["entries"]:
        assert e["content_sha256"] == content_sha256(e["source_ref"], e["page"], e["quote"], e.get("segments"))
        if e["status"] == "VERIFIED":
            assert e["verified_by"] and e["verified_on"], e["clause_id"]
            assert e["verified_sha256"] == e["content_sha256"], e["clause_id"]
    # byte-for-byte reproduction by the generators: test_noi_bo_pack_still_reproduced, test_tt05_pack_reproduced_by_generator


def test_revised_in_marks_exactly_the_changed_clauses(packs):
    pack = build_noi_bo_pack.build(packs / "approvals" / "NOI_BO_WX.json")
    assert {c["clause_id"] for c in pack["clauses"] if c.get("revised_in")} == {
        "NOI_BO_WX:SHEET_REF_IN_RANGE", "NOI_BO_WX:HUMAN_D1", "NOI_BO_WX:HUMAN_D2", "NOI_BO_WX:HUMAN_E1"}
    assert {c["revised_in"] for c in pack["clauses"] if c.get("revised_in")} == {"2026.2"}


def test_content_sha256_covers_segments():
    base = packgen.content_sha256("Điều 1", 3, "q")
    assert packgen.content_sha256("Điều 1", 3, "q", None) == packgen.content_sha256("Điều 1", 3, "q", []) == base
    segs = [{"ref": "Điều 1", "page": 3}, {"ref": "Điều 2", "page": 5}]
    h = packgen.content_sha256("Điều 1", 3, "q", segs)
    assert h != base
    assert packgen.content_sha256("Điều 1", 3, "q", [segs[0], {"ref": "Điều 2", "page": 6}]) != h  # a segment page
    assert packgen.content_sha256("Điều 1", 3, "q", [segs[0], {"ref": "Điều 3", "page": 5}]) != h  # a segment ref
    assert packgen.content_sha256("Điều 1", 3, "q", segs[::-1]) != h  # the order


def test_segment_edit_without_new_hash_fails_generation(packs):
    data = sources_of(packs)
    e = entry_of(data, "TT05:D8_K1C_COMPONENTS")
    e["segments"][1]["page"] += 1
    path = packs / "sources" / "x.json"
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    with pytest.raises(ValueError, match=r"TT05:D8_K1C_COMPONENTS.*content_sha256"):
        build_tt05_pack.build(packs / "approvals" / "none.json", path)


def test_clause_sha256_covers_what_the_ceo_approves():
    clause = json.loads((REPO_PACKS / "TT05_2026.json").read_text(encoding="utf-8"))["clauses"][0]
    base = packgen.clause_sha256(clause)
    for key, value in (("check_kind", "HUMAN"), ("rule_id", "X"), ("params", {"a": 1}), ("severity", "MINOR"),
                       ("applies_to_marks", ["B"]), ("scope", "khác"), ("required_fact_kinds", ["z"]),
                       ("source_ref", "khác"), ("source_page", 99), ("source_quote", "khác")):
        changed = {**clause, key: value}
        assert packgen.clause_sha256(changed) != base, key
    for key, value in (("approval_status", "APPROVED"), ("approved_by", "x"), ("source_verified", "x"),
                       ("test_cases", []), ("revised_in", "9")):
        assert packgen.clause_sha256({**clause, key: value}) == base, key


# ---- command line ----------------------------------------------------------------------------------

def test_luat_requires_a_subcommand():
    with pytest.raises(SystemExit) as exc:
        main(["luat"])
    assert exc.value.code == 2


def test_luat_never_touches_a_dossier(packs, tmp_path, capsys):
    dossier = tmp_path / "ho_so"
    dossier.mkdir()
    (dossier / "a.txt").write_text("x", encoding="utf-8")
    run(["list"], capsys)
    run(["diff", NOI_BO], capsys)
    assert [p.name for p in dossier.iterdir()] == ["a.txt"]


def test_approve_refuses_when_regenerated_status_is_not_the_decision(packs, capsys, monkeypatch):
    import itertools

    counter = itertools.count()
    monkeypatch.setattr(packgen, "clause_sha256", lambda clause: f"{next(counter):064d}")  # never the same twice
    before = snapshot(packs)
    code, out, _ = run(["approve", NOI_BO, "--clause", "NOI_BO_WX:HUMAN_F4", "--by", "CEO", "--note", "x"], capsys)
    assert code == 2 and "chưa ở trạng thái APPROVED" in out and snapshot(packs) == before


# ---- E5: a malformed approvals file is refused with one specific line -------------------------------

@pytest.mark.parametrize("content,needle", [
    ({"pack_id": NOI_BO, "edition": "2026.2", "decisions": "x"}, "«decisions» phải là danh sách đối tượng"),
    ({"pack_id": NOI_BO, "edition": "2026.2", "decisions": ["x"]}, "mỗi đối tượng có clause_id"),
    ({"pack_id": NOI_BO, "edition": "2026.2", "decisions": [{"status": "APPROVED"}]}, "mỗi đối tượng có clause_id"),
    ({"pack_id": NOI_BO, "decisions": []}, "thiếu «edition»"),
    ({"pack_id": NOI_BO, "edition": 2026, "decisions": []}, "thiếu «edition»"),
    ({"pack_id": "KHAC", "edition": "2026.2", "decisions": []}, "thuộc gói KHAC"),
])
@pytest.mark.parametrize("command", [["diff", NOI_BO], ["approve", NOI_BO, "--clause", "NOI_BO_WX:HUMAN_F4",
                                                         "--by", "CEO", "--note", "x"]])
def test_malformed_approvals_file_is_refused(packs, capsys, content, needle, command):
    (packs / "approvals" / "NOI_BO_WX.json").write_text(json.dumps(content), encoding="utf-8")
    before = snapshot(packs)
    code, out, _ = run(command, capsys)
    assert code == 2 and needle in out and len(out.strip().splitlines()) == 1 and "Traceback" not in out
    assert snapshot(packs) == before
