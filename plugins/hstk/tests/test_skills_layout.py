import re
from pathlib import Path

import pytest

SKILLS = Path(__file__).resolve().parents[1] / "skills"


def _frontmatter(path: Path) -> dict[str, str]:
    text = path.read_text(encoding="utf-8")
    assert text.startswith("---\n"), f"{path} thiếu frontmatter"
    block = text.split("\n---", 1)[0][4:]
    return dict(line.split(":", 1) for line in block.splitlines() if ":" in line)


@pytest.mark.parametrize("name", ["hstk-init", "hstk-audit"])
def test_skill_frontmatter(name):
    fm = _frontmatter(SKILLS / name / "SKILL.md")
    assert fm["name"].strip() == name
    assert fm["description"].strip().strip('"')


def test_shared_reference_exists():
    assert (SKILLS / "hstk-shared" / "references" / "khuon-ho-so.md").is_file()


@pytest.mark.parametrize("name", ["hstk-init", "hstk-audit"])
def test_skill_points_to_package_and_reference(name):
    text = (SKILLS / name / "SKILL.md").read_text(encoding="utf-8")
    assert "PYTHONPATH" in text and "KNSTACK_DIR" in text and "plugins/hstk/lib" in text
    assert "hstk-shared/references/khuon-ho-so.md" in text


def test_no_real_codes_in_skills():
    for p in SKILLS.rglob("*"):
        if p.is_file():
            assert not re.search(r"\d\d\.BM-", p.read_text(encoding="utf-8")), p
