"""Product tree schema wx_v2: one flat sheet list (danh_sach_to); all data fake (99.XX-00...)."""
import json
from pathlib import Path

from fake_dossier import make_fake_dossier

from hstk.extract.tree import extract_tree
from hstk.profile import draft_profile


def _v2() -> dict:
    return {
        "meta": {"ky_hieu_goc": "99.XX-00.00.00"},
        "danh_sach_to": [
            {"slot": 1, "ma": "99.XX-00.00.00 DK", "loai": "DK", "ten": "Danh muc", "to": 1, "tong_so_to": 1,
             "kho_giay": "A4"},
            {"slot": 2, "ma": "99.XX-00.00.00", "loai": "BK", "ten": "San pham gia", "to": 1, "tong_so_to": 1,
             "kho_giay": "A4"},
            {"slot": 3, "ma": "99.XX-00.00.00 BL", "loai": "BL", "ten": "Bo tri chung", "to": 1, "tong_so_to": 2,
             "kho_giay": "A3"},
            {"slot": 4, "ma": "99.XX-00.00.00 BL", "loai": "BL", "ten": "Bo tri chung 2", "to": 2, "tong_so_to": 2,
             "kho_giay": "A3"},
            {"slot": 5, "ma": "99.XX-00.00.00 SM", "loai": "SM", "ten": "San pham mua", "to": 1, "tong_so_to": 1,
             "kho_giay": "A4"},
            {"slot": 6, "ma": "99.XX-00.01.00", "loai": "BK", "ten": "Cum gia", "to": 1, "tong_so_to": 1,
             "kho_giay": "A4"},
            {"slot": 7, "ma": "99.XX-00.01.01", "loai": "CT", "ten": "Chi tiet gia", "to": 1, "tong_so_to": 1,
             "kho_giay": "A4"},
        ],
        "don_vi_co_bang_ke": [
            {"ma": "99.XX-00.00.00", "ten": "San pham gia", "to_bl": [],
             "bang_ke_dong": [{"vi_tri": None, "ma": "99.XX-00.00.00 BL", "ten": "Ban ve lap", "so_luong": 1},
                              {"vi_tri": 1, "ma": "99.XX-00.01.00", "ten": "Cum gia", "so_luong": "Theo bai",
                               "chu_thich": "B1/B2"}]},
            {"ma": "99.XX-00.01.00", "ten": "Cum gia",
             "bang_ke_dong": [{"vi_tri": 1, "ma": "99.XX-00.01.01", "ten": "Chi tiet gia", "so_luong": 2}]},
        ],
        "ban_ve_chi_tiet_rieng": [{"ma": "99.XX-00.01.01", "ten": "Chi tiet gia", "to": 1, "tong_so_to": 1}],
        "bang_doi_ma": [{"cu": "99.XX-00.07.00", "moi": "99.XX-00.01.00"}],
    }


def _profile(tmp_path, data):
    p = make_fake_dossier(tmp_path)
    (Path(p.root) / p.tree_json).write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return p.model_copy(update={"tree_schema": "wx_v2"})


def _of(facts, kind):
    return [f for f in facts if f.kind == kind]


def test_v2_sheets_take_doc_type_from_loai(tmp_path):
    facts = extract_tree(_profile(tmp_path, _v2()))
    assert not _of(facts, "tree_error")
    sheets = {f.locator.sheet: f.value for f in _of(facts, "tree_sheet")}
    assert sorted(sheets) == [1, 2, 3, 4, 5, 6, 7]
    assert sheets[4] == {"sheet": 4, "code": "99.XX-00.00.00 BL", "name": "Bo tri chung 2", "paper": "A3",
                         "sheet_no": 2, "sheet_total": 2, "doc_type": "BL"}
    assert sheets[5]["doc_type"] == "SM" and sheets[1]["doc_type"] == "DK"


def test_v2_bom_rows_go_to_the_bk_sheet_of_the_unit(tmp_path):
    rows = [f.value for f in _of(extract_tree(_profile(tmp_path, _v2())), "tree_bom_row")]
    by_sheet = {}
    for r in rows:
        by_sheet.setdefault(r["bom_sheet"], []).append(r)
    assert sorted(by_sheet) == [2, 6]
    assert by_sheet[2][1] == {"bom_sheet": 2, "index": 1, "position": "01", "code": "99.XX-00.01.00",
                              "name": "Cum gia", "qty": ["Theo bai"], "note": "B1/B2"}
    assert by_sheet[6][0]["qty"] == ["02"]


def test_v2_codes_ignore_the_old_codes_of_bang_doi_ma(tmp_path):
    codes = {f.value["code"] for f in _of(extract_tree(_profile(tmp_path, _v2())), "tree_code")}
    assert {"99.XX-00.00.00", "99.XX-00.01.00", "99.XX-00.01.01"} <= codes
    assert "99.XX-00.07.00" not in codes


def test_v2_unit_without_bk_sheet_is_a_tree_error(tmp_path):
    data = _v2()
    data["don_vi_co_bang_ke"][1]["ma"] = "99.XX-00.02.00"
    facts = extract_tree(_profile(tmp_path, data))
    assert [f.value["reason"] for f in _of(facts, "tree_error")] == [
        "Sai sơ đồ wx_v2: don_vi_co_bang_ke[1]: không có tờ bảng kê (loai BK) mã 99.XX-00.02.00 trong danh_sach_to"]


def test_v2_duplicate_slot_and_missing_key(tmp_path):
    data = _v2()
    data["danh_sach_to"][6]["slot"] = 6
    assert "trùng số tờ (slot) trong cây: 6" in _of(extract_tree(_profile(tmp_path, data)), "tree_error")[0].value["reason"]
    data = _v2()
    del data["danh_sach_to"][2]["loai"]
    reason = _of(extract_tree(_profile(tmp_path / "b", data)), "tree_error")[0].value["reason"]
    assert reason == "Sai sơ đồ wx_v2: danh_sach_to[2] thiếu khoá loai"


def test_v1_reader_on_a_v2_tree_names_the_schema(tmp_path):
    p = _profile(tmp_path, _v2()).model_copy(update={"tree_schema": "wx_v1"})
    reason = _of(extract_tree(p), "tree_error")[0].value["reason"]
    assert reason.startswith("Sai sơ đồ wx_v1:") and reason.endswith("khai tree_schema = wx_v2)")


def test_init_detects_the_schema(tmp_path):
    (tmp_path / "cay.json").write_text(json.dumps(_v2()), encoding="utf-8")
    p = draft_profile(tmp_path)
    assert (p.tree_json, p.tree_schema) == ("cay.json", "wx_v2")
    (tmp_path / "cay.json").write_text(json.dumps({"don_vi_co_bang_ke": []}), encoding="utf-8")
    assert draft_profile(tmp_path).tree_schema == "wx_v1"
