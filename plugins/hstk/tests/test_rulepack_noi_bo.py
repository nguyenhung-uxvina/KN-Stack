import json
import re
from pathlib import Path

import hstk.rules  # noqa: F401
from hstk.contracts import ApprovalStatus, CheckKind, RulePack
from hstk.engine import REGISTRY

PACK = Path(__file__).resolve().parents[1] / "rulepacks" / "NOI_BO_WX.json"


def test_pack_valid():
    text = PACK.read_text(encoding="utf-8")
    pack = RulePack.model_validate_json(text)
    machine = [c for c in pack.clauses if c.check_kind == CheckKind.MACHINE]
    assert len(machine) == 17
    for c in machine:
        assert c.rule_id in REGISTRY
        assert c.clause_id == f"NOI_BO_WX:{c.rule_id}"
        assert len(c.test_cases) >= 2
    assert all(c.approval_status == ApprovalStatus.PENDING for c in pack.clauses)
    assert not re.search(r"\d\d\.BM-", text)
    ids = {c.clause_id for c in pack.clauses}
    for code in ("A9", "B2", "B3", "C2", "D1", "D7", "E1", "E3", "F1", "F4"):
        assert f"NOI_BO_WX:HUMAN_{code}" in ids
    json.loads(text)


def test_pack_generator_reproduces_file(tmp_path):
    import sys
    sys.path.insert(0, str(PACK.parents[1] / "tools"))
    import build_noi_bo_pack

    out = tmp_path / "out.json"
    build_noi_bo_pack.main(out)
    assert out.read_text(encoding="utf-8").rstrip("\n") == PACK.read_text(encoding="utf-8").rstrip("\n")
    assert not re.search(r"\d\d\.BM-", Path(build_noi_bo_pack.__file__).read_text(encoding="utf-8"))


def test_scopes_state_what_is_checked():
    pack = RulePack.model_validate_json(PACK.read_text(encoding="utf-8"))
    by_rule = {c.rule_id: c for c in pack.clauses if c.rule_id}
    t, line = by_rule["TEXT_HEIGHT_STANDARD"], by_rule["LINE_STYLE_STANDARD"]
    assert "Chữ ngoài khoảng kiểm không được luật này kiểm." in t.scope
    assert "Chữ ngoài khoảng kiểm không được luật này kiểm." in t.source_quote
    assert "Nét khuất, đường tâm vẽ trên lớp khác không được luật này kiểm." in line.scope
    assert "Nét khuất, đường tâm vẽ trên lớp khác không được luật này kiểm." in line.source_quote


def test_every_test_case_names_an_existing_test():
    tests_dir = Path(__file__).resolve().parent
    defined = set()
    for p in tests_dir.glob("test_*.py"):
        defined |= set(re.findall(r"^def (test_\w+)\(", p.read_text(encoding="utf-8"), re.MULTILINE))
    pack = RulePack.model_validate_json(PACK.read_text(encoding="utf-8"))
    missing = [(c.clause_id, tc["name"]) for c in pack.clauses for tc in c.test_cases
               if tc["name"].split("[", 1)[0] not in defined]
    assert missing == []


def test_active_json_is_gone():
    import hstk.rulepack

    assert not (PACK.parent / "active.json").exists()
    assert not hasattr(hstk.rulepack, "load_active")
