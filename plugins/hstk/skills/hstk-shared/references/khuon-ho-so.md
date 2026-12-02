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
| combined | Bộ gộp: dxf, pdf, dwg, cell_dx, cell_dy, columns (hoặc null) | cell_dx 14000, columns 10 | Trợ lý |
| text_heights | Cỡ chữ mm trên giấy và danh sách cỡ cho phép | allowed [2.5, 3.5, 5.0] | CEO |
| line_styles | Layer, kiểu nét, độ dài đoạn nét (mm) | KHUAT, DASHED, 3.0 | CEO |
| retired_terms | Tên gọi đã đổi, không được còn xuất hiện | ["Tên cũ"] | CEO |
| absent_document_patterns | Mẫu dẫn chiếu tới tài liệu không có trong bộ | ["bản vẽ lắp tổng"] | CEO |
| reference_dirs | Thư mục tài liệu tham khảo ngoài bộ bản vẽ | ["tham_khao"] | Trợ lý |
| reference_marker | Dấu hiệu đánh dấu tài liệu tham khảo | Tài liệu tham khảo | Trợ lý |
| temp_dir_names | Thư mục tạm bỏ qua khi kiểm kê | ["_oda_in", "_oda_out"] | Công cụ |
