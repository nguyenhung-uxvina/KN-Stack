# ĐỒNG BỘ VỚI HELIX

Bốn cơ chế xuyên phase lấy từ hệ HELIX của KN-Stack, viết lại cho phương tiện nổi. Tất cả là **(ánh xạ)**: Pahl–Beitz không định nghĩa chúng. File này tự đủ: plugin chạy được khi không có KN-Stack. Khi có KN-Stack, mục 6 nói skill nào dùng được làm công cụ.

Bốn tệp sống của dự án, do `marine-init` sinh, đều nằm ở `<HS>/00_Phuong_phap/`:

| Tệp | Nội dung | Ai ghi |
|---|---|---|
| `ICD.md` | Sổ giao diện, có phiên bản v0…v4 | Agent phase đang chủ trì |
| `So_no_tich_hop.md` | Sổ nợ tích hợp | Agent phase đang chủ trì; Lead thêm phát hiện cổng |
| `Nhat_ky_thiet_ke.md` | Nhật ký quyết định, chỉ ghi thêm | Agent phase đang chủ trì; Lead ghi quyết định CEO |
| `Trang_thai_du_an.md` | Một dòng cho mỗi lần chấm cổng | Lead (`marine-gate`) |

Agent chuyên ngành và agent cổng **không ghi** bốn tệp này. Chuyên ngành nêu đề nghị trong phiếu TL (mục 5); agent phase chép vào khi tích hợp. Lý do: nhiều phiếu chạy song song, một tệp chỉ nên có một người ghi.

## 1. Cổng: đối chiếu với HELIX

| wx-marine-pb | HELIX `helix-quality-gate` |
|---|---|
| G1 (sau P1) | Gate 1 |
| G2 (sau P2) | Gate 2 |
| G3 (sau P3) | Gate 3 |
| GR (phát hành, sau P4) | Gate 4 |

Kết luận cổng vẫn theo quy tắc của `pahl-beitz-marine.md`, mục 1.6: ĐẠT / ĐẠT CÓ ĐIỀU KIỆN / CẦN SỬA. Biên bản ghi thêm **mức điểm HELIX** của dòng `-a`, để so được giữa các dự án của Workshop X:

| Điểm dòng `-a` | Mức điểm HELIX |
|---|---|
| ≥ 3,5 | PASS |
| ≥ 3,0 và < 3,5 | CONDITIONAL PASS |
| ≥ 2,5 và < 3,0 | REVISE |
| < 2,5 | FAIL |

- Mức điểm HELIX **không thay** kết luận cổng. Ví dụ G1 có ngưỡng 3,0: điểm 3,2 và mọi điều kiện bắt buộc đạt thì kết luận là ĐẠT, mức điểm HELIX ghi CONDITIONAL PASS.
- **Điểm `-a` dưới 2,5 (FAIL):** biên bản nêu ngay ba hướng cho CEO (sửa hẹp, quay lại phase trước, thu hẹp phạm vi), không chờ đủ hai lần CẦN SỬA.
- Sau khi CEO quyết, Lead thêm một dòng vào `Trang_thai_du_an.md`.

## 2. Sổ giao diện `ICD.md`

**Một sổ duy nhất** cho cả dự án, có từ lúc khởi tạo. `P3_ICD.md` trong thư mục P3 là bản chụp v3 của sổ này để trình G3; không sửa tay bản chụp.

Cột: `ID | Bên A | Bên B | Loại | Thông số | Tới hạn | Trạng thái | Chủ | Giả định | Hạn kiểm`.

- **ID:** `IF-<A>-<B>-<nn>`, A và B là mã ngắn chuyên ngành (NA, HD, KC, ME, C2, TB, CT, ĐK viết `DK`) hoặc `MT` cho môi trường và vận hành (sóng, nhiệt độ, cấp kín, bến, vận chuyển).
- **Loại:** cơ / điện / dữ liệu / thủy lực / môi trường.
- **Tới hạn:** `c` nếu giao diện quyết định kích thước, an toàn hoặc tiến độ; `k` nếu không.
- **Chủ:** đúng một chuyên ngành chịu trách nhiệm giữ thông số.
- **Giả định, Hạn kiểm:** giả định còn dùng tạm và ngày phải kiểm. Quá hạn mà chưa kiểm thì thành một mục nợ.

**Trạng thái** (tương ứng HELIX):

| Trạng thái | HELIX | Nghĩa |
|---|---|---|
| `Chưa định` | Undefined | Biết có giao diện, chưa có thông số |
| `Nháp` | Draft | Một bên đã đề xuất thông số |
| `Thống nhất` | Agreed | Hai bên đã ghi nhận trong phiếu TL |
| `Chốt` | Frozen | Không đổi nếu không có CR |
| `Không có` | — | Cặp này không có giao diện; ghi lý do ở cột Thông số. Không tính vào tỷ lệ |

Giao diện tới hạn (`c`) chỉ sang `Chốt` khi CEO duyệt (R4); ghi ngày duyệt vào nhật ký. Giao diện `k` do agent phase chốt sau khi hai bên thống nhất. Đổi một giao diện đã `Chốt` phải có `CR-<nn>` và một dòng trong bảng «Lịch sử thay đổi» cuối sổ: `Ngày | ID | Giá trị cũ | Giá trị mới | Lý do | Ai duyệt`.

**Phiên bản và yêu cầu ở cổng:**

| Phiên bản | Lúc | Yêu cầu | Tiêu chí cổng |
|---|---|---|---|
| v0 | `marine-init` | Khung: mỗi cặp chuyên ngành đang bật một dòng `Chưa định`, cộng các dòng `MT` | — |
| v1 | cuối P1 | Mỗi cặp có ít nhất một giao diện đã nêu thông số cần giữ, hoặc ghi `Không có` kèm lý do | G1-j |
| v2 | cuối P2 | Cho khái niệm được chọn: đã đánh dấu giao diện tới hạn; giao diện tới hạn không còn `Chưa định` | G2-k |
| v3 | cuối P3 | Giao diện tới hạn đều `Chốt`; ≥ 80% tổng số `Chốt` | G3-h, G3-m |
| v4 | cuối P4 | 100% `Chốt` | GR-h |

## 3. Sổ nợ tích hợp `So_no_tich_hop.md`

Nợ là mọi chỗ hở, mâu thuẫn hoặc việc chưa xong giữa các chuyên ngành mà phase sau phải gánh.

Cột: `ID | Mô tả | Mức | Chủ | Ngày mở | Hạn | Nguồn | Trạng thái`.

- **ID:** `N-<nn>`, không dùng lại số.
- **Mức:** `CAO` chặn cổng hiện tại; `TB` phải đóng trước cổng kế tiếp; `THẤP` dọn dẹp, không chặn.
- **Nguồn:** mã giao diện `IF-…`, `CXM`, `CHỜ CEO`, mã phát hiện cổng, hoặc số phiếu TL.
- **Trạng thái:** `mở` hoặc `đóng` (kèm ngày và tài liệu đóng).

**Các nguồn phải thành mục nợ:**
1. Giả định ở `ICD.md` quá hạn kiểm.
2. Giao diện tới hạn còn `Chưa định` hoặc `Nháp` khi phase sắp trình cổng.
3. Điều khoản quy chuẩn còn `CXM` mà một hồ sơ đang dựa vào.
4. Giá trị `CHỜ CEO` đang được dùng tạm trong tính toán của chuyên ngành khác.
5. Số liệu của hai chuyên ngành lệch nhau, kể cả lệch với A.3.
6. Phát hiện của cổng được chuyển sang phase sau (điều kiện chuyển phase).

**Yêu cầu ở cổng:**

| Cổng | Yêu cầu | Tiêu chí |
|---|---|---|
| G1 | 0 mục `CAO` còn mở | G1-k |
| G2 | 0 mục `CAO` còn mở | G2-l |
| G3 | 0 mục `CAO` còn mở; tổng mục mở < 5 | G3-n |
| GR | 0 mục còn mở | GR-i |

Mục `CAO` quá hạn thì chặn cổng dù còn lý do gì. Nếu hai lần chấm cổng liền nhau số mục mở tăng, agent phase dừng thêm việc mới và dành lượt kế tiếp để trả nợ.

## 4. Nhật ký thiết kế `Nhat_ky_thiet_ke.md`

Chỉ ghi thêm, mới nhất ở cuối. Một mục cho mỗi lượt làm việc có quyết định, thay đổi giao diện hoặc thay đổi nợ. Mẫu:

```markdown
## YYYY-MM-DD — <phase> — <chuyên ngành hoặc «liên ngành»>
- **Người ghi:** <agent hoặc Lead>
- **Quyết định:** <nội dung> — lý do: <vì sao> — phương án bị loại: <gì, vì sao>
- **Ai quyết:** CEO | agent phase (trong quyền) | CHỜ CEO
- **Giao diện:** <không | IF-… đổi gì>
- **Giả định:** <thêm | đã kiểm | bỏ>
- **Nợ:** <mở N-… | đóng N-…>
- **Bị chặn:** <việc gì, chờ ai>
- **Phần AI làm / người sửa:** <tóm tắt>
```

- Quyết định thuộc quyền CEO (R4) mà CEO chưa trả lời thì ghi `CHỜ CEO`, không ghi như đã quyết.
- Phải ghi **phương án bị loại và lý do**: đây là phần dự án sau cần nhất.
- Phiếu CR và biên bản cổng vẫn là tài liệu riêng; nhật ký chỉ dẫn tới chúng.

## 5. Phiếu TL của chuyên ngành

Ngoài các mục đã có (kết quả, giả thiết, nguồn, số liệu đề nghị cập nhật A.3), mỗi TL thêm hai mục, ghi «không» nếu không có:
- **Giao diện:** dòng `ICD.md` cần thêm hoặc đổi (ID, thông số, trạng thái đề nghị, giả định và hạn kiểm).
- **Nợ:** mục cần mở hoặc đóng (mô tả, mức đề nghị, nguồn).

## 6. Khi có KN-Stack

Các skill sau dùng được làm công cụ. Đầu ra vẫn ghi vào `<HS>/` theo R5 và theo định dạng của file này, không theo đường dẫn mặc định của skill.

| Việc | Skill KN-Stack |
|---|---|
| Rà sổ giao diện, tính chỉ số nợ | `helix-integration-debt` |
| Soạn mục nhật ký | `helix-design-journal` |
| Đối chiếu danh mục kiểm của cổng | `helix-quality-gate` |

Không có các skill này thì làm theo file này và chạy `scripts/check_icd_debt.py`.

## 7. Kiểm bằng script

```bash
python "${CLAUDE_PLUGIN_ROOT}/scripts/check_icd_debt.py" --project <HS>             # chỉ số
python "${CLAUDE_PLUGIN_ROOT}/scripts/check_icd_debt.py" --project <HS> --gate G3   # áp tiêu chí cổng
```

Script đếm từ hai sổ: số giao diện, tỷ lệ `Chốt`, giao diện tới hạn chưa chốt, giả định quá hạn, số nợ mở theo mức. Với `--gate`, mã thoát khác 0 khi một tiêu chí của cổng đó không đạt.
