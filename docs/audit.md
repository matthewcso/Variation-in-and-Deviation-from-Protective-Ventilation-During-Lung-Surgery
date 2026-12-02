# Code, PHI, and Non-Regeneratable Parameter Audit (`ventilation_lung_surgery_legacy`)

## 1. PHI Quarantine & Offline `shush` Audit Trail

- **Raw Data Quarantine (`data/raw/`)**: All local upstream files (`master_sheet_updated.xlsx`, `preoperative_vs_protective.csv`, `vent_parameters_updated.csv`) were moved into `data/raw/` and excluded from Git via `.gitignore`.
- **Stage 0 Redaction (`00_build_combined_data.py`)**:
  - Dropped `Unnamed: 0`, `Anesthesiologist`, and `Anesthesiologist_NCases` from `preoperative_vs_protective.csv`.
  - Used strict column allowlisting on `master_sheet_updated.xlsx`, computing `age_master` in-memory strictly for parity verification (`max_abs_diff = 0.0` years across N = 225) and discarding all names, initials, DOBs, surgery/OR/discharge dates, steroid text (`Type`), and free-text `Notes`.
  - Normalized `Type of Surgery` into clean categorical labels (`Surgical_Approach`, `Sublobar_Subtype`).
- **Offline `shush` Verification (`python -m utils.shush_audit`)**:
  - `data/combined_data.csv` (225 rows x 33 cols): **0 findings (`[CLEAN]`)**.
  - `data/vent_parameters_summary.csv` (260 rows x 126 cols): **0 findings (`[CLEAN]`)**.
  - `results/intermediate/stage0_parity_and_audit.json`: **0 findings (`[CLEAN]`)**.

---

## 2. Inventory of Regeneratable vs Non-Regeneratable Ventilation Parameters

Raw Datex-Ohmeda monitor files (`20 ms` waveforms and `1 s` numeric/vital logs) are not included in this repository. Consequently:

| Parameter / Deliverable | Status | Provenance & Notes |
| --- | --- | --- |
| Median $V_T/\text{PBW}$, median PEEP, median PIP, non-protective proportions ($V_T > 5$, $\text{PEEP} < 5$, $\text{PIP} > 25$), OLV duration | **Available (Precomputed)** | Preserved in `data/combined_data.csv` (N = 225); cannot be re-derived from raw waveforms without monitor files. |
| Median $V_T$ (L) and $V_T/\text{ABW}$ (mL/kg) | **Exact Algebraic Reconstruction** | Reconstructed in Stage 0 via `label_med_Tv * PBW_kg / 1000` and `/ Weight_kg` using `Baseline CRF` height, weight, and sex. |
| $V_T \le 8$ mL/kg PBW adherence & any $\text{PEEP} \le 0\text{ cmH}_2\text{O}$ exposure | **Available (Precomputed Bins)** | Derived from `TV_bin_*` and `PEEP_bin_-inf-0.0` in `data/vent_parameters_summary.csv` across N = 194 overlapping patients (194/194 had >90% of OLV time with $V_T \le 8$; 10/194 [5%] had $\text{PEEP} \le 0$). |
| VCV vs PCV mode classification (`is_pcv`), plateau pressure (`pplat`), driving pressure (`pdriving = pplat - PEEP`) | **Non-Regeneratable / Unavailable** | Requires `preprocessed_waves/1s_*.csv` and `20 ms` `AWP-AWAY` / `AWF-AWAY` tracings. Eight univariate comparisons in `03_univariate_and_sex_tv.ipynb` and driving/plateau rows in Table 2 are explicitly flagged as `Non-regeneratable`. |
| $\text{FiO}_2 < 90\%$, $\text{SpO}_2 \ge 90\%$ / hypoxemia duration, $\text{ET-CO}_2$ | **Non-Regeneratable / Unavailable** | Requires raw `1 s` monitor numeric exports (`O2-INSP(%)`, `SpO2-O2(%)`, `CO2-ET(mmHg)`). Flagged in Table 2. |

---

## 3. Cohort Parity & Biological Sanity Notes

- **SPSS PPC Concordance**: Legacy `PPC` (from `preoperative_vs_protective.csv`: 50 PPC, 160 No PPC, 15 missing) matches the updated `mastersheet_spss_August2025` `Pulmonary_*` / `Pleural_*` derivation across **198/210** patients with non-missing PPC. Legacy `PPC` is retained for exact parity with published N = 225 analyses.
- **Stage 1 Biological Sanity Flags (`results/intermediate/cohort_biological_sanity.csv`)**:
  - `feature_age`: 1 patient recorded as `0.7` years (likely DOB/OR year entry error in source `Patient Info`).
  - `feature_FEV1`: 1 patient recorded as `204.0%` predicted.
  - `feature_FEV1FVC`: 9 patients > `110%` (up to `120.0%`), reflecting `% predicted` values in `Baseline CRF`.

---

## 4. Legacy Upstream Bugs Identified and Fixed

| ID | Original Location | Issue | Fix Applied |
| --- | --- | --- | --- |
| **VLS-01** | `adherence_proportion.py:76` | Checked `PEEP-POS(cmH2O) >= TV_number` (comparing PEEP against `TV_number = 8` instead of `5 cmH2O`!). | Fixed `PROTECTIVE_THRESHOLDS["peep_cmh2o"] = 5.0` in `helpers.py`; preserved `data/combined_data.csv` `label_prop_PEEP` (already computed with `5` in `GLM_setup.py`). |
| **VLS-02** | `GLM_setup.py:219-220` | Assigned scalar `np.nanmedian(...)` to `subject_data['VCV-drivingP']` and `VCV-PPlat`, turning per-second adherence into an all-0 or all-1 step function. | Documented and fixed in `helpers.py` waveform documentation/notes (`discontinuous_pplat_and_pcv` preserved for future raw-wave reruns). |
| **VLS-03** | `basic_characteristics.py:175` | Exported `outputs/anesthesia_names.csv` containing clinician names and OR dates; `preoperative_vs_protective.csv` also retained `Anesthesiologist`. | Removed `anesthesia_names.csv` export entirely; redacted `Anesthesiologist` and `Anesthesiologist_NCases` in Stage 0 (`00_build_combined_data.py`). |
| **VLS-04** | `basic_characteristics.py:55` | `np.round(np.nanquantile(value, 0.25))` omitted `, 1` decimal argument on Q1 while rounding median & Q3 to 1 decimal. | Fixed in `helpers.py::format_median_iqr()` with uniform decimal precision. |
| **VLS-05** | `glm_interaction.R:112, 134, 152` | Two blocks overwrote `outputs/glm_medians_interaction.csv` and `outputs/glm_proportions_interaction.csv`, and the final model referenced nonexistent column `label__PIP`. | Replaced with `04_glm_adherence_and_outcomes.R` naming each model explicitly and fixing `label_prop_PIP` / `label_med_PIP`. |
| **VLS-06** | `glm_outcomes.R:183` | `create_violin_plot()` called `data %>% drop_na()` across all 22 columns, dropping ~50 patients with missing DLCO/PFTs from plots while Wilcoxon tests used all ~200 patients. | Fixed in `utils.R::create_ppc_violin_plot()` to drop NAs strictly on `PPC` and the plotted `yvar`. |
| **VLS-07** | `summary_histogram.py:137` | Ran `ttest_ind(test_df['hypoxemia'], test_df['vt'])` comparing binary indicator against continuous $V_T$ instead of splitting `vt` by `hypoxemia`. | Replaced legacy script and noted the bug in audit log. |
| **VLS-08** | `utils/import_crf.py:34-47` | Mutated `Baseline CRF` PFT booleans in place with chained indexing (`SettingWithCopyWarning`) and divided age by `365`. | Replaced with clean non-mutating `helpers.py::classify_pft_patterns()` preserving `NaN`s. |
| **VLS-09** | `univariate_comparisons.ipynb` | Used unadjusted default `multipletests` (Holm-Sidak) without reporting BH-FDR `q`-values or nonparametric effect sizes. | `03_univariate_and_sex_tv.ipynb` reports `p_raw`, `p_holm_sidak`, `q_fdr_bh`, Mann-Whitney U, and Cliff's $\delta$. |
| **VLS-10** | `basic_characteristics.py` / `glm_outcomes.R` | Copied `pval_helper` across multiple files and wrote mixed-format CSVs without Word/Markdown separation. | Consolidated helpers into root `helpers.py` and `utils.R`; separated `results/intermediate/` from label-free `results/final/`. |
