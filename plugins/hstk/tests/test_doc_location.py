"""D1-D3: where a finding in a Word document is, de-duplicated term lists, and the tab character in a symbol."""
import re
from pathlib import Path

import docx
import pytest

from audit_helpers import audit_fake
from fake_dossier import make_fake_dossier
from hstk.contracts import Fact, Locator
from hstk.extract import extract_all
from hstk.rules.common import absent_patterns_in, doc_place, retired_terms_in, snippet

BODY_TH, BODY_DK = "tai_lieu/tmkt.docx", "tai_lieu/dkkt.docx"
COVER_DK = "bia/bia_dk.docx"


def _para(doc, n, text, part="body", container="body"):
    return Fact(fact_id=f"doc_para:{doc}:p{n:05d}", kind="doc_para", locator=Locator(document=doc, paragraph=n),
                value={"doc_type": "ĐK", "role": "body", "text": text, "part": part, "container": container},
                extractor="t@0")


def _edit(profile, rel, fn):
    path = Path(profile.root) / rel
    d = docx.Document(str(path))
    fn(d)
    d.save(str(path))


def _run(tmp_path, packs, mutate):
    """TT05 findings of the fake dossier (with documents) audited with both verified and approved packs."""
    def both(profile):
        profile.mark, profile.active_packs = "T", ["NOI_BO_WX.json", "TT05_2026.json"]
        profile.product_symbol, profile.industry_code = "XX-00", "99"
        mutate(profile)

    res = audit_fake(tmp_path / "d", approve_all=False, mutate=both, with_docs=True, pack_dir=packs,
                     pack_names=["NOI_BO_WX.json", "TT05_2026.json"])
    return [f for f in res.findings if f.clause_id.startswith("TT05:")]


# ---- D1: the shared formatter ------------------------------------------------------------------

def test_snippet_is_centred_on_the_match_and_marks_the_cuts():
    text = "a" * 100 + " KHOP " + "b" * 100
    start = text.index("KHOP")
    got = snippet(text, start, start + 4)
    core = got.strip("…")
    assert got.startswith("…") and got.endswith("…") and "KHOP" in core and len(core) == 60
    assert abs(core.index("KHOP") + 2 - 30) <= 2  # the match sits in the middle of the window


def test_snippet_without_a_match_starts_at_the_paragraph_start():
    assert snippet("x" * 200) == "x" * 60 + "…"
    assert snippet("ngắn thôi") == "ngắn thôi"


def test_snippet_collapses_whitespace_and_cuts_only_the_far_side_near_the_ends():
    text = "đầu   dòng" + chr(10) + chr(9) + "tiếp " + "z" * 100
    got = snippet(text, 0, 3)
    assert got.startswith("đầu dòng tiếp zzz") and got.endswith("…") and not got.startswith("…")
    tail = snippet("w" * 100 + "  cuối", 102, 106)
    assert tail.startswith("…") and not tail.endswith("…") and tail.endswith(" cuối")
    assert "  " not in tail


def test_doc_place_names_file_part_paragraph_and_snippet():
    para = _para("a/b.docx", 3, "Xem tài liệu KHAC trong hồ sơ")
    assert doc_place("a/b.docx", para, 3, "KHAC") == "a/b.docx, thân, đoạn 3 («Xem tài liệu KHAC trong hồ sơ»)"
    assert doc_place("a/b.docx", None, 7, "KHAC") == "a/b.docx, đoạn 7"
    assert doc_place("a/b.docx", para, 3, with_doc=False).startswith("thân, đoạn 3 («")


@pytest.mark.parametrize("part,container,label", [
    ("body", "body", "thân"), ("table", "body", "bảng"), ("textbox", "body", "khung chữ"),
    ("header", "header", "đầu trang"), ("footer", "footer", "chân trang"),
    ("textbox", "header", "khung chữ trong đầu trang"), ("table", "footer", "bảng trong chân trang")])
def test_doc_place_part_labels(part, container, label):
    p = _para("d.docx", 0, "chữ", part, container)
    assert doc_place("d.docx", p, 0) == f"d.docx, {label}, đoạn 0 («chữ»)"


def test_doc_place_centres_on_a_regex_or_a_literal_match_case_insensitively():
    text = "q" * 90 + " Tên Cũ " + "r" * 90
    p = _para("d.docx", 1, text)
    assert "Tên Cũ" in doc_place("d.docx", p, 1, "tên cũ")
    assert "Tên Cũ" in doc_place("d.docx", p, 1, re.compile(r"T\w+ C\w+"))
    assert "đoạn 1 («" + "q" * 60 in doc_place("d.docx", p, 1, "không có trong đoạn")  # not found: paragraph start


def test_every_document_rule_message_names_file_part_paragraph_and_snippet(tmp_path):
    def mutate(profile):
        profile.retired_terms = ["Cum gia"]
        profile.absent_document_patterns = [r"đặc tả phần mềm"]
        _edit(profile, BODY_DK, lambda d: (d.add_paragraph("Còn Cum gia 1 trong đây."),
                                          d.add_paragraph("Xem đặc tả phần mềm."),
                                          d.add_paragraph("Mã 99.XX-00.77.77 chưa có trong cây.")))

    res = audit_fake(tmp_path, with_docs=True, mutate=mutate)
    def messages(rule_id):
        return [f.message for f in res.findings if f.clause_id == f"NOI_BO_WX:{rule_id}"]

    assert any(m.startswith(f"{BODY_DK}, thân, đoạn ") and "«Còn Cum gia 1 trong đây.»" in m
               for m in messages("DOC_RETIRED_TERM_ABSENT"))
    assert any("«Xem đặc tả phần mềm.»" in m for m in messages("DOC_ABSENT_DOC_REF"))
    assert any("«Mã 99.XX-00.77.77 chưa có trong cây.»" in m for m in messages("DOC_CODE_IN_TREE"))


def test_cover_symbol_messages_use_the_shared_location(tmp_path):
    def mutate(profile):
        _edit(profile, COVER_DK, lambda d: d.add_paragraph("99.XX-00 TM"))

    res = audit_fake(tmp_path, with_docs=True, mutate=mutate)
    msg = next(f.message for f in res.findings if f.clause_id == "NOI_BO_WX:COVER_SYMBOL_MATCH_BODY")
    assert COVER_DK in msg and "«99.XX-00 TM»" in msg and "thân, đoạn " in msg


def test_text_doc_symbol_message_says_part_and_snippet(tmp_path, verified_packs):
    def cite(profile):
        _edit(profile, BODY_DK, lambda d: d.add_paragraph("Xem 99.XX-00.01.02 ĐK để biết thêm."))

    found = _run(tmp_path, verified_packs, cite)
    msg = next(f.message for f in found if f.clause_id == "TT05:D17_K2DD_TEXT_DOC_NO_GROUPS")
    assert f"{BODY_DK}, thân, đoạn " in msg and "«Xem 99.XX-00.01.02 ĐK để biết thêm.»" in msg


def test_text_doc_symbol_in_a_footer_says_chan_trang(tmp_path, verified_packs):
    def footer(profile):
        _edit(profile, BODY_DK, lambda d: d.sections[0].footer.paragraphs[0].add_run("99.XX-00 TM"))

    found = _run(tmp_path, verified_packs, footer)
    msg = next(f.message for f in found if f.clause_id == "TT05:D17_K3_DOC_SUFFIX")
    assert f"{BODY_DK}, chân trang, đoạn " in msg and "«99.XX-00 TM»" in msg


def test_report_explains_paragraph_numbers_once(tmp_path, monkeypatch):
    from audit_helpers import approved_pack_dir
    from hstk.cli import main
    from hstk.profile import save_profile

    profile = make_fake_dossier(tmp_path / "d", with_docs=True)
    profile.retired_terms = ["Cum gia"]
    save_profile(profile)
    monkeypatch.setenv("HSTK_PACK_DIR", str(approved_pack_dir(tmp_path)))
    assert main(["audit", profile.root, "--run-id", "n"]) == 0
    text = (Path(profile.root) / "_hstk" / "bao_cao" / "AUDIT_n.md").read_text(encoding="utf-8")
    assert "đoạn n" in text and text.count("đếm từ 0") == 1 and "đoạn rỗng" in text and "ô bảng" in text


def test_report_has_no_paragraph_note_without_document_findings(tmp_path, monkeypatch):
    from audit_helpers import approved_pack_dir
    from hstk.cli import main

    profile = make_fake_dossier(tmp_path / "d", with_docs=True)
    monkeypatch.setenv("HSTK_PACK_DIR", str(approved_pack_dir(tmp_path)))
    assert main(["audit", profile.root, "--run-id", "n"]) == 0
    assert "đếm từ 0" not in (Path(profile.root) / "_hstk" / "bao_cao" / "AUDIT_n.md").read_text(encoding="utf-8")


# ---- D2 -------------------------------------------------------------------------------------------

def test_retired_terms_and_absent_patterns_are_deduplicated_in_order():
    assert retired_terms_in("có Tên A và tên b", ["tên b", "Tên A", "tên b", "tên a", ""]) == ["tên b", "Tên A", "tên a"]
    assert absent_patterns_in("Đặc tả 12", [r"Đặc tả \d+", "tả", r"Đặc tả \d+", "tả", ""]) == [r"Đặc tả \d+", "tả"]


def test_a_term_listed_twice_in_the_profile_gives_one_finding(tmp_path):
    def mutate(profile):
        profile.retired_terms = ["Cum gia", "Cum gia"]

    res = audit_fake(tmp_path, with_docs=True, mutate=mutate)
    retired = [f for f in res.findings if f.clause_id == "NOI_BO_WX:DOC_RETIRED_TERM_ABSENT"]
    once = audit_fake(tmp_path / "x", with_docs=True, mutate=lambda p: setattr(p, "retired_terms", ["Cum gia"]))
    assert retired and len(retired) == len([f for f in once.findings if f.clause_id == "NOI_BO_WX:DOC_RETIRED_TERM_ABSENT"])


# ---- D3: a tab stays a tab -------------------------------------------------------------------------

def _tab_cover(profile):
    def edit(d):
        p = d.add_paragraph()
        p.add_run("Số 99.XX-00")
        p.add_run().add_tab()
        p.add_run("ĐK")
    _edit(profile, COVER_DK, edit)


def test_extractor_keeps_a_tab_in_the_symbol_separator_and_a_break_as_a_space(tmp_path):
    profile = make_fake_dossier(tmp_path, with_docs=True)
    _tab_cover(profile)

    def with_break(d):
        p = d.add_paragraph()
        p.add_run("Số 99.XX-00 ")
        r = p.add_run()
        r.add_break()
        r.add_text("TM")
    _edit(profile, COVER_DK, with_break)
    facts = extract_all(profile)
    syms = [f for f in facts if f.kind == "doc_symbol" and f.locator.document == COVER_DK]
    seps = sorted(f.value["sep"] for f in syms if f.value["doc_suffix"] == "ĐK")
    assert chr(9) in seps  # the tab reached the separator group
    tm = [f for f in syms if f.value["doc_suffix"] == "TM"]
    assert tm and set(tm[0].value["sep"]) == {" "}  # a line break is still read as a space
    paras = [f.value["text"] for f in facts if f.kind == "doc_para" and f.locator.document == COVER_DK]
    assert "Số 99.XX-00 ĐK" in paras and all(chr(9) not in t for t in paras)  # paragraph text stays collapsed


def test_k3_flags_a_tab_between_code_and_document_type(tmp_path, verified_packs):
    found = _run(tmp_path, verified_packs, _tab_cover)
    k3 = [f for f in found if f.clause_id == "TT05:D17_K3_DOC_SUFFIX"]
    assert len(k3) == 1 and "dấu tab" in k3[0].message and COVER_DK in k3[0].message


def test_phase_one_code_and_term_rules_are_unchanged_by_a_tab(tmp_path):
    def mutate(profile):
        profile.retired_terms = ["Cum gia"]
        _edit(profile, BODY_DK, lambda d: d.add_paragraph().add_run("Cum").add_tab())
        _edit(profile, BODY_DK, lambda d: d.paragraphs[-1].add_run("gia 99.XX-00.00.01"))

    res = audit_fake(tmp_path, with_docs=True, mutate=mutate)
    assert [f for f in res.findings if f.clause_id == "NOI_BO_WX:DOC_RETIRED_TERM_ABSENT"]  # «Cum<tab>gia» is «Cum gia»
    assert not [f for f in res.findings if f.clause_id == "NOI_BO_WX:DOC_CODE_IN_TREE"]
