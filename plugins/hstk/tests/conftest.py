import sys
from pathlib import Path

import pytest

LIB = Path(__file__).resolve().parents[1] / "lib"
if str(LIB) not in sys.path:
    sys.path.insert(0, str(LIB))


@pytest.fixture(autouse=True)
def _no_real_oda_converter(monkeypatch, tmp_path_factory):
    """No test may start the real ODA converter; tests that need a converter point HSTK_ODA at a stub."""
    nope = str(tmp_path_factory.getbasetemp() / "khong_co_oda.exe")
    monkeypatch.setenv("HSTK_ODA", nope)
    import hstk.extract.combined as combined

    monkeypatch.setattr(combined, "DEFAULT_ODA", nope)
