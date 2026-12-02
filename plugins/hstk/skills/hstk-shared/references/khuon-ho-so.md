# Bản khai khuôn hồ sơ (`_hstk/ho_so.json`)

Mỗi hồ sơ có một bản khai khuôn. Mọi giá trị riêng của hồ sơ nằm ở đây, không nằm trong mã. Ví dụ dưới đây là giả.

| Trường | Ý nghĩa | Ví dụ giả | Ai chốt |
|---|---|---|---|
| schema_version | Phiên bản cấu trúc tệp | 1 | Công cụ |
| product_name | Tên sản phẩm của hồ sơ | Sản phẩm giả 99 | CEO |
| mark | Dấu hồ sơ: T, A hoặc B | T | CEO |
| regulation | Thông tư áp dụng: TT05_2026 hoặc TT81_2023 | TT05_2026 | CEO |
| classified_ok | CEO xác nhận được phép chạy (cửa C0) | true | CEO |
| hstk_version | Phiên bản hstk đã sinh bản khai | 0.1.0 | Công cụ |
| active_packs | Gói luật đang bật | ["NOI_BO_WX.json"] | CEO |
| root | Thư mục hồ sơ, đường dẫn tuyệt đối | D:/ho_so_gia | Công cụ |
| sheet_dxf_glob | Mẫu tìm DXF từng tờ, tính từ root | ban_ve/dxf/*.dxf | Công cụ dò, CEO duyệt |
| sheet_pdf_glob | Mẫu tìm PDF từng tờ | ban_ve/pdf/*.pdf | Công cụ dò, CEO duyệt |
| sheet_number_regex | Lấy số tờ từ tên tệp | ^(\d+)_ | Trợ lý |
| frame_block_prefix | Tên khối khung in bắt đầu bằng | KHUNG_IN | Công cụ dò, CEO duyệt |
| paper_sizes | Khổ giấy (rộng, cao) mm | A3: [420, 297] | Trợ lý |
| units_per_mm | Số đơn vị bản vẽ trên 1 mm giấy (null = suy ra từ khung; khai khi tên khối không ghi khổ giấy) | 20 | Trợ lý |
| title_block_region | Vùng ô tên theo tỉ lệ khung | y_max 0.21, x_min_landscape 0.5 | Trợ lý |
| code_regex | Mẫu ký hiệu sản phẩm | 99\.XX-00\.\d\d | CEO |
| sheet_ref_regex | Mẫu dẫn chiếu tờ trong chữ | \btờ\s+(\d+)\b | Trợ lý |
| tree_json | JSON cây sản phẩm, tính từ root (hoặc null) | cay.json | Công cụ dò, CEO duyệt |
| tree_schema | Sơ đồ JSON cây sản phẩm; hiện chỉ có wx_v1 | wx_v1 | Công cụ |
| bom_table_y_range | Khoảng y tương đối (0..1, tính từ mép dưới khung) của vùng bảng trên tờ bảng kê; null = không trích bảng | [0.30, 0.90] | CEO |
| combined | Bộ gộp: dxf, pdf, dwg, cell_dx, cell_dy, columns, cell_y_margin (độ lệch dọc của ô, mặc định 0) (hoặc null) | cell_dx 14000, columns 10 | Trợ lý |
| text_heights | Cỡ chữ mm trên giấy và danh sách cỡ cho phép | allowed [2.5, 3.5, 5.0] | CEO |
| line_styles | Layer, kiểu nét, độ dài đoạn nét (mm) | KHUAT, DASHED, 3.0 | CEO |
| retired_terms | Tên gọi đã đổi, không được còn xuất hiện | ["Tên cũ"] | CEO |
| absent_document_patterns | Mẫu dẫn chiếu tới tài liệu không có trong bộ | ["bản vẽ lắp tổng"] | CEO |
| reference_dirs | Thư mục tài liệu tham khảo ngoài bộ bản vẽ | ["tham_khao"] | Trợ lý |
| reference_marker | Dấu hiệu đánh dấu tài liệu tham khảo | Tài liệu tham khảo | Trợ lý |
| temp_dir_names | Thư mục tạm bỏ qua khi kiểm kê | ["_oda_in", "_oda_out"] | Công cụ |

## Sơ đồ cây sản phẩm wx_v1

Khoá gốc: `danh_muc_bang_ke` (có thể null), `don_vi_co_bang_ke[]` (bắt buộc), `ban_ve_chi_tiet_rieng[]`. Thiếu tệp, JSON hỏng, thiếu khoá bắt buộc: bộ trích chỉ sinh một sự kiện `tree_error` (chất lượng UNREADABLE), không ném lỗi. Ví dụ dưới đây là dữ liệu giả.

| Mục trong JSON | Sự kiện `tree_sheet` (sheet, code, name, paper, sheet_no/sheet_total, doc_type) |
|---|---|
| `danh_muc_bang_ke` khác null: `slot`, `ma`, `ten`, `kho_giay` | sheet=slot, 1/1, doc_type DK |
| mỗi `don_vi_co_bang_ke[]`: `slot_bk`, `ma`, `ten`, `kho_giay` (mặc định A4) | sheet=slot_bk, 1/1, doc_type BK |
| mỗi `ban_ve_lap.cac_to[]`: `slot`, `ma` (mặc định `ban_ve_lap.ma`), `ten_to`, `kho_giay`, `to`, `tong_so_to` | sheet=slot, sheet_no=to, sheet_total=tong_so_to, doc_type BL |
| mỗi `ban_ve_chi_tiet_rieng[]`: `slot`, `ma`, `ten`, `kho_giay` | sheet=slot, 1/1, doc_type CT |

- `tree_code`: mỗi ký hiệu khớp `code_regex` xuất hiện ở bất kỳ chuỗi nào trong JSON, mỗi ký hiệu một sự kiện.
- `tree_bom_row`: mỗi phần tử `bang_ke_dong[]` (`vi_tri`, `ma`, `ten`, `so_luong`, `chu_thich`). `vi_tri` số nguyên thành chuỗi hai chữ số («01»); `so_luong` số nguyên thành `["02"]`, đối tượng thành một phần tử mỗi giá trị theo thứ tự khoá (0 thành «-»), chuỗi giữ nguyên.
- Bảng kê vẽ trên tờ `slot_bk` được trích bằng `extract_bom` trong vùng `bom_table_y_range`: các chữ có y lệch dưới 1 mm trên giấy là một dòng; dòng chỉ có một ô không bắt đầu bằng chữ số (tiêu đề phần) bị bỏ.

```json
{"danh_muc_bang_ke": null,
 "don_vi_co_bang_ke": [{"slot_bk": 3, "ma": "99.XX-00.00.00", "ten": "Bang ke gia",
   "bang_ke_dong": [{"vi_tri": 1, "ma": "99.XX-00.00.01", "ten": "Cum gia 1", "so_luong": 2}],
   "ban_ve_lap": {"ma": "99.XX-00.00.00 BL", "cac_to": [
     {"slot": 1, "ma": "99.XX-00.00.01", "ten_to": "Cum gia 1", "kho_giay": "A3", "to": 1, "tong_so_to": 3}]}}],
 "ban_ve_chi_tiet_rieng": []}
```
