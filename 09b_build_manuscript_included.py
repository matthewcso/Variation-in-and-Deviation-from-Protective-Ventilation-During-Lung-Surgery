#!/usr/bin/env python3
"""Stage 9b — Build journal-submission `results/final/manuscript_included/` bundle.

Reads the author's manual Word manuscript (read-only, if present in `manuscripts_word/`),
imports exact column headers, column ordering, and table/figure legend paragraphs placed
BELOW each table and figure into standalone submission documents, while keeping top-level
`results/final/*.docx` clean and label-free.

If no manual Word manuscript exists yet in `manuscripts_word/`, exits cleanly with an
informational message.
"""

from __future__ import annotations

import argparse
from copy import deepcopy
from pathlib import Path
import shutil
from typing import Sequence

from docx import Document
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt
from docx.table import Table
from docx.text.paragraph import Paragraph

DEFAULT_MANUSCRIPT_DOCX = Path("manuscripts_word") / "manuscript_final.docx"
DEFAULT_FINAL_DIR = Path("results") / "final"
DEFAULT_OUT_DIR = DEFAULT_FINAL_DIR / "manuscript_included"

LEGEND_ORDER: tuple[str, ...] = (
    "Table 1",
    "Table 2",
    "Table 3",
    "Table 4",
    "Table 5",
    "Figure 1",
    "Figure 2",
    "Figure 3",
    "Figure 4",
    "Supplemental 1",
    "Supplemental 2",
)

TABLE_SPECS: dict[str, str] = {
    "Table 1": "table1_baseline_characteristics.docx",
    "Table 2": "table2_ventilation_summary_and_adherence.docx",
    "Table 3": "table3_univariate_associations.docx",
    "Table 4": "table4_multivariable_adherence.docx",
    "Table 5": "table5_ppc_unadjusted_and_adjusted.docx",
    "Supplemental 1": "supplemental1_sex_obesity_tv.docx",
    "Supplemental 2": "supplemental2_interaction_models.docx",
}

FIGURE_SPECS: dict[str, str] = {
    "Figure 1": "figure1_ventilation_distributions.png",
    "Figure 2": "figure2_univariate_associations.png",
    "Figure 3": "figure3_sex_tv_pbw_vs_abw.png",
    "Figure 4": "figure4_ppc_ventilation_violins.png",
}


def extract_legends(ms_doc: Document, prefixes: Sequence[str]) -> dict[str, str]:
    """Extract legend paragraphs from the manuscript's legend section."""
    start = None
    for idx, p in enumerate(ms_doc.paragraphs):
        if p.text.strip().lower().startswith("figure legend"):
            start = idx + 1
            break
    if start is None:
        return {}
    out: dict[str, str] = {}
    for p in ms_doc.paragraphs[start:]:
        txt = p.text.strip()
        for pref in prefixes:
            if txt.startswith(f"{pref}:") or txt.startswith(f"{pref}."):
                out[pref] = txt
                break
    return out


def add_caption_below(doc: Document, legend_text: str, *, after_element=None) -> None:
    """Insert a formatted legend paragraph below a table or figure."""
    prefix, body = legend_text, ""
    for sep in (":", "."):
        pos = legend_text.find(sep)
        if 0 < pos <= 25:
            prefix, body = legend_text[: pos + 1], legend_text[pos + 1 :]
            break
    if after_element is not None:
        p_el = OxmlElement("w:p")
        after_element.addnext(p_el)
        p = Paragraph(p_el, doc)
    else:
        p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(6)
    p.paragraph_format.space_after = Pt(0)
    r1 = p.add_run(prefix)
    r1.bold = True
    r1.font.name = "Times New Roman"
    r1.font.size = Pt(10.5)
    if body:
        r2 = p.add_run(body)
        r2.font.name = "Times New Roman"
        r2.font.size = Pt(10.5)


def reorder_columns(tbl: Table, col_order: Sequence[int]) -> None:
    """Reorder columns in a python-docx table to match manuscript header order."""
    grid = tbl._tbl.find(qn("w:tblGrid"))
    if grid is not None:
        gcols = list(grid.findall(qn("w:gridCol")))
        if len(gcols) >= max(col_order) + 1:
            new_gcols = [deepcopy(gcols[i]) for i in col_order]
            for gc in gcols:
                grid.remove(gc)
            for gc in new_gcols:
                grid.append(gc)
    for row in tbl.rows:
        tcs = list(row._tr.findall(qn("w:tc")))
        new_tcs = [deepcopy(tcs[i]) for i in col_order]
        for tc in tcs:
            row._tr.remove(tc)
        for tc in new_tcs:
            row._tr.append(tc)


def build_submission_table(
    src_docx: Path,
    dst_docx: Path,
    *,
    legend_text: str,
    ms_headers: Sequence[str] | None = None,
    col_order: Sequence[int] | None = None,
) -> Path:
    """Write a standalone journal-submission `.docx` table with legend below."""
    doc = Document(str(src_docx))
    tbl = doc.tables[0]
    if col_order is not None:
        reorder_columns(tbl, col_order)
    if ms_headers is not None:
        for j, htxt in enumerate(ms_headers):
            p = tbl.rows[0].cells[j].paragraphs[0]
            p.clear()
            r = p.add_run(htxt)
            r.bold = True
            r.font.name = "Times New Roman"
            r.font.size = Pt(10)
    if legend_text:
        add_caption_below(doc, legend_text, after_element=tbl._tbl)
    dst_docx.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(dst_docx))
    return dst_docx


def build_submission_figure(
    src_png: Path,
    dst_dir: Path,
    *,
    legend_text: str,
) -> tuple[Path, Path]:
    """Copy high-resolution PNG and build companion `.docx` figure sheet with legend below."""
    dst_dir.mkdir(parents=True, exist_ok=True)
    dst_png = dst_dir / src_png.name
    shutil.copy2(src_png, dst_png)

    doc = Document()
    p_img = doc.add_paragraph()
    p_img.add_run().add_picture(str(src_png), width=Inches(6.5))
    if legend_text:
        add_caption_below(doc, legend_text)
    dst_docx = dst_dir / f"{src_png.stem}.docx"
    doc.save(str(dst_docx))
    return dst_png, dst_docx


def main() -> None:
    parser = argparse.ArgumentParser(description="Stage 9b: Build journal-submission bundle.")
    parser.add_argument("--manuscript", type=Path, default=DEFAULT_MANUSCRIPT_DOCX)
    parser.add_argument("--final-dir", type=Path, default=DEFAULT_FINAL_DIR)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    args = parser.parse_args()

    if not args.manuscript.exists():
        print(
            f"No manual Word manuscript found at {args.manuscript}; "
            "skipping manuscript_included/ bundle creation (clean exit)."
        )
        return

    ms_doc = Document(str(args.manuscript))
    legends = extract_legends(ms_doc, LEGEND_ORDER)

    for label, fname in TABLE_SPECS.items():
        src = args.final_dir / fname
        if src.exists():
            build_submission_table(
                src,
                args.out_dir / "tables" / fname,
                legend_text=legends.get(label, f"{label}."),
            )

    for label, fname in FIGURE_SPECS.items():
        src = args.final_dir / fname
        if src.exists():
            build_submission_figure(
                src,
                args.out_dir / "figures",
                legend_text=legends.get(label, f"{label}."),
            )

    if legends:
        leg_doc = Document()
        for label in LEGEND_ORDER:
            if label in legends:
                add_caption_below(leg_doc, legends[label])
        leg_doc.save(str(args.out_dir / "Figure_and_Table_Legends.docx"))

    print(f"Built journal submission bundle at {args.out_dir}")


if __name__ == "__main__":
    main()
