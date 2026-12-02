# AGENTS.md — Wilson (2017) + Numbered Flat-Script Clinical Research & Blue-Edit Manuscript Guide

> Any coding agent or collaborator working in `ventilation_lung_surgery_legacy` MUST follow this specification automatically without waiting for extra prompting.

---

## 1. Core Design Philosophy

This architecture combines three complementary scientific computing standards with a reproducible Word manuscript synchronization contract:
- **Wilson et al. (2017)**, *Good Enough Practices in Scientific Computing* (*PLOS Computational Biology*): keep projects flat, self-contained, and approachable for clinical researchers; separate raw data from derived results; use single-source-of-truth helpers; pin dependencies; and write automated verification tests.
- **Noble (2009)**, *A Quick Guide to Organizing Computational Biology Projects*: keep directory depth shallow, separate immutable inputs (`data/`) from reproducible outputs (`results/`), and make every run deterministic.
- **Project TIER 4.0**: map scripts 1-to-1 to manuscript deliverables so any reviewer or co-author can trace every table, figure, and statistic directly from a numbered file.

### Architectural Rules
1. **Numbered Flat Root (`00_`..`09b_`)**: Analysis stages live as flat, top-to-bottom numbered scripts and notebooks at the repository root, mapped 1-to-1 to manuscript tables, figures, and reviewer artifacts:
   - `00_build_combined_data.py` — Stage 0 PHI-safe redaction and reconstruction of de-identified `data/combined_data.csv` (N = 225) and `data/vent_parameters_summary.csv` (N = 260) from local raw exports (`data/raw/`), stripping `Unnamed: 0`, `Anesthesiologist`, `Anesthesiologist_NCases`, calendar dates, and clinical notes while enforcing `assert_no_phi_columns()`, `assert_no_long_freetext()`, and offline `assert_shush_clean()`.
   - `01_build_cohort.ipynb` — Cohort ingestion, biological sanity bounds audit, missingness summary, and `combined_data` vs `vent_parameters_summary` overlap audit (`results/intermediate/`).
   - `02_table1_characteristics.py` — **Table 1** (baseline characteristics stratified by PPC), **Table 2** (intraoperative ventilation summary & adherence, explicitly flagging non-regeneratable raw-waveform metrics), and **Figure 1** ventilation distributions.
   - `02b_format_table1.py` — Formats Table 1 and Table 2 into label-free `results/final/*.{md,docx}`.
   - `03_univariate_and_sex_tv.ipynb` — **Table 3** (univariate associations with Holm-Sidak and BH-FDR q-values, plus explicit unavailable VCV waveform rows), **Supplemental 1** (sex and obesity $V_T/\text{PBW}$ vs $V_T/\text{ABW}$), **Figure 2**, and **Figure 3**.
   - `03b_format_table3.py` — Formats Table 3 and Supplemental 1 into label-free `results/final/*.{md,docx}`.
   - `04_glm_adherence_and_outcomes.R` — **Table 4** multivariable linear adherence models, **Table 5** unadjusted & multivariable adjusted PPC binomial GLMs, **Supplemental 2** interaction/sensitivity GLMs, and **Figure 4** PPC violin/dotplot panels.
   - `04b_format_table4.py` — Formats Table 4, Table 5, and Supplemental 2 into label-free `results/final/*.{md,docx}`.
   - `08_generate_summary_report.py` — Automated verification & reviewer-traceability PDF builder producing `results/final/summary_report.pdf`.
   - `09_sync_manuscript_word.py` *(when a Word manuscript is present)* — Programmatic `.docx` ↔ Markdown exporter and `#0066CC` blue-edit synchronizer in `manuscripts_word/`.
   - `09b_build_manuscript_included.py` — Journal-submission packager producing `results/final/manuscript_included/` (`figures/`, `tables/`, `Figure_and_Table_Legends.docx`) from `manuscripts_word/` (read-only), exiting cleanly when no Word manuscript is present.
2. **Single-File Shared Helpers (`helpers.py`, `utils.R`)**:
   - Put shared Python constants, PHI/shush wrappers, clinical derivations, statistical tests, table builders, and preserved raw-waveform processing functions in `helpers.py` at the repo root.
   - Put shared R GLM reporting, formatting, and plotting helpers in `utils.R` at the repo root.
   - **No deep OOP or multi-level package nesting**: do NOT create `src/` or deep package hierarchies. Keep `utils/` strictly for the vendored offline `shush` scanner (`utils/shush_vendor.py`, `utils/shush_audit.py`, `utils/SHUSH_LICENSE.txt`).
   - **Zero helper duplication**: never copy-paste helper functions across notebooks or R scripts; always import from `helpers.py` or `source("utils.R")`.
3. **Top-to-Bottom Execution Guarantee**:
   - Every `.ipynb`, `.py`, and `.R` file must run cleanly from top to bottom in a fresh kernel/session (`nbconvert --execute` or `Rscript`).
   - Never mutate input DataFrames in place; never depend on interactive kernel state.

---

## 2. Exact Directory Layout

```text
ventilation_lung_surgery_legacy/
├── README.md                          <- Scientific project overview (Daniel E. Cook template + badges)
├── AGENTS.md                          <- This style guide & agent trust contract
├── .gitignore                         <- PHI, raw data, manuscripts, intermediates, and cache exclusions
├── requirements.txt                   <- Exact pinned Python dependencies (`==`)
├── environment_py.yml                 <- Conda specification for Python env (`ventilation_py`)
├── environment_r.yml                  <- Conda specification for R env (`ventilation_r`)
├── helpers.py                         <- Single-file shared Python utilities + preserved waveform functions
├── utils.R                            <- Single-file shared R utilities (clean rectangular outputs)
├── utils/                             <- Vendored offline `shush` PII/secret scanner (MIT)
│   ├── __init__.py
│   ├── shush_vendor.py                <- 89 regex PII/secret detectors (100% offline)
│   ├── shush_audit.py                 <- `python -m utils.shush_audit` fail-closed CLI + `assert_shush_clean()`
│   └── SHUSH_LICENSE.txt              <- `shush` MIT license
├── 00_build_combined_data.py          <- Stage 0: PHI redaction, allowlisting & de-identified CSV build
├── 01_build_cohort.ipynb              <- Stage 1: Cohort ingestion, sanity checks & overlap audit
├── 02_table1_characteristics.py       <- Stage 2: Table 1, Table 2 & Figure 1
├── 02b_format_table1.py               <- Stage 2b: Label-free Table 1 & Table 2 (.md / .docx)
├── 03_univariate_and_sex_tv.ipynb     <- Stage 3: Univariate associations, sex/obesity TV & Figures 2-3
├── 03b_format_table3.py               <- Stage 3b: Label-free Table 3 & Supplemental 1 (.md / .docx)
├── 04_glm_adherence_and_outcomes.R    <- Stage 4: Linear adherence, PPC GLMs, interactions & Figure 4
├── 04b_format_table4.py               <- Stage 4b: Label-free Table 4, Table 5 & Supp. 2 (.md / .docx)
├── 08_generate_summary_report.py      <- Stage 8: Reviewer-traceable `results/final/summary_report.pdf`
├── 09b_build_manuscript_included.py   <- Stage 9b: Journal submission bundle packager
├── data/
│   ├── raw/                           <- Restricted raw clinical files (NEVER read/commit; README.md only)
│   ├── combined_data.csv              <- De-identified study cohort table (N = 225)
│   └── vent_parameters_summary.csv    <- De-identified ventilation histogram table (N = 260)
├── manuscripts_word/                  <- Author `.docx` manuscripts (read-only) & `#0066CC` blue-edit copies
├── results/
│   ├── intermediate/                  <- Primary analytical CSVs and `stage0_parity_and_audit.json`
│   └── final/                         <- Label-free `.md`/`.docx` tables, `.png`/`.pdf` figures, `summary_report.pdf` (NO CSVs)
├── docs/
│   └── audit.md                       <- PHI audit, non-regeneratable inventory & bug-fix audit trail
└── tests/                             <- Automated `pytest` verification suite
```

---

## 3. Strict Separation: `results/intermediate/` vs `results/final/`

| Directory | Purpose | Rules |
| --- | --- | --- |
| `results/intermediate/` | All raw analytical CSVs and audit JSON summaries. | Safe to overwrite during runs; **never** cite directly in manuscript text without formatting/promotion via `02b_`..`04b_` to `final/`. |
| `results/final/` | Strictly publication-ready deliverables (**zero CSVs**): formatted `.md`/`.docx` tables, publication figures (`.png`/`.pdf`), and `summary_report.pdf`. | Must be deterministically regenerated by `02_`..`08_`; every formatted `.md`/`.docx` table in `final/` must have **zero embedded title or caption paragraphs** (`include_title=False`, `include_caption=False`); event counts use **0-decimal `%`** (e.g., `50/210 (24%)`); every artifact traces 1-to-1 to a numbered script/notebook. |

---

## 4. Word Manuscript Synchronization & Blue-Edit Contract (`#0066CC`)

- Always treat author-supplied `.docx` files as **read-only inputs** and write AI-proposed revisions to `* - BLUE EDITS.docx` with `#0066CC` insertions/replacements and `#0066CC` strikethrough deletions (`docs/BLUE_EDIT_TOOLKIT.md`).
- Generate `results/final/manuscript_included/` via `09b_build_manuscript_included.py` whenever a manual Word manuscript is placed at `manuscripts_word/manuscript_final.docx`.

---

## 5. Scientific `README.md` Standard

- Follow Daniel E. Cook's Scientific README structure with static `shields.io` badges (`style=flat-square`), scientific overview, `## Data` & **Data Contact** (including secondary contact and expiration date `YYYYMMDD`), `## Getting Started` & `### Requirements`, `## Publications`, `## Contributing`, `## Notes`, `## Authors`, `## License`, and `## Acknowledgments`.
- **Strict Audience Separation**: Never leak internal architecture or agent-governance jargon (`"flat repo"`, `"Wilson (2017)"`, `"Noble (2009)"`, `"Project TIER 4.0"`, `"no OOP"`, `"single-file helpers"`) into `README.md`.

---

## 6. "Automatically Trusted to Agents" Guardrails

1. **Dependency Pinning**: Keep `requirements.txt` (`==`), `environment_py.yml`, and `environment_r.yml` synchronized with exact verified versions; vendor offline `shush` in `utils/`.
2. **Automated `pytest` Suite (`tests/`)**: Run `pytest -v` after any edit and require 100% pass rate (zero failures, zero skipped or relaxed assertions). Fix warnings cleanly rather than silencing them globally.
3. **Data Privacy & PHI Protection**:
   - **NEVER** read, inspect, print, copy, or commit anything in `data/raw/` (except `data/raw/README.md`).
   - Run `python -m utils.shush_audit data/combined_data.csv data/vent_parameters_summary.csv results/intermediate/ --ext .csv .json` and require **exit code `0` (zero findings)** before committing or sharing derived tables/reports.
4. **Statistical & Modeling Hygiene**: Fix `RANDOM_STATE = 42`, preserve `NaN` missingness cleanly, report Holm-Sidak and Benjamini-Hochberg FDR `q-values` for multi-endpoint univariate tests, and report exact `N` and `events` per model.
5. **Code-to-Reviewer Traceability**: Keep `08_generate_summary_report.py` (`results/final/summary_report.pdf`) and `docs/audit.md` synchronized with exact file paths, symbols, and line ranges.
