"""Internal rules for text documents (group D and E1): readable files, codes, terms, covers."""
from __future__ import annotations

import re

from hstk.contracts import Clause, Fact
from hstk.engine import RuleContext, Violation, rule
from hstk.rules.common import absent_patterns_in, code_known, doc_place, retired_terms_in
from hstk.text import nfc

V = "0.2.1"


def _paragraphs(ctx: RuleContext) -> dict[tuple[str, int], Fact]:
    return {(f.locator.document, f.locator.paragraph): f for f in ctx.facts("doc_para")}


def _place(paras: dict, f: Fact, match=None, *, with_doc: bool = True) -> str:
    """Location of a fact in a paragraph: file, part, «đoạn n» and a snippet centred on the match."""
    doc, n = f.locator.document, f.locator.paragraph
    return doc_place(doc, paras.get((doc, n)), n, match, with_doc=with_doc)


@rule("DOC_READABLE", V)
def doc_readable(ctx: RuleContext, clause: Clause):
    for f in ctx.facts("doc_file"):
        v = f.value
        if f.quality != "CLEAN":
            yield Violation(f"{v['docx']}: không đọc được tài liệu Word ({v.get('error', 'không rõ lỗi')}).", [f])
        if v.get("pdf") and v.get("pdf_exists") is False:
            yield Violation(f"{v['docx']}: hồ sơ khai bản PDF «{v['pdf']}» nhưng không thấy tệp PDF.", [f])
        if v.get("pdf_error"):
            yield Violation(f"{v['docx']}: không đọc được bản PDF «{v['pdf']}» ({v['pdf_error']}).", [f])


@rule("DOC_CODE_IN_TREE", V)
def doc_code_in_tree(ctx: RuleContext, clause: Clause):
    known = {f.value["code"] for f in ctx.facts("tree_code")}
    paras = _paragraphs(ctx)
    for f in ctx.facts("doc_code"):
        code = f.value["code"]
        if not code_known(code, known):
            para = paras.get((f.locator.document, f.locator.paragraph))
            yield Violation(f"{_place(paras, f, code)}: ký hiệu {code} không có trong cây sản phẩm.",
                            [f] + ([para] if para is not None else []))


@rule("DOC_RETIRED_TERM_ABSENT", V)
def doc_retired_term_absent(ctx: RuleContext, clause: Clause):
    paras = _paragraphs(ctx)
    for f in ctx.facts("doc_para"):
        for term in retired_terms_in(f.value["text"], ctx.profile.retired_terms):
            yield Violation(f"{_place(paras, f, term)}: còn tên cũ «{term}».", [f])


@rule("DOC_ABSENT_DOC_REF", V)
def doc_absent_doc_ref(ctx: RuleContext, clause: Clause):
    paras = _paragraphs(ctx)
    for f in ctx.facts("doc_para"):
        for pat in absent_patterns_in(f.value["text"], ctx.profile.absent_document_patterns):
            where = _place(paras, f, re.compile(nfc(pat), re.IGNORECASE))
            yield Violation(f"{where}: dẫn chiếu tài liệu không có trong hồ sơ «{pat}».", [f])


def _key(f: Fact) -> tuple[str, str]:
    """A symbol reduced to (code, document suffix); the raw separator never takes part in the comparison."""
    return nfc(f.value["code"]).casefold(), nfc(f.value["doc_suffix"]).casefold()


def _label(f: Fact) -> str:
    return f"{f.value['code']} {f.value['doc_suffix']}"


def cover_symbol_violations(files: list[Fact], symbols: dict[str, list[Fact]],
                            paras: dict[tuple[str, int], Fact]) -> list[Violation]:
    """The violations of COVER_SYMBOL_MATCH_BODY: files are the CLEAN doc_file facts, symbols the doc_symbol
    facts by document, paras the doc_para facts by (document, paragraph). Pure, so the seeding tool shares it."""
    out: list[Violation] = []
    for cover in (f for f in files if f.value["role"] == "cover"):
        doc, doc_type = cover.value["docx"], cover.value["doc_type"]
        mine = symbols.get(doc, [])
        if not mine:
            out.append(Violation(f"{doc}: bìa không ghi mã hiệu, ký hiệu tài liệu.", [cover]))
            continue
        distinct = {}
        for s in mine:
            distinct.setdefault(_key(s), []).append(s)
        if len(distinct) > 1:
            parts = "; ".join(
                f"«{_label(group[0])}» ở " + "; ".join(_place(paras, s, _label(s), with_doc=False) for s in group)
                for group in distinct.values())
            out.append(Violation(f"{doc}: các ký hiệu trên bìa không giống nhau: {parts}.", mine))
            continue
        bodies = [f.value["docx"] for f in files
                  if f.value["role"] == "body" and f.value["doc_type"] == doc_type]
        if not bodies:
            continue
        body_symbols = [s for b in bodies for s in symbols.get(b, [])]
        body_keys = {_key(s) for s in body_symbols}
        (key, group), = distinct.items()
        if key in body_keys:
            continue
        own = [s for s in body_symbols if _key(s)[1] == nfc(doc_type).casefold()]
        found = ", ".join(f"«{_label(s)}» ({_place(paras, s, _label(s))})" for s in own)             or "thân không ghi ký hiệu của chính nó"
        out.append(Violation(
            f"{_place(paras, group[0], _label(group[0]))}: ký hiệu trên bìa «{_label(group[0])}» không có trong thân tài liệu; "
            f"trong thân: {found}.", group + own))
    return out


@rule("COVER_SYMBOL_MATCH_BODY", V)
def cover_symbol_match_body(ctx: RuleContext, clause: Clause):
    files = [f for f in ctx.facts("doc_file") if f.quality == "CLEAN"]
    symbols: dict[str, list[Fact]] = {}
    for s in ctx.facts("doc_symbol"):
        symbols.setdefault(s.locator.document, []).append(s)
    yield from cover_symbol_violations(files, symbols, _paragraphs(ctx))
