---
name: hstk-audit
description: "Rà soát hồ sơ thiết kế bằng luật xác định của hstk và trình CEO kết quả — sáu con số, bảng phát hiện theo mức, quyết định «giữ nguyên» (waive), mục kiểm còn cần người. Triggers on: \"hstk audit\", \"rà soát hồ sơ\", \"audit hồ sơ\", \"kiểm tra hồ sơ bằng luật\", \"giữ nguyên phát hiện\", \"waive\", \"báo cáo AUDIT\"."
---

# hstk-audit — Rà soát hồ sơ bằng luật xác định

Chạy các luật đã được CEO duyệt trên hồ sơ, đọc báo cáo, trình CEO. Rà soát là thao tác chỉ đọc: kết quả chỉ ghi vào `<hồ sơ>\_hstk\`.

Điều kiện: hồ sơ đã qua `hstk-init` (bản khuôn đủ, `classified_ok` do CEO xác nhận). Giải thích bản khuôn: `hstk-shared/references/khuon-ho-so.md`.

## Đặt đường dẫn (PowerShell)

`<KN-Stack>` là biến môi trường `KNSTACK_DIR` nếu đã đặt; nếu chưa, là thư mục gốc kho chứa skill này (thư mục có `plugins/hstk`).

```powershell
$kn = if ($env:KNSTACK_DIR) { $env:KNSTACK_DIR } else { "<thư mục gốc kho chứa skill>" }
$env:PYTHONPATH = (Join-Path $kn "plugins/hstk/lib") + $(if ($env:PYTHONPATH) { ";$env:PYTHONPATH" })
```

## Các bước

1. Chạy:
   ```powershell
   python -m hstk audit "<thư mục hồ sơ>"
   ```
   Thêm `--run-id <tên>` nếu CEO muốn đặt tên lần chạy. Nếu lệnh báo bản khai khuôn chưa đạt, dừng và chuyển sang `hstk-init`. Nếu lệnh báo thư mục hồ sơ khác giá trị `root` trong `ho_so.json`, dừng và hỏi CEO (có thể đề xuất `python -m hstk init --force "<thư mục hồ sơ>"`); không tự sửa tay `root`.
2. **Nếu đầu ra mở đầu bằng biểu ngữ «CHƯA CÓ LUẬT NÀO CHẠY»:** dừng. Báo CEO các luật chưa được duyệt nên không điều khoản nào chạy. Duyệt luật là cửa của CEO: quyết định nằm ở `rulepacks/approvals/<gói>.json`, bộ sinh gói gộp vào gói; chỉ quyết định của CEO được ghi ở đó. Skill này không bao giờ sửa `approval_status` hay tệp duyệt.
3. Ngược lại, đọc báo cáo `_hstk/bao_cao/AUDIT_<run-id>.md` (đường dẫn in ở dòng «Báo cáo:») và trình CEO:
   - dòng tổng như lệnh in ra, nguyên văn: dòng này mang sáu con số (phát hiện của luật máy, mục kiểm có người còn mở, điều khoản chưa có luật hoặc luật lỗi, thiếu dữ kiện, luật máy chưa duyệt, mục kiểm có người chưa duyệt);
   - nếu lệnh in thêm ghi chú «n luật máy chưa được duyệt nên chưa chạy», chuyển ghi chú đó cho CEO nguyên văn;
   - nếu không điều khoản nào chạy thì nói rõ; 0 phát hiện không có nghĩa là đạt;
   - các phát hiện theo mức nghiêm trọng, mỗi phát hiện kèm vị trí (bảng trong báo cáo ghi tờ và tài liệu; handle của thực thể nằm trong tệp JSONL `_hstk/phat_hien/<run-id>.jsonl`, trường `locators`) và mã phát hiện;
   - phần đã «giữ nguyên» và lý do của CEO;
   - rõ ràng: mục kiểm cần người (`HUMAN_*`) chưa có ai kiểm, và các điều khoản chưa có luật máy chạy.
4. Với từng phát hiện CEO quyết «giữ nguyên», ghi quyết định bằng lời của CEO, nguyên văn:
   ```powershell
   python -m hstk waive "<thư mục hồ sơ>" <mã phát hiện> --reason '<lý do CEO nói, nguyên văn>'
   ```
   Lý do đặt trong chuỗi PowerShell nháy đơn; nếu lý do có dấu nháy đơn thì gấp đôi nó (`'` thành `''`).
   Không tự đề xuất lý do, không giữ nguyên hộ CEO. Sau khi ghi, chạy lại `audit` để báo cáo phản ánh quyết định.

## Ghi kết quả mục kiểm có người

Mục kiểm có người chỉ được ghi bằng `python -m hstk check <hồ sơ> <clause_id> --result dat|khong-dat --by "<tên>" --note "<ghi chú>"`, và chỉ sau khi CEO (hoặc người CEO chỉ định) nói rõ kết quả. Không bao giờ tự ghi «đạt» theo nhận định của mình. `--by` là người đã kiểm; `--note` ghi lời của họ hoặc tài liệu làm chứng cho lần kiểm. Lệnh từ chối (mã 2) khi bản khai chưa đạt hoặc mã không phải điều khoản kiểm có người đang bật. Sau khi ghi, chạy lại `audit` để báo cáo phản ánh.

## Ranh giới

- Không sửa hồ sơ (bản vẽ, PDF, JSON). Phát hiện chỉ được báo; sửa là việc của người.
- Không tự kết luận «hồ sơ đạt». Chỉ báo luật đã tìm thấy gì, cái gì đã giữ nguyên, mục nào của người và điều khoản nào chưa có luật vẫn còn mở.
- Không sửa luật, không sửa `approval_status`, không sửa `classified_ok`.
