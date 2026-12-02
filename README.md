# Variation in and Deviation from Protective Ventilation During Lung Surgery

![Python 3.11](https://img.shields.io/badge/Python-3.11.18-3776AB?style=flat-square&logo=python&logoColor=white)
![R 4.5](https://img.shields.io/badge/R-4.5.3-276DC3?style=flat-square&logo=r&logoColor=white)
![Conda](https://img.shields.io/badge/Environment-Conda-44A833?style=flat-square&logo=anaconda&logoColor=white)
![REB Approved](https://img.shields.io/badge/REB-H2018%3A334%20%28HS22088%29-0066CC?style=flat-square)
![Published](https://img.shields.io/badge/JTCVS%20Techniques-2026%3B35%3A102134-1F4E78?style=flat-square)

Intraoperative lung-protective ventilation during one-lung ventilation (OLV) aims to limit volutrauma, atelectrauma, and barotrauma to reduce postoperative pulmonary complications (PPCs) after lung resection. This repository holds the statistical analysis pipeline for a prospective observational cohort study at Health Sciences Centre (Winnipeg, MB, Canada; prospective cohort window December 2018 – December 2022; included surgeries April 2019 – March 2022), capturing real-time intraoperative ventilator parameters via **iXTrend** monitoring software and grading complications prospectively using the validated **Ottawa Thoracic Morbidity and Mortality (TM&M)** classification system (Clavien-Dindo–based).

The analysis evaluates adherence to protective OLV targets ($V_T \le 5\text{ mL/kg}$ predicted body weight [PBW], $\text{PEEP} \ge 5\text{ cmH}_2\text{O}$, plateau pressure $\le 25\text{ cmH}_2\text{O}$, driving pressure $\le 15\text{ cmH}_2\text{O}$, and peak inspiratory pressure [$\text{PIP}$] $\le 25\text{ cmH}_2\text{O}$), preoperative predictors of intraoperative ventilation settings, and multivariable associations with PPCs. In the published cohort ($N = 225$), median $V_T$, PEEP, PIP, plateau pressure, and driving pressure were $6.4\text{ mL/kg}$, $5\text{ cmH}_2\text{O}$, $23\text{ cmH}_2\text{O}$, $15.3\text{ cmH}_2\text{O}$, and $9.5\text{ cmH}_2\text{O}$, respectively; an increased proportion of OLV time with $\text{PIP} > 25\text{ cmH}_2\text{O}$ (adjusted OR 3.62, 95% CI 1.15–12.03, $P = 0.0302$) and longer OLV duration (adjusted OR 3.44, 95% CI 1.88–6.65, $P = 0.00011$) were independently associated with PPCs.

> **Code Provenance:** The initial statistical analysis and high-resolution ventilator signal processing were created manually by the study team. The current standardized pipeline and automated test suite were refactored concordantly with an AI coding assistant. It may contain errors.

## Data

Between December 2018 and December 2022, **382** consecutive adult patients undergoing thoracic surgery requiring OLV were prospectively enrolled (366 for suspected lung cancer and 16 diagnostic wedge resections for interstitial lung disease; exclusions: age $< 18$ years, intraoperative bleeding with estimated blood loss $> 150\text{ mL}$ or blood transfusion, or inability to provide informed consent). Intraoperative ventilation settings were chosen per individual clinical judgment across **46** anesthesiologists without a standardized institutional protocol. Complete ventilatory monitor data were available for **225** eligible patients (`data/combined_data.csv`; most missing ventilatory data occurred during acute phases of COVID-19). Of these 225 patients, **210** have adjudicated PPC status (**50/210 [24%]** PPC events; 15 missing due to data-entry delays), **155** have complete covariates for multivariable PPC logistic regression, and **43** received predominantly volume-controlled ventilation (VCV) meeting waveform criteria for estimated plateau and driving pressures (default 10% end-inspiratory pause, 50 Hz Savitzky-Golay filtered tracings).

A companion precomputed ventilator histogram summary (`data/vent_parameters_summary.csv`, **N = 260**) provides per-patient medians and 0.25-unit bin distributions for PIP, PEEP, and $V_T/\text{PBW}$ (**194** patients overlapping with the N = 225 cohort, 31 in N = 225 only, and 66 in N = 260 only). All clinical source files (`data/`), intermediate analytical tables (`results/intermediate/`), and unpublished manuscript drafts (`manuscripts_word/`) fall under University of Manitoba Research Ethics Board approval `H2018:334 (HS22088)` and are **excluded from version control via `.gitignore`**. Clinician names (`Anesthesiologist`, `Anesthesiologist_NCases`), calendar dates, and clinical free-text notes are stripped in Stage 0 (`00_build_combined_data.py`), and all derived tables pass automated offline PII/secret scanning (`python -m utils.shush_audit`).

### Non-Regeneratable Ventilation Parameters (Raw iXTrend Monitor Recordings Excluded)

Because raw high-resolution Datex-Ohmeda / iXTrend numeric (`1 Hz`) and waveform (`50 Hz`) recordings are excluded from this repository for data governance and storage reasons, ventilation parameters fall into three provenance tiers:

| Tier | Parameters | Source & Status |
| --- | --- | --- |
| **Directly Regeneratable / Available** | Median $V_T/\text{PBW}$, median PEEP, median PIP, non-protective time proportions ($V_T > 5\text{ mL/kg}$ PBW, $\text{PEEP} < 5\text{ cmH}_2\text{O}$, $\text{PIP} > 25\text{ cmH}_2\text{O}$), OLV duration, PBW, $V_T/\text{ABW}$ (reconstructed algebraically from $V_T/\text{PBW} \times \text{PBW} / \text{Weight}$), and PFT classifications | `data/combined_data.csv` (N = 225) + de-identified master clinical sheets |
| **Preserved Precomputed Summaries (Not Regeneratable from Raw Waves)** | Patient-level histogram distributions (`PIP_bin_*`, `PEEP_bin_*`, `TV_bin_*`), $V_T \le 8\text{ mL/kg}$ PBW adherence, and zero-PEEP exposure ($\text{PEEP} \le 0\text{ cmH}_2\text{O}$) | `data/vent_parameters_summary.csv` (N = 260; N = 194 overlap with N = 225) |
| **Unavailable / Non-Regeneratable** | Published Table 2 sub-cutoffs for $V_T \le 6\text{ mL/kg}$ (25.7% at $>75\%$ OLV) and $V_T \le 8\text{ mL/kg}$ ($n = 214$, 75.7% at $>75\%$ OLV), breath-by-breath VCV vs PCV mode classification (`is_pcv`), VCV plateau pressure ($n = 43$, median $15.3\text{ cmH}_2\text{O}$), VCV driving pressure ($n = 43$, median $9.5\text{ cmH}_2\text{O}$), $\text{FiO}_2$ (median 72%), $\text{SpO}_2$ hypoxemia ($<90\%$ for $>60\text{ s}$ in 28%, median 208.5 s), and $\text{ET-CO}_2$ | **Excluded** (8 VCV univariate comparisons and raw vital-sign histograms in Appendix Figure E1 cannot be regenerated without raw iXTrend files; signal-processing routines remain preserved in `helpers.py`) |

**Data Contact**

- **Corresponding Author:** Biniam Kidane, MD, MSc (`bkidane@hsc.mb.ca`; `b.kidane@alumni.utoronto.ca`), Health Sciences Centre, University of Manitoba, GE-611, 820 Sherbrook St, Winnipeg, MB R3A 1R9, Canada.
- **Secondary Contact:** Matthew C. So, MD (`som1@myumanitoba.ca`), Department of Radiology, Rady Faculty of Health Sciences, University of Manitoba.
- **Data Archiving / Deletion Expiration Date:** `YYYYMMDD` *(update to match active REB retention schedule)*.

## Getting Started

Run the numbered analysis pipeline sequentially from Stage 0 PHI redaction/reconstruction through publication table formatting and summary PDF generation:

| Stage | Entrypoint | Output |
| --- | --- | --- |
| PHI redaction & cohort assembly | `00_build_combined_data.py` | De-identified `data/combined_data.csv` (N = 225), `data/vent_parameters_summary.csv` (N = 260), and `results/intermediate/stage0_parity_and_audit.json` |
| Sanity checks & overlap audit | `01_build_cohort.ipynb` | `results/intermediate/cohort_clean.csv`, missingness, biological bounds, and N = 194 overlap audit |
| Baseline characteristics & adherence | `02_table1_characteristics.py`, `02b_format_table1.py` | Table 1, Table 2 (`.md`, `.docx`), and Figure 1 (`results/final/`) |
| Univariate & sex/obesity $V_T$ | `03_univariate_and_sex_tv.ipynb`, `03b_format_table3.py` | Table 3, Supplemental 1 (`.md`, `.docx`), Figures 2 and 3 (`results/final/`) |
| Adherence LMs & PPC outcome GLMs | `04_glm_adherence_and_outcomes.R`, `04b_format_table4.py` | Table 4, Table 5, Supplemental 2 (`.md`, `.docx`), and Figure 4 (`results/final/`) |
| Verification & traceability report | `08_generate_summary_report.py` | `results/final/summary_report.pdf` |
| Submission bundle packager | `09b_build_manuscript_included.py` | Standalone submission tables/figures in `results/final/manuscript_included/` (when `manuscripts_word/manuscript_final.docx` is present) |

Execute the workflow and verification tests from the repository root:

```bash
python 00_build_combined_data.py
python -m utils.shush_audit data/combined_data.csv data/vent_parameters_summary.csv results/intermediate/ --ext .csv .json
jupyter nbconvert --to notebook --execute --inplace 01_build_cohort.ipynb
python 02_table1_characteristics.py && python 02b_format_table1.py
jupyter nbconvert --to notebook --execute --inplace 03_univariate_and_sex_tv.ipynb
python 03b_format_table3.py
Rscript --vanilla 04_glm_adherence_and_outcomes.R
python 04b_format_table4.py
python 08_generate_summary_report.py
pytest -v
```

### Requirements

Pinned Python and R specifications are provided in `requirements.txt`, `environment_py.yml`, and `environment_r.yml`:

```bash
conda env create -f environment_py.yml
conda env create -f environment_r.yml
```

## Publications

- **Primary Publication:** So MC, Machado de Souza C, Buduhan G, Srinathan SK, Tan L, Kidane B. Variation in and deviation from protective ventilation during lung surgery. *JTCVS Techniques*. 2026;35:102134. https://doi.org/10.1016/j.xjtc.2025.10.010 *(published February 2026; open access CC BY 4.0; local PDF at `manuscripts_pdf/PIIS2666250725004699.pdf`)*.

## Contributing

Report statistical questions, data discrepancies, or bugs through GitHub issues or pull requests. Before opening a pull request, run `pytest -v` and `python -m utils.shush_audit`, verify no clinical files under `data/` appear in `git status`, and consult [`AGENTS.md`](AGENTS.md) for project conventions.

## Notes

- **Missing Outcome & Covariate Completeness:** Of N = 225 patients with intraoperative ventilator data, 15 lack adjudicated PPC status (n = 210 evaluated for PPC: 50 PPC, 160 No PPC), and complete-case multivariable PPC GLMs evaluate n = 155 patients (41 PPC events) primarily due to missing preoperative DLCO and spirometry.
- **Methodological Limitations (Published):** The default 10% end-inspiratory pause in VCV mode may not allow full alveolar pressure equilibration, potentially overestimating true plateau pressure and influencing estimated driving pressure; this is a single-center cohort with relatively high obesity prevalence; and multivariable models did not adjust for individual provider effects across 46 anesthesiologists.
- **Source Data Sanity Findings:** Stage 1 retains 1 patient with recorded age 0.7 years, 1 patient with $\text{FEV}_1 = 204\%$ predicted, and 9 patients with $\text{FEV}_1/\text{FVC} > 110\%$ (recorded as percent-of-predicted rather than raw ratio) to preserve exact parity with the primary cohort.
- **Outcome Adjudication Concordance:** Legacy PPC coding in `preoperative_vs_protective.csv` agrees with the August 2025 SPSS complication export across 198/210 patients with non-missing status.

## Authors

- **Matthew C. So, MD**: Department of Radiology, Rady Faculty of Health Sciences, University of Manitoba, Winnipeg, MB, Canada
- **Camila Machado de Souza, MD, PhD**: Department of Anesthesiology, Pain and Perioperative Medicine, University of Manitoba, Winnipeg, MB, Canada
- **Gordon Buduhan, MD, MSc**: Section of Thoracic Surgery, Rady Faculty of Health Sciences, University of Manitoba, Winnipeg, MB, Canada
- **Sadeesh K. Srinathan, MD, MSc**: Section of Thoracic Surgery, Rady Faculty of Health Sciences, University of Manitoba, Winnipeg, MB, Canada
- **Lawrence Tan, MDCM**: Section of Thoracic Surgery, Rady Faculty of Health Sciences, University of Manitoba, Winnipeg, MB, Canada
- **Biniam Kidane, MD, MSc**: Section of Thoracic Surgery, Rady Faculty of Health Sciences; Department of Physiology & Pathophysiology; Department of Biomedical Engineering, University of Manitoba; and CancerCare Manitoba Research Institute, Winnipeg, MB, Canada

## License

The published *JTCVS Techniques* article is open access under the CC BY 4.0 license; all repository code rights stay with the authors pending explicit permission from the corresponding author before reusing or redistributing derived outputs.

## Acknowledgments

Supported by the **Research Manitoba New Investigator Grant (50183)** and **Department of Surgery GFT research grants**, under University of Manitoba Research Ethics Board approval `H2018:334 (HS22088)` (initially approved September 17, 2018 and renewed annually, with written informed consent obtained from all participants). We thank the **Department of Anesthesiology, Pain and Perioperative Medicine at the University of Manitoba** and the 46 members who supported intraoperative monitoring.
