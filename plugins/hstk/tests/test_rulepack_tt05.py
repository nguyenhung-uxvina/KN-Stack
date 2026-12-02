"""Rule pack TT05_2026: clause list, source registry, shared generator module (packgen)."""
import copy
import hashlib
import json
import os
import re
import shutil
import sys
from pathlib import Path

import pytest

import hstk.rules  # noqa: F401
from hstk.contracts import ApprovalStatus, CheckKind, RulePack

ROOT = Path(__file__).resolve().parents[1]
REPO_PACKS = ROOT / "rulepacks"
PACK = REPO_PACKS / "TT05_2026.json"
SOURCES = REPO_PACKS / "sources" / "TT05_2026.json"
sys.path.insert(0, str(ROOT / "tools"))

import build_noi_bo_pack  # noqa: E402
import build_tt05_pack  # noqa: E402
import packgen  # noqa: E402

# Packs whose test_cases name tests that do not exist yet (none since tests/test_rules_tt05.py defines them).
PACKS_WITH_PENDING_TESTS: set[str] = set()

MACHINE_IDS = [
    "TT05:D8_K1C_COMPONENTS", "TT05:D8_K1D_COMPONENTS", "TT05:D16_K5A_SYMBOL_CHARSET",
    "TT05:D16_K5B_SYMBOL_LENGTH", "TT05:D17_K2_CODE_STRUCTURE", "TT05:D17_K2DD_TEXT_DOC_NO_GROUPS",
    "TT05:D17_K4_DRAWING_SET_SYMBOL", "TT05:D17_K3_DOC_SUFFIX", "TT05:PL3_INDUSTRY_CODE",
]
HUMAN_IDS = ["TT05:D7_K2_STAMP_POSITION", "TT05:D16_K1C_NAMES", "TT05:D8_K1_OPTIONAL_PARTS"]
CID = "TT05:D8_K1C_COMPONENTS"
NOT_YET = "CHƯA ĐỐI CHIẾU"


def _lf(path: Path) -> bytes:
    """File bytes with LF line ends (a Windows checkout may convert them; the generators always write LF)."""
    return path.read_bytes().replace(bytes([13, 10]), bytes([10]))


def _pack() -> RulePack:
    return RulePack.model_validate_json(PACK.read_text(encoding="utf-8"))


def _clauses() -> dict:
    return {c.clause_id: c for c in _pack().clauses}


def _sources() -> dict:
    return json.loads(SOURCES.read_text(encoding="utf-8"))


def _content_hash(e: dict) -> str:
    text = e["source_ref"] + chr(10) + str(e["page"]) + chr(10) + e["quote"]
    for seg in e.get("segments") or []:  # each segment ref and page are part of what a verifier checks
        text += chr(10) + seg["ref"] + chr(10) + str(seg["page"])
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _write_sources(tmp_path, mutate=None, name="sources.json") -> Path:
    data = _sources()
    if mutate:
        mutate(data)
    path = tmp_path / name
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def _write_approvals(tmp_path, decisions, edition="2026.1", pack_id="TT05_2026") -> Path:
    path = tmp_path / "approvals.json"
    path.write_text(json.dumps({"pack_id": pack_id, "edition": edition, "decisions": decisions},
                               ensure_ascii=False), encoding="utf-8")
    return path


def _decision(cid, status="APPROVED"):
    return {"clause_id": cid, "status": status, "approved_by": "CEO", "decided_on": "2026-12-03", "note": "x"}


def _entry(data, cid):
    return next(e for e in data["entries"] if e["clause_id"] == cid)


def _verify(cid, by="CEO", on="2026-12-03", sha="current", status="VERIFIED"):
    """Mutator: mark an entry verified (sha 'current' = the hash of its present content)."""
    def mutate(data):
        e = _entry(data, cid)
        e.update(status=status, verified_by=by, verified_on=on,
                 verified_sha256=e["content_sha256"] if sha == "current" else sha)
    return mutate


def _chain(*mutators):
    def mutate(data):
        for m in mutators:
            m(data)
    return mutate


def _edit(cid, field, value):
    """Mutator: change a hashed field and keep content_sha256 consistent (a deliberate, 'clean' edit)."""
    def mutate(data):
        e = _entry(data, cid)
        e[field] = value
        e["content_sha256"] = _content_hash(e)
    return mutate


# ---- the pack file -------------------------------------------------------------------------------

def test_tt05_pack_reproduced_by_generator(tmp_path):
    out = tmp_path / "out.json"
    build_tt05_pack.main(out)
    assert bytes([13]) not in out.read_bytes()  # the generator writes LF
    assert out.read_bytes() == _lf(PACK)


def test_pack_valid_and_header():
    pack = _pack()
    assert (pack.pack_id, pack.edition, pack.owner) == ("TT05_2026", "2026.1", "Workshop X")
    assert pack.pack_title == "Thông tư 05/2026/TT-BQP: thiết kế và quản lý thiết kế sản phẩm quốc phòng"
    assert pack.requires_source_verification is True
    assert [c.clause_id for c in pack.clauses if c.check_kind == CheckKind.MACHINE] == MACHINE_IDS
    assert [c.clause_id for c in pack.clauses if c.check_kind == CheckKind.HUMAN] == HUMAN_IDS
    for c in pack.clauses:
        assert (c.issuing_authority, c.standard_code, c.edition, c.effective_date) == (
            "Bộ Quốc phòng", "05/2026/TT-BQP", "2026.1", "2026-01-14")
        assert c.approval_status == ApprovalStatus.PENDING and c.approved_by is None
        assert c.source_verified == NOT_YET
        assert c.scope.endswith(".") and len(c.scope) > 30


def test_old_packs_load_unchanged():
    pack = RulePack.model_validate_json((REPO_PACKS / "NOI_BO_WX.json").read_text(encoding="utf-8"))
    assert pack.requires_source_verification is False
    assert all(c.source_ref is None and c.source_page is None for c in pack.clauses)


def test_machine_clause_shape():
    clauses = _clauses()
    expected = {
        "TT05:D8_K1C_COMPONENTS": ("DOSSIER_COMPONENTS", []),
        "TT05:D8_K1D_COMPONENTS": ("DOSSIER_COMPONENTS", []),
        "TT05:D16_K5A_SYMBOL_CHARSET": ("PRODUCT_SYMBOL_FORMAT", []),
        "TT05:D16_K5B_SYMBOL_LENGTH": ("PRODUCT_SYMBOL_FORMAT", []),
        "TT05:D17_K2_CODE_STRUCTURE": ("DESIGN_CODE_STRUCTURE", ["title_block"]),
        "TT05:D17_K2DD_TEXT_DOC_NO_GROUPS": ("TEXT_DOC_SYMBOL", ["doc_file"]),
        "TT05:D17_K4_DRAWING_SET_SYMBOL": ("TEXT_DOC_SYMBOL", ["doc_file"]),
        "TT05:D17_K3_DOC_SUFFIX": ("TEXT_DOC_SYMBOL", ["doc_file"]),
        "TT05:PL3_INDUSTRY_CODE": ("INDUSTRY_CODE_LISTED", []),
    }
    for cid, (rule, kinds) in expected.items():
        c = clauses[cid]
        assert (c.rule_id, c.required_fact_kinds, c.severity.value) == (rule, kinds, "BLOCKER"), cid
        assert len(c.test_cases) >= 2, cid
    for cid in HUMAN_IDS:
        assert clauses[cid].rule_id is None and clauses[cid].test_cases == []


def test_params_per_clause():
    c = _clauses()
    base = [["sheets"], ["ĐK:body"], ["TM:body", "TH:body"]]  # no cover group: a cover is not in Điều 8
    assert c["TT05:D8_K1C_COMPONENTS"].params == {"required": base}
    assert c["TT05:D8_K1D_COMPONENTS"].params == {"required": base + [["HS:body", "TH:body"]]}
    assert c["TT05:D16_K5A_SYMBOL_CHARSET"].params == {
        "check": "charset", "allowed": "A-ZĐ0-9-", "between_digits": ",x×"}
    assert c["TT05:D16_K5B_SYMBOL_LENGTH"].params == {"check": "length", "max_len": 12}
    assert c["TT05:D17_K2_CODE_STRUCTURE"].params == {}
    assert c["TT05:D17_K2DD_TEXT_DOC_NO_GROUPS"].params == {
        "requires_profile": "documents", "check": "no_groups", "doc_types": ["ĐK", "TM", "HS", "TH", "PM"]}
    assert c["TT05:D17_K4_DRAWING_SET_SYMBOL"].params == {
        "requires_profile": "documents", "check": "no_groups", "doc_types": ["BV"]}
    assert c["TT05:D17_K3_DOC_SUFFIX"].params == {"requires_profile": "documents", "check": "suffix"}
    for cid in HUMAN_IDS:
        assert c[cid].params == {}


def test_scopes_say_what_the_quotes_support():
    c = _clauses()
    assert c["TT05:D17_K2_CODE_STRUCTURE"].scope == (
        "Mã hiệu trên ô tên và trong cây sản phẩm có dạng: mã ngành 2 chữ số, dấu chấm, ký hiệu sản phẩm, rồi các nhóm "
        "số hiệu 2 đến 3 chữ số cách nhau bằng dấu chấm, tuỳ chọn gạch nối và số phương án. Ngoài câu chữ thông tư, "
        "luật còn kiểm mã ngành và ký hiệu sản phẩm trong mã hiệu trùng với bản khai của hồ sơ (kiểm nhất quán nội bộ).")
    assert c["TT05:D17_K2DD_TEXT_DOC_NO_GROUPS"].scope == (
        "Ký hiệu của tài liệu bằng chữ (ĐK, TM, HS, TH, PM) không mang nhóm số hiệu của cụm, bộ phận, chi tiết.")
    assert c["TT05:D16_K5A_SYMBOL_CHARSET"].scope == (
        "Ký hiệu sản phẩm chỉ gồm chữ Latin in hoa, chữ số, dấu gạch nối; không có dấu chấm và khoảng trắng. "
        "Theo điểm d cùng khoản, luật chấp nhận dấu phẩy và dấu nhân (viết «x» hoặc «×») khi đứng giữa hai chữ số "
        "trong phần thông số. Chữ Đ được chấp nhận theo ví dụ của chính thông tư (ĐC-100-PST); các chữ in hoa có dấu "
        "khác (Ă, Â, Ê, Ô, Ơ, Ư và chữ mang dấu thanh) bị coi là sai. Hai điểm sau là cách hiểu của người dựng luật, "
        "chờ CEO duyệt.")
    t, ab = c["TT05:D8_K1C_COMPONENTS"].scope, c["TT05:D8_K1D_COMPONENTS"].scope
    assert t == ("Bộ tài liệu dấu T có bản vẽ sản phẩm (có tờ bản vẽ), điều kiện kỹ thuật và thuyết minh kỹ thuật. "
                 "Tài liệu gộp «Thuyết minh kỹ thuật và Hướng dẫn sử dụng» (ký hiệu TH theo Điều 17 khoản 3 điểm e) "
                 "được tính là có thuyết minh kỹ thuật.")
    assert "hướng dẫn sử dụng (bắt buộc)" in ab and "bìa" not in t and "bìa" not in ab
    assert "TH" in ab
    assert "khoảng trắng" not in c["TT05:D17_K2DD_TEXT_DOC_NO_GROUPS"].scope
    assert "hai chữ cái" not in c["TT05:D17_K2DD_TEXT_DOC_NO_GROUPS"].scope
    assert "ví dụ" in c["TT05:D17_K4_DRAWING_SET_SYMBOL"].scope  # the basis is a worked example, said plainly
    assert "không phải câu quy phạm" in c["TT05:D17_K4_DRAWING_SET_SYMBOL"].scope


def test_k4_and_k2dd_have_disjoint_doc_types():
    c = _clauses()
    a = set(c["TT05:D17_K2DD_TEXT_DOC_NO_GROUPS"].params["doc_types"])
    b = set(c["TT05:D17_K4_DRAWING_SET_SYMBOL"].params["doc_types"])
    assert a and b and not (a & b)


def test_pl3_codes_are_exactly_01_to_19():
    codes = _clauses()["TT05:PL3_INDUSTRY_CODE"].params["codes"]
    assert codes == [f"{n:02d}" for n in range(1, 20)] and len(codes) == 19
    # the codes the quote itself lists agree with the params
    quote = _clauses()["TT05:PL3_INDUSTRY_CODE"].source_quote
    rows = re.findall(r"(?:^| )(\d{1,2}) \| ([^|]+?) \| (\d{2})(?= |$)", quote)
    assert [r[2] for r in rows] == codes and [int(r[0]) for r in rows] == list(range(1, 20))


def test_marks_split_d8():
    c = _clauses()
    assert c["TT05:D8_K1C_COMPONENTS"].applies_to_marks == ["T"]
    assert c["TT05:D8_K1D_COMPONENTS"].applies_to_marks == ["A", "B"]
    for cid in MACHINE_IDS + HUMAN_IDS:
        if "D8_K1C" in cid or "D8_K1D" in cid:
            continue
        assert c[cid].applies_to_marks == ["T", "A", "B"], cid


def test_source_refs_of_clauses():
    c = _clauses()
    assert c["TT05:D8_K1C_COMPONENTS"].source_ref == "Điều 8 khoản 1 điểm c; Điều 17 khoản 3 điểm e"
    assert c["TT05:D8_K1D_COMPONENTS"].source_ref == "Điều 8 khoản 1 điểm d; Điều 17 khoản 3 điểm e"
    assert c["TT05:D17_K2_CODE_STRUCTURE"].source_ref.startswith("Điều 17 khoản 2")
    assert c["TT05:PL3_INDUSTRY_CODE"].source_ref == "Phụ lục III"


def test_no_real_product_or_internal_path_in_pack_files():
    for p in (PACK, SOURCES, Path(build_tt05_pack.__file__), Path(packgen.__file__)):
        text = p.read_text(encoding="utf-8")
        assert not re.search(r"\d\d\.BM-", text), p.name
        assert "xCAD" not in text and "E:\\" not in text and "E:/" not in text, p.name


# ---- the source registry -------------------------------------------------------------------------

def test_every_clause_has_a_source_entry():
    data = _sources()
    assert (data["pack_id"], data["document"]) == ("TT05_2026", "Thông tư 05/2026/TT-BQP ngày 14/01/2026")
    sep = data["segment_separator"]
    entries = data["entries"]
    ids = [e["clause_id"] for e in entries]
    assert sorted(ids) == sorted(c.clause_id for c in _pack().clauses) and len(set(ids)) == len(ids)
    for e in entries:
        assert e["quote"].strip() and isinstance(e["page"], int) and e["page"] >= 1, e["clause_id"]
        assert e["source_ref"].startswith(("Điều", "Phụ lục")), e["clause_id"]
        assert (e["status"], e["verified_by"], e["verified_on"], e["verified_sha256"], e["note"]) == (
            "UNVERIFIED", None, None, None, "")
        assert "quote_sha256" not in e and e["content_sha256"] == _content_hash(e)
        assert e["quote"] == " ".join(e["quote"].split())  # whitespace collapsed
        assert "*" not in e["quote"] and not e["quote"].startswith("#")  # markup stripped
        parts = e["quote"].split(sep)
        if len(parts) > 1:  # every multi-segment entry says where each segment comes from
            assert len(e["segments"]) == len(parts), e["clause_id"]
            assert e["segments"][0]["page"] == e["page"], e["clause_id"]
            assert all(s["ref"].startswith(("Điều", "Phụ lục")) and isinstance(s["page"], int)
                       for s in e["segments"]), e["clause_id"]
        else:
            assert "segments" not in e, e["clause_id"]


def test_quotes_carry_the_ruled_passages():
    q = {c.clause_id: c.source_quote for c in _pack().clauses}
    sep = _sources()["segment_separator"]
    k2 = q["TT05:D17_K2_CODE_STRUCTURE"].split(sep)
    assert len(k2) == 3
    assert k2[0].startswith("Mã hiệu tài liệu thiết kế gồm nhóm") and k2[0].endswith(
        "c) Số hiệu tài liệu thiết kế được chia nhóm theo sơ đồ cấu thành sản phẩm, bao gồm:")
    assert k2[1].startswith("Số hiệu tài liệu thiết kế gồm các nhóm chữ số Ả rập") and k2[1].endswith(
        "cách ký hiệu sản phẩm bằng dấu chấm (.);")
    assert k2[2].startswith("d) Đối với sản phẩm, bộ phận, chi tiết")
    k5a = q["TT05:D16_K5A_SYMBOL_CHARSET"].split(sep)
    assert len(k5a) == 3 and k5a[0].startswith("a) Ký hiệu sản phẩm bao gồm")
    assert "dấu phẩy (,)" in k5a[1] and "dấu nhân (×)" in k5a[1] and "ĐC-100-PST" in k5a[2]
    for cid, point in (("TT05:D8_K1C_COMPONENTS", "c) Bộ tài liệu thiết kế dấu T"),
                       ("TT05:D8_K1D_COMPONENTS", "d) Bộ tài liệu thiết kế dấu A, B")):
        parts = q[cid].split(sep)
        assert len(parts) == 2 and parts[0].startswith(point)
        assert parts[1] == "e) Thuyết minh kỹ thuật và Hướng dẫn sử dụng: TH"


def test_pack_clauses_carry_their_source_entry():
    by_id = {e["clause_id"]: e for e in _sources()["entries"]}
    for c in _pack().clauses:
        e = by_id[c.clause_id]
        assert (c.source_quote, c.source_ref, c.source_page) == (e["quote"], e["source_ref"], e["page"])


def test_registry_keeps_printing_errors_of_the_original():
    # the original has printing errors that must be kept; the PL3 header line is one place to see raw text
    quote = _clauses()["TT05:PL3_INDUSTRY_CODE"].source_quote
    assert "05 /2026/TT-BQP" in quote  # stray space of the original, not corrected


def test_content_sha256_mismatch_fails_generation(tmp_path):
    def mutate(data):
        data["entries"][0]["quote"] += " thêm"
    with pytest.raises(ValueError, match=r"TT05:D8_K1C_COMPONENTS.*content_sha256"):
        build_tt05_pack.build(tmp_path / "khong_co.json", _write_sources(tmp_path, mutate))


@pytest.mark.parametrize("field,value", [("page", 99), ("source_ref", "Điều 99")])
def test_content_sha256_covers_page_and_source_ref(tmp_path, field, value):
    def mutate(data):
        data["entries"][0][field] = value
    with pytest.raises(ValueError, match=r"TT05:D8_K1C_COMPONENTS.*content_sha256"):
        build_tt05_pack.build(tmp_path / "khong_co.json", _write_sources(tmp_path, mutate))


def test_source_entry_missing_or_duplicated_fails(tmp_path):
    def drop(data):
        data["entries"].pop()
    with pytest.raises(ValueError, match="TT05:D8_K1_OPTIONAL_PARTS"):
        build_tt05_pack.build(tmp_path / "khong_co.json", _write_sources(tmp_path, drop))

    def dup(data):
        data["entries"].append(copy.deepcopy(data["entries"][0]))
    with pytest.raises(ValueError, match="TT05:D8_K1C_COMPONENTS"):
        build_tt05_pack.build(tmp_path / "khong_co.json", _write_sources(tmp_path, dup))


def test_stray_source_entry_and_bad_status_fail(tmp_path):
    def stray(data):
        extra = copy.deepcopy(data["entries"][0])
        extra["clause_id"] = "TT05:KHONG_CO"
        data["entries"].append(extra)
    with pytest.raises(ValueError, match="TT05:KHONG_CO"):
        build_tt05_pack.build(tmp_path / "khong_co.json", _write_sources(tmp_path, stray))

    def bad(data):
        _entry(data, CID)["status"] = "TUY_Y"
    with pytest.raises(ValueError, match="TT05:D8_K1C_COMPONENTS.*TUY_Y"):
        build_tt05_pack.build(tmp_path / "khong_co.json", _write_sources(tmp_path, bad))


def test_sources_of_another_pack_fail(tmp_path):
    def mutate(data):
        data["pack_id"] = "KHAC"
    with pytest.raises(ValueError, match="KHAC"):
        build_tt05_pack.build(tmp_path / "khong_co.json", _write_sources(tmp_path, mutate))


def test_missing_keys_name_the_key(tmp_path):
    def no_quote(data):
        del _entry(data, CID)["quote"]
    with pytest.raises(ValueError, match=r"TT05:D8_K1C_COMPONENTS.*quote"):
        build_tt05_pack.build(tmp_path / "khong_co.json", _write_sources(tmp_path, no_quote))

    def no_id(data):
        del data["entries"][0]["clause_id"]
    with pytest.raises(ValueError, match="clause_id"):
        build_tt05_pack.build(tmp_path / "khong_co.json", _write_sources(tmp_path, no_id))
    decision = _decision(CID)
    del decision["approved_by"]
    with pytest.raises(ValueError, match="approved_by"):
        build_tt05_pack.build(_write_approvals(tmp_path, [decision]), SOURCES)
    with pytest.raises(ValueError, match="clause_id"):
        build_tt05_pack.build(_write_approvals(tmp_path, [{"status": "APPROVED"}]), SOURCES)


def test_missing_sources_file_fails(tmp_path):
    with pytest.raises(ValueError, match="nguồn"):
        build_tt05_pack.build(tmp_path / "khong_co.json", tmp_path / "khong_co_nguon.json")


def _entry_of(**kw):
    e = {"clause_id": "X:1", "source_ref": "Điều 1", "page": 3, "quote": "trích", "status": "UNVERIFIED",
         "verified_by": None, "verified_on": None, "verified_sha256": None, "note": ""}
    e.update(kw)
    e["content_sha256"] = _content_hash(e)
    return e


def test_merge_sources_labels():
    pack = {"pack_id": "X", "requires_source_verification": True,
            "clauses": [{"clause_id": f"X:{n}"} for n in (1, 2, 3, 4, 5)]}
    good = _entry_of(clause_id="X:1", status="VERIFIED", verified_by="CEO", verified_on="2026-12-03")
    good["verified_sha256"] = good["content_sha256"]
    stale = _entry_of(clause_id="X:4", status="VERIFIED", verified_by="CEO", verified_on="2026-12-03",
                      verified_sha256="0" * 64)
    nobody = _entry_of(clause_id="X:5", status="VERIFIED", verified_by=None, verified_on="2026-12-03")
    nobody["verified_sha256"] = nobody["content_sha256"]
    packgen.merge_sources(pack, {"pack_id": "X", "entries": [
        good, _entry_of(clause_id="X:2", status="DIFF"), _entry_of(clause_id="X:3"), stale, nobody]})
    got = {c["clause_id"]: c for c in pack["clauses"]}
    assert got["X:1"]["source_verified"] == "CEO, 2026-12-03"
    assert got["X:2"]["source_verified"] == "LỆCH BẢN GỐC, chưa đối chiếu lại"
    assert got["X:3"]["source_verified"] == NOT_YET
    assert got["X:4"]["source_verified"] == "CHƯA ĐỐI CHIẾU (nội dung đã đổi sau lần đối chiếu)"
    assert got["X:5"]["source_verified"] == "CHƯA ĐỐI CHIẾU (thiếu người/ngày đối chiếu)"
    assert (got["X:1"]["source_quote"], got["X:1"]["source_ref"], got["X:1"]["source_page"]) == ("trích", "Điều 1", 3)


# ---- verification is bound to the content -------------------------------------------------------

@pytest.mark.parametrize("field,value", [("quote", "một trích dẫn đã bị sửa"), ("page", 40), ("source_ref", "Điều 99")])
def test_verified_status_is_void_after_content_edit(tmp_path, field, value, capsys):
    # verified on the original content, then the content is edited AND content_sha256 is recomputed
    sources = _write_sources(tmp_path, _chain(_verify(CID), _edit(CID, field, value)))
    pack = build_tt05_pack.build(tmp_path / "khong_co.json", sources)  # generation continues
    clause = {c["clause_id"]: c for c in pack["clauses"]}[CID]
    assert clause["source_verified"] == "CHƯA ĐỐI CHIẾU (nội dung đã đổi sau lần đối chiếu)"
    err = capsys.readouterr().err
    assert CID in err and "Cảnh báo" in err
    with pytest.raises(ValueError, match=CID):
        build_tt05_pack.build(_write_approvals(tmp_path, [_decision(CID)]), sources)


@pytest.mark.parametrize("who", ["verified_by", "verified_on"])
@pytest.mark.parametrize("blank", [None, "", "  "])
def test_verified_without_person_or_date_is_not_verified(tmp_path, who, blank, capsys):
    kwargs = {"by": "CEO", "on": "2026-12-03"}
    kwargs["by" if who == "verified_by" else "on"] = blank
    sources = _write_sources(tmp_path, _verify(CID, **kwargs))
    pack = build_tt05_pack.build(tmp_path / "khong_co.json", sources)
    clause = {c["clause_id"]: c for c in pack["clauses"]}[CID]
    assert clause["source_verified"] == "CHƯA ĐỐI CHIẾU (thiếu người/ngày đối chiếu)"
    assert "None" not in clause["source_verified"] and CID in capsys.readouterr().err
    with pytest.raises(ValueError, match=CID):
        build_tt05_pack.build(_write_approvals(tmp_path, [_decision(CID)]), sources)


def test_verified_without_verified_sha256_is_not_verified(tmp_path):
    sources = _write_sources(tmp_path, _verify(CID, sha=None))
    clause = {c["clause_id"]: c for c in build_tt05_pack.build(tmp_path / "x.json", sources)["clauses"]}[CID]
    assert clause["source_verified"].startswith(NOT_YET)
    with pytest.raises(ValueError, match=CID):
        build_tt05_pack.build(_write_approvals(tmp_path, [_decision(CID)]), sources)


# ---- approvals and source verification ---------------------------------------------------------

@pytest.mark.parametrize("status", ["UNVERIFIED", "DIFF"])
def test_unverified_source_blocks_approval(tmp_path, status):
    approvals = _write_approvals(tmp_path, [_decision(CID)])
    sources = _write_sources(tmp_path, _verify(CID, by=None, on=None, sha=None, status=status))
    with pytest.raises(ValueError) as exc:
        build_tt05_pack.build(approvals, sources)
    assert CID in str(exc.value) and "VERIFIED" in str(exc.value) and status in str(exc.value)


def test_verified_source_allows_approval(tmp_path, capsys):
    approvals = _write_approvals(tmp_path, [_decision(CID)])
    sources = _write_sources(tmp_path, _verify(CID))
    by_id = {c["clause_id"]: c for c in build_tt05_pack.build(approvals, sources)["clauses"]}
    assert by_id[CID]["approval_status"] == "APPROVED" and by_id[CID]["approved_by"] == "CEO, 2026-12-03"
    assert by_id[CID]["source_verified"] == "CEO, 2026-12-03"
    assert by_id["TT05:D8_K1D_COMPONENTS"]["approval_status"] == "PENDING"
    assert capsys.readouterr().err == ""


def test_rejected_decision_is_not_blocked_by_unverified_source(tmp_path):
    approvals = _write_approvals(tmp_path, [_decision(CID, "REJECTED")])
    by_id = {c["clause_id"]: c for c in build_tt05_pack.build(approvals, SOURCES)["clauses"]}
    assert by_id[CID]["approval_status"] == "REJECTED"


def test_approval_blocked_when_clause_has_no_source_entry():
    pack = {"pack_id": "P", "edition": "1", "requires_source_verification": True,
            "clauses": [{"clause_id": "P:1", "approval_status": "PENDING", "approved_by": None}]}
    approvals = {"pack_id": "P", "edition": "1", "decisions": [_decision("P:1")]}
    with pytest.raises(ValueError, match="P:1"):
        packgen.merge_approvals(pack, approvals, {"entries": []})


def test_approval_blocked_when_no_sources_given_for_flagged_pack():
    pack = {"pack_id": "P", "edition": "1", "requires_source_verification": True,
            "clauses": [{"clause_id": "P:1", "approval_status": "PENDING", "approved_by": None}]}
    approvals = {"pack_id": "P", "edition": "1", "decisions": [_decision("P:1")]}
    with pytest.raises(ValueError, match="P:1"):
        packgen.merge_approvals(pack, approvals, None)
    with pytest.raises(ValueError, match="P:1"):
        packgen.merge_approvals(pack, approvals)


def test_pack_without_flag_ignores_source_status():
    pack = {"pack_id": "P", "edition": "1", "requires_source_verification": False,
            "clauses": [{"clause_id": "P:1", "approval_status": "PENDING", "approved_by": None}]}
    approvals = {"pack_id": "P", "edition": "1", "decisions": [_decision("P:1")]}
    packgen.merge_approvals(pack, approvals, {"entries": []})
    assert pack["clauses"][0]["approval_status"] == "APPROVED"


def test_stale_approvals_do_not_trip_source_rule(tmp_path, capsys):
    approvals = _write_approvals(tmp_path, [_decision(CID)], edition="2025.9")
    pack = build_tt05_pack.build(approvals, SOURCES)
    assert all(c["approval_status"] == "PENDING" for c in pack["clauses"])
    err = capsys.readouterr().err
    assert "Cảnh báo" in err and "2025.9" in err and "2026.1" in err


def test_other_pack_approvals_fail_for_tt05(tmp_path):
    approvals = _write_approvals(tmp_path, [], pack_id="KHAC")
    with pytest.raises(ValueError, match="KHAC"):
        build_tt05_pack.build(approvals, SOURCES)


def test_unknown_clause_and_bad_status_fail(tmp_path):
    with pytest.raises(ValueError, match="KHONG_CO"):
        build_tt05_pack.build(_write_approvals(tmp_path, [_decision("TT05:KHONG_CO")]), SOURCES)
    with pytest.raises(ValueError, match="MAYBE"):
        build_tt05_pack.build(_write_approvals(tmp_path, [_decision(CID, "MAYBE")]), SOURCES)


def test_repo_has_no_tt05_approvals_yet():
    assert not (REPO_PACKS / "approvals" / "TT05_2026.json").exists()


# ---- loading fails closed at run time -----------------------------------------------------------

def _pack_dir_with(tmp_path, mutate):
    dest = tmp_path / "packs"
    shutil.copytree(REPO_PACKS, dest)
    f = dest / "TT05_2026.json"
    data = json.loads(f.read_text(encoding="utf-8"))
    mutate(data)
    f.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return dest


def _approve(label):
    def mutate(data):
        c = data["clauses"][0]
        c["approval_status"], c["approved_by"], c["source_verified"] = "APPROVED", "CEO, 2026-12-03", label
    return mutate


@pytest.mark.parametrize("label", [NOT_YET, "CHƯA ĐỐI CHIẾU (nội dung đã đổi sau lần đối chiếu)",
                                   "LỆCH BẢN GỐC, chưa đối chiếu lại", "", "   "])
def test_load_packs_refuses_approved_clause_with_unverified_source(tmp_path, label):
    from hstk.rulepack import load_packs

    pack_dir = _pack_dir_with(tmp_path, _approve(label))
    with pytest.raises(ValueError, match=CID):
        load_packs(pack_dir, ["TT05_2026.json"])


def test_load_packs_accepts_approved_clause_with_verified_source(tmp_path):
    from hstk.rulepack import load_packs

    pack_dir = _pack_dir_with(tmp_path, _approve("CEO, 2026-12-03"))
    assert load_packs(pack_dir, ["TT05_2026.json"])[0].clauses[0].approval_status == ApprovalStatus.APPROVED


def test_load_packs_check_applies_only_to_flagged_packs(tmp_path):
    from hstk.rulepack import load_packs

    def mutate(data):
        _approve(NOT_YET)(data)
        data["requires_source_verification"] = False
    pack_dir = _pack_dir_with(tmp_path, mutate)
    assert load_packs(pack_dir, ["TT05_2026.json"])[0].clauses[0].approval_status == ApprovalStatus.APPROVED


def test_cli_audit_exits_2_on_unverified_approved_clause(tmp_path, monkeypatch, capsys):
    from fake_dossier import make_fake_dossier
    from hstk.cli import main
    from hstk.profile import save_profile

    root = tmp_path / "d"
    profile = make_fake_dossier(root)
    profile.active_packs = ["TT05_2026.json"]
    save_profile(profile)
    monkeypatch.setenv("HSTK_PACK_DIR", str(_pack_dir_with(tmp_path, _approve(NOT_YET))))
    assert main(["audit", str(root), "--run-id", "z"]) == 2
    assert CID in capsys.readouterr().out
    assert not (root / "_hstk" / "du_kien").exists()


# ---- the old generator still works on top of packgen --------------------------------------------

def test_noi_bo_pack_still_reproduced(tmp_path):
    out = tmp_path / "noi_bo.json"
    build_noi_bo_pack.main(out)
    assert bytes([13]) not in out.read_bytes()
    assert out.read_bytes() == _lf(REPO_PACKS / "NOI_BO_WX.json")
    assert build_noi_bo_pack.packgen is packgen
    assert not hasattr(build_noi_bo_pack, "merge_approvals")  # moved, not copied


# ---- loading ------------------------------------------------------------------------------------

def test_tt05_pack_is_not_active_by_default_and_folders_are_not_packs(tmp_path):
    from hstk.rulepack import load_packs
    from hstk.profile import draft_profile

    assert [p.name for p in REPO_PACKS.glob("*.json")] == ["NOI_BO_WX.json", "TT05_2026.json"]
    assert (REPO_PACKS / "sources" / "TT05_2026.json").is_file() and (REPO_PACKS / "approvals").is_dir()
    shutil.copytree(REPO_PACKS, tmp_path / "p")
    assert [p.pack_id for p in load_packs(tmp_path / "p", ["NOI_BO_WX.json"])] == ["NOI_BO_WX"]
    assert [p.pack_id for p in load_packs(tmp_path / "p", ["TT05_2026.json"])] == ["TT05_2026"]
    from fake_dossier import make_fake_dossier

    assert make_fake_dossier(tmp_path / "d").active_packs == ["NOI_BO_WX.json"]
    (tmp_path / "e").mkdir()
    assert draft_profile(tmp_path / "e").active_packs == ["NOI_BO_WX.json"]


def test_pending_tt05_clauses_never_run():
    from hstk.rulepack import runnable_clauses

    assert runnable_clauses([_pack()], "T") == [] and runnable_clauses([_pack()], "B") == []


# ---- guard: test_cases name existing tests -------------------------------------------------------

def test_every_test_case_names_an_existing_test():
    tests_dir = Path(__file__).resolve().parent
    defined = set()
    for p in tests_dir.glob("test_*.py"):
        defined |= set(re.findall(r"^def (test_\w+)\(", p.read_text(encoding="utf-8"), re.MULTILINE))
    missing = []
    for f in sorted(REPO_PACKS.glob("*.json")):
        pack = RulePack.model_validate_json(f.read_text(encoding="utf-8"))
        if pack.pack_id in PACKS_WITH_PENDING_TESTS:
            continue
        missing += [(c.clause_id, tc["name"]) for c in pack.clauses for tc in c.test_cases
                    if tc["name"].split("[", 1)[0] not in defined]
    assert missing == []


def test_pending_tests_allow_list_is_empty_and_names_are_unique_per_clause():
    assert PACKS_WITH_PENDING_TESTS == set()
    for c in _pack().clauses:
        names = [tc["name"] for tc in c.test_cases]
        assert len(names) == len(set(names)), c.clause_id
        assert all(tc["expected"] in ("PASS", "FAIL") and tc["description"] for tc in c.test_cases)


# ---- verbatim check against the transcription (controller runs it with HSTK_TT05_TEXT) -----------

def _normalised_pages(text: str) -> dict[int, str]:
    pages: dict[int, list[str]] = {}
    current = 0
    for raw in text.split("\n"):
        m = re.fullmatch(r"<!-- trang (\d+) -->", raw.strip())
        if m:
            current = int(m.group(1))
            continue
        line = raw.strip()
        if re.fullmatch(r"\|[-| :]+\|", line):
            continue
        if line.startswith("|"):
            line = line.strip("|").strip()
        line = re.sub(r"^#+\s*", "", line).replace("*", "")
        pages.setdefault(current, []).append(line)
    return {n: " ".join(" ".join(lines).split()) for n, lines in pages.items()}


@pytest.mark.skipif(not os.environ.get("HSTK_TT05_TEXT"), reason="HSTK_TT05_TEXT chưa trỏ tới bản chép")
def test_quotes_are_verbatim_in_transcription():
    data = _sources()
    sep = data["segment_separator"]
    text = Path(os.environ["HSTK_TT05_TEXT"]).read_text(encoding="utf-8")
    pages = _normalised_pages(text)
    for e in data["entries"]:
        parts = e["quote"].split(sep)
        # a single-segment entry is one segment on the entry's page; a multi-segment entry names a page per segment
        spans = e["segments"] if len(parts) > 1 else [{"page": e["page"]}]
        assert len(spans) == len(parts), e["clause_id"]
        for seg, span in zip(parts, spans):
            window = pages[span["page"]] + " " + pages.get(span["page"] + 1, "")
            assert seg and seg in window, (e["clause_id"], seg[:60])
            assert seg[:40] in pages[span["page"]], (e["clause_id"], "bắt đầu không ở trang đã ghi", seg[:40])


def test_building_twice_is_independent(tmp_path):
    first = build_tt05_pack.build(tmp_path / "none.json", SOURCES)
    for c in first["clauses"]:
        for v in c["params"].values():
            if isinstance(v, list):
                v.append("x")
        c["params"]["extra"] = 1
        c["applies_to_marks"].append("Z")
        c["required_fact_kinds"].append("z")
    second = build_tt05_pack.build(tmp_path / "none.json", SOURCES)
    assert second == build_tt05_pack.build(tmp_path / "none.json", SOURCES)
    assert all("extra" not in c["params"] and "Z" not in c["applies_to_marks"] and "z" not in c["required_fact_kinds"]
               for c in second["clauses"])
