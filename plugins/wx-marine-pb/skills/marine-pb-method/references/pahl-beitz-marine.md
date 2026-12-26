# PHƯƠNG PHÁP PAHL–BEITZ CHO PHƯƠNG TIỆN NỔI

Tài liệu phương pháp dùng chung. **Không chứa thiết kế.** Nhãn nguồn như `[PB-FM]` tra ID trong `Project_profile.md`, mục 8. Nội dung ghi **(ánh xạ)** là cách áp phương pháp cho phương tiện nổi: đó là đề xuất, không trích từ nguồn.

## 0. Cây thư mục hồ sơ (`<HS>/`)

```
<HS>/
├── 00_Phuong_phap/        Project_profile.md, bản sao phương pháp, và bốn tệp sống:
│                          ICD.md, So_no_tich_hop.md, Nhat_ky_thiet_ke.md, Trang_thai_du_an.md
├── 00_Dau_vao/            thông số tải nhiệm vụ, bài học dự án cũ, benchmark
├── 01_P1_Lam_ro_nhiem_vu/ (+ Chuyen_nganh/)
├── 02_P2_Khai_niem/       (+ Chuyen_nganh/, Van_ban/)
├── 03_P3_Hien_than/       (+ Chuyen_nganh/, CAD/)
├── 04_P4_Chi_tiet/        (+ Chuyen_nganh/, CAD/)
└── 90_Dang_kiem/          Danh_muc_ho_so_dang_kiem.md, Ma_tran_can_cu.md,
                           Mau_khung_ten_va_quy_uoc.md, K00/ … K08/
```

## 1. Khung tổng

1. Bốn phase: **Làm rõ nhiệm vụ → Khái niệm → Hiện thân → Chi tiết**. Sau mỗi phase có bước quyết định. *"The smallest possible iteration loop is desirable"* (P&B 2007, tr.129) `[PB-FM]`.
2. Các quy trình là hướng dẫn hành động, không phải thuật toán `[PB-FM]` `[PB-T1]`.
3. Trước P2 phải quyết định có cần thiết kế khái niệm hay dùng giải pháp đã biết `[PB-FM]`:
   - `thiet_ke = moi` thì làm P2 đầy đủ;
   - `thiet_ke = cai_tien` thì P2 được rút gọn (≥ 2 biến thể), có lý do ghi trong gói P1.
4. Dòng **E-M-S** (năng lượng – vật chất – tín hiệu) xuyên cả 4 phase `[PB-2.1]`.
5. **Cổng** G1 (sau P1), G2 (sau P2), G3 (sau P3), GR (phát hành, sau P4) (ánh xạ, theo hệ 3-Gate KN-Stack `[KN:gate1/2/3]`, `[KN:helix-quality-gate]`; GR tương ứng Gate 4 của HELIX). Cổng **không tự động hóa**: agent cổng chỉ đề xuất, CEO quyết.
6. **Quy tắc chấm cổng:**
   - Chỉ dòng `-a` là điểm 0–4 có trọng số, so với ngưỡng.
   - Mọi dòng khác là điều kiện bắt buộc, chấm Đạt / Không đạt.
   - Không đạt một dòng bắt buộc thì kết luận **CẦN SỬA**. Ngoại lệ là dòng ghi "tối đa ĐẠT CÓ ĐIỀU KIỆN" (G1-c, G3-c).
   - ĐẠT CÓ ĐIỀU KIỆN: mỗi điều kiện có chủ và hạn trong phase sau, và là một mục trong sổ nợ.
   - Biên bản ghi thêm **mức điểm HELIX** của dòng `-a` (≥ 3,5 PASS; ≥ 3,0 CONDITIONAL PASS; ≥ 2,5 REVISE; dưới 2,5 FAIL). Mức này không thay kết luận cổng. Điểm dưới 2,5 thì nêu ngay ba hướng cho CEO (mục 6).
7. **Bốn cơ chế xuyên phase** (ánh xạ từ HELIX, chi tiết ở `helix-sync.md`): sổ giao diện `ICD.md` có phiên bản v0…v4, sổ nợ tích hợp, nhật ký thiết kế, bảng trạng thái dự án.

```
P1 ─G1─▶ P2 ─G2─▶ P3 ─G3─▶ P4 ─GR─▶ Chế tạo / nộp đăng kiểm
```

## 2. P1 — Làm rõ nhiệm vụ

**Bước** `[PB-FM]` `[PB-T1]` `[PB-2.1]`:
1. Diễn dịch đơn đặt hàng, kể cả yêu cầu ngầm định.
2. Thu thập dữ liệu: khách hàng, dự án cũ, đối thủ, sáng chế (→ `00_Dau_vao/`).
3. Lập danh sách yêu cầu theo checklist **16 đề mục**:
   - 6 đặc trưng: hình học, động học, lực, năng lượng, vật liệu, tín hiệu;
   - 10 ràng buộc: an toàn, công thái học, sản xuất, kiểm tra chất lượng, lắp ráp, vận chuyển, vận hành, bảo trì, chi phí (gồm tiến độ), tái chế.

   Rà thêm theo E-M-S.
4. Phân loại **D** (bắt buộc, viết dạng bất đẳng thức) và **W** (major/medium/minor). D quyết định LOẠI, W quyết định XẾP HẠNG.
5. Biểu mẫu 8 trường; mỗi yêu cầu có **người chịu trách nhiệm** và phiên bản.
6. QFD nếu cần.
7. Nháp trừu tượng hóa và cấu trúc chức năng (P1 lập nháp, P2 chốt).

**Áp cho phương tiện nổi (ánh xạ):**
- Tốc độ quyết định Froude và dạng thân `[NAC]`.
- Trạng thái biển quyết định áp lực cục bộ, ổn định, slamming. Tách cấp sóng hành trình và cấp sóng vận hành thiết bị nhiệm vụ.
- Tải nhiệm vụ quyết định bệ tải, ngân sách khối lượng và trọng tâm.
- Kiểm **phạm vi áp dụng** của quy chuẩn lõi.
- Yêu cầu theo loại phương tiện: xem `vessel-profiles.md`, mục 2.

**Đầu ra** → `01_P1_Lam_ro_nhiem_vu/`:
- `P1_Danh_sach_yeu_cau.md`; `P1_Truu_tuong_hoa_Cau_truc_chuc_nang.md`; `P1_Ke_hoach_kiem_chung.md`; `P1_Ho_so_ban_giao.md`;
- `00_Phuong_phap/ICD.md` lên **v1**; sổ nợ và nhật ký cập nhật;
- hồ sơ ĐK khởi tạo ở P1 (A.1, A.2, A.9; H.1 nếu bật C2).

Bảng danh sách yêu cầu có các cột: `ID | Đề mục | Yêu cầu | Giá trị/Bất đẳng thức | D/W(mức) | Người chịu trách nhiệm | Nguồn | Kiểm chứng A/I/T/D | Phiên bản`.

**Cổng G1:**

| # | Tiêu chí | Ngưỡng |
|---|---|---|
| G1-a | Đầy đủ 20%, định lượng 20%, D/W 10%, bên liên quan 10%, ánh xạ tiêu chuẩn 10%, cấu trúc chức năng 15%, xung đột 15% | ≥ 3,0/4,0 |
| G1-b | Tỷ lệ yêu cầu định lượng | < 60% → CẦN SỬA |
| G1-c | Không còn xung đột giữa các D | Không đạt → tối đa ĐẠT CÓ ĐIỀU KIỆN |
| G1-d | Mọi D có số/bất đẳng thức, hoặc ngoại lệ CEO duyệt bằng văn bản | 100% |
| G1-e | Đủ 8 trường, người chịu trách nhiệm, phiên bản | 100% |
| G1-f | Đủ 16 đề mục + E-M-S | Không bỏ trống |
| G1-g | Mỗi D có A/I/T/D; yêu cầu an toàn có T hoặc D | 100% |
| G1-h | D từ quy chuẩn trỏ tới một dòng `Ma_tran_can_cu.md` | 100% |
| G1-i | Với `usv`/`ban_ngam`: có H.1 ConOps/ODD bản R0 | Có |
| G1-j | ICD v1: mỗi cặp chuyên ngành đang bật có giao diện đã nêu thông số cần giữ, hoặc ghi `Không có` kèm lý do | 100% cặp |
| G1-k | Sổ nợ: mục `CAO` còn mở | 0 |

## 3. P2 — Khái niệm `[KL9-III]`

**Bước:**
1. Trừu tượng hóa.
2. Chốt cấu trúc chức năng: ranh giới hệ, E-M-S, trung lập với lời giải.
3. Tìm nguyên lý làm việc cho từng chức năng con.
4. **Hộp hình thái + ma trận tương thích.** Giải chức năng quyết định lời giải trước (gợi ý theo loại: `vessel-profiles.md`, mục 3).
5. **Danh sách chọn lọc** theo đúng thứ tự A tương thích → B thỏa D → C khả thi → D trong chi phí, rồi mới E/F. Ký hiệu (+)(–)(?)(!). Phương án (?) phải bổ sung thông tin, không loại ngay.
6. Cụ thể hóa **≥ 3 biến thể** bằng số liệu sơ bộ của chuyên ngành (phiếu YC độ sâu `sb`).
7. **VDI 2225:**
   - thang 0–4;
   - `x = Rt`; `y = Re`, có thể tính `Re = C0/C` với `C0 = 0,7 × C_cho phép`;
   - biểu đồ s với `S = √(x·y)`; hồ sơ giá trị; điểm yếu;
   - không trọng số hoặc trọng số thô `[PB-FM]`, kèm phân tích độ nhạy.
8. Đề xuất khái niệm (thỏa mọi D, hồ sơ giá trị cân bằng) kèm phương án dự phòng. **CHỜ CEO chọn.**

**Đầu ra** → `02_P2_Khai_niem/`:
- `P2_Cau_truc_chuc_nang.md`, `P2_Hop_hinh_thai.md`, `P2_Danh_sach_chon_loc.md`, `P2_Bien_the_khai_niem.md`, `P2_Danh_gia_VDI2225.md`, `P2_Khai_niem_chon.md`;
- `P2_Du_toan_so_bo.md` (CT); `P2_Ho_so_ban_giao.md`;
- `00_Phuong_phap/ICD.md` lên **v2** cho khái niệm được chọn; sổ nợ và nhật ký cập nhật;
- hồ sơ ĐK bản `sb` theo danh mục.

**Cổng G2:**

| # | Tiêu chí | Ngưỡng |
|---|---|---|
| G2-a | Đa dạng 15%, chặt chẽ VDI 2225 25%, chất lượng khái niệm chọn 25%, phủ chức năng 15%, khả thi 15%, tài liệu 5% | ≥ 3,5/4,0 |
| G2-b | `Rt` của khái niệm chọn | < 0,70 → CẦN SỬA |
| G2-c | Có tiêu chí 0 điểm hoặc điểm yếu an toàn/tin cậy chưa giải | CẦN SỬA |
| G2-d | Số biến thể đánh giá | ≥ 3 (≥ 2 nếu `cai_tien`) |
| G2-e | Biến thể đã qua A–B, đánh giá cùng mức thông tin | 100% |
| G2-f | Mọi chức năng con có nguyên lý; cặp kề đã kiểm tương thích | 100% |
| G2-g | A.3 bản sb có L, B, Δ, Vmax, công suất, năng lượng, khối lượng và trọng tâm tải nhiệm vụ | Đủ |
| G2-h | Dự toán khoảng trong chi phí cho phép | Trong khoảng |
| G2-i | H.2 sb không còn mối nguy "không chấp nhận" chưa có biện pháp | 0 tồn |
| G2-j | Điều kiện G1 đã đóng, hoặc chỉ còn mục chờ CEO/bên ngoài có chủ và hạn | 100% |
| G2-k | ICD v2: đã đánh dấu giao diện tới hạn; giao diện tới hạn còn `Chưa định` | 0 |
| G2-l | Sổ nợ: mục `CAO` còn mở | 0 |

## 4. P3 — Hiện thân `[PB-EDSA]` §7.1

**15 bước:**
1. Rút yêu cầu quyết định kích thước, bố trí, vật liệu.
2. Ràng buộc không gian theo tỷ lệ.
3. Vật mang chức năng chính; chia mô-đun.
4. Bố cục sơ bộ.
5. Chọn bố cục sơ bộ (CHỜ CEO).
6. Bố cục sơ bộ cho vật mang chính còn lại.
7. Chức năng phụ; ưu tiên chi tiết tiêu chuẩn.
8. Bố cục chi tiết cho vật mang chính.
9. Bố cục chi tiết cho chức năng phụ, ghép bố cục tổng.
10. Đánh giá kỹ thuật–kinh tế ở **cùng mức hiện thân**.
11. Chốt bố cục tổng sơ bộ.
12. Tối ưu, loại điểm yếu.
13. Kiểm lỗi và yếu tố nhiễu. **Mục tiêu chi phí xác lập muộn nhất ở đây.** Cần có dự toán dự thảo của CT trước bước này.
14. Danh mục chi tiết sơ bộ.
15. Chốt bố cục định hình, kèm mô hình 3D tích hợp.

**Ba quy tắc** `[PB-T1]`:
- **Rõ ràng:** đường lực tính được; không lắp ghép kép, không bố trí kép.
- **Đơn giản:** đánh giá ở tầng hệ thống.
- **An toàn** theo 3 tầng:
  - trực tiếp: safe-life / fail-safe, suy giảm chức năng chính phải được báo hiệu; dư thừa không thay được fail-safe;
  - gián tiếp: hệ thống bảo vệ, lưỡng ổn, chống can thiệp;
  - cảnh báo: chỉ là biện pháp cuối.

**Nguyên lý hiện thân** `[PB-EDSA]` §7.4: dòng lực khép kín, ngắn; phân chia nhiệm vụ; tự trợ giúp; ổn định/lưỡng ổn; không lỗi.

**Checklist** Fig. 7.3 `[PB-2.1]`. **DFX theo vòng đời** `[TKHT-VD]`: ăn mòn (cách điện cặp kim loại, tránh khe đọng nước), sản xuất/hàn, lắp ráp chống lắp sai, bảo trì, tiêu chuẩn hiện hành, chi phí (đường chữ U), kiểm tra/thử.

**DFM theo vật liệu** `[FAB]` (agent CT/KC đọc `vat_lieu_than`):
- Nhôm: ưu tiên mặt khai triển được (thân có gờ), chi tiết tự định vị, vùng cấm mối ghép block và outfit, dress-module thử trên bàn.
- Thép: chọn dạng tôn phẳng/cong đơn, trình tự hàn chống biến dạng, sơn lót.
- FRP/HDPE: khuôn, hướng sợi, lớp phủ, mối dán/hàn nhiệt.

**Kiến trúc tàu ở P3** `[NAC]`:
- quá trình lặp tham số;
- thủy tĩnh, ổn định: đường GZ đến ≥ 60°, mặt thoáng, trọng tâm tàu không;
- kết cấu (≤ 24 m): ISO 12215-5 / quy phạm; trình tự áp lực → ứng suất cho phép → tôn → khoảng nẹp → mô đun.

**Đầu ra** → `03_P3_Hien_than/`:
- `P3_Yeu_cau_quyet_dinh_hien_than.md`, `P3_ICD.md` (bản chụp v3 của `00_Phuong_phap/ICD.md`, không sửa tay), `P3_Bo_cuc_so_bo.md`, `P3_Bo_cuc_dinh_hinh.md`, `P3_DFX_va_3_quy_tac.md`, `P3_Danh_gia_Rt_Re.md`, `P3_BOM_so_bo.md`, `P3_Phuong_an_che_tao.md`, `P3_Du_toan.md`, `P3_Ho_so_ban_giao.md`;
- `CAD/<MA>_Tong_the_R<n>.step`;
- hồ sơ ĐK R0.

Bảng ICD theo `helix-sync.md`, mục 2: `ID | Bên A | Bên B | Loại | Thông số | Tới hạn | Trạng thái | Chủ | Giả định | Hạn kiểm`. Trạng thái: `Chưa định` → `Nháp` → `Thống nhất` → `Chốt`.

**Cổng G3:**

| # | Tiêu chí | Ngưỡng |
|---|---|---|
| G3-a | Truy vết 15%, giao diện 15%, khả thi bố cục 15%, BOM 10%, nội địa hóa 10%, DFX 10%, ngân sách công suất/nhiệt 10%, rủi ro 15% | ≥ 3,0/4,0 |
| G3-b | Phần hệ TRL < 5 không có kế hoạch thử mẫu | CẦN SỬA |
| G3-c | Chi phí vượt > 20% mục tiêu chưa có biện pháp | tối đa ĐẠT CÓ ĐIỀU KIỆN |
| G3-d | Nội địa hóa < `noi_dia_hoa_min` | CẦN SỬA (bỏ qua nếu `n/a`) |
| G3-e | Bố cục định hình đã kiểm chức năng, độ bền, không gian, tài chính | Có bằng chứng |
| G3-f | Phương án so sánh cùng mức hiện thân; điểm yếu xử lý hoặc chuyển có chủ | 100% |
| G3-g | 3 quy tắc + checklist Fig. 7.3 cho mọi cụm chính | 100% |
| G3-h | ICD v3: giao diện tới hạn chưa `Chốt` | 0 |
| G3-i | Mọi hồ sơ "Khởi tạo = P3" có R0; hồ sơ "Chốt = P3" ở bản chốt; A.3 đồng bộ | 100% |
| G3-j | Biên dự trữ công suất/năng lượng | ≥ 20% |
| G3-k | Có mô hình 3D tích hợp; ICD trỏ vào mô hình | Có |
| G3-l | Dự toán dự thảo có trước bước 13 | Có |
| G3-m | ICD v3: tỷ lệ giao diện `Chốt` | ≥ 80% |
| G3-n | Sổ nợ: mục `CAO` còn mở; tổng mục còn mở | 0; < 5 |

## 5. P4 — Chi tiết `[PB-EDSA]` §7.8

**Bước:**
1. Chốt chi tiết.
2. Ghép cụm, bản vẽ tổng/lắp, bảng kê.
3. Tài liệu sản xuất, lắp ráp, vận chuyển, vận hành, kiểm tra chất lượng, bảo trì.
4. **Kiểm 4 bước:** tiêu chuẩn, kích thước/dung sai, dữ liệu sản xuất, khả năng mua.

P3 và P4 chồng lấn với chi tiết có thời gian giao hàng dài.

**Chế tạo** `[FAB]`: chuỗi hold point **HP-0…HP-5**:
- HP-0: chứng chỉ vật liệu;
- HP-1: thẳng hàng trước khi ghép chính;
- HP-2: thử dress-module;
- HP-3: NDT;
- HP-4: dung sai sau ghép;
- HP-5: sơn và kiểm ăn mòn.

Thêm các hold point: thử kín, thử nghiêng, chạy thử. Giờ công ghi theo mã công đoạn, ghi cả giờ chờ.

**Đầu ra** → `04_P4_Chi_tiet/`:
- `00_Phuong_phap/ICD.md` lên **v4**; sổ nợ đóng hết;
- `P4_Danh_muc_ban_ve_che_tao.md`, `P4_BOM_san_xuat.md`, `P4_Ke_hoach_kiem_tra_ITP_FAT.md`, `P4_Trinh_tu_lap_rap.md`, `P4_Phuong_an_che_tao.md`, `P4_Du_toan_chot.md`, `P4_Ho_so_ban_giao_che_tao.md`;
- hồ sơ ĐK bản chốt.

**Cổng GR:**

| # | Tiêu chí | Ngưỡng |
|---|---|---|
| GR-a | Bản vẽ chế tạo 25%, BOM chốt 20%, kế hoạch kiểm tra ITP/FAT 20%, hướng dẫn lắp ráp 15%, sẵn sàng vật tư–xưởng–thiết bị thử và kế hoạch thử thực địa 20% (ánh xạ từ Gate 4 của HELIX) | ≥ 3,5/4,0 |
| GR-b | Đủ 4 bước kiểm §7.8 | 100% bản vẽ, bảng kê |
| GR-c | Có hướng dẫn sản xuất, lắp ráp, vận chuyển, vận hành | Có |
| GR-d | ITP có HP-0…HP-5 + thử kín, nghiêng, chạy thử | Có |
| GR-e | Script A.8: mã danh mục = khung tên = header = tên tệp; số tờ n/N; 1 tên tàu; ô ký không trống | 0 lỗi |
| GR-f | Mỗi D có quy trình I.* hoặc bản tính chứng minh | 100% |
| GR-g | Dự toán chốt trong ngưỡng G3; không giá nhà cung cấp | Đạt |
| GR-h | ICD v4: tỷ lệ giao diện `Chốt` | 100% |
| GR-i | Sổ nợ: mục còn mở | 0 |

## 6. Hợp đồng bàn giao và vòng lặp

- **Preflight.** Đầu mỗi phase, agent phase kiểm gói của phase trước và các điều kiện cổng trước còn mở.
- **Hồ sơ trình cổng khác biên bản cổng.** Biên bản do GATE lập sau khi chấm, không thuộc hồ sơ trình. Phase sau chỉ bắt đầu khi biên bản đã có quyết định CEO.
- **Phát hiện có chủ.** Mỗi phát hiện có đúng 1 chủ (tra danh mục). GATE không sửa.
- **Duyệt lại có giới hạn.** Chỉ kiểm lại các phát hiện và mục bị ảnh hưởng.
- **Lỗi gốc ở phase trước.** Mở `CR-<nn>` trong thư mục P1; P1 cập nhật danh sách yêu cầu (tăng phiên bản); agent phase hiện tại đánh giá ảnh hưởng. Không quay lại toàn bộ phase.
- **Giới hạn vòng.** Tối đa 2 lần CẦN SỬA ở cùng cổng. Lần 3 thì trình CEO một trong ba hướng: chấp nhận có điều kiện, quay lại phase trước, hoặc thu hẹp phạm vi. Điểm dòng `-a` dưới 2,5 thì trình ba hướng này ngay ở lần đó.
- **Sổ sống.** Preflight đọc `ICD.md` và `So_no_tich_hop.md`. Cuối phase, agent phase nâng phiên bản sổ giao diện, cập nhật sổ nợ, ghi nhật ký; Lead chạy `check_icd_debt.py --gate <cổng>` trước khi trình cổng.
- **Truy vết.** Mọi biên bản cổng và CR giữ lại, đánh số R tăng dần.

## 7. Phương án chế tạo và dự toán theo phase (chủ trì CT)

| Phase | Phương án chế tạo | Dự toán |
|---|---|---|
| P1 | Ràng buộc sản xuất, lắp ráp, vận chuyển, nhân lực vào danh sách yêu cầu | Chi phí mục tiêu, mốc tiến độ là yêu cầu D (hoặc ngoại lệ CEO, chốt trước G2) |
| P2 | Sàng lọc DFM từng biến thể | Khoảng chi phí từng biến thể; `Re` cho VDI 2225; đề xuất chi phí mục tiêu |
| P3 | Chia block, trình tự ghép, đồ gá, hold point | Dự thảo R0 trước bước 13; R1 ở bước 14 |
| P4 | Phương án, trình tự lắp ráp, ITP/FAT | Dự toán chốt: BOM × đơn giá định mức + giờ công + thử + dự phòng |

## 8. Giới hạn nguồn

- Tiêu chí cổng lấy từ skill KN-Stack, kèm kiểm tra rút từ sách Pahl–Beitz. Pahl–Beitz không định nghĩa cổng.
- Sổ giao diện có phiên bản, sổ nợ tích hợp, nhật ký thiết kế, mức điểm HELIX và trọng số của GR-a là ánh xạ từ HELIX (`helix-integration-debt`, `helix-design-journal`, `helix-quality-gate`), không phải của Pahl–Beitz. Ngưỡng 80% và «dưới 5 mục» ở G3 lấy từ chỉ tiêu cuối Phase 3 của HELIX.
- Xếp hồ sơ đăng kiểm vào phase là ánh xạ.
- Mọi điều khoản quy chuẩn chưa đối chiếu văn bản gốc thì giữ CXM.
