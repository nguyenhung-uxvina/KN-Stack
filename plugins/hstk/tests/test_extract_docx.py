import zipfile
from pathlib import Path


from hstk.extract import extract_all
from hstk.extract.docx_doc import EXTRACTOR, extract_document

from fake_dossier import make_fake_dossier

_NS = ('xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" '
       'xmlns:mc="http://schemas.openxmlformats.org/markup-compatibility/2006" '
       'xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing" '
       'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
       'xmlns:wps="http://schemas.microsoft.com/office/word/2010/wordprocessingShape" '
       'xmlns:v="urn:schemas-microsoft-com:vml"')


def _entry(profile, doc_type, role):
    return next(e for e in profile.documents if (e.doc_type, e.role) == (doc_type, role))


def _facts(profile, doc_type, role, kind=None):
    facts = extract_document(profile, _entry(profile, doc_type, role))
    return [f for f in facts if kind is None or f.kind == kind]


def _paras(profile, doc_type, role):
    return [f for f in _facts(profile, doc_type, role, "doc_para")]


def _custom(tmp_path, body_xml, parts=None):
    """A profile whose single document is a hand-made .docx with the given w:body XML."""
    profile = make_fake_dossier(tmp_path, with_docs=True)
    path = tmp_path / "tai_lieu" / "dkkt.docx"
    with zipfile.ZipFile(path, "w") as zf:
        zf.writestr("word/document.xml",
                    f'<?xml version="1.0" encoding="UTF-8"?><w:document {_NS}><w:body>{body_xml}</w:body></w:document>')
        for name, xml in (parts or {}).items():
            zf.writestr(name, f'<?xml version="1.0" encoding="UTF-8"?>{xml}')
    return profile, _entry(profile, "ĐK", "body")


def _run(profile, entry):
    return extract_document(profile, entry)


def _p(*runs):
    return "<w:p>" + "".join(runs) + "</w:p>"


def _t(text):
    return f"<w:r><w:t xml:space=\"preserve\">{text}</w:t></w:r>"


def test_body_paragraphs_in_order(tmp_path):
    profile = make_fake_dossier(tmp_path, with_docs=True)
    paras = _paras(profile, "ĐK", "body")
    assert [f.locator.paragraph for f in paras] == [0, 1]
    assert [f.fact_id.split(":")[-1] for f in paras] == ["p00000", "p00001"]
    assert paras[0].value["text"] == "ĐẶC TÍNH KỸ THUẬT"
    assert "99.XX-00 ĐK" in paras[1].value["text"]
    assert all(f.value["part"] == "body" and f.extractor == EXTRACTOR for f in paras)
    assert paras[0].locator.document == "tai_lieu/dkkt.docx"


def test_split_runs_joined(tmp_path):
    profile = make_fake_dossier(tmp_path, with_docs=True)
    symbols = _facts(profile, "ĐK", "cover", "doc_symbol")
    approval = [f for f in symbols if f.value["sep"] == " " and f.locator.paragraph >= 3]
    assert len(approval) == 1
    assert approval[0].value["symbol"] == "99.XX-00 ĐK"
    assert approval[0].value["doc_suffix"] == "ĐK"
    assert approval[0].value["code"] == "99.XX-00" and approval[0].value["groups"] == ""


def test_textbox_read_once(tmp_path):
    profile = make_fake_dossier(tmp_path, with_docs=True)
    for doc_type in ("BV", "ĐK", "TH"):  # BV is an anchor, the others inline
        boxes = [f for f in _paras(profile, doc_type, "cover") if f.value["part"] == "textbox"]
        assert len(boxes) == 1, doc_type
        assert boxes[0].value["text"] == f"99.XX-00 {doc_type}"
        host = [f for f in _paras(profile, doc_type, "cover") if f.value["part"] == "body"][0]
        assert "99.XX-00" not in host.value["text"]  # host text excludes the box
        assert boxes[0].locator.paragraph == host.locator.paragraph + 1


def test_table_cell_text(tmp_path):
    profile = make_fake_dossier(tmp_path, with_docs=True)
    import docx
    path = tmp_path / "tai_lieu" / "tmkt.docx"
    d = docx.Document(str(path))
    d.add_table(rows=1, cols=2).rows[0].cells[1].text = "Cụm 99.XX-00.00.01"
    d.save(str(path))
    facts = _facts(profile, "TH", "body")
    table = [f for f in facts if f.kind == "doc_para" and f.value["part"] == "table"]
    assert [f.value["text"] for f in table if "99.XX" in f.value["text"]] == ["Cụm 99.XX-00.00.01"]
    codes = [f for f in facts if f.kind == "doc_code" and f.locator.paragraph == table[-1].locator.paragraph]
    assert [f.value["code"] for f in codes] == ["99.XX-00.00.01"]
    assert codes[0].fact_id.endswith("#0")


def test_nested_table_walked_in_place(tmp_path):
    inner = "<w:tbl><w:tr><w:tc>" + _p(_t("trong")) + "</w:tc></w:tr></w:tbl>"
    body = _p(_t("đầu")) + "<w:tbl><w:tr><w:tc>" + _p(_t("ô1")) + inner + "</w:tc><w:tc>" + _p(_t("ô2")) \
        + "</w:tc></w:tr></w:tbl>" + _p(_t("cuối"))
    profile, entry = _custom(tmp_path, body)
    got = [(f.value["text"], f.value["part"]) for f in _run(profile, entry) if f.kind == "doc_para"]
    assert got == [("đầu", "body"), ("ô1", "table"), ("trong", "table"), ("ô2", "table"), ("cuối", "body")]


def test_locked_and_corrupt(tmp_path):
    profile = make_fake_dossier(tmp_path, with_docs=True)
    (tmp_path / "tai_lieu" / "~$dkkt.docx").write_bytes(b"lock")
    (tmp_path / "tai_lieu" / "dkkt.docx").write_bytes(b"\x00\x01\x02")
    facts = extract_all(profile)
    docs = [f for f in facts if f.kind.startswith("doc_")]
    assert not [f for f in docs if "~$" in f.fact_id]
    bad = [f for f in docs if f.locator.document == "tai_lieu/dkkt.docx"]
    assert len(bad) == 1 and bad[0].kind == "doc_file" and bad[0].quality == "UNREADABLE"
    assert "BadZipFile" in bad[0].value["error"] and str(tmp_path) not in bad[0].value["error"]
    assert bad[0].value["exists"] is True
    assert [f for f in docs if f.locator.document == "tai_lieu/tmkt.docx" and f.kind == "doc_para"]


def test_missing_docx_and_missing_document_xml(tmp_path):
    profile = make_fake_dossier(tmp_path, with_docs=True)
    (tmp_path / "tai_lieu" / "dkkt.docx").unlink()
    (miss,) = _facts(profile, "ĐK", "body")
    assert miss.quality == "UNREADABLE" and miss.value["error"] == "không thấy tệp" and miss.value["exists"] is False
    with zipfile.ZipFile(tmp_path / "tai_lieu" / "tmkt.docx", "w") as zf:
        zf.writestr("x.txt", "x")
    (bad,) = _facts(profile, "TH", "body")
    assert bad.quality == "UNREADABLE" and "word/document.xml" in bad.value["error"]
    (tmp_path / "tai_lieu" / "tmkt.docx").write_bytes(b"")
    (empty,) = _facts(profile, "TH", "body")
    assert empty.quality == "UNREADABLE"


def test_malformed_xml_unreadable(tmp_path):
    profile, entry = _custom(tmp_path, "<w:p><w:r>")
    (f,) = _run(profile, entry)
    assert f.kind == "doc_file" and f.quality == "UNREADABLE" and "ParseError" in f.value["error"]


def test_doc_file_fact_clean(tmp_path):
    profile = make_fake_dossier(tmp_path, with_docs=True)
    (f,) = _facts(profile, "ĐK", "body", "doc_file")
    assert f.fact_id == "doc_file:tai_lieu/dkkt.docx:ĐK:body" and f.quality == "CLEAN"
    assert f.value == {"doc_type": "ĐK", "role": "body", "docx": "tai_lieu/dkkt.docx", "pdf": None,
                       "pdf_pages": None, "paragraphs": 2, "exists": True, "pdf_exists": None, "pdf_error": None}


def test_missing_pdf_pages_none(tmp_path):
    profile = make_fake_dossier(tmp_path, with_docs=True)
    (f,) = _facts(profile, "ĐK", "body", "doc_file")
    assert f.value["pdf"] is None and f.value["pdf_pages"] is None
    other = tmp_path / "o"
    other.mkdir()
    withpdf = make_fake_dossier(other, with_docs=True, docs_with_pdf=True)
    (g,) = _facts(withpdf, "ĐK", "body", "doc_file")
    assert g.value["pdf_pages"] == 2 and g.value["pdf_exists"] is True
    (other / "tai_lieu" / "dkkt.pdf").unlink()
    (h,) = _facts(withpdf, "ĐK", "body", "doc_file")
    assert h.value["pdf_pages"] is None and h.value["pdf_exists"] is False and h.quality == "CLEAN"
    (other / "tai_lieu" / "dkkt.pdf").write_bytes(b"not a pdf")
    (i,) = _facts(withpdf, "ĐK", "body", "doc_file")
    assert i.value["pdf_pages"] is None and i.value["pdf_exists"] is True


def test_ids_stable_across_folders(tmp_path):
    ids = []
    for name in ("a", "b"):
        folder = tmp_path / name
        folder.mkdir()
        profile = make_fake_dossier(folder, with_docs=True, docs_with_pdf=True)
        ids.append({f.fact_id for f in extract_all(profile) if f.kind.startswith("doc_")})
    assert ids[0] == ids[1] and len(ids[0]) > 10


def test_extract_all_includes_every_document(tmp_path):
    profile = make_fake_dossier(tmp_path, with_docs=True)
    files = [f for f in extract_all(profile) if f.kind == "doc_file"]
    assert len(files) == 5 and all(f.quality == "CLEAN" for f in files)


def test_extract_all_without_documents_has_no_doc_facts(tmp_path):
    profile = make_fake_dossier(tmp_path)
    assert not [f for f in extract_all(profile) if f.kind.startswith("doc_")]


def test_extract_all_wraps_unexpected_error(tmp_path, monkeypatch):
    import hstk.extract as ex
    profile = make_fake_dossier(tmp_path, with_docs=True)

    def boom(profile, entry):
        raise RuntimeError(f"hỏng {tmp_path}")
    monkeypatch.setattr(ex, "extract_document", boom)
    files = [f for f in ex.extract_all(profile) if f.kind == "doc_file"]
    assert len(files) == 5 and all(f.quality == "UNREADABLE" for f in files)
    assert all(str(tmp_path) not in f.value["error"] for f in files)


def test_vml_only_textbox_read(tmp_path):
    vml = ("<w:r><w:pict><v:shape><v:textbox><w:txbxContent>" + _p(_t("99.XX-00 BV"))
           + "</w:txbxContent></v:textbox></v:shape></w:pict></w:r>")
    profile, entry = _custom(tmp_path, _p(_t("bìa"), vml))
    got = [(f.value["text"], f.value["part"]) for f in _run(profile, entry) if f.kind == "doc_para"]
    assert got == [("bìa", "body"), ("99.XX-00 BV", "textbox")]


def test_fallback_not_read(tmp_path):
    ac = ("<w:r><mc:AlternateContent><mc:Choice Requires=\"wps\"><w:drawing><wp:inline><a:graphic><a:graphicData>"
          "<wps:wsp><wps:txbx><w:txbxContent>" + _p(_t("CHOICE")) + "</w:txbxContent></wps:txbx></wps:wsp>"
          "</a:graphicData></a:graphic></wp:inline></w:drawing></mc:Choice><mc:Fallback><w:pict><v:shape>"
          "<v:textbox><w:txbxContent>" + _p(_t("FALLBACK")) + "</w:txbxContent></v:textbox></v:shape></w:pict>"
          "</mc:Fallback></mc:AlternateContent></w:r>")
    profile, entry = _custom(tmp_path, _p(ac))
    texts = [f.value["text"] for f in _run(profile, entry) if f.kind == "doc_para"]
    assert texts == ["CHOICE"]


def test_group_with_two_textboxes_keeps_order(tmp_path):
    def wsp(text):
        return f"<wps:wsp><wps:txbx><w:txbxContent>{_p(_t(text))}</w:txbxContent></wps:txbx></wps:wsp>"
    ac = ("<w:r><mc:AlternateContent><mc:Choice Requires=\"wpg\"><w:drawing><wp:anchor><a:graphic><a:graphicData>"
          f"<wpg:wgp xmlns:wpg=\"http://schemas.microsoft.com/office/word/2010/wordprocessingGroup\">{wsp('MỘT')}"
          f"{wsp('HAI')}</wpg:wgp></a:graphicData></a:graphic></wp:anchor></w:drawing></mc:Choice>"
          "<mc:Fallback><w:pict/></mc:Fallback></mc:AlternateContent></w:r>")
    profile, entry = _custom(tmp_path, _p(_t("chủ"), ac) + _p(_t("sau")))
    got = [(f.locator.paragraph, f.value["text"], f.value["part"]) for f in _run(profile, entry)
           if f.kind == "doc_para"]
    assert got == [(0, "chủ", "body"), (1, "MỘT", "textbox"), (2, "HAI", "textbox"), (3, "sau", "body")]


def test_empty_host_keeps_number(tmp_path):
    box = ("<w:r><w:drawing><wp:inline><a:graphic><a:graphicData><wps:wsp><wps:txbx><w:txbxContent>"
           + _p(_t("trong khung")) + "</w:txbxContent></wps:txbx></wps:wsp></a:graphicData></a:graphic>"
           "</wp:inline></w:drawing></w:r>")
    profile, entry = _custom(tmp_path, _p(box) + _p(_t("sau")))
    got = [(f.locator.paragraph, f.value["text"]) for f in _run(profile, entry) if f.kind == "doc_para"]
    assert got == [(1, "trong khung"), (2, "sau")]
    (file_fact,) = [f for f in _run(profile, entry) if f.kind == "doc_file"]
    assert file_fact.value["paragraphs"] == 3


def test_deleted_text_and_field_code_ignored_inserted_kept(tmp_path):
    body = _p(_t("giữ "), "<w:del><w:r><w:delText>XÓA</w:delText></w:r><w:r><w:t>XÓA2</w:t></w:r></w:del>",
              "<w:ins><w:r><w:t>THÊM</w:t></w:r></w:ins>",
              "<w:r><w:instrText> PAGEREF _Toc1 </w:instrText></w:r>", _t(" 5"))
    profile, entry = _custom(tmp_path, body)
    (para,) = [f for f in _run(profile, entry) if f.kind == "doc_para"]
    assert para.value["text"] == "giữ THÊM 5"


def test_special_characters(tmp_path):
    body = _p(_t("a"), "<w:r><w:tab/></w:r>", _t("b"), "<w:r><w:br/></w:r>", _t("c"), "<w:r><w:cr/></w:r>",
              "<w:r><w:noBreakHyphen/></w:r>", _t("d"), "<w:r><w:softHyphen/></w:r>", _t("e\u00a0f"))
    profile, entry = _custom(tmp_path, body)
    (para,) = [f for f in _run(profile, entry) if f.kind == "doc_para"]
    assert para.value["text"] == "a b c -de f"


def test_header_and_footer_after_body(tmp_path):
    parts = {"word/footer1.xml": f"<w:ftr {_NS}>{_p(_t('chân'))}</w:ftr>",
             "word/header2.xml": f"<w:hdr {_NS}>{_p(_t('đầu 2'))}</w:hdr>",
             "word/header1.xml": f"<w:hdr {_NS}>{_p(_t('đầu 1'))}</w:hdr>"}
    profile, entry = _custom(tmp_path, _p(_t("thân")), parts)
    got = [(f.locator.paragraph, f.value["text"], f.value["part"]) for f in _run(profile, entry)
           if f.kind == "doc_para"]
    assert got == [(0, "thân", "body"), (1, "đầu 1", "header"), (2, "đầu 2", "header"), (3, "chân", "footer")]


def test_nbsp_separator_kept_in_symbol(tmp_path):
    profile, entry = _custom(tmp_path, _p(_t("Mã 99.XX-00.00.01\u00a0TM, xong")))
    (sym,) = [f for f in _run(profile, entry) if f.kind == "doc_symbol"]
    assert sym.value["sep"] == "\u00a0" and sym.value["doc_suffix"] == "TM"
    assert sym.value["code"] == "99.XX-00.00.01" and sym.value["groups"] == ".00.01"
    assert sym.value["symbol"] == "99.XX-00.00.01\u00a0TM"
    (para,) = [f for f in _run(profile, entry) if f.kind == "doc_para"]
    assert "\u00a0" not in para.value["text"]


def test_symbol_rules(tmp_path):
    body = _p(_t("99.XX-00 ĐK và 99.XX-00 TTX và 99.XX-00 ĐS; 98.XX-00 ĐK; 99.XX-00ĐK; 99.XX-00 TT"))
    profile, entry = _custom(tmp_path, body)
    syms = [(f.fact_id.rsplit(":", 1)[-1], f.value["symbol"]) for f in _run(profile, entry)
            if f.kind == "doc_symbol"]
    assert syms == [("p00000#0", "99.XX-00 ĐK"), ("p00000#1", "99.XX-00 ĐS"), ("p00000#2", "99.XX-00 TT")]


def test_symbol_and_code_disabled_when_profile_lacks_values(tmp_path):
    profile, entry = _custom(tmp_path, _p(_t("99.XX-00.00.01 và 99.XX-00 ĐK")))
    for update in ({"product_symbol": ""}, {"industry_code": ""}):
        facts = extract_document(profile.model_copy(update=update), entry)
        assert not [f for f in facts if f.kind == "doc_symbol"]
        assert [f for f in facts if f.kind == "doc_code"]
    facts = extract_document(profile.model_copy(update={"code_regex": ""}), entry)
    assert not [f for f in facts if f.kind == "doc_code"] and [f for f in facts if f.kind == "doc_symbol"]


def test_unicode_normalised(tmp_path):
    import unicodedata
    text = unicodedata.normalize("NFD", "99.XX-00 ĐK")
    profile, entry = _custom(tmp_path, _p(_t(text)))
    (sym,) = [f for f in _run(profile, entry) if f.kind == "doc_symbol"]
    assert unicodedata.is_normalized("NFC", sym.value["symbol"]) and sym.value["doc_suffix"] == "ĐK"


def test_lock_sibling_never_read_even_alone(tmp_path):
    profile = make_fake_dossier(tmp_path, with_docs=True)
    (tmp_path / "bia" / "~$bia_bv.docx").write_bytes(b"x")
    ids = {f.locator.document for f in extract_all(profile) if f.kind.startswith("doc_")}
    assert not any("~$" in d for d in ids)



def test_block_level_content_control_walked(tmp_path):
    body = _p(_t("trước")) + "<w:sdt><w:sdtContent>" + _p(_t("trong sdt")) + "</w:sdtContent></w:sdt>" + _p(_t("sau"))
    profile, entry = _custom(tmp_path, body)
    got = [f.value["text"] for f in _run(profile, entry) if f.kind == "doc_para"]
    assert got == ["trước", "trong sdt", "sau"]


def _texts(profile, entry):
    return [f.value["text"] for f in _run(profile, entry) if f.kind == "doc_para"]


def test_row_level_and_cell_level_content_controls(tmp_path):
    tc = "<w:tc>" + _p(_t("ô A")) + "</w:tc>"
    body = ("<w:tbl><w:sdt><w:sdtContent><w:tr>" + tc + "</w:tr></w:sdtContent></w:sdt>"
            "<w:tr><w:sdt><w:sdtContent><w:tc>" + _p(_t("ô B")) + "</w:tc></w:sdtContent></w:sdt></w:tr>"
            "<w:ins><w:tr><w:tc>" + _p(_t("ô C")) + "</w:tc></w:tr></w:ins></w:tbl>")
    profile, entry = _custom(tmp_path, body)
    got = [(f.value["text"], f.value["part"]) for f in _run(profile, entry) if f.kind == "doc_para"]
    assert got == [("ô A", "table"), ("ô B", "table"), ("ô C", "table")]


def test_unknown_containers_are_transparent(tmp_path):
    body = ("<w:customXml>" + _p(_t("trong customXml")) + "</w:customXml>"
            "<w:smartTag>" + _p(_t("trong smartTag")) + "</w:smartTag>"
            "<w:moveTo>" + _p(_t("chuyển đến")) + "</w:moveTo>"
            "<w:moveFrom>" + _p(_t("chuyển đi")) + "</w:moveFrom>"
            "<w:del>" + _p(_t("đã xóa")) + "</w:del>")
    profile, entry = _custom(tmp_path, body)
    assert _texts(profile, entry) == ["trong customXml", "trong smartTag", "chuyển đến"]


def test_block_level_alternate_content_choice_only(tmp_path):
    body = ("<mc:AlternateContent><mc:Choice Requires=\"wps\">" + _p(_t("CHOICE")) + "</mc:Choice>"
            "<mc:Fallback>" + _p(_t("FALLBACK")) + "</mc:Fallback></mc:AlternateContent>")
    profile, entry = _custom(tmp_path, body)
    assert _texts(profile, entry) == ["CHOICE"]


def test_nested_fallback_skipped(tmp_path):
    body = ("<w:customXml><mc:AlternateContent><mc:Choice Requires=\"x\"><w:customXml>" + _p(_t("tốt"))
            + "</w:customXml></mc:Choice><mc:Fallback><w:customXml><w:customXml>" + _p(_t("xấu"))
            + "</w:customXml></w:customXml></mc:Fallback></mc:AlternateContent></w:customXml>")
    profile, entry = _custom(tmp_path, body)
    assert _texts(profile, entry) == ["tốt"]


def test_property_elements_not_entered(tmp_path):
    body = ("<w:tbl><w:tblPr><w:tblCaption/></w:tblPr><w:tblGrid><w:gridCol/></w:tblGrid><w:tr><w:trPr/>"
            "<w:tc><w:tcPr>" + _p(_t("TCPR")) + "</w:tcPr>" + _p(_t("ô")) + "</w:tc></w:tr></w:tbl>"
            "<w:sectPr>" + _p(_t("SECT")) + "</w:sectPr>")
    profile, entry = _custom(tmp_path, body)
    assert _texts(profile, entry) == ["ô"]


def test_symbol_left_boundary(tmp_path):
    body = "".join(_p(_t(t)) for t in ("199.XX-00 ĐK", "A99.XX-00 TM", "2099.XX-00 ĐK", "(99.XX-00 ĐK)",
                                       "Số:99.XX-00 ĐK", "đ99.XX-00 ĐK"))
    profile, entry = _custom(tmp_path, body)
    got = {f.locator.paragraph: f.value["symbol"] for f in _run(profile, entry) if f.kind == "doc_symbol"}
    assert got == {3: "99.XX-00 ĐK", 4: "99.XX-00 ĐK"}


def test_probe_oserror_never_raises(tmp_path, monkeypatch):
    profile = make_fake_dossier(tmp_path, with_docs=True, docs_with_pdf=True)
    entry = _entry(profile, "ĐK", "body")

    def deny(self):
        raise PermissionError(f"denied {self}")
    monkeypatch.setattr(Path, "is_file", deny)
    (f,) = extract_document(profile, entry)
    assert f.kind == "doc_file" and f.quality == "UNREADABLE" and f.value["exists"] is False
    assert "PermissionError" in f.value["error"] and str(tmp_path) not in f.value["error"]
    from hstk.extract.docx_doc import unreadable_file
    g = unreadable_file(profile, entry, RuntimeError("x"))
    assert g.quality == "UNREADABLE"


def test_unreadable_pdf_has_pdf_error(tmp_path):
    profile = make_fake_dossier(tmp_path, with_docs=True, docs_with_pdf=True)
    (f,) = _facts(profile, "ĐK", "body", "doc_file")
    assert f.value["pdf_error"] is None and f.value["pdf_pages"] == 2
    (tmp_path / "tai_lieu" / "dkkt.pdf").write_bytes(b"not a pdf")
    (g,) = _facts(profile, "ĐK", "body", "doc_file")
    assert g.value["pdf_pages"] is None and g.value["pdf_exists"] is True and g.quality == "CLEAN"
    assert g.value["pdf_error"] and str(tmp_path) not in g.value["pdf_error"]
    (tmp_path / "tai_lieu" / "dkkt.pdf").unlink()
    (h,) = _facts(profile, "ĐK", "body", "doc_file")
    assert h.value["pdf_error"] is None


def test_container_attribution(tmp_path):
    box = ("<w:r><w:drawing><wp:inline><a:graphic><a:graphicData><wps:wsp><wps:txbx><w:txbxContent>"
           + _p(_t("khung đầu trang")) + "</w:txbxContent></wps:txbx></wps:wsp></a:graphicData></a:graphic>"
           "</wp:inline></w:drawing></w:r>")
    parts = {"word/header1.xml": f"<w:hdr {_NS}>{_p(box)}<w:tbl><w:tr><w:tc>{_p(_t('ô đầu'))}</w:tc></w:tr></w:tbl></w:hdr>",
             "word/footer1.xml": f"<w:ftr {_NS}>{_p(_t('chân'))}</w:ftr>"}
    body = _p(_t("thân")) + "<w:tbl><w:tr><w:tc>" + _p(_t("ô thân")) + "</w:tc></w:tr></w:tbl>"
    profile, entry = _custom(tmp_path, body, parts)
    got = [(f.value["text"], f.value["part"], f.value["container"]) for f in _run(profile, entry)
           if f.kind == "doc_para"]
    assert got == [("thân", "body", "body"), ("ô thân", "table", "body"),
                   ("khung đầu trang", "textbox", "header"), ("ô đầu", "header", "header"),
                   ("chân", "footer", "footer")]


def test_container_for_textbox_in_body(tmp_path):
    profile = make_fake_dossier(tmp_path, with_docs=True)
    box = [f for f in _paras(profile, "BV", "cover") if f.value["part"] == "textbox"][0]
    assert box.value["container"] == "body"
