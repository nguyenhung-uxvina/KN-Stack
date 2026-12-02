"""Stable, path-free descriptions of extraction errors (finding ids are built from them)."""
from __future__ import annotations

import re
from pathlib import Path

_SEP = "[\\\\/]"  # one backslash or slash
_ABS_PATH = re.compile(rf"(?:[A-Za-z]:)?{_SEP}+(?:[^\\/\s:'\"]+{_SEP}+)+([^\\/\s:'\"]+)")
_TMP_NAME = re.compile(rf"hstk_oda_\w+{_SEP}?")


def scrub(text: str, root: str | Path | None = None) -> str:
    """text without the dossier root, with other absolute paths reduced to file names, temp-dir names removed."""
    msg = str(text)
    if root:
        base = str(Path(root))
        for variant in {base, base.replace("\\", "/"), base.replace("/", "\\")}:
            msg = re.sub(re.escape(variant) + _SEP + "?", "", msg, flags=re.IGNORECASE)
    msg = _TMP_NAME.sub("", msg)
    msg = _ABS_PATH.sub(r"\1", msg)
    return " ".join(msg.split())


def describe(exc: BaseException, root: str | Path | None = None) -> str:
    """'<ExceptionType>: <message>', location-free, so the same fault gives the same text in any folder."""
    msg = scrub(str(exc), root)
    return f"{type(exc).__name__}: {msg}" if msg else type(exc).__name__
