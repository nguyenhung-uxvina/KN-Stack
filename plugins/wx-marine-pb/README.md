# wx-marine-pb

Hệ multi-agent Pahl–Beitz cho thiết kế **phương tiện nổi**: USV không người lái, xuồng có người lái, phương tiện nổi đặc biệt (phao, bè, cầu phao, bệ nổi), bán ngầm/UUV. Rút từ dự án UU-USV01 (Workshop X, 12/2026).

Đầu ra cho mỗi dự án: danh sách yêu cầu, khái niệm, hiện thân, chi tiết, phương án chế tạo, dự toán (định mức/khoảng), và bộ hồ sơ đăng kiểm theo mẫu K00–K08.

## Thành phần

| Loại | Tên | Vai trò |
|---|---|---|
| Skill | `marine-init` | Khởi tạo dự án: cây `<HS>`, `Project_profile.md`, danh mục hồ sơ đã lọc |
| Skill | `marine-phase` | Chạy P1–P4: preflight, phiếu YC, giao agent, tích hợp |
| Skill | `marine-gate` | Chấm cổng G1/G2/G3/GR, trình CEO |
| Skill | `marine-pb-method` | Tri thức: phương pháp, quy tắc R1–R13, danh mục mẫu, sổ tay điều phối, đồng bộ HELIX |
| Agent phase (opus) | `mpb-p1-task-clarify`, `mpb-p2-concept`, `mpb-p3-embodiment`, `mpb-p4-detail` | Chủ trì từng phase |
| Agent cổng (opus) | `mpb-gate-reviewer` | Chấm độc lập, không sửa thiết kế |
| Agent chuyên ngành (sonnet) | `mpb-naval-architect`, `mpb-hydrodynamics`, `mpb-structure`, `mpb-machinery-electrical`, `mpb-autonomy-c2`, `mpb-mission-system`, `mpb-fabrication-cost`, `mpb-classification` | Làm theo phiếu YC; độ sâu sb / R0 / chốt |
| Script | `scripts/check_ownership.py` | Kiểm frontmatter agent, mỗi hồ sơ đúng 1 chủ trì, danh mục dự án |
| Script | `scripts/check_icd_debt.py` | Đếm sổ giao diện và sổ nợ; với `--gate` áp tiêu chí của cổng |
| Script | `skills/marine-init/scripts/init_project.py` | Sinh dự án (chỉ thư viện chuẩn Python) |

Mọi tham số dự án (mã, đường dẫn, loại, vật liệu, căn cứ đăng kiểm, chuyên ngành bật/tắt, ID notebook) nằm trong **một file**: `<HS>/00_Phuong_phap/Project_profile.md`. Agent chỉ dùng nhãn nguồn (`[PB-FM]`, `[NAC]`…), không ghi cứng ID.

## Cài đặt

Chạy thử tại chỗ:
```bash
claude --plugin-dir D:/KN-Stack/plugins/wx-marine-pb
```

Qua marketplace `workshop-x` của KN-Stack: thêm vào `plugins/.claude-plugin/marketplace.json`:
```json
{
  "name": "wx-marine-pb",
  "source": "./wx-marine-pb",
  "description": "Hệ multi-agent Pahl-Beitz cho thiết kế USV, xuồng, phương tiện nổi đặc biệt, bán ngầm",
  "version": "0.1.0"
}
```
rồi `/plugin install wx-marine-pb@workshop-x`.

Yêu cầu: Python ≥ 3.9. Tùy chọn: MCP `notebooklm-mcp` (tra notebook theo nhãn), WX-Hub (điều phối nhiều worker), skill KN-Stack `helix-*`, `gate*`, `forge-*`.

## Cách dùng

1. **Khởi tạo**
   ```
   /wx-marine-pb:marine-init E:/xCAD/DU_AN_MOI AB-USV02 usv
   ```
   CEO điền các ô `CHỜ CEO` trong `Project_profile.md`, đưa văn bản quy chuẩn gốc vào dự án.
2. **Chạy phase:** `/wx-marine-pb:marine-phase P1` → agent P1 lập DSYC, ra phiếu cho C2 (H.1), CT, ĐK.
3. **Chấm cổng:** `/wx-marine-pb:marine-gate G1` → reviewer chấm, CEO quyết.
4. Lặp P2 → G2 → P3 → G3 → P4 → GR.

Mặc định theo loại phương tiện:

| Loại | C2 | TB | Hồ sơ riêng |
|---|---|---|---|
| `usv` | bật | theo thiết bị nhiệm vụ | H.*, I.10–I.14, C.6 |
| `xuong` | tắt | theo thiết bị nhiệm vụ | G.6 |
| `noi_dac_biet` | tắt | theo thiết bị nhiệm vụ | C.10; bỏ nhóm đẩy nếu không tự hành |
| `ban_ngam` | bật | theo thiết bị nhiệm vụ | B.15, B.16, I.18, H.* |

## Đồng bộ với HELIX (từ 0.2.0)

Bốn cơ chế xuyên phase lấy từ HELIX, chép vào plugin nên **chạy được khi không có KN-Stack**. Chi tiết: `skills/marine-pb-method/references/helix-sync.md`.

| Cơ chế | Tệp trong `<HS>/00_Phuong_phap/` | Tiêu chí cổng |
|---|---|---|
| Sổ giao diện có phiên bản v0–v4 | `ICD.md` | G1-j, G2-k, G3-h, G3-m, GR-h |
| Sổ nợ tích hợp | `So_no_tich_hop.md` | G1-k, G2-l, G3-n, GR-i |
| Nhật ký thiết kế | `Nhat_ky_thiet_ke.md` | — (R13) |
| Trạng thái dự án, mức điểm HELIX | `Trang_thai_du_an.md` | GR-a có ngưỡng 3,5/4,0 |

Dự án khởi tạo bằng bản 0.1.0 chưa có bốn tệp này. Chạy `init_project.py` với cùng `--root`, `--ma`, `--loai`, `--thiet-bi` và thêm `--only-living`: script chỉ thêm tệp còn thiếu, không đụng `Project_profile.md` hay tệp nào đã có. Bản sao `agent-rules.md` và `pahl-beitz-marine.md` trong dự án cũ vẫn là bản 0.1.0; muốn áp tiêu chí cổng mới thì chép tay hai tệp đó từ plugin.

## Nguyên tắc bất biến
- CEO quyết: phân loại D/W, chọn khái niệm, bố cục, thông số tới hạn, mọi cổng. Agent đề xuất và ghi `CHỜ CEO`.
- Không dữ liệu mật, không giá nhà cung cấp, chỉ hệ mét.
- Điều khoản quy chuẩn phải đối chiếu văn bản gốc (có trang); chưa đối chiếu thì ghi `CXM`.
- Logic trạng thái (fail-safe, liên động) phải có bảng kiểm đóng kín (R11).

## Kiểm
```bash
python scripts/check_ownership.py                    # plugin
python scripts/check_ownership.py --project <HS>     # một dự án
python scripts/check_icd_debt.py --project <HS> --gate G3   # sổ giao diện và sổ nợ theo cổng
```
