"""Task 6: Circular 05 rules (Điều 8, 16, 17, Phụ lục III) and source-pending reporting."""
import re
import unicodedata
from pathlib import Path

import docx
import ezdxf
import pytest

from audit_helpers import audit_fake, shared_pristine_dir
from fake_dossier import make_fake_dossier
from hstk.contracts import ApprovalStatus
from hstk.engine import run_audit
from hstk.extract import extract_all
from hstk.humancheck import record_check
from hstk.profile import DocumentEntry, load_profile
from hstk.report import counts, render_markdown, status_lines
from hstk.rulepack import load_packs
from hstk.rules import tt05

NBSP = chr(0xA0)
MUL = chr(0xD7)
ALLOWED = "A-ZĐ0-9-"
BETWEEN = ",x×"
BOTH = ["NOI_BO_WX.json", "TT05_2026.json"]
BODY_TH, BODY_DK = "tai_lieu/tmkt.docx", "tai_lieu/dkkt.docx"
COVER_BV, COVER_DK = "bia/bia_bv.docx", "bia/bia_dk.docx"
K1C = "TT05:D8_K1C_COMPONENTS"
PRISTINE = shared_pristine_dir()  # the repo packs as first shipped (all PENDING / UNVERIFIED), whatever their live state
VERIFIED: Path  # the session-wide verified and approved pack dir (read-only), set by the autouse fixture below


@pytest.fixture(autouse=True)
def _verified_dir(verified_packs):
    global VERIFIED
    VERIFIED = verified_packs


def _run(tmp_path, mutate=None, mark="T", with_docs=True):
    """Audit the fake dossier (in tmp_path/d) with both packs active, verified and approved.

    Returns (all findings, TT05 findings)."""
    def both(profile):
        profile.mark = mark
        profile.active_packs = BOTH
        profile.product_symbol, profile.industry_code = profile.product_symbol or "XX-00", profile.industry_code or "99"
        if mutate:
            mutate(profile)

    res = audit_fake(tmp_path / "d", approve_all=False, mutate=both, with_docs=with_docs,
                     pack_dir=VERIFIED, pack_names=BOTH)
    return res, [f for f in res.findings if f.clause_id.startswith("TT05:")]


def _ids(findings):
    return sorted(f.clause_id.removeprefix("TT05:") for f in findings)


def _edit(profile, rel, fn):
    path = Path(profile.root) / rel
    d = docx.Document(str(path))
    fn(d)
    d.save(str(path))


def _set_para(d, startswith, new_text):
    for p in d.paragraphs:
        if p.text.startswith(startswith):
            for r in p.runs[1:]:
                r._r.getparent().remove(r._r)
            p.runs[0].text = new_text
            return
    raise AssertionError(startswith)


def _approval(profile, rel, new):
    """Replace the symbol on the approval page of a cover."""
    _edit(profile, rel, lambda d: _set_para(d, "99.XX", new))


def _body_symbol(profile, rel, new):
    _edit(profile, rel, lambda d: _set_para(d, "Ký hiệu:", "Ký hiệu: " + new))


def _declare(profile, *entries):
    profile.documents = [DocumentEntry(doc_type=t, role=r, docx=p) for t, r, p in entries]


# ---- pure functions -------------------------------------------------------------------------

def test_components_missing_pure():
    req = [["sheets"], ["ĐK:body"], ["TM:body", "TH:body"], ["HS:body", "TH:body"]]
    assert tt05.components_missing(req, {"sheets", "ĐK:body", "TH:body"}) == []
    got = tt05.components_missing(req, {"sheets", "TM:body"})
    assert len(got) == 2 and "điều kiện kỹ thuật" in got[0] and "hướng dẫn sử dụng" in got[1]
    assert "bản vẽ" in tt05.components_missing(req, set())[0]


def test_symbol_charset_and_length():
    for bad in ("XX.00", "xx-00", "XX 00"):
        assert tt05.symbol_problems(bad, "charset", allowed=ALLOWED, between_digits=BETWEEN), bad
    assert "dấu chấm" in tt05.symbol_problems("XX.00", "charset", allowed=ALLOWED, between_digits=BETWEEN)[0]
    assert "khoảng trắng" in tt05.symbol_problems("XX 00", "charset", allowed=ALLOWED, between_digits=BETWEEN)[0]
    assert tt05.symbol_problems("ABCDEFGHIJKLM", "length", max_len=12)
    assert "13" in tt05.symbol_problems("ABCDEFGHIJKLM", "length", max_len=12)[0]
    assert tt05.symbol_problems("ABCDEFGHIJKL", "length", max_len=12) == []
    assert tt05.symbol_problems("XX-00", "charset", allowed=ALLOWED, between_digits=BETWEEN) == []


def test_symbol_charset_accepts_decimal_and_multiply():
    assert tt05.symbol_problems("XX-7,62x51", "charset", allowed=ALLOWED, between_digits=BETWEEN) == []
    assert tt05.symbol_problems("XX-7,62" + MUL + "51", "charset", allowed=ALLOWED, between_digits=BETWEEN) == []


def test_symbol_digit_context_signs():
    for ok in ("XX-7,62x51", "XX-7,62" + MUL + "51", "XX-5" + MUL + "5"):
        assert tt05.symbol_problems(ok, "charset", allowed=ALLOWED, between_digits=BETWEEN) == [], ok
    for bad in ("XX-00" + MUL, "x5", "XX-5xX", "XX-,5", "XX-5,", "XX-5" + MUL + "X", "XX-5,,5"):
        assert tt05.symbol_problems(bad, "charset", allowed=ALLOWED, between_digits=BETWEEN), bad


def test_symbol_problems_nfc():
    nfd = unicodedata.normalize("NFD", "XĂ-00")
    got = tt05.symbol_problems(nfd, "charset", allowed=ALLOWED, between_digits=BETWEEN)
    assert len(got) == 1 and "«Ă»" in got[0] and "vị trí 2" in got[0]


def test_symbol_charset_rejects_accented_capitals():
    got = tt05.symbol_problems("XĂ-00", "charset", allowed=ALLOWED, between_digits=BETWEEN)
    assert got and "Ă" in got[0]
    assert len(tt05.symbol_problems("X.X.X", "charset", allowed=ALLOWED, between_digits=BETWEEN)) == 1  # a character is listed once


def test_symbol_clean_passes():
    for ok in ("XX-00", "ĐC-100-PST", "XX-7,62x51"):
        assert tt05.symbol_problems(ok, "charset", allowed=ALLOWED, between_digits=BETWEEN) == []
        assert tt05.symbol_problems(ok, "length", max_len=12) == []


def test_symbol_problems_rejects_unknown_check():
    with pytest.raises(ValueError):
        tt05.symbol_problems("XX", "bogus")


def test_code_structure_pure():
    def f(code):
        return tt05.code_structure_problems(code, "99", "XX-00")

    one = f("99.XX-00.1.00")
    assert len(one) == 1 and "«1»" in one[0]
    assert "mã ngành" in f("98.XX-00.00.01")[0]
    assert "ký hiệu sản phẩm" in f("99.XY-00.00.01")[0]
    assert "nhóm số hiệu" in f("99.XX-00")[0]
    assert len(f("98.XY-00.1.00")) == 3  # wrong industry, wrong symbol, one-digit group: reported separately


def test_code_structure_empty_groups_and_dangling_dash():
    def f(code):
        return tt05.code_structure_problems(code, "99", "XX-00")

    for bad in ("99.XX-00.00.", "99.XX-00..00", "99.XX-00.00.01."):
        got = f(bad)
        assert got and any("nhóm rỗng, không phải 2 đến 3 chữ số" in p for p in got), bad
    assert any("nhóm số hiệu" in p for p in f("99.XX-00"))
    assert any("số phương án" in p for p in f("99.XX-00.00.01-"))
    assert f("99.XX-00.00.01-") != []


def test_code_structure_nfc():
    nfd = unicodedata.normalize("NFD", "XÊ-00")
    assert tt05.code_structure_problems("99." + nfd + ".00.01", "99", "XÊ-00") == []


def test_code_structure_variant_clean():
    for ok in ("99.XX-00.00.01-2", "99.XX-00.00.01", "99.XX-00.000.01"):
        assert tt05.code_structure_problems(ok, "99", "XX-00") == [], ok


def test_text_doc_symbol_pure():
    p = tt05.text_doc_symbol_problems
    assert p("99.XX-00.00.00", ".00.00", " ", "BV", check="no_groups", expected_suffix=None)
    assert p("99.XX-00", "", " ", "BV", check="no_groups", expected_suffix=None) == []
    assert p("99.XX-00", "", " ", "TH", check="suffix", expected_suffix="ĐK")
    assert p("99.XX-00", "", "  ", "ĐK", check="suffix", expected_suffix="ĐK")
    assert p("99.XX-00", "", NBSP, "ĐK", check="suffix", expected_suffix=None)
    assert p("99.XX-00", "", "\t", "ĐK", check="suffix", expected_suffix=None)
    assert p("99.XX-00", "", " ", "ĐK", check="suffix", expected_suffix="ĐK") == []
    assert p("99.XX-00.01", ".01", " ", "BV", check="suffix", expected_suffix=None) == []


def test_industry_code_listed():
    codes = [f"{n:02d}" for n in range(1, 20)]
    got = tt05.industry_code_problems("20", codes)
    assert got and "20" in got[0] and "Phụ lục III" in got[0]


def test_industry_code_listed_clean():
    codes = [f"{n:02d}" for n in range(1, 20)]
    assert tt05.industry_code_problems("19", codes) == []
    assert tt05.industry_code_problems("01", codes) == []


# ---- DOSSIER_COMPONENTS through the audit ---------------------------------------------------

def test_components_mark_t_clean(tmp_path):
    res, found = _run(tmp_path)
    assert found == [] and res.findings == []


def test_components_mark_t_missing_dk(tmp_path):
    def drop_dk(profile):
        profile.documents = [d for d in profile.documents if not (d.doc_type == "ĐK" and d.role == "body")]

    res, found = _run(tmp_path, drop_dk)
    assert _ids(found) == ["D8_K1C_COMPONENTS"]
    assert "điều kiện kỹ thuật" in found[0].message and "Điều 8 khoản 1 điểm c" in found[0].message
    profile = load_profile(tmp_path / "d")
    packs = load_packs(VERIFIED, BOTH)
    md = render_markdown(profile, res, "r", packs, [])
    assert re.search(r"\| TT05:D8_K1C_COMPONENTS \| Điều 8 khoản 1 điểm c", md)


def test_components_run_without_any_document(tmp_path):
    _, found = _run(tmp_path, with_docs=False)
    comp = [f for f in found if f.clause_id == K1C]
    assert len(comp) == 2
    joined = " ".join(f.message for f in comp)
    assert "điều kiện kỹ thuật" in joined and "thuyết minh kỹ thuật" in joined
    assert all(f.state.value != "NEEDS_EVIDENCE" for f in comp)


def test_components_mark_a_requires_hs(tmp_path):
    def only_tm(profile):
        _declare(profile, ("ĐK", "body", BODY_DK), ("TM", "body", BODY_TH))

    _, found = _run(tmp_path, only_tm, mark="A")
    comp = [f for f in found if f.clause_id == "TT05:D8_K1D_COMPONENTS"]
    assert len(comp) == 1 and "hướng dẫn sử dụng" in comp[0].message
    assert not [f for f in found if f.clause_id == K1C]  # clause C is for mark T only


def test_components_mark_a_th_replaces_hs(tmp_path):
    _, found = _run(tmp_path, mark="A")
    assert [f for f in found if "COMPONENTS" in f.clause_id] == []


def test_components_unreadable_dk_is_reported_as_declared_but_unreadable(tmp_path):
    def corrupt(profile):
        (Path(profile.root) / BODY_DK).write_bytes(b"day khong phai tep docx")

    _, found = _run(tmp_path, corrupt)
    comp = [f for f in found if f.clause_id == K1C]
    assert len(comp) == 1 and "Có khai điều kiện kỹ thuật nhưng không đọc được" in comp[0].message
    assert "Thiếu" not in comp[0].message


def test_components_declared_but_missing_file_is_still_missing(tmp_path):
    _, found = _run(tmp_path, lambda p: (Path(p.root) / BODY_DK).unlink())
    comp = [f for f in found if f.clause_id == K1C]
    assert len(comp) == 1 and comp[0].message.startswith("Thiếu điều kiện kỹ thuật")


def test_components_without_sheets_reports_drawings(tmp_path):
    def no_sheets(profile):
        profile.sheet_dxf_glob = "khong_co/*.dxf"
        profile.sheet_pdf_glob = "khong_co/*.pdf"

    _, found = _run(tmp_path, no_sheets)
    comp = [f for f in found if f.clause_id == K1C]
    assert len(comp) == 1 and "bản vẽ" in comp[0].message


# ---- PRODUCT_SYMBOL_FORMAT and INDUSTRY_CODE_LISTED through the audit ------------------------

@pytest.mark.parametrize("symbol,expected", [
    ("XX.00", ["D16_K5A_SYMBOL_CHARSET"]), ("xx-00", ["D16_K5A_SYMBOL_CHARSET"]),
    ("XX 00", ["D16_K5A_SYMBOL_CHARSET"]), ("ABCDEFGHIJKLM", ["D16_K5B_SYMBOL_LENGTH"])])
def test_symbol_rules_in_audit(tmp_path, symbol, expected):
    _, found = _run(tmp_path, lambda p: setattr(p, "product_symbol", symbol), with_docs=False)
    got = [i for i in _ids(found) if i.startswith("D16_K5")]
    assert got == expected


def test_symbol_empty_needs_evidence(tmp_path):
    res, _ = _run(tmp_path, lambda p: setattr(p, "product_symbol", ""), with_docs=False)
    ev = [f for f in res.findings if f.state.value == "NEEDS_EVIDENCE" and "D16_K5" in f.clause_id]
    assert len(ev) == 2 and all("chưa khai ký hiệu sản phẩm" in f.message for f in ev)


def test_industry_code_in_audit(tmp_path):
    _, found = _run(tmp_path / "a", lambda p: setattr(p, "industry_code", "20"), with_docs=False)
    assert "PL3_INDUSTRY_CODE" in _ids(found)
    res, _ = _run(tmp_path / "b", lambda p: setattr(p, "industry_code", ""), with_docs=False)
    ev = [f for f in res.findings if f.clause_id == "TT05:PL3_INDUSTRY_CODE"]
    assert len(ev) == 1 and ev[0].state.value == "NEEDS_EVIDENCE"


# ---- DESIGN_CODE_STRUCTURE through the audit ---------------------------------------------

def test_code_structure(tmp_path):
    def mutate(profile):
        # the fake's own code regex would not read these malformed codes
        profile.code_regex = r"\d\d\.[A-Z]{2}-\d\d(?:\.\d+)+(?:-\d+)?"
        paths = sorted((Path(profile.root) / "ban_ve" / "dxf").glob("*.dxf"))
        for path, new in ((paths[0], "99.XX-00.1.00"), (paths[1], "98.XX-00.00.01")):
            d = ezdxf.readfile(str(path))
            for e in d.modelspace():
                if e.dxftype() == "MTEXT" and e.text.startswith("99.XX-00.00."):
                    e.text = new
            d.saveas(str(path))

    _, found = _run(tmp_path, mutate, with_docs=False)
    bad = [f for f in found if f.clause_id == "TT05:D17_K2_CODE_STRUCTURE"]
    msgs = " | ".join(f.message for f in bad)
    assert len(bad) == 2, msgs
    assert "99.XX-00.1.00" in msgs and "98.XX-00.00.01" in msgs
    assert all(f.locators and f.locators[0].sheet is not None for f in bad)


def test_code_structure_tree_codes(tmp_path):
    _, found = _run(tmp_path, lambda p: setattr(p, "product_symbol", "XY-00"), with_docs=False)
    bad = [f for f in found if f.clause_id == "TT05:D17_K2_CODE_STRUCTURE"]
    tree = [f for f in bad if f.fact_ids[0].startswith("tree_code:")]
    assert tree and len({f.fact_ids[0] for f in tree}) == len(tree)  # one finding per distinct tree code
    assert any(not f.fact_ids[0].startswith("tree_code:") for f in bad)  # and the title blocks too


def test_code_structure_needs_industry_and_symbol(tmp_path):
    res, _ = _run(tmp_path, lambda p: setattr(p, "industry_code", ""), with_docs=False)
    ev = [f for f in res.findings if f.clause_id == "TT05:D17_K2_CODE_STRUCTURE"]
    assert len(ev) == 1 and ev[0].state.value == "NEEDS_EVIDENCE"


# ---- TEXT_DOC_SYMBOL through the audit ----------------------------------------------------------

def test_text_doc_symbol(tmp_path):
    _, found = _run(tmp_path / "a", lambda p: _approval(p, COVER_BV, "99.XX-00.00.00 BV"))
    assert _ids(found) == ["D17_K4_DRAWING_SET_SYMBOL"], [f.message for f in found]
    _, found = _run(tmp_path / "b", lambda p: _body_symbol(p, BODY_DK, "99.XX-00 TH"))
    assert _ids(found) == ["D17_K3_DOC_SUFFIX"]
    assert "không ghi ký hiệu của chính nó" in found[0].message
    _, found = _run(tmp_path / "c", lambda p: _approval(p, COVER_DK, "99.XX-00  ĐK"))
    assert _ids(found) == ["D17_K3_DOC_SUFFIX"]
    _, found = _run(tmp_path / "d", lambda p: _approval(p, COVER_DK, "99.XX-00" + NBSP + "ĐK"))
    assert _ids(found) == ["D17_K3_DOC_SUFFIX"]
    _, found = _run(tmp_path / "e", lambda p: _approval(p, COVER_DK, "99.XX-00.01.02 ĐK"))
    assert _ids(found) == ["D17_K2DD_TEXT_DOC_NO_GROUPS"]


def test_text_doc_symbol_cover_suffix_mismatch(tmp_path):
    _, found = _run(tmp_path, lambda p: _approval(p, COVER_DK, "99.XX-00 TM"))
    assert _ids(found) == ["D17_K3_DOC_SUFFIX"]


def test_text_doc_symbol_body_own_symbol_with_groups(tmp_path):
    _, found = _run(tmp_path, lambda p: _body_symbol(p, BODY_DK, "99.XX-00.00.01 ĐK"))
    assert _ids(found) == ["D17_K2DD_TEXT_DOC_NO_GROUPS"]


def test_text_doc_symbol_body_citation_is_not_flagged(tmp_path):
    cite = "Xem 99.XX-00.00.01 BV và 99.XX-00 TH."
    _, found = _run(tmp_path, lambda p: _edit(p, BODY_DK, lambda d: d.add_paragraph(cite)))
    assert found == []


def test_text_doc_symbol_citation_separator_still_checked(tmp_path):
    cite = "Xem 99.XX-00" + NBSP + "TH."
    _, found = _run(tmp_path, lambda p: _edit(p, BODY_DK, lambda d: d.add_paragraph(cite)))
    assert _ids(found) == ["D17_K3_DOC_SUFFIX"]


def test_text_doc_symbol_citation_with_groups_of_text_doc_flagged(tmp_path):
    cite = "Xem 99.XX-00.00.01 TH."
    _, found = _run(tmp_path, lambda p: _edit(p, BODY_DK, lambda d: d.add_paragraph(cite)))
    assert _ids(found) == ["D17_K2DD_TEXT_DOC_NO_GROUPS"]


def test_text_doc_symbol_wrong_suffix_in_footer(tmp_path):
    def footer(d):
        sec = d.sections[0]
        sec.footer.is_linked_to_previous = False
        sec.footer.paragraphs[0].text = "99.XX-00 TH"

    _, found = _run(tmp_path, lambda p: _edit(p, BODY_DK, footer))
    assert _ids(found) == ["D17_K3_DOC_SUFFIX"]
    assert "chân trang" in found[0].message


def test_text_doc_symbol_header_own_symbol_clean(tmp_path):
    def header(d):
        sec = d.sections[0]
        sec.header.is_linked_to_previous = False
        sec.header.paragraphs[0].text = "99.XX-00 ĐK"

    _, found = _run(tmp_path, lambda p: _edit(p, BODY_DK, header))
    assert found == []


def test_text_doc_symbol_tt_exempt(tmp_path):
    def add_tt(profile):
        d = docx.Document()
        d.add_paragraph("Ký hiệu 99.XX-00 TT")
        d.add_paragraph("Ký hiệu 99.XX-00.00.01  TT")
        d.add_paragraph("Ký hiệu 99.XX-00.00.01 ĐK")  # would break K2DD in any other document
        d.save(str(Path(profile.root) / "tai_lieu" / "tt.docx"))
        profile.documents = [*profile.documents,
                             DocumentEntry(doc_type="TT", role="body", docx="tai_lieu/tt.docx")]

    _, found = _run(tmp_path, add_tt)
    assert found == []


def test_text_doc_symbol_tt_citation_ignored(tmp_path):
    cite = "Xem 99.XX-00" + "  " + "TT."
    _, found = _run(tmp_path, lambda p: _edit(p, BODY_DK, lambda d: d.add_paragraph(cite)))
    assert found == []


def test_text_doc_symbol_tt_on_cover_ignored_by_no_groups(tmp_path):
    def cite(profile):
        for rel in (COVER_DK, COVER_BV):
            _edit(profile, rel, lambda d: d.add_paragraph("Xem 99.XX-00.00.01 TT."))

    _, found = _run(tmp_path, cite)
    assert found == []


def test_text_doc_symbol_unreadable_is_a_violation_not_a_silent_pass(tmp_path):
    def corrupt(profile):
        (Path(profile.root) / BODY_TH).write_bytes(b"day khong phai tep docx")

    res, found = _run(tmp_path, corrupt)
    sym = [f for f in found if f.clause_id.startswith("TT05:D17_K") and f.clause_id != "TT05:D17_K2_CODE_STRUCTURE"]
    # the cover of type BV is the only document the K4 clause judges: the unreadable TH body is not its business
    assert sorted(f.clause_id.removeprefix("TT05:") for f in sym) == ["D17_K2DD_TEXT_DOC_NO_GROUPS", "D17_K3_DOC_SUFFIX"]
    assert all(BODY_TH in f.message and "không đọc được nên không kiểm được ký hiệu" in f.message for f in sym)
    assert [f for f in res.findings if f.clause_id == "NOI_BO_WX:DOC_READABLE"]


def test_text_doc_symbol_unreadable_bv_cover_fails_k4_k3_and_k2dd(tmp_path):
    def corrupt(profile):
        (Path(profile.root) / COVER_BV).write_bytes(b"day khong phai tep docx")

    _, found = _run(tmp_path, corrupt)
    assert _ids(found) == ["D17_K2DD_TEXT_DOC_NO_GROUPS", "D17_K3_DOC_SUFFIX", "D17_K4_DRAWING_SET_SYMBOL"]


def test_text_doc_symbol_unreadable_tt_document_is_out_of_scope(tmp_path):
    def add_bad_tt(profile):
        (Path(profile.root) / "tai_lieu" / "tt.docx").write_bytes(b"day khong phai tep docx")
        profile.documents = [*profile.documents, DocumentEntry(doc_type="TT", role="body", docx="tai_lieu/tt.docx")]

    _, found = _run(tmp_path, add_bad_tt)
    assert found == []


def test_text_doc_symbol_pure_flags_not_clean_in_scope_documents():
    from hstk.contracts import Fact, Locator

    def doc(name, doc_type, role, quality):
        return Fact(fact_id=f"doc_file:{name}:x", kind="doc_file", locator=Locator(document=name),
                    value={"docx": name, "doc_type": doc_type, "role": role, "exists": True}, extractor="t@0",
                    quality=quality)

    from hstk.contracts import Clause

    def clause(check, types=None):
        params = {"check": check, **({"doc_types": types} if types else {})}
        return Clause.model_validate({
            "clause_id": "TT05:X", "issuing_authority": "a", "standard_code": "b", "edition": "1",
            "effective_date": "2026-01-01", "scope": "s", "check_kind": "MACHINE", "rule_id": "TEXT_DOC_SYMBOL",
            "severity": "BLOCKER", "params": params, "source_quote": "q", "source_verified": "v",
            "applies_to_marks": ["T"], "source_ref": "Điều 17"})

    files = [doc("a.docx", "ĐK", "body", "UNREADABLE"), doc("b.docx", "BV", "cover", "UNREADABLE"),
             doc("c.docx", "TT", "body", "UNREADABLE")]
    assert [v.message.split(":")[0] for v in tt05.text_doc_symbol_violations(clause("suffix"), files, [], [])] ==         ["a.docx", "b.docx"]
    assert [v.message.split(":")[0] for v in tt05.text_doc_symbol_violations(clause("no_groups", ["BV"]), files, [], [])] ==         ["b.docx"]
    assert [v.message.split(":")[0] for v in
            tt05.text_doc_symbol_violations(clause("no_groups", ["ĐK", "TM"]), files, [], [])] == ["a.docx", "b.docx"]


def test_components_missing_pure_declared_but_unreadable():
    req = [["sheets"], ["ĐK:body"], ["TM:body", "TH:body"]]
    got = tt05.components_missing(req, {"sheets"}, {"ĐK:body", "TH:body"})
    assert len(got) == 2
    assert got[0].startswith("Có khai điều kiện kỹ thuật nhưng không đọc được") and "Thiếu" not in got[0]
    assert "Có khai tài liệu gộp" in got[1] and "chấp nhận" in got[1]
    assert tt05.components_missing(req, {"sheets"}, set())[0].startswith("Thiếu điều kiện kỹ thuật")


# ---- B4: a readable cover must carry a symbol -----------------------------------------------------

def test_cover_without_any_symbol_fails_k3(tmp_path):
    def bare_cover(profile):
        d = docx.Document()
        d.add_paragraph("ĐẶC TÍNH KỸ THUẬT")
        d.add_paragraph("PHÊ DUYỆT")
        d.save(str(Path(profile.root) / COVER_DK))

    _, found = _run(tmp_path, bare_cover)
    k3 = [f for f in found if f.clause_id == "TT05:D17_K3_DOC_SUFFIX"]
    assert len(k3) == 1 and COVER_DK in k3[0].message
    assert "bìa không có ký hiệu dạng <mã ngành>.<ký hiệu sản phẩm> <ký hiệu tài liệu>" in k3[0].message
    assert _ids(found) == ["D17_K3_DOC_SUFFIX"]


def test_cover_with_only_a_tt_citation_has_no_symbol_of_its_own(tmp_path):
    def tt_only(profile):
        d = docx.Document()
        d.add_paragraph("Xem 99.XX-00 TT.")
        d.save(str(Path(profile.root) / COVER_DK))

    _, found = _run(tmp_path, tt_only)
    assert _ids(found) == ["D17_K3_DOC_SUFFIX"]


def test_clean_covers_still_pass_k3(tmp_path):
    _, found = _run(tmp_path)
    assert found == []


def test_text_doc_symbol_needs_symbol_declaration(tmp_path):
    res, _ = _run(tmp_path, lambda p: setattr(p, "product_symbol", ""))
    ev = [f for f in res.findings if f.state.value == "NEEDS_EVIDENCE" and f.clause_id in (
        "TT05:D17_K2DD_TEXT_DOC_NO_GROUPS", "TT05:D17_K4_DRAWING_SET_SYMBOL", "TT05:D17_K3_DOC_SUFFIX")]
    assert len(ev) == 3


# ---- pending source reporting ---------------------------------------------------------------------

def _repo_run(tmp_path, mark="T", approve_internal=True):
    profile = make_fake_dossier(tmp_path, with_docs=True)
    profile.mark = mark
    profile.active_packs = BOTH
    packs = load_packs(PRISTINE, BOTH)
    if approve_internal:  # only the internal pack, in memory
        for c in packs[0].clauses:
            c.approval_status = ApprovalStatus.APPROVED
    return profile, packs, run_audit(profile, extract_all(profile), packs)


def test_pending_source_reported(tmp_path):
    profile, packs, res = _repo_run(tmp_path)
    assert not [f for f in res.findings if f.clause_id.startswith("TT05:")]
    c = counts(res, packs, "T")
    expect = [x for x in packs[1].clauses if "T" in x.applies_to_marks]
    assert c.pending_source == len(expect) == 11
    assert any("chờ đối chiếu nguồn: 11" in line for line in status_lines(c, res.clauses_run))
    md = render_markdown(profile, res, "r", packs, [])
    section = md.split("## Điều khoản chờ đối chiếu nguồn", 1)[1].split("\n## ", 1)[0]
    for x in expect:
        assert x.clause_id in section and x.source_ref in section
    assert "TT05:D8_K1D_COMPONENTS" not in section  # mark T


def test_pending_source_mark_a_counts_k1d(tmp_path):
    _, packs, res = _repo_run(tmp_path, mark="A")
    assert counts(res, packs, "A").pending_source == 11  # K1C (mark T only) out, K1D in


def test_pending_source_zero_when_verified(tmp_path):
    profile = make_fake_dossier(tmp_path / "d")
    packs = load_packs(VERIFIED, BOTH)
    res = run_audit(profile, extract_all(profile), packs)
    assert counts(res, packs, "T").pending_source == 0
    md = render_markdown(profile, res, "r", packs, [])
    section = md.split("## Điều khoản chờ đối chiếu nguồn", 1)[1].split("\n## ", 1)[0]
    assert section.strip().endswith("Không có.") and "TT05:" not in section


def test_banner_mentions_pending_source(tmp_path):
    _, packs, res = _repo_run(tmp_path, approve_internal=False)
    assert res.clauses_run == 0
    first = status_lines(counts(res, packs, "T"), 0)[0]
    assert "11 điều khoản chờ đối chiếu nguồn" in first


def test_banner_when_only_human_clauses_pending_source():
    from hstk.report import Counts, banner

    c = Counts(0, 0, 0, 0, 0, pending_machine=0, pending_human=3, pending_source=3)
    text = banner(c, 0)
    assert text and "3 điều khoản chờ đối chiếu nguồn" in text
    assert banner(Counts(0, 0, 0, 0, 0, pending_human=3), 0) is None


def test_old_pack_only_reports_no_pending_source(tmp_path):
    res = audit_fake(tmp_path)
    packs = load_packs(PRISTINE, ["NOI_BO_WX.json"])
    c = counts(res, packs, "T")
    assert c.pending_source == 0
    assert all("chờ đối chiếu nguồn" not in line for line in status_lines(c, res.clauses_run))


def test_pending_source_ignores_packs_without_the_flag(tmp_path):
    packs = load_packs(PRISTINE, ["NOI_BO_WX.json"])
    packs[0].clauses[0].source_verified = ""
    res = audit_fake(tmp_path)
    assert counts(res, packs, "T").pending_source == 0


def test_report_shows_basis_column_and_source_verified_ratio(tmp_path):
    res, found = _run(tmp_path, lambda p: setattr(p, "industry_code", "20"), with_docs=False)
    profile = load_profile(tmp_path / "d")
    packs = load_packs(VERIFIED, BOTH)
    md = render_markdown(profile, res, "r", packs, [])
    assert "| Mức | Tờ/tài liệu | Điều khoản | Căn cứ | Nội dung | Mã phát hiện |" in md
    assert "nguồn đã đối chiếu 12/12" in md
    assert re.search(r"\| TT05:PL3_INDUSTRY_CODE \| Phụ lục III", md)
    assert [f for f in found if f.clause_id == "TT05:PL3_INDUSTRY_CODE"]


def test_report_ratio_zero_for_pristine_pack(tmp_path):
    profile, packs, res = _repo_run(tmp_path)
    md = render_markdown(profile, res, "r", packs, [])
    assert "nguồn đã đối chiếu 0/12" in md
    row = [line for line in md.splitlines() if line.startswith("| Gói luật | NOI_BO_WX")][0]
    assert "nguồn đã đối chiếu" not in row


def test_internal_pack_findings_have_empty_basis_cell(tmp_path):
    res = audit_fake(tmp_path, retired_term=2)
    profile = load_profile(tmp_path)
    packs = load_packs(PRISTINE, ["NOI_BO_WX.json"])
    for p in packs:
        for c in p.clauses:
            c.approval_status = ApprovalStatus.APPROVED
    md = render_markdown(profile, res, "r", packs, [])
    row = [line for line in md.splitlines() if line.startswith("| MAJOR") or line.startswith("| BLOCKER")
           or line.startswith("| MINOR")][0]
    assert re.match(r"\| \w+ \| [^|]+ \| NOI_BO_WX:\w+ \|  \| ", row)


def test_human_check_accepts_tt05_human_clause(tmp_path):
    _run(tmp_path)
    packs = load_packs(VERIFIED, BOTH)
    c = record_check(tmp_path / "d", "TT05:D16_K1C_NAMES", "DAT", "Người kiểm giả", "Đã xem tên.", packs)
    assert c.clause_id == "TT05:D16_K1C_NAMES"


def test_source_unverified_is_one_shared_predicate():
    from hstk import report, rulepack

    assert report.source_unverified is rulepack.source_unverified
    clause = load_packs(PRISTINE, ["TT05_2026.json"])[0].clauses[0]
    for label, expected in (("", True), ("  ", True), ("CHƯA ĐỐI CHIẾU", True), ("LỆCH BẢN GỐC, x", True),
                            ("Người kiểm, 2026-12-03", False)):
        clause.source_verified = label
        assert rulepack.source_unverified(clause) is expected, label


def test_pure_fragments_have_no_trailing_period():
    codes = [f"{n:02d}" for n in range(1, 20)]
    fragments = [
        *tt05.components_missing([["ĐK:body"], ["TM:body", "TH:body"]], set()),
        *tt05.symbol_problems("XX.00", "charset", allowed=ALLOWED, between_digits=BETWEEN),
        *tt05.symbol_problems("ABCDEFGHIJKLM", "length", max_len=12),
        *tt05.code_structure_problems("98.XY-00.1.", "99", "XX-00"),
        *tt05.text_doc_symbol_problems("99.XX-00.01", ".01", "  ", "BV", check="no_groups", expected_suffix=None),
        *tt05.text_doc_symbol_problems("99.XX-00", "", "  ", "TH", check="suffix", expected_suffix="ĐK"),
        *tt05.industry_code_problems("20", codes)]
    assert len(fragments) >= 8 and not [x for x in fragments if x.endswith(".")]


# ---- the clause texts say what the code does (C1-C6) ---------------------------------------------

def test_code_structure_extended_parts_and_missing_groups_are_reported():
    assert tt05.code_structure_problems("99.XX-00.01.02-3", "99", "XX-00") == []  # the one suffix accepted
    assert tt05.code_structure_problems("99.XX-00", "99", "XX-00")  # at least one số hiệu group is required
    assert tt05.code_structure_problems("99.XX-00.01-2.03", "99", "XX-00")  # extended part «-T.CC-I.SSS»
    assert tt05.code_structure_problems("99.XX-00.01.02-A", "99", "XX-00")  # only «-<chữ số>»


def test_reference_dxf_is_not_a_product_drawing(tmp_path):
    def only_reference(profile):
        assert profile.reference_dirs == ["tham_khao"] and (Path(profile.root) / "tham_khao" / "01_tk.dxf").is_file()
        profile.sheet_dxf_glob, profile.sheet_pdf_glob = "khong_co/*.dxf", "khong_co/*.pdf"

    _, found = _run(tmp_path, only_reference)
    comp = [f for f in found if f.clause_id == K1C]
    assert len(comp) == 1 and "bản vẽ" in comp[0].message


def test_clause_scopes_label_the_readings_of_the_rule_author():
    clauses = {c.clause_id.removeprefix("TT05:"): c.scope for c in load_packs(PRISTINE, ["TT05_2026.json"])[0].clauses}
    label = "cách hiểu của người dựng luật, chờ CEO duyệt"
    k3 = clauses["D17_K3_DOC_SUFFIX"]
    for part in ("(a) trên tờ bìa", "(b) thân tài liệu", "(c) ký hiệu trong đầu trang, chân trang", "(d) ký hiệu khác",
                 "đúng một khoảng trắng thường", "bìa không có ký hiệu nhận ra được thì bị báo", label):
        assert part in k3, part
    k4 = clauses["D17_K4_DRAWING_SET_SYMBOL"]
    assert "ví dụ" in k4 and "không phải câu quy phạm" in k4 and "nhóm số hiệu" in k4
    for gone in ("mã ngành", "ký hiệu sản phẩm", "khoảng trắng", "bìa bộ bản vẽ"):
        assert gone not in k4, gone
    k5a = clauses["D16_K5A_SYMBOL_CHARSET"]
    for part in ("(1) chữ «x» thường", "(2) dấu phẩy, «x» và «×» chỉ", "(3) chữ Đ", "(4) các chữ in hoa có dấu khác", label):
        assert part in k5a, part
    for key in ("D8_K1C_COMPONENTS", "D8_K1D_COMPONENTS"):
        assert label in clauses[key] and "(ký hiệu TH" in clauses[key] and "tệp DXF" in clauses[key], key
    k2 = clauses["D17_K2_CODE_STRUCTURE"]
    for part in ("ít nhất một nhóm số hiệu", "«-<chữ số>»", "«-T.CC-I.SSS»", "chưa được hỗ trợ", label):
        assert part in k2, part
    k2dd = clauses["D17_K2DD_TEXT_DOC_NO_GROUPS"]
    assert "ĐS" in k2dd and "DS" in k2dd and "chưa khai được" in k2dd and "chưa kiểm chúng" in k2dd


def test_k5a_test_cases_include_digit_context_and_nfc():
    k5a = next(c for c in load_packs(PRISTINE, ["TT05_2026.json"])[0].clauses if c.clause_id.endswith("D16_K5A_SYMBOL_CHARSET"))
    names = [tc["name"] for tc in k5a.test_cases]
    assert "test_symbol_digit_context_signs" in names and "test_symbol_problems_nfc" in names
