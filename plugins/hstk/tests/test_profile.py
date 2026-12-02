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
    assert p.root == str(tmp_path)


def test_draft_finds_tree_json(tmp_path):
    (tmp_path / "cay.json").write_text(json.dumps({"danh_muc_bang_ke": [], "don_vi_co_bang_ke": [], "ban_ve_chi_tiet_rieng": []}), encoding="utf-8")
    assert draft_profile(tmp_path).tree_json == "cay.json"


def test_cell_origin():
    c = CombinedSet(dxf="a", pdf="b", cell_dx=14000, cell_dy=11000, columns=10)
    assert c.origin(51) == (0.0, -55000.0)
    assert c.origin(2) == (14000.0, 0.0)
