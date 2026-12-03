# Changelog

## 0.2.0 — Đợt 2

- Gói NOI_BO_WX lên ấn bản 2026.2 (SHEET_REF_IN_RANGE đổi nội dung) và chờ CEO duyệt lại; tệp duyệt 2026.1 giữ làm bản ghi lịch sử nên mọi điều khoản đang PENDING. Bộ sinh gói gặp tệp duyệt của ấn bản cũ thì đặt mọi điều khoản về PENDING và in cảnh báo thay vì dừng.
- SHEET_REF_IN_RANGE hiểu «tờ n/m»: n không vượt m, và m khớp số tờ của bản vẽ cùng ký hiệu trong cây; «tờ n» đơn lẻ giữ phép kiểm cũ. `init` đoán khối khung in theo hậu tố khổ giấy (A3, A4) thay vì theo số INSERT.
- Lệnh `python -m hstk check` ghi kết quả mục kiểm có người (`_hstk/phat_hien/kiem_nguoi.json`); báo cáo chia mục còn mở, đã kiểm đạt, không đạt; tổng thêm số đã kiểm.
- Lệnh `python -m hstk luat list|diff|verify-request|verify-import|approve` và skill `hstk-luat`: liệt kê điều khoản, so với ấn bản đã duyệt gần nhất (băm từng điều khoản, hoặc `revised_in` với tệp duyệt cũ chưa có băm), lập yêu cầu đối chiếu nguồn từ PDF gốc (ảnh 200 dpi), nhập kết quả MATCH/DIFF, ghi quyết định duyệt của CEO thành dữ liệu rồi sinh lại gói. Lệnh ghi hoàn tác nguyên trạng khi thất bại; ấn bản mới chép tệp duyệt cũ vào `approvals/_lich_su/` và không thừa hưởng quyết định cũ.
- `content_sha256` của nguồn trích dẫn bao cả tham chiếu và trang của từng đoạn; quyết định duyệt mang `clause_sha256`, điều khoản sửa mà không tăng ấn bản thì về PENDING kèm cảnh báo. Điều khoản có `revised_in` (SHEET_REF_IN_RANGE, HUMAN_D1, HUMAN_D2, HUMAN_E1 của NOI_BO_WX 2026.2).
- Phiên bản 0.2.0.
- Đợt sửa cuối (rà soát cả nhánh): chuỗi tin cậy. `luat diff` so với ấn bản cũ hơn đã duyệt gần nhất và có cột quyết định của CEO cho ấn bản này; mọi quyết định cùng ấn bản phải có `clause_sha256`; `load_packs` đối chiếu từng điều khoản APPROVED với tệp duyệt và nguồn (mô-đun mới `hstk.packcheck`, một định nghĩa các băm cho bộ sinh và cho lúc chạy), báo cáo ghi băm tệp gói và nguồn gói; kết quả kiểm có người gắn với ấn bản và băm điều khoản.
- Đợt sửa cuối: không tạo niềm tin sai. Điều khoản bị bỏ qua vì bản khai chưa khai được đếm và liệt kê, biểu ngữ báo cả khi luật đã duyệt mà không luật nào cho kết quả; tệp Word chưa khai được liệt kê (init và báo cáo); tài liệu đã khai mà không đọc được làm TEXT_DOC_SYMBOL báo vi phạm, DOSSIER_COMPONENTS nói «có khai nhưng không đọc được»; bìa không có ký hiệu bị báo ở K3.
- Đợt sửa cuối: lời điều khoản (phạm vi) của K1C, K1D, K2, K2DD, K3, K4, K5A và SHEET_REF_IN_RANGE nói đúng điều mã làm và ghi «cách hiểu của người dựng luật, chờ CEO duyệt»; hai gói sinh lại. Vị trí phát hiện trong tài liệu Word có tệp, phần, «đoạn n» và đoạn trích; `w:tab` giữ là dấu tab để K3 thấy; danh sách tên cũ và mẫu tài liệu vắng bỏ trùng; `documents[].pdf` được kiểm đường dẫn như `docx`.
- Lưu ý nâng cấp: các tệp `ho_so.json` đã có giữ nguyên `sheet_ref_regex` cũ đã lưu cho tới khi được sinh lại (`init --force` ghi đè cả bản khai) hoặc sửa tay; mẫu mới mới hiểu «tờ n/m»; tệp duyệt cũ không có `clause_sha256` chỉ còn dùng làm mốc so sánh của ấn bản cũ.
- Kiểm thử không còn phụ thuộc trạng thái duyệt của gói luật trong kho: bộ kiểm thử dựng một bản sao «nguyên trạng» (mọi điều khoản PENDING, mọi nguồn chưa đối chiếu) cho các bài cần trạng thái đó; một bài riêng kiểm tính nhất quán của gói thật ở mọi trạng thái hợp lệ.
- Đối chiếu nguồn TT05_2026 2026.1 (03/12/2026): 12/12 trích dẫn khớp ảnh trang gốc, nhập bằng `luat verify-import`. CEO duyệt theo lô TT05_2026 2026.1 (9 luật máy, 3 mục kiểm có người) và NOI_BO_WX 2026.2 (22 luật máy, 17 mục kiểm có người); tệp duyệt 2026.1 chuyển vào `approvals/_lich_su/`.
- Đóng Đợt 2 (03/12/2026): chạy trên một hồ sơ thật dấu T (dữ liệu để ngoài kho). Hồ sơ sạch: 31/31 luật máy chạy, 2 phát hiện ở tài liệu chữ, CEO quyết sửa hồ sơ ở Đợt 3; luật TT05 không có phát hiện. Hồ sơ cấy 11 lỗi (9 lỗi bản vẽ, 2 lỗi Word): 13 phát hiện kỳ vọng, bắt đủ 13, không thừa. Không luật nào phải sửa vì báo sai.
- Chuyển Đợt 3: câu mô tả SHEET_REF_IN_RANGE và Điều 8 chưa nói hết điều mã làm; yêu cầu đối chiếu nên in khoảng trang cho đoạn vắt qua hai trang; `luat rehash`; các nhóm điều khoản còn lại của Thông tư 05.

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
