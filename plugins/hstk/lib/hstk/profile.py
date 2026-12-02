"""DossierProfile: per-dossier configuration saved as <dossier>/_hstk/ho_so.json."""
from __future__ import annotations

import json
from collections import Counter
from pathlib import Path
from typing import Literal

from pydantic import BaseModel

import hstk

PROFILE_DIR = "_hstk"
PROFILE_FILE = "ho_so.json"
_TREE_KEY = "don_vi_co_bang_ke"  # wx_v1 product tree marker


class TextHeights(BaseModel):  # mm on paper
    title_block_name: float = 3.5
    view_title: float = 5.0
    view_name: float = 3.5
    note: float = 2.5
    allowed: list[float] = [2.5, 3.5, 5.0]


class LineStyle(BaseModel):
    layer: str
    linetype: str
    dash_mm: float


class CombinedSet(BaseModel):
    dxf: str
    pdf: str
    dwg: str | None = None
    cell_dx: float
    cell_dy: float
    columns: int
    cell_y_margin: float = 0.0  # cell n spans y in [oy - margin, oy + cell_dy - margin)

    def origin(self, n: int) -> tuple[float, float]:
        """Origin of cell n (1-based): (dx*((n-1)%columns), -dy*((n-1)//columns))."""
        return (
            float(self.cell_dx * ((n - 1) % self.columns)),
            float(-self.cell_dy * ((n - 1) // self.columns)),
        )


class DossierProfile(BaseModel):
    schema_version: int = 1
    product_name: str
    mark: Literal["T", "A", "B"]
    regulation: Literal["TT05_2026", "TT81_2023"]
    classified_ok: bool
    hstk_version: str
    active_packs: list[str]
    root: str
    sheet_dxf_glob: str
    sheet_pdf_glob: str
    sheet_number_regex: str = r"^(\d+)_"
    frame_block_prefix: str
    paper_sizes: dict[str, tuple[float, float]] = {"A3": (420, 297), "A4": (210, 297)}
    units_per_mm: float | None = None  # drawing units per mm of paper; None = derive from the frame
    title_block_region: dict[str, float]
    code_regex: str
    sheet_ref_regex: str = r"\btờ\s+(\d+)\b"
    tree_json: str | None = None
    tree_schema: Literal["wx_v1"] = "wx_v1"
    bom_table_y_range: tuple[float, float] | None = None  # relative y of the table area on the BOM sheet
    combined: CombinedSet | None = None
    text_heights: TextHeights = TextHeights()
    line_styles: list[LineStyle] = []
    retired_terms: list[str] = []
    absent_document_patterns: list[str] = []
    reference_dirs: list[str] = []
    reference_marker: str = "Tài liệu tham khảo"
    temp_dir_names: list[str] = ["_oda_in", "_oda_out"]


def _profile_path(dossier_root: Path) -> Path:
    return Path(dossier_root) / PROFILE_DIR / PROFILE_FILE


def load_profile(dossier_root: Path) -> DossierProfile:
    text = _profile_path(dossier_root).read_text(encoding="utf-8")
    return DossierProfile.model_validate_json(text)


def save_profile(profile: DossierProfile) -> Path:
    path = _profile_path(Path(profile.root))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(profile.model_dump(mode="json"), ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return path


def _files(root: Path, suffix: str) -> list[Path]:
    skip = {PROFILE_DIR, *DossierProfile.model_fields["temp_dir_names"].default}
    out = []
    for p in sorted(root.rglob("*")):
        if not p.is_file() or skip & set(p.relative_to(root).parts[:-1]):
            continue
        if p.suffix.lower() == suffix:
            out.append(p)
    return out


def _best_glob(root: Path, suffix: str) -> str:
    """Glob of the directory holding the most files with this suffix ('' if none)."""
    counts = Counter(p.parent for p in _files(root, suffix))
    if not counts:
        return ""
    folder = min(counts, key=lambda d: (-counts[d], d.as_posix()))
    rel = folder.relative_to(root).as_posix()
    pattern = f"*{suffix}"
    return pattern if rel == "." else f"{rel}/{pattern}"


def _detect_frame_block(root: Path, dxf_glob: str) -> str:
    """Block name containing 'khung' with the most INSERTs ('' if none found)."""
    if not dxf_glob:
        return ""
    import ezdxf

    counts: Counter[str] = Counter()
    for path in sorted(root.glob(dxf_glob)):
        try:
            doc = ezdxf.readfile(str(path))
            for ins in doc.modelspace().query("INSERT"):
                if "khung" in ins.dxf.name.lower():
                    counts[ins.dxf.name] += 1
        except Exception:  # unreadable DXF: leave the field empty
            continue
    return min(counts, key=lambda n: (-counts[n], n)) if counts else ""


def _detect_tree_json(root: Path) -> str | None:
    for p in sorted(_files(root, ".json")):
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            continue
        if isinstance(data, dict) and _TREE_KEY in data:
            return p.relative_to(root).as_posix()
    return None


def draft_profile(dossier_root: Path) -> DossierProfile:
    root = Path(dossier_root).resolve()
    dxf_glob = _best_glob(root, ".dxf")
    return DossierProfile(
        product_name="",
        mark="T",
        regulation="TT05_2026",
        classified_ok=False,
        hstk_version=hstk.__version__,
        active_packs=["NOI_BO_WX.json"],
        root=str(root),
        sheet_dxf_glob=dxf_glob,
        sheet_pdf_glob=_best_glob(root, ".pdf"),
        frame_block_prefix=_detect_frame_block(root, dxf_glob),
        title_block_region={"y_max": 0.21, "x_min_landscape": 0.5},
        code_regex="",
        tree_json=_detect_tree_json(root),
        combined=None,
    )


def profile_problems(profile: DossierProfile) -> list[str]:
    problems: list[str] = []
    if not profile.product_name.strip():
        problems.append("Chưa khai tên sản phẩm (product_name).")
    if not profile.sheet_dxf_glob:
        problems.append("Chưa khai mẫu tìm tệp DXF từng tờ (sheet_dxf_glob).")
    if not profile.sheet_pdf_glob:
        problems.append("Chưa khai mẫu tìm tệp PDF từng tờ (sheet_pdf_glob).")
    if not profile.frame_block_prefix:
        problems.append("Chưa khai tên khối khung in (frame_block_prefix).")
    if not profile.code_regex:
        problems.append("Chưa khai mẫu ký hiệu sản phẩm (code_regex).")
    if profile.classified_ok is False:
        problems.append("Chưa xác nhận độ mật: CEO phải đặt classified_ok=true trước khi chạy (cửa C0).")
    return problems
