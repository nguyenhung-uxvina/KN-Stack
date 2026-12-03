"""Group C rules (combined drawing set, temp folders) and E2 (reference documents)."""
from __future__ import annotations

import re

from hstk.contracts import Clause
from hstk.engine import NeedEvidence, RuleContext, Violation, rule
from hstk.rules.common import sheet_facts
from hstk.text import nfc

V = "0.1.0"


def _compact(s: str | None) -> str:
    return re.sub(r"\s+", "", nfc(s)).casefold()


@rule("COMBINED_ENTITY_COUNT", V)
def combined_entity_count(ctx: RuleContext, clause: Clause):
    total = ctx.facts("combined_total")[0]
    if total.quality != "CLEAN":
        yield Violation(f"Bộ gộp không đọc được: {total.value.get('error', 'không rõ lỗi')}.", [total])
        return
    cells = {f.locator.sheet: f for f in ctx.facts("combined_cell")}
    for ec in sheet_facts(ctx, "entity_count"):
        cell = cells.get(ec.locator.sheet)
        if cell is None:
            yield Violation(f"Tờ {ec.locator.sheet}: bộ gộp không có ô cho tờ {ec.locator.sheet}.", [ec])
        elif cell.value["total"] != ec.value["with_extent"]:
            yield Violation(
                f"Tờ {ec.locator.sheet}: bộ gộp có {cell.value['total']} thực thể, "
                f"tờ riêng có {ec.value['with_extent']}.", [cell, ec])
    if total.value["unassigned"] > 0:
        yield Violation(f"Bộ gộp có {total.value['unassigned']} thực thể chưa thuộc ô của tờ nào.", [total])


@rule("COMBINED_PDF_MATCH", V)
def combined_pdf_match(ctx: RuleContext, clause: Clause):
    cp = ctx.facts("combined_pdf")[0]
    v = cp.value
    if cp.quality != "CLEAN":
        yield Violation(f"PDF bộ gộp không đọc được: {v.get('error', 'không rõ lỗi')}.", [cp])
        return
    if v.get("missing"):
        yield Violation("PDF bộ gộp không có trong hồ sơ.", [cp])
        return
    n_pdf = sum(1 for f in ctx.facts("sheet_file") if f.value["pdf"])
    if v["pages"] != n_pdf:
        yield Violation(f"PDF bộ gộp có {v['pages']} trang, hồ sơ có {n_pdf} tờ có PDF.", [cp])
    if v["mismatch_pages"]:
        pages = ", ".join(str(p) for p in v["mismatch_pages"])
        yield Violation(f"PDF bộ gộp: trang {pages} không trùng PDF của tờ riêng.", [cp])


@rule("COMBINED_DWG_ROUNDTRIP", V)
def combined_dwg_roundtrip(ctx: RuleContext, clause: Clause):
    f = ctx.facts("dwg_roundtrip")[0]
    v = f.value
    if not v["available"]:
        raise NeedEvidence("thiếu ODA File Converter")
    if v["by_type_equal"] is None:
        raise NeedEvidence(v.get("error") or "bộ chuyển DWG không cho kết quả")
    if v["by_type_equal"] is False:
        yield Violation("DWG chuyển ngược ra DXF không khớp số thực thể theo loại với bộ gộp.", [f])


@rule("NO_TEMP_DIRS", V)
def no_temp_dirs(ctx: RuleContext, clause: Clause):
    for f in ctx.facts("temp_dir"):
        yield Violation(f"Còn thư mục tạm «{f.value['path']}» trong hồ sơ.", [f])


@rule("REFERENCE_DOC_MARKED", V)
def reference_doc_marked(ctx: RuleContext, clause: Clause):
    marker = " ".join(nfc(ctx.profile.reference_marker).split()).casefold()
    suffixed = sorted({f.value["code"] for f in ctx.facts("tree_sheet")
                       if f.value["code"] and re.search(r"\s", f.value["code"].strip())})
    for fr in ctx.facts("frame"):
        if fr.value.get("reference") and fr.quality != "CLEAN":
            yield Violation(f"Tài liệu tham khảo {fr.locator.document}: không đọc được khung in "
                            f"({fr.quality}).", [fr])
    for tb in ctx.facts("title_block"):
        if not tb.value.get("reference"):
            continue
        text = tb.value.get("code_text") or ""
        doc = tb.locator.document
        title_texts = [text, *tb.value.get("texts", [])]  # the marker may sit in any title-block text
        if not any(marker in " ".join(t.split()).casefold() for t in title_texts):
            yield Violation(
                f"Tài liệu tham khảo {doc}: ô tên không ghi «{ctx.profile.reference_marker}».", [tb])
        for code in suffixed:
            if _compact(code) in _compact(text):
                yield Violation(
                    f"Tài liệu tham khảo {doc}: ô tên mang ký hiệu của bộ bản vẽ «{code}».", [tb])
