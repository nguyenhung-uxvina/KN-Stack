"""DossierProfile: per-dossier configuration saved as <dossier>/_hstk/ho_so.json."""
from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, field_validator, model_validator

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
    # TEXT_HEIGHT_STANDARD checks texts outside the title block with check_min < height <= check_max (mm):
    # small dimension-style texts and large view titles are outside the standard-size check.
    check_min: float = 2.0
    check_max: float = 4.6

    @model_validator(mode="after")
    def _range(self) -> "TextHeights":
        if not 0 <= self.check_min < self.check_max:
            raise ValueError("text_heights: cần 0 <= check_min < check_max")
        return self


class LineStyle(BaseModel):
    layer: str
    linetype: str
    dash_mm: float


class CombinedSet(BaseModel):
    dxf: str
    pdf: str
    dwg: str | None = None
    # grid: sheet n sits in cell n of a regular grid (cell_dx, cell_dy, columns);
    # frames: sheet n is the box of the print-frame INSERT of the combined DXF whose name matches
    # frame_name_regex with group 1 = n, followed by a frame block name («S07_Khung in A4»)
    layout: Literal["grid", "frames"] = "grid"
    cell_dx: float | None = None
    cell_dy: float | None = None
    columns: int | None = None
    cell_y_margin: float = 0.0  # grid: cell n spans y in [oy - margin, oy + cell_dy - margin)
    frame_name_regex: str = r"^S(\d+)_"

    @model_validator(mode="after")
    def _layout(self) -> "CombinedSet":
        if self.layout == "grid":
            if not (self.cell_dx and self.cell_dx > 0 and self.cell_dy and self.cell_dy > 0
                    and self.columns and self.columns > 0):
                raise ValueError("combined: lưới (layout grid) cần cell_dx, cell_dy, columns lớn hơn 0")
        else:
            rx = _compile("combined.frame_name_regex", self.frame_name_regex)
            if rx.groups < 1:
                raise ValueError("combined.frame_name_regex: mẫu phải có nhóm bắt số tờ")
        return self

    def origin(self, n: int) -> tuple[float, float]:
        """Grid only. Origin of cell n (1-based): (dx*((n-1)%columns), -dy*((n-1)//columns))."""
        if self.layout != "grid":
            raise ValueError("combined: bộ gộp theo khung không có gốc ô cố định")
        return (
            float(self.cell_dx * ((n - 1) % self.columns)),
            float(-self.cell_dy * ((n - 1) // self.columns)),
        )


# TT: tính năng kỹ chiến thuật, ngoài danh mục Điều 17
DocType = Literal["BV", "ĐK", "TM", "HS", "TH", "PM", "TT"]


class DocumentEntry(BaseModel):
    doc_type: DocType
    role: Literal["body", "cover"]  # thân tài liệu hay tờ bìa
    docx: str  # đường dẫn tương đối, không glob
    pdf: str | None = None

    @field_validator("docx")
    @classmethod
    def _docx_path(cls, v: str) -> str:
        parts = v.replace("\\", "/").split("/")
        if not v or v.startswith(("/", "\\")) or re.match(r"^[A-Za-z]:", v):
            raise ValueError("docx: phải là đường dẫn tương đối, không phải đường dẫn tuyệt đối")
        if ".." in parts:
            raise ValueError("docx: đường dẫn không được chứa '..'")
        if any(ch in v for ch in "*?["):
            raise ValueError("docx: phải là một tệp cụ thể, không dùng ký tự glob")
        if not v.lower().endswith(".docx"):
            raise ValueError("docx: tệp phải có đuôi .docx")
        return v

    @field_validator("pdf")
    @classmethod
    def _pdf_path(cls, v: str | None) -> str | None:
        if not v:
            return v
        if v.startswith(("/", chr(92))) or re.match(r"^[A-Za-z]:", v):
            raise ValueError("pdf: phải là đường dẫn tương đối, không phải đường dẫn tuyệt đối")
        if ".." in v.replace(chr(92), "/").split("/"):
            raise ValueError("pdf: đường dẫn không được chứa '..'")
        return v

    @model_validator(mode="after")
    def _bv_is_cover(self) -> "DocumentEntry":
        if self.doc_type == "BV" and self.role != "cover":
            raise ValueError("role: tài liệu loại BV chỉ có tờ bìa (role = cover)")
        return self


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
    frame_block_prefix: str | list[str]  # one prefix or several; case ignored, xref «$n$» ignored
    paper_sizes: dict[str, tuple[float, float]] = {"A3": (420, 297), "A4": (210, 297)}
    units_per_mm: float | None = None  # drawing units per mm of paper; None = derive from the frame
    title_block_region: dict[str, float]
    # blocks drawing the title block: when one is on a sheet, the title block is its bounding box, not the region
    title_block_prefix: list[str] = []
    # short title blocks of continuation sheets (no name): the name is not compared on those sheets
    continuation_title_block_prefix: list[str] = []
    code_regex: str
    sheet_ref_regex: str = r"\btờ\s+(\d+)(?:\s*/\s*(\d+))?"
    tree_json: str | None = None
    tree_schema: Literal["wx_v1", "wx_v2"] = "wx_v1"  # wx_v2: flat sheet list danh_sach_to
    bom_table_y_range: tuple[float, float] | None = None  # relative y of the table area on the BOM sheet
    combined: CombinedSet | None = None
    text_heights: TextHeights = TextHeights()
    line_styles: list[LineStyle] = []
    retired_terms: list[str] = []
    absent_document_patterns: list[str] = []
    product_symbol: str = ""  # ví dụ giả "XX-00"
    industry_code: str = ""  # hai chữ số, ví dụ giả "99"
    documents: list[DocumentEntry] = []
    reference_dirs: list[str] = []
    reference_marker: str = "Tài liệu tham khảo"
    temp_dir_names: list[str] = ["_oda_in", "_oda_out"]

    @field_validator("sheet_number_regex", "sheet_ref_regex")
    @classmethod
    def _regex_with_group(cls, v: str, info) -> str:
        rx = _compile(info.field_name, v)
        if rx.groups < 1:
            raise ValueError(f"{info.field_name}: mẫu phải có ít nhất một nhóm bắt trong ngoặc tròn")
        if info.field_name == "sheet_ref_regex" and rx.groups > 2:
            raise ValueError("sheet_ref_regex: mẫu có nhiều nhất hai nhóm bắt (số tờ, và tuỳ chọn số tờ của bản vẽ)")
        return v

    @field_validator("frame_block_prefix")
    @classmethod
    def _frame_prefix(cls, v: str | list[str]) -> str | list[str]:
        if isinstance(v, list) and any(not isinstance(x, str) or not x.strip() for x in v):
            raise ValueError("frame_block_prefix: mỗi tiền tố trong danh sách phải là chuỗi khác rỗng")
        return v

    @field_validator("code_regex")
    @classmethod
    def _code_regex(cls, v: str) -> str:
        if v:
            _compile("code_regex", v)
        return v

    @field_validator("absent_document_patterns")
    @classmethod
    def _absent_patterns(cls, v: list[str]) -> list[str]:
        for pat in v:
            if pat:
                _compile("absent_document_patterns", pat)
        return v

    @field_validator("industry_code")
    @classmethod
    def _industry_code(cls, v: str) -> str:
        if v and not re.fullmatch(r"\d{2}", v):
            raise ValueError("industry_code: phải để trống hoặc đúng hai chữ số")
        return v

    @field_validator("documents")
    @classmethod
    def _documents_unique(cls, v: list[DocumentEntry]) -> list[DocumentEntry]:
        seen: set[tuple[str, str]] = set()
        files: set[str] = set()
        for d in v:
            norm = d.docx.replace(chr(92), "/").lower()
            if norm in files:
                raise ValueError(f"documents: hai mục cùng trỏ tới một tệp docx ({d.docx}); mỗi tệp chỉ khai một lần")
            files.add(norm)
            key = (d.doc_type, d.role)
            if key in seen:
                raise ValueError(f"documents: trùng cặp (doc_type, role) = ({d.doc_type}, {d.role})")
            seen.add(key)
        return v

    @field_validator("paper_sizes")
    @classmethod
    def _paper_sizes(cls, v: dict[str, tuple[float, float]]) -> dict[str, tuple[float, float]]:
        for key, (w, h) in v.items():
            if not (w > 0 and h > 0):
                raise ValueError(f"paper_sizes: khổ {key} phải có chiều rộng và chiều cao lớn hơn 0")
        return v

    @field_validator("units_per_mm")
    @classmethod
    def _units(cls, v: float | None) -> float | None:
        if v is not None and not v > 0:
            raise ValueError("units_per_mm: phải để trống (null) hoặc lớn hơn 0")
        return v

    @field_validator("title_block_region")
    @classmethod
    def _region(cls, v: dict[str, float]) -> dict[str, float]:
        for key in ("y_max", "x_min_landscape"):
            if key not in v:
                raise ValueError(f"title_block_region: thiếu khoá {key}")
            if not 0 < v[key] <= 1:
                raise ValueError(f"title_block_region: {key} phải lớn hơn 0 và không quá 1")
        return v

    @field_validator("bom_table_y_range")
    @classmethod
    def _bom_range(cls, v: tuple[float, float] | None) -> tuple[float, float] | None:
        if v is not None and not 0 <= v[0] < v[1] <= 1:
            raise ValueError("bom_table_y_range: cần 0 <= đầu < cuối <= 1")
        return v


def _compile(field: str, pattern: str) -> re.Pattern[str]:
    try:
        return re.compile(pattern)
    except re.error as exc:
        raise ValueError(f"{field}: mẫu regex không hợp lệ ({exc})") from None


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


def _paper_token(name: str, keys) -> str | None:
    """Paper key found as a whole token at the end of the block name (same rule as dxf_sheet), else None."""
    for key in keys:
        if re.search(rf"(?:^|[\s_\-])({re.escape(key)})$", name, re.IGNORECASE):
            return key
    return None


def _detect_frame_block(root: Path, dxf_glob: str) -> str:
    """Prefix of the print-frame blocks ('' if none found).

    Among blocks named with 'khung' that have an INSERT, those ending in a paper size token win
    (the common name before the token, without trailing spaces); otherwise the block with most INSERTs.
    """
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
    if not counts:
        return ""
    keys = DossierProfile.model_fields["paper_sizes"].default
    stems = []
    for name in sorted(counts):
        token = _paper_token(name, keys)
        if token:
            stems.append(name[: len(name) - len(token)])
    if stems:
        first, last = min(stems), max(stems)  # the common prefix of all equals that of the extremes
        k = 0
        while k < min(len(first), len(last)) and first[k] == last[k]:
            k += 1
        if first[:k].rstrip():
            return first[:k].rstrip()
    return min(counts, key=lambda n: (-counts[n], n))


def _detect_tree_json(root: Path) -> tuple[str | None, str]:
    """(relative path of the product-tree JSON or None, its schema: wx_v2 when it has danh_sach_to)."""
    for p in sorted(_files(root, ".json")):
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            continue
        if isinstance(data, dict) and _TREE_KEY in data:
            return p.relative_to(root).as_posix(), ("wx_v2" if "danh_sach_to" in data else "wx_v1")
    return None, "wx_v1"


def draft_profile(dossier_root: Path) -> DossierProfile:
    root = Path(dossier_root).resolve()
    dxf_glob = _best_glob(root, ".dxf")
    tree_json, tree_schema = _detect_tree_json(root)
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
        tree_json=tree_json,
        tree_schema=tree_schema,
        combined=None,
    )


def undeclared_word_files(profile: DossierProfile) -> list[str]:
    """Relative paths ('/' separators, sorted) of the *.docx files under the dossier root that no `documents`
    entry declares: they are not checked. Skips the _hstk folder and Word's «~$» lock files. Never raises."""
    root = Path(profile.root)
    declared = {d.docx.replace(chr(92), "/").lower() for d in profile.documents}
    found = []
    try:
        for p in sorted(root.rglob("*")):
            try:
                rel = p.relative_to(root)
                if (not p.is_file() or p.suffix.lower() != ".docx" or p.name.startswith("~$")
                        or PROFILE_DIR in rel.parts[:-1]):
                    continue
            except (OSError, ValueError):
                continue
            if rel.as_posix().lower() not in declared:
                found.append(rel.as_posix())
    except OSError:
        pass
    return found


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
    if profile.documents and not profile.product_symbol.strip():
        problems.append("Đã khai tài liệu chữ nhưng chưa khai ký hiệu sản phẩm (product_symbol).")
    if profile.documents and not profile.industry_code.strip():
        problems.append("Đã khai tài liệu chữ nhưng chưa khai mã ngành (industry_code).")
    if profile.classified_ok is False:
        problems.append("Chưa xác nhận độ mật: CEO phải đặt classified_ok=true trước khi chạy (cửa C0).")
    return problems
