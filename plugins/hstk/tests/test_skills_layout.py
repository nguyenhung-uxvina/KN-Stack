import re
from pathlib import Path

import pytest

SKILLS = Path(__file__).resolve().parents[1] / "skills"


def _frontmatter(path: Path) -> dict[str, str]:
    text = path.read_text(encoding="utf-8")
    assert text.startswith("---\n"), f"{path} thiếu frontmatter"
    block = text.split("\n---", 1)[0][4:]
    return dict(line.split(":", 1) for line in block.splitlines() if ":" in line)


@pytest.mark.parametrize("name", ["hstk-init", "hstk-audit", "hstk-luat"])
def test_skill_frontmatter(name):
    fm = _frontmatter(SKILLS / name / "SKILL.md")
    assert fm["name"].strip() == name
    assert fm["description"].strip().strip('"')


def test_shared_reference_exists():
    assert (SKILLS / "hstk-shared" / "references" / "khuon-ho-so.md").is_file()


@pytest.mark.parametrize("name", ["hstk-init", "hstk-audit", "hstk-luat"])
def test_skill_points_to_package_and_reference(name):
    text = (SKILLS / name / "SKILL.md").read_text(encoding="utf-8")
    assert "PYTHONPATH" in text and "KNSTACK_DIR" in text and "plugins/hstk/lib" in text
    assert "hstk-shared/references/khuon-ho-so.md" in text


def test_no_real_codes_in_skills():
    for p in SKILLS.rglob("*"):
        if p.is_file():
            assert not re.search(r"\d\d\.BM-", p.read_text(encoding="utf-8")), p


def test_skill_text_corrections():
    audit = (SKILLS / "hstk-audit" / "SKILL.md").read_text(encoding="utf-8")
    init = (SKILLS / "hstk-init" / "SKILL.md").read_text(encoding="utf-8")
    readme = (SKILLS.parent / "README.md").read_text(encoding="utf-8")
    assert "ba con số" not in audit and "ba con số" not in readme
    assert "sáu" in audit and "chưa được duyệt nên chưa chạy" in audit and "không có nghĩa là đạt" in audit
    assert "init --force" in audit and "''" in audit and ";$env:PYTHONPATH" in audit
    assert "14/01/2026" in init and "khoản 2 Điều 63" in init
    assert "setup.sh --install" not in readme and "3.12" in readme and "3.11" not in readme


def test_skill_text_final_review_wording():
    audit = (SKILLS / "hstk-audit" / "SKILL.md").read_text(encoding="utf-8")
    init = (SKILLS / "hstk-init" / "SKILL.md").read_text(encoding="utf-8")
    changelog = (SKILLS.parent / "CHANGELOG.md").read_text(encoding="utf-8")
    assert "ba con số" not in changelog
    assert "JSONL" in audit and "handle" in audit and "(tờ, tệp, handle)" not in audit
    assert "*.json" in init and "HSTK_PACK_DIR" in init


def test_luat_skill_content():
    text = (SKILLS / "hstk-luat" / "SKILL.md").read_text(encoding="utf-8")
    for needle in ("luat list", "luat diff", "luat verify-request", "luat verify-import", "luat approve", "--note",
                   "Antigravity", "khớp", "lệch", "bất đồng", "VERIFIED", "câu quy phạm", "ví dụ minh hoạ",
                   "cách hiểu của người dựng luật", "nguyên văn"):
        assert needle in text, needle
    assert "Không bao giờ đánh dấu `VERIFIED` bằng tay" in text


def test_init_skill_asks_for_documents_symbol_and_industry_code():
    init = (SKILLS / "hstk-init" / "SKILL.md").read_text(encoding="utf-8")
    for needle in ("`documents`", "`product_symbol`", "`industry_code`", "Tệp Word chưa khai trong bản khai"):
        assert needle in init, needle


def test_wave_docs_and_skill_wording():
    root = SKILLS.parent
    readme = (root / "README.md").read_text(encoding="utf-8")
    changelog = (root / "CHANGELOG.md").read_text(encoding="utf-8")
    luat = (SKILLS / "hstk-luat" / "SKILL.md").read_text(encoding="utf-8")
    khuon = (SKILLS / "hstk-shared" / "references" / "khuon-ho-so.md").read_text(encoding="utf-8")
    assert "đặt mọi điều khoản về PENDING" in readme and "approvals/_lich_su/" in readme and "`lxml`" in readme
    assert "bài kiểm thử cấy lỗi Word cũng cần `lxml`" in readme
    assert "giữ nguyên `sheet_ref_regex` cũ" in changelog and "Đợt sửa cuối" in changelog
    assert "ĐK (điều kiện kỹ thuật)" in khuon and "đặc tính kỹ thuật" not in khuon
    assert "hstk.packcheck.content_sha256" in luat and "ấn bản cũ hơn đã duyệt gần nhất" in luat
    assert "Không bắt buộc chạy `diff` trước lần `approve` đầu tiên" in luat
