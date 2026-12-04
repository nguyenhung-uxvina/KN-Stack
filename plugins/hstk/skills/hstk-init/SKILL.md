---
name: hstk-init
description: "Khai bản khuôn (_hstk/ho_so.json) cho một hồ sơ thiết kế trước khi rà soát bằng hstk — dò bản nháp, hỏi CEO từng trường còn trống và các trường cửa C0 (sản phẩm, dấu T/A/B, thông tư áp dụng, độ mật, gói luật). Triggers on: \"hstk init\", \"khai khuôn hồ sơ\", \"khởi tạo rà soát hồ sơ\", \"bản khai khuôn\", \"ho_so.json\", \"chuẩn bị audit hồ sơ\"."
---

# hstk-init — Khai bản khuôn cho hồ sơ

Bản khuôn `_hstk/ho_so.json` chứa mọi giá trị riêng của một hồ sơ. Không có bản khuôn đủ và đã được CEO xác nhận thì `hstk-audit` không chạy. Skill này dò bản nháp, rồi hỏi CEO để điền nốt.

## Khi nào dùng

- Hồ sơ chưa có `_hstk/ho_so.json`.
- Đổi sản phẩm, đổi dấu hồ sơ, đổi thông tư áp dụng, hoặc đổi gói luật bật.
- `hstk-audit` báo bản khai khuôn chưa đạt.

Giải thích từng trường: `hstk-shared/references/khuon-ho-so.md`.

## Đặt đường dẫn (PowerShell)

`<KN-Stack>` là biến môi trường `KNSTACK_DIR` nếu đã đặt; nếu chưa, là thư mục gốc kho chứa skill này (thư mục có `plugins/hstk`).

```powershell
$kn = if ($env:KNSTACK_DIR) { $env:KNSTACK_DIR } else { "<thư mục gốc kho chứa skill>" }
$env:PYTHONPATH = (Join-Path $kn "plugins/hstk/lib") + $(if ($env:PYTHONPATH) { ";$env:PYTHONPATH" })
```

## Các bước

1. Chạy bản nháp (ghi duy nhất vào `<hồ sơ>\_hstk\`):
   ```powershell
   python -m hstk init "<thư mục hồ sơ>"
   ```
   Nếu bản khai đã có, lệnh chỉ in lại các vấn đề. Chỉ thêm `--force` khi CEO muốn dò lại từ đầu (bản cũ bị ghi đè).
2. Đọc danh sách «Các trường còn trống hoặc chưa xác nhận» lệnh in ra, và mở `_hstk/ho_so.json` xem các giá trị đã dò (mẫu tìm DXF/PDF, khối khung in, JSON cây).
3. Hỏi CEO từng mục, mỗi lần một câu hỏi, có phương án cụ thể:
   - **Tên sản phẩm** (`product_name`): đưa tên dò được từ hồ sơ làm phương án, hoặc để CEO gõ tên.
   - **Dấu hồ sơ** (`mark`): T, A hoặc B.
   - **Thông tư áp dụng** (`regulation`): `TT05_2026` hoặc `TT81_2023`. Quy tắc chuyển tiếp (Thông tư 05/2026/TT-BQP, Điều 62, 63): Thông tư 05 có hiệu lực từ 14/01/2026 và thay Thông tư 81; chỉ chọn `TT81_2023` khi bộ tài liệu đã xây dựng đến bước lập hồ sơ gửi thẩm định, phê duyệt trước ngày 14/01/2026 (khoản 2 Điều 63); mọi trường hợp khác chọn `TT05_2026`. CEO là người quyết.
   - **Độ mật** (`classified_ok`): hỏi CEO «Độ mật của hồ sơ này có cho phép chạy công cụ không?». Chỉ đặt `true` khi chính CEO trả lời có. Không bao giờ tự đặt `classified_ok` thành `true`.
   - **Gói luật bật** (`active_packs`): đưa danh sách các tệp `*.json` có trong thư mục gói làm phương án (thư mục gói là `HSTK_PACK_DIR` nếu đã đặt, nếu không là `plugins/hstk/rulepacks`). Trường này là nguồn duy nhất cho gói đang bật.
   - **Tài liệu chữ** (`documents`), **ký hiệu sản phẩm** (`product_symbol`) và **mã ngành** (`industry_code`): hỏi CEO ba mục này, vì lệnh `init` không dò được chúng. Lệnh `init` in danh sách «Tệp Word chưa khai trong bản khai (không được kiểm)»: đưa danh sách đó cho CEO, hỏi từng tệp là loại nào (`BV`, `ĐK`, `TM`, `HS`, `TH`, `PM`, `TT`) và là thân (`body`) hay bìa (`cover`), rồi khai vào `documents`. Tệp nào CEO để ngoài `documents` thì không được kiểm; báo cáo rà soát nhắc lại điều đó. Có `documents` thì phải có cả `product_symbol` và `industry_code` (hai chữ số).
   - Các trường còn trống khác (mẫu ký hiệu `code_regex`, khối khung in, mẫu tìm tệp, bảng kê, bộ gộp, tên gọi đã đổi…): đưa giá trị dò được hoặc ví dụ trong tệp tham chiếu làm phương án; không đoán.
   - Hồ sơ dùng mẫu khung khác hồ sơ trước: hỏi tên khối khung in (có thể nhiều tiền tố), khối ô tên và ô tên phụ (`title_block_prefix`, `continuation_title_block_prefix`), sơ đồ cây (`tree_schema` do `init` dò, cần xác nhận) và cách bố trí bộ gộp (`combined.layout`: «grid» hay «frames»). Cỡ chữ và kiểu nét mặc định lấy theo hồ sơ cũ: hỏi CEO chuẩn của hồ sơ này, không chép sang mà không hỏi.
4. Ghi câu trả lời vào `_hstk/ho_so.json` (chỉ sửa các trường đã hỏi, giữ nguyên phần còn lại, UTF-8).
5. Chạy lại `python -m hstk init "<thư mục hồ sơ>"` đến khi in «Bản khai đã đủ.» (danh sách vấn đề rỗng).

## Ranh giới

- Chỉ ghi vào `<hồ sơ>\_hstk\`. Không sửa bản vẽ, PDF, JSON hay bất kỳ tệp nào khác của hồ sơ.
- Không đặt `classified_ok` thay CEO; không sửa `approval_status` của luật.
- Xong bước này mới chuyển sang `hstk-audit`.
