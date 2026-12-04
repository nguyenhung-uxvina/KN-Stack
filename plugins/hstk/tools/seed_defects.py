"""Seed known defects into a COPY of a dossier and record which rule must catch each one.

Usage: python seed_defects.py <src> <dst> <spec.json>
The source is never modified. The expected findings are written to <dst>/_hstk/cay_loi_ky_vong.json
as {"notes": [...], "items": [...]}; a combined DWG is dropped from the copy's profile (noted there).
"""
from __future__ import annotations

import json
import re
import shutil
import sys
import zipfile
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))

import ezdxf  # noqa: E402
import pymupdf as fitz  # noqa: E402

from hstk.extract.docx_doc import extract_document, read_paragraphs, symbol_pattern  # noqa: E402
from hstk.extract.tree import extract_tree  # noqa: E402
from hstk.rulepack import default_pack_dir, load_packs  # noqa: E402
from hstk.rules.common import code_known, retired_terms_in  # noqa: E402
from hstk.rules.docs import cover_symbol_violations  # noqa: E402
from hstk.rules.tt05 import text_doc_symbol_violations  # noqa: E402
from hstk.text import nfc  # noqa: E402

from hstk.extract.dxf_sheet import TITLE_BLOCK_TOL_MM, find_frame, in_title_block, text_of, title_block_boxes  # noqa: E402
from hstk.extract.inventory import discover_sheets  # noqa: E402
from hstk.profile import PROFILE_DIR, DossierProfile, load_profile, save_profile  # noqa: E402
from hstk.render import render_sheet_pdf  # noqa: E402

EXPECTED_FILE = "cay_loi_ky_vong.json"
_PREFIX = "NOI_BO_WX:"


def _exp(rule: str, sheet: int | None = None, document: str | None = None) -> dict:
    return {"clause_id": _PREFIX + rule, "sheet": sheet, "document": document}


def _under(profile: DossierProfile, rel: str) -> Path:
    """Path of rel inside the seeded dossier; anything resolving outside it is refused."""
    base = Path(profile.root).resolve()
    path = (base / rel).resolve()
    if base != path and base not in path.parents:
        raise ValueError(f"đường dẫn {rel!r} nằm ngoài thư mục đích")
    return path


def _rel(profile: DossierProfile, path: Path) -> str:
    return path.relative_to(Path(profile.root).resolve()).as_posix()


def _sheet_dxf(profile: DossierProfile, n: int) -> Path:
    sf = discover_sheets(profile).get(n)
    if sf is None or not sf.dxf:
        raise ValueError(f"không có DXF cho tờ {n}")
    return _under(profile, sf.dxf)


def _frame(profile: DossierProfile, doc) -> tuple:
    frame, _ = find_frame(profile, doc.modelspace())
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
                if abs(text_of(e)[2].x - x) < 1e-6 and (text_of(e)[2].y - extmin.y) / h > 0.9)
    pos = (x, extmin.y + (0.97 - 0.012 * taken) * h)
    attribs = {"char_height": profile.text_heights.note * upm, "insert": pos}
    doc.modelspace().add_mtext(text, dxfattribs=attribs)
    doc.saveas(path)
    comb = profile.combined
    if comb is not None:
        cpath = _under(profile, comb.dxf)
        cdoc = ezdxf.readfile(str(cpath))
        if comb.layout == "frames":  # the sheet sits translated so that its frame lands on its frame cell
            x0, y0, _, _ = _cell_box(profile, cdoc, n)
            ox, oy = x0 - extmin.x, y0 - extmin.y
        else:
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
    pdf = _under(profile, sf.pdf)
    render_sheet_pdf(path, pdf, (w, h), landscape=w > h)
    out = [_exp("PDF_SIZE_MATCH_FRAME", n, _rel(profile, pdf))]
    if profile.combined is not None:
        out.append(_exp("COMBINED_PDF_MATCH", None, profile.combined.pdf))
    return out


def _retired_term(profile, item):
    n, term = item["sheet"], item["term"]
    path = _sheet_dxf(profile, n)
    doc = ezdxf.readfile(str(path))
    extmin, extmax, _, upm = _frame(profile, doc)
    boxes, _ = title_block_boxes(profile, doc.modelspace())
    best = None
    for e in doc.modelspace().query("MTEXT TEXT"):
        _, height, pt = text_of(e)
        if (in_title_block(profile, pt, extmin, extmax, boxes, TITLE_BLOCK_TOL_MM * upm)
                and (best is None or height > best[0])):
            best = (height, e)
    if best is None:
        raise ValueError("không thấy chữ trong ô tên")
    _set_text(best[1], f"{_raw_text(best[1])} ({term})")
    doc.saveas(path)
    return [_exp("RETIRED_TERM_ABSENT", n, _rel(profile, path))]


def _bad_sheet_ref(profile, item):
    _add_note(profile, item["sheet"], f"xem tờ {item['value']}")
    return [_exp("SHEET_REF_IN_RANGE", item["sheet"], _rel(profile, _sheet_dxf(profile, item["sheet"])))]


def _absent_doc_ref(profile, item):
    _add_note(profile, item["sheet"], item["text"])
    return [_exp("ABSENT_DOC_REF", item["sheet"], _rel(profile, _sheet_dxf(profile, item["sheet"])))]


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
    return [_exp("TEXT_HEIGHT_STANDARD", n, _rel(profile, path))]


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
    row_y = text_of(first)[2].y
    for e in doc.modelspace().query("MTEXT TEXT"):
        plain, _, pt = text_of(e)
        if " ".join(plain.split()) == old and abs(pt.y - row_y) < upm:
            _set_text(e, new)
            doc.saveas(path)
            return [_exp("BOM_ROW_MATCH_TREE", n, _rel(profile, path))]
    raise ValueError(f"không thấy ô «{old}» ở dòng {row} của bảng kê tờ {n}")


def _cell_box(profile, cdoc, n: int) -> tuple[float, float, float, float]:
    """(x, y, width, height) of the cell of sheet n in the combined DXF."""
    comb = profile.combined
    if comb.layout == "frames":
        from hstk.extract.combined import frame_cells

        box = frame_cells(profile, cdoc.modelspace()).get(n)
        if box is None:
            raise ValueError(f"bộ gộp không có khung của tờ {n}")
        return box[0], box[1], box[2] - box[0], box[3] - box[1]
    ox, oy = comb.origin(n)
    return ox, oy - comb.cell_y_margin, comb.cell_dx, comb.cell_dy


def _combined_extra_entity(profile, item):
    comb = profile.combined
    if comb is None:
        raise ValueError("hồ sơ không có bộ gộp")
    n = item["sheet"]
    _sheet_dxf(profile, n)
    cpath = _under(profile, comb.dxf)
    doc = ezdxf.readfile(str(cpath))
    x0, y0, dx, dy = _cell_box(profile, doc, n)
    y = y0 + 0.5 * dy
    doc.modelspace().add_line((x0 + 0.1 * dx, y), (x0 + 0.2 * dx, y))
    doc.saveas(cpath)
    return [_exp("COMBINED_ENTITY_COUNT", n, comb.dxf)]


def _combined_pdf_drop_page(profile, item):
    comb = profile.combined
    if comb is None:
        raise ValueError("hồ sơ không có bộ gộp")
    path = _under(profile, comb.pdf)
    tmp = path.with_name(path.name + ".tmp")
    with fitz.open(path) as doc:
        if not 1 <= item["page"] <= doc.page_count:
            raise ValueError(f"PDF bộ gộp không có trang {item['page']}")
        doc.delete_page(item["page"] - 1)
        doc.save(tmp)
    tmp.replace(path)
    return [_exp("COMBINED_PDF_MATCH", None, comb.pdf)]


def _reference_unmarked(profile, item):
    rel = item["file"]
    path = _under(profile, rel)
    if not path.is_file():
        raise ValueError(f"không có tệp tham khảo {rel}")
    marker = re.escape(profile.reference_marker)
    doc = ezdxf.readfile(str(path))
    extmin, extmax, _, upm = _frame(profile, doc)
    boxes, _ = title_block_boxes(profile, doc.modelspace())
    changed = False
    for e in doc.modelspace().query("MTEXT TEXT"):
        plain, _, pt = text_of(e)
        if not in_title_block(profile, pt, extmin, extmax, boxes, TITLE_BLOCK_TOL_MM * upm):
            continue
        raw = _raw_text(e)
        new = re.sub(rf"\s*\(\s*{marker}\s*\)", "", raw)
        new = re.sub(rf"(?:\s*[-–—]+\s*)?{marker}(?:\s*[-–—]+\s*)?", " ", new, flags=re.IGNORECASE)
        new = " ".join(new.split()) or " "  # keep the entity so entity counts stay stable
        if new != raw and re.search(marker, raw, re.IGNORECASE):
            _set_text(e, new)
            changed = True
    if not changed:
        raise ValueError(f"tệp {rel} không có dấu «{profile.reference_marker}» trong chữ nào của ô tên")
    doc.saveas(path)
    return [_exp("REFERENCE_DOC_MARKED", None, path.relative_to(Path(profile.root).resolve()).as_posix())]


_XML_SPACE = "{http://www.w3.org/XML/1998/namespace}space"
_NO_FINDING = "lỗi cấy không tạo phát hiện nào"


def _lxml():
    """lxml, imported on first use: only the Word defect types need it (it keeps namespace prefixes on write)."""
    try:
        from lxml import etree
    except ImportError as exc:
        raise ValueError("loại lỗi Word cần thư viện lxml: cài bằng «pip install lxml»") from exc
    return etree


def _lxml_parse(data: bytes):
    etree = _lxml()
    return etree.fromstring(data, etree.XMLParser(resolve_entities=False, no_network=True))


def _declared(profile: DossierProfile, doc_type: str, role: str):
    """The single document the profile declares with this type and role, and its path inside the copy."""
    hits = [e for e in profile.documents if nfc(e.doc_type) == nfc(str(doc_type)) and e.role == role]
    if not hits:
        raise ValueError(f"hồ sơ không khai tài liệu loại «{doc_type}» vai trò «{role}»")
    if len(hits) > 1:
        raise ValueError(f"hồ sơ khai nhiều hơn một tài liệu loại «{doc_type}» vai trò «{role}»")
    path = _under(profile, hits[0].docx)
    if not path.is_file():
        raise ValueError(f"không có tệp {hits[0].docx}")
    return hits[0], path


def _keep_spaces(t) -> None:
    if t.text and (t.text[0].isspace() or t.text[-1].isspace()):
        t.set(_XML_SPACE, "preserve")


def _raw(ref) -> str:
    """Paragraph text as the extractor reads it, from the (possibly edited) w:t elements."""
    return "".join(el.text or "" if el is not None else text for text, el in ref.segments)


def _rewrite_member(path: Path, member: str, root) -> None:
    """Write path again with one member replaced; every other member keeps its order, name and compression."""
    tree = root.getroottree()
    data = _lxml().tostring(tree, xml_declaration=True, encoding="UTF-8", standalone=tree.docinfo.standalone)
    tmp = path.with_name(path.name + ".tmp")
    try:
        with zipfile.ZipFile(path) as zin, zipfile.ZipFile(tmp, "w") as zout:
            for info in zin.infolist():
                zout.writestr(info, data if info.filename == member else zin.read(info.filename))
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)


def _doc_facts(profile: DossierProfile) -> list:
    facts = []
    for entry in profile.documents:
        facts.extend(extract_document(profile, entry))
    return facts


def _of_kind(facts: list, kind: str) -> list:
    return [f for f in facts if f.kind == kind]


def _doc_retired_term(profile, item):
    _lxml()
    entry, path = _declared(profile, item["doc_type"], item["role"])
    term, n = item["term"], item["paragraph"]
    if nfc(str(term)) not in {nfc(t) for t in profile.retired_terms}:
        raise ValueError(f"«{term}» không nằm trong danh sách tên cũ của hồ sơ")
    reader = read_paragraphs(path, _lxml_parse)
    ref = next((r for r in reader.refs if r.n == n), None) if isinstance(n, int) and not isinstance(n, bool) else None
    if ref is None:
        raise ValueError(f"tài liệu {entry.docx} chỉ có {len(reader.refs)} đoạn, không có đoạn {n!r}")
    ts = [el for _, el in ref.segments if el is not None]
    if not ts:
        raise ValueError(f"đoạn {n} không có w:t để nối chữ")
    before = retired_terms_in(_raw(ref), profile.retired_terms)
    ts[-1].text = f"{ts[-1].text or ''} ({term})"
    _keep_spaces(ts[-1])
    new_terms = Counter(retired_terms_in(_raw(ref), profile.retired_terms)) - Counter(before)
    if not new_terms:
        raise ValueError(f"{_NO_FINDING} (đoạn {n} đã có sẵn «{term}»)")
    owners = [c.clause_id for p in load_packs(default_pack_dir(), profile.active_packs) for c in p.clauses
              if c.rule_id == "DOC_RETIRED_TERM_ABSENT" and profile.mark in c.applies_to_marks]
    if not owners:
        raise ValueError(f"{_NO_FINDING} (không gói nào đang bật có luật DOC_RETIRED_TERM_ABSENT)")
    _rewrite_member(path, ref.member, reader.roots[ref.member])
    return [{"clause_id": cid, "sheet": None, "document": entry.docx}
            for cid in owners for _ in new_terms.elements()]


def _replace_span(ref, start: int, end: int, new: str) -> None:
    """Replace raw[start:end] by new: the text lands in the first w:t it touches, the others lose their share."""
    pos, touched = 0, []
    for text, el in ref.segments:
        a, pos = pos, pos + len(text)
        if text and a < end and pos > start:
            if el is None:
                raise ValueError("chỗ cần thay bắt qua một tab hoặc ngắt dòng")
            touched.append((el, text, a, pos))
    for k, (el, text, a, b) in enumerate(touched):
        head = text[:max(start - a, 0)] if k == 0 else ""
        el.text = head + (new if k == 0 else "") + (text[end - a:] if b > end else "")
        _keep_spaces(el)


def _doc_violations(profile: DossierProfile, packs: list, tree_known: set[str]) -> Counter:
    """(clause_id, document, message) of each violation of the cover, tree-code and symbol clauses of the
    packs, computed with the rules' own pure checks on the documents now on disk."""
    facts = _doc_facts(profile)
    files, symbols, paras = _of_kind(facts, "doc_file"), _of_kind(facts, "doc_symbol"), _of_kind(facts, "doc_para")
    symbols_by_doc: dict[str, list] = {}
    for s in symbols:
        symbols_by_doc.setdefault(s.locator.document, []).append(s)
    out: Counter = Counter()
    for clause in (c for p in packs for c in p.clauses if profile.mark in c.applies_to_marks):
        if clause.rule_id == "COVER_SYMBOL_MATCH_BODY":
            found = cover_symbol_violations([f for f in files if f.quality == "CLEAN"], symbols_by_doc,
                                            {(f.locator.document, f.locator.paragraph): f for f in paras})
            keys = [(v.facts[0].locator.document, v.message) for v in found]
        elif clause.rule_id == "DOC_CODE_IN_TREE":
            keys = [(f.locator.document, f"đoạn {f.locator.paragraph}: {f.value['code']}")
                    for f in _of_kind(facts, "doc_code") if not code_known(f.value["code"], tree_known)]
        elif clause.rule_id == "TEXT_DOC_SYMBOL":
            found = text_doc_symbol_violations(clause, files, symbols, paras)
            keys = [(v.facts[0].locator.document, v.message) for v in found]
        else:
            continue
        for doc, message in keys:
            out[(clause.clause_id, doc, message)] += 1
    return out


def _cover_symbol(profile, item):
    _lxml()
    old, new = item["old"], item["new"]
    entry, path = _declared(profile, item["doc_type"], "cover")
    pattern = symbol_pattern(profile)
    if pattern is None:
        raise ValueError("hồ sơ chưa khai ký hiệu sản phẩm hoặc mã ngành")
    found = list(pattern.finditer(str(new)))
    if len(found) != 1 or found[0].span() != (0, len(new)):
        raise ValueError(f"«{new}» không phải đúng một ký hiệu tài liệu")
    reader = read_paragraphs(path, _lxml_parse)
    hits = [r for r in reader.refs if old and old in _raw(r)]
    if not hits:
        raise ValueError(f"bìa {entry.docx} không có «{old}»")
    ref = hits[-1]
    start = _raw(ref).rindex(old)
    packs = load_packs(default_pack_dir(), profile.active_packs)  # the packs the profile activates say what must fire
    tree_known = {f.value["code"] for f in extract_tree(profile) if f.kind == "tree_code"}
    before = _doc_violations(profile, packs, tree_known)
    _replace_span(ref, start, start + len(old), new)
    _rewrite_member(path, ref.member, reader.roots[ref.member])
    added = _doc_violations(profile, packs, tree_known) - before
    if not added:
        raise ValueError(_NO_FINDING)
    return [{"clause_id": clause_id, "sheet": None, "document": doc}
            for (clause_id, doc, _), n in sorted(added.items()) for _ in range(n)]


HANDLERS = {
    "wrong_pdf_size": _wrong_pdf_size, "retired_term": _retired_term, "bad_sheet_ref": _bad_sheet_ref,
    "bom_cell": _bom_cell, "combined_extra_entity": _combined_extra_entity,
    "combined_pdf_drop_page": _combined_pdf_drop_page, "odd_text_height": _odd_text_height,
    "absent_doc_ref": _absent_doc_ref, "reference_unmarked": _reference_unmarked,
    "doc_retired_term": _doc_retired_term, "cover_symbol": _cover_symbol,
}


def seed(src_root: Path, dst_root: Path, spec: list[dict]) -> list[dict]:
    src, dst = Path(src_root).resolve(), Path(dst_root).resolve()
    if dst.exists():
        raise FileExistsError(f"Thư mục đích đã có: {dst}")
    if src == dst or src in dst.parents:
        raise ValueError("Thư mục đích không được nằm trong thư mục nguồn.")
    try:
        shutil.copytree(src, dst)
        for d in ("phat_hien", "du_kien", "bao_cao"):  # carried-over results and waivers must not hide seeded findings
            if (dst / PROFILE_DIR / d).exists():
                shutil.rmtree(dst / PROFILE_DIR / d)
        profile = load_profile(dst)
        profile.root = str(dst)
        notes: list[str] = []
        if profile.combined is not None and profile.combined.dwg:
            # the seeding edits the combined DXF only, so the DWG round trip would fail on the copy
            notes.append(f"Đã bỏ khai báo DWG bộ gộp ({profile.combined.dwg}) khỏi bản khai của bản cấy: "
                         "lỗi chỉ cấy vào DXF nên phép chuyển ngược DWG không được thử trên bản cấy.")
            profile.combined.dwg = None
        save_profile(profile)
        result = []
        for item in spec:
            handler = HANDLERS.get(item.get("type"))
            if handler is None:
                raise ValueError(f"loại lỗi không biết: {item.get('type')!r}")
            try:
                expected = handler(profile, item)
            except Exception as exc:
                raise ValueError(f"{item.get('type')} {item}: {' '.join(str(exc).split())[:300]}") from exc
            result.append({"defect": item, "expected": expected})
        (dst / PROFILE_DIR / EXPECTED_FILE).write_text(
            json.dumps({"notes": notes, "items": result}, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8")
        return result
    except BaseException as exc:
        leftover = None
        if dst.exists():
            try:
                shutil.rmtree(dst)
            except OSError as rm_exc:
                leftover = str(rm_exc)
            else:
                if dst.exists():
                    leftover = "còn sót tệp"
        if leftover is not None and isinstance(exc, Exception):
            raise ValueError(f"{exc} — và không xoá được thư mục đích {dst}: {leftover}") from exc
        raise exc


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
