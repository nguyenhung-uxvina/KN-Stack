"""Fact extraction. extract_all runs every extractor available so far."""
from __future__ import annotations

from pathlib import Path

from hstk.contracts import Fact, Locator
from hstk.extract.bom import extract_bom
from hstk.extract.combined import extract_combined
from hstk.extract.dxf_sheet import extract_sheet, unreadable_frame
from hstk.extract.docx_doc import extract_document, unreadable_file
from hstk.extract.errors import describe
from hstk.extract.inventory import discover_sheets, extract_inventory
from hstk.extract.pdf import extract_pdf_pages
from hstk.extract.tree import extract_tree


def _fault(kind: str, document: str, key: str, value: dict, sheet: int | None = None) -> Fact:
    return Fact(fact_id=f"{kind}:{document}:{key}", kind=kind, locator=Locator(document=document, sheet=sheet),
                value=value, extractor="extract_all@0.1.0", quality="UNREADABLE")


def _extract_reference(profile, root: Path) -> list[Fact]:
    """Reference documents: DXFs directly under each reference dir; never sheets (sheet=None, reference=True)."""
    facts: list[Fact] = []
    for d in profile.reference_dirs:
        folder = root / d
        if not folder.is_dir():
            continue
        for p in sorted(x for x in folder.iterdir() if x.is_file() and x.suffix.lower() == ".dxf"):
            try:
                one = list(extract_sheet(profile, p, None))
                for f in one:
                    f.locator.sheet = None
                    f.value["reference"] = True
            except Exception as exc:  # one odd file must not stop the audit
                one = [unreadable_frame(profile, p, None, exc)]
                one[0].value["reference"] = True
            facts.extend(one)
    return facts


def extract_all(profile) -> list[Fact]:
    """Run every extractor. An unexpected exception in one per-file extractor becomes one UNREADABLE fact."""
    root = Path(profile.root)
    facts = extract_inventory(profile)
    try:
        tree = extract_tree(profile)
    except Exception as exc:
        text = describe(exc, root)
        tree = [_fault("tree_error", profile.tree_json or "", "tree",
                       {"reason": f"Lỗi không lường trước: {text}", "error": text})]
    facts.extend(tree)
    bom_sheets = {f.value["sheet"] for f in tree if f.kind == "tree_sheet" and f.value["doc_type"] == "BK"}
    for n, sf in discover_sheets(profile).items():
        if sf.dxf:
            try:
                one = list(extract_sheet(profile, root / sf.dxf, n))
                if n in bom_sheets:
                    one.extend(extract_bom(profile, root / sf.dxf, n))
            except Exception as exc:
                one = [unreadable_frame(profile, root / sf.dxf, n, exc)]
            facts.extend(one)
    facts.extend(_extract_reference(profile, root))
    try:
        facts.extend(extract_pdf_pages(profile))
    except Exception as exc:
        facts.append(_fault("pdf_page", profile.sheet_pdf_glob, "pdf", {"error": describe(exc, root)}))
    try:
        facts.extend(extract_combined(profile))
    except Exception as exc:
        comb = profile.combined
        facts.append(_fault("combined_total", comb.dxf if comb else "", "combined_total",
                            {"error": describe(exc, root)}))
    for entry in profile.documents:
        try:
            facts.extend(extract_document(profile, entry))
        except Exception as exc:
            facts.append(unreadable_file(profile, entry, exc))
    return sorted(facts, key=lambda f: f.fact_id)
