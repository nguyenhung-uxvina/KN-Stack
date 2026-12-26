# DANH MỤC HỒ SƠ ĐĂNG KIỂM MẪU (dùng chung cho mọi phương tiện nổi)

**Nguồn chuẩn duy nhất** về: phase khởi tạo, phase chốt, agent chủ trì và điều kiện áp dụng của từng hồ sơ. Mã nhóm K00–K08 kế thừa bộ mẫu XLK-01. Script `marine-init` lọc bảng này theo `Project_profile.md` để sinh danh mục riêng của dự án. Script `check_ownership.py` kiểm mỗi hồ sơ có đúng 1 chủ trì.

**Chú giải:**
- **Mã** ghi rút gọn. Mã đầy đủ: `<tien_to>.<ma_tk>.<Mã>` (ví dụ `[DV].UU-USV01.TM.K07-01-01`). Loại: TM thuyết minh · BV bản vẽ · BT bản tính · QC quy cách · BM biểu mẫu · DM danh mục · QT quy trình thử.
- **Khởi tạo / Chốt:** `sb` = số liệu sơ bộ ở P2 (chưa phát hành); P3 = bản R0; Chốt = phase phát hành bản nộp.
- **Chủ trì:** đúng 1 agent. Dạng `A|B` nghĩa là A chủ trì, nếu A bị tắt trong hồ sơ dự án thì B chủ trì.
- **Điều kiện** (lọc theo `Project_profile.md`):
  - `luon` – mọi dự án;
  - `tu_hanh` – `tu_hanh = co`;
  - `c2` – agent `mpb-autonomy-c2` bật (mặc định với `usv`, `ban_ngam`);
  - `tb` – agent `mpb-mission-system` bật (có thiết bị nhiệm vụ);
  - `tb+c2` – cả hai bật;
  - `co_nguoi` – `nguoi_tren_tau > 0`;
  - `ban_ngam` – `loai = ban_ngam`;
  - `noi_dac_biet` – `loai = noi_dac_biet`.
- Hồ sơ CEO bỏ (`khong_dung` trong hồ sơ dự án) vẫn giữ mã, ghi "không dùng", không lập nội dung.
- Tên nhóm D lấy từ `ten_nhom_D` của hồ sơ dự án. Tên trong bảng là ví dụ cho thiết bị nâng/thu thả.

| TT | Mã | Tài liệu (rút gọn) | Khởi tạo | Chốt | Chủ trì | Góp | Điều kiện |
|---|---|---|---|---|---|---|---|
| A.1 | DM.K00-01-01 | Danh mục hồ sơ đăng kiểm | P1 | P4 | mpb-classification | tất cả | luon |
| A.2 | DM.K00-01-02 | Ma trận căn cứ (lõi ↔ cột bổ sung) | P1 | P4 | mpb-classification | — | luon |
| A.3 | TM.K00-01-03 | Bảng thông số chủ yếu & đối chiếu chéo | sb | P4 | mpb-naval-architect | mọi chuyên ngành | luon |
| A.4 | TM.K00-01-04 | Thuyết minh chung | P3 | P4 | mpb-naval-architect | C2, ĐK | luon |
| A.5 | BT.K00-01-05 | Khối lượng tàu không & trọng tâm | sb | P4 | mpb-naval-architect | KC, TB, ME, C2 | luon |
| A.6 | TM.K00-01-06 | Chống ăn mòn & vật liệu | P3 | P4 | mpb-structure | ME, TB | luon |
| A.7 | QC.K00-01-07 | Quy cách & bản đồ mối ghép (hàn/dán), NDT | P3 | P4 | mpb-structure | CT | luon |
| A.8 | BM.K00-01-08 | Rà soát thống nhất hồ sơ (script) | P4 | P4 | mpb-classification | — | luon |
| A.9 | QC.K00-01-09 | Quy ước khung tên, mã, ký duyệt | P1 | P4 | mpb-classification | — | luon |
| B.1 | BV.K01-01-01 | Tuyến hình | sb | P3 | mpb-hydrodynamics | NA, CT | luon |
| B.2 | BV.K01-01-02 | Bố trí chung | sb | P4 | mpb-naval-architect | tất cả | luon |
| B.3 | BV.K01-01-03 | Kết cấu cơ bản | P3 | P4 | mpb-structure | — | luon |
| B.4 | BV.K01-01-04 | Kết cấu mặt cắt ngang | P3 | P4 | mpb-structure | — | luon |
| B.5 | BV.K01-01-05 | Giảm sóng/vây | P3 | P4 | mpb-structure | HD | luon |
| B.6 | BV.K01-01-06 | Rải tôn bao / khai triển vỏ | P3 | P4 | mpb-structure | CT | luon |
| B.7 | BV.K01-01-07 | Gia cường cục bộ (bệ thiết bị) | P3 | P4 | mpb-structure | TB, ME, C2 | luon |
| B.8 | BV.K01-01-08 | Đường nước, thước nước, dấu mạn khô | P4 | P4 | mpb-naval-architect | — | luon |
| B.9 | BV.K01-01-09 | Kết cấu khoang/máng thiết bị nhiệm vụ | P3 | P4 | mpb-structure | TB | tb |
| B.10 | BT.K01-01-10 | Bảng tính kết cấu | P3 | P4 | mpb-structure | HD | luon |
| B.11 | BT.K01-01-11 | Ổn định, mạn khô, chúi (kể cả trạng thái vận hành thiết bị nhiệm vụ) | sb | P4 | mpb-naval-architect | TB | luon |
| B.12 | BT.K01-01-12 | Yếu tố thủy lực, pantocaren | P3 | P3 | mpb-naval-architect | HD | luon |
| B.13 | BT.K01-01-13 | Sức cản, công suất, thiết bị đẩy | sb | P3 | mpb-hydrodynamics | ME | tu_hanh |
| B.14 | BT.K01-01-14 | Chống chìm / ổn định tai nạn | P3 | P4 | mpb-naval-architect | ĐK | luon |
| B.15 | BV.K01-01-15 | Kín nước & chịu áp lực thân (bán ngầm) | P3 | P4 | mpb-structure | NA | ban_ngam |
| B.16 | TM.K01-01-16 | Hệ dằn & cân bằng nổi / độ ngập (bán ngầm) | sb | P4 | mpb-naval-architect | ME | ban_ngam |
| C.1 | BV.K02-01-01 | Cọc bích chằng buộc | P4 | P4 | mpb-structure | — | luon |
| C.2 | BV.K02-01-02 | Cọc bích chằng kéo | P4 | P4 | mpb-structure | — | luon |
| C.3 | BV.K02-01-03 | Móc cẩu/tai móc cẩu | P4 | P4 | mpb-structure | — | luon |
| C.4 | BV.K02-01-04 | Lan can | P4 | P4 | mpb-structure | — | luon |
| C.5 | BV.K02-01-05 | Cột đèn/tín hiệu & ăng-ten | P3 | P4 | mpb-structure | C2 | luon |
| C.6 | BV.K02-01-06 | Trạm điều khiển tại chỗ | P3 | P4 | mpb-autonomy-c2 | ME | c2 |
| C.7 | BV.K02-01-07 | Nắp hầm | P4 | P4 | mpb-structure | — | luon |
| C.8 | BV.K02-01-08 | Neo, dây neo, buộc, lai dắt | P3 | P4 | mpb-naval-architect | KC | luon |
| C.9 | BT.K02-02-01 | Bền cọc bích, móc cẩu, lan can; SWL | P4 | P4 | mpb-structure | — | luon |
| C.10 | BV.K02-01-10 | Liên kết mô-đun / khớp nối phao | P3 | P4 | mpb-structure | NA | noi_dac_biet |
| D.1 | BV.K03-01-01 | Thiết bị nhiệm vụ – tổng lắp & bảng kê | P3 | P4 | mpb-mission-system | — | tb |
| D.2 | TM.K03-01-02 | Thuyết minh thiết bị nhiệm vụ | sb | P4 | mpb-mission-system | — | tb |
| D.3 | BT.K03-01-03 | Bền khung, chốt, trục, puli, liên kết boong | P3 | P4 | mpb-mission-system | KC | tb |
| D.4 | BT.K03-01-04 | Động học, lực cơ cấu (xy lanh/tời/cáp) | sb | P3 | mpb-mission-system | — | tb |
| D.5 | BV.K03-02-01 | Khung cơ sở | P3 | P4 | mpb-mission-system | — | tb |
| D.6 | BV.K03-03-01 | Cụm phụ | P3 | P4 | mpb-mission-system | — | tb |
| D.7 | BV.K03-04-01 | Cụm chính | P3 | P4 | mpb-mission-system | — | tb |
| D.8 | BV.K03-05-01 | Nguồn & sơ đồ thủy lực/khí nén | P3 | P4 | mpb-mission-system | ME | tb |
| D.9 | BV.K03-06-01 | Cụm tời, cáp, puli | P3 | P4 | mpb-mission-system | — | tb |
| D.10 | BV.K03-07-01 | Khóa giữ & cơ cấu nhả | P3 | P4 | mpb-mission-system | — | tb |
| E.1 | TM.K04-01-01 | Thuyết minh phần máy | P3 | P4 | mpb-machinery-electrical | — | tu_hanh |
| E.2 | BV.K04-01-02 | Bố trí buồng máy | P3 | P4 | mpb-machinery-electrical | — | tu_hanh |
| E.3 | BV.K04-01-03 | Lắp đặt máy & gia cường | P3 | P4 | mpb-machinery-electrical | KC | tu_hanh |
| E.4 | BV.K04-02-01 | Hệ thống nhiên liệu | P3 | P4 | mpb-machinery-electrical | — | tu_hanh |
| E.5 | BV.K04-02-02 | Két nhiên liệu | P3 | P4 | mpb-machinery-electrical | KC | tu_hanh |
| E.6 | BV.K04-03-01 | Hệ thống hút khô | P3 | P4 | mpb-machinery-electrical | — | luon |
| E.7 | BT.K04-03-02 | Bản tính hút khô | P3 | P4 | mpb-machinery-electrical | — | luon |
| E.8 | BV.K04-04-01 | Hệ lái (kể cả lái sự cố) | P3 | P4 | mpb-machinery-electrical | C2 | tu_hanh |
| E.9 | BT.K04-04-02 | Bản tính hệ lái | P3 | P4 | mpb-machinery-electrical | — | tu_hanh |
| E.10 | BV.K04-05-01 | Thông gió & xả buồng máy | P3 | P4 | mpb-machinery-electrical | — | tu_hanh |
| F.1 | BV.K05-01-01 | Sơ đồ nguyên lý điện tổng | P3 | P4 | mpb-machinery-electrical | — | luon |
| F.2 | BT.K05-01-02 | Phụ tải & cân bằng năng lượng | sb | P4 | mpb-machinery-electrical | TB, C2 | luon |
| F.3 | BT.K05-01-03 | Tiết diện cáp, dòng, bảo vệ | P4 | P4 | mpb-machinery-electrical | — | luon |
| F.4 | BV.K05-01-04 | Sơ đồ đi cáp & bố trí thiết bị điện | P4 | P4 | mpb-machinery-electrical | — | luon |
| F.5 | BV.K05-02-01 | Cụm ắc quy/nguồn lưu trữ | P3 | P4 | mpb-machinery-electrical | — | luon |
| F.6 | BV.K05-03-01 | Điện thiết bị nhiệm vụ (liên động) | P3 | P4 | mpb-mission-system | ME | tb |
| F.7 | BV.K05-03-02 | Điều khiển khóa & cơ cấu nhả | P3 | P4 | mpb-mission-system | ME, C2 | tb |
| F.8 | BV.K05-04-01 | Nối đất & bảo vệ ăn mòn | P3 | P4 | mpb-machinery-electrical | KC | luon |
| F.9 | TM.K05-05-01 | Đối chiếu datasheet thiết bị chính | P3 | P4 | mpb-machinery-electrical | TB | luon |
| G.1 | TM.K06-01-01 | Thuyết minh đèn & trang bị an toàn | P3 | P4 | mpb-naval-architect | C2, ME | luon |
| G.2 | BV.K06-01-02 | Bố trí đèn hàng hải & góc chiếu | P3 | P4 | mpb-autonomy-c2\|mpb-naval-architect | — | luon |
| G.3 | BV.K06-01-03 | Bố trí cứu sinh & cứu hỏa | P3 | P4 | mpb-naval-architect | ME | luon |
| G.4 | BV.K06-01-04 | Kế hoạch phòng/chữa cháy | P3 | P4 | mpb-machinery-electrical | — | luon |
| G.5 | BV.K06-01-05 | Tín hiệu âm thanh, radar, nhận dạng | P4 | P4 | mpb-autonomy-c2\|mpb-naval-architect | — | luon |
| G.6 | BV.K06-01-06 | Buồng lái, chỗ ngồi, công thái học, thoát nạn | P3 | P4 | mpb-naval-architect | ME | co_nguoi |
| H.1 | TM.K07-01-01 | ConOps, mức tự chủ, ODD | P1 | P4 | mpb-autonomy-c2 | TB | c2 |
| H.2 | BT.K07-01-02 | HAZID/FMEA, an toàn chức năng | sb | P4 | mpb-classification | tất cả | luon |
| H.3 | BV.K07-02-01 | Kiến trúc hệ điều khiển | sb | P3 | mpb-autonomy-c2 | — | c2 |
| H.4 | TM.K07-02-02 | Thuyết minh điều khiển từ xa/tự hành | P3 | P4 | mpb-autonomy-c2 | — | c2 |
| H.5 | BV.K07-02-03 | Ga–số–lái & mạch dừng khẩn | P3 | P4 | mpb-autonomy-c2 | ME | c2 |
| H.6 | TM.K07-03-01 | Datalink & truyền thông | sb | P4 | mpb-autonomy-c2 | — | c2 |
| H.7 | TM.K07-03-02 | Mất liên lạc/fail-safe | sb | P4 | mpb-autonomy-c2 | TB | c2 |
| H.8 | TM.K07-04-01 | Phát hiện & tránh va | P3 | P4 | mpb-autonomy-c2 | — | c2 |
| H.9 | BV.K07-04-02 | Bố trí cảm biến & ăng-ten | P3 | P4 | mpb-autonomy-c2 | KC | c2 |
| H.10 | BV.K07-05-01 | Bố trí đèn–tín hiệu không người lái | P3 | P4 | mpb-autonomy-c2 | — | c2 |
| H.11 | TM.K07-05-02 | Thuyết minh đèn–tín hiệu không người lái | P3 | P4 | mpb-autonomy-c2 | — | c2 |
| H.12 | TM.K07-06-01 | An ninh mạng | P3 | P4 | mpb-autonomy-c2 | — | c2 |
| H.13 | BT.K07-07-01 | Dự phòng nguồn hệ điều khiển/liên lạc | P3 | P4 | mpb-autonomy-c2 | ME | c2 |
| H.14 | TM.K07-08-01 | Trung tâm điều khiển (RCC) | sb | P4 | mpb-autonomy-c2 | — | c2 |
| H.15 | TM.K07-09-01 | Ghi dữ liệu & giám sát tình trạng | P3 | P4 | mpb-autonomy-c2 | — | c2 |
| I.1 | QT.K08-01-01 | Thử tại bến (tổng quát) | P4 | P4 | mpb-fabrication-cost | — | luon |
| I.2 | QT.K08-01-02 | Thử đường dài | P4 | P4 | mpb-hydrodynamics | — | tu_hanh |
| I.3 | QT.K08-01-03 | Thử nghiêng lệch | P4 | P4 | mpb-naval-architect | — | luon |
| I.4 | QT.K08-01-04 | Thử kín nước, két, đường ống | P4 | P4 | mpb-fabrication-cost | ME | luon |
| I.5 | QT.K08-01-05 | Thử phần máy & hệ lái | P4 | P4 | mpb-machinery-electrical | — | tu_hanh |
| I.6 | QT.K08-01-06 | Thử thiết bị nhiệm vụ (thử tải, chức năng) | P4 | P4 | mpb-mission-system | — | tb |
| I.7 | QT.K08-01-07 | Thử tải móc cẩu, cọc bích, tai nâng | P4 | P4 | mpb-structure | — | luon |
| I.8 | QT.K08-01-08 | Thử hệ điện | P4 | P4 | mpb-machinery-electrical | — | luon |
| I.9 | QT.K08-01-09 | Thử đèn & trang bị an toàn | P4 | P4 | mpb-naval-architect | C2 | luon |
| I.10 | QT.K08-02-01 | Thử điều khiển từ xa | P4 | P4 | mpb-autonomy-c2 | — | c2 |
| I.11 | QT.K08-02-02 | Thử mất liên lạc/fail-safe | P4 | P4 | mpb-autonomy-c2 | — | c2 |
| I.12 | QT.K08-02-03 | Thử tránh va & tự hành | P4 | P4 | mpb-autonomy-c2 | — | c2 |
| I.13 | QT.K08-02-04 | Thử an ninh mạng | P4 | P4 | mpb-autonomy-c2 | — | c2 |
| I.14 | QT.K08-02-05 | Thử đèn–tín hiệu không người lái | P4 | P4 | mpb-autonomy-c2 | — | c2 |
| I.15 | QT.K08-02-06 | Thử tích hợp thiết bị nhiệm vụ từ xa/tự hành | P4 | P4 | mpb-mission-system | C2 | tb+c2 |
| I.16 | BM.K08-03-01 | Biểu mẫu biên bản thử & nghiệm thu | P4 | P4 | mpb-classification | — | luon |
| I.17 | TM.K08-03-02 | Hướng dẫn vận hành, bảo dưỡng, khẩn cấp | P4 | P4 | mpb-p4-detail | tất cả | luon |
| I.18 | QT.K08-01-10 | Thử kín áp lực & lặn/nổi (bán ngầm) | P4 | P4 | mpb-structure | NA, ME | ban_ngam |

**Quy tắc khi dùng cho dự án:**
1. Dòng không thỏa điều kiện thì **không đưa** vào danh mục dự án (không phải "không dùng").
2. Dòng thỏa điều kiện nhưng CEO bỏ thì giữ mã, ghi "không dùng".
3. Nhóm H (K07) và nhóm I.10–I.15 thường **không có** điều khoản trong quy chuẩn tàu cỡ nhỏ có người lái. Căn cứ đi theo cơ chế thay thế tương đương của quy chuẩn lõi (xem `agent-rules.md`, mục Đăng kiểm).
4. Muốn thêm hồ sơ riêng của dự án: thêm dòng với mã chưa dùng trong nhóm, ghi chủ trì, rồi chạy lại `check_ownership.py`.
