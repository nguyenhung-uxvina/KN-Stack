"""Combined set laid out freely, each sheet located by its renamed frame block «S<nn>_<frame>» (Đợt 3)."""
from pathlib import Path

import ezdxf
import pytest
from fake_dossier import FRAMES, make_fake_dossier

from hstk.engine import RuleContext
from hstk.extract import extract_all
from hstk.extract.combined import extract_combined, frame_cells
from hstk.profile import CombinedSet, save_profile
from hstk.rules.combined_rules import combined_entity_count

OFFSETS = {1: (0, 0), 2: (9000, -1500), 3: (14500, 700)}  # irregular, no grid


def _frames_combined(p, *, extra=None, drop_frame=None):
    root = Path(p.root)
    out = ezdxf.new("R2010")
    out.linetypes.add("DASHED", pattern=[9, 6, -3])
    out.layers.add("HIDDEN", linetype="DASHED")
    for n, path in enumerate(sorted(root.glob(p.sheet_dxf_glob)), start=1):
        ox, oy = OFFSETS[n]
        for e in ezdxf.readfile(str(path)).modelspace():
            if e.dxftype() == "INSERT":
                if n == drop_frame:
                    continue
                paper = e.dxf.name.split()[-1]
                name = f"S{n:02d}_{e.dxf.name}"
                if name not in out.blocks:
                    w, h = FRAMES[paper]
                    out.blocks.new(name).add_lwpolyline([(0, 0), (w, 0), (w, h), (0, h)], close=True)
                out.modelspace().add_blockref(name, (ox, oy))
                continue
            c = e.copy()
            c.translate(ox, oy, 0)
            out.modelspace().add_entity(c)
    if extra:
        out.modelspace().add_line(*extra)
    out.saveas(root / p.combined.dxf)
    comb = CombinedSet(dxf=p.combined.dxf, pdf=p.combined.pdf, layout="frames")
    q = p.model_copy(update={"combined": comb})
    save_profile(q)
    return q


def _check(p):
    facts = extract_all(p)
    return [v.message for v in combined_entity_count(RuleContext(p, facts), None)], facts


def test_frame_cells_found_by_name(tmp_path):
    p = _frames_combined(make_fake_dossier(tmp_path))
    msp = ezdxf.readfile(str(Path(p.root) / p.combined.dxf)).modelspace()
    cells = frame_cells(p, msp)
    assert sorted(cells) == [1, 2, 3]
    assert cells[2][:2] == pytest.approx((9000, -1500))


def test_clean_frames_set_passes(tmp_path):
    messages, facts = _check(_frames_combined(make_fake_dossier(tmp_path)))
    assert messages == []
    total = next(f for f in facts if f.kind == "combined_total").value
    assert total["unassigned"] == 0


def test_extra_entity_in_a_frame_cell_is_reported(tmp_path):
    p = _frames_combined(make_fake_dossier(tmp_path), extra=((9100, -1400), (9900, -1400)))
    messages, _ = _check(p)
    assert len(messages) == 1 and messages[0].startswith("Tờ 2: bộ gộp có")


def test_sheet_without_frame_in_the_set_has_no_cell(tmp_path):
    messages, _ = _check(_frames_combined(make_fake_dossier(tmp_path), drop_frame=3))
    assert "Tờ 3: bộ gộp không có ô cho tờ 3." in messages
    assert any("chưa thuộc ô của tờ nào" in m for m in messages)


def test_layout_validation():
    with pytest.raises(ValueError, match="cell_dx"):
        CombinedSet(dxf="a", pdf="b")
    with pytest.raises(ValueError, match="nhóm bắt"):
        CombinedSet(dxf="a", pdf="b", layout="frames", frame_name_regex=r"^S\d+_")
    c = CombinedSet(dxf="a", pdf="b", layout="frames")
    with pytest.raises(ValueError):
        c.origin(1)


def test_seed_extra_entity_on_frames_layout(tmp_path):
    import json
    import subprocess
    import sys

    p = _frames_combined(make_fake_dossier(tmp_path / "src"))
    spec = tmp_path / "spec.json"
    spec.write_text(json.dumps([{"type": "combined_extra_entity", "sheet": 2}]), encoding="utf-8")
    tool = Path(__file__).resolve().parents[1] / "tools" / "seed_defects.py"
    r = subprocess.run([sys.executable, str(tool), p.root, str(tmp_path / "dst"), str(spec)],
                       capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 0, r.stderr
    from hstk.profile import load_profile

    q = load_profile(tmp_path / "dst")
    messages, _ = _check(q)
    assert len(messages) == 1 and messages[0].startswith("Tờ 2: bộ gộp có")


def test_title_block_with_frame_like_name_is_not_the_cell(tmp_path):
    p = _frames_combined(make_fake_dossier(tmp_path))
    cpath = Path(p.root) / p.combined.dxf
    doc = ezdxf.readfile(str(cpath))
    doc.blocks.new("S02_KhungIn ten").add_lwpolyline([(0, 0), (100, 0), (100, 50)])
    doc.modelspace().add_blockref("S02_KhungIn ten", (9050, -1450))
    doc.saveas(cpath)
    q = p.model_copy(update={"title_block_prefix": ["KhungIn ten"]})
    assert frame_cells(q, ezdxf.readfile(str(cpath)).modelspace())[2][2] == pytest.approx(9000 + 4200)
