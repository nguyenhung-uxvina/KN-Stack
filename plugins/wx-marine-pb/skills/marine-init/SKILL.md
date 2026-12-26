---
name: marine-init
description: Khởi tạo dự án thiết kế phương tiện nổi mới theo wx-marine-pb - tạo cây thư mục hồ sơ <HS>, sinh Project_profile.md với mặc định theo loại (usv, xuong, noi_dac_biet, ban_ngam), chép quy tắc và phương pháp vào dự án, sinh danh mục hồ sơ đăng kiểm đã lọc. Dùng khi người dùng nói "khởi tạo dự án tàu mới", "init dự án USV", "tạo bộ hồ sơ thiết kế xuồng", "marine-init", hoặc khi agent mpb-* báo không tìm thấy Project_profile.md.
argument-hint: "<thư mục dự án> <mã thiết kế> <loại>"
allowed-tools: ["Read", "Write", "Bash", "PowerShell", "Glob", "AskUserQuestion"]
---

# marine-init — khởi tạo dự án

## 1. Thu thập tham số
Lấy từ lời người dùng; thiếu mục bắt buộc thì hỏi một lần bằng AskUserQuestion (gộp câu hỏi):
- **Bắt buộc:** thư mục dự án (`--root`), mã thiết kế (`--ma`), loại (`--loai`: `usv` · `xuong` · `noi_dac_biet` · `ban_ngam`).
- **Nên có:** thiết bị nhiệm vụ (`--thiet-bi`, "không có" thì tắt TB), tên nhóm D (`--ten-nhom-d`), vật liệu thân (`--vat-lieu`), số người (`--nguoi`), căn cứ lõi (`--can-cu`, mặc định QCVN 03:2025/BGTVT), cột bổ sung (`--cot-bo-sung`), thiết kế mới/cải tiến (`--thiet-ke`), điều phối (`--dieu-phoi wxhub|agent_tool`).
- **Tùy chọn:** `--notebooks <file.json>` ánh xạ `PB_FM`, `PB_T1`, `KL9`, `PB_21`, `PB_EDSA`, `VDI2221`, `TKHT`, `NAC`, `FAB`, `MISSION` sang ID notebook. ID chỉ nằm trong hồ sơ dự án; agent chỉ dùng nhãn.

Không đưa dữ liệu mật hay giá nhà cung cấp vào tham số. Giá trị chưa biết để mặc định `CHỜ CEO`.

## 2. Chạy script
```bash
python "${CLAUDE_PLUGIN_ROOT}/skills/marine-init/scripts/init_project.py" \
  --root "<thư mục dự án>" --ma <MA> --loai <loai> \
  --thiet-bi "<thiết bị>" --ten-nhom-d "<tên nhóm D>" --vat-lieu <vật liệu>
```
Script:
- tạo `<HS>/00_Phuong_phap`, `00_Dau_vao`, `01…04` (kèm `Chuyen_nganh`, `CAD`, `Van_ban`), `90_Dang_kiem/K00…K08`;
- ghi `Project_profile.md`, chép `agent-rules.md`, `pahl-beitz-marine.md`, `vessel-profiles.md`, `helix-sync.md`;
- sinh bốn tệp sống trong `00_Phuong_phap/`: `ICD.md` (sổ giao diện v0: mỗi cặp chuyên ngành đang bật một dòng), `So_no_tich_hop.md`, `Nhat_ky_thiet_ke.md`, `Trang_thai_du_an.md`;
- sinh `Danh_muc_ho_so_dang_kiem.md` (lọc theo điều kiện, giải chủ trì dự phòng `A|B`), khung `Ma_tran_can_cu.md`, `Mau_khung_ten_va_quy_uoc.md`.

Dự án đã khởi tạo bằng bản cũ: thêm `--only-living` để chỉ sinh các tệp sống còn thiếu và `helix-sync.md`, không đổi gì khác.

An toàn: hồ sơ dự án đã có thì dừng (mã thoát 2) trừ khi có `--force`. Kể cả với `--force`, ma trận, quy ước và bốn tệp sống không bị ghi đè; danh mục mới ghi ra `Danh_muc_ho_so_dang_kiem.moi.md` để gộp tay.

## 3. Kiểm
```bash
python "${CLAUDE_PLUGIN_ROOT}/scripts/check_ownership.py" --project "<root>/<HS>"
```
Phải báo `errors=0`.

## 4. Báo người dùng (tiếng Việt, ngắn)
- đường dẫn `<HS>`, loại, chuyên ngành bật/tắt, số hồ sơ giữ/bỏ;
- các ô `CHỜ CEO` trong hồ sơ dự án cần CEO điền (tên tàu, `tien_to`, xưởng, `khong_dung`…);
- bước tiếp: đưa văn bản quy chuẩn gốc vào `<HS>/00_Dau_vao/` (hoặc thư mục đầu vào sẵn có của dự án, ghi đường dẫn vào `van_ban_goc`), rồi chạy `marine-phase P1`.
