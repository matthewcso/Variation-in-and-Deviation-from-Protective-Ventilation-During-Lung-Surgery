#!/usr/bin/env python3
"""Stage 8 — Generate reviewer-traceable verification summary PDF (`results/final/summary_report.pdf`)."""

from __future__ import annotations

import ast
import json
from pathlib import Path
from typing import Any

import pandas as pd
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from helpers import REPO_ROOT, RESULTS_FINAL_DIR, RESULTS_INTERMEDIATE_DIR, format_pval


def _symbol_line_range(path: Path, symbol: str) -> str:
    """Return `file:start-end` using Python AST (or regex fallback for R/notebooks)."""
    if not path.exists():
        return str(path.name)
    text = path.read_text(encoding="utf-8", errors="replace")
    if path.suffix == ".py":
        tree = ast.parse(text)
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and node.name == symbol:
                end = getattr(node, "end_lineno", node.lineno)
                return f"{path.name}::{symbol} (L{node.lineno}-{end})"
    lines = text.splitlines()
    for idx, line in enumerate(lines, 1):
        if symbol in line:
            return f"{path.name} (L{idx})"
    return path.name


def _styled_table(data: list[list[Any]], col_widths: list[float]) -> Table:
    tbl = Table(data, colWidths=col_widths, repeatRows=1)
    tbl.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 7.5),
                ("LEADING", (0, 0), (-1, -1), 9.5),
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1F4E78")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#CCCCCC")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F7F9FB")]),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 4),
                ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ]
        )
    )
    return tbl


def build_summary_report(out_pdf: Path | None = None) -> Path:
    """Build `results/final/summary_report.pdf` from Stage 0–4b intermediate outputs."""
    RESULTS_FINAL_DIR.mkdir(parents=True, exist_ok=True)
    pdf_path = out_pdf or (RESULTS_FINAL_DIR / "summary_report.pdf")

    audit = json.loads((RESULTS_INTERMEDIATE_DIR / "stage0_parity_and_audit.json").read_text(encoding="utf-8"))
    sanity = pd.read_csv(RESULTS_INTERMEDIATE_DIR / "cohort_biological_sanity.csv")
    t2 = pd.read_csv(RESULTS_INTERMEDIATE_DIR / "table2_ventilation_summary_and_adherence.csv", keep_default_na=False)
    univ = pd.read_csv(RESULTS_INTERMEDIATE_DIR / "univariate_comparisons.csv")
    sex_tv = pd.read_csv(RESULTS_INTERMEDIATE_DIR / "sex_obesity_tv_comparisons.csv")
    unadj_glm = pd.read_csv(RESULTS_INTERMEDIATE_DIR / "glm_ppc_unadjusted.csv")
    adj_med = pd.read_csv(RESULTS_INTERMEDIATE_DIR / "glm_ppc_adjusted_medians.csv")
    adj_prop = pd.read_csv(RESULTS_INTERMEDIATE_DIR / "glm_ppc_adjusted_proportions.csv")

    styles = getSampleStyleSheet()
    h1 = ParagraphStyle("H1", parent=styles["Heading1"], fontSize=14, spaceAfter=8, textColor=colors.HexColor("#1F4E78"))
    h2 = ParagraphStyle("H2", parent=styles["Heading2"], fontSize=10.5, spaceBefore=10, spaceAfter=4, textColor=colors.HexColor("#1F4E78"))
    body = ParagraphStyle("Body", parent=styles["Normal"], fontSize=8.5, leading=11.5, spaceAfter=4)
    cell_p = ParagraphStyle("CellP", parent=styles["Normal"], fontSize=7.5, leading=9.5)

    story: list[Any] = []
    story.append(Paragraph("Intraoperative Protective Ventilation During Lung Surgery — Verification & Traceability Report", h1))
    story.append(
        Paragraph(
            f"<b>Cohort &amp; PHI Audit:</b> N = {audit['n_cohort']} surgical patients "
            f"(PPC: {audit['n_ppc_true']}/{audit['n_ppc_true'] + audit['n_ppc_false']} "
            f"[{round(100 * audit['n_ppc_true'] / (audit['n_ppc_true'] + audit['n_ppc_false']))}%], "
            f"missing PPC: {audit['n_ppc_missing']}; SPSS sheet concordance: {audit['ppc_spss_parity_concordant']}/{audit['ppc_spss_parity_n_both']}; "
            f"Master age parity max abs diff: {audit['age_parity_max_abs_diff_years']} years). "
            f"Redacted columns dropped in Stage 0: {', '.join(audit['redacted_columns_dropped'])}. "
            f"Offline <i>shush</i> scan findings: {audit['shush_findings_combined']} (combined_data.csv), "
            f"{audit['shush_findings_vent']} (vent_parameters_summary.csv).",
            body,
        )
    )

    flagged = sanity[sanity["N_out_of_bounds"] > 0]
    if len(flagged):
        flag_desc = "; ".join(
            f"{r['Variable']}: min={r['Min']}, max={r['Max']} (n={int(r['N_out_of_bounds'])} outside [{r['Bound_Low']}, {r['Bound_High']}])"
            for _, r in flagged.iterrows()
        )
        story.append(
            Paragraph(
                f"<b>Biological Sanity Flags (retained for exact legacy parity):</b> {flag_desc}. "
                "Note: FEV1/FVC values above 100 reflect % predicted values recorded in the source Baseline CRF.",
                body,
            )
        )

    # 1. Data availability & non-regeneratable ventilation parameters
    story.append(Paragraph("1. Ventilation Parameter Availability & Non-Regeneratable Metrics", h2))
    avail_rows = [["Parameter / Signal", "N", "Median (IQR) / Status", "Availability & Provenance"]]
    for _, r in t2.iterrows():
        avail_rows.append(
            [
                Paragraph(str(r["Parameter"]), cell_p),
                str(r["N"]),
                Paragraph(str(r["Median (IQR)"]), cell_p),
                Paragraph(str(r["Data Source"]), cell_p),
            ]
        )
    story.append(_styled_table(avail_rows, [2.1 * inch, 0.45 * inch, 1.45 * inch, 2.7 * inch]))

    # 2. Key Statistical Findings
    story.append(Paragraph("2. Key Findings Summary (Available Parameters)", h2))
    key_rows = [["Analysis", "Comparison / Predictor", "Effect / Estimate", "Adjusted p / q"]]
    for _, r in univ[univ["Status"] == "Available"].iterrows():
        key_rows.append(
            [
                Paragraph("Univariate (Stage 3)", cell_p),
                Paragraph(str(r["Comparison"]), cell_p),
                Paragraph(f"{r['Effect_Metric']}: {r['Effect_Value']:.3f} ({r['Secondary_Stat']})", cell_p),
                Paragraph(f"p={format_pval(r['p_raw'])}, q={format_pval(r['q_fdr_bh'])}", cell_p),
            ]
        )
    for _, r in sex_tv.iterrows():
        key_rows.append(
            [
                Paragraph("Sex / Obesity TV (Supp 1)", cell_p),
                Paragraph(str(r["Analysis"]), cell_p),
                Paragraph(f"{r['Group1_Median_IQR']} vs {r['Group2_Median_IQR']} (d={r['Cliffs_d']:.3f})", cell_p),
                Paragraph(f"p={format_pval(r['p_MWU_raw'])}, q={format_pval(r['q_MWU_BH'])}", cell_p),
            ]
        )
    for _, r in unadj_glm.iterrows():
        key_rows.append(
            [
                Paragraph(f"Unadjusted GLM (n={int(r['N'])})", cell_p),
                Paragraph(str(r["Predictor"]), cell_p),
                Paragraph(f"OR {r['OR_CI']}", cell_p),
                Paragraph(f"p={r['p']}, q={r['q']}", cell_p),
            ]
        )
    for tbl_name, df_glm in [("Adjusted GLM Medians (n=155)", adj_med), ("Adjusted GLM Proportions (n=155)", adj_prop)]:
        sub_g = df_glm[df_glm["Predictor"].isin(["feature_OLV_duration", "label_med_PIP", "label_med_Tv", "label_prop_PIP", "label_prop_Tv"])]
        for _, r in sub_g.iterrows():
            key_rows.append(
                [
                    Paragraph(tbl_name, cell_p),
                    Paragraph(str(r["Predictor"]), cell_p),
                    Paragraph(f"OR {r['OR_CI']}", cell_p),
                    Paragraph(f"p={r['p']} (LRT {r['Model_LRT_p']})", cell_p),
                ]
            )
    story.append(_styled_table(key_rows, [1.45 * inch, 1.95 * inch, 2.0 * inch, 1.3 * inch]))

    # 3. Code-to-Deliverable Traceability Matrix
    story.append(Paragraph("3. Code-to-Deliverable Traceability Matrix", h2))
    trace_specs = [
        ("data/combined_data.csv & vent_parameters_summary.csv", _symbol_line_range(REPO_ROOT / "00_build_combined_data.py", "build_combined_data")),
        ("results/intermediate/cohort_clean.csv", "01_build_cohort.ipynb (Cells 1-3)"),
        ("table1_baseline_characteristics.{md,docx}", f"{_symbol_line_range(REPO_ROOT / '02_table1_characteristics.py', 'build_table1')}; 02b_format_table1.py"),
        ("table2_ventilation_summary_and_adherence.{md,docx}", f"{_symbol_line_range(REPO_ROOT / '02_table1_characteristics.py', 'build_table2')}; 02b_format_table1.py"),
        ("figure1_ventilation_distributions.{png,pdf}", _symbol_line_range(REPO_ROOT / "02_table1_characteristics.py", "build_figure1")),
        ("table3_univariate_associations.{md,docx}", "03_univariate_and_sex_tv.ipynb (Cell 2); 03b_format_table3.py"),
        ("supplemental1_sex_obesity_tv.{md,docx}", "03_univariate_and_sex_tv.ipynb (Cell 3); 03b_format_table3.py"),
        ("figure2 & figure3 (.png/.pdf)", "03_univariate_and_sex_tv.ipynb (Cell 4)"),
        ("table4_multivariable_adherence.{md,docx}", f"{_symbol_line_range(REPO_ROOT / '04_glm_adherence_and_outcomes.R', 'adherence_outcomes')}; 04b_format_table4.py"),
        ("table5_ppc_unadjusted_and_adjusted.{md,docx}", f"{_symbol_line_range(REPO_ROOT / '04_glm_adherence_and_outcomes.R', 'unadj_predictors')}; 04b_format_table4.py"),
        ("supplemental2_interaction_models.{md,docx}", f"{_symbol_line_range(REPO_ROOT / '04_glm_adherence_and_outcomes.R', 'interactions_all')}; 04b_format_table4.py"),
        ("figure4_ppc_ventilation_violins.{png,pdf}", f"{_symbol_line_range(REPO_ROOT / '04_glm_adherence_and_outcomes.R', 'arranged')}; {_symbol_line_range(REPO_ROOT / 'utils.R', 'create_ppc_violin_plot')}"),
        ("summary_report.pdf", _symbol_line_range(REPO_ROOT / "08_generate_summary_report.py", "build_summary_report")),
    ]
    trace_rows = [["Deliverable", "Generating Code Symbol / Line Range"]] + [
        [Paragraph(d, cell_p), Paragraph(c, cell_p)] for d, c in trace_specs
    ]
    story.append(_styled_table(trace_rows, [2.7 * inch, 4.0 * inch]))
    story.append(Spacer(1, 0.1 * inch))

    doc = SimpleDocTemplate(
        str(pdf_path),
        pagesize=letter,
        leftMargin=0.6 * inch,
        rightMargin=0.6 * inch,
        topMargin=0.55 * inch,
        bottomMargin=0.55 * inch,
    )
    doc.build(story)
    return pdf_path


def main() -> None:
    out = build_summary_report()
    print(f"Built summary report: {out} ({out.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
