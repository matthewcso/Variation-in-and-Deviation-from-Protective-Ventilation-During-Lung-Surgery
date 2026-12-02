#!/usr/bin/env python3
"""Stage 2b — Format manuscript Table 1 and Table 2 into label-free `.md` and `.docx` deliverables."""

from __future__ import annotations

import pandas as pd

from helpers import RESULTS_FINAL_DIR, RESULTS_INTERMEDIATE_DIR, write_publication_table


def main() -> None:
    t1 = pd.read_csv(
        RESULTS_INTERMEDIATE_DIR / "table1_baseline_characteristics.csv",
        dtype=str,
        keep_default_na=False,
    )
    t2 = pd.read_csv(
        RESULTS_INTERMEDIATE_DIR / "table2_ventilation_summary_and_adherence.csv",
        dtype=str,
        keep_default_na=False,
    )

    t1_display = t1.rename(columns={"p_value": "p"})
    write_publication_table(
        t1_display,
        "table1_baseline_characteristics",
        out_dir=RESULTS_FINAL_DIR,
        bold_cols=("Characteristic",),
        col_widths_inches=(2.1, 1.15, 1.15, 1.05, 0.55, 0.5),
    )

    write_publication_table(
        t2,
        "table2_ventilation_summary_and_adherence",
        out_dir=RESULTS_FINAL_DIR,
        bold_cols=("Parameter",),
        col_widths_inches=(1.55, 0.35, 0.85, 0.9, 0.75, 0.75, 0.75, 1.1),
    )
    print(f"Formatted Table 1 and Table 2 in {RESULTS_FINAL_DIR}")


if __name__ == "__main__":
    main()
