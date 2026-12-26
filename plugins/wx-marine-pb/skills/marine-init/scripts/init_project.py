#!/usr/bin/env python3
"""Initialise a wx-marine-pb design dossier for a new floating-vehicle project.

Creates the <HS> folder tree, renders Project_profile.md from the template with
defaults per vessel type, copies the method references into 00_Phuong_phap/,
and writes a project-specific dossier catalogue filtered by the profile.

Standard library only. Example:
    python init_project.py --root E:/xCAD/NEW --ma AB-USV02 --loai usv \
        --thiet-bi "thu tha UUV 300 kg" --vat-lieu nhom_5083
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import shutil
import sys
from pathlib import Path

PLUGIN_SKILLS = Path(__file__).resolve().parents[2]
REF_DIR = PLUGIN_SKILLS / "marine-pb-method" / "references"
TEMPLATE = PLUGIN_SKILLS / "marine-init" / "assets" / "Project_profile.template.md"

LOAI = ("usv", "xuong", "noi_dac_biet", "ban_ngam")
NO_EQUIPMENT = {"", "khong", "không", "khong co", "không có", "none", "-"}
PHASE_DIRS = {
    "01_P1_Lam_ro_nhiem_vu": ["Chuyen_nganh"],
    "02_P2_Khai_niem": ["Chuyen_nganh", "Van_ban"],
    "03_P3_Hien_than": ["Chuyen_nganh", "CAD"],
    "04_P4_Chi_tiet": ["Chuyen_nganh", "CAD"],
}
COPY_REFS = ("agent-rules.md", "pahl-beitz-marine.md", "vessel-profiles.md", "helix-sync.md")
# Disciplines that own physical or data interfaces, in registry order.
ICD_SIDES = ("NA", "HD", "KC", "ME", "C2", "TB")
NB_KEYS = ("PB_FM", "PB_T1", "KL9", "PB_21", "PB_EDSA", "VDI2221", "TKHT", "NAC", "FAB", "MISSION")
ROW_RE = re.compile(r"^[A-I]\.\d+$")


def defaults(args: argparse.Namespace) -> dict:
    """Resolve profile values from vessel type plus explicit overrides."""
    loai = args.loai
    nguoi = args.nguoi if args.nguoi is not None else (1 if loai == "xuong" else 0)
    tu_hanh = args.tu_hanh or ("khong" if loai == "noi_dac_biet" else "co")
    c2 = args.c2 or ("co" if loai in ("usv", "ban_ngam") else "khong")
    tb = "khong" if args.thiet_bi.strip().lower() in NO_EQUIPMENT else "co"
    return {
        "loai": loai, "nguoi": nguoi, "tu_hanh": tu_hanh,
        "me": "co", "c2": c2, "tb": tb,
    }


def render_profile(args: argparse.Namespace, d: dict, notebooks: dict) -> str:
    text = TEMPLATE.read_text(encoding="utf-8")
    values = {
        "NGAY": dt.date.today().isoformat(),
        "MA_TK": args.ma,
        "TEN_TAM": args.ten or args.ma,
        "HO_SO_ROOT": args.hs,
        "THIET_KE": args.thiet_ke,
        "LOAI": d["loai"],
        "NGUOI": str(d["nguoi"]),
        "TU_HANH": d["tu_hanh"],
        "VAT_LIEU": args.vat_lieu,
        "NHIEM_VU": args.nhiem_vu,
        "THIET_BI": args.thiet_bi or "không có",
        "TEN_NHOM_D": args.ten_nhom_d or ("Thiết bị nhiệm vụ" if d["tb"] == "co" else "không dùng"),
        "CAN_CU": args.can_cu,
        "COT_BO_SUNG": args.cot_bo_sung,
        "MAU": args.mau,
        "BAT_ME": d["me"],
        "BAT_C2": d["c2"],
        "BAT_TB": d["tb"],
        "DIEU_PHOI": args.dieu_phoi,
    }
    for key in NB_KEYS:
        values[f"NB_{key}"] = notebooks.get(key, "")
    for key, val in values.items():
        text = text.replace("{{" + key + "}}", str(val))
    left = re.findall(r"\{\{[A-Z_0-9]+\}\}", text)
    if left:
        raise SystemExit(f"Unfilled placeholders in template: {sorted(set(left))}")
    return text


def split_row(line: str) -> list[str]:
    """Split a markdown table row on unescaped pipes."""
    cells = re.split(r"(?<!\\)\|", line.strip())
    return [c.strip() for c in cells[1:-1]]


def condition_ok(cond: str, d: dict) -> bool:
    flags = {
        "luon": True,
        "tu_hanh": d["tu_hanh"] == "co",
        "c2": d["c2"] == "co",
        "tb": d["tb"] == "co",
        "co_nguoi": int(d["nguoi"]) > 0,
        "ban_ngam": d["loai"] == "ban_ngam",
        "noi_dac_biet": d["loai"] == "noi_dac_biet",
    }
    parts = [p.strip() for p in cond.split("+")]
    unknown = [p for p in parts if p not in flags]
    if unknown:
        raise SystemExit(f"Unknown catalogue condition: {cond}")
    return all(flags[p] for p in parts)


def resolve_owner(owner: str, d: dict) -> str:
    enabled = {
        "mpb-machinery-electrical": d["me"] == "co",
        "mpb-autonomy-c2": d["c2"] == "co",
        "mpb-mission-system": d["tb"] == "co",
    }
    for cand in owner.split("\\|"):
        cand = cand.strip()
        if enabled.get(cand, True):
            return cand
    return owner.split("\\|")[-1].strip()


def build_catalogue(args: argparse.Namespace, d: dict) -> tuple[str, int, int]:
    src = (REF_DIR / "dossier-catalog.md").read_text(encoding="utf-8").splitlines()
    rows, kept, dropped = [], 0, 0
    header = "| TT | Mã đầy đủ | Tài liệu | Khởi tạo | Chốt | Chủ trì | Góp | Trạng thái |"
    for line in src:
        if not line.startswith("|"):
            continue
        cells = split_row(line)
        if len(cells) != 8 or not ROW_RE.match(cells[0]):
            continue
        tt, ma, ten, kt, chot, owner, gop, cond = cells
        if not condition_ok(cond, d):
            dropped += 1
            continue
        kept += 1
        full = f"`[DV]`.{args.ma}.{ma}"
        if tt.startswith("D."):
            ten = f"{ten} ({args.ten_nhom_d or 'thiết bị nhiệm vụ'})"
        rows.append(f"| {tt} | {full} | {ten} | {kt} | {chot} | {resolve_owner(owner, d)} | {gop} | đang lập |")
    today = dt.date.today().isoformat()
    body = [
        "---",
        "tai_lieu: A.1",
        "phase: P1",
        "chu_tri: mpb-classification",
        "phien_ban: R0",
        f"ngay: {today}",
        "trang_thai: du-thao",
        "can_cu: [dossier-catalog.md (wx-marine-pb), Project_profile.md]",
        "---",
        "",
        f"# DANH MỤC HỒ SƠ ĐĂNG KIỂM — {args.ma}",
        "",
        f"Sinh bởi `marine-init` từ danh mục mẫu, lọc theo `loai={d['loai']}`, C2={d['c2']}, TB={d['tb']}, "
        f"người={d['nguoi']}, tự hành={d['tu_hanh']}. Đã giữ {kept} hồ sơ, bỏ {dropped} hồ sơ không thuộc loại phương tiện này.",
        "Mã `khong_dung` do CEO quyết: đổi cột Trạng thái thành `không dùng`, giữ mã.",
        "",
        header,
        "|---|---|---|---|---|---|---|---|",
        *rows,
        "",
    ]
    return "\n".join(body), kept, dropped


def matrix_skeleton(args: argparse.Namespace) -> str:
    extra = [c.strip() for c in args.cot_bo_sung.split(",") if c.strip()]
    cols = ["ID", "Chủ đề", f"{args.can_cu} (Mục/Phần/Chương/khoản, trang)", *extra, "Hồ sơ", "Trạng thái"]
    return "\n".join([
        "---", "tai_lieu: A.2", "phase: P1", "chu_tri: mpb-classification", "phien_ban: R0",
        f"ngay: {dt.date.today().isoformat()}", "trang_thai: du-thao", "can_cu: [Project_profile.md]", "---", "",
        f"# MA TRẬN CĂN CỨ — {args.ma}", "",
        "Mỗi ô quy chuẩn ghi điều khoản và trang đối chiếu từ văn bản gốc; chưa đối chiếu thì ghi `CXM`.",
        "Kiểm phạm vi loại trừ của quy chuẩn lõi ngay ở P1 (agent-rules mục 5).", "",
        "| " + " | ".join(cols) + " |",
        "|" + "---|" * len(cols),
        "| 1 | Phạm vi áp dụng / loại trừ | CXM |" + " |" * len(extra) + " A.2 | mở |",
        "",
    ])


def naming_skeleton(args: argparse.Namespace) -> str:
    return "\n".join([
        "---", "tai_lieu: A.9", "phase: P1", "chu_tri: mpb-classification", "phien_ban: R0",
        f"ngay: {dt.date.today().isoformat()}", "trang_thai: du-thao", "can_cu: [agent-rules.md R9]", "---", "",
        f"# QUY ƯỚC MÃ, TÊN TỆP, KHUNG TÊN — {args.ma}", "",
        f"Tên tệp: `<tien_to>.{args.ma}.<Loại>.K<nn>-<nn>-<nn>_<Ten>_R<n>.<ext>`.",
        "Loại: TM thuyết minh · BV bản vẽ · BT bản tính · QC quy cách · BM biểu mẫu · DM danh mục · QT quy trình thử.",
        "Khung tên: CHỜ CEO (theo bộ mẫu ở `mau_ho_so`).", "",
    ])


def living_header(code: str) -> str:
    return (
        f"---\ntai_lieu: {code}\nphase: P1\nchu_tri: mpb-p1-task-clarify\nphien_ban: R0\n"
        f"ngay: {dt.date.today().isoformat()}\ntrang_thai: du-thao\ncan_cu: [helix-sync.md]\n---\n\n"
    )


def icd_skeleton(args: argparse.Namespace, d: dict) -> str:
    """ICD v0: one undefined row per pair of enabled disciplines, plus environment rows."""
    sides = [s for s in ICD_SIDES if s not in ("C2", "TB") or d[s.lower()] == "co"]
    rows = [
        f"| IF-{a}-{b}-01 | {a} | {b} | — | — | k | Chưa định | — | — | — |"
        for i, a in enumerate(sides) for b in sides[i + 1:]
    ]
    rows += [
        "| IF-MT-NA-01 | MT | NA | môi trường | — | c | Chưa định | NA | — | — |",
        "| IF-MT-CT-01 | MT | CT | môi trường | — | k | Chưa định | CT | — | — |",
    ]
    return (
        living_header("ICD")
        + f"# SỔ GIAO DIỆN — {args.ma}\n\n"
        "Phiên bản sổ: **v0** (khung lúc khởi tạo). Quy ước: `helix-sync.md`, mục 2. "
        "Agent phase đang chủ trì ghi sổ này; chuyên ngành đề nghị qua phiếu TL.\n\n"
        "| ID | Bên A | Bên B | Loại | Thông số | Tới hạn | Trạng thái | Chủ | Giả định | Hạn kiểm |\n"
        "|---|---|---|---|---|---|---|---|---|---|\n"
        + "\n".join(rows)
        + "\n\n## Lịch sử thay đổi\n\n"
        "| Ngày | ID | Giá trị cũ | Giá trị mới | Lý do | Ai duyệt |\n|---|---|---|---|---|---|\n"
    )


def debt_skeleton(args: argparse.Namespace, d: dict) -> str:
    return (
        living_header("SO-NO")
        + f"# SỔ NỢ TÍCH HỢP — {args.ma}\n\n"
        "Quy ước: `helix-sync.md`, mục 3. Mức: CAO chặn cổng hiện tại; TB đóng trước cổng kế tiếp; THẤP không chặn.\n\n"
        "| ID | Mô tả | Mức | Chủ | Ngày mở | Hạn | Nguồn | Trạng thái |\n|---|---|---|---|---|---|---|---|\n"
    )


def journal_skeleton(args: argparse.Namespace, d: dict) -> str:
    return (
        living_header("NHAT-KY")
        + f"# NHẬT KÝ THIẾT KẾ — {args.ma}\n\n"
        "Chỉ ghi thêm, mới nhất ở cuối. Mẫu mục: `helix-sync.md`, mục 4.\n\n"
        f"## {dt.date.today().isoformat()} — P1 — liên ngành\n"
        "- **Người ghi:** marine-init\n"
        f"- **Quyết định:** khởi tạo hồ sơ dự án loại `{d['loai']}`, C2 `{d['c2']}`, TB `{d['tb']}` — lý do: tham số lúc khởi tạo — phương án bị loại: không\n"
        "- **Ai quyết:** CHỜ CEO (xác nhận `Project_profile.md`)\n"
        "- **Giao diện:** sổ v0\n- **Giả định:** không\n- **Nợ:** không\n- **Bị chặn:** không\n"
        "- **Phần AI làm / người sửa:** script sinh khung\n"
    )


def status_skeleton(args: argparse.Namespace, d: dict) -> str:
    return (
        living_header("TRANG-THAI")
        + f"# TRẠNG THÁI DỰ ÁN — {args.ma}\n\n"
        "Một dòng cho mỗi lần chấm cổng, Lead ghi sau khi CEO quyết. Quy ước: `helix-sync.md`, mục 1.\n\n"
        "| Cổng | Lần | Ngày | Điểm -a | Kết luận đề xuất | Mức điểm HELIX | Quyết định CEO | ICD % Chốt | Nợ mở (CAO) |\n"
        "|---|---|---|---|---|---|---|---|---|\n"
    )


LIVING = (
    ("ICD.md", icd_skeleton),
    ("So_no_tich_hop.md", debt_skeleton),
    ("Nhat_ky_thiet_ke.md", journal_skeleton),
    ("Trang_thai_du_an.md", status_skeleton),
)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--root", required=True, help="Project folder (the <HS> tree is created inside)")
    p.add_argument("--ma", required=True, help="Design code, e.g. UU-USV01")
    p.add_argument("--loai", required=True, choices=LOAI)
    p.add_argument("--hs", default="11_Ho_so_TK", help="Dossier root folder name")
    p.add_argument("--ten", default="", help="Temporary vessel name")
    p.add_argument("--thiet-ke", default="moi", choices=("moi", "cai_tien"))
    p.add_argument("--nguoi", type=int, default=None, help="Max persons on board")
    p.add_argument("--tu-hanh", choices=("co", "khong"), default=None)
    p.add_argument("--c2", choices=("co", "khong"), default=None, help="Override autonomy/C2 agent")
    p.add_argument("--vat-lieu", default="CHỜ CEO")
    p.add_argument("--nhiem-vu", default="CHỜ CEO")
    p.add_argument("--thiet-bi", default="không có", help="Mission equipment; 'không có' disables TB")
    p.add_argument("--ten-nhom-d", default="")
    p.add_argument("--can-cu", default="QCVN 03:2025/BGTVT")
    p.add_argument("--cot-bo-sung", default="quan_su, mass")
    p.add_argument("--mau", default="CHỜ CEO")
    p.add_argument("--dieu-phoi", choices=("wxhub", "agent_tool"), default="agent_tool")
    p.add_argument("--notebooks", default="", help="JSON file mapping PB_FM/NAC/... to notebook IDs")
    p.add_argument("--force", action="store_true", help="Overwrite an existing Project_profile.md")
    p.add_argument("--only-living", action="store_true", help="Existing project: add missing living files and helix-sync.md, change nothing else")
    args = p.parse_args(argv)

    if args.nguoi is not None and args.nguoi < 0:
        p.error("--nguoi must be >= 0")
    notebooks = json.loads(Path(args.notebooks).read_text(encoding="utf-8")) if args.notebooks else {}
    d = defaults(args)

    hs = Path(args.root) / args.hs
    profile = hs / "00_Phuong_phap" / "Project_profile.md"
    if args.only_living:
        if not profile.exists():
            print(f"ERROR: {profile} not found; --only-living is for an existing project.", file=sys.stderr)
            return 2
        added = []
        for name, text in [("helix-sync.md", None)] + [(n, fn(args, d)) for n, fn in LIVING]:
            target = profile.parent / name
            if target.exists():
                continue
            if text is None:
                shutil.copyfile(REF_DIR / name, target)
            else:
                target.write_text(text, encoding="utf-8")
            added.append(name)
        print(json.dumps({"ho_so": str(hs), "added": added}, ensure_ascii=False, indent=2))
        return 0
    if profile.exists() and not args.force:
        print(f"ERROR: {profile} already exists; use --force to overwrite.", file=sys.stderr)
        return 2

    for sub in ("00_Phuong_phap", "00_Dau_vao"):
        (hs / sub).mkdir(parents=True, exist_ok=True)
    for phase, subs in PHASE_DIRS.items():
        for s in subs:
            (hs / phase / s).mkdir(parents=True, exist_ok=True)
    for k in range(9):
        (hs / "90_Dang_kiem" / f"K0{k}").mkdir(parents=True, exist_ok=True)

    profile.write_text(render_profile(args, d, notebooks), encoding="utf-8")
    for name in COPY_REFS:
        shutil.copyfile(REF_DIR / name, hs / "00_Phuong_phap" / name)

    # Living files hold project work: never overwritten, even with --force.
    for name, fn in LIVING:
        target = hs / "00_Phuong_phap" / name
        if not target.exists():
            target.write_text(fn(args, d), encoding="utf-8")

    cat_text, kept, dropped = build_catalogue(args, d)
    dk = hs / "90_Dang_kiem"
    catalogue = dk / "Danh_muc_ho_so_dang_kiem.md"
    if catalogue.exists():
        # Never overwrite live project work; write a sibling for manual merge.
        catalogue = dk / "Danh_muc_ho_so_dang_kiem.moi.md"
    catalogue.write_text(cat_text, encoding="utf-8")
    for name, fn in (("Ma_tran_can_cu.md", matrix_skeleton), ("Mau_khung_ten_va_quy_uoc.md", naming_skeleton)):
        target = dk / name
        if not target.exists():
            target.write_text(fn(args), encoding="utf-8")

    print(json.dumps({
        "ho_so": str(hs), "profile": str(profile), "loai": d["loai"],
        "c2": d["c2"], "tb": d["tb"], "nguoi": d["nguoi"], "tu_hanh": d["tu_hanh"],
        "catalogue": str(catalogue), "catalogue_kept": kept, "catalogue_dropped": dropped,
    }, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
