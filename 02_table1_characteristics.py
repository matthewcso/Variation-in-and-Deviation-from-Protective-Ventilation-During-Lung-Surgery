#!/usr/bin/env python3
"""Stage 2 — Baseline characteristics (Table 1), ventilation adherence (Table 2), and Figure 1."""

from __future__ import annotations

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.stats import chi2_contingency, fisher_exact, mannwhitneyu
import seaborn as sns

from helpers import (
    PROTECTIVE_THRESHOLDS,
    RESECTION_GROUP_ORDER,
    RESULTS_FINAL_DIR,
    RESULTS_INTERMEDIATE_DIR,
    format_event_count,
    format_median_iqr,
    format_pval,
    load_vent_parameters_summary,
)


def _stratified_cont_row(
    label: str,
    series: pd.Series,
    ppc: pd.Series,
    *,
    decimals: int = 1,
) -> dict[str, str]:
    s_all = pd.to_numeric(series, errors="coerce")
    has_ppc = ppc.notna()
    s_no = s_all[has_ppc & (ppc == False)]  # noqa: E712
    s_yes = s_all[has_ppc & (ppc == True)]  # noqa: E712

    no_clean = s_no.dropna()
    yes_clean = s_yes.dropna()
    if len(no_clean) > 0 and len(yes_clean) > 0:
        pval = float(mannwhitneyu(no_clean, yes_clean, alternative="two-sided").pvalue)
    else:
        pval = float("nan")

    return {
        "Characteristic": label,
        "Overall (N=225)": format_median_iqr(s_all, decimals=decimals),
        "No PPC (n=160)": format_median_iqr(s_no, decimals=decimals),
        "PPC (n=50)": format_median_iqr(s_yes, decimals=decimals),
        "Missing N": str(int(s_all.isna().sum())),
        "p_value": format_pval(pval),
    }


def _stratified_binary_row(
    label: str,
    flag: pd.Series,
    ppc: pd.Series,
) -> dict[str, str]:
    f_all = pd.to_numeric(flag, errors="coerce")
    has_ppc = ppc.notna()
    f_no = f_all[has_ppc & (ppc == False)].dropna()  # noqa: E712
    f_yes = f_all[has_ppc & (ppc == True)].dropna()  # noqa: E712
    all_clean = f_all.dropna()

    n_all = int((all_clean == 1).sum())
    n_no = int((f_no == 1).sum())
    n_yes = int((f_yes == 1).sum())

    if len(f_no) > 0 and len(f_yes) > 0:
        table = [
            [n_no, int(len(f_no) - n_no)],
            [n_yes, int(len(f_yes) - n_yes)],
        ]
        _, pval = fisher_exact(table)
    else:
        pval = float("nan")

    return {
        "Characteristic": label,
        "Overall (N=225)": format_event_count(n_all, len(all_clean)),
        "No PPC (n=160)": format_event_count(n_no, len(f_no)),
        "PPC (n=50)": format_event_count(n_yes, len(f_yes)),
        "Missing N": str(int(f_all.isna().sum())),
        "p_value": format_pval(float(pval)),
    }


def _categorical_group_rows(
    header: str,
    cat_series: pd.Series,
    categories: list[str],
    ppc: pd.Series,
) -> list[dict[str, str]]:
    has_ppc = ppc.notna()
    s_all = cat_series.dropna()
    s_no = cat_series[has_ppc & (ppc == False)].dropna()  # noqa: E712
    s_yes = cat_series[has_ppc & (ppc == True)].dropna()  # noqa: E712

    ct = pd.crosstab(cat_series[has_ppc & cat_series.notna()], ppc[has_ppc & cat_series.notna()])
    if ct.shape[0] >= 2 and ct.shape[1] == 2:
        _, p_cat, _, _ = chi2_contingency(ct)
    else:
        p_cat = float("nan")

    rows: list[dict[str, str]] = [
        {
            "Characteristic": header,
            "Overall (N=225)": "",
            "No PPC (n=160)": "",
            "PPC (n=50)": "",
            "Missing N": str(int(cat_series.isna().sum())),
            "p_value": format_pval(float(p_cat)),
        }
    ]
    for cat in categories:
        rows.append(
            {
                "Characteristic": f"  {cat}",
                "Overall (N=225)": format_event_count(int((s_all == cat).sum()), len(s_all)),
                "No PPC (n=160)": format_event_count(int((s_no == cat).sum()), len(s_no)),
                "PPC (n=50)": format_event_count(int((s_yes == cat).sum()), len(s_yes)),
                "Missing N": "",
                "p_value": "",
            }
        )
    return rows


def build_table1(df: pd.DataFrame) -> pd.DataFrame:
    """Build Table 1 baseline patient and surgical characteristics stratified by PPC."""
    ppc = df["PPC"].map({True: True, False: False, "True": True, "False": False})
    rows: list[dict[str, str]] = []

    rows.append(_stratified_cont_row("Age (years)", df["feature_age"], ppc))
    rows.append(_stratified_cont_row("BMI (kg/m^2)", df["feature_BMI"], ppc))
    rows.append(_stratified_cont_row("Predicted body weight (kg)", df["PBW_kg"], ppc))
    rows.append(_stratified_cont_row("Smoking history (pack-years)", df["Smoking_Pack_Years"], ppc))
    rows.append(_stratified_cont_row("FEV1 (% predicted)", df["feature_FEV1"], ppc))
    rows.append(_stratified_cont_row("FVC (% predicted)", df["feature_FVC"], ppc))
    rows.append(_stratified_cont_row("FEV1/FVC (%)", df["feature_FEV1FVC"], ppc))
    rows.append(_stratified_cont_row("DLCO (% predicted)", df["feature_DLCO"], ppc))
    rows.append(_stratified_cont_row("OLV duration (hours)", df["feature_OLV_duration"], ppc, decimals=2))

    rows.append(_stratified_binary_row("Female sex", df["feature_female"].astype(float), ppc))
    rows.append(_stratified_binary_row("Obstructive PFT (unmixed)", df["pft_obstructive"], ppc))
    rows.append(_stratified_binary_row("Restrictive PFT (unmixed)", df["pft_restrictive"], ppc))
    rows.append(_stratified_binary_row("Mixed PFT", df["pft_mixed"], ppc))
    rows.append(_stratified_binary_row("Normal PFT", df["pft_normal"], ppc))

    rows.extend(
        _categorical_group_rows(
            "Resection extent",
            df["Resection_Group"],
            list(RESECTION_GROUP_ORDER),
            ppc,
        )
    )
    rows.extend(
        _categorical_group_rows(
            "Surgical approach",
            df["Surgical_Approach"],
            ["VATS", "Open", "VATS converted to Open", "VATS / Thoracotomy", "Unspecified"],
            ppc,
        )
    )
    rows.extend(
        _categorical_group_rows(
            "Ventilated lung",
            df["Ventilated_Lung"],
            ["Left", "Right"],
            ppc,
        )
    )

    n_ppc_known = int(ppc.notna().sum())
    rows.append(
        {
            "Characteristic": "Postoperative pulmonary complications (PPC)",
            "Overall (N=225)": format_event_count(int((ppc == True).sum()), n_ppc_known),  # noqa: E712
            "No PPC (n=160)": "0/160 (0%)",
            "PPC (n=50)": "50/50 (100%)",
            "Missing N": str(int(ppc.isna().sum())),
            "p_value": "",
        }
    )
    return pd.DataFrame(rows)


def build_table2(df: pd.DataFrame, vent_df: pd.DataFrame) -> pd.DataFrame:
    """Build Table 2 ventilation summary & protective adherence, documenting unavailable parameters."""
    rows: list[dict[str, str]] = []

    def _add_param(
        label: str,
        med_series: pd.Series,
        prot_prop_series: pd.Series | None,
        status: str,
    ) -> None:
        med_clean = pd.to_numeric(med_series, errors="coerce").dropna()
        mean_sd = (
            f"{med_clean.mean():.1f} +/- {med_clean.std(ddof=1):.1f}"
            if len(med_clean) > 1
            else "NA"
        )
        med_iqr = format_median_iqr(med_clean, decimals=1)
        row: dict[str, str] = {
            "Parameter": label,
            "N": str(int(len(med_clean))),
            "Mean +/- SD": mean_sd,
            "Median (IQR)": med_iqr,
            ">50% Protective": "Unavailable",
            ">75% Protective": "Unavailable",
            ">90% Protective": "Unavailable",
            "Data Source": status,
        }
        if prot_prop_series is not None:
            p_clean = pd.to_numeric(prot_prop_series, errors="coerce").dropna()
            for cutoff, col_name in (
                (0.50, ">50% Protective"),
                (0.75, ">75% Protective"),
                (0.90, ">90% Protective"),
            ):
                n_ok = int((p_clean > cutoff).sum())
                row[col_name] = format_event_count(n_ok, len(p_clean))
        rows.append(row)

    # Note: label_prop_* in combined_data.csv stores NON-protective proportion (1 - prop_protective)
    _add_param(
        f"Tidal volume <= {PROTECTIVE_THRESHOLDS['tv_ml_kg']:.0f} mL/kg PBW",
        df["label_med_Tv"],
        1.0 - df["label_prop_Tv"],
        "Available (combined_data.csv)",
    )
    _add_param(
        f"PEEP >= {PROTECTIVE_THRESHOLDS['peep_cmh2o']:.0f} cmH2O",
        df["label_med_PEEP"],
        1.0 - df["label_prop_PEEP"],
        "Available (combined_data.csv)",
    )
    _add_param(
        f"Peak inspiratory pressure <= {PROTECTIVE_THRESHOLDS['pip_cmh2o']:.0f} cmH2O",
        df["label_med_PIP"],
        1.0 - df["label_prop_PIP"],
        "Available (combined_data.csv)",
    )

    # Approximate TV <= 8 mL/kg adherence from TV_bin_* on N=194 cohort overlap in vent_parameters_summary.csv
    cohort_ids = set(df["Patient #"].astype(int))
    v_sub = vent_df[vent_df["patient_id"].isin(cohort_ids)].copy()
    tv_bins_le8 = [
        "TV_bin_-inf-0.0", "TV_bin_0.0-0.25", "TV_bin_0.25-0.5", "TV_bin_0.5-0.75",
        "TV_bin_0.75-1.0", "TV_bin_1.0-1.25", "TV_bin_1.25-1.5", "TV_bin_1.5-1.75",
        "TV_bin_1.75-2.0", "TV_bin_2.0-2.25", "TV_bin_2.25-2.5", "TV_bin_2.5-2.75",
        "TV_bin_2.75-3.0", "TV_bin_3.0-3.25", "TV_bin_3.25-3.5", "TV_bin_3.5-3.75",
        "TV_bin_3.75-4.0", "TV_bin_4.0-4.25", "TV_bin_4.25-4.5", "TV_bin_4.5-4.75",
        "TV_bin_4.75-5.0", "TV_bin_5.0-5.25", "TV_bin_5.25-5.5", "TV_bin_5.5-5.75",
        "TV_bin_5.75-6.0", "TV_bin_6.0-6.25", "TV_bin_6.25-6.5", "TV_bin_6.5-6.75",
        "TV_bin_6.75-7.0", "TV_bin_7.0-7.25", "TV_bin_7.25-7.5", "TV_bin_7.5-7.75",
        "TV_bin_7.75-8.0",
    ]
    all_tv_bins = [c for c in vent_df.columns if c.startswith("TV_bin_")]
    total_tv_mass = v_sub[all_tv_bins].sum(axis=1)
    prop_tv_le8 = pd.Series(
        np.where(total_tv_mass > 0, v_sub[tv_bins_le8].sum(axis=1) / total_tv_mass, np.nan),
        index=v_sub.index,
        dtype=float,
    )
    _add_param(
        "Tidal volume <= 8 mL/kg PBW (histogram bins)",
        v_sub["median_TV_PBW_ml_kg"],
        prop_tv_le8,
        "Precomputed bins (vent_parameters_summary.csv, N=194 overlap)",
    )

    # Zero-PEEP exposure inferred from PEEP_bin_-inf-0.0 > 0 on N=194 overlap
    zero_peep_n = int((v_sub["PEEP_bin_-inf-0.0"] > 0).sum())
    rows.append(
        {
            "Parameter": "Any PEEP <= 0 cmH2O exposure during OLV",
            "N": str(int(len(v_sub))),
            "Mean +/- SD": "NA",
            "Median (IQR)": f"{format_event_count(zero_peep_n, len(v_sub))} patients",
            ">50% Protective": "NA",
            ">75% Protective": "NA",
            ">90% Protective": "NA",
            "Data Source": "Precomputed bins (PEEP_bin_-inf-0.0 > 0, N=194 overlap)",
        }
    )

    # Non-regeneratable raw waveform / vital-sign parameters
    for unavail in (
        "Driving pressure <= 15 cmH2O (VCV waveforms)",
        "Plateau pressure <= 25 cmH2O (VCV waveforms)",
        "FiO2 < 90% (high-resolution vitals)",
        "SpO2 >= 90% / hypoxemia duration (high-resolution vitals)",
        "End-tidal CO2 (high-resolution vitals)",
    ):
        rows.append(
            {
                "Parameter": unavail,
                "N": "0",
                "Mean +/- SD": "Unavailable",
                "Median (IQR)": "Unavailable",
                ">50% Protective": "Unavailable",
                ">75% Protective": "Unavailable",
                ">90% Protective": "Unavailable",
                "Data Source": "Non-regeneratable (raw OLV waveforms/numerics excluded)",
            }
        )

    return pd.DataFrame(rows)


def build_figure1(df: pd.DataFrame) -> None:
    """Create 2x3 distribution figure of available intraoperative ventilation parameters."""
    RESULTS_FINAL_DIR.mkdir(parents=True, exist_ok=True)
    fig, axes = plt.subplots(2, 3, figsize=(13.5, 8.0), constrained_layout=True)

    panels = [
        (df["label_med_Tv"], "Median Tidal Volume (mL/kg PBW)", 5.0, "#D6604D", "(A)"),
        (df["label_med_PEEP"], "Median PEEP (cmH2O)", 5.0, "#4393C3", "(B)"),
        (df["label_med_PIP"], "Median Peak Inspiratory Pressure (cmH2O)", 25.0, "#B2182B", "(C)"),
        (df["feature_OLV_duration"] * 60.0, "OLV Duration (minutes)", None, "#8073AC", "(D)"),
        (df["label_prop_Tv"] * 100.0, "Time with TV > 5 mL/kg PBW (%)", None, "#F4A582", "(E)"),
        (df["label_prop_PIP"] * 100.0, "Time with PIP > 25 cmH2O (%)", None, "#D6604D", "(F)"),
    ]

    for ax, (series, xlabel, thresh, color, tag) in zip(axes.flatten(), panels):
        clean = pd.to_numeric(series, errors="coerce").dropna()
        sns.histplot(clean, bins=20, color=color, alpha=0.8, edgecolor="white", ax=ax)
        if thresh is not None:
            ax.axvline(thresh, color="#111111", linestyle="--", linewidth=1.8, label=f"Threshold = {thresh:g}")
            ax.legend(frameon=False, fontsize=9)
        ax.set_xlabel(xlabel, fontsize=10)
        ax.set_ylabel("Patients (n)", fontsize=10)
        ax.set_title(f"{tag} {xlabel} (n={len(clean)})", fontsize=10.5, loc="left", fontweight="bold")
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)

    fig.savefig(RESULTS_FINAL_DIR / "figure1_ventilation_distributions.png", dpi=300)
    fig.savefig(RESULTS_FINAL_DIR / "figure1_ventilation_distributions.pdf")
    plt.close(fig)


def main() -> None:
    RESULTS_INTERMEDIATE_DIR.mkdir(parents=True, exist_ok=True)
    df = pd.read_csv(RESULTS_INTERMEDIATE_DIR / "cohort_clean.csv", low_memory=False)
    vent_df = load_vent_parameters_summary()

    t1 = build_table1(df)
    t2 = build_table2(df, vent_df)
    t1.to_csv(RESULTS_INTERMEDIATE_DIR / "table1_baseline_characteristics.csv", index=False)
    t2.to_csv(RESULTS_INTERMEDIATE_DIR / "table2_ventilation_summary_and_adherence.csv", index=False)

    build_figure1(df)
    print(f"Table 1 rows: {len(t1)}, Table 2 rows: {len(t2)}; Figure 1 saved to {RESULTS_FINAL_DIR}")


if __name__ == "__main__":
    main()
