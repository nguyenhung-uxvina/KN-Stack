---
name: hstk-luat
description: "Đưa một gói luật hstk qua cửa C1: liệt kê điều khoản, so với ấn bản đã duyệt, đối chiếu nguồn trích dẫn với văn bản gốc (Antigravity/Gemini), trình CEO duyệt theo lô và ghi quyết định duyệt thành dữ liệu. Triggers on: \"hstk luat\", \"duyệt gói luật\", \"đối chiếu nguồn\", \"cửa C1\", \"luat approve\", \"luat verify\", \"gói TT05\", \"duyệt luật hstk\"."
---

# hstk-luat — Duyệt gói luật và đối chiếu nguồn

Skill dùng khi phát triển hoặc cập nhật một gói luật của hstk: đưa điều khoản qua cửa C1 (đối chiếu nguồn rồi CEO duyệt). Các lệnh `luat` chỉ làm việc trên thư mục gói (`rulepacks/`, hoặc thư mục đặt bằng `HSTK_PACK_DIR`), không bao giờ đọc hay ghi hồ sơ. Giải thích bản khuôn hồ sơ: `hstk-shared/references/khuon-ho-so.md`.

Dùng khi: gói luật mới hoặc đổi ấn bản; CEO muốn xem điều khoản nào đã duyệt, đổi, thêm; cần đối chiếu trích dẫn thông tư với bản PDF gốc. Không dùng để rà soát hồ sơ (đó là `hstk-audit`).

## Đặt đường dẫn (PowerShell)

`<KN-Stack>` là biến môi trường `KNSTACK_DIR` nếu đã đặt; nếu chưa, là thư mục gốc kho chứa skill này (thư mục có `plugins/hstk`).

```powershell
$kn = if ($env:KNSTACK_DIR) { $env:KNSTACK_DIR } else { "<thư mục gốc kho chứa skill>" }
$env:PYTHONPATH = (Join-Path $kn "plugins/hstk/lib") + $(if ($env:PYTHONPATH) { ";$env:PYTHONPATH" })
```

## Trình tự cửa C1

1. **Xem hiện trạng.** `python -m hstk luat list <gói>`: mỗi điều khoản một dòng (mã, loại, trạng thái duyệt, trạng thái nguồn, căn cứ). Rồi `python -m hstk luat diff <gói>`: so với ấn bản cũ hơn đã duyệt gần nhất, cho biết điều khoản «thêm», «đổi», «bỏ», «không đổi»; cột thứ hai cho biết quyết định của CEO trên ấn bản này («chưa quyết», «đã duyệt», «đã bác», «đổi sau khi duyệt»). Trình CEO hai kết quả này; chỉ điều khoản «thêm» và «đổi» cần CEO xem lại. Không bắt buộc chạy `diff` trước lần `approve` đầu tiên: ấn bản đang duyệt không bao giờ là mốc so sánh của chính nó.
2. **Lập yêu cầu đối chiếu** (chỉ với gói đòi đối chiếu nguồn, như TT05_2026): xin CEO đường dẫn tệp PDF gốc và một thư mục nằm ngoài kho mã, rồi chạy
   ```powershell
   python -m hstk luat verify-request <gói> --pdf "<tệp PDF gốc>" --out "<thư mục ngoài kho>"
   ```
   Lệnh ghi `trang-<n>.png` (200 dpi), `YEU_CAU_DOI_CHIEU.md` và `ket_qua_mau.json`. Lệnh từ chối nếu trang dẫn vượt số trang của PDF hoặc thư mục `--out` nằm trong kho.
3. **Chuyển Antigravity.** Đưa CEO một prompt ngắn để dán vào Antigravity (kèm thư mục vừa tạo), ví dụ: «Đọc `YEU_CAU_DOI_CHIEU.md` trong thư mục này, so từng chữ từng mục với ảnh trang, điền `ket_qua_mau.json` (MATCH hoặc DIFF kèm corrected_quote), không suy diễn chỗ bị che. Chỉ trả tệp kết quả.» Người đối chiếu là Gemini; bạn không tự đối chiếu thay.
4. **Nhập kết quả.** Khi CEO đưa tệp kết quả: `python -m hstk luat verify-import <gói> "<ket_qua.json>" --by "Gemini (Antigravity)"`. `MATCH` thành `VERIFIED` (có người và ngày); `DIFF` giữ `DIFF`, đề xuất của Gemini nằm trong `note`, `quote` không đổi. Lệnh từ chối tệp có `clause_id` lạ, sai gói, `content_sha256` không khớp văn bản hiện hành, hoặc `DIFF` thiếu `corrected_quote`.
5. **Lập bảng cho CEO** với ba nhóm: «khớp», «lệch», «Claude và Gemini bất đồng». Nhóm thứ ba là mục Gemini nói `MATCH` nhưng bạn tự đọc ảnh hoặc bản chép thấy khác (hoặc ngược lại); ghi cả hai ý kiến, không tự phân xử. Với từng điều khoản, nói rõ căn cứ của nó là câu quy phạm của văn bản, ví dụ minh hoạ trong văn bản, hay cách hiểu của người dựng luật; CEO phải biết điều đó khi duyệt.
6. **CEO xem chỗ lệch.** Không tự sửa `quote` theo đề xuất của Gemini khi CEO chưa xem chỗ lệch. Sau khi CEO đã xem chỗ lệch và đồng ý sửa, `quote` được sửa ở nguồn sinh: trong `rulepacks/sources/<gói>.json` (và trong bộ sinh hoặc sổ đăng ký chứa chính câu đó, nếu có). Phải tính lại `content_sha256` bằng `hstk.packcheck.content_sha256(source_ref, page, quote, segments)`; việc tính lại này đưa mục về chưa đối chiếu (băm đã đối chiếu không còn khớp), nên quay lại bước 2 cho mục đó. Sửa `quote` mà không tính lại băm thì bộ sinh và `load_packs` đều từ chối.
7. **Trình CEO duyệt theo lô từng điều.** Đưa từng nhóm điều khoản (căn cứ, phạm vi, luật làm gì, nguồn đã đối chiếu), để CEO nói duyệt, từ chối hay để lại. Điều khoản `HUMAN` và điều khoản của gói nội bộ không cần đối chiếu nguồn vẫn trình như nhau.
8. **Ghi quyết định, chỉ sau khi CEO nói rõ.** Mỗi lời CEO một lần chạy `luat approve`, và `--note` là lời CEO chép nguyên văn, không diễn đạt lại, không gộp lời của nhiều lần:
   ```powershell
   python -m hstk luat approve <gói> --clause <mã> [<mã> ...] --by "CEO" --note "<lời CEO>"
   python -m hstk luat approve <gói> --all --by "CEO" --note "<lời CEO>"
   python -m hstk luat approve <gói> --clause <mã> --by "CEO" --note "<lời CEO>" --reject
   ```
   Lệnh từ chối nếu nguồn của điều khoản chưa `VERIFIED` (với `--all`, một điều khoản chưa đối chiếu là từ chối cả lệnh), thiếu `--note`, hoặc mã lạ. Gói đổi ấn bản thì lệnh chép tệp duyệt cũ vào `approvals/_lich_su/` và chỉ ghi quyết định mới; không quyết định cũ nào được thừa hưởng.
9. Chạy lại `luat list <gói>` để xác nhận trạng thái và báo CEO số điều khoản APPROVED, PENDING, REJECTED.

## Ranh giới

- Không bao giờ đánh dấu `VERIFIED` bằng tay (sửa `status` trong tệp nguồn); chỉ `verify-import` làm việc đó, từ kết quả đối chiếu thật.
- Không tự ghi quyết định duyệt khi CEO chưa nói rõ; không suy ra «đồng ý» từ im lặng hay từ việc đối chiếu khớp.
- Không sửa tay `approval_status` hay tệp gói; gói được sinh lại từ bộ sinh, nguồn và tệp duyệt.
- Không đưa ảnh trang văn bản gốc vào kho mã; không đưa dữ liệu hồ sơ vào yêu cầu đối chiếu.
- Tệp duyệt `NOI_BO_WX` 2026.1 là bản ghi lịch sử; không sửa.
