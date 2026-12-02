import pytest
from fake_dossier import make_fake_dossier

from hstk.extract import extract_all
from hstk.extract.dxf_sheet import extract_sheet
from hstk.extract.inventory import extract_inventory


def _sheet(profile, n):
    from pathlib import Path

    root = Path(profile.root)
    path = sorted(root.glob(profile.sheet_dxf_glob))[n - 1]
    return extract_sheet(profile, path, n)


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
    assert all(not f.value["in_title_block"] or f.value["height_mm"] > 0 for f in _of(facts, "text"))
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
