# HỒ SƠ THEO LOẠI PHƯƠNG TIỆN

`marine-init` dùng bảng này để điền giá trị mặc định cho `Project_profile.md` (mục 2, 5). CEO/Lead ghi đè trong hồ sơ dự án nếu dự án khác mặc định.

## 1. Bảng mặc định

| Khóa | `usv` (không người lái) | `xuong` (có người lái) | `noi_dac_biet` (phao, bè, phà, cầu phao, bệ nổi) | `ban_ngam` (bán ngầm / UUV) |
|---|---|---|---|---|
| `nguoi_tren_tau` | 0 | ≥ 1 (nhập số thật) | 0 hoặc số người vận hành | 0 |
| `tu_hanh` | co | co | khong (đổi `co` nếu có máy đẩy) | co |
| mpb-machinery-electrical | co | co | co (chỉ điện, hút khô nếu không tự hành) | co |
| mpb-autonomy-c2 | **co** | khong | khong (bật nếu điều khiển từ xa) | **co** |
| mpb-mission-system | theo `thiet_bi_nhiem_vu` | theo `thiet_bi_nhiem_vu` | theo `thiet_bi_nhiem_vu` | theo `thiet_bi_nhiem_vu` |
| Nhóm hồ sơ riêng | H.*, I.10–I.14, C.6 | G.6 | C.10 | B.15, B.16, I.18, H.* |

`mpb-mission-system` bật khi `thiet_bi_nhiem_vu` khác "không có". `mpb-naval-architect`, `mpb-hydrodynamics`, `mpb-structure`, `mpb-fabrication-cost`, `mpb-classification` luôn bật.

## 2. Yêu cầu D cần có ngay từ P1 theo loại

Đây là gợi ý để agent P1 không bỏ sót. Không phải giá trị thiết kế.

**Chung cho mọi loại**
- Tốc độ (quyết định Froude và dạng thân `[NAC]`); khổ vận chuyển, cửa xưởng, cẩu xưởng; vật liệu thân; vùng hoạt động/cấp sóng; chi phí mục tiêu và mốc tiến độ.
- Tách **cấp sóng hành trình** và **cấp sóng vận hành thiết bị nhiệm vụ** khi có thiết bị nhiệm vụ.

**`usv`**
- ConOps/ODD (H.1) phải có ở P1. Mức tự chủ theo trạng thái, mất liên lạc (mốc thời gian, hành vi), danh mục lệnh xác nhận.
- Quy chuẩn tàu cỡ nhỏ thường giả định có người trên tàu → mọi yêu cầu về vị trí điều khiển, cứu sinh, hút khô bằng tay phải chuyển sang yêu cầu tương đương. Ghi CXM để Đăng kiểm xác nhận.

**`xuong`**
- Số người, chỗ ngồi, gia tốc đứng cho người ở tốc độ cao, tầm nhìn từ vị trí lái, thoát nạn, cứu sinh theo số người (G.6, G.3).
- Ổn định tai nạn/chống chìm có thể bắt buộc theo số người và vùng (kiểm điều khoản quy chuẩn lõi).

**`noi_dac_biet`**
- Tải boong phân bố/tập trung, trạng thái liên kết mô-đun (C.10), neo/chằng tại vị trí khai thác, ổn định khi tải lệch, mạn khô tối thiểu khi chịu tải.
- Nếu không tự hành: bỏ nhóm máy đẩy, giữ hút khô và điện.

**`ban_ngam`**
- Độ sâu ngập thiết kế, áp lực thiết kế, dự trữ nổi, hệ dằn và thời gian lặn/nổi (B.15, B.16, I.18).
- Đường thông hơi/khí nạp động cơ khi ngập một phần; kín nước thiết bị điện.
- ConOps/ODD như `usv`.

## 3. Hàng gợi ý cho hộp hình thái P2

| Loại | Hàng chức năng quyết định lời giải |
|---|---|
| Chung | Dạng thân · vật liệu · động lực và đẩy · nguồn năng lượng |
| `usv` | Datalink chính/dự phòng · mức tự chủ theo chuỗi nhiệm vụ · vị trí và phương thức thiết bị nhiệm vụ |
| `xuong` | Bố trí buồng lái/khoang người · giảm gia tốc cho người |
| `noi_dac_biet` | Kiểu mô-đun và khớp nối · phương án neo/định vị · phương án vận chuyển, lắp ghép |
| `ban_ngam` | Dạng thân chịu áp · hệ dằn · ống thở/khí nạp · ổn định khi ngập một phần |
| Có thiết bị nâng/thu thả | Máng đuôi / A-frame / cẩu-davit / moonpool / dock / tay máy · bắt và khóa · bù chuyển động `[MISSION]` |
