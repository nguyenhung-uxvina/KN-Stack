"""Build rulepacks/TT05_2026.json (clauses of Circular 05/2026/TT-BQP; quotes come from rulepacks/sources/TT05_2026.json).
Usage: python build_tt05_pack.py [out [approvals [sources]]]."""
import copy
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import packgen  # noqa: E402

PACKS = Path(__file__).resolve().parents[1] / "rulepacks"
DEFAULT_OUT = PACKS / "TT05_2026.json"
DEFAULT_APPROVALS = PACKS / "approvals" / "TT05_2026.json"
DEFAULT_SOURCES = PACKS / "sources" / "TT05_2026.json"
EDITION = "2026.1"
ALL = ["T", "A", "B"]
REQ_BASE = [["sheets"], ["ĐK:body"], ["TM:body", "TH:body"]]  # a cover is not a component under Điều 8
DOCS = {"requires_profile": "documents"}
PL3_CODES = [f"{n:02d}" for n in range(1, 20)]

# (clause_id suffix, kind, rule_id, params, required fact kinds, marks, scope, test cases)
CLAUSES = [
 ("D8_K1C_COMPONENTS", "MACHINE", "DOSSIER_COMPONENTS", {"required": REQ_BASE}, [], ["T"],
  "Bộ tài liệu dấu T có bản vẽ sản phẩm (có tờ bản vẽ), điều kiện kỹ thuật và thuyết minh kỹ thuật. Hai điều sau là "
  "cách hiểu của người dựng luật, chờ CEO duyệt: (1) tài liệu gộp «Thuyết minh kỹ thuật và Hướng dẫn sử dụng» (ký "
  "hiệu TH, suy từ Điều 17 khoản 3 điểm e) được tính là có thuyết minh kỹ thuật; (2) «bản vẽ sản phẩm» được tính là "
  "có khi có ít nhất một tệp DXF của tờ bản vẽ (không tính tài liệu tham khảo).",
  [("test_components_mark_t_clean", "PASS", "Hồ sơ dấu T đủ thành phần"),
   ("test_components_mark_t_missing_dk", "FAIL", "Thiếu điều kiện kỹ thuật"),
   ("test_components_run_without_any_document", "FAIL", "Không khai tài liệu nào: báo thiếu, không phải thiếu bằng chứng"),
   ("test_reference_dxf_is_not_a_product_drawing", "FAIL", "Chỉ có DXF tài liệu tham khảo: không tính là có bản vẽ sản phẩm"),
   ("test_components_unreadable_dk_is_reported_as_declared_but_unreadable", "FAIL",
    "Tài liệu có khai nhưng không đọc được: báo «có khai nhưng không đọc được», không báo thiếu")]),
 ("D8_K1D_COMPONENTS", "MACHINE", "DOSSIER_COMPONENTS", {"required": REQ_BASE + [["HS:body", "TH:body"]]}, [], ["A", "B"],
  "Bộ tài liệu dấu A, B có bản vẽ sản phẩm (có tờ bản vẽ), điều kiện kỹ thuật, thuyết minh kỹ thuật và hướng dẫn sử "
  "dụng (bắt buộc). Hai điều sau là cách hiểu của người dựng luật, chờ CEO duyệt: (1) tài liệu gộp «Thuyết minh kỹ "
  "thuật và Hướng dẫn sử dụng» (ký hiệu TH, suy từ Điều 17 khoản 3 điểm e) được tính là có cả thuyết minh kỹ thuật "
  "và hướng dẫn sử dụng; (2) «bản vẽ sản phẩm» được tính là có khi có ít nhất một tệp DXF của tờ bản vẽ (không tính "
  "tài liệu tham khảo).",
  [("test_components_mark_a_requires_hs", "FAIL", "Hồ sơ dấu A chỉ có thuyết minh kỹ thuật, thiếu hướng dẫn sử dụng"),
   ("test_components_mark_a_th_replaces_hs", "PASS", "Tài liệu gộp thuyết minh và hướng dẫn thay được hướng dẫn sử dụng"),
   ("test_components_missing_pure_declared_but_unreadable", "FAIL", "Thành phần có khai nhưng không đọc được không bị báo là thiếu")]),
 ("D16_K5A_SYMBOL_CHARSET", "MACHINE", "PRODUCT_SYMBOL_FORMAT", {"check": "charset", "allowed": "A-ZĐ0-9-", "between_digits": ",x×"}, [], ALL,
  "Ký hiệu sản phẩm chỉ gồm chữ Latin in hoa, chữ số, dấu gạch nối; không có dấu chấm và khoảng trắng (khoản 5 điểm "
  "a). Bốn điều sau là cách hiểu của người dựng luật, chờ CEO duyệt: (1) chữ «x» thường được chấp nhận thay dấu "
  "nhân «×»; (2) dấu phẩy, «x» và «×» chỉ được chấp nhận khi đứng giữa hai chữ số (phần thông số, theo điểm d); (3) "
  "chữ Đ được chấp nhận, theo ví dụ ĐC-100-PST của chính thông tư; (4) các chữ in hoa có dấu khác (Ă, Â, Ê, Ô, Ơ, Ư "
  "và chữ mang dấu thanh) bị coi là sai.",
  [("test_symbol_charset_and_length", "FAIL", "Ký hiệu có chữ thường, dấu chấm hoặc khoảng trắng"),
   ("test_symbol_charset_accepts_decimal_and_multiply", "PASS", "Dấu phẩy và dấu nhân trong phần thông số được chấp nhận"),
   ("test_symbol_digit_context_signs", "FAIL", "Dấu phẩy, «x», «×» ngoài vị trí giữa hai chữ số bị coi là sai"),
   ("test_symbol_problems_nfc", "PASS", "Ký hiệu viết ở dạng Unicode khác (NFD) được chuẩn hoá trước khi kiểm"),
   ("test_symbol_charset_rejects_accented_capitals", "FAIL", "Chữ in hoa có dấu ngoài Đ bị coi là sai"),
   ("test_symbol_clean_passes", "PASS", "Ký hiệu hợp lệ")]),
 ("D16_K5B_SYMBOL_LENGTH", "MACHINE", "PRODUCT_SYMBOL_FORMAT", {"check": "length", "max_len": 12}, [], ALL,
  "Ký hiệu sản phẩm khai trong bản khai không quá 12 ký tự.",
  [("test_symbol_charset_and_length", "FAIL", "Ký hiệu 13 ký tự"),
   ("test_symbol_clean_passes", "PASS", "Ký hiệu hợp lệ")]),
 ("D17_K2_CODE_STRUCTURE", "MACHINE", "DESIGN_CODE_STRUCTURE", {}, ["title_block"], ALL,
  "Mã hiệu trên ô tên và trong cây sản phẩm có dạng: mã ngành 2 chữ số, dấu chấm, ký hiệu sản phẩm, rồi các nhóm số "
  "hiệu 2 đến 3 chữ số cách nhau bằng dấu chấm, và có thể có gạch nối cùng số phương án ở cuối. Ngoài câu chữ thông "
  "tư, luật còn kiểm mã ngành và ký hiệu sản phẩm trong mã hiệu trùng với bản khai của hồ sơ (kiểm nhất quán nội "
  "bộ). Ba điều sau là cách hiểu của người dựng luật, chờ CEO duyệt: (1) phải có ít nhất một nhóm số hiệu sau ký "
  "hiệu sản phẩm; (2) hậu tố duy nhất được chấp nhận là «-<chữ số>» ở cuối mã hiệu; (3) các phần mở rộng của cấu "
  "trúc ở khoản 4 (dạng «-T.CC-I.SSS») chưa được hỗ trợ: mã hiệu mang chúng bị báo là sai.",
  [("test_code_structure", "FAIL", "Nhóm một chữ số, sai mã ngành, sai ký hiệu sản phẩm"),
   ("test_code_structure_variant_clean", "PASS", "Ký hiệu có số phương án đúng dạng"),
   ("test_code_structure_extended_parts_and_missing_groups_are_reported", "FAIL",
    "Không có nhóm số hiệu, hoặc mang phần mở rộng «-T.CC-I.SSS» chưa hỗ trợ")]),
 ("D17_K2DD_TEXT_DOC_NO_GROUPS", "MACHINE", "TEXT_DOC_SYMBOL",
  {**DOCS, "check": "no_groups", "doc_types": ["ĐK", "TM", "HS", "TH", "PM"]}, ["doc_file"], ALL,
  "Ký hiệu của tài liệu bằng chữ (ĐK, TM, HS, TH, PM) không mang nhóm số hiệu của cụm, bộ phận, chi tiết. Tài liệu "
  "loại ĐS (điều kiện kỹ thuật sửa chữa) và DS (hướng dẫn sửa chữa) chưa khai được trong bản khai hồ sơ (loại tài "
  "liệu khai chỉ gồm BV, ĐK, TM, HS, TH, PM, TT) nên luật này chưa kiểm chúng.",
  [("test_text_doc_symbol", "FAIL", "Tài liệu bằng chữ mang nhóm số hiệu"),
   ("test_text_doc_symbol_unreadable_is_a_violation_not_a_silent_pass", "FAIL",
    "Tài liệu đã khai mà không đọc được thì bị báo, luật không đạt âm thầm"),
   ("test_text_doc_symbol_tt_exempt", "PASS", "Tài liệu loại TT nằm ngoài phạm vi luật")]),
 ("D17_K4_DRAWING_SET_SYMBOL", "MACHINE", "TEXT_DOC_SYMBOL",
  {**DOCS, "check": "no_groups", "doc_types": ["BV"]}, ["doc_file"], ALL,
  "Trên tờ bìa của «Bản vẽ sản phẩm» (loại BV), ký hiệu nhận ra được không mang nhóm số hiệu. Căn cứ là ví dụ minh "
  "hoạ trong khoản 4 («Bản vẽ sản phẩm: 10.SPL-30 BV»), không phải câu quy phạm riêng; việc rút ra từ ví dụ đó "
  "là cách hiểu của người dựng luật, chờ CEO duyệt.",
  [("test_text_doc_symbol", "FAIL", "Bìa bộ bản vẽ ghi nhóm số hiệu"),
   ("test_text_doc_symbol_unreadable_bv_cover_fails_k4_k3_and_k2dd", "FAIL", "Bìa BV đã khai mà không đọc được thì bị báo"),
   ("test_text_doc_symbol_tt_exempt", "PASS", "Tài liệu loại TT nằm ngoài phạm vi luật")]),
 ("D17_K3_DOC_SUFFIX", "MACHINE", "TEXT_DOC_SYMBOL", {**DOCS, "check": "suffix"}, ["doc_file"], ALL,
  "Kiểm ký hiệu của tài liệu bằng chữ thuộc các loại BV, ĐK, TM, HS, TH, PM khai trong bản khai (loại TT bị bỏ "
  "qua). Căn cứ: khoản 3, ký hiệu tài liệu là nhóm ký tự đặt sau mã hiệu và cách mã hiệu một khoảng trống. Bốn "
  "việc: (a) trên tờ bìa, mọi ký hiệu mang đúng ký hiệu tài liệu của chính bìa đó (loại khai trong bản khai) và "
  "cách mã hiệu đúng một khoảng trắng thường; bìa không có ký hiệu nhận ra được thì bị báo; (b) thân tài liệu loại "
  "ĐK, TM, HS, TH, PM ghi ký hiệu của chính nó ít nhất một lần; (c) ký hiệu trong đầu trang, chân trang của thân "
  "mang đúng loại của thân đó; (d) ký hiệu khác trong nội dung thân là dẫn chiếu tài liệu khác: chỉ kiểm dấu cách, "
  "không kiểm loại. Các điểm (b), (c), (d) và cách hiểu «đúng một khoảng trắng thường» (thông tư chỉ nói «một "
  "khoảng trống tương ứng chiều rộng một ký tự») là cách hiểu của người dựng luật, chờ CEO duyệt.",
  [("test_text_doc_symbol", "FAIL", "Loại tài liệu ghi sai hoặc cách hai khoảng trắng"),
   ("test_cover_without_any_symbol_fails_k3", "FAIL", "Bìa không có ký hiệu nhận ra được"),
   ("test_k3_flags_a_tab_between_code_and_document_type", "FAIL", "Dấu tab giữa mã hiệu và loại tài liệu"),
   ("test_text_doc_symbol_unreadable_is_a_violation_not_a_silent_pass", "FAIL",
    "Tài liệu đã khai mà không đọc được thì bị báo, luật không đạt âm thầm"),
   ("test_text_doc_symbol_tt_exempt", "PASS", "Tài liệu loại TT nằm ngoài phạm vi luật")]),
 ("PL3_INDUSTRY_CODE", "MACHINE", "INDUSTRY_CODE_LISTED", {"codes": PL3_CODES}, [], ALL,
  "Mã ngành khai trong bản khai nằm trong danh sách 19 mã ngành của Phụ lục III (từ 01 đến 19).",
  [("test_industry_code_listed", "FAIL", "Mã ngành ngoài danh sách"),
   ("test_industry_code_listed_clean", "PASS", "Mã ngành trong danh sách")]),
 ("D7_K2_STAMP_POSITION", "HUMAN", None, {}, [], ALL,
  "Người kiểm xác nhận dấu tài liệu đóng đúng vị trí trên tờ bìa, tờ phê duyệt, tờ danh mục bảng kê, tờ bảng kê, "
  "tờ bản vẽ lắp và tờ nội dung đầu tiên của tài liệu bằng chữ.", []),
 ("D16_K1C_NAMES", "HUMAN", None, {}, [], ALL,
  "Người kiểm xác nhận tên sản phẩm, cụm, bộ phận, chi tiết bằng tiếng Việt, ngắn gọn, không nêu công dụng, vị trí lắp đặt "
  "và không ghi kèm tên, ký hiệu sản phẩm khác.", []),
 ("D8_K1_OPTIONAL_PARTS", "HUMAN", None, {}, [], ALL,
  "Người kiểm xác nhận đã xét các thành phần «nếu có»: bộ phận đồng bộ, hòm hộp, bao gói, hướng dẫn sử dụng (dấu T) "
  "và phân tích, thiết kế phần mềm.", []),
]


def clause(suffix, kind, rule_id, params, kinds, marks, scope, tests):
    return {"clause_id": f"TT05:{suffix}", "issuing_authority": "Bộ Quốc phòng", "standard_code": "05/2026/TT-BQP",
            "edition": EDITION, "effective_date": "2026-01-14", "scope": scope, "check_kind": kind,
            "rule_id": rule_id, "severity": "BLOCKER" if kind == "MACHINE" else "MAJOR",
            "required_fact_kinds": copy.deepcopy(kinds), "params": copy.deepcopy(params),
            "source_quote": "", "source_verified": "", "applies_to_marks": copy.deepcopy(marks),
            "test_cases": [{"name": n, "expected": e, "description": d} for n, e, d in tests],
            "approval_status": "PENDING", "approved_by": None}


def build(approvals_path: Path = DEFAULT_APPROVALS, sources_path: Path = DEFAULT_SOURCES) -> dict:
    pack = {"pack_id": "TT05_2026",
            "pack_title": "Thông tư 05/2026/TT-BQP: thiết kế và quản lý thiết kế sản phẩm quốc phòng",
            "edition": EDITION, "owner": "Workshop X", "requires_source_verification": True,
            "clauses": [clause(*row) for row in CLAUSES]}
    sources = packgen.read_json(Path(sources_path))
    if sources is None:
        raise ValueError("Thiếu tệp nguồn trích dẫn của gói TT05_2026")
    packgen.merge_sources(pack, sources)
    approvals_path = Path(approvals_path)
    packgen.merge_approvals(pack, packgen.read_json(approvals_path), sources, label=f"Tệp duyệt {approvals_path.name}")
    return pack


def main(out: Path = DEFAULT_OUT, approvals: Path = DEFAULT_APPROVALS, sources: Path = DEFAULT_SOURCES) -> None:
    packgen.dump(build(approvals, sources), Path(out))


if __name__ == "__main__":
    main(*(Path(a) for a in sys.argv[1:4]))
