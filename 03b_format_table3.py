#!/usr/bin/env python3
"""Stage 3b — Format Table 3 (univariate associations) and Supplemental 1 (sex/obesity TV)."""

from __future__ import annotations

import pandas as pd

from helpers import RESULTS_FINAL_DIR, RESULTS_INTERMEDIATE_DIR, format_pval, write_publication_table


def main() -> None:
    univ = pd.read_csv(RESULTS_INTERMEDIATE_DIR / "univariate_comparisons.csv")
    disp_u = pd.DataFrame(
        {
            "Comparison": univ["Comparison"],
            "N": univ["N"].astype(int).astype(str),
            "Effect Metric": univ["Effect_Metric"].fillna("NA"),
            "Effect": [
                "Unavailable" if pd.isna(v) else f"{float(v):.3f}"
                for v in univ["Effect_Value"]
            ],
            "Secondary Stat": univ["Secondary_Stat"].fillna("Unavailable"),
            "p (raw)": [format_pval(v) for v in univ["p_raw"]],
            "p (Holm-Sidak)": [format_pval(v) for v in univ["p_holm_sidak"]],
            "q (BH-FDR)": [format_pval(v) for v in univ["q_fdr_bh"]],
            "Status": univ["Status"],
        }
    )
    write_publication_table(
        disp_u,
        "table3_univariate_associations",
        out_dir=RESULTS_FINAL_DIR,
        bold_cols=("Comparison",),
        col_widths_inches=(1.55, 0.35, 0.75, 0.6, 1.1, 0.5, 0.55, 0.55, 0.85),
    )

    sex_df = pd.read_csv(RESULTS_INTERMEDIATE_DIR / "sex_obesity_tv_comparisons.csv")
    disp_s = pd.DataFrame(
        {
            "Analysis": sex_df["Analysis"],
            "Group 1": sex_df["Group1"],
            "Group 1 Median (IQR)": sex_df["Group1_Median_IQR"],
            "Group 2": sex_df["Group2"],
            "Group 2 Median (IQR)": sex_df["Group2_Median_IQR"],
            "Median Diff": [f"{float(v):.3f}" for v in sex_df["Median_Diff"]],
            "Cliff's d": [f"{float(v):.3f}" for v in sex_df["Cliffs_d"]],
            "p (MWU)": [format_pval(v) for v in sex_df["p_MWU_raw"]],
            "q (BH-FDR)": [format_pval(v) for v in sex_df["q_MWU_BH"]],
        }
    )
    write_publication_table(
        disp_s,
        "supplemental1_sex_obesity_tv",
        out_dir=RESULTS_FINAL_DIR,
        bold_cols=("Analysis",),
        col_widths_inches=(1.35, 0.75, 0.85, 0.75, 0.85, 0.5, 0.5, 0.5, 0.5),
    )
    print(f"Formatted Table 3 and Supplemental 1 in {RESULTS_FINAL_DIR}")


if __name__ == "__main__":
    main()
