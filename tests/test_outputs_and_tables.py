"""Tests verifying publication deliverables in `results/final/` and scientific `README.md` rules."""

from __future__ import annotations

import re

from docx import Document

from helpers import REPO_ROOT, RESULTS_FINAL_DIR

EXPECTED_TABLE_STEMS = (
    "table1_baseline_characteristics",
    "table2_ventilation_summary_and_adherence",
    "table3_univariate_associations",
    "table4_multivariable_adherence",
    "table5_ppc_unadjusted_and_adjusted",
    "supplemental1_sex_obesity_tv",
    "supplemental2_interaction_models",
)

EXPECTED_FIGURE_STEMS = (
    "figure1_ventilation_distributions",
    "figure2_univariate_associations",
    "figure3_sex_tv_pbw_vs_abw",
    "figure4_ppc_ventilation_violins",
)


def test_zero_csvs_in_final_dir() -> None:
    csvs = list(RESULTS_FINAL_DIR.rglob("*.csv"))
    assert csvs == [], f"Unexpected CSVs in results/final/: {csvs}"


def test_all_expected_final_deliverables_exist() -> None:
    for stem in EXPECTED_TABLE_STEMS:
        md_p = RESULTS_FINAL_DIR / f"{stem}.md"
        docx_p = RESULTS_FINAL_DIR / f"{stem}.docx"
        assert md_p.exists() and md_p.stat().st_size > 0
        assert docx_p.exists() and docx_p.stat().st_size > 0

    for stem in EXPECTED_FIGURE_STEMS:
        png_p = RESULTS_FINAL_DIR / f"{stem}.png"
        pdf_p = RESULTS_FINAL_DIR / f"{stem}.pdf"
        assert png_p.exists() and png_p.stat().st_size > 10_000
        assert pdf_p.exists() and pdf_p.stat().st_size > 1_000

    rpt = RESULTS_FINAL_DIR / "summary_report.pdf"
    assert rpt.exists() and rpt.stat().st_size > 2_000
    assert rpt.read_bytes().startswith(b"%PDF-")


def test_final_docx_tables_are_label_free_and_0_decimal_pct() -> None:
    decimal_pct_re = re.compile(r"\d+\.\d+%")
    for stem in EXPECTED_TABLE_STEMS:
        doc = Document(str(RESULTS_FINAL_DIR / f"{stem}.docx"))
        assert len(doc.tables) == 1
        nonempty_paras = [p.text.strip() for p in doc.paragraphs if p.text.strip()]
        assert nonempty_paras == [], f"{stem}.docx has unexpected caption/title paragraphs: {nonempty_paras}"

        md_text = (RESULTS_FINAL_DIR / f"{stem}.md").read_text(encoding="utf-8")
        assert not decimal_pct_re.search(md_text), f"Decimal % found in {stem}.md"


def test_scientific_readme_contains_no_internal_governance_jargon() -> None:
    readme_txt = (REPO_ROOT / "README.md").read_text(encoding="utf-8").lower()
    forbidden_terms = (
        "flat repo",
        "wilson (2017)",
        "wilson 2017",
        "noble (2009)",
        "noble 2009",
        "project tier",
        "no oop",
        "single-file helpers",
    )
    for term in forbidden_terms:
        assert term not in readme_txt, f"Internal jargon {term!r} leaked into README.md"
    assert "non-regeneratable" in readme_txt
