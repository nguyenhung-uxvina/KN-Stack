"""Synthetic dossier builder: fake DXF/PDF/JSON, all codes fake (99.XX-00.00.nn)."""
from __future__ import annotations

import json
from pathlib import Path

import ezdxf
import pymupdf as fitz
from ezdxf.addons.drawing import Frontend, RenderContext, config, layout
from ezdxf.addons.drawing import pymupdf as pdf_backend

from hstk.profile import CombinedSet, DossierProfile, LineStyle, save_profile

UPM = 20  # drawing units per mm
FRAMES = {"A3": (8400, 5940), "A4": (4200, 5940)}  # landscape / portrait
PAGES = {"A3": (420, 297), "A4": (210, 297)}
NAME_H, SMALL_H = 70, 50  # 3.5 mm, 2.5 mm
DEFECT_KEYS = {
    "wrong_pdf_size", "retired_term", "bad_sheet_ref", "odd_text_height", "no_frame", "missing_pdf",
    "combined_extra_entity", "combined_pdf_short", "bom_qty_mismatch", "absent_doc_ref",
    "reference_unmarked",
}
CELL_DX, CELL_DY, COLUMNS = 14000, 11000, 10


def _new_doc() -> ezdxf.document.Drawing:
    doc = ezdxf.new("R2010")
    doc.linetypes.add("DASHED", pattern=[9, 6, -3])  # longest dash 6 units
    doc.layers.add("HIDDEN", linetype="DASHED")
    for paper, (w, h) in FRAMES.items():
        blk = doc.blocks.new(f"KhungIn {paper}")
        blk.add_lwpolyline([(0, 0), (w, 0), (w, h), (0, h)], close=True)
    return doc


def _spec(n: int, n_sheets: int) -> dict:
    if n == n_sheets:  # the future BOM sheet
        return dict(paper="A4", code="99.XX-00.00.00", name="BANG KE GIA", no=1, total=1)
    return dict(paper="A3" if n == 1 else "A4", code=f"99.XX-00.00.{n:02d}",
                name=f"CUM GIA {n}", no=n, total=n_sheets)


def _populate(doc, spec: dict, *, frame: bool = True, name: str | None = None,
              note: str | None = "Ghi chú: xem tờ 3, 99.XX-00.00.02", note_h: int = SMALL_H,
              extra_notes: tuple[str, ...] = ()) -> None:
    msp = doc.modelspace()
    paper = spec["paper"]
    if frame:
        msp.add_blockref(f"KhungIn {paper}", (0, 0))
    landscape = paper == "A3"
    x0 = 4400 if landscape else 200
    right = 7400 if landscape else 3200
    msp.add_mtext(spec["code"], dxfattribs={"char_height": SMALL_H, "insert": (x0, 700)})
    msp.add_mtext(name or spec["name"], dxfattribs={"char_height": NAME_H, "insert": (x0, 1000)})
    msp.add_mtext("Tờ", dxfattribs={"char_height": SMALL_H, "insert": (right, 600)})
    msp.add_mtext("Số tờ", dxfattribs={"char_height": SMALL_H, "insert": (right + 600, 600)})
    msp.add_mtext(str(spec["no"]), dxfattribs={"char_height": SMALL_H, "insert": (right, 300)})
    msp.add_mtext(str(spec["total"]), dxfattribs={"char_height": SMALL_H, "insert": (right + 600, 300)})
    y = 3000
    for text, h in ([(note, note_h)] if note else []) + [(t, SMALL_H) for t in extra_notes]:
        msp.add_mtext(text, dxfattribs={"char_height": h, "insert": (400, y)})
        y += 300
    msp.add_line((400, 2000), (2400, 2000), dxfattribs={"layer": "HIDDEN", "linetype": "DASHED", "ltscale": 10.0})


BOM_ROWS = [("01", "99.XX-00.00.01", "Cum gia 1", "02", ""), ("02", "99.XX-00.00.02", "Cum gia 2", "01", "")]
BOM_X = (300, 800, 1500, 3000, 3600)  # cell x positions (drawing units)
BOM_Y0, BOM_DY = 4800, 300  # first row y; rows go downward


def _bom_table(doc, qty_mismatch: bool) -> None:
    msp = doc.modelspace()
    for i, row in enumerate(BOM_ROWS):
        cells = list(row)
        if qty_mismatch and i == 0:
            cells[3] = "03"
        for x, text in zip(BOM_X, cells):
            if text:  # empty cells are not drawn
                msp.add_mtext(text, dxfattribs={"char_height": SMALL_H, "insert": (x, BOM_Y0 - i * BOM_DY)})


def _pdf(doc, paper: str, path: Path) -> None:
    ctx = RenderContext(doc)
    backend = pdf_backend.PyMuPdfBackend()
    cfg = config.Configuration(background_policy=config.BackgroundPolicy.WHITE,
                               color_policy=config.ColorPolicy.BLACK)
    Frontend(ctx, backend, config=cfg).draw_layout(doc.modelspace())
    w, h = PAGES[paper]
    page = layout.Page(w, h, layout.Units.mm, margins=layout.Margins.all(0))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(backend.get_pdf_bytes(page))


def _tree(n_sheets: int) -> dict:
    cac_to = []
    for n in range(1, n_sheets):
        s = _spec(n, n_sheets)
        cac_to.append({"slot": n, "ma": s["code"], "ten_to": s["name"].capitalize(),
                       "kho_giay": s["paper"], "to": s["no"], "tong_so_to": s["total"]})
    return {"danh_muc_bang_ke": None,
            "don_vi_co_bang_ke": [{"slot_bk": n_sheets, "ma": "99.XX-00.00.00", "ten": "Bang ke gia",
                                   "bang_ke_dong": [
                                       {"vi_tri": int(r[0]), "ma": r[1], "ten": r[2], "so_luong": int(r[3])}
                                       for r in BOM_ROWS],
                                   "ban_ve_lap": {"ma": "99.XX-00.00.00 BL", "cac_to": cac_to}}],
            "ban_ve_chi_tiet_rieng": []}


def rebuild_combined(profile: DossierProfile) -> None:
    """Rewrite the combined DXF from the current per-sheet DXFs (sheet n = n-th file by name)."""
    root = Path(profile.root)
    comb = profile.combined
    out = _new_doc()
    for n, path in enumerate(sorted(root.glob(profile.sheet_dxf_glob)), start=1):
        ox, oy = comb.origin(n)
        for e in ezdxf.readfile(str(path)).modelspace():
            c = e.copy()
            c.translate(ox, oy, 0)
            out.modelspace().add_entity(c)
    out.saveas(root / comb.dxf)


def make_fake_dossier(root: Path, n_sheets: int = 3, **defects) -> DossierProfile:
    unknown = set(defects) - DEFECT_KEYS
    if unknown:
        raise ValueError(f"unknown defect keys: {sorted(unknown)}")
    root = Path(root)
    (root / "ban_ve" / "dxf").mkdir(parents=True, exist_ok=True)
    comb_doc = _new_doc()
    comb_msp = comb_doc.modelspace()
    comb = CombinedSet(dxf="ban_ve/bo_gop.dxf", pdf="ban_ve/bo_gop.pdf",
                       cell_dx=CELL_DX, cell_dy=CELL_DY, columns=COLUMNS)
    pdf_paths: list[Path] = []
    for n in range(1, n_sheets + 1):
        spec = _spec(n, n_sheets)
        kw: dict = {}
        if defects.get("retired_term") == n:
            kw["name"] = "CUM GIA 2 (GIA CU)"
        if defects.get("bad_sheet_ref") == n:
            kw["note"] = "Ghi chú: xem tờ 9, 99.XX-00.00.02"
        if defects.get("odd_text_height") == n:
            kw["note_h"] = 60  # 3.0 mm
        if defects.get("absent_doc_ref") == n:
            kw["extra_notes"] = ("xem đặc tả phần mềm",)
        if defects.get("no_frame") == n:
            kw["frame"] = False
        doc = _new_doc()
        _populate(doc, spec, **kw)
        if n == n_sheets:
            _bom_table(doc, bool(defects.get("bom_qty_mismatch")))
        stem = f"{n:02d}_{'bang_ke' if n == n_sheets else 'cum_' + str(n)}"
        doc.saveas(root / "ban_ve" / "dxf" / f"{stem}.dxf")
        pdf_paper = spec["paper"]
        if defects.get("wrong_pdf_size") == n:
            pdf_paper = "A4" if pdf_paper == "A3" else "A3"
        pdf_path = root / "ban_ve" / "pdf" / f"{stem}.pdf"
        if defects.get("missing_pdf") != n:
            _pdf(doc, pdf_paper, pdf_path)
            pdf_paths.append(pdf_path)
        ox, oy = comb.origin(n)
        for e in doc.modelspace():
            c = e.copy()
            c.translate(ox, oy, 0)
            comb_msp.add_entity(c)
    if defects.get("combined_extra_entity"):
        ox, oy = comb.origin(1)
        comb_msp.add_line((ox + 100, oy + 100), (ox + 900, oy + 100))
    comb_doc.saveas(root / comb.dxf)
    out = fitz.open()
    pages = []
    for p in pdf_paths:
        with fitz.open(p) as src:
            pages.append(src.page_count)
            out.insert_pdf(src)
    if defects.get("combined_pdf_short") and out.page_count > 0:
        out.delete_page(out.page_count - 1)
    out.save(root / comb.pdf)
    out.close()
    (root / "ban_ve" / "tree.json").write_text(
        json.dumps(_tree(n_sheets), ensure_ascii=False, indent=2), encoding="utf-8")
    # reference folder
    ref = _new_doc()
    ref_code = "99.XX-00.00.01" if defects.get("reference_unmarked") else "99.XX-00.00.00 BS (Tài liệu tham khảo)"
    _populate(ref, dict(paper="A3", code=ref_code, name="TAI LIEU THAM KHAO", no=1, total=1), note=None)
    (root / "tham_khao").mkdir(exist_ok=True)
    ref.saveas(root / "tham_khao" / "01_tk.dxf")
    _pdf(ref, "A3", root / "tham_khao" / "01_tk.pdf")
    profile = DossierProfile(
        product_name="Sản phẩm giả 99", mark="T", regulation="TT05_2026", classified_ok=True,
        hstk_version="0.1.0", active_packs=["NOI_BO_WX.json"], root=str(root.resolve()),
        sheet_dxf_glob="ban_ve/dxf/*.dxf", sheet_pdf_glob="ban_ve/pdf/*.pdf",
        frame_block_prefix="KhungIn", units_per_mm=float(UPM), title_block_region={"y_max": 0.21, "x_min_landscape": 0.5},
        code_regex=r"99\.XX-\d\d\.\d\d\.\d\d", tree_json="ban_ve/tree.json", combined=comb,
        bom_table_y_range=(0.30, 0.90),
        line_styles=[LineStyle(layer="HIDDEN", linetype="DASHED", dash_mm=3.0)],
        retired_terms=["GIA CU"], absent_document_patterns=[r"đặc tả phần mềm"],
        reference_dirs=["tham_khao"],
    )
    save_profile(profile)
    (root / "_hstk" / "fake_defects.json").write_text(
        json.dumps({k: v for k, v in sorted(defects.items())}, ensure_ascii=False), encoding="utf-8")
    return profile
