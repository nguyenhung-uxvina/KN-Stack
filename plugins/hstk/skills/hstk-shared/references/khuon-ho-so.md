# Bản khai khuôn hồ sơ (`_hstk/ho_so.json`)

Mỗi hồ sơ có một bản khai khuôn. Mọi giá trị riêng của hồ sơ nằm ở đây, không nằm trong mã. Ví dụ dưới đây là giả.

| Trường | Ý nghĩa | Ví dụ giả | Ai chốt |
|---|---|---|---|
| schema_version | Phiên bản cấu trúc tệp | 1 | Công cụ |
| product_name | Tên sản phẩm của hồ sơ | Sản phẩm giả 99 | CEO |
| mark | Dấu hồ sơ: T, A hoặc B | T | CEO |
| regulation | Thông tư áp dụng: TT05_2026 hoặc TT81_2023 | TT05_2026 | CEO |
| classified_ok | CEO xác nhận được phép chạy (cửa C0) | true | CEO |
| hstk_version | Phiên bản hstk đã sinh bản khai | 0.3.0 | Công cụ |
| active_packs | Gói luật đang bật | ["NOI_BO_WX.json"] | CEO |
| root | Thư mục hồ sơ, đường dẫn tuyệt đối | D:/ho_so_gia | Công cụ |
| sheet_dxf_glob | Mẫu tìm DXF từng tờ, tính từ root | ban_ve/dxf/*.dxf | Công cụ dò, CEO duyệt |
| sheet_pdf_glob | Mẫu tìm PDF từng tờ | ban_ve/pdf/*.pdf | Công cụ dò, CEO duyệt |
| sheet_number_regex | Lấy số tờ từ tên tệp | ^(\d+)_ | Trợ lý |
| frame_block_prefix | Tên khối khung in bắt đầu bằng: một chuỗi hoặc danh sách chuỗi. So không phân biệt hoa thường, bỏ tiền tố `$n$` của khối gắn từ xref. Khổ giấy lấy từ phần còn lại sau tiền tố (bỏ dấu cách, `_`, `-`) khi nó đúng tên một khổ trong `paper_sizes`; nếu không thì tìm khổ trong tên. Khối khai ở `title_block_prefix` hoặc `continuation_title_block_prefix` không bao giờ là khung in; khối ghi được khổ giấy được ưu tiên | ["Khung in", "Khung"] | Công cụ dò, CEO duyệt |
| paper_sizes | Khổ giấy (rộng, cao) mm | A3: [420, 297] | Trợ lý |
| units_per_mm | Số đơn vị bản vẽ trên 1 mm giấy (null = suy ra từ khung; khai khi tên khối không ghi khổ giấy) | 20 | Trợ lý |
| title_block_region | Vùng ô tên theo tỉ lệ khung; chỉ dùng khi tờ không có khối ô tên đã khai | y_max 0.21, x_min_landscape 0.5 | Trợ lý |
| title_block_prefix | Tên khối ô tên (danh sách tiền tố, so như `frame_block_prefix`). Tờ có khối này thì vùng ô tên là khung bao của khối (dung sai 0,5 mm trên giấy), không dùng `title_block_region` | ["khung ten"] | Trợ lý |
| continuation_title_block_prefix | Tên khối ô tên phụ của tờ tiếp theo (không ghi tên). Tờ có khối này: tên để trống và luật không so tên với cây | ["khung ten phu"] | Trợ lý |
| code_regex | Mẫu ký hiệu sản phẩm | 99\.XX-00\.\d\d | CEO |
| sheet_ref_regex | Mẫu dẫn chiếu tờ trong chữ (không phân biệt hoa thường). Nhóm 1 là số tờ n; nhóm 2, nếu có, là số tờ m của bản vẽ được dẫn («tờ n/m»); luật so m với số tờ cây sản phẩm ghi cho ký hiệu đứng ngay trước (cách không quá 40 ký tự) | \btờ\s+(\d+)(?:\s*/\s*(\d+))? | Trợ lý |
| tree_json | JSON cây sản phẩm, tính từ root (hoặc null) | cay.json | Công cụ dò, CEO duyệt |
| tree_schema | Sơ đồ JSON cây sản phẩm: `wx_v1` hoặc `wx_v2`; `init` dò theo khoá `danh_sach_to` | wx_v2 | Công cụ dò, CEO duyệt |
| bom_table_y_range | Khoảng y tương đối (0..1, tính từ mép dưới khung) của vùng bảng trên tờ bảng kê; null = không trích bảng | [0.30, 0.90] | CEO |
| combined | Bộ gộp: dxf, pdf, dwg, `layout` (hoặc null). `layout` «grid» (mặc định): các tờ xếp lưới, khai cell_dx, cell_dy, columns, cell_y_margin (độ lệch dọc của ô, mặc định 0). `layout` «frames»: mỗi tờ có một khối khung in mang số tờ trong tên, `frame_name_regex` (mặc định `^S(\d+)_`, nhóm 1 là số tờ) đứng trước tên khung; ô của tờ là khung bao của khối đó, thực thể thuộc ô nhỏ nhất chứa tâm của nó | grid: cell_dx 14000, columns 10; frames: layout «frames» | Trợ lý |
| text_heights | Cỡ chữ mm trên giấy: `title_block_name` (tên gọi trong ô tên, luật kiểm), `allowed` (các cỡ chuẩn, luật kiểm) và khoảng kiểm `check_min` (loại trừ, mặc định 2,0), `check_max` (bao gồm, mặc định 4,6). Chữ ngoài ô tên chỉ bị kiểm cỡ khi nằm trong khoảng kiểm: chữ nhỏ kiểu ghi kích thước và tiêu đề hình lớn nằm ngoài khoảng nên không bị luật này kiểm. `view_title`, `view_name`, `note` chỉ để tham khảo và để công cụ cấy lỗi dùng, không luật nào kiểm | allowed [2.5, 3.5, 5.0], check_min 2.0, check_max 4.6 | CEO |
| line_styles | Layer, kiểu nét, độ dài đoạn nét (mm). Luật kiểm mọi nhóm (lớp, kiểu nét, độ dài đoạn) trên các lớp khai ở đây; độ dài đoạn tính theo `$LTSCALE` của tệp nhân tỉ lệ từng nét. Nét khuất hay đường tâm vẽ trên lớp khác không được kiểm | KHUAT, DASHED, 3.0 | CEO |
| retired_terms | Tên gọi đã đổi, không được còn xuất hiện | ["Tên cũ"] | CEO |
| absent_document_patterns | Mẫu dẫn chiếu tới tài liệu không có trong bộ | ["bản vẽ lắp tổng"] | CEO |
| product_symbol | Ký hiệu sản phẩm, phần giữa mã ngành và loại tài liệu; để trống nếu chưa khai tài liệu chữ. Ví dụ ký hiệu đầy đủ giả `99.XX-00 ĐK` có ký hiệu sản phẩm `XX-00` | XX-00 | CEO |
| industry_code | Mã ngành, đúng hai chữ số (hoặc để trống); khai bắt buộc khi có `documents`. Ví dụ ký hiệu giả `99.XX-00 ĐK` có mã ngành `99` | 99 | CEO |
| documents | Danh sách tài liệu chữ (.docx), mỗi mục có `doc_type`, `role`, `docx`, `pdf`. `doc_type`: BV (bộ bản vẽ), ĐK (điều kiện kỹ thuật), TM, HS, TH (thuyết minh và hướng dẫn sử dụng), PM, TT (tính năng kỹ chiến thuật, ngoài danh mục Điều 17). `role`: `body` (thân tài liệu) hoặc `cover` (tờ bìa); BV chỉ có `cover`. `docx` là đường dẫn tương đối từ root, trỏ một tệp cụ thể, không chứa `..`, không glob, đuôi `.docx`. `pdf` là bản PDF kèm theo hoặc null. Không có hai mục cùng (`doc_type`, `role`). Công cụ không tự dò, CEO khai ở cửa C0 | [{"doc_type": "ĐK", "role": "body", "docx": "tai_lieu/dkkt.docx", "pdf": null}, {"doc_type": "ĐK", "role": "cover", "docx": "bia/bia_dk.docx", "pdf": null}] | CEO |
| reference_dirs | Thư mục tài liệu tham khảo ngoài bộ bản vẽ | ["tham_khao"] | Trợ lý |
| reference_marker | Dấu hiệu đánh dấu tài liệu tham khảo | Tài liệu tham khảo | Trợ lý |
| temp_dir_names | Thư mục tạm bỏ qua khi kiểm kê | ["_oda_in", "_oda_out"] | Công cụ |

## Giá trị được kiểm khi đọc bản khai

Bản khai sai giá trị không chạy: `audit` in một dòng nêu tên trường và thoát với mã 2. Các kiểm tra: mọi mẫu regex (`sheet_number_regex`, `code_regex` khi không rỗng, `sheet_ref_regex`, từng mục của `absent_document_patterns`) phải biên dịch được; `sheet_number_regex` phải có ít nhất một nhóm bắt, `sheet_ref_regex` một hoặc hai nhóm bắt; `title_block_region` có đủ hai khoá `y_max`, `x_min_landscape`, mỗi giá trị lớn hơn 0 và không quá 1; `units_per_mm` là null hoặc lớn hơn 0; `bom_table_y_range` là null hoặc 0 <= đầu < cuối <= 1; `industry_code` rỗng hoặc đúng hai chữ số; mỗi `documents[].docx` là đường dẫn tương đối, không chứa `..`, không glob, đuôi `.docx`; không trùng cặp (`doc_type`, `role`); `doc_type` BV chỉ có `role` cover; khi có `documents` mà `product_symbol` hoặc `industry_code` rỗng thì `profile_problems` báo từng trường; kích thước trong `paper_sizes` lớn hơn 0; `text_heights.check_min` nhỏ hơn `check_max`.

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
- Bảng kê vẽ trên tờ `slot_bk` được trích bằng `extract_bom` trong vùng `bom_table_y_range`. Khi bảng có đường kẻ: dòng là dải giữa hai đường kẻ ngang (đường dài ít nhất một nửa đường kẻ dài nhất), ô là khoảng giữa hai đường kẻ dọc cắt giữa dải; chữ xuống dòng trong một ô được nối từ trên xuống. Khi bảng có ít hơn hai đường kẻ ngang: các chữ có y lệch dưới 1 mm trên giấy là một dòng. Dòng chỉ có một ô không bắt đầu bằng chữ số (tiêu đề phần) bị bỏ.

```json
{"danh_muc_bang_ke": null,
 "don_vi_co_bang_ke": [{"slot_bk": 3, "ma": "99.XX-00.00.00", "ten": "Bang ke gia",
   "bang_ke_dong": [{"vi_tri": 1, "ma": "99.XX-00.00.01", "ten": "Cum gia 1", "so_luong": 2}],
   "ban_ve_lap": {"ma": "99.XX-00.00.00 BL", "cac_to": [
     {"slot": 1, "ma": "99.XX-00.00.01", "ten_to": "Cum gia 1", "kho_giay": "A3", "to": 1, "tong_so_to": 3}]}}],
 "ban_ve_chi_tiet_rieng": []}
```

## Sơ đồ cây sản phẩm wx_v2

Một danh sách phẳng mọi tờ. Khoá gốc: `danh_sach_to[]` (bắt buộc), `don_vi_co_bang_ke[]` (bắt buộc), `ban_ve_chi_tiet_rieng[]`; các khoá khác (ví dụ `bang_doi_ma`, `meta`) không được đọc, nên mã cũ trong bảng đổi mã không thành `tree_code`.

| Mục trong JSON | Sự kiện |
|---|---|
| mỗi `danh_sach_to[]`: `slot`, `ma`, `loai`, `ten`, `kho_giay`, `to`, `tong_so_to` (đủ bảy khoá) | `tree_sheet`: sheet=slot, doc_type=loai, sheet_no=to, sheet_total=tong_so_to |
| mỗi `don_vi_co_bang_ke[]`: `ma`, `bang_ke_dong[]` | `tree_bom_row` gắn với tờ `loai` BK có cùng `ma` trong `danh_sach_to`; không có tờ BK nào thì `tree_error`, có hai tờ BK cùng mã cũng là `tree_error` |

- `tree_code` lấy từ `danh_sach_to`, `don_vi_co_bang_ke`, `ban_ve_chi_tiet_rieng`.
- Trùng `slot` là `tree_error`; lời lỗi bắt đầu «Sai sơ đồ wx_v2:». Đọc cây wx_v2 bằng bộ đọc wx_v1 thì lời lỗi gợi ý khai `tree_schema = wx_v2`.

```json
{"danh_sach_to": [
   {"slot": 1, "ma": "99.XX-00.00.00", "loai": "BK", "ten": "San pham gia", "to": 1, "tong_so_to": 1, "kho_giay": "A4"},
   {"slot": 2, "ma": "99.XX-00.00.00 BL", "loai": "BL", "ten": "Bo tri chung", "to": 1, "tong_so_to": 1, "kho_giay": "A3"}],
 "don_vi_co_bang_ke": [{"ma": "99.XX-00.00.00",
   "bang_ke_dong": [{"vi_tri": 1, "ma": "99.XX-00.01.00", "ten": "Cum gia", "so_luong": 2}]}],
 "ban_ve_chi_tiet_rieng": []}
```

## Tên trong ô tên

Tên là chữ cao nhất trong ô tên, trừ số trơn và chữ khớp `code_regex`. Ô tên có riêng một hàng tên sản phẩm (chữ trùng `product_name`, không phân biệt hoa thường) thì hàng đó không được lấy làm tên khi còn chữ khác cao bằng nó (lệch không quá 0,05 mm). Ô tên phụ (`continuation_title_block_prefix`) không có tên.

## Bộ đọc Word đọc gì và không đọc gì

- Đọc: thân `word/document.xml` (đoạn, bảng, ô, khung chữ, vùng điều khiển nội dung), rồi `header*.xml`, `footer*.xml`. Mỗi đoạn có `part` (body, table, textbox, header, footer) và `container` (body, header, footer: nơi đoạn thực sự nằm, kể cả khi nằm trong khung chữ hay bảng của đầu trang).
- Không đọc: chú thích cuối trang (footnote), chú thích cuối tài liệu (endnote), ghi chú (comment), chữ trong SmartArt hoặc biểu đồ, chữ WordArt; chữ đã xóa theo dõi thay đổi; phần `mc:Fallback`.
- `doc_symbol.symbol` giữ nguyên dấu cách gốc giữa mã và hai chữ cái cuối (có thể là dấu cách không ngắt); bên dùng so sánh `code` và `doc_suffix`, không so chuỗi `symbol`.
- `doc_file.pdf_error` có giá trị khi tệp PDF tồn tại nhưng không mở được, để phân biệt với «không đếm trang».

