---
tai_lieu: PROFILE
phase: P0
chu_tri: lead
phien_ban: R0
ngay: {{NGAY}}
trang_thai: du-thao
---

# HỒ SƠ DỰ ÁN (Project profile) — `{{MA_TK}}`

> **Nguồn tham số duy nhất của dự án.** Mọi agent `mpb-*` đọc file này trước khi làm. Agent **không** ghi cứng mã thiết kế, đường dẫn, vật liệu hay căn cứ đăng kiểm; chỉ lấy từ đây. Chỉ CEO/Lead sửa file này. Mỗi lần sửa thì tăng phiên bản và ghi vào mục 9.

## 1. Định danh

| Khóa | Giá trị | Ghi chú |
|---|---|---|
| `ma_tk` | {{MA_TK}} | Ký hiệu thiết kế, dùng trong mã hồ sơ |
| `ten_tam` | {{TEN_TAM}} | Tên tàu tạm; tên chính thức: CHỜ CEO |
| `tien_to` | `[DV]` | Tiền tố đơn vị trong mã hồ sơ; CHỜ CEO nếu chưa chốt |
| `ho_so_root` | {{HO_SO_ROOT}} | Thư mục gốc của bộ hồ sơ (tương đối với thư mục dự án) |
| `thiet_ke` | {{THIET_KE}} | `moi` = có P2 đầy đủ; `cai_tien` = được phép rút gọn P2 (Pahl–Beitz §1.4) |

## 2. Loại phương tiện

| Khóa | Giá trị | Ghi chú |
|---|---|---|
| `loai` | {{LOAI}} | `usv` · `xuong` · `noi_dac_biet` · `ban_ngam` (xem `vessel-profiles.md`) |
| `nguoi_tren_tau` | {{NGUOI}} | Số người lớn nhất khi khai thác (0 với tàu không người lái). Quyết định nhiều ngưỡng quy chuẩn |
| `tu_hanh` | {{TU_HANH}} | `co` / `khong`: có động cơ đẩy hay không (phương tiện nổi đặc biệt có thể `khong`) |
| `dang_than` | CHỜ P2 | Một thân / hai thân / lướt / phao…; chốt ở G2 |
| `vat_lieu_than` | {{VAT_LIEU}} | Ví dụ `nhom_5083`, `thep_ah36`, `frp`, `hdpe`; agent kết cấu đọc giá trị này |

## 3. Nhiệm vụ và tải chính

| Khóa | Giá trị | Ghi chú |
|---|---|---|
| `nhiem_vu` | {{NHIEM_VU}} | Một câu, không dữ liệu mật |
| `thiet_bi_nhiem_vu` | {{THIET_BI}} | Ví dụ "thu thả UUV 560 kg", "cẩu 2 t", "bệ thử vũ khí", "không có" |
| `ten_nhom_D` | {{TEN_NHOM_D}} | Tên nhóm hồ sơ D (thiết bị nhiệm vụ), ví dụ "Thiết bị thu thả UUV" |

## 4. Căn cứ đăng kiểm

| Khóa | Giá trị | Ghi chú |
|---|---|---|
| `can_cu_loi` | {{CAN_CU}} | Ví dụ `QCVN 03:2025/BGTVT` (tàu biển cỡ nhỏ < 24 m) |
| `cot_bo_sung` | {{COT_BO_SUNG}} | Cột thêm trong ma trận căn cứ: `quan_su`, `mass` (IMO MASS/DNV/LR), `khac` |
| `van_ban_goc` | `01_Inputs/…pdf` | Văn bản quy chuẩn có trong dự án; ô nào chưa đối chiếu thì ghi CXM |
| `mau_ho_so` | {{MAU}} | Bộ mẫu hồ sơ tham chiếu (ví dụ bộ XLK-01) |
| `khong_dung` | — | Mã hồ sơ CEO đã bỏ (ví dụ `B.5, B.14, E.10`). Chỉ CEO mở lại |

## 5. Chuyên ngành bật/tắt

Mặc định theo `loai` (bảng trong `vessel-profiles.md`). Ghi đè tại đây nếu cần.

| Agent | Bật | Mã ngắn |
|---|---|---|
| mpb-naval-architect | co | NA |
| mpb-hydrodynamics | co | HD |
| mpb-structure | co | KC |
| mpb-machinery-electrical | {{BAT_ME}} | ME |
| mpb-autonomy-c2 | {{BAT_C2}} | C2 |
| mpb-mission-system | {{BAT_TB}} | TB |
| mpb-fabrication-cost | co | CT |
| mpb-classification | co | ĐK |

## 6. Ràng buộc xưởng và quy tắc chung

| Khóa | Giá trị |
|---|---|
| `xuong` | Khổ xưởng, cửa xưởng, cẩu: CHỜ CEO |
| `nhan_luc` | Ví dụ 26 người, 4 phân xưởng |
| `ngon_ngu` | Tài liệu tiếng Việt, mã tiếng Anh |
| `don_vi` | Hệ mét (kn chỉ cho tốc độ tàu) |
| `bao_mat` | Không dữ liệu mật; không giá nhà cung cấp (chỉ đơn giá định mức/khoảng) |
| `noi_dia_hoa_min` | 50% (G3-d, chương trình quốc phòng VN); ghi `n/a` nếu không áp dụng |

## 7. Đội AI và điều phối

| Khóa | Giá trị | Ghi chú |
|---|---|---|
| `dieu_phoi` | {{DIEU_PHOI}} | `wxhub` = Lead WX-Hub giao worker; `agent_tool` = phiên Claude Code gọi subagent |
| `model_phase` | opus | Agent phase và cổng |
| `model_chuyen_nganh` | sonnet | Agent chuyên ngành |
| `reviewer` | codex | Mọi việc phải có review |
| `do_sau_toi_da` | 4 | Độ sâu đồ thị việc |
| `song_song_toi_da` | 3 | Số worker cùng lúc |

## 8. Bảng nhãn nguồn tri thức (notebook)

Agent chỉ ghi **nhãn**. Bỏ trống ID nếu không có notebook; khi đó agent trích sách/tiêu chuẩn trực tiếp và ghi "không có notebook".

| Nhãn | Nội dung | ID notebook |
|---|---|---|
| `[PB-FM]` | Pahl-Beitz Full Mastery | {{NB_PB_FM}} |
| `[PB-T1]` | Thiết kế kỹ thuật P&B Tập 1 | {{NB_PB_T1}} |
| `[KL9-III]` | Konstruktionslehre 9 Teil III (khái niệm) | {{NB_KL9}} |
| `[PB-2.1]` | P&B Engineering Design 2.1 | {{NB_PB_21}} |
| `[PB-EDSA]` | Engineering Design: A Systematic Approach | {{NB_PB_EDSA}} |
| `[VDI2221]` | VDI 2221 | {{NB_VDI2221}} |
| `[TKHT-VD]` | Thiết kế hiện thân vòng đời | {{NB_TKHT}} |
| `[NAC]` | Naval architect council | {{NB_NAC}} |
| `[FAB]` | Chế tạo phương tiện nổi (vật liệu của dự án) | {{NB_FAB}} |
| `[MISSION]` | Thiết bị nhiệm vụ (ví dụ LARS) | {{NB_MISSION}} |

## 9. Lịch sử sửa

| Ngày | Rev | Nội dung | Người sửa |
|---|---|---|---|
| {{NGAY}} | R0 | Khởi tạo bằng `marine-init` | Lead |
