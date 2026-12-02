"""Statistical parity & regression invariant tests."""

from __future__ import annotations

import numpy as np
import pandas as pd

from helpers import RESULTS_INTERMEDIATE_DIR


def test_cohort_counts_and_overlap_parity() -> None:
    cohort = pd.read_csv(RESULTS_INTERMEDIATE_DIR / "cohort_clean.csv")
    assert len(cohort) == 225
    assert int((cohort["PPC"] == True).sum()) == 50  # noqa: E712
    assert int((cohort["PPC"] == False).sum()) == 160  # noqa: E712
    assert int(cohort["PPC"].isna().sum()) == 15

    overlap = pd.read_csv(RESULTS_INTERMEDIATE_DIR / "vent_overlap_audit.csv").set_index("Metric")
    assert int(overlap.loc["Median TV/PBW (mL/kg)", "N_overlap_both"]) == 183
    assert int(overlap.loc["Median PEEP (cmH2O)", "N_overlap_both"]) == 194
    assert int(overlap.loc["OLV Duration (hr)", "N_overlap_both"]) == 194
    assert float(overlap["Median_Abs_Diff"].max()) == 0.0


def test_table2_adherence_and_unavailable_flags() -> None:
    t2 = pd.read_csv(RESULTS_INTERMEDIATE_DIR / "table2_ventilation_summary_and_adherence.csv", keep_default_na=False)
    tv8 = t2[t2["Parameter"].str.contains("<= 8 mL/kg")].iloc[0]
    assert int(tv8["N"]) == 187
    assert "194/194 (100%)" in tv8[">50% Protective"]

    unavail_rows = t2[t2["Data Source"].str.contains("Non-regeneratable")]
    assert len(unavail_rows) == 5


def test_stage4_regressions_finite_and_expected_n() -> None:
    adj_med = pd.read_csv(RESULTS_INTERMEDIATE_DIR / "glm_ppc_adjusted_medians.csv")
    adj_prop = pd.read_csv(RESULTS_INTERMEDIATE_DIR / "glm_ppc_adjusted_proportions.csv")
    unadj = pd.read_csv(RESULTS_INTERMEDIATE_DIR / "glm_ppc_unadjusted.csv")
    lm_df = pd.read_csv(RESULTS_INTERMEDIATE_DIR / "lm_adherence_medians.csv")

    assert (adj_med["N"] == 155).all()
    assert (adj_med["Events"] == 41).all()
    assert (adj_prop["N"] == 155).all()
    assert np.isfinite(adj_med["OR"]).all()
    assert np.isfinite(adj_prop["OR"]).all()
    assert len(unadj) == 7
    assert np.isfinite(unadj["q_fdr_bh"]).all()
    assert len(lm_df) == 21  # 3 outcomes x 7 terms
