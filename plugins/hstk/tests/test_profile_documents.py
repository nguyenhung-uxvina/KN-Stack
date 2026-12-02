import json
import unicodedata
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

import docx
import pymupdf as fitz
import pytest
from pydantic import ValidationError

from hstk.profile import DocumentEntry, load_profile, profile_problems, save_profile

from fake_dossier import make_fake_dossier


def _entry(**kw):
    base = dict(doc_type="ĐK", role="body", docx="tai_lieu/dkkt.docx")
    base.update(kw)
    return base


def _with_docs(profile, docs):
    return type(profile).model_validate({**profile.model_dump(mode="json"), "documents": docs})


def test_documents_roundtrip(tmp_path):
    profile = make_fake_dossier(tmp_path)
    docs = [_entry(), _entry(doc_type="TH", docx="tai_lieu/tmkt.docx", pdf="tai_lieu/tmkt.pdf"),
            _entry(doc_type="BV", role="cover", docx="bia/bia_bv.docx")]
    profile = _with_docs(profile, docs)
    save_profile(profile)
    loaded = load_profile(tmp_path)
    assert loaded.documents == profile.documents
    assert loaded.documents[0].doc_type == "ĐK"
    assert unicodedata.is_normalized("NFC", loaded.documents[0].doc_type)
    raw = json.loads((tmp_path / "_hstk" / "ho_so.json").read_text(encoding="utf-8"))
    assert raw["documents"][0]["doc_type"] == "ĐK"
    assert loaded.documents[1].pdf == "tai_lieu/tmkt.pdf"


@pytest.mark.parametrize("docs, field", [
    ([_entry(docx="../x.docx")], "docx"),
    ([_entry(docx="tai_lieu/../x.docx")], "docx"),
    ([_entry(docx="/abs/x.docx")], "docx"),
    ([_entry(docx="C:/abs/x.docx")], "docx"),
    ([_entry(docx="tai_lieu/x.doc")], "docx"),
    ([_entry(docx="tai_lieu/*.docx")], "docx"),
    ([_entry(), _entry(docx="tai_lieu/khac.docx")], "documents"),
    ([_entry(doc_type="BV", role="body", docx="bia/bv.docx")], "role"),
])
def test_document_path_rules(tmp_path, docs, field):
    profile = make_fake_dossier(tmp_path)
    with pytest.raises(ValidationError) as exc:
        _with_docs(profile, docs)
    assert field in str(exc.value)


def test_industry_code_rules(tmp_path):
    profile = make_fake_dossier(tmp_path)
    for bad in ("9", "999", "ab"):
        with pytest.raises(ValidationError) as exc:
            type(profile).model_validate({**profile.model_dump(mode="json"), "industry_code": bad})
        assert "industry_code" in str(exc.value)
    ok = type(profile).model_validate({**profile.model_dump(mode="json"), "industry_code": ""})
    assert ok.industry_code == ""


def test_unknown_doc_type_rejected(tmp_path):
    profile = make_fake_dossier(tmp_path)
    with pytest.raises(ValidationError):
        _with_docs(profile, [_entry(doc_type="XX")])


@pytest.mark.parametrize("field, label", [("product_symbol", "ký hiệu sản phẩm"),
                                           ("industry_code", "mã ngành")])
def test_problems_when_docs_without_symbol(tmp_path, field, label):
    profile = make_fake_dossier(tmp_path, with_docs=True)
    assert profile_problems(profile) == []
    broken = profile.model_copy(update={field: ""})
    lines = [p for p in profile_problems(broken) if label in p]
    assert len(lines) == 1 and field in lines[0]
    no_docs = broken.model_copy(update={"documents": []})
    assert not [p for p in profile_problems(no_docs) if label in p]


def test_fake_with_docs_builds_five_files(tmp_path):
    profile = make_fake_dossier(tmp_path / "a", with_docs=True)
    names = ["tai_lieu/dkkt.docx", "tai_lieu/tmkt.docx", "bia/bia_bv.docx", "bia/bia_dk.docx", "bia/bia_th.docx"]
    for rel in names:
        assert docx.Document(str(tmp_path / "a" / rel)).paragraphs
    assert profile.product_symbol == "XX-00" and profile.industry_code == "99"
    assert {(d.doc_type, d.role) for d in profile.documents} == {
        ("BV", "cover"), ("ĐK", "cover"), ("TH", "cover"), ("ĐK", "body"), ("TH", "body")}
    assert all(d.pdf is None for d in profile.documents)
    plain = make_fake_dossier(tmp_path / "b")
    assert not (tmp_path / "b" / "tai_lieu").exists()
    assert plain.documents == [] and plain.product_symbol == ""


def test_fake_doc_content(tmp_path):
    make_fake_dossier(tmp_path, with_docs=True)
    def text(rel):
        d = docx.Document(str(tmp_path / rel))
        return "\n".join(p.text for p in d.paragraphs)
    assert "99.XX-00 ĐK" in text("tai_lieu/dkkt.docx")
    body = text("tai_lieu/tmkt.docx")
    assert "99.XX-00 TH" in body and "99.XX-00.00.01" in body and "Cum gia 1" in body



_NS = {
    "w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main",
    "mc": "http://schemas.openxmlformats.org/markup-compatibility/2006",
    "wp": "http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing",
    "a": "http://schemas.openxmlformats.org/drawingml/2006/main",
    "wps": "http://schemas.microsoft.com/office/word/2010/wordprocessingShape",
    "v": "urn:schemas-microsoft-com:vml",
}
_W = "{%s}" % _NS["w"]
_COVERS = (("bia/bia_bv.docx", "BV", "anchor"), ("bia/bia_dk.docx", "ĐK", "inline"),
           ("bia/bia_th.docx", "TH", None))


def _document_xml(path):
    with zipfile.ZipFile(path) as z:
        return ET.fromstring(z.read("word/document.xml"))


def _joined(el):
    return "".join(t.text or "" for t in el.iter(_W + "t"))


@pytest.mark.parametrize("rel, sym, kind", _COVERS)
def test_cover_symbol_in_both_text_boxes_and_approval_paragraph(tmp_path, rel, sym, kind):
    make_fake_dossier(tmp_path, with_docs=True)
    code = f"99.XX-00 {sym}"
    root = _document_xml(tmp_path / rel)
    choice = [b for b in root.findall(".//mc:Choice//w:txbxContent", _NS) if code in _joined(b)]
    fallback = [b for b in root.findall(".//mc:Fallback//w:txbxContent", _NS) if code in _joined(b)]
    assert len(choice) == 1 and len(fallback) == 1
    in_box = {id(p) for box in root.iter(_W + "txbxContent") for p in box.iter(_W + "p")}
    outside = [para for para in root.iter(_W + "p") if id(para) not in in_box
               and code in "".join(t.text or "" for r in para.findall(_W + "r") for t in r.findall(_W + "t"))]
    assert len(outside) == 1 and len(outside[0].findall(_W + "r")) == 3
    # python-docx does not see the text-box text: only the approval paragraph carries the code
    doc = docx.Document(str(tmp_path / rel))
    assert [p.text for p in doc.paragraphs].count(code) == 1


@pytest.mark.parametrize("rel, sym, kind", _COVERS)
def test_cover_text_box_has_real_word_nesting(tmp_path, rel, sym, kind):
    make_fake_dossier(tmp_path, with_docs=True)
    root = _document_xml(tmp_path / rel)
    assert root.get("{%s}Ignorable" % _NS["mc"])
    choice = root.find(".//mc:AlternateContent/mc:Choice", _NS)
    assert choice.get("Requires") == "wps"
    drawing = choice.find("w:drawing", _NS)
    holder = drawing.find("wp:anchor", _NS) if kind == "anchor" else drawing.find("wp:inline", _NS)
    if kind is None:
        holder = drawing.find("wp:anchor", _NS)
        if holder is None:
            holder = drawing.find("wp:inline", _NS)
    assert holder is not None
    assert holder.find("wp:extent", _NS) is not None and holder.find("wp:docPr", _NS) is not None
    assert holder.find("wp:cNvGraphicFramePr", _NS) is not None
    if holder.tag.endswith("}anchor"):
        for child in ("simplePos", "positionH", "positionV", "wrapNone"):
            assert holder.find(f"wp:{child}", _NS) is not None, child
    gdata = holder.find("a:graphic/a:graphicData", _NS)
    assert gdata.get("uri") == _NS["wps"]
    wsp = gdata.find("wps:wsp", _NS)
    for child in ("cNvSpPr", "spPr", "txbx/w:txbxContent", "bodyPr"):
        assert wsp.find(child.replace("txbx/", "wps:txbx/") if "/" in child else f"wps:{child}", _NS) is not None, child
    fb = root.find(".//mc:AlternateContent/mc:Fallback", _NS)
    assert fb.find("w:pict/v:shape/v:textbox/w:txbxContent", _NS) is not None


def test_docs_with_pdf_requires_docs(tmp_path):
    with pytest.raises(ValueError):
        make_fake_dossier(tmp_path, docs_with_pdf=True)


def test_docs_with_pdf(tmp_path):
    profile = make_fake_dossier(tmp_path, with_docs=True, docs_with_pdf=True)
    body = next(d for d in profile.documents if (d.doc_type, d.role) == ("ĐK", "body"))
    assert body.pdf
    with fitz.open(tmp_path / body.pdf) as pdf:
        assert pdf.page_count == 2
    assert [d.pdf for d in profile.documents if d is not body] == [None] * 4
    assert load_profile(tmp_path).documents == profile.documents


def test_entry_model_direct():
    with pytest.raises(ValidationError):
        DocumentEntry(doc_type="BV", role="body", docx="a.docx")


def test_same_docx_twice_rejected_case_insensitive(tmp_path):
    profile = make_fake_dossier(tmp_path)
    docs = [_entry(), _entry(doc_type="TH", docx="Tai_Lieu/DKKT.docx")]
    with pytest.raises(ValidationError) as err:
        _with_docs(profile, docs)
    assert "documents" in str(err.value) and "docx" in str(err.value)


# ---- B2: Word files nobody declared are listed, never silently ignored ---------------------------

def _undeclared_dossier(tmp_path):
    import docx

    from fake_dossier import make_fake_dossier

    profile = make_fake_dossier(tmp_path / "d", with_docs=True)
    root = Path(profile.root)
    for rel in ("tai_lieu/chua_khai.docx", "phu/loai.DOCX", "_hstk/nhap.docx", "tai_lieu/~$dkkt.docx"):
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        docx.Document().save(root / rel)
    (root / "tai_lieu" / "ghi_chu.txt").write_text("x", encoding="utf-8")
    return profile


def test_undeclared_word_files_lists_only_undeclared_docx(tmp_path):
    from hstk.profile import undeclared_word_files

    profile = _undeclared_dossier(tmp_path)
    assert undeclared_word_files(profile) == ["phu/loai.DOCX", "tai_lieu/chua_khai.docx"]
    assert undeclared_word_files(make_dossier_without_docs(tmp_path / "e")) == []


def make_dossier_without_docs(root):
    from fake_dossier import make_fake_dossier

    return make_fake_dossier(root)


def test_init_prints_undeclared_word_files(tmp_path, capsys):
    from hstk.cli import main

    profile = _undeclared_dossier(tmp_path)
    (Path(profile.root) / "_hstk" / "ho_so.json").unlink()
    assert main(["init", profile.root]) == 0
    out = capsys.readouterr().out
    assert "Tệp Word chưa khai trong bản khai (không được kiểm)" in out
    assert "- tai_lieu/chua_khai.docx" in out and "- phu/loai.DOCX" in out
    assert "nhap.docx" not in out and "~$" not in out


def test_audit_report_lists_undeclared_word_files_and_unread_parts(tmp_path, monkeypatch):
    from audit_helpers import approved_pack_dir
    from hstk.cli import main
    from hstk.profile import save_profile

    profile = _undeclared_dossier(tmp_path)
    save_profile(profile)
    monkeypatch.setenv("HSTK_PACK_DIR", str(approved_pack_dir(tmp_path)))
    assert main(["audit", profile.root, "--run-id", "u"]) == 0
    text = (Path(profile.root) / "_hstk" / "bao_cao" / "AUDIT_u.md").read_text(encoding="utf-8")
    section = text[text.index("## Tệp Word chưa khai trong bản khai (không được kiểm)"):]
    section = section[: section.find(chr(10) + "## ", 5)]
    assert "- tai_lieu/chua_khai.docx" in section and "- phu/loai.DOCX" in section
    assert "footnote" in section and "endnote" in section and "comment" in section and "SmartArt" in section
    assert text.count("SmartArt") == 1  # said once
    assert str(tmp_path) not in text


# ---- E1: the PDF path is validated like the docx path --------------------------------------------

@pytest.mark.parametrize("bad", ["/etc/x.pdf", chr(92) + "may" + chr(92) + "x.pdf", "C:/x.pdf", "../x.pdf",
                                 "a/../../x.pdf", "a" + chr(92) + ".." + chr(92) + "x.pdf"])
def test_pdf_path_must_be_relative_without_parent_steps(bad):
    with pytest.raises(ValidationError, match="pdf:"):
        DocumentEntry(doc_type="ĐK", role="body", docx="a.docx", pdf=bad)


@pytest.mark.parametrize("good", [None, "", "tai_lieu/dkkt.pdf", "dkkt.pdf", "a..b/x.pdf"])
def test_pdf_path_good_values_are_accepted(good):
    assert DocumentEntry(doc_type="ĐK", role="body", docx="a.docx", pdf=good).pdf == good
