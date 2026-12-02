"""Plain-text helper shared by extractors and rules."""
from __future__ import annotations

import unicodedata


def nfc(s: str | None) -> str:
    """Unicode NFC, so composed and decomposed Vietnamese letters compare equal."""
    return unicodedata.normalize("NFC", s or "")
