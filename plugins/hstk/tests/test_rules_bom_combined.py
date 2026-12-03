import json
from pathlib import Path

import ezdxf
import pymupdf as fitz

import hstk.extract.combined as combined_mod
from audit_helpers import audit_fake
from fake_dossier import make_fake_dossier, rebuild_combined
from hstk.contracts import Result, SafeState
from hstk.extract import extract_all


def _by_clause(res, clause):
    return [f for f in res.findings if f.clause_id == f"NOI_BO_WX:{clause}"]


def _only(res, clause):
    assert len(res.findings) == 1, [f.message for f in res.findings]
    f = res.findings[0]
    assert f.clause_id == f"NOI_BO_WX:{clause}"
    assert f.result == Result.FAIL
    return f


def _only_evidence(res, clause):
    assert len(res.findings) == 1, [f.message for f in res.findings]
    f = res.findings[0]
    assert f.clause_id == f"NOI_BO_WX:{clause}"
    assert f.result == Result.INDETERMINATE and f.state == SafeState.NEEDS_EVIDENCE
    return f


def _fake_oda(equal, **extra):
    def fn(profile, doc_types):
        return {"available": True, "by_type_equal": equal, **extra}
    return fn


def _with_dwg(profile):
    profile.combined.dwg = "ban_ve/bo_gop.dwg"


def _ref_dxf(profile) -> Path:
    return Path(profile.root) / "tham_khao" / "01_tk.dxf"


def _add_ref_text(text, height=50):
    def mutate(profile):
        doc = ezdxf.readfile(str(_ref_dxf(profile)))
        doc.modelspace().add_mtext(text, dxfattribs={"char_height": height, "insert": (400, 3000)})
        doc.saveas(str(_ref_dxf(profile)))
    return mutate


def _edit_tree(fn):
    def mutate(profile):
        p = Path(profile.root) / "ban_ve" / "tree.json"
        data = json.loads(p.read_text(encoding="utf-8"))
        fn(data)
        p.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return mutate


def _bom_row(data, i):
    return data["don_vi_co_bang_ke"][0]["bang_ke_dong"][i]


# ---- clean ------------------------------------------------------------------

def test_clean_still_clean(tmp_path):
    res = audit_fake(tmp_path)
    assert res.findings == []
    assert res.clauses_run == 16  # COMBINED_DWG_ROUNDTRIP skipped: no combined.dwg


def test_clean_with_dwg_roundtrip(tmp_path, monkeypatch):
    monkeypatch.setattr(combined_mod, "_roundtrip", _fake_oda(True))
    res = audit_fake(tmp_path, mutate=_with_dwg)
    assert res.findings == []
    assert res.clauses_run == 17


# ---- B1 ---------------------------------------------------------------------

def test_bom_qty_mismatch(tmp_path):
    f = _only(audit_fake(tmp_path, bom_qty_mismatch=True), "BOM_ROW_MATCH_TREE")
    assert "02" in f.message and "số lượng" in f.message
    assert f.locators[0].sheet == 3


def test_bom_row_count_mismatch(tmp_path):
    f = _only(audit_fake(tmp_path, mutate=_edit_tree(
        lambda d: d["don_vi_co_bang_ke"][0]["bang_ke_dong"].pop())), "BOM_ROW_MATCH_TREE")
    assert "số dòng" in f.message and "bản vẽ 2" in f.message and "cây 1" in f.message


def test_bom_name_missing(tmp_path):
    def rename(d):
        _bom_row(d, 1)["ten"] = "Chi tiet la"

    f = _only(audit_fake(tmp_path, mutate=_edit_tree(rename)), "BOM_ROW_MATCH_TREE")
    assert "Chi tiet la" in f.message and "tên" in f.message


def test_bom_code_note_position_missing(tmp_path):
    def edit(d):
        row = _bom_row(d, 1)
        row["ma"] = "99.XX-00.00.88"
        row["chu_thich"] = "ghi chu la"
        row["vi_tri"] = 77

    f = _only(audit_fake(tmp_path, mutate=_edit_tree(edit)), "BOM_ROW_MATCH_TREE")
    for needle in ("99.XX-00.00.88", "ghi chu la", "77", "ký hiệu", "chú thích", "vị trí"):
        assert needle in f.message, f.message


def _bom_dxf(profile) -> Path:
    return Path(profile.root) / "ban_ve" / "dxf" / "03_bang_ke.dxf"


def _edit_bom_dxf(fn):
    def mutate(profile):
        doc = ezdxf.readfile(str(_bom_dxf(profile)))
        fn(doc.modelspace())
        doc.saveas(str(_bom_dxf(profile)))
        rebuild_combined(profile)
    return mutate


def _both(*mutations):
    def mutate(profile):
        for m in mutations:
            m(profile)
    return mutate


def _set_qty(value):
    def fn(d):
        _bom_row(d, 0)["so_luong"] = value
    return _edit_tree(fn)


def test_bom_qty_only_inside_other_cell(tmp_path):
    def fn(msp):
        for e in msp.query("MTEXT"):
            if e.plain_text() == "02" and abs(e.dxf.insert.x - 3000) < 1:
                e.text = "M10x02"

    res = audit_fake(tmp_path, mutate=_edit_bom_dxf(fn))
    f = _only(res, "BOM_ROW_MATCH_TREE")
    assert "số lượng «02»" in f.message


def test_bom_qty_equal_to_position_not_double_counted(tmp_path):
    f = _only(audit_fake(tmp_path, mutate=_set_qty(1)), "BOM_ROW_MATCH_TREE")
    assert "số lượng «01»" in f.message and "vị trí" not in f.message


def test_bom_qty_multiplicity(tmp_path):
    f = _only(audit_fake(tmp_path, mutate=_set_qty({"a": 2, "b": 2})), "BOM_ROW_MATCH_TREE")
    assert "số lượng «02»" in f.message


def test_bom_variant_qty_with_dash(tmp_path):
    add_dash = _edit_bom_dxf(lambda msp: msp.add_mtext("-", dxfattribs={"char_height": 50, "insert": (3900, 4800)}))
    qty = _set_qty({"a": 2, "b": 0})
    assert audit_fake(tmp_path / "a", mutate=_both(qty, add_dash)).findings == []
    f = _only(audit_fake(tmp_path / "b", mutate=_both(qty, rebuild_combined)), "BOM_ROW_MATCH_TREE")
    assert "số lượng «-»" in f.message


def _set_code(code):
    def fn(d):
        _bom_row(d, 0)["ma"] = code
    return _edit_tree(fn)


def test_bom_code_must_be_cell_or_prefix_before_space(tmp_path):
    f = _only(audit_fake(tmp_path / "a", mutate=_set_code("99.XX-00.00.0")), "BOM_ROW_MATCH_TREE")
    assert "ký hiệu «99.XX-00.00.0»" in f.message
    suffixed = _edit_bom_dxf(lambda msp: [setattr(e, "text", "99.XX-00.00.01 BL")
                                          for e in msp.query("MTEXT") if e.plain_text() == "99.XX-00.00.01"])
    assert audit_fake(tmp_path / "b", mutate=_both(_set_code("99.XX-00.00.01"), suffixed)).findings == []


# ---- C1 ---------------------------------------------------------------------

def test_combined_extra_entity(tmp_path):
    f = _only(audit_fake(tmp_path, combined_extra_entity=True), "COMBINED_ENTITY_COUNT")
    assert f.locators[0].sheet == 1


def test_combined_unassigned_entity(tmp_path):
    def mutate(profile):
        path = Path(profile.root) / profile.combined.dxf
        doc = ezdxf.readfile(str(path))
        doc.modelspace().add_line((900000, 900000), (900100, 900000))
        doc.saveas(str(path))

    f = _only(audit_fake(tmp_path, mutate=mutate), "COMBINED_ENTITY_COUNT")
    assert "chưa thuộc ô" in f.message


def test_combined_dxf_unreadable(tmp_path):
    def mutate(profile):
        (Path(profile.root) / profile.combined.dxf).write_text("not a dxf", encoding="utf-8")

    f = _only(audit_fake(tmp_path, mutate=mutate), "COMBINED_ENTITY_COUNT")
    assert "không đọc được" in f.message


def test_entity_count_without_combined_cell():
    from hstk.contracts import Fact, Locator
    from hstk.engine import RuleContext
    from hstk.rules.combined_rules import combined_entity_count

    def fact(kind, sheet, value):
        return Fact(fact_id=f"{kind}:x:{sheet}", kind=kind, locator=Locator(document="x", sheet=sheet),
                    value=value, extractor="t")

    facts = [fact("combined_total", None, {"total": 1, "unassigned": 0, "no_extent": 0}),
             fact("entity_count", 5, {"total": 1, "with_extent": 1, "by_type": {}})]
    out = list(combined_entity_count(RuleContext(None, facts), None))
    assert len(out) == 1 and "không có ô cho tờ 5" in out[0].message


# ---- C3 ---------------------------------------------------------------------

def test_combined_pdf_short(tmp_path):
    f = _only(audit_fake(tmp_path, combined_pdf_short=True), "COMBINED_PDF_MATCH")
    assert "2 trang" in f.message and "3 tờ" in f.message


def test_combined_pdf_missing(tmp_path):
    def mutate(profile):
        (Path(profile.root) / profile.combined.pdf).unlink()

    f = _only(audit_fake(tmp_path, mutate=mutate), "COMBINED_PDF_MATCH")
    assert "không có" in f.message


def test_combined_pdf_unreadable(tmp_path):
    def mutate(profile):
        (Path(profile.root) / profile.combined.pdf).write_bytes(b"not a pdf")

    f = _only(audit_fake(tmp_path, mutate=mutate), "COMBINED_PDF_MATCH")
    assert "không đọc được" in f.message


def test_combined_pdf_mismatch_pages(tmp_path):
    def mutate(profile):
        pdfs = Path(profile.root) / "ban_ve" / "pdf"
        comb = Path(profile.root) / profile.combined.pdf
        out = fitz.open()
        for stem in ("01_cum_1", "03_bang_ke", "03_bang_ke"):  # page 2 should be sheet 2
            with fitz.open(pdfs / f"{stem}.pdf") as src:
                out.insert_pdf(src)
        tmp = comb.with_name("new.pdf")
        out.save(tmp)
        out.close()
        tmp.replace(comb)

    f = _only(audit_fake(tmp_path, mutate=mutate), "COMBINED_PDF_MATCH")
    assert "không trùng" in f.message and "2" in f.message


# ---- C4 ---------------------------------------------------------------------

def test_dwg_unavailable_needs_evidence(tmp_path, monkeypatch):
    monkeypatch.setattr(combined_mod, "_converter", lambda: None)
    f = _only_evidence(audit_fake(tmp_path, mutate=_with_dwg), "COMBINED_DWG_ROUNDTRIP")
    assert "ODA File Converter" in f.message


def test_dwg_roundtrip_differs(tmp_path, monkeypatch):
    monkeypatch.setattr(combined_mod, "_roundtrip", _fake_oda(False))
    f = _only(audit_fake(tmp_path, mutate=_with_dwg), "COMBINED_DWG_ROUNDTRIP")
    assert "DWG" in f.message


def test_dwg_converter_error_needs_evidence(tmp_path, monkeypatch):
    monkeypatch.setattr(combined_mod, "_roundtrip", _fake_oda(None, error="bộ chuyển hỏng"))
    f = _only_evidence(audit_fake(tmp_path, mutate=_with_dwg), "COMBINED_DWG_ROUNDTRIP")
    assert "bộ chuyển hỏng" in f.message


# ---- profile.combined None --------------------------------------------------

def test_no_combined_profile_skips_rules(tmp_path):
    def mutate(profile):
        profile.combined = None

    res = audit_fake(tmp_path, mutate=mutate)
    assert [f for f in res.findings if "COMBINED_" in f.clause_id] == []
    assert res.findings == []
    assert res.clauses_run == 14  # 16 minus COMBINED_ENTITY_COUNT and COMBINED_PDF_MATCH


# ---- C5 ---------------------------------------------------------------------

def test_temp_dir_flagged(tmp_path):
    def mutate(profile):
        (Path(profile.root) / "ban_ve" / "_oda_out").mkdir()

    f = _only(audit_fake(tmp_path, mutate=mutate), "NO_TEMP_DIRS")
    assert "_oda_out" in f.message
    assert f.locators[0].document == "ban_ve/_oda_out"


# ---- E2 / reference documents ----------------------------------------------

def test_reference_unmarked(tmp_path):
    f = _only(audit_fake(tmp_path, reference_unmarked=True), "REFERENCE_DOC_MARKED")
    assert f.locators[0].document.startswith("tham_khao/")


def test_reference_uses_tree_code_with_suffix(tmp_path):
    def retag(d):
        d["don_vi_co_bang_ke"][0]["ban_ve_lap"]["cac_to"][0]["ma"] = "99.XX-00.00.00 BS"

    res = audit_fake(tmp_path, mutate=_edit_tree(retag))
    refs = _by_clause(res, "REFERENCE_DOC_MARKED")  # the retag also trips TITLE_BLOCK_MATCH_TREE: ignore it
    assert len(refs) == 1 and refs[0].locators[0].document.startswith("tham_khao/")
    assert "99.XX-00.00.00 BS" in refs[0].message


def test_reference_frame_not_clean(tmp_path):
    def mutate(profile):
        _ref_dxf(profile).write_text("not a dxf", encoding="utf-8")

    f = _only(audit_fake(tmp_path, mutate=mutate), "REFERENCE_DOC_MARKED")
    assert "01_tk.dxf" in f.message


def test_reference_facts_ignored_by_sheet_rules(tmp_path):
    res = audit_fake(tmp_path, mutate=_add_ref_text("chữ lẻ", height=60))
    assert res.findings == []


def test_retired_term_in_reference_dxf(tmp_path):
    f = _only(audit_fake(tmp_path, mutate=_add_ref_text("GIA CU")), "RETIRED_TERM_ABSENT")
    assert f.locators[0].document.startswith("tham_khao/")
    assert "tham_khao/01_tk.dxf" in f.message


def test_reference_facts_flagged_and_unique(tmp_path):
    facts = extract_all(make_fake_dossier(tmp_path))
    ref = [f for f in facts if f.locator.document.startswith("tham_khao/")
           and f.kind in ("frame", "text", "title_block", "entity_count", "line_style")]
    assert {f.kind for f in ref} >= {"frame", "text", "title_block", "entity_count"}
    assert all(f.locator.sheet is None and f.value.get("reference") is True for f in ref)
    assert len({f.fact_id for f in facts}) == len(facts)
    assert not any(f.value.get("reference") for f in facts if f.locator.document.startswith("ban_ve/"))


def test_reference_marker_in_any_title_block_text(tmp_path):
    def mutate(profile):
        path = Path(profile.root) / "tham_khao" / "01_tk.dxf"
        doc = ezdxf.readfile(str(path))
        for e in doc.modelspace().query("MTEXT"):
            if "Tài liệu tham khảo" in e.plain_text() and "BS" in e.plain_text():
                e.text = "99.XX-00.00.00 BS"
        doc.modelspace().add_mtext("Tài liệu tham khảo — không thuộc bộ bản vẽ",
                                   dxfattribs={"char_height": 50, "insert": (4600, 200)})
        doc.saveas(str(path))

    assert audit_fake(tmp_path, mutate=mutate).findings == []

