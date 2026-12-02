import json
import shutil
from pathlib import Path

import ezdxf
import pytest

from audit_helpers import audit_fake
from fake_dossier import rebuild_combined
from hstk.contracts import Result, SafeState


def _only(res, clause_suffix, sheet):
    assert len(res.findings) == 1, [f.message for f in res.findings]
    f = res.findings[0]
    assert f.clause_id == f"NOI_BO_WX:{clause_suffix}"
    assert f.locators[0].sheet == sheet
    assert f.result == Result.FAIL
    return f


def _dxf(profile, name):
    return Path(profile.root) / "ban_ve" / "dxf" / name


def test_clean_dossier_no_findings(tmp_path):
    res = audit_fake(tmp_path)
    assert res.findings == []
    assert res.clauses_run == 16


@pytest.mark.parametrize("defect,sheet,clause", [
    ("no_frame", 2, "FRAME_PRESENT"),
    ("retired_term", 2, "RETIRED_TERM_ABSENT"),
    ("bad_sheet_ref", 1, "SHEET_REF_IN_RANGE"),
    ("odd_text_height", 2, "TEXT_HEIGHT_STANDARD"),
    ("wrong_pdf_size", 1, "PDF_SIZE_MATCH_FRAME"),
    ("missing_pdf", 3, "FILESET_COMPLETE"),
    ("absent_doc_ref", 2, "ABSENT_DOC_REF"),
])
def test_defect_gives_one_finding(tmp_path, defect, sheet, clause):
    res = audit_fake(tmp_path, **{defect: sheet})
    _only(res, clause, sheet)


def test_title_block_mismatch(tmp_path):
    def mutate(profile):
        p = Path(profile.root) / "ban_ve" / "tree.json"
        data = json.loads(p.read_text(encoding="utf-8"))
        data["don_vi_co_bang_ke"][0]["ban_ve_lap"]["cac_to"][1]["ten_to"] = "Khung khac"
        p.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")

    res = audit_fake(tmp_path, mutate=mutate)
    f = _only(res, "TITLE_BLOCK_MATCH_TREE", 2)
    assert "Khung khac" in f.message and "CUM GIA 2" in f.message


def test_no_tree_gives_needs_evidence(tmp_path):
    res = audit_fake(tmp_path, mutate=lambda p: (Path(p.root) / p.tree_json).unlink())
    by_clause = {f.clause_id: f for f in res.findings}
    for cid in ("FILESET_COMPLETE", "TITLE_BLOCK_MATCH_TREE", "CODE_REF_IN_TREE"):
        assert by_clause[f"NOI_BO_WX:{cid}"].state == SafeState.NEEDS_EVIDENCE
    tr = [f for f in res.findings if f.clause_id == "NOI_BO_WX:TREE_READABLE"]
    assert len(tr) == 1 and tr[0].result == Result.FAIL
    assert "NOI_BO_WX:RETIRED_TERM_ABSENT" not in by_clause  # ran, no violation
    for cid in ("BOM_ROW_MATCH_TREE", "REFERENCE_DOC_MARKED"):  # these also need the tree
        assert by_clause[f"NOI_BO_WX:{cid}"].state == SafeState.NEEDS_EVIDENCE
    assert sorted(c.removeprefix("NOI_BO_WX:") for c in by_clause) == sorted([
        "FILESET_COMPLETE", "TITLE_BLOCK_MATCH_TREE", "CODE_REF_IN_TREE", "TREE_READABLE",
        "BOM_ROW_MATCH_TREE", "REFERENCE_DOC_MARKED"])
    assert len(res.findings) == 6


def test_ambiguous_paper_flagged(tmp_path):
    def mutate(profile):
        profile.units_per_mm = None
        path = _dxf(profile, "02_cum_2.dxf")
        doc = ezdxf.readfile(str(path))
        blk = doc.blocks.new("KhungIn")
        blk.add_lwpolyline([(0, 0), (4200, 0), (4200, 5940), (0, 5940)], close=True)
        for ins in doc.modelspace().query("INSERT"):
            ins.dxf.name = "KhungIn"
        doc.saveas(str(path))

    res = audit_fake(tmp_path, mutate=mutate)
    f = _only(res, "FRAME_PRESENT", 2)
    assert "khổ giấy" in f.message


def test_duplicate_sheet_flagged(tmp_path):
    def mutate(profile):
        shutil.copy(_dxf(profile, "02_cum_2.dxf"), _dxf(profile, "02_dup.dxf"))

    res = audit_fake(tmp_path, mutate=mutate)
    _only(res, "FILESET_COMPLETE", 2)


def _add_note(profile, text):
    path = _dxf(profile, "01_cum_1.dxf")
    doc = ezdxf.readfile(str(path))
    doc.modelspace().add_mtext(text, dxfattribs={"char_height": 50, "insert": (400, 3600)})
    doc.saveas(str(path))
    rebuild_combined(profile)  # keep the combined set in step with the edited sheet


def test_code_ref_variant_suffix_passes(tmp_path):
    def mutate(profile):
        profile.code_regex = r"99\.XX-\d\d\.\d\d\.\d\d(?:-\d+)?"
        _add_note(profile, "xem 99.XX-00.00.02-1")

    assert audit_fake(tmp_path, mutate=mutate).findings == []


def test_code_ref_unknown_flagged(tmp_path):
    res = audit_fake(tmp_path, mutate=lambda p: _add_note(p, "xem 99.XX-00.00.07"))
    f = _only(res, "CODE_REF_IN_TREE", 1)
    assert "99.XX-00.00.07" in f.message


def test_bom_sheet_text_height_skipped(tmp_path):
    # the odd note on sheet 3 sits inside the BOM table area: table sheets are skipped
    assert audit_fake(tmp_path, odd_text_height=3).findings == []


def test_line_style_wrong_dash_flagged(tmp_path):
    def mutate(profile):
        profile.line_styles[0].dash_mm = 5.0

    res = audit_fake(tmp_path, mutate=mutate)
    assert {f.clause_id for f in res.findings} == {"NOI_BO_WX:LINE_STYLE_STANDARD"}
    assert sorted(f.locators[0].sheet for f in res.findings) == [1, 2, 3]  # every sheet draws HIDDEN


# ---- branch coverage -------------------------------------------------------

def _edit_tree(fn):
    def mutate(profile):
        p = Path(profile.root) / "ban_ve" / "tree.json"
        data = json.loads(p.read_text(encoding="utf-8"))
        fn(data["don_vi_co_bang_ke"][0]["ban_ve_lap"]["cac_to"])
        p.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return mutate


def _msgs(res, clause, sheet=None):
    return [f.message for f in res.findings if f.clause_id == f"NOI_BO_WX:{clause}"
            and (sheet is None or f.locators[0].sheet == sheet)]


def _one(res, clause, sheet=None):
    m = _msgs(res, clause, sheet)
    assert len(m) == 1, [f.message for f in res.findings]
    return m[0]


def _set(key, value):
    def fn(cac_to):
        cac_to[1][key] = value
    return _edit_tree(fn)


def test_title_block_code_differs(tmp_path):
    m = _one(audit_fake(tmp_path, mutate=_set("ma", "99.XX-00.00.77")), "TITLE_BLOCK_MATCH_TREE", 2)
    assert "ký hiệu" in m and "99.XX-00.00.77" in m


def test_title_block_sheet_no_differs(tmp_path):
    m = _one(audit_fake(tmp_path, mutate=_set("to", 5)), "TITLE_BLOCK_MATCH_TREE", 2)
    assert "tờ: bản vẽ 2, cây 5" in m


def test_title_block_sheet_total_differs(tmp_path):
    m = _one(audit_fake(tmp_path, mutate=_set("tong_so_to", 9)), "TITLE_BLOCK_MATCH_TREE", 2)
    assert "số tờ: bản vẽ 3, cây 9" in m


def test_title_block_paper_differs(tmp_path):
    m = _one(audit_fake(tmp_path, mutate=_set("kho_giay", "A3")), "TITLE_BLOCK_MATCH_TREE", 2)
    assert "khổ: bản vẽ A4, cây A3" in m


def test_sheet_absent_from_tree(tmp_path):
    res = audit_fake(tmp_path, mutate=_edit_tree(lambda cac_to: cac_to.pop(1)))
    assert "Tờ 2 không có trong cây" in _one(res, "TITLE_BLOCK_MATCH_TREE", 2)


def test_title_block_tree_code_none_does_not_raise():
    from hstk.contracts import Fact, Locator
    from hstk.rules.sheets import _tb_diffs

    def fact(kind, value):
        return Fact(fact_id=f"{kind}:x:1", kind=kind, locator=Locator(document="x", sheet=1),
                    value=value, extractor="t")

    tb = fact("title_block", {"code_text": "99.XX-00.00.01", "name": "A", "sheet_no": 1, "sheet_total": 1})
    fr = fact("frame", {"paper": "A4"})
    tr = fact("tree_sheet", {"code": None, "name": "A", "sheet_no": 1, "sheet_total": 1, "paper": "A4"})
    diffs = _tb_diffs(tb, fr, tr)
    assert len(diffs) == 1 and diffs[0].startswith("ký hiệu")


def _delete_sheet2(profile):
    for sub, ext in (("dxf", "dxf"), ("pdf", "pdf")):
        (Path(profile.root) / "ban_ve" / sub / f"02_cum_2.{ext}").unlink()


def test_fileset_sheet_missing_both_files(tmp_path):
    res = audit_fake(tmp_path, mutate=_delete_sheet2)
    assert any("Tờ 2" in m and "thiếu cả tệp DXF và PDF" in m for m in _msgs(res, "FILESET_COMPLETE"))


def test_fileset_gap_in_numbering(tmp_path):
    res = audit_fake(tmp_path, mutate=_delete_sheet2)
    assert any("không liền từ 1" in m and "tờ 2" in m for m in _msgs(res, "FILESET_COMPLETE"))


def test_sheet_ref_below_one(tmp_path):
    m = _one(audit_fake(tmp_path, mutate=lambda p: _add_note(p, "xem tờ 0")), "SHEET_REF_IN_RANGE", 1)
    assert "tờ 0" in m


def _layer_lines(profile, fn):
    path = _dxf(profile, "01_cum_1.dxf")
    doc = ezdxf.readfile(str(path))
    for e in doc.modelspace().query("LINE"):
        fn(e)
    doc.saveas(str(path))


def test_line_style_wrong_linetype(tmp_path):
    def mutate(profile):
        profile.line_styles[0].linetype = "CENTER"

    msgs = _msgs(audit_fake(tmp_path, mutate=mutate), "LINE_STYLE_STANDARD", 1)
    assert len(msgs) == 1 and "CENTER" in msgs[0] and "DASHED" in msgs[0]


def test_line_style_missing_dash(tmp_path):
    def mutate(profile):
        profile.line_styles[0].linetype = "CONTINUOUS"  # sheet 1 matches the type but has no dashes
        _layer_lines(profile, lambda e: setattr(e.dxf, "linetype", "CONTINUOUS"))

    msgs = _msgs(audit_fake(tmp_path, mutate=mutate), "LINE_STYLE_STANDARD", 1)
    assert len(msgs) == 1 and "đoạn không có mm" in msgs[0]


def test_title_block_name_height(tmp_path):
    def mutate(profile):
        path = _dxf(profile, "01_cum_1.dxf")
        doc = ezdxf.readfile(str(path))
        for e in doc.modelspace().query("MTEXT"):
            if e.plain_text() == "CUM GIA 1":
                e.dxf.char_height = 60  # 3.0 mm
        doc.saveas(str(path))

    m = _one(audit_fake(tmp_path, mutate=mutate), "TEXT_HEIGHT_STANDARD", 1)
    assert "ô tên" in m and "3 mm" in m


def test_pdf_unreadable(tmp_path):
    def mutate(profile):
        (Path(profile.root) / "ban_ve" / "pdf" / "02_cum_2.pdf").write_bytes(b"not a pdf")

    m = _one(audit_fake(tmp_path, mutate=mutate), "PDF_SIZE_MATCH_FRAME", 2)
    assert "không đọc được tệp PDF" in m


def test_empty_profile_strings_ignored(tmp_path):
    def mutate(profile):
        profile.retired_terms = ["", "GIA CU"]
        profile.absent_document_patterns = [""]

    assert audit_fake(tmp_path, mutate=mutate).findings == []


# ---- I3: rules check what the clause text says --------------------------------

def test_text_check_range_comes_from_profile(tmp_path):
    def narrow(profile):
        profile.text_heights.check_max = 2.9  # the 3.0 mm odd note is now outside the checked range

    assert audit_fake(tmp_path / "a", odd_text_height=2, mutate=narrow).findings == []

    def only_35(profile):
        profile.text_heights.allowed = [3.5, 5.0]  # 2.5 mm notes are inside (2.0, 4.6] and not allowed

    res = audit_fake(tmp_path / "b", mutate=only_35)
    assert {f.clause_id for f in res.findings} == {"NOI_BO_WX:TEXT_HEIGHT_STANDARD"}

    def raise_min(profile):
        profile.text_heights.allowed = [3.5, 5.0]
        profile.text_heights.check_min = 2.5  # lower bound is exclusive: 2.5 mm is no longer checked

    assert audit_fake(tmp_path / "c", mutate=raise_min).findings == []


def test_text_heights_defaults_and_order_validated():
    from pydantic import ValidationError

    from hstk.profile import TextHeights

    th = TextHeights()
    assert (th.check_min, th.check_max) == (2.0, 4.6)
    with pytest.raises(ValidationError):
        TextHeights(check_min=3.0, check_max=3.0)


def _line_fact_values(profile, name="01_cum_1.dxf"):
    from hstk.extract.dxf_sheet import extract_sheet

    facts = extract_sheet(profile, _dxf(profile, name), 1)
    return sorted((f for f in facts if f.kind == "line_style"), key=lambda f: f.fact_id)


def test_line_style_every_group_is_a_fact_and_checked(tmp_path):
    def mutate(profile):
        path = _dxf(profile, "01_cum_1.dxf")
        doc = ezdxf.readfile(str(path))
        doc.modelspace().add_line((0, 0), (10, 0), dxfattribs={"layer": "HIDDEN", "linetype": "DASHED",
                                                              "ltscale": 20.0})  # dash 6 mm
        doc.modelspace().add_line((0, 5), (10, 5), dxfattribs={"layer": "OTHER"})
        doc.saveas(str(path))
        facts = _line_fact_values(profile)
        assert [f.fact_id.rsplit(":", 1)[1] for f in facts] == ["HIDDEN#0", "HIDDEN#1"]  # OTHER not listed
        assert [f.value["dash_mm"] for f in facts] == [3.0, 6.0] and [f.value["count"] for f in facts] == [1, 1]

    res = audit_fake(tmp_path, mutate=mutate)
    msgs = _msgs(res, "LINE_STYLE_STANDARD", 1)
    assert len(msgs) == 1 and "6" in msgs[0]
    assert not _msgs(res, "LINE_STYLE_STANDARD", 2)


def test_line_style_dash_uses_header_ltscale(tmp_path):
    def mutate(profile):
        path = _dxf(profile, "01_cum_1.dxf")
        doc = ezdxf.readfile(str(path))
        doc.header["$LTSCALE"] = 2.0
        doc.saveas(str(path))

    msgs = _msgs(audit_fake(tmp_path, mutate=mutate), "LINE_STYLE_STANDARD", 1)
    assert len(msgs) == 1 and "6" in msgs[0]


def test_dossier_without_cross_references_is_valid_not_missing_evidence(tmp_path):
    def strip_notes(profile):
        for path in sorted((Path(profile.root) / "ban_ve" / "dxf").glob("*.dxf")):
            doc = ezdxf.readfile(str(path))
            for e in list(doc.modelspace().query("MTEXT")):
                if e.plain_text().startswith("Ghi chú"):
                    doc.modelspace().delete_entity(e)
            doc.saveas(str(path))
        rebuild_combined(profile)

    res = audit_fake(tmp_path, mutate=strip_notes)
    assert res.findings == []
    assert res.clauses_run == 16


def test_fileset_gap_finding_has_locator(tmp_path):
    res = audit_fake(tmp_path, mutate=_delete_sheet2)
    f = next(f for f in res.findings if "không liền từ 1" in f.message)
    assert sorted(loc.sheet for loc in f.locators) == [1, 3]  # the neighbouring sheet files


def _nfd(s):
    import unicodedata

    return unicodedata.normalize("NFD", s)


def test_retired_term_matches_across_unicode_forms(tmp_path):
    import unicodedata

    nfc = unicodedata.normalize("NFC", "cụm cũ")
    assert nfc != _nfd(nfc)

    def term_decomposed(profile):  # text composed (NFC), profile term decomposed (NFD)
        profile.retired_terms = [_nfd(nfc)]
        _add_note(profile, f"Ghi chú: {nfc}")

    res = audit_fake(tmp_path / "a", mutate=term_decomposed)
    assert any("RETIRED_TERM_ABSENT" in f.clause_id and f.locators[0].sheet == 1 for f in res.findings)

    def text_decomposed(profile):  # text decomposed in the DXF, profile term composed
        profile.retired_terms = [nfc]
        _add_note(profile, f"Ghi chú: {_nfd(nfc)}")

    res = audit_fake(tmp_path / "b", mutate=text_decomposed)
    assert any("RETIRED_TERM_ABSENT" in f.clause_id and f.locators[0].sheet == 1 for f in res.findings)
