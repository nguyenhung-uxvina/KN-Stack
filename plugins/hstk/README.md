# hstk

Plugin Claude Code kiểm tra hồ sơ thiết kế kỹ thuật bằng các luật xác định (không dùng mô hình ngôn ngữ để phán đúng sai). Audit là thao tác chỉ đọc: kết quả ghi vào thư mục `_hstk\` của hồ sơ, không chạm tệp nào khác.

Bản thiết kế và kế hoạch triển khai được lưu cùng hồ sơ, không nằm trong kho này.

## Cài

Plugin nằm ở `plugins/hstk`. Trên nhánh này, `setup.sh` của nhánh chính chưa hỗ trợ plugin, nên dùng plugin bằng cách đặt `PYTHONPATH` tới `plugins/hstk/lib` (lệnh ở mục «Ba lệnh»). Ba skill `hstk-init`, `hstk-audit` và `hstk-luat` sẽ có sẵn khi nhánh được gộp vào một nền có `setup.sh` nối `plugins/*/skills`; cho tới lúc đó đọc chúng tại `plugins/hstk/skills`. Giải thích bản khuôn: `skills/hstk-shared/references/khuon-ho-so.md`.

Cần Python 3.12 (đã chạy thử) với `ezdxf`, `pymupdf`, `pydantic`. Công cụ cấy lỗi (`tools/seed_defects.py`) cần thêm `lxml` chỉ cho hai loại lỗi Word (`doc_retired_term`, `cover_symbol`); chín loại còn lại chạy không cần. Bộ kiểm thử cần thêm `python-docx` và `pytest`; các bài kiểm thử cấy lỗi Word cũng cần `lxml` (không có `lxml` thì chúng bị bỏ qua).

## Ba lệnh

Chạy với `PYTHONPATH` trỏ tới `plugins/hstk/lib`:

```powershell
$env:PYTHONPATH = "D:\KN-Stack\plugins\hstk\lib"
python -m hstk init  D:\ho_so_gia                      # ghi bản khai nháp _hstk\ho_so.json, in các trường còn trống
python -m hstk audit D:\ho_so_gia --run-id lan1        # chạy luật, in sáu con số, ghi _hstk\bao_cao\AUDIT_lan1.md
python -m hstk waive D:\ho_so_gia <mã phát hiện> --reason "lý do của CEO"   # ghi quyết định giữ nguyên
```

`audit` từ chối chạy khi bản khuôn còn trống hoặc CEO chưa xác nhận độ mật (`classified_ok`).

## Quy tắc duyệt luật

Chỉ điều khoản có `approval_status == "APPROVED"` và nằm trong gói đang bật mới chạy. Duyệt là cửa của CEO: quyết định được ghi ở `rulepacks/approvals/<gói>.json` (mỗi điều khoản một quyết định, kèm người duyệt và ngày), chỉ quyết định của CEO mới được ghi vào đó. `tools/build_noi_bo_pack.py` đọc tệp này và gộp vào `rulepacks/<gói>.json` (điều khoản không có quyết định vẫn PENDING; quyết định cho điều khoản không có trong gói thì bộ sinh báo lỗi; tệp duyệt của ấn bản khác thì bộ sinh in cảnh báo và đặt mọi điều khoản về PENDING, nên ấn bản mới không thừa hưởng duyệt cũ; mọi quyết định của đúng ấn bản phải mang `clause_sha256`). Không ai sửa tay `approval_status` trong gói và tác tử không tự sửa tệp duyệt. Khi nạp gói, `load_packs` đối chiếu từng điều khoản APPROVED với tệp duyệt (cùng ấn bản, đúng băm điều khoản) và, nếu gói đòi hoặc có tệp nguồn, với nguồn đã VERIFIED cùng trích dẫn; điều khoản nào không khớp thì gói bị từ chối (mã 2). Báo cáo ghi 12 chữ số đầu của băm tệp gói và gói của plugin hay ngoài plugin (`HSTK_PACK_DIR`). Gói `NOI_BO_WX` ấn bản 2026.1 đã được CEO duyệt theo lô ngày 02/12/2026; ấn bản 2026.2 chờ duyệt. Khi không điều khoản nào chạy, báo cáo mở đầu bằng biểu ngữ «CHƯA CÓ LUẬT NÀO CHẠY»: đó không phải là «hồ sơ đạt». Thư mục gói có thể đổi bằng biến `HSTK_PACK_DIR`.

## Lệnh `luat`: duyệt gói luật (cửa C1)

Dùng khi phát triển gói; các lệnh làm việc trên thư mục gói (`HSTK_PACK_DIR` hoặc `rulepacks/`) và không đụng tới hồ sơ. Skill `hstk-luat` dẫn trình tự.

```powershell
python -m hstk luat list [<gói>]                       # điều khoản: mã, loại, trạng thái duyệt, trạng thái nguồn, căn cứ
python -m hstk luat diff <gói>                         # so với ấn bản cũ hơn đã duyệt gần nhất: thêm, đổi, bỏ, không đổi; cột hai: quyết định của CEO cho ấn bản này
python -m hstk luat verify-request <gói> --pdf <PDF gốc> --out <thư mục ngoài kho>
python -m hstk luat verify-import  <gói> <ket_qua.json> --by "Gemini (Antigravity)"
python -m hstk luat approve <gói> (--all | --clause <mã> ...) --by CEO --note "<lời CEO>" [--reject]
```

Trình tự: `list`, `diff`; `verify-request` lập ảnh trang và tệp yêu cầu để Antigravity so từng chữ; `verify-import` nhập kết quả (MATCH thành VERIFIED, DIFF giữ DIFF và không tự sửa `quote`); CEO duyệt; `approve` ghi quyết định vào `approvals/<gói>.json` (kèm băm điều khoản) rồi sinh lại gói. `approve` từ chối khi nguồn chưa VERIFIED hoặc thiếu `--note`. Gói đổi ấn bản: `luat approve` chép tệp duyệt cũ sang `approvals/_lich_su/<gói>-<ấn bản>.json` rồi chỉ ghi quyết định mới; quyết định cũ không được thừa hưởng. Tệp duyệt sai dạng (thiếu `edition`, `decisions` không phải danh sách đối tượng có `clause_id`) bị từ chối bằng một dòng. Mọi lệnh từ chối trả mã 2 và không đổi tệp nào.

## R9: không có dữ liệu sản phẩm trong kho

Kho chỉ chứa mã, luật tham số hoá và dữ liệu giả (DXF/JSON sinh bằng ezdxf, ký hiệu dạng `99.XX-00.nn.nn.nn`). Hồ sơ thật và dữ liệu hồi quy nằm ngoài kho (cùng hồ sơ, trong `_hstk\`). Mọi giá trị riêng của hồ sơ nằm trong bản khuôn, không nằm trong mã.

## Chạy kiểm thử

```bash
python -m pytest plugins/hstk/tests -q
```

Cả bộ chạy vài phút (dựng hồ sơ giả, vẽ PDF).

## Cấy lỗi để thử luật

`tools/seed_defects.py` chép một hồ sơ sang thư mục mới, cấy các lỗi đã biết theo tệp đặc tả, rồi ghi phát hiện kỳ vọng vào `<đích>\_hstk\cay_loi_ky_vong.json`. Bản nguồn không đổi; thư mục đích phải chưa tồn tại.

```bash
python plugins/hstk/tools/seed_defects.py <hồ sơ nguồn> <thư mục đích> spec.json
```

`spec.json` là danh sách mục, ví dụ:

```json
[{"type": "retired_term", "sheet": 2, "term": "GIA CU"},
 {"type": "bad_sheet_ref", "sheet": 3, "value": 9},
 {"type": "combined_pdf_drop_page", "page": 3}]
```

Công cụ chỉ sửa DXF của bộ gộp, nên nếu bản khai nguồn có DWG bộ gộp thì bản cấy bỏ khai báo DWG (ghi trong `notes` của tệp kỳ vọng): phép chuyển ngược DWG không được thử trên bản cấy. Tệp kỳ vọng có dạng `{"notes": [...], "items": [...]}`.

Mười một loại: `wrong_pdf_size`, `retired_term`, `bad_sheet_ref`, `bom_cell`, `combined_extra_entity`, `combined_pdf_drop_page`, `odd_text_height`, `absent_doc_ref`, `reference_unmarked`, `doc_retired_term`, `cover_symbol`. Sau đó duyệt gói luật rồi chạy `audit` trên bản cấy và so với danh sách kỳ vọng.

### Lỗi trong tài liệu Word

Hai loại sửa tệp `.docx` trong bản sao bằng cách ghi lại đúng một thành phần XML của tệp nén; các thành phần khác giữ nguyên thứ tự, tên, kiểu nén và nội dung. Hồ sơ phải khai tài liệu trong `documents` của bản khai.

- `doc_retired_term`: nối ` (<tên cũ>)` vào `w:t` cuối của đoạn thứ `paragraph`. Số đoạn là số của bộ trích (từ 0, kể cả đoạn trống, ô bảng, hộp chữ, đầu trang, chân trang). `term` phải nằm trong `retired_terms` của bản khai. Kỳ vọng: `NOI_BO_WX:DOC_RETIRED_TERM_ABSENT` ở tệp đó.

  ```json
  {"type": "doc_retired_term", "doc_type": "ĐK", "role": "body", "paragraph": 4, "term": "GIA CU"}
  ```

- `cover_symbol`: trên bìa của loại tài liệu `doc_type`, thay lần xuất hiện cuối cùng của `old` bằng `new` (kể cả khi `old` bị cắt qua nhiều `w:r`). `new` phải là đúng một ký hiệu tài liệu (ví dụ `99.XX-00 TM`). Kỳ vọng được tính bằng chính các hàm kiểm của luật, chỉ cho gói có trong `active_packs`: `COVER_SYMBOL_MATCH_BODY`, `DOC_CODE_IN_TREE` và các điều khoản `TEXT_DOC_SYMBOL` của TT05, mỗi vi phạm một mục. Lỗi cấy không tạo phát hiện nào thì bị từ chối.

  ```json
  {"type": "cover_symbol", "doc_type": "ĐK", "old": "99.XX-00 ĐK", "new": "99.XX-00 TM"}
  ```
