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

# Task 6 writes tests/test_rules_tt05.py that defines the test_cases named by this pack, then empties this set.
PACKS_WITH_PENDING_TESTS = {"TT05_2026"}

MACHINE_IDS = [
    "TT05:D8_K1C_COMPONENTS", "TT05:D8_K1D_COMPONENTS", "TT05:D16_K5A_SYMBOL_CHARSET",
    "TT05:D16_K5B_SYMBOL_LENGTH", "TT05:D17_K2_CODE_STRUCTURE", "TT05:D17_K2DD_TEXT_DOC_NO_GROUPS",
    "TT05:D17_K4_DRAWING_SET_SYMBOL", "TT05:D17_K3_DOC_SUFFIX", "TT05:PL3_INDUSTRY_CODE",
]
HUMAN_IDS = ["TT05:D7_K2_STAMP_POSITION", "TT05:D16_K1C_NAMES", "TT05:D8_K1_OPTIONAL_PARTS"]


def _lf(path: Path) -> bytes:
    """File bytes with LF line ends (a Windows checkout may convert them; the generators always write LF)."""
    return path.read_bytes().replace(bytes([13, 10]), bytes([10]))


def _pack() -> RulePack:
    return RulePack.model_validate_json(PACK.read_text(encoding="utf-8"))


def _clauses() -> dict:
    return {c.clause_id: c for c in _pack().clauses}


def _sources() -> dict:
    return json.loads(SOURCES.read_text(encoding="utf-8"))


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


def _set_status(cid, status, by=None, on=None):
    def mutate(data):
        for e in data["entries"]:
            if e["clause_id"] == cid:
                e.update(status=status, verified_by=by, verified_on=on)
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
        assert c.source_verified == "CHƯA ĐỐI CHIẾU"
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
    base = [["BV:cover"], ["sheets"], ["ĐK:body"], ["TM:body", "TH:body"]]
    assert c["TT05:D8_K1C_COMPONENTS"].params == {"required": base}
    assert c["TT05:D8_K1D_COMPONENTS"].params == {"required": base + [["HS:body", "TH:body"]]}
    assert c["TT05:D16_K5A_SYMBOL_CHARSET"].params == {"check": "charset"}
    assert c["TT05:D16_K5B_SYMBOL_LENGTH"].params == {"check": "length", "max_len": 12}
    assert c["TT05:D17_K2_CODE_STRUCTURE"].params == {}
    assert c["TT05:D17_K2DD_TEXT_DOC_NO_GROUPS"].params == {
        "requires_profile": "documents", "check": "no_groups", "doc_types": ["ĐK", "TM", "HS", "TH", "PM"]}
    assert c["TT05:D17_K4_DRAWING_SET_SYMBOL"].params == {
        "requires_profile": "documents", "check": "no_groups", "doc_types": ["BV"]}
    assert c["TT05:D17_K3_DOC_SUFFIX"].params == {"requires_profile": "documents", "check": "suffix"}
    for cid in HUMAN_IDS:
        assert c[cid].params == {}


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
    assert c["TT05:D8_K1C_COMPONENTS"].source_ref == "Điều 8 khoản 1 điểm c"
    assert c["TT05:D17_K2_CODE_STRUCTURE"].source_ref.startswith("Điều 17 khoản 2")
    assert c["TT05:PL3_INDUSTRY_CODE"].source_ref == "Phụ lục III"
    assert "ví dụ" in c["TT05:D17_K4_DRAWING_SET_SYMBOL"].scope  # the basis is a worked example, said plainly
    assert "không phải câu quy phạm" in c["TT05:D17_K4_DRAWING_SET_SYMBOL"].scope


def test_no_real_product_or_internal_path_in_pack_files():
    for p in (PACK, SOURCES, Path(build_tt05_pack.__file__), Path(packgen.__file__)):
        text = p.read_text(encoding="utf-8")
        assert not re.search(r"\d\d\.BM-", text), p.name
        assert "xCAD" not in text and "E:\\" not in text and "E:/" not in text, p.name


# ---- the source registry -------------------------------------------------------------------------

def test_every_clause_has_a_source_entry():
    data = _sources()
    assert (data["pack_id"], data["document"]) == ("TT05_2026", "Thông tư 05/2026/TT-BQP ngày 14/01/2026")
    entries = data["entries"]
    ids = [e["clause_id"] for e in entries]
    assert sorted(ids) == sorted(c.clause_id for c in _pack().clauses) and len(set(ids)) == len(ids)
    for e in entries:
        assert e["quote"].strip() and isinstance(e["page"], int) and e["page"] >= 1, e["clause_id"]
        assert e["source_ref"].startswith(("Điều", "Phụ lục")), e["clause_id"]
        assert (e["status"], e["verified_by"], e["verified_on"], e["note"]) == ("UNVERIFIED", None, None, "")
        assert e["quote_sha256"] == hashlib.sha256(e["quote"].encode("utf-8")).hexdigest()
        assert e["quote"] == " ".join(e["quote"].split())  # whitespace collapsed
        assert "*" not in e["quote"] and not e["quote"].startswith("#")  # markup stripped


def test_pack_clauses_carry_their_source_entry():
    by_id = {e["clause_id"]: e for e in _sources()["entries"]}
    for c in _pack().clauses:
        e = by_id[c.clause_id]
        assert (c.source_quote, c.source_ref, c.source_page) == (e["quote"], e["source_ref"], e["page"])


def test_registry_keeps_printing_errors_of_the_original():
    # the original has printing errors that must be kept; the PL3 header line is one place to see raw text
    quote = _clauses()["TT05:PL3_INDUSTRY_CODE"].source_quote
    assert "05 /2026/TT-BQP" in quote  # stray space of the original, not corrected


def test_quote_sha256_mismatch_fails_generation(tmp_path):
    def mutate(data):
        data["entries"][0]["quote"] += " thêm"
    with pytest.raises(ValueError, match=r"TT05:D8_K1C_COMPONENTS.*quote_sha256"):
        build_tt05_pack.build(tmp_path / "khong_co.json", _write_sources(tmp_path, mutate))


def test_source_entry_missing_or_duplicated_fails(tmp_path):
    def drop(data):
        data["entries"].pop()
    with pytest.raises(ValueError, match="PL3_INDUSTRY_CODE|TT05:D16_K1C_NAMES|TT05:D8_K1_OPTIONAL_PARTS"):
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
    with pytest.raises(ValueError, match="TT05:D8_K1C_COMPONENTS.*TUY_Y"):
        build_tt05_pack.build(tmp_path / "khong_co.json",
                              _write_sources(tmp_path, _set_status("TT05:D8_K1C_COMPONENTS", "TUY_Y")))


def test_merge_sources_verified_and_diff_labels():
    pack = {"requires_source_verification": True,
            "clauses": [{"clause_id": "X:1"}, {"clause_id": "X:2"}, {"clause_id": "X:3"}]}

    def entry(cid, status, by=None, on=None):
        q = f"trích {cid}"
        return {"clause_id": cid, "source_ref": "Điều 1", "page": 3, "quote": q,
                "quote_sha256": hashlib.sha256(q.encode("utf-8")).hexdigest(),
                "status": status, "verified_by": by, "verified_on": on, "note": ""}

    packgen.merge_sources(pack, {"entries": [entry("X:1", "VERIFIED", "CEO", "2026-12-03"),
                                             entry("X:2", "DIFF"), entry("X:3", "UNVERIFIED")]})
    got = {c["clause_id"]: c for c in pack["clauses"]}
    assert got["X:1"]["source_verified"] == "CEO, 2026-12-03"
    assert got["X:2"]["source_verified"] == "LỆCH BẢN GỐC, chưa đối chiếu lại"
    assert got["X:3"]["source_verified"] == "CHƯA ĐỐI CHIẾU"
    assert (got["X:1"]["source_quote"], got["X:1"]["source_ref"], got["X:1"]["source_page"]) == ("trích X:1", "Điều 1", 3)


# ---- approvals and source verification ---------------------------------------------------------

@pytest.mark.parametrize("status", ["UNVERIFIED", "DIFF"])
def test_unverified_source_blocks_approval(tmp_path, status):
    cid = "TT05:D8_K1C_COMPONENTS"
    approvals = _write_approvals(tmp_path, [_decision(cid)])
    sources = _write_sources(tmp_path, _set_status(cid, status))
    with pytest.raises(ValueError) as exc:
        build_tt05_pack.build(approvals, sources)
    assert cid in str(exc.value) and "VERIFIED" in str(exc.value) and status in str(exc.value)


def test_verified_source_allows_approval(tmp_path):
    cid = "TT05:D8_K1C_COMPONENTS"
    approvals = _write_approvals(tmp_path, [_decision(cid)])
    sources = _write_sources(tmp_path, _set_status(cid, "VERIFIED", "CEO", "2026-12-03"))
    by_id = {c["clause_id"]: c for c in build_tt05_pack.build(approvals, sources)["clauses"]}
    assert by_id[cid]["approval_status"] == "APPROVED" and by_id[cid]["approved_by"] == "CEO, 2026-12-03"
    assert by_id[cid]["source_verified"] == "CEO, 2026-12-03"
    assert by_id["TT05:D8_K1D_COMPONENTS"]["approval_status"] == "PENDING"


def test_rejected_decision_is_not_blocked_by_unverified_source(tmp_path):
    cid = "TT05:D8_K1C_COMPONENTS"
    approvals = _write_approvals(tmp_path, [_decision(cid, "REJECTED")])
    by_id = {c["clause_id"]: c for c in build_tt05_pack.build(approvals, SOURCES)["clauses"]}
    assert by_id[cid]["approval_status"] == "REJECTED"


def test_approval_blocked_when_clause_has_no_source_entry():
    pack = {"pack_id": "P", "edition": "1", "requires_source_verification": True,
            "clauses": [{"clause_id": "P:1", "approval_status": "PENDING", "approved_by": None}]}
    approvals = {"pack_id": "P", "edition": "1", "decisions": [_decision("P:1")]}
    with pytest.raises(ValueError, match="P:1"):
        packgen.merge_approvals(pack, approvals, {"entries": []})


def test_pack_without_flag_ignores_source_status():
    pack = {"pack_id": "P", "edition": "1", "requires_source_verification": False,
            "clauses": [{"clause_id": "P:1", "approval_status": "PENDING", "approved_by": None}]}
    approvals = {"pack_id": "P", "edition": "1", "decisions": [_decision("P:1")]}
    packgen.merge_approvals(pack, approvals, {"entries": []})
    assert pack["clauses"][0]["approval_status"] == "APPROVED"


def test_stale_approvals_do_not_trip_source_rule(tmp_path, capsys):
    cid = "TT05:D8_K1C_COMPONENTS"
    approvals = _write_approvals(tmp_path, [_decision(cid)], edition="2025.9")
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
        build_tt05_pack.build(_write_approvals(tmp_path, [_decision("TT05:D8_K1C_COMPONENTS", "MAYBE")]), SOURCES)


def test_repo_has_no_tt05_approvals_yet():
    assert not (REPO_PACKS / "approvals" / "TT05_2026.json").exists()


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


def test_pending_tests_allow_list_is_only_tt05_and_names_are_unique_per_clause():
    assert PACKS_WITH_PENDING_TESTS == {"TT05_2026"}  # Task 6 must empty it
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
        window = pages[e["page"]] + " " + pages.get(e["page"] + 1, "")
        for seg in e["quote"].split(sep):
            assert seg and seg in window, (e["clause_id"], seg[:60])
        # the quote starts on the page it names, not on the following one
        assert e["quote"].split(sep)[0] in pages[e["page"]] + " " + pages.get(e["page"] + 1, "")
        first = e["quote"].split(sep)[0]
        assert first[:40] in pages[e["page"]], (e["clause_id"], "bắt đầu không ở trang đã ghi")
