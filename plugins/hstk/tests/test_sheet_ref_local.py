"""«tờ n/m» references: n within m, and m equal to the sheet count the tree gives that drawing."""
from pathlib import Path

import ezdxf
import pytest

from audit_helpers import audit_fake
from fake_dossier import make_fake_dossier, rebuild_combined
from hstk.extract import extract_all
from hstk.profile import DossierProfile


def _add_note(profile, text):
    path = Path(profile.root) / "ban_ve" / "dxf" / "01_cum_1.dxf"
    doc = ezdxf.readfile(str(path))
    doc.modelspace().add_mtext(text, dxfattribs={"char_height": 50, "insert": (400, 3600)})
    doc.saveas(str(path))
    rebuild_combined(profile)


def _msgs(res):
    return [f.message for f in res.findings if f.clause_id == "NOI_BO_WX:SHEET_REF_IN_RANGE"]


def _audit(tmp_path, text):
    res = audit_fake(tmp_path, mutate=lambda p: _add_note(p, text))
    assert {f.clause_id for f in res.findings} <= {"NOI_BO_WX:SHEET_REF_IN_RANGE"}
    return _msgs(res)


def test_sheet_ref_n_of_m(tmp_path):
    msgs = _audit(tmp_path / "a", "99.XX-00.00.01 (tờ 3/2)")
    assert len(msgs) == 1 and "tờ 3 vượt số tờ 2" in msgs[0]
    assert _audit(tmp_path / "b", "99.XX-00.00.01 (tờ 2/3)") == []
    msgs = _audit(tmp_path / "c", "99.XX-00.00.01 (tờ 2/5)")
    assert len(msgs) == 1 and "ghi 5 tờ" in msgs[0] and "cây ghi 3 tờ" in msgs[0]


def test_sheet_ref_zero_of_m(tmp_path):
    msgs = _audit(tmp_path, "99.XX-00.00.01 (tờ 0/3)")
    assert len(msgs) == 1 and "tờ 0 vượt số tờ 3" in msgs[0]


def test_sheet_ref_bare_keeps_global_check(tmp_path):
    msgs = _audit(tmp_path, "xem tờ 9")
    assert len(msgs) == 1 and "«tờ 9» ngoài phạm vi 1–3" in msgs[0]
    assert _audit(tmp_path / "ok", "xem tờ 2") == []


def test_sheet_ref_of_without_code_checks_only_n_against_m(tmp_path):
    # an upper-case sheet title with no code: only n <= m is checked
    assert _audit(tmp_path / "a", "CUM GIA (TỜ 1/3)") == []
    msgs = _audit(tmp_path / "b", "CUM GIA (TỜ 4/3)")
    assert len(msgs) == 1 and "tờ 4 vượt số tờ 3" in msgs[0]


def test_sheet_ref_code_with_document_type_suffix(tmp_path):
    msgs = _audit(tmp_path / "a", "99.XX-00.00.02 BL (tờ 2/5)")
    assert len(msgs) == 1 and "cây ghi 3 tờ" in msgs[0]
    assert _audit(tmp_path / "b", "99.XX-00.00.02 BL (tờ 2/3)") == []


def test_sheet_ref_unknown_code_is_left_to_code_ref_rule(tmp_path):
    res = audit_fake(tmp_path, mutate=lambda p: _add_note(p, "99.XX-00.00.07 (tờ 2/5)"))
    assert _msgs(res) == []  # CODE_REF_IN_TREE reports the unknown code
    assert [f.clause_id for f in res.findings] == ["NOI_BO_WX:CODE_REF_IN_TREE"]


def test_sheet_ref_single_sheet_drawing_is_not_compared(tmp_path):
    # the BOM sheet's tree entry has total 1: a reference «tờ 2/5» to it has no multi-sheet drawing to compare with
    assert _audit(tmp_path, "99.XX-00.00.00 (tờ 2/5)") == []


def _refs(tmp_path, text):
    profile = make_fake_dossier(tmp_path)
    _add_note(profile, text)
    # the fake sheet 1 already carries a bare «xem tờ 3»; keep only the references with «/m»
    return [f.value for f in extract_all(profile)
            if f.kind == "sheet_ref" and f.locator.sheet == 1 and f.value["of"] is not None]


def test_fact_value_has_sheet_of_and_code(tmp_path):
    assert _refs(tmp_path, "99.XX-00.00.01 BL (tờ 3/4)") == [{"sheet": 3, "of": 4, "code": "99.XX-00.00.01"}]


def _gap_text(gap: int, code: str = "99.XX-00.00.01") -> str:
    """code, then exactly `gap` characters, then the reference: the gap is the distance code end -> «tờ» start."""
    ref = "tờ 3/4"
    return code + "x" * (gap - 1) + " " + ref if gap else code + ref


def test_fact_code_window_is_exactly_40_characters(tmp_path):
    text = _gap_text(40)
    assert text.index("tờ") - len("99.XX-00.00.01") == 40
    assert _refs(tmp_path / "a", text)[0]["code"] == "99.XX-00.00.01"
    text = _gap_text(41)
    assert text.index("tờ") - len("99.XX-00.00.01") == 41
    assert _refs(tmp_path / "b", text)[0]["code"] is None


def test_fact_code_is_none_when_after_or_absent(tmp_path):
    assert _refs(tmp_path / "c", "(tờ 3/4) 99.XX-00.00.01")[0]["code"] is None
    assert _refs(tmp_path / "d", "TỜ 1/3")[0] == {"sheet": 1, "of": 3, "code": None}


def test_fact_code_is_the_nearest_one(tmp_path):
    v = _refs(tmp_path, "99.XX-00.00.01, 99.XX-00.00.02 (tờ 1/3)")[0]
    assert v["code"] == "99.XX-00.00.02"


def test_default_regex_has_optional_second_group():
    p = DossierProfile.model_fields["sheet_ref_regex"].default
    import re

    assert re.search(p, "tờ 3", re.I).groups() == ("3", None)
    assert re.search(p, "Tờ 3 / 4", re.I).groups() == ("3", "4")


def test_sheet_ref_regex_allows_at_most_two_groups():
    with pytest.raises(ValueError, match="hai nhóm"):
        DossierProfile.model_validate({**make_profile_dict(), "sheet_ref_regex": r"(t)(\d)(\d)"})


def make_profile_dict():
    return dict(product_name="x", mark="T", regulation="TT05_2026", classified_ok=True, hstk_version="0.1.0",
                active_packs=[], root=".", sheet_dxf_glob="a", sheet_pdf_glob="b", frame_block_prefix="K",
                title_block_region={"y_max": 0.2, "x_min_landscape": 0.5}, code_regex="x")


def _rule_violations(refs, tree_sheets):
    """Run SHEET_REF_IN_RANGE on hand-made facts: refs = [(code, n, m)], tree_sheets = [(code, total)]."""
    from hstk.contracts import Fact, Locator
    from hstk.engine import RuleContext
    from hstk.rules.sheets import sheet_ref_in_range

    facts = [Fact(fact_id=f"sheet_file:{i}", kind="sheet_file", locator=Locator(document="d", sheet=i),
                  value={"dxf": True, "pdf": True}, extractor="t") for i in (1, 2, 3)]
    for k, (code, n, m) in enumerate(refs):
        facts.append(Fact(fact_id=f"sheet_ref:{k}", kind="sheet_ref", locator=Locator(document="d", sheet=1),
                          value={"sheet": n, "of": m, "code": code}, extractor="t"))
    for k, (code, total) in enumerate(tree_sheets):
        facts.append(Fact(fact_id=f"tree_sheet:{k}", kind="tree_sheet", locator=Locator(document="t", sheet=k + 1),
                          value={"sheet": k + 1, "code": code, "name": "n", "paper": "A4", "sheet_no": 1,
                                 "sheet_total": total, "doc_type": "BL"}, extractor="t"))
    return [v.message for v in sheet_ref_in_range(RuleContext(None, facts), None)]


def test_referenced_variant_suffix_is_ignored_for_the_lookup():
    tree = [("99.XX-00.00.02", 3)]
    assert _rule_violations([("99.XX-00.00.02-1", 2, 5)], tree) != []  # compared against the base drawing
    assert _rule_violations([("99.XX-00.00.02-1", 2, 3)], tree) == []


def test_code_is_compared_by_whole_groups():
    tree = [("99.XX-00.00.010", 3)]
    assert _rule_violations([("99.XX-00.00.01", 2, 5)], tree) == []   # .01 is not .010
    assert _rule_violations([("99.XX-00.00.010", 2, 5)], tree) != []
    assert _rule_violations([("99.XX-00.00.01", 2, 5)], [("99.XX-00.00.01 BL", 3)]) != []  # type suffix is a group
