"""Group A rules: per-sheet internal checks (files, frame, title block, references, text, lines, PDF)."""
from __future__ import annotations

import re

from hstk.contracts import Clause, Fact
from hstk.engine import RuleContext, Violation, rule
from hstk.rules.common import sheet_facts, where
from hstk.text import nfc

V = "0.1.0"
HEIGHT_TOL = 0.05
DASH_TOL = 0.1
PDF_TOL = 1.0
FRAME_WORDS = {
    "MISSING_FRAME": "thiếu khung in",
    "AMBIGUOUS_PAPER": "không rõ khổ giấy",
    "UNRECOGNIZED_FRAME": "khung in không đúng tỷ lệ khổ",
    "UNREADABLE": "không đọc được tệp",
}


def _by_sheet(facts: list[Fact]) -> dict[int, Fact]:
    return {f.locator.sheet: f for f in facts if f.locator.sheet is not None}


def _norm(s: str, drop_dash: bool = False) -> str:
    s = re.sub(r"\s+", "", nfc(s)).casefold()
    return re.sub(r"[-–—]", "", s) if drop_dash else s


def _clean_frames(ctx: RuleContext) -> dict[int, Fact]:
    return {n: f for n, f in _by_sheet(sheet_facts(ctx, "frame")).items() if f.quality == "CLEAN"}


@rule("FILESET_COMPLETE", V)
def fileset_complete(ctx: RuleContext, clause: Clause):
    files = _by_sheet(ctx.facts("sheet_file"))
    tree = _by_sheet(ctx.facts("tree_sheet"))
    for n, t in sorted(tree.items()):
        sf = files.get(n)
        if sf is None:
            yield Violation(f"Tờ {n} có trong cây sản phẩm nhưng thiếu cả tệp DXF và PDF.", [t])
            continue
        for ext, key in (("DXF", "dxf"), ("PDF", "pdf")):
            if not sf.value[key]:
                yield Violation(f"Tờ {n} có trong cây sản phẩm nhưng thiếu tệp {ext}.", [sf])
    if files:
        for n in sorted(set(range(1, max(files) + 1)) - set(files)):
            near = [files[m] for m in (max((k for k in files if k < n), default=None),
                                       min((k for k in files if k > n), default=None)) if m is not None]
            yield Violation(f"Số tờ không liền từ 1: thiếu tờ {n} trong các tệp.", near)
    for f in ctx.facts("duplicate_sheet"):
        yield Violation(f"Tờ {f.value['sheet']} có nhiều tệp trùng số tờ: {', '.join(f.value['files'])}.", [f])


@rule("FRAME_PRESENT", V)
def frame_present(ctx: RuleContext, clause: Clause):
    for f in sheet_facts(ctx, "frame"):
        if f.quality != "CLEAN":
            why = FRAME_WORDS.get(f.quality, f.quality)
            yield Violation(f"Tờ {f.locator.sheet}: khung in có vấn đề ({why}).", [f])


@rule("TREE_READABLE", V)
def tree_readable(ctx: RuleContext, clause: Clause):
    for f in ctx.facts("tree_error"):
        yield Violation(f"Cây sản phẩm không dùng được: {f.value['reason']}", [f])


def _tb_diffs(tb: Fact, frame: Fact, t: Fact) -> list[str]:
    v, tv = tb.value, t.value
    diffs = []
    first = re.split(r"[/;]", tv["code"] or "")[0]
    if not first or _norm(first) not in _norm(v.get("code_text") or ""):
        diffs.append(f"ký hiệu: bản vẽ «{v.get('code_text') or 'không có'}», cây «{tv['code'] or 'không có'}»")
    a, b = _norm(v["name"], True), _norm(tv["name"], True)
    if not a or not (a == b or a in b or b in a):
        diffs.append(f"tên: bản vẽ «{v['name']}», cây «{tv['name']}»")
    for label, mine, theirs in (("tờ", v["sheet_no"], tv["sheet_no"]),
                                ("số tờ", v["sheet_total"], tv["sheet_total"]),
                                ("khổ", frame.value["paper"], tv["paper"])):
        if mine != theirs:
            diffs.append(f"{label}: bản vẽ {mine}, cây {theirs}")
    return diffs


@rule("TITLE_BLOCK_MATCH_TREE", V)
def title_block_match_tree(ctx: RuleContext, clause: Clause):
    tree = _by_sheet(ctx.facts("tree_sheet"))
    frames = _clean_frames(ctx)
    blocks = _by_sheet(sheet_facts(ctx, "title_block"))
    for sf in ctx.facts("sheet_file"):
        if sf.value["dxf"] and sf.locator.sheet not in tree:
            yield Violation(f"Tờ {sf.locator.sheet} không có trong cây sản phẩm.", [sf])
    for n, tb in sorted(blocks.items()):
        if n in tree and n in frames:
            diffs = _tb_diffs(tb, frames[n], tree[n])
            if diffs:
                yield Violation(f"Tờ {n}: ô tên khác cây sản phẩm — " + "; ".join(diffs) + ".", [tb])


@rule("CODE_REF_IN_TREE", V)
def code_ref_in_tree(ctx: RuleContext, clause: Clause):
    known = {f.value["code"] for f in ctx.facts("tree_code")}
    for f in ctx.facts("code_ref"):
        code = f.value["code"]
        base = re.sub(r"-\d+$", "", code)
        if code not in known and not (base != code and base in known):
            yield Violation(f"{where(f)}: ký hiệu {code} không có trong cây sản phẩm.", [f])


def _code_groups(code: str) -> list[str]:
    """Dot- and blank-separated groups of a code, case-folded: «99.XX-00.00.01 BL» -> [99, xx-00, 00, 01, bl]."""
    return [g for g in re.split(r"[.\s]+", nfc(code).casefold()) if g]


def _sheet_ref_totals(tree: list[Fact], code: str) -> list[int]:
    """sheet_total of every tree sheet whose code (first part) starts with the referenced code, group by group.

    A trailing variant suffix «-<digits>» of the referenced code is ignored.
    """
    want = _code_groups(re.sub(r"-\d+$", "", nfc(code).strip()))
    out = []
    for t in tree:
        have = _code_groups(re.split(r"[/;]", t.value["code"] or "")[0])
        if want and have[: len(want)] == want:
            out.append(t.value["sheet_total"])
    return out


@rule("SHEET_REF_IN_RANGE", "0.2.0")
def sheet_ref_in_range(ctx: RuleContext, clause: Clause):
    last = max((f.locator.sheet for f in ctx.facts("sheet_file")), default=0)
    tree = ctx.facts("tree_sheet")
    for f in sheet_facts(ctx, "sheet_ref"):
        n, m, code = f.value["sheet"], f.value.get("of"), f.value.get("code")
        if m is None:
            if n < 1 or n > last:
                yield Violation(f"Tờ {f.locator.sheet}: dẫn chiếu «tờ {n}» ngoài phạm vi 1–{last}.", [f])
            continue
        if n < 1 or n > m:
            yield Violation(f"Tờ {f.locator.sheet}: dẫn chiếu «tờ {n}/{m}»: tờ {n} vượt số tờ {m}.", [f])
            continue
        if code:
            totals = [k for k in _sheet_ref_totals(tree, code) if k > 1 or k == m]
            if totals and m not in totals:
                known = ", ".join(str(k) for k in sorted(set(totals)))
                yield Violation(f"Tờ {f.locator.sheet}: dẫn chiếu «{code} (tờ {n}/{m})» ghi {m} tờ, "
                                f"cây ghi {known} tờ.", [f])


@rule("ABSENT_DOC_REF", V)
def absent_doc_ref(ctx: RuleContext, clause: Clause):
    for f in ctx.facts("text"):
        for pat in filter(None, ctx.profile.absent_document_patterns):
            if re.search(nfc(pat), nfc(f.value["text"]), re.IGNORECASE):
                yield Violation(
                    f"{where(f)}: dẫn chiếu tài liệu không có trong hồ sơ «{pat}» "
                    f"(chữ: «{f.value['text']}»).", [f])


@rule("RETIRED_TERM_ABSENT", V)
def retired_term_absent(ctx: RuleContext, clause: Clause):
    for f in ctx.facts("text"):
        text = nfc(f.value["text"]).casefold()
        for term in filter(None, ctx.profile.retired_terms):
            if nfc(term).casefold() in text:
                yield Violation(f"{where(f)}: còn tên cũ «{term}» (chữ: «{f.value['text']}»).", [f])


def _near(h: float, values: list[float]) -> bool:
    return any(abs(h - v) <= HEIGHT_TOL for v in values)


@rule("TEXT_HEIGHT_STANDARD", V)
def text_height_standard(ctx: RuleContext, clause: Clause):
    th = ctx.profile.text_heights
    table_sheets = {n for n, t in _by_sheet(ctx.facts("tree_sheet")).items()
                    if t.value["doc_type"] in ("BK", "DK")}
    allowed = ", ".join(f"{x:g}" for x in th.allowed)
    for f in sheet_facts(ctx, "text"):
        h = f.value["height_mm"]
        if (not f.value["in_title_block"] and f.locator.sheet not in table_sheets
                and th.check_min < h <= th.check_max and not _near(h, th.allowed)):
            yield Violation(f"Tờ {f.locator.sheet}: chữ cỡ {h:g} mm không thuộc cỡ chuẩn {allowed} mm.", [f])
    for f in sheet_facts(ctx, "title_block"):
        v = f.value
        if v["name"] and abs(v["name_height_mm"] - th.title_block_name) > HEIGHT_TOL:
            yield Violation(f"Tờ {f.locator.sheet}: tên trong ô tên cỡ {v['name_height_mm']:g} mm, "
                            f"chuẩn {th.title_block_name:g} mm.", [f])


@rule("LINE_STYLE_STANDARD", V)
def line_style_standard(ctx: RuleContext, clause: Clause):
    want = {s.layer: s for s in ctx.profile.line_styles}
    for f in sheet_facts(ctx, "line_style"):
        s = want.get(f.value["layer"])
        if s is None:
            continue
        dash = f.value["dash_mm"]
        bad_type = f.value["linetype"].casefold() != s.linetype.casefold()
        if bad_type or dash is None or abs(dash - s.dash_mm) > DASH_TOL:
            got = "không có" if dash is None else f"{dash:g}"
            yield Violation(
                f"Tờ {f.locator.sheet}: lớp {s.layer} có {f.value['count']} nét dùng nét {f.value['linetype']} "
                f"(đoạn {got} mm), chuẩn {s.linetype} (đoạn {s.dash_mm:g} mm).", [f])


@rule("PDF_SIZE_MATCH_FRAME", V)
def pdf_size_match_frame(ctx: RuleContext, clause: Clause):
    frames = _clean_frames(ctx)
    for f in sheet_facts(ctx, "pdf_page"):
        n = f.locator.sheet
        if f.quality != "CLEAN":
            yield Violation(f"Tờ {n}: không đọc được tệp PDF." if n is not None
                            else f"Không đọc được tệp PDF {f.locator.document}.", [f])
            continue
        fr = frames.get(n)
        if fr is None:
            continue
        a, b = sorted(ctx.profile.paper_sizes[fr.value["paper"]])
        w, h = (b, a) if fr.value["landscape"] else (a, b)
        if abs(f.value["width_mm"] - w) > PDF_TOL or abs(f.value["height_mm"] - h) > PDF_TOL:
            yield Violation(f"Tờ {n}: PDF khổ {f.value['width_mm']}×{f.value['height_mm']} mm, "
                            f"khung {fr.value['paper']} cần {w:g}×{h:g} mm.", [f, fr])
