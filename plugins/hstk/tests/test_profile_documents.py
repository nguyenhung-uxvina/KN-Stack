import json
import unicodedata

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
    for rel, sym in (("bia/bia_bv.docx", "BV"), ("bia/bia_dk.docx", "ĐK"), ("bia/bia_th.docx", "TH")):
        d = docx.Document(str(tmp_path / rel))
        xml = d.element.xml
        assert "mc:AlternateContent" in xml and "mc:Choice" in xml and "mc:Fallback" in xml
        assert xml.count("w:txbxContent") >= 4  # open+close in Choice and in Fallback
        assert f"99.XX-0 0 {sym}".replace(" ", "") not in text(rel)  # not split in plain text order only
        # approval paragraph: one paragraph, code split across three runs
        paras = [p for p in d.paragraphs if f"99.XX-00 {sym}" in p.text]
        assert len(paras) == 1 and len(paras[0].runs) == 3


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
