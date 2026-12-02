# Converting a Noncompliant Research Repo into a Compliant One

Use this 5-phase playbook to migrate an ad-hoc clinical/computational research repository (scattered notebooks, `src/` packages, hardcoded numbers in Word, unpinned dependencies, potential leakage) into a Wilson (2017) + Numbered Flat-Script compliant repository with seamless Word blue-edit synchronization.

---

## Phase 0: Safety, PHI & Baseline Audit
1. **Quarantine raw data**: Move all raw clinical spreadsheets, PHI, and imaging files into `data/raw/`. Add `data/raw/*` (except `data/raw/README.md`), `*.joblib`, `*.rds`, `*:Zone.Identifier`, and `~$*.docx` to `.gitignore`.
2. **Audit git history**: Verify zero PHI was ever committed; if found, purge before continuing.
3. **Freeze the original Word manuscript**: Move the author's current Word manuscript(s) into `manuscripts_word/` and record their MD5/SHA256 checksums. Never edit those files in place.
4. **Pin environments**: Export exact working versions to `requirements.txt` (`==`), `environment_py.yml`, and `environment_r.yml`.

---

## Phase 1: Flatten & Number the Pipeline (`00_`..`09b_`)
1. **Collapse deep nesting**: Remove `src/`, `lib/`, or multi-file package trees. Move reusable Python functions into a single root `helpers.py` and reusable R functions into a single root `utils.R`.
2. **Eliminate copy-pasted helpers**: Grep all scripts/notebooks for duplicated functions (`impute_*`, `fit_glm`, `plot_*`, etc.) and replace them with imports from `helpers.py` or `source("utils.R")`.
3. **Map scripts 1-to-1 to manuscript deliverables**:
   - `00_build_combined_data.py`: Reproducible, PHI-safe upstream Excel/REDCap reconstruction into de-identified `data/combined_data.csv` (plus de-identified day intervals) with runtime `assert_no_phi_columns()` check and parity verification.
   - `01_build_cohort.ipynb`: Data loading, column whitespace stripping, ghost-row removal, biological sanity checks.
   - `02_table1_and_prisma.R` + `02b_format_table1.py`: Baseline Table 1 + PRISMA flow diagram (`Figure 1`).
   - `03_table2_univariate.ipynb` + `03b_format_table2.py`: Univariate tests + Spearman heatmaps (`Figure 2`, `Supplemental 4`).
   - `04_table3_predict.ipynb` + `run_table3_predict.py` + `04b_format_table3.py`: Leak-free predictive modeling + `Supplemental 3` sensitivity comparison.
   - `05_table4_adjusted.R` + `05b_format_table4_and_supplementals.py`: Multivariable adjustment (`Supplemental 5`), residualization, and matched case-control (`Table 4`).
   - `08_generate_summary_report.py`: Reviewer-traceable `summary_report.pdf`.
   - `09_sync_manuscript_word.py`: Word ↔ Markdown ↔ `results/final/` synchronizer.
4. **Guarantee top-to-bottom execution**: Every `.ipynb` must pass `nbconvert --execute --inplace` in a fresh kernel; every `.py`/`.R` must run cleanly from CLI. On Windows, put `joblib` multiprocessing inside a `run_*.py` CLI entrypoint guarded by `if __name__ == "__main__":`.

---

## Phase 2: Separate `results/intermediate/` from `results/final/`
1. **Route raw outputs to `results/intermediate/`**: All `.csv`, `.joblib`, `.rds`, and audit files go here.
2. **Route only publication deliverables to `results/final/`**:
   - Zero CSVs in `results/final/`.
   - Every table exists as both `.md` (GitHub-Flavored Markdown) and `.docx` (Word-ready, with **zero embedded title/caption paragraphs** so it drops straight into Word).
   - Every event count uses 0-decimal `%` (`18/68 (26%)` or `50 (74%)`).
3. **Align numbering with the active manuscript**:
   - Number `figure1_...`, `figure2_...`, `table1`, `table2a_...`, `table2b_...`, `table3a_...`, `table3b_...`, `table4_...`, `supplemental1_...`..`supplementalN_...` to match the manuscript's actual order.
   - Rename any generated supplemental files not used in the manuscript to `supplemental<temp>_unused_<slug>.{md,docx}`.
   - Move superseded variants into `results/final/archive/`.

---

## Phase 3: Remediate Statistical & Modeling Leakage
1. **Wrap preprocessing in `Pipeline`**: Move scaling, encoding, and imputation inside scikit-learn `Pipeline` objects so nothing is fit on the full dataset prior to CV splitting.
2. **Enforce shuffled, stratified, deterministic CV**: Replace unshuffled `cv=5` with `StratifiedKFold(n_splits=5, shuffle=True, random_state=42)` and fix `RANDOM_STATE = 42` for all bootstraps and estimators.
3. **Fix ordinal encodings**: Replace alphabetical `LabelEncoder` on clinical categories with explicit monotonic ordering or `OneHotEncoder`.
4. **Add multiple-testing & common-cohort checks**: Report BH-FDR `q-values` alongside raw `p-values`; add a matched common-cohort evaluation alongside complete-case Table 3 runs.

---

## Phase 4: Establish Word Sync & Blue-Edit Workflow (`#0066CC`)
1. **Export baseline Markdown**: Run XML-aware `.docx` → `.md` export (resolving `<w:ins>` and `<w:del>`) on the V1 manuscript and reviewer response files.
2. **Create a blue-edit copy**: Write all manuscript updates to `<manuscript> - BLUE EDITS.docx` (never touch the original):
   - **Insertions / replacements**: `#0066CC` blue runs.
   - **Deletions**: `#0066CC` blue strikethrough runs (`w:strike`) kept inline.
   - **Tables**: Sync directly from `results/final/*.md` or `.docx`; mark changed/new cells in `#0066CC`.
   - **Figures & Legends**: Embed updated PNGs from `results/final/` and synchronize both inline and end-of-manuscript legends.
3. **Verify original immutability**: Confirm the original `.docx` MD5 hash is unchanged.
4. **Build `results/final/manuscript_included/` (`09b_build_manuscript_included.py`)**: Extract the user's exact table column headers, column ordering, row subsets, and figure/table legends from the manual manuscript (read-only) and import them into standalone journal-submission copies in `results/final/manuscript_included/{figures,tables}` (plus `Figure_and_Table_Legends.docx`).

---

## Phase 5: Lock in Automated Tests & Traceability
1. **Write `tests/` (`pytest`)**:
   - `test_helpers.py`: Schema cleaning, imputation bounds, missingness preservation, encoding.
   - `test_modeling_and_bootstrap.py`: Zero leakage, exact model counts, deterministic bootstrap, common-cohort parity.
   - `test_manuscript_tables.py`: Table schemas, 0-decimal `%`, bolding rules, zero title/caption paragraphs in `.docx`.
   - `test_outputs.py`: Zero CSVs in `final/`, all expected `final/` deliverables exist, `data/raw/` privacy & `.gitignore` checks.
   - `test_report.py`: `summary_report.pdf` builds and validates.
   - `test_manuscript_sync.py`: `.docx` → `.md` track-change resolution and blue-edit invariants.
2. **Update `08_generate_summary_report.py`**: Map every deliverable to exact script paths, symbols, and line numbers, and regenerate `results/final/summary_report.pdf`.
3. **Write a Scientific `README.md`**: Customize `README.template.md` following [Daniel E. Cook's Scientific README Guidelines](https://gist.github.com/danielecook/94272f387d3366070d2546e2eadefe57) with static `shields.io` badges (`style=flat-square`) under `# Title`, a crisp scientific overview + optional Code Provenance banner, `Data` & **Data Contact** (including a secondary/external contact and archiving/deletion expiration date `YYYYMMDD`), `Getting Started` & `Requirements`, `Publications`, `Notes`, `Authors`, `License`, and `Acknowledgments`. Enforce strict audience separation: keep `README.md` focused purely on the science, cohort, reproduction steps, and publication metadata; never leak internal repo-architecture or agent-governance jargon (`"flat repo"`, `"Wilson 2017"`, `"no OOP"`, `"single-file helpers"`) out of `AGENTS.md`.
