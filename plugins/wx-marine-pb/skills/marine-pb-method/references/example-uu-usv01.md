# VÍ DỤ MẪU: UU-USV01 (USV catamaran nhôm mang UUV)

Dự án gốc mà plugin được rút ra. Thư mục: `E:\xCAD\USV_UUV\11_Ho_so_TK\`. Dùng làm mẫu tham khảo cách điền, **không** sao chép số liệu sang dự án khác.

## 1. Hồ sơ dự án tương ứng

| Khóa | Giá trị |
|---|---|
| `ma_tk` | `UU-USV01` |
| `ho_so_root` | `11_Ho_so_TK` |
| `loai` | `usv`; `nguoi_tren_tau = 0`; `tu_hanh = co` |
| `vat_lieu_than` | `nhom_5083` |
| `thiet_bi_nhiem_vu` | Thu thả UUV Ø400 × ~4,97 m, tải thiết kế 560 kg (`ten_nhom_D` = "Thiết bị thu thả UUV") |
| `can_cu_loi` | QCVN 03:2025/BGTVT; cột bổ sung `quan_su`, `mass` |
| `khong_dung` | B.5, B.14, E.10 (CEO 24/12/2026) |
| Chuyên ngành | Bật cả 8 (`mpb-mission-system` đóng vai LARS) |

Yêu cầu chủ yếu: ≥ 20 kn; thu/thả ở cấp biển ≤ 3, sống sót cấp 4; khổ ≤ 15 × 5 m; cửa xưởng 6 × 4,5 m; cẩu 5 t / 8 m; áp lực tì UUV ≤ 50 kPa (tạm).

## 2. Diễn biến và kết quả

- P1 xong với 106 yêu cầu (74 D / 32 W), 92,5% định lượng. G1 ĐẠT CÓ ĐIỀU KIỆN, 3,35/4,00.
- H.1 ConOps/ODD qua 5 vòng review. Lý do: thiếu bảng kiểm trạng thái, mỗi vòng lộ thêm một ca sót. Từ đó có quy tắc R11.
- Đợt điều phối đầu chạm giới hạn 20 task. Từ đó có bài học "mỗi phase một đợt".

## 3. Kết quả đối chiếu QCVN 03:2025 (văn bản gốc, 26/12/2026)

Dùng lại được cho mọi dự án áp QCVN 03:2025.

| Điểm | Điều khoản |
|---|---|
| Phạm vi | M.I 1.1.1: L mạn khô < 24 m, ≤ 12 khách; **loại trừ tàu quân sự**, tàu kéo/đẩy, tàu cá, du thuyền không thương mại |
| Tàu không người lái | Không có điều khoản → M.II P1 1.1.4 (thay thế tương đương; cho áp dụng hướng dẫn IMO, quy phạm IACS) |
| Hồ sơ trình | P1 2.1.2 (thẩm định / tham khảo); kế hoạch thử trình trước: P1 2.1.3-5 |
| Thử đường dài | P1 2.1.5: toàn tải, ≥ 1 h toàn tốc |
| Kết cấu | P2 C2 chỉ cho tàu **một thân**; nhiều thân → ISO 12215 (P2 2.1.1-2), nhóm thiết kế theo vùng (Bảng 2/2.1) |
| Vật liệu, hàn nhôm/thép | P2 1.2.2-2 → Phần 6, 7A QCVN tàu biển vỏ thép |
| Lái | P2 3.1.1-3: điều khiển từ xa phải có lái sự cố |
| Máy / hút khô | P3; hút khô P3 C4 (có thiết bị nâng: tổng ≥ 140 l/min khi < 16 người, Vùng 2–6) |
| Điện | P4 (ISO 10133/13297); ắc quy P4 1.4; không có quy định Li-ion |
| PCCC | P5 |
| Ổn định | P6 C1; tàu nhiều thân 1.2.1-7; thiết bị nâng: bắt buộc Thông báo ổn định (1.1.1-2(4)), 1.2.4 (nghiêng ≤ 7°, mạn khô ≥ 250 mm) |
| Ổn định tai nạn | P6 C2 2.2: tàu nhiều thân chỉ khi ≥ 16 người, hoặc Vùng 0/1 và ≥ 7 người |
| Mạn khô, lan can | P7 (lan can: P7 C3 3.2) |
| Tín hiệu | P8 C3: L < 12 m mới được miễn tín hiệu âm thanh |
| Thiết bị nâng | **P9 C3**: thử quá tải 25% (không dưới 10%), Đăng kiểm chứng kiến, kiểm tra hằng năm |
| Vùng hoạt động | M.I 1.3: Vùng 6…0 theo Hs và khoảng cách nơi trú ẩn; chạy kèm tàu mẹ được vượt Hs (1.3-5) |
| Thử kín | Phụ lục A |
