import json
import shutil
from pathlib import Path

import ezdxf
import pytest

from audit_helpers import audit_fake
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
    assert res.clauses_run == 11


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
    assert len(res.findings) == 4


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
