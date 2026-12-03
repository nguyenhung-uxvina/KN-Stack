"""draft_profile: the print-frame block is guessed by its paper-size token, not by INSERT count."""
import ezdxf

from hstk.profile import draft_profile


def _dxf(tmp_path, inserts: dict[str, int]):
    d = tmp_path / "dxf"
    d.mkdir(exist_ok=True)
    doc = ezdxf.new()
    for name in inserts:
        doc.blocks.new(name)
    msp = doc.modelspace()
    for name, n in inserts.items():
        for _ in range(n):
            msp.add_blockref(name, (0, 0))
    doc.saveas(d / "01_a.dxf")


def test_frame_guess_prefers_paper_token(tmp_path):
    _dxf(tmp_path, {"khung ten": 5, "Khung in A3": 1})
    assert draft_profile(tmp_path).frame_block_prefix == "Khung in"


def test_frame_guess_common_prefix_of_several_paper_blocks(tmp_path):
    _dxf(tmp_path, {"khung ten": 9, "Khung in A3": 1, "Khung in A4": 2})
    assert draft_profile(tmp_path).frame_block_prefix == "Khung in"


def test_frame_guess_token_is_case_insensitive(tmp_path):
    _dxf(tmp_path, {"khung ten": 5, "Khung in a3": 1})
    assert draft_profile(tmp_path).frame_block_prefix == "Khung in"


def test_frame_guess_token_must_be_whole_word(tmp_path):
    # «A3» glued to letters is not a paper token: fall back to the block with most INSERTs
    _dxf(tmp_path, {"khung ten": 5, "Khung inA3": 1})
    assert draft_profile(tmp_path).frame_block_prefix == "khung ten"


def test_frame_guess_falls_back_to_most_inserts(tmp_path):
    _dxf(tmp_path, {"khung ten": 5, "Khung in": 1, "chi tiet": 9})
    assert draft_profile(tmp_path).frame_block_prefix == "khung ten"


def test_frame_guess_ignores_unused_paper_block(tmp_path):
    # a block definition without any INSERT never counts
    _dxf(tmp_path, {"khung ten": 3, "Khung in A3": 0})
    assert draft_profile(tmp_path).frame_block_prefix == "khung ten"
