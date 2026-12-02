"""A3: load_packs cross-checks every APPROVED clause against the approvals file and the source registry beside the
pack (fail closed), and the report says which pack file ran. Packs are built in tmp dirs through the generators."""
import hashlib
import json
from pathlib import Path

import pytest

from audit_helpers import REPO_PACKS, consistent_pack_dir, shared_pristine_dir
from hstk import packcheck
from hstk.contracts import ApprovalStatus
from hstk.rulepack import load_packs, pack_origin

TT05 = "TT05_2026.json"
NOI_BO = "NOI_BO_WX.json"
CID = "TT05:D8_K1C_COMPONENTS"


@pytest.fixture
def packs(tmp_path) -> Path:
    return consistent_pack_dir(tmp_path / "packs")


def _edit(path: Path, fn) -> None:
    data = json.loads(path.read_text(encoding="utf-8"))
    fn(data)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")


def _clause(data: dict, cid: str = CID) -> dict:
    return next(c for c in data["clauses"] if c["clause_id"] == cid)


def _entry(data: dict, cid: str = CID) -> dict:
    return next(e for e in data["entries"] if e["clause_id"] == cid)


def test_consistent_dir_loads_every_clause_approved(packs):
    for name in (TT05, NOI_BO):
        loaded = load_packs(packs, [name])[0]
        assert loaded.clauses and all(c.approval_status == ApprovalStatus.APPROVED for c in loaded.clauses)


def test_pristine_packs_load_all_pending():
    for name in (TT05, NOI_BO):
        assert all(c.approval_status == ApprovalStatus.PENDING
                   for c in load_packs(shared_pristine_dir(), [name])[0].clauses)


def test_hand_edited_to_approved_without_decision_is_refused(tmp_path):
    pending = consistent_pack_dir(tmp_path / "p", approve=False)
    _edit(pending / TT05, lambda d: _clause(d).update(approval_status="APPROVED", approved_by="CEO, 2026-12-03"))
    with pytest.raises(ValueError, match=rf"{CID}.*APPROVED.*không có tệp duyệt"):
        load_packs(pending, [TT05])
    consistent = consistent_pack_dir(tmp_path / "q")
    _edit(consistent / "approvals" / "TT05_2026.json",
          lambda d: d.update(decisions=[x for x in d["decisions"] if x["clause_id"] != CID]))
    with pytest.raises(ValueError, match=rf"{CID}.*không có quyết định duyệt"):
        load_packs(consistent, [TT05])


def test_decision_of_another_edition_is_refused(packs):
    _edit(packs / "approvals" / "TT05_2026.json", lambda d: d.update(edition="2025.9"))
    with pytest.raises(ValueError, match=r"TT05:.*ấn bản 2025.9.*ấn bản 2026.1"):
        load_packs(packs, [TT05])


def test_decision_of_another_pack_is_refused(packs):
    _edit(packs / "approvals" / "TT05_2026.json", lambda d: d.update(pack_id="KHAC"))
    with pytest.raises(ValueError, match="KHAC"):
        load_packs(packs, [TT05])


def test_decision_hash_mismatch_is_refused(packs):
    _edit(packs / NOI_BO, lambda d: _clause(d, "NOI_BO_WX:HUMAN_F4").update(scope="đã sửa tay"))
    with pytest.raises(ValueError, match=r"NOI_BO_WX:HUMAN_F4.*không còn khớp băm"):
        load_packs(packs, [NOI_BO])


def test_decision_without_hash_or_not_approved_is_refused(packs):
    def drop_hash(d):
        next(x for x in d["decisions"] if x["clause_id"] == CID).pop("clause_sha256")
    _edit(packs / "approvals" / "TT05_2026.json", drop_hash)
    with pytest.raises(ValueError, match=rf"{CID}.*clause_sha256"):
        load_packs(packs, [TT05])


def test_decision_that_rejects_the_clause_is_refused(packs):
    def reject(d):
        next(x for x in d["decisions"] if x["clause_id"] == CID)["status"] = "REJECTED"
    _edit(packs / "approvals" / "TT05_2026.json", reject)
    with pytest.raises(ValueError, match=rf"{CID}.*REJECTED"):
        load_packs(packs, [TT05])


@pytest.mark.parametrize("content", ["{không phải json", "[]"])
def test_malformed_approvals_file_is_refused_in_one_line(packs, content):
    (packs / "approvals" / "TT05_2026.json").write_text(content, encoding="utf-8")
    with pytest.raises(ValueError) as exc:
        load_packs(packs, [TT05])
    assert "\n" not in str(exc.value) and "tệp duyệt" in str(exc.value)


def test_flag_flipped_off_while_sources_file_exists_is_still_checked(packs):
    _edit(packs / "sources" / "TT05_2026.json",
          lambda d: _entry(d).update(status="UNVERIFIED", verified_by=None, verified_on=None, verified_sha256=None))
    _edit(packs / TT05, lambda d: d.update(requires_source_verification=False))
    with pytest.raises(ValueError, match=rf"{CID}.*chưa VERIFIED"):
        load_packs(packs, [TT05])


def test_pack_without_flag_and_without_sources_file_needs_only_the_decision(packs):
    (packs / "sources" / "TT05_2026.json").unlink()
    _edit(packs / TT05, lambda d: d.update(requires_source_verification=False))
    assert load_packs(packs, [TT05])[0].clauses[0].approval_status == ApprovalStatus.APPROVED
    _edit(packs / TT05, lambda d: d.update(requires_source_verification=True))
    with pytest.raises(ValueError, match=rf"{CID}.*không có tệp nguồn"):
        load_packs(packs, [TT05])


def test_quote_changed_in_the_pack_only_is_refused(packs):
    _edit(packs / TT05, lambda d: _clause(d).update(source_quote=_clause(d)["source_quote"] + " thêm"))
    # the clause hash covers the quote, so the decision no longer matches; keep the hash consistent to reach the quote test
    data = json.loads((packs / TT05).read_text(encoding="utf-8"))
    approvals = packs / "approvals" / "TT05_2026.json"
    _edit(approvals, lambda d: next(x for x in d["decisions"] if x["clause_id"] == CID).update(
        clause_sha256=packcheck.clause_sha256(_clause(data))))
    with pytest.raises(ValueError, match=rf"{CID}.*trích dẫn của điều khoản khác"):
        load_packs(packs, [TT05])


def test_registry_quote_edited_without_rehash_is_refused(packs):
    _edit(packs / "sources" / "TT05_2026.json", lambda d: _entry(d).update(quote=_entry(d)["quote"] + " thêm"))
    with pytest.raises(ValueError, match=rf"{CID}.*không khớp băm đã đối chiếu"):
        load_packs(packs, [TT05])


def test_registry_source_ref_or_page_changed_and_reverified_is_refused(packs):
    def reverify(d):  # a consistent edit of the registry (hashes recomputed) that the pack file does not follow
        e = _entry(d)
        e.update(source_ref="Điều 99", page=e["page"] + 1)
        e["content_sha256"] = packcheck.content_sha256(e["source_ref"], e["page"], e["quote"], e.get("segments"))
        e["verified_sha256"] = e["content_sha256"]
    _edit(packs / "sources" / "TT05_2026.json", reverify)
    with pytest.raises(ValueError, match=rf"{CID}.*căn cứ hoặc trang"):
        load_packs(packs, [TT05])


def test_registry_entry_unverified_or_void_is_refused(packs):
    _edit(packs / "sources" / "TT05_2026.json", lambda d: _entry(d).update(verified_by=""))
    with pytest.raises(ValueError, match=rf"{CID}.*thiếu người/ngày"):
        load_packs(packs, [TT05])
    _edit(packs / "sources" / "TT05_2026.json",
          lambda d: _entry(d).update(verified_by="X", verified_sha256="0" * 64))
    with pytest.raises(ValueError, match=rf"{CID}.*nội dung đã đổi sau lần đối chiếu"):
        load_packs(packs, [TT05])


def test_missing_registry_entry_is_refused(packs):
    _edit(packs / "sources" / "TT05_2026.json", lambda d: d.update(entries=[e for e in d["entries"] if e["clause_id"] != CID]))
    with pytest.raises(ValueError, match=rf"{CID}.*không có mục nguồn"):
        load_packs(packs, [TT05])


def test_one_line_error_names_clause_and_reason(packs):
    _edit(packs / NOI_BO, lambda d: _clause(d, "NOI_BO_WX:HUMAN_F4").update(scope="x"))
    with pytest.raises(ValueError) as exc:
        load_packs(packs, [NOI_BO])
    text = str(exc.value)
    assert "\n" not in text and text.startswith("Gói NOI_BO_WX: điều khoản NOI_BO_WX:HUMAN_F4 ghi APPROVED nhưng")


def test_cli_audit_exits_2_for_a_pack_with_an_unvouched_clause(tmp_path, monkeypatch, capsys):
    from fake_dossier import make_fake_dossier
    from hstk.cli import main
    from hstk.profile import save_profile

    packs = consistent_pack_dir(tmp_path / "packs")
    _edit(packs / NOI_BO, lambda d: _clause(d, "NOI_BO_WX:HUMAN_F4").update(scope="x"))
    profile = make_fake_dossier(tmp_path / "d")
    save_profile(profile)
    monkeypatch.setenv("HSTK_PACK_DIR", str(packs))
    assert main(["audit", str(profile.root), "--run-id", "z"]) == 2
    assert "NOI_BO_WX:HUMAN_F4" in capsys.readouterr().out


def test_pack_origin_is_digest_and_kind_without_a_path(packs):
    inside = pack_origin(REPO_PACKS, NOI_BO)
    digest = hashlib.sha256((REPO_PACKS / NOI_BO).read_bytes()).hexdigest()[:12]
    assert inside == f"sha256 {digest}, gói của plugin"
    outside = pack_origin(packs, NOI_BO)
    assert outside.endswith("GÓI NGOÀI PLUGIN (HSTK_PACK_DIR)") and "sha256 " in outside
    assert str(packs) not in outside and ":\\" not in outside and "/" not in outside.split(",")[0]


def _audit_report(tmp_path, monkeypatch, pack_dir):
    from fake_dossier import make_fake_dossier
    from hstk.cli import main

    root = tmp_path / "d"
    make_fake_dossier(root)
    if pack_dir is None:
        monkeypatch.delenv("HSTK_PACK_DIR", raising=False)
    else:
        monkeypatch.setenv("HSTK_PACK_DIR", str(pack_dir))
    assert main(["audit", str(root), "--run-id", "t"]) == 0
    return (root / "_hstk" / "bao_cao" / "AUDIT_t.md").read_text(encoding="utf-8")


def test_report_header_shows_pack_digest_and_origin_without_a_path(tmp_path, monkeypatch, packs):
    digest = hashlib.sha256((packs / NOI_BO).read_bytes()).hexdigest()[:12]
    text = _audit_report(tmp_path, monkeypatch, packs)
    row = next(line for line in text.splitlines() if "NOI_BO_WX edition" in line)
    assert f"sha256 {digest}" in row and "GÓI NGOÀI PLUGIN (HSTK_PACK_DIR)" in row
    assert str(packs) not in text and str(tmp_path) not in text


def test_report_header_marks_the_plugin_pack(tmp_path, monkeypatch):
    digest = hashlib.sha256((REPO_PACKS / NOI_BO).read_bytes()).hexdigest()[:12]
    text = _audit_report(tmp_path, monkeypatch, None)
    row = next(line for line in text.splitlines() if "NOI_BO_WX edition" in line)
    assert f"sha256 {digest}, gói của plugin" in row and "NGOÀI" not in text
