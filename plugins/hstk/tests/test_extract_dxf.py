from pathlib import Path

import ezdxf
import pytest
from fake_dossier import make_fake_dossier

from hstk.extract import extract_all
from hstk.extract.dxf_sheet import extract_sheet
from hstk.extract.inventory import extract_inventory


def _sheet(profile, n):
    root = Path(profile.root)
    path = next(q for q in sorted(root.glob(profile.sheet_dxf_glob)) if q.name.startswith(f"{n:02d}_"))
    return extract_sheet(profile, path, n)


def _custom(tmp_path, block, w, h, **profile_kw):
    """One-sheet dossier whose frame block has the given name and size (units)."""
    p = make_fake_dossier(tmp_path / "base").model_copy(update={"root": str(tmp_path), **profile_kw})
    doc = ezdxf.new("R2010")
    doc.blocks.new(block).add_lwpolyline([(0, 0), (w, 0), (w, h), (0, h)], close=True)
    doc.modelspace().add_blockref(block, (0, 0))
    (tmp_path / "ban_ve" / "dxf").mkdir(parents=True)
    path = tmp_path / "ban_ve" / "dxf" / "01_x.dxf"
    doc.saveas(path)
    return p, path


def _of(facts, kind):
    return [f for f in facts if f.kind == kind]


def test_frame_fact(tmp_path):
    facts = _sheet(make_fake_dossier(tmp_path), 1)
    v = _of(facts, "frame")[0].value
    assert v["paper"] == "A3"
    assert v["landscape"] is True
    assert v["units_per_mm"] == pytest.approx(20.0)


def test_title_block_fact(tmp_path):
    v = _of(_sheet(make_fake_dossier(tmp_path), 2), "title_block")[0].value
    assert v["code"] == "99.XX-00.00.02"
    assert v["name"] == "CUM GIA 2"
    assert v["sheet_no"] == 2
    assert v["sheet_total"] == 3
    assert v["name_height_mm"] == pytest.approx(3.5)


def test_refs_extracted(tmp_path):
    facts = _sheet(make_fake_dossier(tmp_path), 1)
    sref = _of(facts, "sheet_ref")
    cref = _of(facts, "code_ref")
    assert [f.value["sheet"] for f in sref] == [3]
    assert [f.value["code"] for f in cref] == ["99.XX-00.00.02"]
    assert sref[0].locator.handle and cref[0].locator.handle
    note = [f for f in _of(facts, "text") if not f.value["in_title_block"]]
    assert [f.value["height_mm"] for f in note] == [pytest.approx(2.5)]
    ls = _of(facts, "line_style")[0].value
    assert ls["layer"] == "HIDDEN" and ls["dash_mm"] == pytest.approx(3.0)


def test_missing_frame_does_not_raise(tmp_path):
    p = make_fake_dossier(tmp_path, no_frame=2)
    facts = _sheet(p, 2)
    assert len(facts) == 1
    assert facts[0].kind == "frame" and facts[0].quality == "MISSING_FRAME"
    for n in (1, 3):
        assert _of(_sheet(p, n), "title_block")


def test_inventory_missing_pdf(tmp_path):
    p = make_fake_dossier(tmp_path, missing_pdf=3)
    by = {f.value["sheet"]: f.value for f in extract_inventory(p) if f.kind == "sheet_file"}
    assert sorted(by) == [1, 2, 3]
    assert by[3]["pdf"] is None and by[3]["dxf"].endswith(".dxf")
    assert by[1]["pdf"].endswith(".pdf")


def test_fact_ids_unique_and_stable(tmp_path):
    p = make_fake_dossier(tmp_path)
    (tmp_path / "_oda_in").mkdir()
    a = extract_all(p)
    b = extract_all(p)
    ids = [f.fact_id for f in a]
    assert ids == [f.fact_id for f in b] == sorted(ids)
    assert len(set(ids)) == len(ids)
    assert any(f.kind == "temp_dir" for f in a)


def test_unreadable_dxf(tmp_path):
    p = make_fake_dossier(tmp_path)
    bad = sorted(tmp_path.glob(p.sheet_dxf_glob))[0]
    bad.write_text("not a dxf", encoding="utf-8")
    facts = [f for f in extract_all(p) if f.locator.sheet == 1 and f.kind == "frame"]
    assert [f.quality for f in facts] == ["UNREADABLE"]


def test_a4_portrait_frame(tmp_path):
    v = _of(_sheet(make_fake_dossier(tmp_path), 2), "frame")[0].value
    assert v["paper"] == "A4" and v["landscape"] is False
    assert v["units_per_mm"] == pytest.approx(20.0)


def test_tokenless_block_without_units_is_ambiguous(tmp_path):
    p, path = _custom(tmp_path, "KhungIn", 8400, 5940, units_per_mm=None)
    facts = extract_sheet(p, path, 1)
    assert [(f.kind, f.quality) for f in facts] == [("frame", "AMBIGUOUS_PAPER")]
    assert facts[0].value == {"block": "KhungIn", "width": 8400.0, "height": 5940.0}


def test_tokenless_block_with_units_resolves(tmp_path):
    p, path = _custom(tmp_path, "KhungIn", 8400, 5940, units_per_mm=20.0)
    f = extract_sheet(p, path, 1)[0]
    assert f.quality == "CLEAN" and f.value["paper"] == "A3" and f.value["units_per_mm"] == 20.0


def test_token_conflicting_with_geometry_is_ambiguous(tmp_path):
    p, path = _custom(tmp_path, "KhungIn A4", 8400, 5940, units_per_mm=20.0)
    facts = extract_sheet(p, path, 1)
    assert [(f.kind, f.quality) for f in facts] == [("frame", "AMBIGUOUS_PAPER")]


def test_token_without_units_derives_scale(tmp_path):
    p, path = _custom(tmp_path, "KhungIn A3", 4200, 2970, units_per_mm=None)
    f = extract_sheet(p, path, 1)[0]
    assert f.quality == "CLEAN" and f.value["paper"] == "A3" and f.value["units_per_mm"] == pytest.approx(10.0)


def test_odd_ratio_frame_is_unrecognized(tmp_path):
    p, path = _custom(tmp_path, "KhungIn A3", 8400, 4000, units_per_mm=None)
    facts = extract_sheet(p, path, 1)
    assert [(f.kind, f.quality) for f in facts] == [("frame", "UNRECOGNIZED_FRAME")]


def test_duplicate_sheet_numbers_surface(tmp_path):
    p = make_fake_dossier(tmp_path)
    import shutil

    shutil.copy(tmp_path / "ban_ve/dxf/02_cum_2.dxf", tmp_path / "ban_ve/dxf/02_copy.dxf")
    dups = [f for f in extract_inventory(p) if f.kind == "duplicate_sheet"]
    assert len(dups) == 1
    assert dups[0].value == {"sheet": 2, "files": ["ban_ve/dxf/02_copy.dxf", "ban_ve/dxf/02_cum_2.dxf"]}
    inv = {f.value["sheet"]: f.value for f in extract_inventory(p) if f.kind == "sheet_file"}
    assert inv[2]["dxf"] == "ban_ve/dxf/02_copy.dxf"
    sheets = {f.locator.sheet for f in extract_all(p) if f.kind == "frame" and not f.value.get("reference")}
    assert sheets == {1, 2, 3}


def test_extract_all_isolates_unexpected_errors(tmp_path, monkeypatch):
    import hstk.extract as ex

    profile = make_fake_dossier(tmp_path)
    real = ex.extract_sheet

    def flaky(profile, path, sheet):
        if sheet == 2:
            raise RuntimeError("entity odd")
        return real(profile, path, sheet)

    monkeypatch.setattr(ex, "extract_sheet", flaky)
    facts = ex.extract_all(profile)
    bad = [f for f in facts if f.kind == "frame" and f.locator.sheet == 2]
    assert len(bad) == 1 and bad[0].quality == "UNREADABLE"
    assert bad[0].value["error"] == "RuntimeError: entity odd"
    assert any(f.kind == "frame" and f.locator.sheet == 1 and f.quality == "CLEAN" for f in facts)


@pytest.mark.parametrize("target,kind,key", [
    ("extract_tree", "tree_error", "reason"),
    ("extract_pdf_pages", "pdf_page", "error"),
    ("extract_combined", "combined_total", "error"),
])
def test_extract_all_isolates_other_extractors(tmp_path, monkeypatch, target, kind, key):
    import hstk.extract as ex

    profile = make_fake_dossier(tmp_path)

    def boom(profile):
        raise ValueError("odd")

    monkeypatch.setattr(ex, target, boom)
    facts = ex.extract_all(profile)
    bad = [f for f in facts if f.kind == kind and f.quality == "UNREADABLE"]
    assert len(bad) == 1 and "ValueError: odd" in bad[0].value[key]
    assert any(f.kind == "title_block" for f in facts)  # other extractors still ran


# --- frame block names (Đợt 3): several prefixes, case ignored, xref «$n$» ignored, paper right after prefix

import pytest as _pytest

from hstk.extract.dxf_sheet import frame_match


class _P:
    paper_sizes = {"A3": (420, 297), "A4": (210, 297)}

    def __init__(self, prefix):
        self.frame_block_prefix = prefix


@_pytest.mark.parametrize("prefix,name,expected", [
    ("Khung in", "Khung in A3", (True, "A3")),
    ("Khung in", "khung in A4", (True, "A4")),
    ("Khung in", "$12$Khung in A3", (True, "A3")),
    (["Khung in", "Khung"], "KhungA3", (True, "A3")),
    (["Khung in", "Khung"], "khung ten", (True, None)),
    (["Khung in", "khung"], "$11$khungA4", (True, "A4")),
    (["Khung in", "Khung A"], "$2$Khung A3", (True, "A3")),
    ("Khung in", "Khung in ngang A3", (True, "A3")),
    ("Khung in", "Khung in ngang", (True, None)),
    ("Khung in", "khung ten", (False, None)),
    (["Khung in"], "S01_Khung in A4", (False, None)),
])
def test_frame_match(prefix, name, expected):
    assert frame_match(_P(prefix), name) == expected


def test_frame_found_for_lowercase_and_bound_names(tmp_path):
    import ezdxf

    from hstk.extract.dxf_sheet import find_frame

    for i, name in enumerate(["khung in A3", "$4$Khung in A3"]):
        doc = ezdxf.new()
        doc.blocks.new("khung ten").add_lwpolyline([(0, 0), (100, 0), (100, 50)])
        doc.modelspace().add_blockref("khung ten", (0, 0))  # first in drawing order, matches «Khung», no paper
        blk = doc.blocks.new(name)
        blk.add_lwpolyline([(0, 0), (8400, 0), (8400, 5940), (0, 5940)], close=True)
        doc.modelspace().add_blockref(name, (0, 0))
        prof = _P(["Khung in", "Khung"])
        prof.units_per_mm = None
        (box_min, box_max, paper, upm), problem = find_frame(prof, doc.modelspace())
        assert problem is None and paper == "A3" and upm == _pytest.approx(20.0)


def test_profile_accepts_a_list_of_frame_prefixes(tmp_path):
    from fake_dossier import make_fake_dossier

    from hstk.profile import DossierProfile

    p = make_fake_dossier(tmp_path)
    data = p.model_dump(mode="json")
    data["frame_block_prefix"] = ["KhungIn", "Khung in"]
    assert DossierProfile.model_validate(data).frame_block_prefix == ["KhungIn", "Khung in"]
    data["frame_block_prefix"] = ["KhungIn", " "]
    with _pytest.raises(ValueError, match="frame_block_prefix"):
        DossierProfile.model_validate(data)


def test_declared_title_block_is_never_the_frame():
    import ezdxf

    from hstk.extract.dxf_sheet import find_frame

    doc = ezdxf.new()
    doc.blocks.new("khung ten").add_lwpolyline([(0, 0), (100, 0), (100, 50)])
    doc.modelspace().add_blockref("khung ten", (0, 0))
    prof = _P(["Khung in", "Khung"])
    prof.units_per_mm = None
    assert find_frame(prof, doc.modelspace())[1][0] == "AMBIGUOUS_PAPER"
    prof.title_block_prefix = ["khung ten"]
    assert find_frame(prof, doc.modelspace()) == (None, None)  # thiếu khung in
