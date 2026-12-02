"""Privacy, .gitignore, Stage 0 redaction, and offline `shush` audit tests."""

from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys

import pandas as pd
import pytest

from helpers import (
    COMBINED_DATA_PATH,
    REPO_ROOT,
    RESULTS_INTERMEDIATE_DIR,
    VENT_SUMMARY_PATH,
    assert_no_long_freetext,
    assert_no_phi_columns,
    assert_shush_clean,
)


def test_gitignore_blocks_phi_and_intermediates() -> None:
    gi = (REPO_ROOT / ".gitignore").read_text(encoding="utf-8")
    for pattern in (
        "data/",
        "data/raw/*",
        "!data/raw/README.md",
        "manuscripts_word/",
        "results/intermediate/",
        "results/final/manuscript_included/",
        "09_sync_manuscript_word.py",
        "*:Zone.Identifier",
    ):
        assert pattern in gi, f"Missing {pattern!r} in .gitignore"


def test_combined_and_vent_csvs_clean_and_redacted() -> None:
    comb = pd.read_csv(COMBINED_DATA_PATH, low_memory=False)
    vent = pd.read_csv(VENT_SUMMARY_PATH, low_memory=False)

    assert len(comb) == 225
    assert len(vent) == 260

    for forbidden in ("Anesthesiologist", "Anesthesiologist_NCases", "Unnamed: 0", "DOB", "OR Date", "Notes"):
        assert forbidden not in comb.columns
        assert forbidden not in vent.columns

    assert_no_phi_columns(comb, allow_dates=False)
    assert_no_long_freetext(comb, max_words=50)
    assert_shush_clean(comb)

    assert_no_phi_columns(vent, allow_dates=False)
    assert_no_long_freetext(vent, max_words=50)
    assert_shush_clean(vent)


def test_stage0_audit_json_and_cli_shush_exit_zero() -> None:
    audit = json.loads((RESULTS_INTERMEDIATE_DIR / "stage0_parity_and_audit.json").read_text(encoding="utf-8"))
    assert audit["n_cohort"] == 225
    assert audit["shush_findings_combined"] == 0
    assert audit["shush_findings_vent"] == 0
    assert "Anesthesiologist" in audit["redacted_columns_dropped"]

    proc = subprocess.run(
        [
            sys.executable,
            "-m",
            "utils.shush_audit",
            str(COMBINED_DATA_PATH),
            str(VENT_SUMMARY_PATH),
            str(RESULTS_INTERMEDIATE_DIR),
            "--ext",
            ".csv",
            ".json",
        ],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, f"shush_audit failed:\n{proc.stdout}\n{proc.stderr}"


def test_phi_guardrails_fail_closed_on_synthetic_leaks() -> None:
    bad_col_df = pd.DataFrame({"Patient #": [1], "Anesthesiologist": ["Dr. Smith"]})
    with pytest.raises(ValueError):
        assert_no_phi_columns(bad_col_df)

    bad_email_df = pd.DataFrame({"Patient #": [1], "contact": ["patient@example.org"]})
    with pytest.raises(ValueError):
        assert_shush_clean(bad_email_df)

    long_text_df = pd.DataFrame({"Patient #": [1], "text": [" ".join(["word"] * 55)]})
    with pytest.raises(ValueError):
        assert_no_long_freetext(long_text_df, max_words=50)
