# hstk

Plugin Claude Code kiểm tra hồ sơ thiết kế kỹ thuật bằng các luật xác định (không dùng mô hình ngôn ngữ để phán đúng sai). Audit là thao tác chỉ đọc: kết quả ghi vào thư mục `_hstk\` của hồ sơ, không chạm tệp nào khác.

Bản thiết kế và kế hoạch triển khai được lưu cùng hồ sơ, không nằm trong kho này.

## Cài

Plugin nằm ở `plugins/hstk`. Trên nhánh này, `setup.sh` của nhánh chính chưa hỗ trợ plugin, nên dùng plugin bằng cách đặt `PYTHONPATH` tới `plugins/hstk/lib` (lệnh ở mục «Ba lệnh»). Hai skill `hstk-init` và `hstk-audit` sẽ có sẵn khi nhánh được gộp vào một nền có `setup.sh` nối `plugins/*/skills`; cho tới lúc đó đọc chúng tại `plugins/hstk/skills`. Giải thích bản khuôn: `skills/hstk-shared/references/khuon-ho-so.md`.

Cần Python 3.12 (đã chạy thử) với `ezdxf`, `pymupdf`, `pydantic`.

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

Chỉ điều khoản có `approval_status == "APPROVED"` và nằm trong gói đang bật mới chạy. Duyệt là cửa của CEO: quyết định được ghi ở `rulepacks/approvals/<gói>.json` (mỗi điều khoản một quyết định, kèm người duyệt và ngày), chỉ quyết định của CEO mới được ghi vào đó. `tools/build_noi_bo_pack.py` đọc tệp này và gộp vào `rulepacks/<gói>.json` (điều khoản không có quyết định vẫn PENDING; quyết định cho điều khoản không có trong gói hoặc ghi cho ấn bản khác thì bộ sinh báo lỗi, nên ấn bản mới không thừa hưởng duyệt cũ). Không ai sửa tay `approval_status` trong gói và tác tử không tự sửa tệp duyệt. Gói `NOI_BO_WX` ấn bản 2026.1 đã được CEO duyệt theo lô ngày 02/12/2026. Khi không điều khoản nào chạy, báo cáo mở đầu bằng biểu ngữ «CHƯA CÓ LUẬT NÀO CHẠY»: đó không phải là «hồ sơ đạt». Thư mục gói có thể đổi bằng biến `HSTK_PACK_DIR`.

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

Chín loại: `wrong_pdf_size`, `retired_term`, `bad_sheet_ref`, `bom_cell`, `combined_extra_entity`, `combined_pdf_drop_page`, `odd_text_height`, `absent_doc_ref`, `reference_unmarked`. Sau đó duyệt gói luật rồi chạy `audit` trên bản cấy và so với danh sách kỳ vọng.
