"""Task 4: internal rules for text documents (DOC_*, COVER_SYMBOL_MATCH_BODY)."""
from pathlib import Path

import docx

from audit_helpers import audit_fake
from fake_dossier import _textbox_run
from hstk.extract import extract_all

DOC_CLAUSES = {f"NOI_BO_WX:{r}" for r in (
    "DOC_READABLE", "DOC_CODE_IN_TREE", "DOC_RETIRED_TERM_ABSENT", "DOC_ABSENT_DOC_REF",
    "COVER_SYMBOL_MATCH_BODY")}
NBSP = chr(0xA0)
BODY_TH, BODY_DK = "tai_lieu/tmkt.docx", "tai_lieu/dkkt.docx"
COVER_BV, COVER_DK, COVER_TH = "bia/bia_bv.docx", "bia/bia_dk.docx", "bia/bia_th.docx"


def _edit(profile, rel, fn):
    path = Path(profile.root) / rel
    d = docx.Document(str(path))
    fn(d)
    d.save(str(path))


def _set_para(d, startswith, new_text):
    """Replace the text of the first body paragraph starting with `startswith` (all runs collapse into one)."""
    for p in d.paragraphs:
        if p.text.startswith(startswith):
            for r in p.runs[1:]:
                r._r.getparent().remove(r._r)
            p.runs[0].text = new_text
            return
    raise AssertionError(f"không thấy đoạn bắt đầu bằng {startswith!r}")


def _approval_symbol(new_text):
    return lambda d: _set_para(d, "99.XX", new_text)


def _clause_findings(res, clause_id):
    return [f for f in res.findings if f.clause_id == clause_id]


def _only(res, rule_id, docname=None, whole_file=False):
    """Exactly one finding in the whole audit, of the given rule; returns it."""
    assert [f.clause_id for f in res.findings] == [f"NOI_BO_WX:{rule_id}"], [f.message for f in res.findings]
    f = res.findings[0]
    if docname is not None:
        assert docname in {loc.document for loc in f.locators}
    if not whole_file and rule_id != "DOC_READABLE":  # a whole-file finding has no paragraph
        assert f.locators and all(loc.document and loc.paragraph is not None for loc in f.locators)
    return f


def test_clean_docs_no_findings(tmp_path):
    base = audit_fake(tmp_path / "a")
    res = audit_fake(tmp_path / "b", with_docs=True)
    assert res.findings == []
    assert res.clauses_run == base.clauses_run + 5


def test_no_documents_skips_doc_rules(tmp_path):
    res = audit_fake(tmp_path, retired_term=2)
    assert not [f for f in res.findings if f.clause_id in DOC_CLAUSES]
    assert res.clauses_run == 16  # phase-1 count on the fake dossier (the DWG clause is skipped)


# ---- DOC_READABLE -----------------------------------------------------------------

def test_doc_unreadable_flagged(tmp_path):
    def mutate(profile):
        (Path(profile.root) / BODY_TH).write_bytes(b"day khong phai tep docx")

    res = audit_fake(tmp_path, with_docs=True, mutate=mutate)
    f = _only(res, "DOC_READABLE", BODY_TH)
    assert BODY_TH in f.message
    assert str(tmp_path) not in f.message  # the scrubbed error carries no absolute path


def test_doc_missing_file_flagged(tmp_path):
    res = audit_fake(tmp_path, with_docs=True, mutate=lambda p: (Path(p.root) / BODY_DK).unlink())
    _only(res, "DOC_READABLE", BODY_DK)


def test_doc_declared_pdf_missing_flagged(tmp_path):
    res = audit_fake(tmp_path, with_docs=True, docs_with_pdf=True,
                     mutate=lambda p: (Path(p.root) / "tai_lieu/dkkt.pdf").unlink())
    f = _only(res, "DOC_READABLE", BODY_DK)
    assert "pdf" in f.message.lower()


def test_doc_pdf_corrupt_flagged(tmp_path):
    def mutate(profile):
        (Path(profile.root) / "tai_lieu/dkkt.pdf").write_bytes(b"khong phai pdf")

    res = audit_fake(tmp_path, with_docs=True, docs_with_pdf=True, mutate=mutate)
    _only(res, "DOC_READABLE", BODY_DK)


def test_doc_pdf_declared_and_present_is_clean(tmp_path):
    assert audit_fake(tmp_path, with_docs=True, docs_with_pdf=True).findings == []


# ---- DOC_CODE_IN_TREE -------------------------------------------------------------

def _add_para(rel, text):
    return lambda profile: _edit(profile, rel, lambda d: d.add_paragraph(text))


def test_doc_code_unknown_flagged(tmp_path):
    res = audit_fake(tmp_path, with_docs=True, mutate=_add_para(BODY_TH, "Xem thêm 99.XX-00.00.77."))
    f = _only(res, "DOC_CODE_IN_TREE", BODY_TH)
    assert "99.XX-00.00.77" in f.message and "đoạn" in f.message and "Xem thêm" in f.message


def test_doc_code_variant_suffix_accepted(tmp_path):
    def mutate(profile):
        profile.code_regex = r"99\.XX-\d\d\.\d\d\.\d\d(?:-\d+)?"
        _edit(profile, BODY_TH, lambda d: d.add_paragraph("Biến thể 99.XX-00.00.01-2 của cụm."))

    assert audit_fake(tmp_path, with_docs=True, mutate=mutate).findings == []


def test_doc_code_unknown_variant_flagged(tmp_path):
    def mutate(profile):
        profile.code_regex = r"99\.XX-\d\d\.\d\d\.\d\d(?:-\d+)?"
        _edit(profile, BODY_TH, lambda d: d.add_paragraph("Biến thể 99.XX-00.00.77-2 của cụm."))

    res = audit_fake(tmp_path, with_docs=True, mutate=mutate)
    f = _only(res, "DOC_CODE_IN_TREE", BODY_TH)
    assert "99.XX-00.00.77-2" in f.message


# ---- DOC_RETIRED_TERM_ABSENT ------------------------------------------------------

def test_retired_term_in_table_cell(tmp_path):
    def add_table(d):
        t = d.add_table(rows=1, cols=2)
        t.cell(0, 0).text = "Tên cụm"
        t.cell(0, 1).text = "Giá cũ (gia cu)"  # lower case: compared case-insensitively

    res = audit_fake(tmp_path, with_docs=True, mutate=lambda p: _edit(p, BODY_TH, add_table))
    f = _only(res, "DOC_RETIRED_TERM_ABSENT", BODY_TH)
    assert "GIA CU" in f.message and "đoạn" in f.message and "Tên cụm" not in f.message


def test_retired_term_in_textbox_and_footer(tmp_path):
    def mutate(profile):
        def edit(d):
            d.add_paragraph("Hộp chữ:")._p.append(_textbox_run("Nhãn GIA CU trong hộp", "inline", 7))
            d.sections[0].footer.paragraphs[0].text = "Chân trang GIA CU"
        _edit(profile, BODY_TH, edit)

    res = audit_fake(tmp_path, with_docs=True, mutate=mutate)
    found = _clause_findings(res, "NOI_BO_WX:DOC_RETIRED_TERM_ABSENT")
    assert len(found) == 2 and len(res.findings) == 2
    assert {"Nhãn GIA CU" in f.message or "Chân trang" in f.message for f in found} == {True}
    assert any("Nhãn" in f.message for f in found) and any("Chân trang" in f.message for f in found)


def test_retired_term_message_snippet_is_sixty_characters_centred_on_the_match(tmp_path):
    long_text = "Đoạn dài " + "x" * 80 + " GIA CU"
    res = audit_fake(tmp_path, with_docs=True, mutate=_add_para(BODY_TH, long_text))
    f = _only(res, "DOC_RETIRED_TERM_ABSENT", BODY_TH)
    snippet = f.message.split("«", 1)[1].split("»", 1)[0]  # the first quoted part is the snippet
    assert snippet.startswith("…") and "GIA CU" in snippet and len(snippet.strip("…")) == 60
    assert "Đoạn dài" not in snippet  # the start of the paragraph is cut: the window follows the match
    assert ", thân, đoạn " in f.message
    # a match near the start keeps the paragraph start and cuts the far side
    res = audit_fake(tmp_path / "b", with_docs=True, mutate=_add_para(BODY_TH, "GIA CU " + "x" * 80))
    g = _only(res, "DOC_RETIRED_TERM_ABSENT", BODY_TH)
    assert "(«GIA CU " + "x" * 53 + "…»)" in g.message


# ---- DOC_ABSENT_DOC_REF -----------------------------------------------------------

def test_absent_doc_ref_flagged(tmp_path):
    res = audit_fake(tmp_path, with_docs=True, mutate=_add_para(BODY_DK, "Chi tiết: xem đặc tả phần mềm."))
    f = _only(res, "DOC_ABSENT_DOC_REF", BODY_DK)
    assert "đặc tả phần mềm" in f.message and "đoạn" in f.message


# ---- COVER_SYMBOL_MATCH_BODY ------------------------------------------------------

def test_cover_symbol_differs_from_body_flagged(tmp_path):
    """The brief's mutation: the TH body carries 99.XX-00.00.77; the code is also outside the tree."""
    def mutate(profile):
        _edit(profile, BODY_TH, lambda d: _set_para(d, "Ký hiệu", "Ký hiệu: 99.XX-00.00.77 TH"))

    res = audit_fake(tmp_path, with_docs=True, mutate=mutate)
    assert {f.clause_id for f in res.findings} == {
        "NOI_BO_WX:COVER_SYMBOL_MATCH_BODY", "NOI_BO_WX:DOC_CODE_IN_TREE"}
    cover = _clause_findings(res, "NOI_BO_WX:COVER_SYMBOL_MATCH_BODY")
    assert len(cover) == 1 and COVER_TH in {loc.document for loc in cover[0].locators}
    assert "99.XX-00.00.77" in cover[0].message and "99.XX-00" in cover[0].message
    assert len(_clause_findings(res, "NOI_BO_WX:DOC_CODE_IN_TREE")) == 1


def test_cover_symbol_differs_from_body_alone(tmp_path):
    def mutate(profile):
        _edit(profile, BODY_TH, lambda d: _set_para(d, "Ký hiệu", "Ký hiệu: 99.XX-00.05 TH"))

    res = audit_fake(tmp_path, with_docs=True, mutate=mutate)
    f = _only(res, "COVER_SYMBOL_MATCH_BODY", COVER_TH)
    assert "99.XX-00.05" in f.message and "99.XX-00" in f.message


def test_cover_approval_page_disagrees_with_frame_dk(tmp_path):
    res = audit_fake(tmp_path, with_docs=True,
                     mutate=lambda p: _edit(p, COVER_DK, _approval_symbol("99.XX-00.00 ĐK")))
    f = _only(res, "COVER_SYMBOL_MATCH_BODY", COVER_DK)
    assert "99.XX-00.00" in f.message and "99.XX-00 " in f.message


def test_cover_two_symbols_disagree(tmp_path):
    res = audit_fake(tmp_path, with_docs=True,
                     mutate=lambda p: _edit(p, COVER_BV, _approval_symbol("99.XX-00.00 BV")))
    f = _only(res, "COVER_SYMBOL_MATCH_BODY", COVER_BV)
    assert "99.XX-00 BV" in f.message and "99.XX-00.00 BV" in f.message
    assert f.message.count("đoạn") >= 2  # both distinct symbols are listed with their paragraph


def test_cover_without_symbol_flagged(tmp_path):
    def mutate(profile):
        d = docx.Document()
        d.add_paragraph("BỘ BẢN VẼ")
        d.save(str(Path(profile.root) / COVER_BV))

    res = audit_fake(tmp_path, with_docs=True, mutate=mutate)
    f = _only(res, "COVER_SYMBOL_MATCH_BODY", COVER_BV, whole_file=True)
    assert "bìa không ghi mã hiệu" in f.message and COVER_BV in f.message


def test_cover_without_body_checked_for_consistency_only(tmp_path):
    # BV has no declared body: a clean BV cover raises nothing (covered by test_clean_docs_no_findings) and a
    # BV cover whose only symbol is odd is not compared to anything.
    def mutate(profile):
        d = docx.Document()
        d.add_paragraph("BỘ BẢN VẼ 99.XX-00.00 BV")
        d.save(str(Path(profile.root) / COVER_BV))

    assert audit_fake(tmp_path, with_docs=True, mutate=mutate).findings == []


def test_cover_body_without_own_symbol(tmp_path):
    def mutate(profile):
        _edit(profile, BODY_TH, lambda d: _set_para(d, "Ký hiệu", "Ký hiệu: chưa có"))

    res = audit_fake(tmp_path, with_docs=True, mutate=mutate)
    f = _only(res, "COVER_SYMBOL_MATCH_BODY", COVER_TH)
    assert "thân không ghi ký hiệu của chính nó" in f.message


def test_cover_body_comparison_ignores_nbsp_separator(tmp_path):
    def mutate(profile):
        _edit(profile, COVER_DK, _approval_symbol("99.XX-00" + NBSP + "ĐK"))
        seps = {f.value["sep"] for f in extract_all(profile)
                if f.kind == "doc_symbol" and f.locator.document == COVER_DK}
        assert NBSP in seps  # the fixture really exercises the non-breaking separator

    assert audit_fake(tmp_path, with_docs=True, mutate=mutate).findings == []


def test_unreadable_body_does_not_raise_cover_rule(tmp_path):
    res = audit_fake(tmp_path, with_docs=True,
                     mutate=lambda p: (Path(p.root) / BODY_TH).write_bytes(b"rac"))
    assert {f.clause_id for f in res.findings} == {"NOI_BO_WX:DOC_READABLE"}


def test_unreadable_cover_does_not_raise_cover_rule(tmp_path):
    res = audit_fake(tmp_path, with_docs=True,
                     mutate=lambda p: (Path(p.root) / COVER_DK).write_bytes(b"rac"))
    assert {f.clause_id for f in res.findings} == {"NOI_BO_WX:DOC_READABLE"}
