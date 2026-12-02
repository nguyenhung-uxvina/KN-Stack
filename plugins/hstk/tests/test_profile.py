import json

from hstk.profile import (
    CombinedSet,
    DossierProfile,
    draft_profile,
    load_profile,
    profile_problems,
    save_profile,
)


def _profile(tmp_path, **kw):
    base = dict(
        product_name="Sản phẩm giả 99",
        mark="T",
        regulation="TT05_2026",
        classified_ok=True,
        hstk_version="0.1.0",
        active_packs=["NOI_BO_WX.json"],
        root=str(tmp_path),
        sheet_dxf_glob="ban_ve/dxf/*.dxf",
        sheet_pdf_glob="ban_ve/pdf/*.pdf",
        frame_block_prefix="KHUNG_IN",
        title_block_region={"y_max": 0.21, "x_min_landscape": 0.5},
        code_regex=r"99\.XX-00\.\d\d",
        tree_json=None,
        combined=None,
    )
    base.update(kw)
    return DossierProfile(**base)


def test_roundtrip(tmp_path):
    p = _profile(tmp_path, combined=CombinedSet(dxf="a.dxf", pdf="a.pdf", cell_dx=1, cell_dy=2, columns=3))
    path = save_profile(p)
    assert path == tmp_path / "_hstk" / "ho_so.json"
    assert "Sản phẩm giả 99" in path.read_text(encoding="utf-8")
    assert load_profile(tmp_path) == p


def test_problems_lists_missing_fields(tmp_path):
    p = _profile(tmp_path, frame_block_prefix="", classified_ok=False)
    problems = profile_problems(p)
    assert len(problems) == 2
    assert any("khung in" in s for s in problems)
    assert any("độ mật" in s for s in problems)
    assert profile_problems(_profile(tmp_path)) == []


def test_draft_finds_globs(tmp_path):
    d = tmp_path / "ban_ve" / "dxf"
    d.mkdir(parents=True)
    (d / "01_a.dxf").write_bytes(b"")
    (d / "02_b.dxf").write_bytes(b"")
    p = draft_profile(tmp_path)
    assert p.sheet_dxf_glob == "ban_ve/dxf/*.dxf"
    assert p.sheet_pdf_glob == ""
    assert p.frame_block_prefix == ""
    assert p.classified_ok is False
    assert p.root == str(tmp_path.resolve())


def test_draft_finds_tree_json(tmp_path):
    (tmp_path / "cay.json").write_text(json.dumps({"danh_muc_bang_ke": [], "don_vi_co_bang_ke": [], "ban_ve_chi_tiet_rieng": []}), encoding="utf-8")
    assert draft_profile(tmp_path).tree_json == "cay.json"


def test_cell_origin():
    c = CombinedSet(dxf="a", pdf="b", cell_dx=14000, cell_dy=11000, columns=10)
    assert c.origin(51) == (0.0, -55000.0)
    assert c.origin(2) == (14000.0, 0.0)


def test_draft_detects_frame_block_by_most_inserts(tmp_path):
    import ezdxf

    d = tmp_path / "dxf"
    d.mkdir()
    doc = ezdxf.new()
    for name in ("KHUNG_VE", "KHUNG_KHAC", "CHI_TIET"):
        doc.blocks.new(name)
    msp = doc.modelspace()
    for name, n in (("KHUNG_VE", 1), ("KHUNG_KHAC", 2), ("CHI_TIET", 5)):
        for _ in range(n):
            msp.add_blockref(name, (0, 0))
    doc.saveas(d / "01_a.dxf")
    # no block name ends in a paper size: the old rule (most INSERTs among «khung» blocks) still applies
    assert draft_profile(tmp_path).frame_block_prefix == "KHUNG_KHAC"


def test_draft_glob_tie_is_deterministic_and_skips_temp_dirs(tmp_path):
    for folder in ("b_dir", "a_dir", "_oda_in"):
        (tmp_path / folder).mkdir()
        for i in range(2):
            (tmp_path / folder / f"0{i}.dxf").write_bytes(b"")
    (tmp_path / "_oda_in" / "03.dxf").write_bytes(b"")
    assert draft_profile(tmp_path).sheet_dxf_glob == "a_dir/*.dxf"


def test_units_per_mm_default_and_roundtrip(tmp_path):
    assert _profile(tmp_path).units_per_mm is None
    p = _profile(tmp_path, units_per_mm=20.0)
    save_profile(p)
    assert load_profile(tmp_path).units_per_mm == 20.0


import pytest  # noqa: E402
from pydantic import ValidationError  # noqa: E402


@pytest.mark.parametrize("field,value,needle", [
    ("code_regex", r"99\.(XX", "code_regex"),
    ("sheet_ref_regex", r"tờ (\d+", "sheet_ref_regex"),
    ("sheet_ref_regex", r"tờ \d+", "sheet_ref_regex"),
    ("sheet_number_regex", r"^\d+_", "sheet_number_regex"),
    ("sheet_number_regex", r"^(\d+_", "sheet_number_regex"),
    ("absent_document_patterns", ["ok", "(bad"], "absent_document_patterns"),
    ("title_block_region", {"x_min_landscape": 0.5}, "title_block_region"),
    ("title_block_region", {"y_max": 0.2}, "title_block_region"),
    ("title_block_region", {"y_max": 0.0, "x_min_landscape": 0.5}, "title_block_region"),
    ("title_block_region", {"y_max": 0.2, "x_min_landscape": 1.5}, "title_block_region"),
    ("units_per_mm", 0.0, "units_per_mm"),
    ("units_per_mm", -3.0, "units_per_mm"),
    ("bom_table_y_range", (0.5, 0.5), "bom_table_y_range"),
    ("bom_table_y_range", (-0.1, 0.5), "bom_table_y_range"),
    ("bom_table_y_range", (0.2, 1.2), "bom_table_y_range"),
    ("paper_sizes", {"A3": (420, 0)}, "paper_sizes"),
])
def test_profile_validators_reject(tmp_path, field, value, needle):
    with pytest.raises(ValidationError) as exc:
        _profile(tmp_path, **{field: value})
    assert needle in str(exc.value)


def test_profile_validators_accept_edge_values(tmp_path):
    p = _profile(tmp_path, code_regex="", units_per_mm=None, bom_table_y_range=(0.0, 1.0),
                 title_block_region={"y_max": 1.0, "x_min_landscape": 1.0}, absent_document_patterns=[])
    assert p.code_regex == ""
