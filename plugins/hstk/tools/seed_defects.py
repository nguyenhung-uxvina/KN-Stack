"""Seed known defects into a COPY of a dossier and record which rule must catch each one.

Usage: python seed_defects.py <src> <dst> <spec.json>
The source is never modified. The expected findings are written to <dst>/_hstk/cay_loi_ky_vong.json.
"""
from __future__ import annotations

import json
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))

import ezdxf  # noqa: E402
import pymupdf as fitz  # noqa: E402

from hstk.extract.dxf_sheet import _find_frame, _in_title_block, _text_of  # noqa: E402
from hstk.extract.inventory import discover_sheets  # noqa: E402
from hstk.profile import PROFILE_DIR, DossierProfile, load_profile, save_profile  # noqa: E402
from hstk.render import render_sheet_pdf  # noqa: E402

EXPECTED_FILE = "cay_loi_ky_vong.json"
_PREFIX = "NOI_BO_WX:"


def _exp(rule: str, sheet: int | None = None, document: str | None = None) -> dict:
    return {"clause_id": _PREFIX + rule, "sheet": sheet, "document": document}


def _sheet_dxf(profile: DossierProfile, n: int) -> Path:
    sf = discover_sheets(profile).get(n)
    if sf is None or not sf.dxf:
        raise ValueError(f"không có DXF cho tờ {n}")
    return Path(profile.root) / sf.dxf


def _frame(profile: DossierProfile, doc) -> tuple:
    frame, _ = _find_frame(profile, doc.modelspace())
    if frame is None:
        raise ValueError("không đọc được khung in của tờ")
    return frame  # (extmin, extmax, paper, upm)


def _set_text(e, text: str) -> None:
    if e.dxftype() == "MTEXT":
        e.text = text
    else:
        e.dxf.text = text


def _raw_text(e) -> str:
    return e.text if e.dxftype() == "MTEXT" else e.dxf.text


def _add_note(profile: DossierProfile, n: int, text: str) -> None:
    """Add a note outside the title block to the sheet DXF and the same entity to its combined cell."""
    path = _sheet_dxf(profile, n)
    doc = ezdxf.readfile(str(path))
    extmin, extmax, _, upm = _frame(profile, doc)
    w, h = extmax.x - extmin.x, extmax.y - extmin.y
    x = extmin.x + 0.1 * w
    taken = sum(1 for e in doc.modelspace().query("MTEXT TEXT")
                if abs(_text_of(e)[2].x - x) < 1e-6 and (_text_of(e)[2].y - extmin.y) / h > 0.9)
    pos = (x, extmin.y + (0.97 - 0.012 * taken) * h)
    attribs = {"char_height": profile.text_heights.note * upm, "insert": pos}
    doc.modelspace().add_mtext(text, dxfattribs=attribs)
    doc.saveas(path)
    comb = profile.combined
    if comb is not None:
        cpath = Path(profile.root) / comb.dxf
        cdoc = ezdxf.readfile(str(cpath))
        ox, oy = comb.origin(n)
        cdoc.modelspace().add_mtext(text, dxfattribs={**attribs, "insert": (pos[0] + ox, pos[1] + oy)})
        cdoc.saveas(cpath)


def _wrong_pdf_size(profile, item):
    n = item["sheet"]
    path = _sheet_dxf(profile, n)
    paper = _frame(profile, ezdxf.readfile(str(path)))[2]
    others = [k for k in profile.paper_sizes if k != paper]
    if not others:
        raise ValueError("hồ sơ chỉ khai một khổ giấy")
    w, h = profile.paper_sizes[others[0]]
    sf = discover_sheets(profile)[n]
    if not sf.pdf:
        raise ValueError(f"không có PDF cho tờ {n}")
    render_sheet_pdf(path, Path(profile.root) / sf.pdf, (w, h), landscape=w > h)
    out = [_exp("PDF_SIZE_MATCH_FRAME", n)]
    if profile.combined is not None:
        out.append(_exp("COMBINED_PDF_MATCH"))
    return out


def _retired_term(profile, item):
    n, term = item["sheet"], item["term"]
    path = _sheet_dxf(profile, n)
    doc = ezdxf.readfile(str(path))
    extmin, extmax, _, upm = _frame(profile, doc)
    best = None
    for e in doc.modelspace().query("MTEXT TEXT"):
        _, height, pt = _text_of(e)
        if _in_title_block(profile, pt, extmin, extmax) and (best is None or height > best[0]):
            best = (height, e)
    if best is None:
        raise ValueError("không thấy chữ trong ô tên")
    _set_text(best[1], f"{_raw_text(best[1])} ({term})")
    doc.saveas(path)
    return [_exp("RETIRED_TERM_ABSENT", n)]


def _bad_sheet_ref(profile, item):
    _add_note(profile, item["sheet"], f"xem tờ {item['value']}")
    return [_exp("SHEET_REF_IN_RANGE", item["sheet"])]


def _absent_doc_ref(profile, item):
    _add_note(profile, item["sheet"], item["text"])
    return [_exp("ABSENT_DOC_REF", item["sheet"])]


def _odd_text_height(profile, item):
    n = item["sheet"]
    path = _sheet_dxf(profile, n)
    doc = ezdxf.readfile(str(path))
    upm = _frame(profile, doc)[3]
    e = doc.entitydb.get(item["handle"])
    if e is None or e.dxftype() not in ("MTEXT", "TEXT"):
        raise ValueError(f"không có chữ với handle {item['handle']}")
    e.dxf.set("char_height" if e.dxftype() == "MTEXT" else "height", item["height_mm"] * upm)
    doc.saveas(path)
    return [_exp("TEXT_HEIGHT_STANDARD", n)]


def _bom_cell(profile, item):
    from hstk.extract.bom import extract_bom

    n, row, old, new = item["sheet"], item["row"], item["old"], item["new"]
    path = _sheet_dxf(profile, n)
    rows = [f for f in extract_bom(profile, path, n) if f.value["index"] == row]
    if not rows or old not in rows[0].value["cells"]:
        raise ValueError(f"không thấy ô «{old}» ở dòng {row} của bảng kê tờ {n}")
    doc = ezdxf.readfile(str(path))
    first = doc.entitydb.get(rows[0].locator.handle)
    upm = _frame(profile, doc)[3]
    row_y = _text_of(first)[2].y
    for e in doc.modelspace().query("MTEXT TEXT"):
        plain, _, pt = _text_of(e)
        if " ".join(plain.split()) == old and abs(pt.y - row_y) < upm:
            _set_text(e, new)
            doc.saveas(path)
            return [_exp("BOM_ROW_MATCH_TREE", n)]
    raise ValueError(f"không thấy ô «{old}» ở dòng {row} của bảng kê tờ {n}")


def _combined_extra_entity(profile, item):
    comb = profile.combined
    if comb is None:
        raise ValueError("hồ sơ không có bộ gộp")
    n = item["sheet"]
    _sheet_dxf(profile, n)
    cpath = Path(profile.root) / comb.dxf
    doc = ezdxf.readfile(str(cpath))
    ox, oy = comb.origin(n)
    y = oy - comb.cell_y_margin + 0.5 * comb.cell_dy
    doc.modelspace().add_line((ox + 0.1 * comb.cell_dx, y), (ox + 0.2 * comb.cell_dx, y))
    doc.saveas(cpath)
    return [_exp("COMBINED_ENTITY_COUNT", n)]


def _combined_pdf_drop_page(profile, item):
    comb = profile.combined
    if comb is None:
        raise ValueError("hồ sơ không có bộ gộp")
    path = Path(profile.root) / comb.pdf
    tmp = path.with_name(path.name + ".tmp")
    with fitz.open(path) as doc:
        if not 1 <= item["page"] <= doc.page_count:
            raise ValueError(f"PDF bộ gộp không có trang {item['page']}")
        doc.delete_page(item["page"] - 1)
        doc.save(tmp)
    tmp.replace(path)
    return [_exp("COMBINED_PDF_MATCH")]


def _reference_unmarked(profile, item):
    rel = item["file"]
    path = Path(profile.root) / rel
    if not path.is_file():
        raise ValueError(f"không có tệp tham khảo {rel}")
    marker = re.escape(profile.reference_marker)
    doc = ezdxf.readfile(str(path))
    changed = False
    for e in doc.modelspace().query("MTEXT TEXT"):
        raw = _raw_text(e)
        new = re.sub(marker, "", re.sub(rf"\s*\(\s*{marker}\s*\)", "", raw))
        if new != raw:
            _set_text(e, new)
            changed = True
    if not changed:
        raise ValueError(f"tệp {rel} không có dấu «{profile.reference_marker}»")
    doc.saveas(path)
    return [_exp("REFERENCE_DOC_MARKED", None, rel)]


HANDLERS = {
    "wrong_pdf_size": _wrong_pdf_size, "retired_term": _retired_term, "bad_sheet_ref": _bad_sheet_ref,
    "bom_cell": _bom_cell, "combined_extra_entity": _combined_extra_entity,
    "combined_pdf_drop_page": _combined_pdf_drop_page, "odd_text_height": _odd_text_height,
    "absent_doc_ref": _absent_doc_ref, "reference_unmarked": _reference_unmarked,
}


def seed(src_root: Path, dst_root: Path, spec: list[dict]) -> list[dict]:
    src, dst = Path(src_root).resolve(), Path(dst_root).resolve()
    if dst.exists():
        raise FileExistsError(f"Thư mục đích đã có: {dst}")
    if src == dst or src in dst.parents:
        raise ValueError("Thư mục đích không được nằm trong thư mục nguồn.")
    shutil.copytree(src, dst)
    try:
        profile = load_profile(dst)
        profile.root = str(dst)
        save_profile(profile)
        result = []
        for item in spec:
            handler = HANDLERS.get(item.get("type"))
            if handler is None:
                raise ValueError(f"loại lỗi không biết: {item.get('type')!r}")
            try:
                expected = handler(profile, item)
            except ValueError as exc:
                raise ValueError(f"{item.get('type')} {item}: {exc}") from None
            except (KeyError, OSError) as exc:
                raise ValueError(f"{item.get('type')} {item}: thiếu tham số hoặc không đọc được tệp ({exc})") from None
            result.append({"defect": item, "expected": expected})
        (dst / PROFILE_DIR / EXPECTED_FILE).write_text(
            json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        return result
    except BaseException:
        shutil.rmtree(dst, ignore_errors=True)
        raise


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 3:
        print("Cách dùng: python seed_defects.py <hồ sơ nguồn> <thư mục đích> <spec.json>")
        return 2
    src, dst, spec_path = args
    try:
        spec = json.loads(Path(spec_path).read_text(encoding="utf-8"))
        if not isinstance(spec, list):
            raise ValueError("tệp đặc tả phải là một danh sách các mục lỗi")
        seed(Path(src), Path(dst), spec)
    except FileExistsError as exc:
        print(exc)
        return 2
    except (ValueError, OSError) as exc:
        print(f"Không cấy được lỗi: {' '.join(str(exc).split())[:400]}")
        return 2
    print(Path(dst).resolve() / PROFILE_DIR / EXPECTED_FILE)
    return 0


if __name__ == "__main__":
    sys.exit(main())
