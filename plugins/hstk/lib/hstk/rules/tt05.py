"""Rules of Circular 05/2026/TT-BQP (Điều 8, 16, 17, Phụ lục III).

Each rule is a thin wrapper around a module-level pure check that takes plain values and returns Vietnamese
problem strings (empty = fine); the seeding tool calls the same functions. Not implemented: the exemption for
the cải tiến suffix of Điều 16 khoản 5 điểm e (a product symbol with that suffix is judged like any other).
"""
from __future__ import annotations

import re

from hstk.contracts import Clause, Fact
from hstk.engine import NeedEvidence, RuleContext, Violation, rule
from hstk.rules.common import doc_place, sheet_facts, where
from hstk.text import nfc

V = "0.2.1"
BODY_TYPES = ("ĐK", "TM", "HS", "TH", "PM")  # text documents that must carry their own symbol in the body
CITABLE_WITH_GROUPS = {"BV"}  # «<code>.01.02 BV» cites a sub-assembly drawing set anywhere; the BV no_groups
# clause therefore looks only at the BV cover, never at citations in other documents
NAMES = {"sheets": "bản vẽ sản phẩm (tờ bản vẽ)", "BV": "bản vẽ sản phẩm (bìa bộ bản vẽ)",
         "ĐK": "điều kiện kỹ thuật", "TM": "thuyết minh kỹ thuật", "HS": "hướng dẫn sử dụng",
         "TH": "tài liệu gộp thuyết minh kỹ thuật và hướng dẫn sử dụng", "PM": "phân tích, thiết kế phần mềm"}
CHAR_NAMES = {".": "dấu chấm", " ": "khoảng trắng", chr(0xA0): "khoảng trắng không ngắt", "\t": "dấu tab"}


def _alt(token: str) -> str:
    code, _, role = token.partition(":")
    return f"{NAMES.get(code, code)}" + ("" if code == "sheets" else f" [{code}{' bìa' if role == 'cover' else ''}]")


def components_missing(required: list[list[str]], have: set[str], unreadable: set[str] | None = None) -> list[str]:
    """One problem per group of alternatives of which none is in have (tokens «sheets» and «<doc_type>:<role>»).
    A group none of whose tokens is in have but one of which is in unreadable (declared, present, but not
    readable) is reported as declared-but-unreadable, not as missing."""
    out = []
    for group in required:
        if any(t in have for t in group):
            continue
        first = NAMES.get(group[0].partition(":")[0], group[0])
        tail = f" (chấp nhận: {'; '.join(_alt(t) for t in group)})" if len(group) > 1 else ""
        bad = [t for t in group if t in (unreadable or set())]
        if bad:
            out.append(f"Có khai {NAMES.get(bad[0].partition(':')[0], bad[0])} nhưng không đọc được "
                       f"nên không kiểm được thành phần này{tail}")
        else:
            out.append(f"Thiếu {first}{tail}")
    return out


def _allowed_chars(spec: str) -> set[str]:
    chars: set[str] = set()
    i = 0
    while i < len(spec):
        if i + 2 < len(spec) and spec[i + 1] == "-":
            chars.update(chr(c) for c in range(ord(spec[i]), ord(spec[i + 2]) + 1))
            i += 3
        else:
            chars.add(spec[i])
            i += 1
    return chars


def _char_name(ch: str) -> str:
    return CHAR_NAMES.get(ch, f"«{ch}»")


def symbol_problems(symbol: str, check: str, *, allowed: str | None = None, between_digits: str | None = None,
                    max_len: int | None = None) -> list[str]:
    """Problems of a product symbol: «charset» (characters outside allowed; those in between_digits only when
    a digit stands on both sides) or «length» (more than max_len)."""
    symbol = nfc(symbol)
    if check == "length":
        if max_len is not None and len(symbol) > max_len:
            return [f"Ký hiệu sản phẩm «{symbol}» dài {len(symbol)} ký tự, quá {max_len} ký tự"]
        return []
    if check != "charset" or allowed is None:
        raise ValueError(f"Kiểm tra ký hiệu sản phẩm không hợp lệ: {check!r}")
    ok, bad = _allowed_chars(allowed), {}
    for i, ch in enumerate(symbol):
        inside = 0 < i < len(symbol) - 1 and symbol[i - 1].isdigit() and symbol[i + 1].isdigit()
        if not (ch in ok or (ch in (between_digits or "") and inside)):
            bad.setdefault(ch, i + 1)
    if not bad:
        return []
    listed = ", ".join(f"{_char_name(ch)} (vị trí {pos})" for ch, pos in bad.items())
    return [f"Ký hiệu sản phẩm «{symbol}» có ký tự không được phép: {listed}"]


def code_structure_problems(code: str, industry: str, product_symbol: str) -> list[str]:
    """Problems of a design code «<industry>.<symbol>(.<2-3 digits>)+(-<n>)?»; each kind of problem on its own."""
    code, industry, product_symbol = nfc(code), nfc(industry), nfc(product_symbol)
    problems: list[str] = []
    head, _, rest = code.partition(".")
    if head != industry:
        problems.append(f"mã ngành «{head}» khác mã ngành khai «{industry}»")
    if rest.startswith(product_symbol) and (len(rest) == len(product_symbol) or rest[len(product_symbol)] in ".-"):
        tail = rest[len(product_symbol):]
    else:
        part, dot, after = rest.partition(".")
        problems.append(f"ký hiệu sản phẩm «{part}» khác ký hiệu khai «{product_symbol}»")
        tail = dot + after
    if tail.endswith("-"):
        problems.append("gạch nối ở cuối mã hiệu không kèm số phương án")
        tail = tail[:-1]
    tail = re.sub(r"-\d+$", "", tail)
    body = tail[1:] if tail.startswith(".") else tail
    if not body:
        problems.append("không có nhóm số hiệu sau ký hiệu sản phẩm")
    for g in body.split(".") if body else []:
        if not g:
            problems.append("nhóm rỗng, không phải 2 đến 3 chữ số")
        elif not re.fullmatch(r"\d{2,3}", g):
            problems.append(f"nhóm «{g}» không phải 2 đến 3 chữ số")
    return problems


def _sep_problem(sep: str) -> str | None:
    if sep == " ":
        return None
    if sep == chr(0xA0):
        return "giữa mã hiệu và loại tài liệu là khoảng trắng không ngắt (U+00A0), phải là một khoảng trắng thường"
    if "\t" in sep:
        return "giữa mã hiệu và loại tài liệu có dấu tab, phải là một khoảng trắng thường"
    return f"giữa mã hiệu và loại tài liệu có {len(sep)} ký tự trắng, phải đúng một khoảng trắng thường"


def text_doc_symbol_problems(code: str, groups: str, sep: str, doc_suffix: str, *, check: str,
                             expected_suffix: str | None) -> list[str]:
    """Problems of one document symbol. «no_groups»: the symbol carries no number groups.
    «suffix»: the separator is one ordinary space and, when expected_suffix is given, the suffix equals it."""
    code, groups = nfc(code), nfc(groups)
    label = f"«{code} {doc_suffix}»"
    if check == "no_groups":
        return [f"ký hiệu {label} mang nhóm số hiệu «{groups}», không được có"] if groups else []
    if check != "suffix":
        raise ValueError(f"Kiểm tra ký hiệu tài liệu không hợp lệ: {check!r}")
    out = []
    if expected_suffix is not None and doc_suffix != expected_suffix:
        out.append(f"ký hiệu {label} kết thúc bằng «{doc_suffix}», phải là «{expected_suffix}» (loại tài liệu khai)")
    if (p := _sep_problem(sep)):
        out.append(f"ký hiệu {label}: {p}")
    return out


def industry_code_problems(industry: str, codes: list[str]) -> list[str]:
    if industry in codes:
        return []
    return [f"Mã ngành «{nfc(industry)}» không có trong danh sách của Phụ lục III ({', '.join(codes)})"]


def _basis(clause: Clause) -> str:
    return clause.source_ref or clause.clause_id


@rule("DOSSIER_COMPONENTS", V)
def dossier_components(ctx: RuleContext, clause: Clause):
    docs = [f for f in ctx.facts("doc_file") if f.quality == "CLEAN" and f.value.get("exists")]
    sheets = [f for f in sheet_facts(ctx, "sheet_file") if f.value.get("dxf")]
    have = {f"{f.value['doc_type']}:{f.value['role']}" for f in docs} | ({"sheets"} if sheets else set())
    broken = [f for f in ctx.facts("doc_file") if f.quality != "CLEAN" and f.value.get("exists")]
    unreadable = {f"{f.value['doc_type']}:{f.value['role']}" for f in broken}
    attach = docs or broken or sheets[:1] or sheet_facts(ctx, "sheet_file")[:1]
    for problem in components_missing(clause.params["required"], have, unreadable):
        yield Violation(f"{problem} theo {_basis(clause)}.", list(attach))


@rule("PRODUCT_SYMBOL_FORMAT", V)
def product_symbol_format(ctx: RuleContext, clause: Clause):
    symbol = ctx.profile.product_symbol
    if not symbol:
        raise NeedEvidence("chưa khai ký hiệu sản phẩm")
    p = clause.params
    for problem in symbol_problems(symbol, p["check"], allowed=p.get("allowed"),
                                   between_digits=p.get("between_digits"), max_len=p.get("max_len")):
        yield Violation(f"{problem} (theo {_basis(clause)}).")


@rule("DESIGN_CODE_STRUCTURE", V)
def design_code_structure(ctx: RuleContext, clause: Clause):
    industry, symbol = ctx.profile.industry_code, ctx.profile.product_symbol
    if not industry or not symbol:
        raise NeedEvidence("chưa khai mã ngành hoặc ký hiệu sản phẩm")
    for f in sheet_facts(ctx, "title_block"):
        code = f.value.get("code")
        if code and (problems := code_structure_problems(code, industry, symbol)):
            yield Violation(f"{where(f)}: mã hiệu {code}: {'; '.join(problems)}.", [f])
    for f in ctx.facts("tree_code"):
        code = f.value["code"]
        if problems := code_structure_problems(code, industry, symbol):
            yield Violation(f"Cây sản phẩm: mã hiệu {code}: {'; '.join(problems)}.", [f])


@rule("INDUSTRY_CODE_LISTED", V)
def industry_code_listed(ctx: RuleContext, clause: Clause):
    if not ctx.profile.industry_code:
        raise NeedEvidence("chưa khai mã ngành")
    for problem in industry_code_problems(ctx.profile.industry_code, clause.params["codes"]):
        yield Violation(problem + ".")


_AREAS = ("header", "footer")


def _at(paras: dict[tuple[str, int], Fact], s: Fact) -> str:
    """Location of a document symbol: file, part, «đoạn n» and a snippet centred on the symbol."""
    doc, n = s.locator.document, s.locator.paragraph
    return doc_place(doc, paras.get((doc, n)), n, s.value["symbol"])


def _no_groups(symbols: list[Fact], clause: Clause, files: dict[str, Fact], paras: dict[tuple[str, int], Fact]):
    types = set(clause.params["doc_types"])
    for s in symbols:
        f = files.get(s.locator.document)
        if f is None or not s.value["groups"] or s.value["doc_suffix"] == "TT":  # a TT citation is never judged
            continue
        on_cover = f.value["role"] == "cover" and f.value["doc_type"] in types
        # a body's own symbol is covered here too: its suffix is its doc_type
        cited = s.value["doc_suffix"] in types - CITABLE_WITH_GROUPS
        if on_cover or cited:
            v = s.value
            for p in text_doc_symbol_problems(v["code"], v["groups"], v["sep"], v["doc_suffix"],
                                              check="no_groups", expected_suffix=None):
                yield Violation(f"{_at(paras, s)}: {p} (theo {_basis(clause)}).", [s])


def _suffix(symbols: list[Fact], area: dict[tuple[str, int], str], clause: Clause, files: dict[str, Fact],
            paras: dict[tuple[str, int], Fact]):
    by_doc: dict[str, list[Fact]] = {}
    for s in symbols:
        if s.value["doc_suffix"] != "TT":  # a citation of a TT document is never judged
            by_doc.setdefault(s.locator.document, []).append(s)
    for doc, f in files.items():
        kind, role = f.value["doc_type"], f.value["role"]
        symbols = by_doc.get(doc, [])
        for s in symbols:
            v = s.value
            container = area.get((doc, s.locator.paragraph), "body")
            expected = kind if role == "cover" or container in _AREAS else None
            for p in text_doc_symbol_problems(v["code"], v["groups"], v["sep"], v["doc_suffix"],
                                              check="suffix", expected_suffix=expected):
                yield Violation(f"{_at(paras, s)}: {p} (theo {_basis(clause)}).", [s])
        if role == "cover" and not symbols:
            yield Violation(f"{doc}: bìa không có ký hiệu dạng <mã ngành>.<ký hiệu sản phẩm> <ký hiệu tài liệu> "
                            f"(theo {_basis(clause)}).", [f])
        if role == "body" and kind in BODY_TYPES and not any(s.value["doc_suffix"] == kind for s in symbols):
            yield Violation(f"{doc}: thân tài liệu không ghi ký hiệu của chính nó (loại «{kind}») "
                            f"(theo {_basis(clause)}).", [f])


def _in_scope(clause: Clause, f: Fact) -> bool:
    """Whether a declared document can hold a symbol this clause judges: «suffix» every document but TT;
    «no_groups» the cover of a listed type, and (when the clause also judges citations) every document but TT."""
    if f.value["doc_type"] == "TT":
        return False
    if clause.params["check"] == "suffix":
        return True
    types = set(clause.params["doc_types"])
    return (f.value["role"] == "cover" and f.value["doc_type"] in types) or bool(types - CITABLE_WITH_GROUPS)


def text_doc_symbol_violations(clause: Clause, files: list[Fact], symbols: list[Fact],
                               paras: list[Fact]) -> list[Violation]:
    """Violations of one TEXT_DOC_SYMBOL clause over the doc_file, doc_symbol and doc_para facts given
    (all declared documents, readable or not). A declared in-scope document that is not CLEAN is a violation:
    its symbols were not read, so the clause cannot pass for it. Pure: the rule wrapper and the seeding tool
    both call it."""
    check = clause.params["check"]
    if check not in ("no_groups", "suffix"):
        raise ValueError(f"Kiểm tra ký hiệu tài liệu không hợp lệ: {check!r}")
    by_doc = {f.value["docx"]: f for f in files
              if f.quality == "CLEAN" and f.value["doc_type"] != "TT"}  # TT: out of scope
    out = [Violation(f"{f.value['docx']}: không đọc được nên không kiểm được ký hiệu (theo {_basis(clause)}).", [f])
           for f in sorted(files, key=lambda f: f.value["docx"]) if f.quality != "CLEAN" and _in_scope(clause, f)]
    by_para = {(p.locator.document, p.locator.paragraph): p for p in paras}
    if check == "no_groups":
        return out + list(_no_groups(symbols, clause, by_doc, by_para))
    area = {key: p.value["container"] for key, p in by_para.items()}
    return out + list(_suffix(symbols, area, clause, by_doc, by_para))


@rule("TEXT_DOC_SYMBOL", V)
def text_doc_symbol(ctx: RuleContext, clause: Clause):
    if not ctx.profile.product_symbol or not ctx.profile.industry_code:
        raise NeedEvidence("chưa khai ký hiệu sản phẩm hoặc mã ngành")
    yield from text_doc_symbol_violations(clause, ctx.facts("doc_file"), ctx.facts("doc_symbol"),
                                          ctx.facts("doc_para"))
