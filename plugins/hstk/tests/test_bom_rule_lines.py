"""Bill rows by table rule lines (Đợt 3): a cell written over several text lines stays one cell. Fake data."""
import ezdxf
from fake_dossier import make_fake_dossier

from hstk.extract.bom import extract_bom

W = 3700  # table width (drawing units, 20 per mm)
COLS = (300, 700, 1500, 3000, 3400, 4000)  # column lines x


def _sheet(path, rows, *, lines=True):
    """rows: list of (row height, [(column index, [text lines])])."""
    doc = ezdxf.new("R2010")
    doc.blocks.new("KhungIn A4").add_lwpolyline([(0, 0), (4200, 0), (4200, 5940), (0, 5940)], close=True)
    msp = doc.modelspace()
    msp.add_blockref("KhungIn A4", (0, 0))
    y = 5000
    if lines:
        msp.add_line((300, y), (300 + W, y))
    for h, cells in rows:
        for col, texts in cells:
            for k, t in enumerate(texts):
                msp.add_text(t, dxfattribs={"height": 50, "insert": (COLS[col] + 40, y - 70 - k * 90)})
        y -= h
        if lines:
            msp.add_line((300, y), (300 + W, y))
    if lines:
        for x in COLS:
            msp.add_line((x, y), (x, 5000))
        msp.add_line((300, 4000), (900, 4000))  # a short horizontal line is not a row line
    doc.saveas(path)


ROWS = [
    (200, [(0, ["01"]), (1, ["99.XX-00.00.01"]), (2, ["Vo composite soi thuy tinh,", "vach dau s = 5"]),
           (3, ["02"]), (4, ["Dinh muc theo", "quy trinh"])]),
    (200, [(0, ["02"]), (2, ["Thanh treo bia"]), (3, ["Theo bai"]), (4, ["B1/B2/B3: 22 / 14 /", "30"])]),
    (200, [(2, ["CHI TIET"])]),  # section title: dropped
    (200, [(0, ["03"]), (2, ["Bu long M5"]), (3, ["04"])]),
]


def _rows(tmp_path, **kw):
    p = make_fake_dossier(tmp_path / "d")
    _sheet(tmp_path / "s.dxf", ROWS, **kw)
    return [f.value["cells"] for f in extract_bom(p, tmp_path / "s.dxf", 3)]


def test_wrapped_cells_stay_in_their_row(tmp_path):
    assert _rows(tmp_path) == [
        ["01", "99.XX-00.00.01", "Vo composite soi thuy tinh, vach dau s = 5", "02", "Dinh muc theo quy trinh"],
        ["02", "Thanh treo bia", "Theo bai", "B1/B2/B3: 22 / 14 / 30"],
        ["03", "Bu long M5", "04"],
    ]


def test_without_rule_lines_rows_follow_text_height(tmp_path):
    rows = _rows(tmp_path, lines=False)
    # the old grouping: each text line is its own row, single non-digit lines are dropped
    assert ["01", "99.XX-00.00.01", "Vo composite soi thuy tinh,", "02", "Dinh muc theo"] in rows
    assert ["vach dau s = 5", "quy trinh"] in rows  # continuation lines become a row of their own


def test_fake_dossier_bill_is_unchanged(tmp_path):
    p = make_fake_dossier(tmp_path)
    from pathlib import Path

    dxf = next(q for q in sorted(Path(p.root).glob(p.sheet_dxf_glob)) if q.name.startswith("03_"))
    assert [f.value["cells"] for f in extract_bom(p, dxf, 3)] == [
        ["01", "99.XX-00.00.01", "Cum gia 1", "02"], ["02", "99.XX-00.00.02", "Cum gia 2", "01"]]
