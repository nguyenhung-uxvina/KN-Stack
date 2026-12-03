"""Render one DXF sheet to a single-page PDF (shared by the fake dossier builder and the defect seeder)."""
from __future__ import annotations

from pathlib import Path

import ezdxf
from ezdxf.addons.drawing import Frontend, RenderContext, config, layout
from ezdxf.addons.drawing import pymupdf as pdf_backend


def render_sheet_pdf(dxf_path: Path, pdf_path: Path, paper_mm: tuple[float, float], landscape: bool) -> None:
    """Draw the model space of dxf_path black-on-white on one page of paper_mm (long side horizontal if landscape)."""
    doc = ezdxf.readfile(str(dxf_path))
    ctx = RenderContext(doc)
    backend = pdf_backend.PyMuPdfBackend()
    cfg = config.Configuration(background_policy=config.BackgroundPolicy.WHITE,
                               color_policy=config.ColorPolicy.BLACK)
    Frontend(ctx, backend, config=cfg).draw_layout(doc.modelspace())
    long_, short = max(paper_mm), min(paper_mm)
    w, h = (long_, short) if landscape else (short, long_)
    page = layout.Page(w, h, layout.Units.mm, margins=layout.Margins.all(0))
    pdf_path = Path(pdf_path)
    pdf_path.parent.mkdir(parents=True, exist_ok=True)
    pdf_path.write_bytes(backend.get_pdf_bytes(page))
