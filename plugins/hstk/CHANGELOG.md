# Changelog

## 0.1.0 — Đợt 1

- Khung plugin và khuôn dữ liệu (Fact, Clause, RulePack, Finding, Waiver); bản khai khuôn `_hstk/ho_so.json` và các vấn đề cần CEO điền.
- Trích dữ kiện chỉ đọc: kiểm kê tệp, DXF từng tờ (ô tên, chữ, dẫn chiếu, cỡ chữ, kiểu nét), cây sản phẩm JSON, bảng kê, bộ gộp (số thực thể theo ô, DWG đọc ngược qua ODA), PDF (khổ trang, số trang, so điểm ảnh).
- Động cơ luật và gói luật nội bộ `NOI_BO_WX` (nhóm A, B, C, E2, tài liệu tham khảo, mục kiểm của người); chỉ điều khoản APPROVED và đang bật mới chạy, điều khoản chưa có quyết định duyệt vẫn PENDING.
- Quyết định «giữ nguyên» (waive) của CEO, báo cáo Markdown với sáu con số tổng hợp, biểu ngữ «CHƯA CÓ LUẬT NÀO CHẠY».
- CLI `python -m hstk init|audit|waive`.
- Skill `hstk-init`, `hstk-audit` và tài liệu `hstk-shared/references/khuon-ho-so.md`.
- Công cụ `tools/seed_defects.py`: cấy chín loại lỗi vào bản sao hồ sơ và ghi phát hiện kỳ vọng; `hstk.render.render_sheet_pdf` dùng chung cho bộ dựng hồ sơ giả và công cụ cấy lỗi.
- CEO duyệt gói NOI_BO_WX 2026.1 theo lô ngày 02/12/2026 (17 luật máy, 17 mục kiểm có người). Quyết định nằm ở `rulepacks/approvals/NOI_BO_WX.json`; bộ sinh gói gộp quyết định vào gói và từ chối quyết định lạc ấn bản hoặc lạc điều khoản.
- Bốn điều đã nêu với CEO khi duyệt: FRAME_PRESENT và TREE_READABLE không có dòng riêng trong tệp bài học; TEXT_HEIGHT_STANDARD chỉ kiểm khoảng cỡ chữ đã khai trong bản khuôn; LINE_STYLE_STANDARD chỉ kiểm các lớp đã khai; BOM_ROW_MATCH_TREE khớp số lượng và vị trí tuyệt đối.
- Đóng Đợt 1 (02/12/2026): chạy trên một hồ sơ thật dấu T 56 tờ (dữ liệu để ngoài kho). Hồ sơ sạch: 17/17 luật máy chạy, 0 phát hiện, hai lần chạy cho tệp phát hiện trùng nhau; hồ sơ cấy 9 lỗi: 10 phát hiện kỳ vọng, bắt đủ 10, không thừa.
- Điểm lộ ra trên hồ sơ thật, chuyển Đợt 2 dưới dạng phiếu nâng cấp: SHEET_REF_IN_RANGE chưa hiểu «tờ n/m» là tờ n của bản vẽ m tờ; tài liệu tham khảo nằm ngoài luật kiểu nét; `init` đoán sai khối khung in khi khối khung tên có nhiều INSERT hơn; mục kiểm có người chưa có cách ghi «đã kiểm».
