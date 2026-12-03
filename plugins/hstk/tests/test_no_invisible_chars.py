from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# Written as escapes so this file itself stays clean.
FORBIDDEN = {"\u00a0": "U+00A0", "\u200b": "U+200B", "\u200c": "U+200C", "\u200d": "U+200D", "\ufeff": "U+FEFF"}


def test_no_invisible_characters_in_sources():
    bad = []
    for path in sorted(ROOT.rglob("*")):
        if path.suffix not in (".py", ".md", ".json") or not path.is_file() or "__pycache__" in path.parts:
            continue
        text = path.read_bytes().decode("utf-8")
        for lineno, line in enumerate(text.split("\n"), 1):
            for ch, name in FORBIDDEN.items():
                if ch in line:
                    bad.append(f"{path.relative_to(ROOT).as_posix()}:{lineno}: {name}")
    assert not bad, "ký tự ẩn trong mã nguồn:\n" + "\n".join(bad)
