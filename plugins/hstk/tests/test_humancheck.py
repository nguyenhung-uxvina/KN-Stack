"""Recording what a person checked: `check` command, file, counts and report sections."""
from __future__ import annotations

import json

import pytest
from audit_helpers import approved_pack_dir, pending_pack_dir
from fake_dossier import make_fake_dossier

from hstk.cli import main
from hstk.humancheck import CHECK_FILE, HumanCheck, load_checks, record_check

A9 = "NOI_BO_WX:HUMAN_A9"
D1 = "NOI_BO_WX:HUMAN_D1"


def _setup(tmp_path, monkeypatch, **defects):
    root = tmp_path / "d"
    make_fake_dossier(root, **defects)
    monkeypatch.setenv("HSTK_PACK_DIR", str(approved_pack_dir(tmp_path)))
    return root


def _audit(root, run_id):
    assert main(["audit", str(root), "--run-id", run_id]) == 0
    return (root / "_hstk" / "bao_cao" / f"AUDIT_{run_id}.md").read_text(encoding="utf-8")


def _check(root, cid, result="dat", by="Nguyễn Văn Giả", note="đã xem bản in"):
    return main(["check", str(root), cid, "--result", result, "--by", by, "--note", note])


def _section(md, title):
    start = md.index(f"## {title}")
    nxt = md.find("\n## ", start + 1)
    return md[start: nxt if nxt != -1 else len(md)]


def test_record_and_report_human_check(tmp_path, monkeypatch, capsys):
    root = _setup(tmp_path, monkeypatch)
    _audit(root, "r0")
    assert "Mục kiểm có người còn mở: 17" in capsys.readouterr().out
    assert _check(root, A9) == 0
    assert "HUMAN_A9" in capsys.readouterr().out
    md = _audit(root, "r1")
    out = capsys.readouterr().out
    assert "Mục kiểm có người còn mở: 16 · đã kiểm đạt: 1 · đã kiểm không đạt: 0" in out
    assert A9 not in _section(md, "Mục kiểm có người còn mở")
    done = _section(md, "Mục kiểm có người đã kiểm: đạt")
    assert A9 in done and "Nguyễn Văn Giả" in done and "đã xem bản in" in done
    assert "Không có." in _section(md, "Mục kiểm có người: không đạt")

    assert _check(root, D1, "khong-dat", note="ký hiệu tài liệu lệch") == 0
    md = _audit(root, "r2")
    assert "Mục kiểm có người còn mở: 15 · đã kiểm đạt: 1 · đã kiểm không đạt: 1" in capsys.readouterr().out
    failed = _section(md, "Mục kiểm có người: không đạt")
    assert D1 in failed and "ký hiệu tài liệu lệch" in failed and "Nguyễn Văn Giả" in failed
    # the failed section sits right after the open machine findings, before every other section
    assert md.index("## Phát hiện của luật máy còn mở") < md.index("## Mục kiểm có người: không đạt") \
        < md.index("## Thiếu dữ kiện hoặc cần xem lại luật") < md.index("## Mục kiểm có người còn mở")


def test_check_does_not_change_machine_findings_and_audit_never_records(tmp_path, monkeypatch):
    root = _setup(tmp_path, monkeypatch, retired_term=2)
    _audit(root, "a")
    assert not (root / CHECK_FILE).exists()
    assert _check(root, A9, "khong-dat") == 0
    _audit(root, "b")
    base = root / "_hstk" / "phat_hien"
    assert (base / "a.jsonl").read_bytes() == (base / "b.jsonl").read_bytes()


def test_check_rejects_machine_clause_and_blank_note(tmp_path, monkeypatch, capsys):
    root = _setup(tmp_path, monkeypatch)
    bad = [
        ("NOI_BO_WX:FRAME_PRESENT", "x", "ghi chú"),      # a machine clause
        ("NOI_BO_WX:HUMAN_Z9", "x", "ghi chú"),           # not in the pack
        (A9, "   ", "ghi chú"),                          # blank checker
        (A9, "x", "   "),                                # blank note
    ]
    for cid, by, note in bad:
        assert _check(root, cid, by=by, note=note) == 2, (cid, by, note)
        assert not (root / CHECK_FILE).exists()
    assert capsys.readouterr().out.count("\n") >= 4


def test_check_rejects_clause_that_is_not_approved(tmp_path, monkeypatch, capsys):
    root = _setup(tmp_path, monkeypatch)
    monkeypatch.setenv("HSTK_PACK_DIR", str(pending_pack_dir(tmp_path)))
    assert _check(root, A9) == 2
    assert "không phải điều khoản kiểm có người đang bật" in capsys.readouterr().out
    assert not (root / CHECK_FILE).exists()


def test_check_rejects_unknown_result(tmp_path, monkeypatch):
    root = _setup(tmp_path, monkeypatch)
    with pytest.raises(SystemExit):
        main(["check", str(root), A9, "--result", "tam-duoc", "--by", "x", "--note", "y"])
    with pytest.raises(ValueError, match="DAT hoặc KHONG_DAT"):
        record_check(root, A9, "OK", "x", "y")
    assert not (root / CHECK_FILE).exists()


def test_check_file_is_sorted_replaced_and_lf(tmp_path, monkeypatch):
    root = _setup(tmp_path, monkeypatch)
    assert _check(root, D1, note="một") == 0
    assert _check(root, A9, note="hai") == 0
    assert _check(root, D1, "khong-dat", note="ba") == 0   # replaces the first record
    raw = (root / CHECK_FILE).read_bytes()
    assert b"\r" not in raw and raw.endswith(b"\n") and "ba".encode() in raw and chr(92).encode() + b"u" not in raw
    rows = json.loads(raw.decode("utf-8"))
    assert [r["clause_id"] for r in rows] == [A9, D1]
    d1 = load_checks(root)[1]
    assert isinstance(d1, HumanCheck) and (d1.result, d1.note) == ("KHONG_DAT", "ba")
    assert len(d1.checked_on) == 10


def test_stale_check_is_listed_apart_and_counts_nowhere(tmp_path, monkeypatch, capsys):
    root = _setup(tmp_path, monkeypatch)
    assert _check(root, A9) == 0
    monkeypatch.setenv("HSTK_PACK_DIR", str(pending_pack_dir(tmp_path)))  # the pack no longer runs it
    md = _audit(root, "s")
    assert "Mục kiểm có người còn mở: 0 · đã kiểm đạt: 0 · đã kiểm không đạt: 0" in capsys.readouterr().out
    stale = _section(md, "Kết quả kiểm có người không còn áp dụng")
    assert A9 in stale and "DAT" in stale
    assert A9 not in _section(md, "Mục kiểm có người đã kiểm: đạt")


def test_audit_with_corrupt_check_file_exits_2(tmp_path, monkeypatch, capsys):
    root = _setup(tmp_path, monkeypatch)
    (root / "_hstk" / "phat_hien").mkdir(parents=True, exist_ok=True)
    (root / CHECK_FILE).write_text("{không phải danh sách}", encoding="utf-8")
    assert main(["audit", str(root), "--run-id", "x"]) == 2
    assert "kiem_nguoi.json" in capsys.readouterr().out


def test_record_check_rejects_blank_checker_and_note(tmp_path, monkeypatch):
    root = _setup(tmp_path, monkeypatch)
    with pytest.raises(ValueError, match="--by"):
        record_check(root, A9, "DAT", "  ", "ghi chú")
    with pytest.raises(ValueError, match="--note"):
        record_check(root, A9, "DAT", "x", "  ")
    assert not (root / CHECK_FILE).exists()


def test_check_and_waive_refuse_an_incomplete_profile(tmp_path, monkeypatch, capsys):
    from hstk.profile import load_profile, save_profile

    root = _setup(tmp_path, monkeypatch)
    p = load_profile(root)
    p.classified_ok = False
    save_profile(p)
    assert _check(root, A9) == 2
    out = capsys.readouterr().out
    assert "chưa đạt" in out and "độ mật" in out
    assert not (root / CHECK_FILE).exists()
    assert main(["waive", str(root), "abc", "--reason", "r"]) == 2
    assert "độ mật" in capsys.readouterr().out
    assert not (root / "_hstk" / "phat_hien" / "giu_nguyen.json").exists()


def test_report_escapes_checker_name(tmp_path, monkeypatch):
    root = _setup(tmp_path, monkeypatch)
    assert _check(root, A9, by="A | B") == 0
    md = _audit(root, "e")
    assert "kiểm bởi A " + chr(92) + "| B" in md


# ---- A4: a check is bound to the edition and text of the clause it was recorded for -------------

def _rebuilt_pack_dir(tmp_path, name, scope=None, edition=None):
    """A consistent approved pack dir whose HUMAN_A9 clause has another scope (and/or whose pack edition changed)."""
    from audit_helpers import consistent_pack_dir

    def mutate(pack):
        if pack["pack_id"] != "NOI_BO_WX":
            return
        for c in pack["clauses"]:
            if c["clause_id"] == A9 and scope:
                c["scope"] = scope
        if edition:
            pack["edition"] = edition

    return consistent_pack_dir(tmp_path / name, mutate=mutate)


def test_record_stores_edition_and_clause_hash(tmp_path, monkeypatch):
    from hstk.rulepack import load_packs
    from hstk import packcheck

    root = _setup(tmp_path, monkeypatch)
    assert _check(root, A9) == 0
    (check,) = load_checks(root)
    clause = next(c for c in load_packs(approved_pack_dir(tmp_path / "x"), ["NOI_BO_WX.json"])[0].clauses
                  if c.clause_id == A9)
    assert check.pack_edition == "2026.2"
    assert check.clause_sha256 == packcheck.clause_sha256(clause.model_dump(mode="json"))


def test_check_does_not_apply_after_the_clause_scope_changes(tmp_path, monkeypatch, capsys):
    root = _setup(tmp_path, monkeypatch)
    assert _check(root, A9) == 0
    _audit(root, "a")
    assert "đã kiểm đạt: 1" in capsys.readouterr().out
    monkeypatch.setenv("HSTK_PACK_DIR", str(_rebuilt_pack_dir(tmp_path, "packs_b", scope="A9: phạm vi mới")))
    md = _audit(root, "b")
    assert "đã kiểm đạt: 0" in capsys.readouterr().out
    assert A9 in _section(md, "Mục kiểm có người còn mở")
    assert A9 not in _section(md, "Mục kiểm có người đã kiểm: đạt")
    assert A9 in _section(md, "Kết quả kiểm có người không còn áp dụng")


def test_check_does_not_apply_after_the_pack_edition_changes(tmp_path, monkeypatch, capsys):
    root = _setup(tmp_path, monkeypatch)
    assert _check(root, A9) == 0
    monkeypatch.setenv("HSTK_PACK_DIR", str(_rebuilt_pack_dir(tmp_path, "packs_c", edition="2026.3")))
    md = _audit(root, "c")
    assert "đã kiểm đạt: 0" in capsys.readouterr().out
    assert A9 in _section(md, "Kết quả kiểm có người không còn áp dụng")


def test_record_without_binding_fields_is_not_counted(tmp_path, monkeypatch, capsys):
    root = _setup(tmp_path, monkeypatch)
    assert _check(root, A9) == 0
    path = root / CHECK_FILE
    rows = json.loads(path.read_text(encoding="utf-8"))
    for row in rows:
        del row["pack_edition"], row["clause_sha256"]  # a record made before the binding existed
    path.write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
    assert load_checks(root)[0].pack_edition == ""
    md = _audit(root, "d")
    assert "đã kiểm đạt: 0" in capsys.readouterr().out
    assert A9 in _section(md, "Kết quả kiểm có người không còn áp dụng")
    assert A9 in _section(md, "Mục kiểm có người còn mở")
