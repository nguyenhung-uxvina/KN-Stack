from pathlib import Path

import pytest
from fake_dossier import make_fake_dossier

from hstk.extract import extract_all
from hstk.extract import combined as combined_mod
from hstk.extract.combined import extract_combined
from hstk.extract.pdf import extract_pdf_pages, pages_equal


def _of(facts, kind):
    return [f for f in facts if f.kind == kind]


def test_pdf_page_sizes(tmp_path):
    facts = _of(extract_pdf_pages(make_fake_dossier(tmp_path)), "pdf_page")
    by_sheet = {f.value["sheet"]: (f.value["width_mm"], f.value["height_mm"]) for f in facts}
    assert by_sheet[1] == (420, 297)
    assert by_sheet[2] == (210, 297)


def test_combined_pdf_ok(tmp_path):
    v = _of(extract_pdf_pages(make_fake_dossier(tmp_path)), "combined_pdf")[0].value
    assert v["pages"] == 3
    assert v["mismatch_pages"] == []


def test_combined_pdf_short(tmp_path):
    v = _of(extract_pdf_pages(make_fake_dossier(tmp_path, combined_pdf_short=True)), "combined_pdf")[0].value
    assert v["pages"] == 2


def test_combined_pdf_mismatch_and_missing(tmp_path):
    import shutil
    p = make_fake_dossier(tmp_path / "a")
    pdfs = sorted(Path(p.root).glob(p.sheet_pdf_glob))
    shutil.copy(pdfs[0], pdfs[1])  # per-sheet PDF 2 now differs from combined page 2
    assert _of(extract_pdf_pages(p), "combined_pdf")[0].value["mismatch_pages"] == [2]
    q = make_fake_dossier(tmp_path / "b")
    (Path(q.root) / q.combined.pdf).unlink()
    v = _of(extract_pdf_pages(q), "combined_pdf")[0].value
    assert v == {"pages": 0, "mismatch_pages": [], "missing": True}


def test_pages_equal(tmp_path):
    p = make_fake_dossier(tmp_path)
    comb = Path(p.root) / p.combined.pdf
    assert pages_equal(comb, 0, comb, 0)
    assert not pages_equal(comb, 0, comb, 1)  # A3 vs A4: different dimensions


def test_combined_cells_match_sheets(tmp_path):
    facts = extract_all(make_fake_dossier(tmp_path))
    counts = {f.locator.sheet: f.value["with_extent"] for f in _of(facts, "entity_count")}
    cells = {f.value["sheet"]: f.value["total"] for f in _of(facts, "combined_cell")}
    assert cells == counts
    tot = _of(facts, "combined_total")[0].value
    assert tot["unassigned"] == 0 and tot["no_extent"] == 0


def test_combined_extra_entity(tmp_path):
    clean = _of(extract_combined(make_fake_dossier(tmp_path / "a")), "combined_cell")
    extra = _of(extract_combined(make_fake_dossier(tmp_path / "b", combined_extra_entity=True)), "combined_cell")
    assert sum(f.value["total"] for f in extra) == sum(f.value["total"] for f in clean) + 1


def test_no_combined_gives_nothing(tmp_path):
    p = make_fake_dossier(tmp_path).model_copy(update={"combined": None})
    assert extract_combined(p) == []
    assert _of(extract_pdf_pages(p), "combined_pdf") == []


def test_dwg_absent_is_not_error(tmp_path, monkeypatch):
    p = make_fake_dossier(tmp_path)
    (tmp_path / "ban_ve" / "bo_gop.dwg").write_bytes(b"dummy")
    p = p.model_copy(update={"combined": p.combined.model_copy(update={"dwg": "ban_ve/bo_gop.dwg"})})
    monkeypatch.setenv("HSTK_ODA", str(tmp_path / "nope.exe"))
    monkeypatch.setattr(combined_mod, "DEFAULT_ODA", str(tmp_path / "nope2.exe"))
    rt = _of(extract_combined(p), "dwg_roundtrip")
    assert len(rt) == 1
    assert rt[0].value["available"] is False
    assert rt[0].value["by_type_equal"] is None


def test_no_dwg_no_roundtrip_fact(tmp_path):
    assert _of(extract_combined(make_fake_dossier(tmp_path)), "dwg_roundtrip") == []
