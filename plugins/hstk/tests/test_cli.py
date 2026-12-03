from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from audit_helpers import approved_pack_dir, pending_pack_dir
from fake_dossier import make_fake_dossier

from hstk.cli import main
from hstk.profile import load_profile, save_profile


def _approved(tmp_path, monkeypatch):
    monkeypatch.setenv("HSTK_PACK_DIR", str(approved_pack_dir(tmp_path)))


def test_cli_audit_writes_three_files(tmp_path, monkeypatch, capsys):
    root = tmp_path / "d"
    make_fake_dossier(root, retired_term=2)
    _approved(tmp_path, monkeypatch)
    assert main(["audit", str(root), "--run-id", "t1"]) == 0
    h = root / "_hstk"
    assert (h / "du_kien" / "t1.jsonl").is_file()
    assert (h / "phat_hien" / "t1.jsonl").is_file()
    text = (h / "bao_cao" / "AUDIT_t1.md").read_text(encoding="utf-8")
    assert "Phát hiện của luật máy" in text
    assert "Phát hiện của luật máy" in capsys.readouterr().out


def test_cli_same_run_twice_same_findings(tmp_path, monkeypatch):
    root = tmp_path / "d"
    make_fake_dossier(root, retired_term=2)
    _approved(tmp_path, monkeypatch)
    assert main(["audit", str(root), "--run-id", "a"]) == 0
    assert main(["audit", str(root), "--run-id", "b"]) == 0
    h = root / "_hstk"
    fa = (h / "phat_hien" / "a.jsonl").read_bytes()
    assert fa and fa == (h / "phat_hien" / "b.jsonl").read_bytes()
    assert (h / "du_kien" / "a.jsonl").read_bytes() == (h / "du_kien" / "b.jsonl").read_bytes()


def test_cli_refuses_unconfirmed_classification(tmp_path, monkeypatch, capsys):
    root = tmp_path / "d"
    p = make_fake_dossier(root)
    p.classified_ok = False
    save_profile(p)
    _approved(tmp_path, monkeypatch)
    assert main(["audit", str(root), "--run-id", "t1"]) == 2
    assert not (root / "_hstk" / "du_kien").exists()
    assert "độ mật" in capsys.readouterr().out


def test_cli_unknown_folder(tmp_path, capsys):
    assert main(["audit", str(tmp_path / "khong_co")]) == 2
    assert capsys.readouterr().out.strip()


BANNER = ("CHƯA CÓ LUẬT NÀO CHẠY — 22 luật máy và 17 mục kiểm có người chưa được duyệt. "
          "Kết quả dưới đây không nói lên hồ sơ đạt hay không.")
PARTIAL = "1 luật máy chưa được duyệt nên chưa chạy; 1 mục kiểm có người chưa được duyệt"


def test_cli_pending_clauses_visible(tmp_path, monkeypatch, capsys):
    root = tmp_path / "d"
    make_fake_dossier(root, retired_term=2)
    monkeypatch.setenv("HSTK_PACK_DIR", str(pending_pack_dir(tmp_path)))
    assert main(["audit", str(root), "--run-id", "p"]) == 0
    out = capsys.readouterr().out
    assert out.splitlines()[0] == BANNER
    assert "Phát hiện của luật máy: 0" in out
    rep = (root / "_hstk" / "bao_cao" / "AUDIT_p.md").read_text(encoding="utf-8")
    lines = rep.splitlines()
    assert lines[0].startswith("# ")
    assert f"**{BANNER}**" in "\n".join(lines[1:4])


def _pack_with_pending(tmp_path, kinds):
    d = approved_pack_dir(tmp_path)
    f = d / "NOI_BO_WX.json"
    data = json.loads(f.read_text(encoding="utf-8"))
    for kind in kinds:
        next(c for c in data["clauses"] if c["check_kind"] == kind)["approval_status"] = "PENDING"
    f.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return d


def test_cli_partial_pending_note_no_banner(tmp_path, monkeypatch, capsys):
    root = tmp_path / "d"
    make_fake_dossier(root, retired_term=2)
    monkeypatch.setenv("HSTK_PACK_DIR", str(_pack_with_pending(tmp_path, ["MACHINE", "HUMAN"])))
    assert main(["audit", str(root), "--run-id", "q"]) == 0
    out = capsys.readouterr().out
    assert "CHƯA CÓ LUẬT NÀO CHẠY" not in out
    assert PARTIAL in out
    assert PARTIAL in (root / "_hstk" / "bao_cao" / "AUDIT_q.md").read_text(encoding="utf-8")


def _listing(*roots: Path) -> list[list[str]]:
    return [sorted(p.relative_to(r).as_posix() for p in r.rglob("*")) for r in roots]


def test_cli_root_mismatch_refused(tmp_path, monkeypatch, capsys):
    a, b = tmp_path / "a", tmp_path / "b"
    make_fake_dossier(a)
    shutil.copytree(a, b)  # b/_hstk/ho_so.json still says root = a
    _approved(tmp_path, monkeypatch)
    before = _listing(a, b)
    assert main(["audit", str(b), "--run-id", "m"]) == 2
    out = capsys.readouterr().out
    assert str(a.resolve()) in out and str(b.resolve()) in out and "init --force" in out
    assert _listing(a, b) == before


def test_cli_missing_profile(tmp_path, capsys):
    (tmp_path / "d").mkdir()
    assert main(["audit", str(tmp_path / "d")]) == 2
    out = capsys.readouterr().out
    assert "ho_so.json" in out and "init" in out
    assert "WinError" not in out and "No such" not in out


def test_cli_invalid_profile_json(tmp_path, monkeypatch, capsys):
    root = tmp_path / "d"
    make_fake_dossier(root)
    (root / "_hstk" / "ho_so.json").write_text('{"product_name": 1}', encoding="utf-8")
    _approved(tmp_path, monkeypatch)
    assert main(["audit", str(root), "--run-id", "x"]) == 2
    assert "ho_so.json" in capsys.readouterr().out
    assert not (root / "_hstk" / "du_kien").exists()


@pytest.mark.parametrize("content", ["{không phải json", '[{"finding_id": 1}]', '{"a": 1}'])
def test_cli_corrupt_waiver_file(tmp_path, monkeypatch, capsys, content):
    root = tmp_path / "d"
    make_fake_dossier(root)
    (root / "_hstk" / "phat_hien").mkdir(parents=True, exist_ok=True)
    (root / "_hstk" / "phat_hien" / "giu_nguyen.json").write_text(content, encoding="utf-8")
    _approved(tmp_path, monkeypatch)
    assert main(["audit", str(root), "--run-id", "x"]) == 2
    assert "giu_nguyen.json" in capsys.readouterr().out
    assert not (root / "_hstk" / "du_kien").exists()
    assert main(["waive", str(root), "abc", "--reason", "r"]) == 2


def test_cli_corrupt_pack(tmp_path, monkeypatch, capsys):
    root = tmp_path / "d"
    make_fake_dossier(root)
    d = approved_pack_dir(tmp_path)
    (d / "NOI_BO_WX.json").write_text('{"pack_id": 5}', encoding="utf-8")
    monkeypatch.setenv("HSTK_PACK_DIR", str(d))
    assert main(["audit", str(root), "--run-id", "x"]) == 2
    assert "NOI_BO_WX.json" in capsys.readouterr().out
    assert not (root / "_hstk" / "du_kien").exists()


@pytest.mark.parametrize("bad", ["a/b", "a\\b", "a:b", " x", "x ", ".x", "x.", "a\x01b", ""])
def test_cli_rejects_bad_run_id(tmp_path, monkeypatch, bad):
    root = tmp_path / "d"
    make_fake_dossier(root)
    _approved(tmp_path, monkeypatch)
    assert main(["audit", str(root), "--run-id", bad]) == 2
    assert not (root / "_hstk" / "du_kien").exists()
    assert not (root / "_hstk" / "bao_cao").exists()


def test_waive_rejects_blank(tmp_path):
    root = tmp_path / "d"
    make_fake_dossier(root)
    assert main(["waive", str(root), "  ", "--reason", "r"]) == 2
    assert main(["waive", str(root), "abc", "--reason", "  "]) == 2
    assert not (root / "_hstk" / "phat_hien" / "giu_nguyen.json").exists()


def test_cli_outputs_use_lf_newlines(tmp_path, monkeypatch):
    root = tmp_path / "d"
    make_fake_dossier(root, retired_term=2)
    _approved(tmp_path, monkeypatch)
    assert main(["audit", str(root), "--run-id", "n"]) == 0
    assert main(["waive", str(root), "abc", "--reason", "r"]) == 0
    h = root / "_hstk"
    for f in (h / "du_kien" / "n.jsonl", h / "phat_hien" / "n.jsonl",
              h / "bao_cao" / "AUDIT_n.md", h / "phat_hien" / "giu_nguyen.json"):
        assert b"\r\n" not in f.read_bytes(), f.name


def test_cli_vietnamese_path_and_cp1252_console(tmp_path):
    root = tmp_path / "Dấu T hồ sơ"
    make_fake_dossier(root, retired_term=2)
    lib = Path(__file__).resolve().parents[1] / "lib"
    env = {**os.environ, "PYTHONIOENCODING": "cp1252",
           "HSTK_PACK_DIR": str(approved_pack_dir(tmp_path)),
           "HSTK_ODA": str(tmp_path / "khong_co_oda.exe"),
           "PYTHONPATH": str(lib) + os.pathsep + os.environ.get("PYTHONPATH", "")}
    r = subprocess.run([sys.executable, "-m", "hstk", "audit", str(root), "--run-id", "v"],
                       env=env, capture_output=True, timeout=300, stdin=subprocess.DEVNULL)
    assert r.returncode == 0, r.stderr.decode("utf-8", "replace")
    assert b"UnicodeEncodeError" not in r.stderr
    assert (root / "_hstk" / "bao_cao" / "AUDIT_v.md").is_file()


def _hashes(root: Path) -> dict[str, str]:
    return {p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(root.rglob("*"))
            if p.is_file() and "_hstk" not in p.relative_to(root).parts}


def test_audit_does_not_modify_dossier(tmp_path, monkeypatch):
    root = tmp_path / "d"
    make_fake_dossier(root, retired_term=2)
    _approved(tmp_path, monkeypatch)
    before = _hashes(root)
    assert before
    assert main(["audit", str(root), "--run-id", "t"]) == 0
    assert _hashes(root) == before


def test_waive_cli_then_audit(tmp_path, monkeypatch):
    root = tmp_path / "d"
    make_fake_dossier(root, retired_term=2)
    _approved(tmp_path, monkeypatch)
    assert main(["audit", str(root), "--run-id", "1"]) == 0
    rows = [json.loads(x) for x in
            (root / "_hstk" / "phat_hien" / "1.jsonl").read_text(encoding="utf-8").splitlines()]
    fid = next(r["finding_id"] for r in rows if r["result"] == "FAIL")
    assert main(["waive", str(root), fid, "--reason", "giữ nguyên vì lý do X"]) == 0
    assert main(["audit", str(root), "--run-id", "2"]) == 0
    rep = (root / "_hstk" / "bao_cao" / "AUDIT_2.md").read_text(encoding="utf-8")
    assert "giữ nguyên vì lý do X" in rep


def test_init_writes_draft_once(tmp_path, capsys):
    root = tmp_path / "d"
    make_fake_dossier(root)
    (root / "_hstk" / "ho_so.json").unlink()
    assert main(["init", str(root)]) == 0
    assert "product_name" in capsys.readouterr().out
    assert load_profile(root).product_name == ""
    p = load_profile(root)
    p.product_name = "X"
    save_profile(p)
    assert main(["init", str(root)]) == 0
    assert load_profile(root).product_name == "X"
    assert main(["init", str(root), "--force"]) == 0
    assert load_profile(root).product_name == ""


def test_cli_bad_profile_value_exit_2_one_line(tmp_path, monkeypatch, capsys):
    root = tmp_path / "d"
    p = make_fake_dossier(root)
    path = root / "_hstk" / "ho_so.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    data["code_regex"] = r"99\.(XX"
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    _approved(tmp_path, monkeypatch)
    assert main(["audit", str(root), "--run-id", "bad"]) == 2
    out = capsys.readouterr().out.strip()
    assert "code_regex" in out and len(out.splitlines()) == 1
    assert "Traceback" not in out


def test_cli_unexpected_error_is_one_line_exit_2(tmp_path, monkeypatch, capsys):
    root = tmp_path / "d"
    make_fake_dossier(root)
    _approved(tmp_path, monkeypatch)
    import hstk.extract as ex

    def boom(profile):
        raise KeyError("boom")

    monkeypatch.setattr(ex, "extract_all", boom)
    monkeypatch.delenv("HSTK_DEBUG", raising=False)
    assert main(["audit", str(root), "--run-id", "x"]) == 2
    out = capsys.readouterr().out
    assert out.startswith("Lỗi không lường trước: KeyError:") and len(out.strip().splitlines()) == 1
    monkeypatch.setenv("HSTK_DEBUG", "1")
    with pytest.raises(KeyError):
        main(["audit", str(root), "--run-id", "y"])


def _run_ids(root):
    rows = [json.loads(x) for x in
            (root / "_hstk" / "phat_hien" / "1.jsonl").read_text(encoding="utf-8").splitlines()]
    return [r["finding_id"] for r in rows if r["result"] == "FAIL"]


def test_waive_warns_only_for_unknown_finding(tmp_path, monkeypatch, capsys):
    root = tmp_path / "d"
    make_fake_dossier(root, retired_term=2)
    _approved(tmp_path, monkeypatch)
    assert main(["audit", str(root), "--run-id", "1"]) == 0
    fid = _run_ids(root)[0]
    capsys.readouterr()
    assert main(["waive", str(root), fid, "--reason", "r"]) == 0
    assert "Cảnh báo" not in capsys.readouterr().out
    assert main(["waive", str(root), "khongcoma", "--reason", "r"]) == 0
    out = capsys.readouterr().out
    assert "Cảnh báo" in out and "khongcoma" in out and "Đã ghi quyết định" in out


def test_waive_uses_most_recent_run_only(tmp_path, monkeypatch, capsys):
    root = tmp_path / "d"
    make_fake_dossier(root)
    d = root / "_hstk" / "phat_hien"
    d.mkdir(parents=True, exist_ok=True)
    (d / "old.jsonl").write_text(json.dumps({"finding_id": "abc", "result": "FAIL"}) + "\n", encoding="utf-8")
    (d / "new.jsonl").write_text(json.dumps({"finding_id": "xyz", "result": "FAIL"}) + "\n", encoding="utf-8")
    os.utime(d / "old.jsonl", (1_000_000, 1_000_000))
    os.utime(d / "new.jsonl", (2_000_000, 2_000_000))
    assert main(["waive", str(root), "xyz", "--reason", "r"]) == 0
    assert "Cảnh báo" not in capsys.readouterr().out
    assert main(["waive", str(root), "abc", "--reason", "r"]) == 0
    assert "Cảnh báo" in capsys.readouterr().out


def test_waive_without_any_run_warns(tmp_path, capsys):
    root = tmp_path / "d"
    make_fake_dossier(root)
    assert main(["waive", str(root), "abc", "--reason", "r"]) == 0
    assert "Cảnh báo" in capsys.readouterr().out


def test_waive_refuses_root_mismatch(tmp_path, capsys):
    root = tmp_path / "d"
    make_fake_dossier(root)
    copy = tmp_path / "copy"
    shutil.copytree(root, copy)
    assert main(["waive", str(copy), "abc", "--reason", "r"]) == 2
    assert "root" in capsys.readouterr().out
    assert not (copy / "_hstk" / "phat_hien" / "giu_nguyen.json").exists()


def test_waive_without_profile_is_an_error(tmp_path, capsys):
    (tmp_path / "d").mkdir()
    assert main(["waive", str(tmp_path / "d"), "abc", "--reason", "r"]) == 2
    assert "ho_so.json" in capsys.readouterr().out


def test_cli_audit_report_lists_clauses_not_applicable_without_documents(tmp_path, monkeypatch, capsys):
    root = tmp_path / "d"
    make_fake_dossier(root)  # no documents declared: the five document clauses cannot apply
    _approved(tmp_path, monkeypatch)
    assert main(["audit", str(root), "--run-id", "na"]) == 0
    text = (root / "_hstk" / "bao_cao" / "AUDIT_na.md").read_text(encoding="utf-8")
    section = text[text.index("## Điều khoản không áp dụng vì bản khai hồ sơ chưa khai"):]
    section = section[: section.find(chr(10) + "## ", 5)]
    for rule_id in ("DOC_READABLE", "DOC_CODE_IN_TREE", "DOC_RETIRED_TERM_ABSENT", "DOC_ABSENT_DOC_REF",
                    "COVER_SYMBOL_MATCH_BODY"):
        assert f"NOI_BO_WX:{rule_id} — chưa khai «documents»" in section
    assert "không áp dụng vì bản khai chưa khai: " in capsys.readouterr().out
