import json
from pathlib import Path

import pytest
from fake_dossier import make_fake_dossier

from hstk.extract import extract_all
from hstk.extract.bom import extract_bom
from hstk.extract.tree import extract_tree


def _of(facts, kind):
    return [f for f in facts if f.kind == kind]


def _tree_path(p) -> Path:
    return Path(p.root) / p.tree_json


def _write_tree(p, data):
    _tree_path(p).write_text(json.dumps(data), encoding="utf-8")


def _bom_dxf(p, n=3) -> Path:
    return next(q for q in sorted(Path(p.root).glob(p.sheet_dxf_glob)) if q.name.startswith(f"{n:02d}_"))


def test_tree_sheets(tmp_path):
    p = make_fake_dossier(tmp_path)
    sheets = {f.locator.sheet: f.value for f in _of(extract_tree(p), "tree_sheet")}
    assert sorted(sheets) == [1, 2, 3]
    assert sheets[1]["paper"] == "A3"
    assert sheets[1]["code"] == "99.XX-00.00.01"
    assert sheets[1]["doc_type"] == "BL"
    assert sheets[3] == {"sheet": 3, "code": "99.XX-00.00.00", "name": "Bang ke gia", "paper": "A4",
                         "sheet_no": 1, "sheet_total": 1, "doc_type": "BK"}


def test_tree_codes_and_rows(tmp_path):
    p = make_fake_dossier(tmp_path)
    facts = extract_tree(p)
    codes = {f.value["code"] for f in _of(facts, "tree_code")}
    assert {"99.XX-00.00.00", "99.XX-00.00.01", "99.XX-00.00.02"} <= codes
    rows = [f.value for f in _of(facts, "tree_bom_row")]
    assert rows[0] == {"bom_sheet": 3, "index": 0, "position": "01", "code": "99.XX-00.00.01",
                       "name": "Cum gia 1", "qty": ["02"], "note": None}
    assert rows[1]["qty"] == ["01"] and rows[1]["position"] == "02"


def test_tree_qty_normalization(tmp_path):
    p = make_fake_dossier(tmp_path)
    data = json.loads(_tree_path(p).read_text(encoding="utf-8"))
    data["don_vi_co_bang_ke"][0]["bang_ke_dong"] = [
        {"vi_tri": "a", "ma": None, "ten": "X", "so_luong": {"p": 2, "q": 0}, "chu_thich": "n"},
        {"vi_tri": None, "ten": "Y", "so_luong": "2+1"}]
    _write_tree(p, data)
    rows = [f.value for f in _of(extract_tree(p), "tree_bom_row")]
    assert rows[0]["qty"] == ["02", "-"] and rows[0]["position"] == "a" and rows[0]["note"] == "n"
    assert rows[1]["qty"] == ["2+1"] and rows[1]["position"] is None and rows[1]["code"] is None


def test_tree_missing_file(tmp_path):
    p = make_fake_dossier(tmp_path)
    _tree_path(p).unlink()
    facts = extract_tree(p)
    assert len(facts) == 1 and facts[0].kind == "tree_error" and facts[0].quality == "UNREADABLE"
    p2 = p.model_copy(update={"tree_json": None})
    assert [f.kind for f in extract_tree(p2)] == ["tree_error"]


def test_tree_invalid_json(tmp_path):
    p = make_fake_dossier(tmp_path)
    _tree_path(p).write_text("{not json", encoding="utf-8")
    assert [f.kind for f in extract_tree(p)] == ["tree_error"]


def test_tree_bad_schema(tmp_path):
    p = make_fake_dossier(tmp_path)
    _write_tree(p, {"danh_muc_bang_ke": None, "ban_ve_chi_tiet_rieng": []})
    facts = extract_tree(p)
    assert [f.kind for f in facts] == ["tree_error"]
    assert "don_vi_co_bang_ke" in facts[0].value["reason"]


def test_tree_entry_missing_key(tmp_path):
    p = make_fake_dossier(tmp_path)
    data = json.loads(_tree_path(p).read_text(encoding="utf-8"))
    del data["don_vi_co_bang_ke"][0]["slot_bk"]
    _write_tree(p, data)
    facts = extract_tree(p)
    assert [f.kind for f in facts] == ["tree_error"]
    assert "slot_bk" in facts[0].value["reason"]


def test_bom_rows(tmp_path):
    p = make_fake_dossier(tmp_path)
    facts = extract_bom(p, _bom_dxf(p), 3)
    assert [f.kind for f in facts] == ["bom_row", "bom_row"]
    assert facts[0].value["index"] == 0
    assert "99.XX-00.00.01" in facts[0].value["cells"] and "02" in facts[0].value["cells"]
    assert facts[0].value["cells"] == ["01", "99.XX-00.00.01", "Cum gia 1", "02"]
    assert facts[1].value["cells"][-1] == "01"
    assert facts[0].locator.sheet == 3 and facts[0].locator.handle
    assert facts[0].fact_id.endswith(":row000")


def test_bom_none_when_range_unset_or_no_frame(tmp_path):
    p = make_fake_dossier(tmp_path)
    assert extract_bom(p.model_copy(update={"bom_table_y_range": None}), _bom_dxf(p), 3) == []
    p2 = make_fake_dossier(tmp_path / "nf", no_frame=3)
    assert extract_bom(p2, _bom_dxf(p2), 3) == []


def test_bom_qty_mismatch_defect(tmp_path):
    p = make_fake_dossier(tmp_path, bom_qty_mismatch=True)
    facts = extract_bom(p, _bom_dxf(p), 3)
    assert facts[0].value["cells"][-1] == "03"
    tree_rows = [f.value for f in _of(extract_tree(p), "tree_bom_row")]
    assert tree_rows[0]["qty"] == ["02"]


def test_extract_all_includes_tree_and_bom_only_on_bom_sheet(tmp_path):
    p = make_fake_dossier(tmp_path)
    facts = extract_all(p)
    assert len(_of(facts, "tree_sheet")) == 3
    bom = _of(facts, "bom_row")
    assert len(bom) == 2 and {f.locator.sheet for f in bom} == {3}
    p2 = make_fake_dossier(tmp_path / "x")
    _tree_path(p2).unlink()
    f2 = extract_all(p2)
    assert [f.kind for f in f2 if f.kind.startswith("tree_")] == ["tree_error"]
    assert _of(f2, "bom_row") == []


def _edit_tree(p, fn):
    data = json.loads(_tree_path(p).read_text(encoding="utf-8"))
    fn(data)
    _write_tree(p, data)


def _single_error(facts, *needles):
    assert [f.kind for f in facts] == ["tree_error"] and facts[0].quality == "UNREADABLE"
    for n in needles:
        assert n in facts[0].value["reason"]


def test_tree_duplicate_slot_dk_vs_bk(tmp_path):
    p = make_fake_dossier(tmp_path)
    _edit_tree(p, lambda d: d.update(danh_muc_bang_ke={
        "slot": 3, "ma": "99.XX-00.00.00", "ten": "Danh muc", "kho_giay": "A4"}))
    _single_error(extract_tree(p), "3")


def test_tree_duplicate_slot_in_cac_to(tmp_path):
    p = make_fake_dossier(tmp_path)

    def dup(d):
        cac = d["don_vi_co_bang_ke"][0]["ban_ve_lap"]["cac_to"]
        cac[1]["slot"] = cac[0]["slot"]

    _edit_tree(p, dup)
    _single_error(extract_tree(p), "1")


def test_tree_duplicate_slot_two_units(tmp_path):
    p = make_fake_dossier(tmp_path)

    def dup(d):
        u = dict(d["don_vi_co_bang_ke"][0])
        u["ban_ve_lap"] = None
        d["don_vi_co_bang_ke"].append(u)

    _edit_tree(p, dup)
    _single_error(extract_tree(p), "3")


def test_tree_invalid_code_regex(tmp_path):
    p = make_fake_dossier(tmp_path).model_copy(update={"code_regex": "99("})
    _single_error(extract_tree(p), "code_regex")


def test_tree_dk_ct_and_ma_fallback(tmp_path):
    p = make_fake_dossier(tmp_path)

    def edit(d):
        d["danh_muc_bang_ke"] = {"slot": 4, "ma": "99.XX-00.00.07", "ten": "Danh muc", "kho_giay": "A3"}
        d["ban_ve_chi_tiet_rieng"] = [{"slot": 5, "ma": "99.XX-00.00.08", "ten": "Chi tiet", "kho_giay": "A4"}]
        for e in d["don_vi_co_bang_ke"][0]["ban_ve_lap"]["cac_to"]:
            e.pop("ma", None)

    _edit_tree(p, edit)
    sheets = {f.locator.sheet: f.value for f in _of(extract_tree(p), "tree_sheet")}
    assert sheets[4] == {"sheet": 4, "code": "99.XX-00.00.07", "name": "Danh muc", "paper": "A3",
                         "sheet_no": 1, "sheet_total": 1, "doc_type": "DK"}
    assert sheets[5]["doc_type"] == "CT" and sheets[5]["code"] == "99.XX-00.00.08"
    assert sheets[1]["doc_type"] == "BL" and sheets[1]["code"] == "99.XX-00.00.00 BL"


def test_row_keys_sort_in_index_order(tmp_path):
    p = make_fake_dossier(tmp_path)

    def rows(d):
        d["don_vi_co_bang_ke"][0]["bang_ke_dong"] = [
            {"vi_tri": i + 1, "ten": f"R{i}", "so_luong": 1} for i in range(11)]

    _edit_tree(p, rows)
    tr = sorted(_of(extract_tree(p), "tree_bom_row"), key=lambda f: f.fact_id)
    assert [f.value["index"] for f in tr] == list(range(11))
    import ezdxf
    path = _bom_dxf(p)
    doc = ezdxf.readfile(str(path))
    for i in range(2, 11):
        doc.modelspace().add_mtext(f"{i + 1:02d}", dxfattribs={"char_height": 50, "insert": (300, 4800 - i * 300)})
    doc.saveas(path)
    bom = sorted(extract_bom(p, path, 3), key=lambda f: f.fact_id)
    assert [f.value["index"] for f in bom] == list(range(11))


def test_bom_heading_filter_is_ascii_digit(tmp_path):
    import ezdxf
    p = make_fake_dossier(tmp_path)
    path = _bom_dxf(p)
    doc = ezdxf.readfile(str(path))
    doc.modelspace().add_mtext("\u0663 tieu de", dxfattribs={"char_height": 50, "insert": (300, 2000)})
    doc.saveas(path)
    assert len(extract_bom(p, path, 3)) == 2
