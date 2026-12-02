from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

from audit_helpers import approved_pack_dir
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


def test_cli_pending_clauses_visible(tmp_path, monkeypatch, capsys):
    root = tmp_path / "d"
    make_fake_dossier(root, retired_term=2)
    monkeypatch.delenv("HSTK_PACK_DIR", raising=False)
    assert main(["audit", str(root), "--run-id", "p"]) == 0
    out = capsys.readouterr().out
    assert "17 luật máy chưa được duyệt nên chưa chạy" in out
    assert "Phát hiện của luật máy: 0" in out
    rep = (root / "_hstk" / "bao_cao" / "AUDIT_p.md").read_text(encoding="utf-8")
    assert "17 luật máy chưa được duyệt nên chưa chạy" in rep


def test_cli_vietnamese_path_and_cp1252_console(tmp_path):
    root = tmp_path / "Dấu T hồ sơ"
    make_fake_dossier(root, retired_term=2)
    lib = Path(__file__).resolve().parents[1] / "lib"
    env = {**os.environ, "PYTHONIOENCODING": "cp1252",
           "HSTK_PACK_DIR": str(approved_pack_dir(tmp_path)),
           "PYTHONPATH": str(lib) + os.pathsep + os.environ.get("PYTHONPATH", "")}
    r = subprocess.run([sys.executable, "-m", "hstk", "audit", str(root), "--run-id", "v"],
                       env=env, capture_output=True, timeout=300)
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
