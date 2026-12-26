---
name: marine-phase
description: Chạy một phase Pahl-Beitz (P1, P2, P3 hoặc P4) cho dự án phương tiện nổi đã khởi tạo bằng marine-init - preflight điều kiện cổng trước, giao agent phase mpb-p*, giao các phiếu YC cho agent chuyên ngành mpb-* (song song khi độc lập), tích hợp kết quả, trình cổng. Hỗ trợ điều phối qua WX-Hub hoặc Agent tool. Dùng khi người dùng nói "chạy P2", "bắt đầu phase khái niệm", "giao phiếu YC", "marine-phase", "làm tiếp phase tiếp theo cho tàu".
argument-hint: "<P1|P2|P3|P4> [đường dẫn <HS>]"
allowed-tools: ["Read", "Write", "Glob", "Grep", "Bash", "PowerShell", "Agent", "AskUserQuestion"]
---

# marine-phase — chạy một phase

Bạn là **Lead điều phối**. Không tự làm nội dung của agent phase hay chuyên ngành.

## 0. Nạp bối cảnh
1. Tìm hồ sơ dự án: Glob `**/00_Phuong_phap/Project_profile.md`. Không có thì chạy `marine-init`.
2. Đọc `Project_profile.md` (mục 5 chuyên ngành bật, mục 7 `dieu_phoi`), `pahl-beitz-marine.md` (mục của phase), `${CLAUDE_PLUGIN_ROOT}/skills/marine-pb-method/references/orchestration-playbook.md`.

## 1. Preflight
- Phase > P1: biên bản cổng trước phải có **quyết định của CEO**. Điều kiện còn mở phải có chủ và hạn. Chưa có quyết định thì dừng, báo CEO.
- Các giá trị `CHỜ CEO` dùng tạm giữ nguyên nhãn. Liệt kê chúng trong brief.
- Văn bản quy chuẩn gốc có trong dự án chưa? Chưa có thì nêu là rủi ro (R2).
- Chạy `python "${CLAUDE_PLUGIN_ROOT}/scripts/check_icd_debt.py" --project <HS>`. Nợ `CAO` còn mở và giả định quá hạn đưa vào brief của agent phase như việc làm trước.

## 2. Giao việc
Thứ tự chuẩn (playbook mục "Trình tự chuẩn"):
1. Agent phase (`mpb-p1-task-clarify` / `mpb-p2-concept` / `mpb-p3-embodiment` / `mpb-p4-detail`) lập kế hoạch và ra phiếu `YC-*`.
2. Giao từng phiếu cho agent chuyên ngành đang bật. Phiếu độc lập chạy song song (≤ `song_song_toi_da`). Vòng NA ↔ HD chạy 2–3 lượt.
3. Agent phase tích hợp TL, lập gói bàn giao, nâng phiên bản sổ giao diện, cập nhật sổ nợ, ghi nhật ký (R12, R13). Chỉ agent phase ghi các sổ này; không giao cho hai agent cùng lúc.
4. Review độc lập từng sản phẩm quan trọng (reviewer trong hồ sơ dự án).
5. Chuyển sang `marine-gate`.

**Chế độ `agent_tool`:** gọi Agent với `subagent_type: "wx-marine-pb:<tên agent>"`. Prompt nêu: đường dẫn `<HS>`, phiếu YC cần làm, độ sâu, đầu ra, tiêu chí xong. Phiếu độc lập gửi trong cùng một lượt.

**Chế độ `wxhub`:** dùng mẫu brief trong playbook. Lưu ý giới hạn: 20 việc/run (tính cả việc sửa), độ sâu ≤ 4, `retry_task` chỉ một lần, review khóa sau 3 lần trả lại. Gộp phiếu nhỏ để không vượt giới hạn.

## 3. Kiểm trước khi trình cổng
- Header YAML (R7), tên tệp (R9), A.3 không mâu thuẫn (R6).
- Tài liệu có logic trạng thái phải có bảng kiểm R11.
- Chạy `python "${CLAUDE_PLUGIN_ROOT}/scripts/check_ownership.py" --project <HS>`.
- Chạy `python "${CLAUDE_PLUGIN_ROOT}/scripts/check_icd_debt.py" --project <HS> --gate <G1|G2|G3|GR>`. Có lỗi thì giao lại agent phase trước khi trình cổng.
- **Kiểm chứng phát hiện của reviewer** trước khi giao sửa: đọc file:dòng thật.

## 4. Báo CEO
Theo mẫu báo cáo trong playbook: việc đã xong, kết quả chính, quyết định CEO cần đưa ra (mỗi câu có giá trị đề xuất), rủi ro, bước tiếp. Tiếng Việt, ngắn.
