"""Build rulepacks/NOI_BO_WX.json (single source for the clause texts). Usage: python build_noi_bo_pack.py [out [approvals]]."""
import json
import sys
from pathlib import Path

DEFAULT_OUT = Path(__file__).resolve().parents[1] / "rulepacks" / "NOI_BO_WX.json"
DEFAULT_APPROVALS = Path(__file__).resolve().parents[1] / "rulepacks" / "approvals" / "NOI_BO_WX.json"
SRC = "BAI_HOC_VA_DANH_MUC_KIEM_TRA_HO_SO_2026-12-02.md, Phần 3, mục "
A = {
 "A1": "Số DXF = số PDF = số tờ trong JSON; tiền tố liền số",
 "A2": "Ký hiệu, tên, Tờ / Số tờ, khổ giấy khớp JSON",
 "A3": "Mọi ký hiệu trên bản vẽ có trong cây sản phẩm",
 "A4": "Trỏ đúng tờ, đúng vị trí hiện hành",
 "A5": "Tài liệu được dẫn có trong hồ sơ",
 "A6": "Không còn tên gọi đã đổi",
 "A7": "Đúng chuẩn mục 2.2 dòng 16; không chữ lẻ cỡ; không lớp nét liền chứa nét khuất, đường tâm",
 "A8": "Khổ đúng chiều khung; PDF khớp DXF hiện hành",
 "A9": "Chữ không tràn ô, không đè nét; tiêu đề không trùng ô tên",
 "B1": "Khổ, vị trí, ký hiệu, tên, số lượng, chú thích khớp JSON",
 "B2": "Đúng quy ước mục 2.3 dòng 18",
 "B3": "Số trên bản vẽ lắp khớp bảng kê",
 "C1": "Tổng các tờ = bộ gộp",
 "C2": "Không kích thước nào thiếu khối",
 "C3": "Số trang = số tờ; từng trang trùng PDF tờ riêng",
 "C4": "Chuyển ngược ra DXF khớp số thực thể theo loại",
 "C5": "Không còn thư mục tạm `_oda_in`, `_oda_out`",
 "D1": "Mọi ký hiệu có trong cây sản phẩm; ký hiệu tài liệu thống nhất",
 "D2": "Trùng tên trên bản vẽ; không còn tên cũ",
 "D3": "Số tờ bản vẽ, số vị trí, số lượng, kích thước khớp bản vẽ và bảng kê",
 "D4": "Hình lấy từ bản vẽ là bản hiện hành; chú thích hình ghi đúng ký hiệu",
 "D5": "Mục lục, danh mục hình, bảng đã cập nhật; số trang đúng",
 "D6": "Xuất sau lần sửa cuối; nội dung trùng .docx; số trang ghi trong danh mục",
 "D7": "TTKT, ĐKKT, TMKT thống nhất nhau về thông số và tên gọi",
 "E2": "Ghi rõ «Tài liệu tham khảo — không thuộc bộ bản vẽ»; không mang ký hiệu, số tờ của bộ bản vẽ; tên gọi hiện hành",
 "E1": "Đủ bìa theo yêu cầu; ký hiệu trùng tài liệu; trang ngoài và trang phê duyệt trùng nhau",
 "E3": "Tên tệp, phiên bản, số trang, trạng thái đúng thực tế; «Việc còn lại» cập nhật",
 "F1": "Mỗi tài liệu chỉ còn một bản hiện hành; bản cũ chuyển ra thư mục lưu",
 "F2": "Thư mục theo dõi, sao lưu, mốc không đưa vào hồ sơ trình",
 "F3": "Bỏ dấu nháp, tệp `_NHAP` sau khi duyệt",
 "F4": "Mọi điểm trong báo cáo rà soát đã đóng hoặc có quyết định của CEO",
}
TEXT_SCOPE = ("Chữ ngoài ô tên có cỡ trong khoảng kiểm (mặc định trên 2,0 đến 4,6 mm) phải thuộc cỡ chuẩn; "
              "tên gọi trong ô tên đúng cỡ quy định. Chữ ngoài khoảng kiểm không được luật này kiểm.")
LINE_SCOPE = ("Trên các lớp khai trong bản khai khuôn: mọi nét đúng kiểu nét và độ dài gạch quy định. "
              "Nét khuất, đường tâm vẽ trên lớp khác không được luật này kiểm.")
SHEET_REF_SCOPE = ("Dẫn chiếu «tờ n/m»: n không vượt m, và m khớp số tờ của bản vẽ được dẫn trong cây sản phẩm. "
                   "Dẫn chiếu «tờ n» không kèm «/m»: n nằm trong 1 đến số tờ của bộ.")
EDITION = "2026.2"
# rule_id, row, severity, required kinds, scope, test cases
M = [
 ("FILESET_COMPLETE","A1","MAJOR",["sheet_file","tree_sheet"],"Đủ tệp DXF và PDF cho mọi tờ trong cây; số tờ liền từ 1; không trùng số tờ",
  [("test_defect_gives_one_finding[missing_pdf]","FAIL","Tờ 3 thiếu PDF"),("test_clean_dossier_no_findings","PASS","Hồ sơ giả sạch"),("test_duplicate_sheet_flagged","FAIL","Hai DXF cùng số tờ")]),
 ("FRAME_PRESENT","A2","MAJOR",["frame"],"Mọi tờ có khung in nhận ra được khổ giấy",
  [("test_defect_gives_one_finding[no_frame]","FAIL","Tờ 2 không có khung"),("test_ambiguous_paper_flagged","FAIL","Khung không rõ khổ giấy"),("test_clean_dossier_no_findings","PASS","Hồ sơ giả sạch")]),
 ("TREE_READABLE","A1","MAJOR",[],"JSON cây sản phẩm đọc được và đúng sơ đồ",
  [("test_no_tree_gives_needs_evidence","FAIL","Thiếu tệp cây"),("test_clean_dossier_no_findings","PASS","Hồ sơ giả sạch")]),
 ("TITLE_BLOCK_MATCH_TREE","A2","MAJOR",["title_block","frame","tree_sheet"],"Ô tên khớp cây: ký hiệu, tên, tờ, số tờ, khổ giấy",
  [("test_title_block_mismatch","FAIL","Tên tờ 2 khác cây"),("test_clean_dossier_no_findings","PASS","Hồ sơ giả sạch")]),
 ("CODE_REF_IN_TREE","A3","MAJOR",["tree_code"],"Mọi ký hiệu dẫn chiếu có trong cây sản phẩm; chấp nhận hậu tố biến thể -n",
  [("test_code_ref_unknown_flagged","FAIL","Ký hiệu lạ"),("test_code_ref_variant_suffix_passes","PASS","Hậu tố biến thể có gốc trong cây")]),
 ("SHEET_REF_IN_RANGE","A4","MAJOR",["sheet_file"],SHEET_REF_SCOPE,
  [("test_sheet_ref_n_of_m","FAIL","Tờ 3/2 vượt số tờ; tờ 2/5 lệch số tờ trong cây; tờ 2/3 đúng"),("test_sheet_ref_bare_keeps_global_check","FAIL","Dẫn chiếu «tờ 9» trên bộ 3 tờ"),("test_clean_dossier_no_findings","PASS","Hồ sơ giả sạch")]),
 ("ABSENT_DOC_REF","A5","MAJOR",["text"],"Không dẫn chiếu tài liệu không có trong hồ sơ",
  [("test_defect_gives_one_finding[absent_doc_ref]","FAIL","Dẫn tài liệu vắng"),("test_clean_dossier_no_findings","PASS","Hồ sơ giả sạch")]),
 ("RETIRED_TERM_ABSENT","A6","MAJOR",["text"],"Không còn tên gọi cũ trong danh sách tên cũ",
  [("test_defect_gives_one_finding[retired_term]","FAIL","Còn tên cũ ở tờ 2"),("test_clean_dossier_no_findings","PASS","Hồ sơ giả sạch")]),
 ("TEXT_HEIGHT_STANDARD","A7","MINOR",["text","title_block"],TEXT_SCOPE,
  [("test_defect_gives_one_finding[odd_text_height]","FAIL","Chữ cỡ lẻ 3,0 mm"),("test_bom_sheet_text_height_skipped","PASS","Tờ bảng kê được bỏ qua")]),
 ("LINE_STYLE_STANDARD","A7","MINOR",["line_style"],LINE_SCOPE,
  [("test_line_style_wrong_dash_flagged","FAIL","Đoạn nét lệch chuẩn"),("test_clean_dossier_no_findings","PASS","Lớp nét khuất đúng chuẩn")]),
 ("PDF_SIZE_MATCH_FRAME","A8","MAJOR",["pdf_page","frame"],"Khổ trang PDF đúng khổ và chiều của khung",
  [("test_defect_gives_one_finding[wrong_pdf_size]","FAIL","PDF tờ 1 sai khổ"),("test_clean_dossier_no_findings","PASS","Hồ sơ giả sạch")]),
 ("BOM_ROW_MATCH_TREE","B1","MAJOR",["bom_row","tree_bom_row"],"Từng dòng bảng kê khớp cây: số dòng, tên, ký hiệu, số lượng, vị trí, chú thích",
  [("test_bom_qty_mismatch","FAIL","Số lượng dòng 1 khác cây"),("test_bom_row_count_mismatch","FAIL","Thiếu một dòng so với cây"),("test_clean_still_clean","PASS","Hồ sơ giả sạch")]),
 ("COMBINED_ENTITY_COUNT","C1","MAJOR",["combined_total","entity_count"],"Số thực thể từng ô của bộ gộp bằng tờ riêng; không thực thể nằm ngoài ô",
  [("test_combined_extra_entity","FAIL","Thừa một thực thể ở ô 1"),("test_combined_unassigned_entity","FAIL","Thực thể ngoài mọi ô"),("test_clean_still_clean","PASS","Hồ sơ giả sạch")]),
 ("COMBINED_PDF_MATCH","C3","MAJOR",["combined_pdf","sheet_file"],"PDF bộ gộp đủ trang theo số tờ và từng trang trùng PDF tờ riêng",
  [("test_combined_pdf_short","FAIL","Thiếu một trang"),("test_combined_pdf_mismatch_pages","FAIL","Trang 2 không trùng"),("test_clean_still_clean","PASS","Hồ sơ giả sạch")]),
 ("COMBINED_DWG_ROUNDTRIP","C4","MAJOR",["dwg_roundtrip"],"DWG chuyển ngược ra DXF khớp số thực thể theo loại với bộ gộp",
  [("test_dwg_roundtrip_differs","FAIL","Số thực thể theo loại lệch"),("test_dwg_unavailable_needs_evidence","FAIL","Thiếu ODA File Converter: không kết luận được, kết quả NEEDS_EVIDENCE"),("test_clean_with_dwg_roundtrip","PASS","Chuyển ngược khớp")]),
 ("NO_TEMP_DIRS","C5","MINOR",["sheet_file"],"Không còn thư mục tạm của bộ chuyển DWG trong hồ sơ",
  [("test_temp_dir_flagged","FAIL","Còn thư mục _oda_out"),("test_clean_still_clean","PASS","Hồ sơ giả sạch")]),
 ("REFERENCE_DOC_MARKED","E2","MAJOR",["tree_sheet"],"Tài liệu tham khảo ghi rõ dấu hiệu tham khảo trong ô tên và không mang ký hiệu của bộ bản vẽ",
  [("test_reference_unmarked","FAIL","Ô tên thiếu dấu hiệu tham khảo"),("test_reference_uses_tree_code_with_suffix","FAIL","Mang ký hiệu của bộ bản vẽ"),("test_clean_still_clean","PASS","Hồ sơ giả sạch")]),
]
DOCS = {"requires_profile": "documents"}
D_SRC = {"DOC_CODE_IN_TREE": "D1", "DOC_RETIRED_TERM_ABSENT": "D2", "DOC_ABSENT_DOC_REF": "A5",
         "COVER_SYMBOL_MATCH_BODY": "E1"}
DOC_M = [  # rule_id, row, severity, required kinds, scope, test cases
 ("DOC_READABLE","D1","MAJOR",["doc_file"],"Mọi tài liệu Word khai trong hồ sơ đọc được; bản PDF đã khai có tệp và mở được",
  [("test_doc_unreadable_flagged","FAIL","Tệp .docx hỏng"),("test_doc_declared_pdf_missing_flagged","FAIL","Khai PDF mà thiếu tệp"),("test_clean_docs_no_findings","PASS","Hồ sơ giả sạch")]),
 ("DOC_CODE_IN_TREE","D1","MAJOR",["tree_code"],"Mọi ký hiệu trong tài liệu Word có trong cây sản phẩm; chấp nhận hậu tố biến thể -n",
  [("test_doc_code_unknown_flagged","FAIL","Ký hiệu lạ trong thuyết minh"),("test_doc_code_variant_suffix_accepted","PASS","Hậu tố biến thể có gốc trong cây")]),
 ("DOC_RETIRED_TERM_ABSENT","D2","MAJOR",[],"Tài liệu Word (thân, bảng, hộp chữ, đầu và chân trang) không còn tên cũ trong danh sách tên cũ",
  [("test_retired_term_in_table_cell","FAIL","Tên cũ trong ô bảng"),("test_clean_docs_no_findings","PASS","Hồ sơ giả sạch")]),
 ("DOC_ABSENT_DOC_REF","A5","MAJOR",[],"Tài liệu Word không dẫn chiếu tài liệu không có trong hồ sơ",
  [("test_absent_doc_ref_flagged","FAIL","Dẫn đặc tả phần mềm"),("test_clean_docs_no_findings","PASS","Hồ sơ giả sạch")]),
 ("COVER_SYMBOL_MATCH_BODY","E1","MAJOR",["doc_file"],"Bìa ghi ký hiệu tài liệu; các ký hiệu trên bìa giống nhau và có trong thân tài liệu cùng loại",
  [("test_cover_symbol_differs_from_body_alone","FAIL","Ký hiệu bìa khác thân"),("test_cover_two_symbols_disagree","FAIL","Hai ký hiệu khác nhau trên một bìa"),("test_cover_without_symbol_flagged","FAIL","Bìa không ghi ký hiệu"),("test_clean_docs_no_findings","PASS","Hồ sơ giả sạch")]),
]
HUMAN_SCOPE = {  # only what the machine does not check
 "D1": "Ký hiệu tài liệu thống nhất giữa các tài liệu (phần máy chưa kiểm: ký hiệu ghi trong hình, ảnh chụp)",
 "D2": "Tên gọi trong tài liệu trùng tên trên bản vẽ",
 "E1": "Đủ tờ bìa theo yêu cầu; tên sản phẩm, tên tài liệu trên bìa đúng",
}
NO_ROW = ("Không có dòng riêng trong tệp bài học; điều kiện tiên quyết của mục {0} "
          "(phán quyết của người điều phối, chờ CEO duyệt)")
REQUIRES = {  # rule_id -> dotted DossierProfile path; the engine skips the clause when it is None or empty
    **{r[0]: "documents" for r in DOC_M},
    "COMBINED_ENTITY_COUNT": "combined", "COMBINED_PDF_MATCH": "combined", "COMBINED_DWG_ROUNDTRIP": "combined.dwg",
}
NARROWED = ("; điều khoản viết lại theo phạm vi luật máy thực kiểm "
            "(phán quyết của người điều phối, chờ CEO duyệt)")
PROV = {  # rules whose quote/provenance differ from the lessons-file row: rule_id -> (source_quote, source_verified)
    "TEXT_HEIGHT_STANDARD": (TEXT_SCOPE, SRC + "A7" + NARROWED),
    "LINE_STYLE_STANDARD": (LINE_SCOPE, SRC + "A7" + NARROWED),
    "TREE_READABLE": ("JSON cây sản phẩm phải đọc được và đúng sơ đồ.", NO_ROW.format("A1/A2")),
    "DOC_READABLE": ("Mọi tài liệu Word khai trong hồ sơ phải đọc được.", NO_ROW.format("nhóm D")),
    **{r: (A[c], SRC + c) for r, c in D_SRC.items()},
    "FRAME_PRESENT": ("Mỗi tờ phải có khung in nhận ra được khổ giấy.", NO_ROW.format("A1/A2")),
}


def base(cid, scope, code, sev, rule_id, req, tcs):
    quote, verified = PROV.get(rule_id, (A[code], SRC + code))
    return {"clause_id": cid, "issuing_authority": "Workshop X", "standard_code": "WX-HSTK",
      "edition": EDITION, "effective_date": "2026-12-02", "scope": scope,
      "check_kind": "MACHINE" if rule_id else "HUMAN", "rule_id": rule_id, "severity": sev,
      "required_fact_kinds": req, "params": {"requires_profile": REQUIRES[rule_id]} if rule_id in REQUIRES else {}, "source_quote": quote,
      "source_verified": verified, "applies_to_marks": ["T","A","B"],
      "test_cases": [{"name": n, "expected": e, "description": d} for n,e,d in tcs],
      "approval_status": "PENDING", "approved_by": None}
def merge_approvals(pack: dict, approvals_path: Path) -> None:
    """Merge the CEO's recorded decisions (data, never a hand edit of the pack) into the clauses."""
    path = Path(approvals_path)
    if not path.is_file():
        return  # no decisions recorded: every clause stays PENDING
    data = json.loads(path.read_text(encoding="utf-8"))
    if data.get("pack_id") != pack["pack_id"]:
        raise ValueError(f"Tệp duyệt {path.name} thuộc gói {data.get('pack_id')}, không phải gói {pack['pack_id']}")
    if data.get("edition") != pack["edition"]:
        # a new edition never inherits the decisions of an older one: everything waits for a fresh approval
        print(f"Cảnh báo: tệp duyệt {path.name} thuộc ấn bản {data.get('edition')}, gói là ấn bản {pack['edition']}; "
              "mọi điều khoản về PENDING và chờ CEO duyệt lại.", file=sys.stderr)
        return
    by_id = {c["clause_id"]: c for c in pack["clauses"]}
    for d in data.get("decisions", []):
        clause = by_id.get(d["clause_id"])
        if clause is None:
            raise ValueError(f"Quyết định duyệt cho điều khoản không có trong gói: {d['clause_id']}")
        if d["status"] not in ("APPROVED", "REJECTED"):
            raise ValueError(f"Trạng thái duyệt không hợp lệ cho {d['clause_id']}: {d['status']}")
        clause["approval_status"] = d["status"]
        clause["approved_by"] = f"{d['approved_by']}, {d['decided_on']}"


def build(approvals_path: Path = DEFAULT_APPROVALS) -> dict:
    clauses = [base(f"NOI_BO_WX:{r}", s, c, sev, r, req, t) for r,c,sev,req,s,t in M + DOC_M]
    for code in ["A9","B2","B3","C2","D1","D2","D3","D4","D5","D6","D7","E1","E3","F1","F2","F3","F4"]:
        sev = "MINOR" if code in ("A9","C2") else "MAJOR"
        clauses.append(base(f"NOI_BO_WX:HUMAN_{code}", f"{code}: {HUMAN_SCOPE.get(code, A[code])}", code, sev, None, [], []))
    pack = {"pack_id":"NOI_BO_WX","pack_title":"Gói luật nội bộ Workshop X cho hồ sơ bản vẽ","edition":EDITION,"owner":"Workshop X","clauses":clauses}
    merge_approvals(pack, approvals_path)
    return pack


def main(out: Path = DEFAULT_OUT, approvals: Path = DEFAULT_APPROVALS) -> None:
    Path(out).write_text(json.dumps(build(approvals), ensure_ascii=False, indent=2) + chr(10), encoding="utf-8")


if __name__ == "__main__":
    main(Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_OUT,
         Path(sys.argv[2]) if len(sys.argv) > 2 else DEFAULT_APPROVALS)
