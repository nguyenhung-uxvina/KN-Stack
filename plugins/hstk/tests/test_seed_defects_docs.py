"""Task 8: seeding text-document defects (doc_retired_term, cover_symbol) into a copy of the fake dossier."""
import base64
import hashlib
import importlib.util
import json
import sys
import zipfile
from collections import Counter
from pathlib import Path

import docx
import pytest
from audit_helpers import approved_pack_dir
from fake_dossier import make_fake_dossier

import hstk.rules  # noqa: F401 - registers the rules
from hstk.engine import run_audit
from hstk.extract import extract_all
from hstk.extract.docx_doc import extract_document, read_paragraphs
from hstk.profile import load_profile, save_profile
from hstk.rulepack import load_packs

_TOOL = Path(__file__).resolve().parents[1] / "tools" / "seed_defects.py"
_spec = importlib.util.spec_from_file_location("seed_defects_docs", _TOOL)
sd = importlib.util.module_from_spec(_spec)
sys.modules["seed_defects_docs"] = sd
_spec.loader.exec_module(sd)

BOTH = ["NOI_BO_WX.json", "TT05_2026.json"]
BODY_DK, COVER_DK = "tai_lieu/dkkt.docx", "bia/bia_dk.docx"
RETIRED = {"type": "doc_retired_term", "doc_type": "ĐK", "role": "body", "term": "GIA CU"}
COVER = {"type": "cover_symbol", "doc_type": "ĐK", "old": "99.XX-00 ĐK", "new": "99.XX-00 ĐS"}
NBSP = chr(0xA0)
PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR4nGP4z8DwHwAFAAH/q842iQAAAABJRU5ErkJggg==")


def _sha(root: Path) -> dict[str, str]:
    return {p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(root.rglob("*")) if p.is_file()}


def _src(tmp_path, both=False, prepare=None) -> Path:
    src = tmp_path / "src"
    profile = make_fake_dossier(src, with_docs=True)
    profile.mark = "T"
    if both:
        profile.active_packs = list(BOTH)
    save_profile(profile)
    if prepare:
        prepare(src)
    return src


def _fail_keys(root: Path, pack_dir: Path) -> Counter:
    profile = load_profile(root)
    res = run_audit(profile, extract_all(profile), load_packs(pack_dir, profile.active_packs))
    return Counter((f.clause_id, f.locators[0].sheet, f.locators[0].document)
                   for f in res.findings if f.result.value == "FAIL")


def _expected_keys(items) -> Counter:
    return Counter((e["clause_id"], e["sheet"], e["document"]) for it in items for e in it["expected"])


def _para_no(root: Path, rel: str, needle: str, **value) -> int:
    profile = load_profile(root)
    entry = next(e for e in profile.documents if e.docx == rel)
    for f in extract_document(profile, entry):
        if f.kind == "doc_para" and needle in f.value["text"] and all(f.value[k] == v for k, v in value.items()):
            return f.locator.paragraph
    raise AssertionError(f"no paragraph with {needle!r}")


def _retired(root, needle="Ký hiệu", **value):
    return {**RETIRED, "paragraph": _para_no(root, BODY_DK, needle, **value)}


def test_clean_fake_has_no_fail_with_both_packs(tmp_path, verified_packs):
    src = _src(tmp_path, both=True)
    assert _fail_keys(src, verified_packs) == Counter()


def test_seed_doc_retired_term_detected(tmp_path):
    src = _src(tmp_path)
    spec = _retired(src)
    before = _sha(src)
    items = sd.seed(src, tmp_path / "dst", [spec])
    assert _sha(src) == before
    assert items[0]["expected"] == [
        {"clause_id": "NOI_BO_WX:DOC_RETIRED_TERM_ABSENT", "sheet": None, "document": BODY_DK}]
    got = _fail_keys(tmp_path / "dst", approved_pack_dir(tmp_path))
    assert got == _expected_keys(items) and sum(got.values()) == 1
    written = json.loads((tmp_path / "dst" / "_hstk" / "cay_loi_ky_vong.json").read_text(encoding="utf-8"))
    assert written == {"notes": [], "items": items}
    assert "Ký hiệu: 99.XX-00 ĐK (GIA CU)" in [p.text for p in docx.Document(str(tmp_path / "dst" / BODY_DK)).paragraphs]


def _table_and_footer(src: Path) -> None:
    path = src / BODY_DK
    doc = docx.Document(str(path))
    doc.add_table(rows=1, cols=2).cell(0, 1).text = "Ô bảng"
    doc.sections[0].footer.is_linked_to_previous = False
    doc.sections[0].footer.paragraphs[0].text = "Chân trang"
    doc.save(str(path))


@pytest.mark.parametrize("needle, value", [("Ô bảng", {"part": "table"}), ("Chân trang", {"container": "footer"})])
def test_seed_doc_retired_term_in_table_cell_and_footer(tmp_path, needle, value):
    src = _src(tmp_path, prepare=_table_and_footer)
    spec = _retired(src, needle=needle, **value)
    items = sd.seed(src, tmp_path / "dst", [spec])
    got = _fail_keys(tmp_path / "dst", approved_pack_dir(tmp_path))
    assert got == _expected_keys(items) == Counter({("NOI_BO_WX:DOC_RETIRED_TERM_ABSENT", None, BODY_DK): 1})
    profile = load_profile(tmp_path / "dst")
    entry = next(e for e in profile.documents if e.docx == BODY_DK)
    hit = [f for f in extract_document(profile, entry) if f.kind == "doc_para" and "GIA CU" in f.value["text"]]
    assert [f.locator.paragraph for f in hit] == [spec["paragraph"]] and needle in hit[0].value["text"]


def test_seed_cover_symbol_detected(tmp_path):
    src = _src(tmp_path)
    before = _sha(src)
    items = sd.seed(src, tmp_path / "dst", [COVER])
    assert _sha(src) == before
    # only NOI_BO_WX is active: no TT05 expectation is listed even though the suffix is wrong
    assert items[0]["expected"] == [{"clause_id": "NOI_BO_WX:COVER_SYMBOL_MATCH_BODY", "sheet": None, "document": COVER_DK}]
    got = _fail_keys(tmp_path / "dst", approved_pack_dir(tmp_path))
    assert got == _expected_keys(items) and sum(got.values()) == 1


def test_seed_cover_symbol_with_both_packs(tmp_path, verified_packs):
    src = _src(tmp_path, both=True)
    items = sd.seed(src, tmp_path / "dst", [{**COVER, "new": "99.XX-00 TM"}])
    assert sorted(e["clause_id"] for e in items[0]["expected"]) == [
        "NOI_BO_WX:COVER_SYMBOL_MATCH_BODY", "TT05:D17_K3_DOC_SUFFIX"]
    got = _fail_keys(tmp_path / "dst", verified_packs)
    assert got == _expected_keys(items) and sum(got.values()) == 2


def test_seed_cover_symbol_groups_and_unknown_code_with_both_packs(tmp_path, verified_packs):
    src = _src(tmp_path, both=True)
    items = sd.seed(src, tmp_path / "dst", [{**COVER, "new": "99.XX-00.09.09 ĐK"}])
    assert sorted(e["clause_id"] for e in items[0]["expected"]) == [
        "NOI_BO_WX:COVER_SYMBOL_MATCH_BODY", "NOI_BO_WX:DOC_CODE_IN_TREE", "TT05:D17_K2DD_TEXT_DOC_NO_GROUPS"]
    got = _fail_keys(tmp_path / "dst", verified_packs)
    assert got == _expected_keys(items) and sum(got.values()) == 3


def test_seed_cover_symbol_one_expected_item_per_problem(tmp_path, verified_packs):
    src = _src(tmp_path, both=True)
    items = sd.seed(src, tmp_path / "dst", [{**COVER, "new": "99.XX-00" + NBSP + "TM"}])
    got = _fail_keys(tmp_path / "dst", verified_packs)
    assert got == _expected_keys(items)
    assert got[("TT05:D17_K3_DOC_SUFFIX", None, COVER_DK)] == 2  # wrong suffix and non-breaking space


def test_seed_cover_symbol_split_runs(tmp_path):
    src = _src(tmp_path)
    split = [p for p in docx.Document(str(src / COVER_DK)).paragraphs if "ĐK" in p.text and len(p.runs) == 3]
    assert len(split) == 1  # the approval page holds the symbol cut across 3 runs
    sd.seed(src, tmp_path / "dst", [COVER])
    paragraphs = [p.text for p in docx.Document(str(tmp_path / "dst" / COVER_DK)).paragraphs]  # opens
    assert "99.XX-00 ĐS" in paragraphs and "99.XX-00 ĐK" not in paragraphs
    profile = load_profile(tmp_path / "dst")
    entry = next(e for e in profile.documents if e.docx == COVER_DK)
    symbols = [f.value["symbol"] for f in extract_document(profile, entry) if f.kind == "doc_symbol"]
    assert symbols == ["99.XX-00 ĐK", "99.XX-00 ĐS"]  # only the last occurrence changed


@pytest.mark.parametrize("spec, match", [
    ({**RETIRED, "paragraph": 999}, "999"),
    ({**RETIRED, "paragraph": 1, "term": "không có trong hồ sơ"}, "tên cũ"),
    ({**RETIRED, "paragraph": 1, "doc_type": "PM"}, "PM"),
    ({**COVER, "old": "99.XX-77 ĐK"}, "99.XX-77"),
    ({**COVER, "new": "không phải ký hiệu"}, "ký hiệu"),
    ({**COVER, "new": "x 99.XX-00 ĐS"}, "ký hiệu"),
    ({**COVER, "doc_type": "PM"}, "PM"),
    ({**COVER, "new": "99.XX-00 ĐK"}, "không tạo phát hiện"),
])
def test_seed_doc_bad_item(tmp_path, spec, match):
    src = _src(tmp_path)
    before = _sha(src)
    with pytest.raises(ValueError, match=match):
        sd.seed(src, tmp_path / "dst", [spec])
    assert not (tmp_path / "dst").exists()
    assert _sha(src) == before


def test_seed_doc_retired_term_paragraph_without_text(tmp_path):
    src = _src(tmp_path)
    empty = next(r.n for r in read_paragraphs(src / COVER_DK).refs if all(e is None for _, e in r.segments))
    spec = {**RETIRED, "role": "cover", "paragraph": empty}
    with pytest.raises(ValueError, match="w:t"):
        sd.seed(src, tmp_path / "dst", [spec])
    assert not (tmp_path / "dst").exists()


def _add_media(src: Path) -> None:
    (src / "logo.png").write_bytes(PNG)
    for rel in (COVER_DK, BODY_DK):
        doc = docx.Document(str(src / rel))
        doc.add_picture(str(src / "logo.png"))
        doc.save(str(src / rel))
    (src / "logo.png").unlink()


def _members(path: Path):
    with zipfile.ZipFile(path) as zf:
        return [(i.filename, i.compress_type, zf.read(i.filename)) for i in zf.infolist()]


def test_seeded_docx_other_parts_untouched(tmp_path):
    src = _src(tmp_path, prepare=_add_media)
    sd.seed(src, tmp_path / "dst", [COVER, _retired(src)])
    for rel in (COVER_DK, BODY_DK):
        old, new = _members(src / rel), _members(tmp_path / "dst" / rel)
        assert [m[:2] for m in old] == [m[:2] for m in new]  # same names, order, compression types
        names = [m[0] for m in old]
        assert any(n.startswith("word/media/") for n in names) and "word/styles.xml" in names
        assert [a[0] for a, b in zip(old, new) if a[2] != b[2]] == ["word/document.xml"]
    a, b = _sha(src), _sha(tmp_path / "dst")
    assert {k for k in a if a[k] != b.get(k)} <= {COVER_DK, BODY_DK, "_hstk/ho_so.json"}
    assert not list((tmp_path / "dst").rglob("*.tmp"))


def test_seeded_footer_edit_rewrites_only_the_footer_member(tmp_path):
    src = _src(tmp_path, prepare=_table_and_footer)
    sd.seed(src, tmp_path / "dst", [_retired(src, needle="Chân trang", container="footer")])
    old, new = _members(src / BODY_DK), _members(tmp_path / "dst" / BODY_DK)
    changed = [a[0] for a, b in zip(old, new) if a[2] != b[2]]
    assert len(changed) == 1 and changed[0].startswith("word/footer")


def test_seeded_member_keeps_namespace_prefixes(tmp_path):
    src = _src(tmp_path)
    sd.seed(src, tmp_path / "dst", [COVER])
    xml = dict((n, d) for n, _, d in _members(tmp_path / "dst" / COVER_DK))["word/document.xml"]
    assert b"ns0:" not in xml and b"<w:document" in xml and b"mc:AlternateContent" in xml


def _load_tool_without_lxml(monkeypatch):
    monkeypatch.setitem(sys.modules, "lxml", None)  # None makes `import lxml` raise ImportError
    monkeypatch.setitem(sys.modules, "lxml.etree", None)
    spec = importlib.util.spec_from_file_location("seed_defects_nolxml", _TOOL)
    mod = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, "seed_defects_nolxml", mod)
    spec.loader.exec_module(mod)
    return mod


def test_tool_imports_and_seeds_dxf_defect_without_lxml(tmp_path, monkeypatch):
    tool = _load_tool_without_lxml(monkeypatch)
    src = _src(tmp_path)
    items = tool.seed(src, tmp_path / "dst", [{"type": "retired_term", "sheet": 2, "term": "GIA CU"}])
    assert items and (tmp_path / "dst").is_dir()


@pytest.mark.parametrize("spec", [COVER, {**RETIRED, "paragraph": 1}])
def test_word_defect_without_lxml_names_the_package(tmp_path, monkeypatch, spec):
    tool = _load_tool_without_lxml(monkeypatch)
    src = _src(tmp_path)
    with pytest.raises(ValueError, match="lxml"):
        tool.seed(src, tmp_path / "dst", [spec])
    assert not (tmp_path / "dst").exists()


def _patch_ignorable(src: Path) -> None:
    path = src / COVER_DK
    members = _members(path)
    with zipfile.ZipFile(path, "w") as zf:
        for name, ctype, data in members:
            if name == "word/document.xml":
                assert b'mc:Ignorable="w14 wp14"' in data
                data = data.replace(b'mc:Ignorable="w14 wp14"', b'mc:Ignorable="w14"')
            zf.writestr(zipfile.ZipInfo(name, (2020, 1, 1, 0, 0, 0)), data, compress_type=ctype)


def test_seeded_root_keeps_ignorable_declarations_and_xml_declaration(tmp_path):
    src = _src(tmp_path, prepare=_patch_ignorable)
    sd.seed(src, tmp_path / "dst", [COVER])
    old = dict((n, d) for n, _, d in _members(src / COVER_DK))["word/document.xml"]
    new = dict((n, d) for n, _, d in _members(tmp_path / "dst" / COVER_DK))["word/document.xml"]
    head = new[:new.index(b">", new.index(b"<w:document"))]
    for needle in (b'mc:Ignorable="w14"', b'xmlns:mc="http://schemas.openxmlformats.org/markup-compatibility/2006"',
                   b'xmlns:w14="http://schemas.microsoft.com/office/word/2010/wordml"'):
        assert needle in head
    assert old[:old.index(b"?>")] == new[:new.index(b"?>")]  # same XML declaration, standalone flag included


def test_doc_retired_term_expectation_needs_its_pack_active(tmp_path):
    src = _src(tmp_path, prepare=None)
    profile = load_profile(src)
    profile.active_packs = ["TT05_2026.json"]  # NOI_BO_WX, which owns DOC_RETIRED_TERM_ABSENT, is off
    save_profile(profile)
    with pytest.raises(ValueError, match="không tạo phát hiện"):
        sd.seed(src, tmp_path / "dst", [_retired(src)])
    assert not (tmp_path / "dst").exists()
