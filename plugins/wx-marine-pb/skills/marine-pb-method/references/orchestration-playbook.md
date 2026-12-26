# SỔ TAY ĐIỀU PHỐI (rút từ dự án UU-USV01, 12/2026)

Dành cho người điều phối: Lead WX-Hub, hoặc phiên Claude Code chính dùng công cụ Agent.

## 1. Hai cách chạy

**Cách A – WX-Hub (`dieu_phoi = wxhub`).** Lead tạo task cho worker. Brief mở đầu bằng:

```text
VAI: theo agent `<tên>` của plugin wx-marine-pb — đọc toàn bộ định nghĩa agent đó,
`agent-rules.md` và `<HS>/00_Phuong_phap/Project_profile.md` trước khi làm.
PHASE / ĐỘ SÂU: <P2 – sb | P3 – R0 | P4 – chốt>
NHIỆM VỤ: <phiếu YC tại <HS>/…/Chuyen_nganh/YC-…md>
ĐẦU VÀO: <đường dẫn>   ĐẦU RA: <đường dẫn>
TIÊU CHÍ XONG: <trích "Tiêu chí hoàn thành" của agent>
CẤM: sửa file không chủ trì; tự quyết mục CHỜ CEO; giá nhà cung cấp.
```

Mỗi task làm có một task review (`reviewOf`), giao cho reviewer trong hồ sơ dự án.

**Cách B – công cụ Agent (`dieu_phoi = agent_tool`).** Phiên chính gọi `Agent` với `subagent_type: "wx-marine-pb:<tên>"` và đưa nội dung phiếu YC làm prompt. Subagent không gọi tiếp được subagent khác, nên phiên chính tự điều phối các chuyên ngành.

## 2. Trình tự chuẩn

| Bước | Việc | Song song |
|---|---|---|
| 0 | `marine-init`: hồ sơ dự án, cây thư mục, danh mục hồ sơ lọc theo loại | — |
| 1 | Đợt đầu vào: `00_Dau_vao/*`, khung đăng kiểm (A.1, A.2, A.9) bằng `mpb-classification` | Có |
| 2 | `mpb-p1-task-clarify` + phiếu cho ĐK, C2 (H.1 nếu bật), CT | ĐK, C2 song song |
| 3 | `mpb-gate-reviewer` G1 → CEO | — |
| 4 | `mpb-p2-concept` → phiếu YC sb cho NA, HD, TB, ME, C2, CT, ĐK | Chuyên ngành song song; NA↔HD lặp 2–3 lượt |
| 5 | G2 → CEO chọn khái niệm và chốt các giả định | — |
| 6 | `mpb-p3-embodiment` → phiếu R0. Thứ tự theo ICD: NA/HD trước, rồi KC/TB/ME/C2 | CT lập dự toán dự thảo trước bước 13 |
| 7 | G3 → CEO | — |
| 8 | `mpb-p4-detail` → phiếu chốt, các quy trình thử I.* | Song song theo nhóm K |
| 9 | `mpb-classification` A.8 (script) → GR → CEO | — |

## 3. Bài học (bắt buộc áp dụng)

1. **Chia đợt nhỏ.** Một đợt WX-Hub giới hạn **20 task không tính review** và độ sâu đồ thị ≤ 4. Mỗi phase nên là một đợt riêng. Không dồn P1→P4 vào một đợt.
2. **Không tạo phụ thuộc vòng tròn.** Ví dụ thực tế: task H.1 phụ thuộc task P1, trong khi cổng G1 lại cần H.1. Việc cổng cần thì phải chạy **trước hoặc song song**, không được đặt sau.
3. **Brief cũ khi quyết định đổi.** Worker chỉ nhận cập nhật khi chính nó hỏi (`answer_task`). Nếu CEO đổi số liệu trong lúc task đang chờ thì hủy và tạo lại task. Hủy task được review trước, rồi mới hủy task review.
4. **Giới hạn vòng review.** Sau 3 vòng bị trả lại, task bị khóa; `retry_task` chỉ mở thêm **một** vòng và chỉ một lần. Cách tránh:
   - brief của tài liệu logic trạng thái phải yêu cầu **bảng kiểm đầy đủ trạng thái** (R11) ngay từ đầu;
   - brief review ghi rõ: "chỉ chặn khi lỗi do bản sửa này gây ra; phát hiện mới không liên quan thì ghi là điểm mở cho phase sau".
5. **Ghi đúng tình trạng câu hỏi CEO.** Lead không được viết vào brief rằng CEO đã trả lời khi CEO chưa trả lời. Giá trị đề xuất dùng tạm giữ nhãn `CHỜ CEO`.
6. **Kiểm lại phát hiện của reviewer trước khi sửa.** Một số phát hiện đã được sửa từ vòng trước. Báo rõ cái nào đúng, cái nào đã sửa.
7. **Đối chiếu quy chuẩn bằng văn bản gốc.** Tóm tắt trên web sai số Phần và bỏ sót phạm vi loại trừ. Đưa PDF vào `01_Inputs/` sớm, trước G1 nếu được.
8. **Đường dẫn có ngoặc vuông** (`[DV]`) làm hỏng wildcard của PowerShell. Dùng Glob/Grep/Read hoặc `-LiteralPath`.
9. **Chi phí và tiến độ mục tiêu.** Nếu CEO chưa có số ở G1 thì ghi ngoại lệ, và giao CT đề xuất trong P2 để chốt trước G2.

## 4. Mẫu báo cáo cho CEO sau mỗi cổng

Gồm 3 phần, mỗi phần chỉ viết khi có nội dung:
1. Đã xong và đã kiểm (điểm cổng, điều kiện).
2. Chưa đạt hoặc lỗi.
3. Việc CEO phải quyết: câu hỏi `CHỜ CEO`, mỗi câu có giá trị đề xuất và hạn chốt.
