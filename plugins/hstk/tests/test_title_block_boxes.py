"""Title block (Đợt 3): name never taken from a code; title-block region from the title-block INSERT; short
title blocks of continuation sheets carry no name. Fake data only."""
import ezdxf
import pytest
from fake_dossier import make_fake_dossier

from hstk.contracts import Fact, Locator
from hstk.engine import RuleContext
from hstk.extract.dxf_sheet import extract_sheet
from hstk.rules.sheets import text_height_standard, title_block_match_tree

H = 50  # 2.5 mm at 20 units/mm


def _sheet(path, *, name_h=H, short=False, low_note=False, product=None):
    doc = ezdxf.new("R2010")
    doc.blocks.new("KhungIn A4").add_lwpolyline([(0, 0), (4200, 0), (4200, 5940), (0, 5940)], close=True)
    tb = doc.blocks.new("khung ten phu" if short else "khung ten bang ke")
    tb.add_lwpolyline([(0, 0), (3700, 0), (3700, 600), (0, 600)], close=True)  # 30 mm high: 10 % of the frame
    msp = doc.modelspace()
    msp.add_blockref("KhungIn A4", (0, 0))
    msp.add_blockref(tb.name, (300, 100))
    if product:  # a product row on top of the title block, drawn before the name
        msp.add_mtext(product[0], dxfattribs={"char_height": product[1], "insert": (500, 680)})
    msp.add_mtext("99.XX-00.00.03", dxfattribs={"char_height": H, "insert": (500, 600)})
    if not short:
        msp.add_mtext("BANG KE GIA", dxfattribs={"char_height": name_h, "insert": (500, 400)})
    msp.add_mtext("1", dxfattribs={"char_height": H, "insert": (3500, 300)})
    msp.add_mtext("1", dxfattribs={"char_height": H, "insert": (3800, 300)})
    if low_note:  # a table row just above the title block, still in the bottom 21 % of the frame
        msp.add_mtext("17", dxfattribs={"char_height": H, "insert": (3900, 1000)})
    doc.saveas(path)


def _profile(tmp_path, **kw):
    p = make_fake_dossier(tmp_path)
    return p.model_copy(update={"code_regex": r"99\.XX-\d\d\.\d\d\.\d\d", **kw})


def _tb(facts):
    return next(f for f in facts if f.kind == "title_block").value


def test_name_is_never_the_code_even_when_as_tall(tmp_path):
    _sheet(tmp_path / "s.dxf")
    tb = _tb(extract_sheet(_profile(tmp_path / "d"), tmp_path / "s.dxf", 3))
    assert tb["name"] == "BANG KE GIA" and tb["code"] == "99.XX-00.00.03" and tb["continuation"] is False


def test_region_from_the_title_block_insert(tmp_path):
    _sheet(tmp_path / "s.dxf", low_note=True)
    old = _tb(extract_sheet(_profile(tmp_path / "a"), tmp_path / "s.dxf", 3))
    assert (old["sheet_no"], old["sheet_total"]) == (1, 17)  # the fraction region takes the table row in
    p = _profile(tmp_path / "b", title_block_prefix=["khung ten"])
    facts = extract_sheet(p, tmp_path / "s.dxf", 3)
    tb = _tb(facts)
    assert (tb["sheet_no"], tb["sheet_total"]) == (1, 1)
    row = next(f for f in facts if f.kind == "text" and f.value["text"] == "17")
    assert row.value["in_title_block"] is False


def test_continuation_title_block_has_no_name_and_is_not_compared(tmp_path):
    _sheet(tmp_path / "s.dxf", short=True)
    p = _profile(tmp_path / "d", title_block_prefix=["khung ten"], continuation_title_block_prefix=["khung ten phu"])
    facts = extract_sheet(p, tmp_path / "s.dxf", 3)
    tb = _tb(facts)
    assert tb["continuation"] is True and tb["name"] == ""
    tree = Fact(fact_id="tree_sheet:t:3", kind="tree_sheet", locator=Locator(document="t", sheet=3),
                value={"sheet": 3, "code": "99.XX-00.00.03", "name": "Bang ke gia", "paper": "A4",
                       "sheet_no": 1, "sheet_total": 1, "doc_type": "BL"}, extractor="t")
    ctx = RuleContext(p, facts + [tree])
    assert list(title_block_match_tree(ctx, None)) == []
    assert list(text_height_standard(ctx, None)) == []


def test_profile_without_title_block_prefix_keeps_the_region(tmp_path):
    _sheet(tmp_path / "s.dxf", low_note=True)
    p = _profile(tmp_path / "d", continuation_title_block_prefix=[])
    assert p.title_block_prefix == []
    assert _tb(extract_sheet(p, tmp_path / "s.dxf", 3))["sheet_total"] == 17


@pytest.mark.parametrize("doc_type,flagged", [("BK", False), ("SM", False), ("TC", False), ("BL", True)])
def test_table_sheets_skip_the_body_text_height_check(tmp_path, doc_type, flagged):
    p = _profile(tmp_path)
    text = Fact(fact_id="text:s:1", kind="text", locator=Locator(document="s", sheet=3),
                value={"text": "x", "height_mm": 3.0, "in_title_block": False}, extractor="t")
    tree = Fact(fact_id="tree_sheet:t:3", kind="tree_sheet", locator=Locator(document="t", sheet=3),
                value={"sheet": 3, "code": "c", "name": "n", "paper": "A4", "sheet_no": 1, "sheet_total": 1,
                       "doc_type": doc_type}, extractor="t")
    out = list(text_height_standard(RuleContext(p, [text, tree]), None))
    assert bool(out) is flagged


@pytest.mark.parametrize("product_h, name, expected", [
    (H, "BANG KE GIA", "BANG KE GIA"),          # product row as tall as the name: the name wins
    (H + 30, "BANG KE GIA", None),              # product row taller than any other text: it stays the name
    (H, None, None),                            # the sheet of the product itself names the product
])
def test_product_row_is_not_the_sheet_name(tmp_path, product_h, name, expected):
    p = _profile(tmp_path / "d", product_name="San pham  gia")
    _sheet(tmp_path / "s.dxf", product=("SAN PHAM GIA", product_h), short=name is None)
    tb = _tb(extract_sheet(p.model_copy(update={"continuation_title_block_prefix": []}), tmp_path / "s.dxf", 3))
    assert tb["name"] == (expected or "SAN PHAM GIA")
