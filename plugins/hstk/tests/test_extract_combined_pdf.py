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
    counts = {f.locator.sheet: f.value["with_extent"] for f in _of(facts, "entity_count")
              if not f.value.get("reference")}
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
    (Path(p.root) / "ban_ve" / "bo_gop.dwg").write_bytes(b"dummy")
    p = p.model_copy(update={"combined": p.combined.model_copy(update={"dwg": "ban_ve/bo_gop.dwg"})})
    monkeypatch.setenv("HSTK_ODA", str(tmp_path / "nope.exe"))
    monkeypatch.setattr(combined_mod, "DEFAULT_ODA", str(tmp_path / "nope2.exe"))
    rt = _of(extract_combined(p), "dwg_roundtrip")
    assert len(rt) == 1
    assert rt[0].value["available"] is False
    assert rt[0].value["by_type_equal"] is None


def test_no_dwg_no_roundtrip_fact(tmp_path):
    assert _of(extract_combined(make_fake_dossier(tmp_path)), "dwg_roundtrip") == []


# ---- fix round 1 ----
import sys

import ezdxf
import pymupdf as fitz


def _listing(root):
    root = Path(root)
    return sorted(p.relative_to(root).as_posix() for p in root.rglob("*") if "_hstk" not in p.relative_to(root).parts)


def _with_dwg(tmp_path, **kw):
    p = make_fake_dossier(tmp_path / "d", **kw)
    root = Path(p.root)
    (root / "ban_ve" / "bo_gop.dwg").write_bytes(b"dummy")
    return p.model_copy(update={"combined": p.combined.model_copy(update={"dwg": "ban_ve/bo_gop.dwg"})})


def _stub(tmp_path, monkeypatch, body: str) -> None:
    """Install a fake ODA converter; body runs with in_dir, out_dir (Path) defined."""
    script = tmp_path / "stub.py"
    script.write_text(
        "import sys, shutil\nfrom pathlib import Path\n"
        "in_dir, out_dir = Path(sys.argv[1]), Path(sys.argv[2])\n"
        "assert sys.argv[3:7] == ['ACAD2018', 'DXF', '0', '1'], sys.argv\n"
        "assert any(in_dir.glob('*.dwg')), 'dwg not copied to in_dir'\n" + body,
        encoding="utf-8")
    shim = tmp_path / "oda.cmd"
    shim.write_text(f'@echo off\r\n"{sys.executable}" "{script}" %*\r\n', encoding="utf-8")
    monkeypatch.setenv("HSTK_ODA", str(shim))
    monkeypatch.setattr(combined_mod, "DEFAULT_ODA", str(tmp_path / "nope.exe"))


def _roundtrip(p):
    return _of(extract_combined(p), "dwg_roundtrip")[0].value


def test_dwg_roundtrip_equal(tmp_path, monkeypatch):
    p = _with_dwg(tmp_path)
    src = Path(p.root) / p.combined.dxf
    _stub(tmp_path, monkeypatch, f"shutil.copy(r'{src}', out_dir / 'x.dxf')\n")
    before = _listing(p.root)
    assert _roundtrip(p) == {"available": True, "by_type_equal": True}
    assert _listing(p.root) == before


def test_dwg_roundtrip_different(tmp_path, monkeypatch):
    p = _with_dwg(tmp_path)
    src = Path(p.root) / p.combined.dxf
    _stub(tmp_path, monkeypatch,
          f"import ezdxf\nd = ezdxf.readfile(r'{src}')\nd.modelspace().add_line((0, 0), (5, 5))\n"
          "d.saveas(out_dir / 'x.dxf')\n")
    before = _listing(p.root)
    assert _roundtrip(p) == {"available": True, "by_type_equal": False}
    assert _listing(p.root) == before


def test_dwg_roundtrip_converter_fails(tmp_path, monkeypatch):
    p = _with_dwg(tmp_path)
    _stub(tmp_path, monkeypatch, "sys.stderr.write('boom text')\nsys.exit(3)\n")
    before = _listing(p.root)
    v = _roundtrip(p)
    assert v["available"] is True and v["by_type_equal"] is None
    assert "3" in v["error"] and "boom text" in v["error"]
    assert _listing(p.root) == before


def test_dwg_roundtrip_no_output(tmp_path, monkeypatch):
    p = _with_dwg(tmp_path)
    _stub(tmp_path, monkeypatch, "pass\n")
    before = _listing(p.root)
    v = _roundtrip(p)
    assert v["available"] is True and v["by_type_equal"] is None
    assert v["error"] == "bộ chuyển không tạo ra tệp DXF"
    assert _listing(p.root) == before


def test_hstk_oda_may_be_directory(tmp_path, monkeypatch):
    p = _with_dwg(tmp_path)
    src = Path(p.root) / p.combined.dxf
    _stub(tmp_path, monkeypatch, f"shutil.copy(r'{src}', out_dir / 'x.dxf')\n")
    shim = Path(__import__("os").environ["HSTK_ODA"])
    d = tmp_path / "odadir"
    d.mkdir()
    (d / "ODAFileConverter.exe").write_bytes(b"")  # not runnable: dir form must be resolved, then fail as error
    monkeypatch.setenv("HSTK_ODA", str(d))
    monkeypatch.setattr(combined_mod, "DEFAULT_ODA", str(tmp_path / "nope.exe"))
    v = _roundtrip(p)
    assert v["available"] is True  # directory form was resolved to the exe
    assert shim.exists()


def test_combined_dxf_missing_or_corrupt(tmp_path):
    p = make_fake_dossier(tmp_path / "a")
    (Path(p.root) / p.combined.dxf).write_text("garbage", encoding="utf-8")
    facts = extract_combined(p)
    assert len(facts) == 1 and facts[0].kind == "combined_total"
    assert facts[0].quality == "UNREADABLE" and facts[0].value["error"]
    q = make_fake_dossier(tmp_path / "b")
    (Path(q.root) / q.combined.dxf).unlink()
    facts = extract_combined(q)
    assert len(facts) == 1 and facts[0].quality == "UNREADABLE"


def test_corrupt_pdfs_are_unreadable_facts(tmp_path):
    p = make_fake_dossier(tmp_path / "a")
    pdfs = sorted(Path(p.root).glob(p.sheet_pdf_glob))
    pdfs[0].write_bytes(b"not a pdf")
    facts = extract_pdf_pages(p)
    bad = [f for f in _of(facts, "pdf_page") if f.quality == "UNREADABLE"]
    assert len(bad) == 1 and bad[0].value["sheet"] == 1 and bad[0].value["error"]
    q = make_fake_dossier(tmp_path / "b")
    (Path(q.root) / q.combined.pdf).write_bytes(b"not a pdf")
    f = _of(extract_pdf_pages(q), "combined_pdf")[0]
    assert f.quality == "UNREADABLE"
    assert f.value["pages"] == 0 and f.value["mismatch_pages"] == [] and f.value["error"]


def _a4_pdf(path, rect=None):
    doc = fitz.open()
    page = doc.new_page(width=595, height=842)
    if rect:
        page.draw_rect(fitz.Rect(*rect), fill=(0, 0, 0))
    doc.save(path)
    doc.close()


def test_pages_equal_same_size_different_content(tmp_path):
    _a4_pdf(tmp_path / "a.pdf", (100, 100, 400, 400))
    _a4_pdf(tmp_path / "b.pdf", (100, 100, 400, 400))
    _a4_pdf(tmp_path / "c.pdf")
    assert pages_equal(tmp_path / "a.pdf", 0, tmp_path / "b.pdf", 0)
    assert not pages_equal(tmp_path / "a.pdf", 0, tmp_path / "c.pdf", 0)


def test_combined_pdf_content_mismatch(tmp_path):
    p = make_fake_dossier(tmp_path)
    root = Path(p.root)
    pdfs = sorted(root.glob(p.sheet_pdf_glob))
    with fitz.open(root / p.combined.pdf) as comb, fitz.open() as one:
        one.insert_pdf(comb, from_page=1, to_page=1)
        one.save(tmp_path / "copy2.pdf")
    shutil_copy = __import__("shutil").copy
    shutil_copy(tmp_path / "copy2.pdf", pdfs[1])
    assert _of(extract_pdf_pages(p), "combined_pdf")[0].value["mismatch_pages"] == []
    with fitz.open(pdfs[1]) as d:
        d[0].draw_rect(fitz.Rect(50, 50, 150, 150), fill=(0, 0, 0))
        d.save(tmp_path / "drawn.pdf")
    shutil_copy(tmp_path / "drawn.pdf", pdfs[1])
    assert _of(extract_pdf_pages(p), "combined_pdf")[0].value["mismatch_pages"] == [2]


def test_error_findings_do_not_embed_location(tmp_path):
    """The same fault in two copies of a dossier gives identical finding ids (no absolute paths or temp names)."""
    from audit_helpers import audit_fake

    ids = []
    for name in ("copy_one", "copy_two_longer"):
        root = tmp_path / name
        root.mkdir()

        def mutate(profile):
            (Path(profile.root) / profile.combined.dxf).unlink()
            (Path(profile.root) / profile.combined.pdf).write_bytes(b"not a pdf")

        res = audit_fake(root, mutate=mutate)
        ids.append(sorted(f.finding_id for f in res.findings if "combined" in f.clause_id.lower()))
    assert ids[0] and ids[0] == ids[1]


def test_describe_strips_root_and_temp_names(tmp_path):
    from hstk.extract.errors import describe

    exc = OSError(f"No such file: '{tmp_path}" + r"\ban_ve\a.dxf' and C:\Temp\hstk_oda_x1y2\in\b.dwg")
    text = describe(exc, tmp_path)
    assert str(tmp_path) not in text and "hstk_oda_" not in text and "Temp" not in text
    assert text.startswith("OSError: ") and "a.dxf" in text and "b.dwg" in text


def test_combined_pdf_compared_by_sheet_number(tmp_path):
    """A sheet without a PDF makes its own combined page a mismatch and does not shift later pages."""
    profile = make_fake_dossier(tmp_path, n_sheets=4)
    (tmp_path / "ban_ve" / "pdf" / "02_cum_2.pdf").unlink()
    cp = next(f for f in extract_pdf_pages(profile) if f.kind == "combined_pdf")
    assert cp.value["pages"] == 4 and cp.value["mismatch_pages"] == [2]
