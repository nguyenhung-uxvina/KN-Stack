import hashlib
import importlib.util
import json
import shutil
import sys
from pathlib import Path

import pytest
from audit_helpers import approved_pack_dir
from fake_dossier import make_fake_dossier

import hstk.rules  # noqa: F401 - registers the rules
from hstk.engine import run_audit
from hstk.extract import extract_all
from hstk.profile import load_profile
from hstk.rulepack import load_active, load_packs

_TOOL = Path(__file__).resolve().parents[1] / "tools" / "seed_defects.py"
_spec = importlib.util.spec_from_file_location("seed_defects", _TOOL)
sd = importlib.util.module_from_spec(_spec)
sys.modules["seed_defects"] = sd
_spec.loader.exec_module(sd)

CASES = {
    "wrong_pdf_size": {"type": "wrong_pdf_size", "sheet": 1},
    "retired_term": {"type": "retired_term", "sheet": 2, "term": "GIA CU"},
    "bad_sheet_ref": {"type": "bad_sheet_ref", "sheet": 2, "value": 9},
    "bom_cell": {"type": "bom_cell", "sheet": 3, "row": 0, "old": "02", "new": "05"},
    "combined_extra_entity": {"type": "combined_extra_entity", "sheet": 2},
    "combined_pdf_drop_page": {"type": "combined_pdf_drop_page", "page": 3},
    "odd_text_height": {"type": "odd_text_height", "sheet": 2, "handle": None, "height_mm": 3.0},
    "absent_doc_ref": {"type": "absent_doc_ref", "sheet": 2, "text": "xem đặc tả phần mềm"},
    "reference_unmarked": {"type": "reference_unmarked", "file": "tham_khao/01_tk.dxf"},
}


def _sha(root: Path) -> dict[str, str]:
    return {p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(root.rglob("*")) if p.is_file()}


def _fail_keys(root: Path, tmp_path: Path) -> set[tuple]:
    profile = load_profile(root)
    pack_dir = approved_pack_dir(tmp_path)
    packs = load_packs(pack_dir, load_active(pack_dir))
    res = run_audit(profile, extract_all(profile), packs)
    # a sheet number identifies its document; sheetless findings are keyed by their document
    return {(f.clause_id, f.locators[0].sheet, None if f.locators[0].sheet is not None else f.locators[0].document)
            for f in res.findings if f.result.value == "FAIL"}


def _expected_keys(items: list[dict]) -> set[tuple]:
    return {(e["clause_id"], e["sheet"], e["document"] if e["sheet"] is None else None) for it in items for e in it["expected"]}


def _first_text_handle(root: Path, sheet: int) -> str:
    from hstk.extract.inventory import discover_sheets

    prof = load_profile(root)
    rel = discover_sheets(prof)[sheet].dxf
    import ezdxf

    for e in ezdxf.readfile(str(root / rel)).modelspace().query("MTEXT"):
        if e.plain_text().startswith("Ghi chú"):
            return e.dxf.handle
    raise AssertionError("no note")


def test_clean_fake_has_no_fail(tmp_path):
    make_fake_dossier(tmp_path / "src")
    assert _fail_keys(tmp_path / "src", tmp_path) == set()


@pytest.mark.parametrize("kind", sorted(CASES))
def test_seed_each_type_detected(tmp_path, kind):
    src = tmp_path / "src"
    make_fake_dossier(src)
    spec = dict(CASES[kind])
    if kind == "odd_text_height":
        spec["handle"] = _first_text_handle(src, 2)
    before = _sha(src)
    items = sd.seed(src, tmp_path / "dst", [spec])
    assert _sha(src) == before
    assert len(items) == 1 and items[0]["defect"] == spec
    assert _fail_keys(tmp_path / "dst", tmp_path) == _expected_keys(items)
    assert all(e["clause_id"].startswith("NOI_BO_WX:") for e in items[0]["expected"])
    written = json.loads((tmp_path / "dst" / "_hstk" / "cay_loi_ky_vong.json").read_text(encoding="utf-8"))
    assert written == items
    assert load_profile(tmp_path / "dst").root == str((tmp_path / "dst").resolve())


def test_seed_multiple_items(tmp_path):
    src = tmp_path / "src"
    make_fake_dossier(src)
    spec = [CASES["retired_term"], CASES["bad_sheet_ref"] | {"sheet": 3}, CASES["combined_extra_entity"] | {"sheet": 1}]
    items = sd.seed(src, tmp_path / "dst", spec)
    assert _fail_keys(tmp_path / "dst", tmp_path) == _expected_keys(items)
    assert len(_expected_keys(items)) == 3


def test_seed_refuses_existing_dst(tmp_path):
    make_fake_dossier(tmp_path / "src")
    (tmp_path / "dst").mkdir()
    with pytest.raises(FileExistsError):
        sd.seed(tmp_path / "src", tmp_path / "dst", [])


@pytest.mark.parametrize("bad", [
    {"type": "retired_term", "sheet": 99, "term": "x"},
    {"type": "odd_text_height", "sheet": 1, "handle": "FFFF", "height_mm": 3.0},
    {"type": "bom_cell", "sheet": 3, "row": 0, "old": "zz", "new": "1"},
    {"type": "combined_pdf_drop_page", "page": 99},
    {"type": "no_such_type"},
])
def test_seed_bad_item_cleans_up(tmp_path, bad):
    make_fake_dossier(tmp_path / "src")
    with pytest.raises(ValueError, match="no_such_type" if bad["type"] == "no_such_type" else bad["type"]):
        sd.seed(tmp_path / "src", tmp_path / "dst", [CASES["retired_term"], bad])
    assert not (tmp_path / "dst").exists()


def test_cli_writes_expected_and_reports_errors(tmp_path, capsys):
    make_fake_dossier(tmp_path / "src")
    spec = tmp_path / "spec.json"
    spec.write_text(json.dumps([CASES["retired_term"]]), encoding="utf-8")
    assert sd.main([str(tmp_path / "src"), str(tmp_path / "dst"), str(spec)]) == 0
    assert "cay_loi_ky_vong.json" in capsys.readouterr().out
    assert sd.main([str(tmp_path / "src"), str(tmp_path / "dst"), str(spec)]) == 2  # dst exists
    assert capsys.readouterr().out.strip()


def test_expected_names_real_documents(tmp_path):
    make_fake_dossier(tmp_path / "src")
    items = sd.seed(tmp_path / "src", tmp_path / "dst", [CASES["combined_pdf_drop_page"], CASES["combined_extra_entity"]])
    assert [e["document"] for it in items for e in it["expected"]] == ["ban_ve/bo_gop.pdf", "ban_ve/bo_gop.dxf"]


def test_seed_copy_failure_leaves_no_dst(tmp_path, monkeypatch):
    make_fake_dossier(tmp_path / "src")

    def boom(src, dst, *a, **k):
        Path(dst).mkdir()
        (Path(dst) / "partial.txt").write_text("x")
        raise OSError("disk full")

    monkeypatch.setattr(sd.shutil, "copytree", boom)
    with pytest.raises(OSError):
        sd.seed(tmp_path / "src", tmp_path / "dst", [])
    assert not (tmp_path / "dst").exists()


def test_seed_reports_when_dst_cannot_be_removed(tmp_path, monkeypatch):
    make_fake_dossier(tmp_path / "src")
    monkeypatch.setattr(sd.shutil, "rmtree", lambda *a, **k: (_ for _ in ()).throw(OSError("locked")))
    with pytest.raises(ValueError, match="không xoá được"):
        sd.seed(tmp_path / "src", tmp_path / "dst", [{"type": "retired_term", "sheet": 99, "term": "x"}])


@pytest.mark.parametrize("make_file", [
    lambda src, dst: "../src/tham_khao/01_tk.dxf",
    lambda src, dst: str(src / "tham_khao" / "01_tk.dxf"),
])
def test_seed_refuses_paths_outside_dst(tmp_path, make_file):
    src = tmp_path / "src"
    make_fake_dossier(src)
    before = _sha(src)
    spec = [{"type": "reference_unmarked", "file": make_file(src, tmp_path / "dst")}]
    with pytest.raises(ValueError, match="ngoài thư mục đích"):
        sd.seed(src, tmp_path / "dst", spec)
    assert _sha(src) == before
    assert not (tmp_path / "dst").exists()


def test_seed_refuses_profile_path_outside_dst(tmp_path):
    src = tmp_path / "src"
    make_fake_dossier(src)
    prof = load_profile(src)
    prof.combined.pdf = "../src/ban_ve/bo_gop.pdf"
    from hstk.profile import save_profile
    save_profile(prof)
    before = _sha(src)
    with pytest.raises(ValueError, match="ngoài thư mục đích"):
        sd.seed(src, tmp_path / "dst", [CASES["combined_pdf_drop_page"]])
    assert _sha(src) == before


def test_seed_wraps_unexpected_errors(tmp_path):
    make_fake_dossier(tmp_path / "src")
    with pytest.raises(ValueError, match="bad_sheet_ref"):
        sd.seed(tmp_path / "src", tmp_path / "dst", [{"type": "bad_sheet_ref", "sheet": "x", "value": 1}])
    assert not (tmp_path / "dst").exists()


def test_seed_drops_run_outputs_and_waivers(tmp_path):
    src = tmp_path / "src"
    make_fake_dossier(src)
    for d in ("phat_hien", "du_kien", "bao_cao"):
        (src / "_hstk" / d).mkdir()
        (src / "_hstk" / d / "x.txt").write_text("x")
    from hstk.waivers import WAIVER_FILE, add_waiver
    add_waiver(src, "abc123", "giữ")
    sd.seed(src, tmp_path / "dst", [])
    h = tmp_path / "dst" / "_hstk"
    assert (h / "ho_so.json").is_file()
    assert not any((h / d).exists() for d in ("phat_hien", "du_kien", "bao_cao"))
    assert not (tmp_path / "dst" / WAIVER_FILE).exists()
    assert (src / WAIVER_FILE).is_file()
