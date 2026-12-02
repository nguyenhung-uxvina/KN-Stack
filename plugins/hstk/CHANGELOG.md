# Changelog

## 0.1.0 — Đợt 1

- Khung plugin và khuôn dữ liệu (Fact, Clause, RulePack, Finding, Waiver); bản khai khuôn `_hstk/ho_so.json` và các vấn đề cần CEO điền.
- Trích dữ kiện chỉ đọc: kiểm kê tệp, DXF từng tờ (ô tên, chữ, dẫn chiếu, cỡ chữ, kiểu nét), cây sản phẩm JSON, bảng kê, bộ gộp (số thực thể theo ô, DWG đọc ngược qua ODA), PDF (khổ trang, số trang, so điểm ảnh).
- Động cơ luật và gói luật nội bộ `NOI_BO_WX` (nhóm A, B, C, E2, tài liệu tham khảo, mục kiểm của người); chỉ điều khoản APPROVED và đang bật mới chạy, mặc định trong kho đều PENDING.
- Quyết định «giữ nguyên» (waive) của CEO, báo cáo Markdown với sáu con số tổng hợp, biểu ngữ «CHƯA CÓ LUẬT NÀO CHẠY».
- CLI `python -m hstk init|audit|waive`.
- Skill `hstk-init`, `hstk-audit` và tài liệu `hstk-shared/references/khuon-ho-so.md`.
- Công cụ `tools/seed_defects.py`: cấy chín loại lỗi vào bản sao hồ sơ và ghi phát hiện kỳ vọng; `hstk.render.render_sheet_pdf` dùng chung cho bộ dựng hồ sơ giả và công cụ cấy lỗi.
