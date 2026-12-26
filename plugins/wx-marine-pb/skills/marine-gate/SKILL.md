---
name: marine-gate
description: Chấm cổng chất lượng G1, G2, G3 hoặc GR cho dự án phương tiện nổi theo wx-marine-pb - giao mpb-gate-reviewer chấm độc lập theo tiêu chí công bố, kiểm chứng phát hiện, trình CEO kết luận đề xuất ĐẠT / ĐẠT CÓ ĐIỀU KIỆN / CẦN SỬA và các quyết định cần đưa ra, ghi quyết định CEO vào biên bản. Dùng khi người dùng nói "chấm cổng G1", "gate review tàu", "trình G2", "chấm lại cổng", "marine-gate".
argument-hint: "<G1|G2|G3|GR> [đường dẫn <HS>]"
allowed-tools: ["Read", "Write", "Glob", "Grep", "Bash", "PowerShell", "Agent", "AskUserQuestion"]
---

# marine-gate — chấm cổng

## 1. Chuẩn bị
- Tìm `<HS>` (Glob `**/00_Phuong_phap/Project_profile.md`); đọc bảng tiêu chí của cổng trong `pahl-beitz-marine.md`.
- Xác nhận gói bàn giao của phase đã có (`P<n>_Ho_so_ban_giao.md`). Chưa có thì quay lại `marine-phase`.
- Chạy `python "${CLAUDE_PLUGIN_ROOT}/scripts/check_icd_debt.py" --project <HS> --gate <cổng>` và đưa kết quả cho reviewer.
- Xác định lần chấm: lần đầu, hay chấm lại (R<k+1>, chỉ phạm vi phát hiện cũ và mục bị ảnh hưởng).

## 2. Giao chấm
Gọi Agent `subagent_type: "wx-marine-pb:mpb-gate-reviewer"` (hoặc việc WX-Hub tương đương). Prompt nêu cổng, `<HS>`, lần chấm, biên bản cũ nếu chấm lại. Reviewer chỉ ghi biên bản, không sửa thiết kế.

## 3. Kiểm biên bản
- Mỗi điểm có bằng chứng file:dòng; mở vài dòng để kiểm thật.
- Không có giá trị `CHỜ CEO` nào bị coi là đã duyệt.
- Điều kiện chuyển phase có chủ và hạn.
- Biên bản có mức điểm HELIX của dòng `-a`. Điểm dưới 2,5 thì trình CEO ba hướng ngay.
- Cùng một cổng đã CẦN SỬA 2 lần thì lần 3 trình CEO ba hướng (sửa hẹp / nhận có điều kiện / dừng).

## 4. Trình CEO
Dùng AskUserQuestion, mỗi câu tự đứng được:
- kết luận đề xuất và điểm;
- các điều kiện, kèm phương án khuyến nghị (đặt đầu, ghi "(Recommended)");
- các câu `CHỜ CEO` cần chốt ở cổng này.

Ghi quyết định CEO vào cuối biên bản (mục "Quyết định CEO", ngày). Agent không tự ghi quyết định thay CEO.

Sau khi CEO quyết, bạn (Lead) ghi ba chỗ, theo `helix-sync.md`:
- một dòng vào `<HS>/00_Phuong_phap/Trang_thai_du_an.md` (cổng, lần, ngày, điểm, kết luận đề xuất, mức điểm HELIX, quyết định CEO, tỷ lệ giao diện `Chốt`, số nợ mở);
- mỗi điều kiện chuyển phase thành một mục trong `So_no_tich_hop.md`;
- một mục nhật ký ghi quyết định của CEO.

## 5. Sau cổng
- ĐẠT / ĐẠT CÓ ĐIỀU KIỆN: chạy `marine-phase` phase kế tiếp, điều kiện đưa vào preflight.
- CẦN SỬA: lập danh sách sửa theo chủ trì, chạy lại các phiếu liên quan, rồi chấm lại.
