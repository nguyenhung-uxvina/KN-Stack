---
name: marine-pb-method
description: Phương pháp Pahl-Beitz và quy tắc hệ multi-agent cho thiết kế phương tiện nổi (USV, xuồng có người lái, phương tiện nổi đặc biệt, bán ngầm/UUV). Dùng khi cần tra quy trình P1-P4, tiêu chí cổng G1/G2/G3/GR, quy tắc R1-R11, cơ chế phiếu YC/TL, danh mục hồ sơ đăng kiểm mẫu, mặc định theo loại phương tiện, hoặc cách điều phối WX-Hub/Agent tool. Kích hoạt với các cụm "Pahl-Beitz cho tàu", "quy trình thiết kế USV", "tiêu chí cổng G2", "danh mục hồ sơ đăng kiểm", "phiếu YC", "wx-marine-pb".
---

# Phương pháp wx-marine-pb

Skill tri thức. Đọc đúng file tham chiếu cần cho câu hỏi; không nạp tất cả.

| Cần gì | Đọc |
|---|---|
| Cây thư mục, các bước P1–P4, tiêu chí cổng, vòng lặp, chế tạo–dự toán theo phase | `references/pahl-beitz-marine.md` |
| Danh sách 13 agent, quy tắc R1–R13, phiếu YC/TL, ranh giới, đăng kiểm khi quy chuẩn lõi im lặng | `references/agent-rules.md` |
| Đồng bộ với HELIX: đối chiếu cổng và mức điểm, sổ giao diện v0–v4, sổ nợ tích hợp, nhật ký thiết kế | `references/helix-sync.md` |
| Mặc định theo loại phương tiện, yêu cầu D bắt buộc ở P1, hàng hộp hình thái | `references/vessel-profiles.md` |
| Danh mục hồ sơ đăng kiểm mẫu (mã, phase, chủ trì, điều kiện) | `references/dossier-catalog.md` |
| Điều phối: brief WX-Hub, gọi Agent tool, trình tự chuẩn, bài học, mẫu báo cáo CEO | `references/orchestration-playbook.md` |
| Ví dụ thật (UU-USV01, đối chiếu QCVN 03:2025) | `references/example-uu-usv01.md` |

## Nguyên tắc cốt lõi
- Mọi tham số dự án nằm ở `<HS>/00_Phuong_phap/Project_profile.md`. Agent không ghi cứng mã, đường dẫn, vật liệu, căn cứ.
- Quyết định của CEO (R4) không tự động hóa: phân loại D/W, chọn khái niệm, bố cục sơ bộ, thông số tới hạn, quyết định cổng.
- Không giá nhà cung cấp, không dữ liệu mật, chỉ hệ mét (R1).
- Điều khoản quy chuẩn phải đối chiếu văn bản gốc; chưa đối chiếu thì ghi `CXM` (R2).
- Giao diện và nợ giữa các chuyên ngành nằm ở hai sổ trong `<HS>/00_Phuong_phap/`; chỉ agent phase đang chủ trì ghi (R12). Quyết định ghi vào nhật ký thiết kế (R13).

## Skill liên quan trong plugin
- `marine-init` — khởi tạo dự án mới (cây thư mục, hồ sơ dự án, danh mục lọc).
- `marine-phase` — chạy một phase (preflight, phiếu YC, giao việc, tích hợp).
- `marine-gate` — chấm cổng G1/G2/G3/GR.
