#!/usr/bin/env python3
"""Stage 4b — Format Table 4 (adherence LMs), Table 5 (PPC GLMs), and Supplemental 2 (interactions)."""

from __future__ import annotations

import pandas as pd

from helpers import RESULTS_FINAL_DIR, RESULTS_INTERMEDIATE_DIR, write_publication_table


PREDICTOR_LABELS: dict[str, str] = {
    "(Intercept)": "Intercept",
    "feature_age": "Age (years)",
    "feature_femaleTRUE": "Female sex",
    "feature_BMI": "BMI (kg/m^2)",
    "feature_OLV_duration": "OLV duration (hours)",
    "feature_FEV1": "FEV1 (% predicted)",
    "feature_DLCO": "DLCO (% predicted)",
    "resection_groupLobectomy": "Lobectomy (vs sublobar)",
    "resection_groupBilobectomy / Pneumonectomy": "Bilobectomy / Pneumonectomy (vs sublobar)",
    "label_med_Tv": "Median TV/PBW (mL/kg)",
    "label_med_PIP": "Median PIP (cmH2O)",
    "label_med_PEEP": "Median PEEP (cmH2O)",
    "label_prop_Tv": "Proportion TV > 5 mL/kg",
    "label_prop_PIP": "Proportion PIP > 25 cmH2O",
    "label_prop_PEEP": "Proportion PEEP < 5 cmH2O",
    "label_med_Tv:feature_DLCO": "Median TV/PBW x DLCO",
    "feature_DLCO:label_med_PIP": "Median PIP x DLCO",
    "feature_DLCO:label_med_PEEP": "Median PEEP x DLCO",
    "feature_FEV1:label_prop_Tv": "Proportion TV > 5 x FEV1",
    "feature_FEV1:label_prop_PIP": "Proportion PIP > 25 x FEV1",
    "feature_FEV1:label_prop_PEEP": "Proportion PEEP < 5 x FEV1",
    "label_prop_PIP:feature_FEV1": "Proportion PIP > 25 x FEV1",
}


def _pretty_pred(name: str) -> str:
    return PREDICTOR_LABELS.get(name, name)


def main() -> None:
    lm_df = pd.read_csv(RESULTS_INTERMEDIATE_DIR / "lm_adherence_medians.csv")
    lm_disp = pd.DataFrame(
        {
            "Outcome": lm_df["Outcome"],
            "Predictor": [_pretty_pred(p) for p in lm_df["Predictor"]],
            "Beta [95% CI]": lm_df["Estimate_CI"],
            "p": lm_df["p"],
            "N": lm_df["N"].astype(str),
            "Model p": lm_df["Model_p"],
            "Adj R2": [f"{float(v):.3f}" for v in lm_df["Adj_R2"]],
        }
    )
    write_publication_table(
        lm_disp,
        "table4_multivariable_adherence",
        out_dir=RESULTS_FINAL_DIR,
        bold_cols=("Outcome",),
        col_widths_inches=(1.3, 1.5, 1.45, 0.55, 0.4, 0.65, 0.65),
    )

    unadj = pd.read_csv(RESULTS_INTERMEDIATE_DIR / "glm_ppc_unadjusted.csv")
    adj_med = pd.read_csv(RESULTS_INTERMEDIATE_DIR / "glm_ppc_adjusted_medians.csv")
    adj_prop = pd.read_csv(RESULTS_INTERMEDIATE_DIR / "glm_ppc_adjusted_proportions.csv")

    unadj_part = pd.DataFrame(
        {
            "Model": unadj["Model"],
            "Predictor": [_pretty_pred(p) for p in unadj["Predictor"]],
            "OR [95% CI]": unadj["OR_CI"],
            "p": unadj["p"],
            "q (BH-FDR)": unadj["q"],
            "N (Events)": [f"{int(n)} ({int(ev)})" for n, ev in zip(unadj["N"], unadj["Events"])],
            "Model LRT p": unadj["Model_LRT_p"],
        }
    )
    med_part = pd.DataFrame(
        {
            "Model": adj_med["Model"],
            "Predictor": [_pretty_pred(p) for p in adj_med["Predictor"]],
            "OR [95% CI]": adj_med["OR_CI"],
            "p": adj_med["p"],
            "q (BH-FDR)": "—",
            "N (Events)": [f"{int(n)} ({int(ev)})" for n, ev in zip(adj_med["N"], adj_med["Events"])],
            "Model LRT p": adj_med["Model_LRT_p"],
        }
    )
    prop_part = pd.DataFrame(
        {
            "Model": adj_prop["Model"],
            "Predictor": [_pretty_pred(p) for p in adj_prop["Predictor"]],
            "OR [95% CI]": adj_prop["OR_CI"],
            "p": adj_prop["p"],
            "q (BH-FDR)": "—",
            "N (Events)": [f"{int(n)} ({int(ev)})" for n, ev in zip(adj_prop["N"], adj_prop["Events"])],
            "Model LRT p": adj_prop["Model_LRT_p"],
        }
    )
    t5_disp = pd.concat([unadj_part, med_part, prop_part], ignore_index=True)
    write_publication_table(
        t5_disp,
        "table5_ppc_unadjusted_and_adjusted",
        out_dir=RESULTS_FINAL_DIR,
        bold_cols=("Model",),
        col_widths_inches=(1.25, 1.55, 1.35, 0.55, 0.6, 0.65, 0.65),
    )

    inter = pd.read_csv(RESULTS_INTERMEDIATE_DIR / "glm_ppc_interactions.csv")
    supp2_disp = pd.DataFrame(
        {
            "Model": inter["Model"],
            "Predictor": [_pretty_pred(p) for p in inter["Predictor"]],
            "OR [95% CI]": inter["OR_CI"],
            "p": inter["p"],
            "N (Events)": [f"{int(n)} ({int(ev)})" for n, ev in zip(inter["N"], inter["Events"])],
            "Model LRT p": inter["Model_LRT_p"],
        }
    )
    write_publication_table(
        supp2_disp,
        "supplemental2_interaction_models",
        out_dir=RESULTS_FINAL_DIR,
        bold_cols=("Model",),
        col_widths_inches=(1.4, 1.75, 1.4, 0.55, 0.7, 0.7),
    )
    print(f"Formatted Table 4, Table 5, and Supplemental 2 in {RESULTS_FINAL_DIR}")


if __name__ == "__main__":
    main()
