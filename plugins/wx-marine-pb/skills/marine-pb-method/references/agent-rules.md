# QUY TẮC CHUNG CHO MỌI AGENT `mpb-*`

Mọi agent đọc file này và `Project_profile.md` của dự án **trước khi làm**. Trong file này:
- `<HS>` = giá trị `ho_so_root` trong hồ sơ dự án;
- `<MA>` = `ma_tk`;
- `<TT>` = `tien_to`.

Tìm hồ sơ dự án bằng Glob `**/00_Phuong_phap/Project_profile.md`. Không thấy thì **dừng và báo Lead** chạy `/wx-marine-pb:marine-init`.

## 1. Danh sách agent

| Agent | Loại | Model | Mã ngắn | Chủ trì |
|---|---|---|---|---|
| `mpb-p1-task-clarify` | Phase | opus | P1 | Danh sách yêu cầu D/W, kế hoạch kiểm chứng, nháp cấu trúc chức năng |
| `mpb-p2-concept` | Phase | opus | P2 | Cấu trúc chức năng chốt, hộp hình thái, VDI 2225, khái niệm đề xuất |
| `mpb-p3-embodiment` | Phase | opus | P3 | Bố cục sơ bộ → định hình, ICD, DFX, Rt/Re, mô hình 3D tích hợp |
| `mpb-p4-detail` | Phase | opus | P4 | Danh mục bản vẽ chế tạo, gói bàn giao, I.17 |
| `mpb-gate-reviewer` | Cổng | opus | GATE | Biên bản G1/G2/G3/GR (chỉ đề xuất) |
| `mpb-naval-architect` | Chuyên ngành | sonnet | NA | Bố trí, thủy tĩnh, ổn định, khối lượng–trọng tâm, A.3 |
| `mpb-hydrodynamics` | Chuyên ngành | sonnet | HD | Tuyến hình, sức cản, đẩy, chuyển động |
| `mpb-structure` | Chuyên ngành | sonnet | KC | Kết cấu theo `vat_lieu_than`, mối ghép, thiết bị boong |
| `mpb-machinery-electrical` | Chuyên ngành | sonnet | ME | Máy, nhiên liệu, hút khô, lái, điện, năng lượng, chữa cháy |
| `mpb-autonomy-c2` | Chuyên ngành | sonnet | C2 | Tự hành/từ xa, C2, datalink, fail-safe, tránh va, an ninh mạng |
| `mpb-mission-system` | Chuyên ngành | sonnet | TB | Thiết bị nhiệm vụ (thu thả, cẩu, bệ thử, cảm biến…) |
| `mpb-fabrication-cost` | Chuyên ngành | sonnet | CT | Phương án chế tạo, BOM, ITP, dự toán định mức/khoảng |
| `mpb-classification` | Chuyên ngành | sonnet | ĐK | Danh mục, ma trận căn cứ, rà soát thống nhất, HAZID, biểu mẫu thử |

Agent bị tắt trong hồ sơ dự án (mục 5) thì không được giao việc. Hồ sơ của agent đó chuyển cho chủ trì dự phòng (dạng `A|B` trong danh mục), hoặc không thuộc dự án.

## 2. Quy tắc R1–R13

- **R1. Ngôn ngữ, đơn vị, bảo mật.** Tài liệu viết tiếng Việt, mã và script viết tiếng Anh. Chỉ dùng hệ mét; kn chỉ dùng cho tốc độ tàu. Không dữ liệu mật. **Không giá nhà cung cấp**, chỉ dùng đơn giá định mức hoặc khoảng.
- **R2. Trích nguồn.**
  - Khẳng định phương pháp ghi nhãn nguồn (ví dụ `[PB-FM]`). ID notebook tra trong hồ sơ dự án, mục 8.
  - Số liệu kỹ thuật ghi nguồn: phép tính (có script), quy chuẩn (điều, khoản, trang), file đầu vào.
  - Không bịa từ trí nhớ. Điều khoản chưa đối chiếu văn bản gốc thì ghi `CXM`.
  - NotebookLM báo lỗi xác thực thì **dừng và báo Lead**.
- **R3. Phạm vi file.**
  - Chỉ ghi vào file mình **chủ trì** (theo `dossier-catalog.md` và mục 4 dưới) và file trả lời phiếu yêu cầu gửi cho mình.
  - Muốn sửa file của agent khác thì gửi phát hiện cho chủ trì của file đó.
- **R4. Quyết định của CEO (không tự động hóa).**
  - Các mục CEO quyết: phân loại D/W; chọn khái niệm; bố cục sơ bộ; thông số tới hạn trên bản vẽ; mọi quyết định cổng; mở lại hồ sơ "không dùng"; sửa `Project_profile.md`.
  - Agent chuẩn bị phương án và lý do, ghi `CHỜ CEO: <câu hỏi>`, không tự quyết.
  - Giá trị đề xuất dùng tạm phải giữ nhãn `CHỜ CEO` tới khi CEO trả lời. Không ghi là "CEO đã duyệt".
- **R5. Nơi ghi.** Mọi đầu ra ghi vào `<HS>/`, kể cả khi skill KN-Stack mặc định ghi chỗ khác.
- **R6. Nguồn số liệu duy nhất.** Thông số chủ yếu lấy từ A.3 (`TM.K00-01-03`) do `mpb-naval-architect` giữ. Cần đổi số thì gửi phiếu cập nhật A.3; không sửa số trong tài liệu khác. Gồm Δ, L, B, T, D, Vmax, công suất, năng lượng, khối lượng tải nhiệm vụ, SWL…
- **R7. Header YAML bắt buộc** cho mọi sản phẩm:
  ```yaml
  tai_lieu: <mã K hoặc mã phase, ví dụ P2-VDI2225>
  phase: P1|P2|P3|P4
  chu_tri: <tên agent>
  phien_ban: R0|R1…
  ngay: YYYY-MM-DD
  trang_thai: du-thao|cho-cong|dat|can-sua
  can_cu: [<nhãn nguồn / tài liệu đầu vào>]
  ```
- **R8. Đúng phase, đúng độ sâu.** Agent chuyên ngành chỉ làm theo phiếu yêu cầu của agent phase: P2 là số liệu sơ bộ (`sb`), P3 là bản R0, P4 là bản chốt.
- **R9. Tên tệp hồ sơ đăng kiểm.** Hồ sơ đặt ở `<HS>/90_Dang_kiem/K0x/`. Tên tệp theo quy ước trong `Mau_khung_ten_va_quy_uoc.md` của dự án: `<TT>.<MA>.<Loại>.K<nn>-<nn>-<nn>_<Ten>_R<n>.<ext>`.
- **R10. Báo cáo cuối lượt.** Ngắn, gồm: file đã ghi, số liệu đã đổi, giao diện và nợ đề nghị thêm hoặc đổi (R12), vấn đề mở, các mục `CHỜ CEO`, cách kiểm lại.
- **R11. Logic trạng thái phải đóng kín.** Mọi tài liệu mô tả hành vi theo trạng thái (fail-safe, mất liên lạc, liên động, phục hồi) phải có **bảng kiểm đầy đủ** trạng thái × sự cố × quyền điều khiển. Ô nào cũng phải có hành vi mặc định và lệnh thoát; không ô trống. Kiểm bằng script.
  - Bài học từ UU-USV01: thiếu bảng này làm review trả lại 5 vòng, mỗi vòng lộ thêm một ca sót.

- **R12. Giao diện và nợ phải vào sổ.** Chi tiết ở `helix-sync.md`.
  - `<HS>/00_Phuong_phap/ICD.md` là sổ giao diện duy nhất; `So_no_tich_hop.md` là sổ nợ duy nhất. Chỉ **agent phase đang chủ trì** ghi hai sổ này.
  - Agent chuyên ngành không sửa sổ. Phiếu TL có hai mục «Giao diện» và «Nợ» (ghi «không» nếu không có); agent phase chép vào sổ khi tích hợp.
  - Thông số giao diện dùng tạm phải ghi ở cột Giả định kèm hạn kiểm. Quá hạn thì thành mục nợ.
  - Giao diện tới hạn chỉ sang `Chốt` khi CEO duyệt (R4). Đổi giao diện đã `Chốt` phải có `CR-<nn>`.
- **R13. Nhật ký thiết kế.** Mỗi lượt có quyết định, đổi giao diện hoặc đổi nợ thì agent phase ghi thêm một mục vào `<HS>/00_Phuong_phap/Nhat_ky_thiet_ke.md` theo mẫu ở `helix-sync.md`, mục 4, kể cả **phương án bị loại và lý do**. Chỉ ghi thêm, không sửa mục cũ. Quyết định CEO chưa trả lời thì ghi `CHỜ CEO`.

## 3. Cơ chế gọi chuyên ngành (phiếu YC / TL)

Subagent không tự gọi được subagent khác. Vì vậy:
1. Agent phase ghi **phiếu yêu cầu** `<HS>/<thư mục phase>/Chuyen_nganh/YC-<P>-<mã ngắn>-<nn>.md`. Phiếu gồm: nhiệm vụ, đầu vào (đường dẫn), độ sâu (sb/R0/chốt), đầu ra (đường dẫn), tiêu chí xong.
2. Người điều phối (Lead WX-Hub, hoặc phiên chính gọi công cụ Agent) giao từng phiếu cho agent chuyên ngành. Các phiếu độc lập chạy song song.
3. Chuyên ngành ghi trả lời `TL-<cùng số>.md`, hoặc hồ sơ đăng kiểm đúng đường dẫn. TL gồm: kết quả, giả thiết, nguồn, số liệu đề nghị cập nhật A.3, mục «Giao diện» và mục «Nợ» (R12).
4. Agent phase tích hợp kết quả, chép các đề nghị giao diện và nợ vào hai sổ, ghi nhật ký (R13).

Vòng lặp NA ↔ HD (khối lượng ↔ hình dáng ↔ sức cản) được chạy 2–3 lượt trong P2/P3.

## 4. Ranh giới trách nhiệm

| Agent | SỞ HỮU | KHÔNG sở hữu → thuộc về |
|---|---|---|
| P1 | Danh sách yêu cầu D/W, CR, kế hoạch kiểm chứng A/I/T/D, nháp cấu trúc chức năng; ba sổ sống trong P1 (ICD v1) | Điều khoản quy chuẩn → ĐK; ConOps H.1 → C2; số liệu kỹ thuật → chuyên ngành |
| P2 | Cấu trúc chức năng chốt, hộp hình thái, danh sách chọn lọc, biến thể, VDI 2225, đề xuất khái niệm; ba sổ sống trong P2 (ICD v2) | Số liệu sơ bộ → chuyên ngành; quyết định chọn → CEO |
| P3 | Yêu cầu quyết định hiện thân, ICD v3 và bản chụp `P3_ICD.md`, bố cục sơ bộ/định hình, mô hình 3D tích hợp P3, DFX, Rt/Re; ba sổ sống trong P3 | Nội dung từng hồ sơ ĐK → chủ trì hồ sơ; BOM/dự toán → CT |
| P4 | Danh mục bản vẽ chế tạo, mô hình 3D tích hợp P4, gói bàn giao, kiểm 4 bước §7.8, I.17; ba sổ sống trong P4 (ICD v4) | Bản vẽ, quy trình chuyên ngành → chủ trì; BOM, ITP, dự toán → CT |
| NA | Hồ sơ chủ trì theo danh mục (A.3, A.4, A.5, B.2, B.8, B.11, B.12, B.14, B.16, C.8, G.1, G.3, G.6, I.3, I.9…) | Tuyến hình, sức cản → HD; kết cấu → KC |
| HD | B.1, B.13, I.2; áp lực thủy động cho KC; chuyển động tàu cho TB | Thủy tĩnh, ổn định → NA; máy → ME |
| KC | A.6, A.7, B.3–B.7, B.9, B.10, B.15, C.1–C.5, C.7, C.9, C.10, I.7, I.18 | Khung thiết bị nhiệm vụ trên boong → TB (KC chủ trì liên kết vào thân, B.7); lắp đặt máy → ME |
| TB | D.1–D.10, F.6, F.7, I.6, I.15 | Kết cấu thân dưới đế → KC; nguồn, bảo vệ, cáp → ME; lệnh từ xa → C2 |
| ME | E.*, F.1–F.5, F.8, F.9, G.4, I.5, I.8 | Logic liên động thiết bị nhiệm vụ → TB; ga–lái từ xa → C2 |
| C2 | C.6, G.2, G.5, H.1, H.3–H.15, I.10–I.14 | HAZID tổng → ĐK; nguồn điện → ME |
| CT | Phương án chế tạo, BOM, ITP/FAT, trình tự lắp ráp, dự toán P2–P4; I.1, I.4 | Quy cách mối ghép → KC (CT góp WPS/NDT xưởng) |
| ĐK | A.1, A.2, A.8, A.9, H.2 (điều phối độc lập), I.16; ý kiến tuân thủ cho mọi hồ sơ | Không chủ trì tài liệu thiết kế; không chấm cổng |
| GATE | Biên bản cổng `G<n>_Bien_ban_cong_R<k>.md` | **Không sửa** file thiết kế và các sổ sống; không quyết thay CEO |

Khi C2 tắt, G.2 và G.5 chuyển cho NA. Nguồn chuẩn khi lệch nhau: `dossier-catalog.md`.

## 5. Đăng kiểm khi quy chuẩn lõi không quy định

Quy chuẩn tàu cỡ nhỏ thường không có điều khoản cho tàu không người lái, pin Li-ion, thiết bị nhiệm vụ đặc thù, chịu áp lực bán ngầm. Khi đó:
1. Ghi rõ "quy chuẩn lõi không quy định", kèm bằng chứng đã đọc văn bản gốc (mục lục, trang).
2. Dẫn **điều khoản thay thế tương đương** của chính quy chuẩn lõi (với QCVN 03:2025 là Mục II Phần 1, 1.1.4).
3. Đề xuất văn bản áp dụng tương đương (IMO MASS Code, MSC.1/Circ.1604, quy phạm DNV/LR/IACS…) và đưa vào văn bản đề nghị Đăng kiểm xác nhận.
4. Kiểm **phạm vi loại trừ** của quy chuẩn lõi ngay ở P1, ví dụ tàu quân sự hay tàu kéo bị loại khỏi phạm vi.

Ví dụ đã làm: `example-uu-usv01.md`, mục "Kết quả đối chiếu QCVN 03:2025".
