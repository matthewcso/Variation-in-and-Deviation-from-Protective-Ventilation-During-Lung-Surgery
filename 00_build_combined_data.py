#!/usr/bin/env python3
"""Stage 0 — Redact PHI, reconstruct de-identified `data/combined_data.csv`, and audit outputs.

Ingests:
  1. `data/raw/preoperative_vs_protective.csv` (N = 225) using a strict column allowlist
     that strips `Unnamed: 0`, `Anesthesiologist`, and `Anesthesiologist_NCases`.
  2. Allowlisted clinical columns from `data/raw/master_sheet_updated.xlsx` (indexed by
     `Patient #`, strictly discarding all names, initials, DOB, calendar dates, clinician
     names, steroid free text, and notes).
  3. `data/raw/vent_parameters_updated.csv` (N = 260) validated and exported to
     `data/vent_parameters_summary.csv`.

Enforces runtime `assert_no_phi_columns()`, `assert_no_long_freetext()`, and fail-closed
offline `assert_shush_clean()` on every emitted CSV before saving.

Usage
-----
    python 00_build_combined_data.py
    python 00_build_combined_data.py --output data/combined_data.csv --vent-output data/vent_parameters_summary.csv
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
from typing import Any

import numpy as np
import pandas as pd

from helpers import (
    COMBINED_DATA_PATH,
    RAW_DATA_DIR,
    RESULTS_INTERMEDIATE_DIR,
    VENT_SUMMARY_PATH,
    assert_no_long_freetext,
    assert_no_phi_columns,
    assert_shush_clean,
    classify_pft_patterns,
    compute_pbw,
    map_resection_group,
)

DEFAULT_PVP_CSV: Path = RAW_DATA_DIR / "preoperative_vs_protective.csv"
DEFAULT_MASTER_XLSX: Path = RAW_DATA_DIR / "master_sheet_updated.xlsx"
DEFAULT_VENT_CSV: Path = RAW_DATA_DIR / "vent_parameters_updated.csv"
DEFAULT_AUDIT_JSON: Path = RESULTS_INTERMEDIATE_DIR / "stage0_parity_and_audit.json"

PVP_ALLOWLIST_COLS: tuple[str, ...] = (
    "Patient #",
    "label_prop_Tv",
    "label_prop_PEEP",
    "label_prop_PIP",
    "label_med_Tv",
    "label_med_PEEP",
    "label_med_PIP",
    "feature_OLV_duration",
    "feature_BMI",
    "feature_female",
    "feature_age",
    "feature_FEV1",
    "feature_FVC",
    "feature_FEV1FVC",
    "feature_DLCO",
    "feature_obstructive",
    "feature_restrictive",
    "PPC",
    "feature_surg_type",
)

PVP_REDACTED_COLS: tuple[str, ...] = (
    "Unnamed: 0",
    "Anesthesiologist",
    "Anesthesiologist_NCases",
)


def _normalize_surgical_approach(raw_val: Any) -> str:
    """Map free-text `Type of Surgery` into clean categorical approach without retaining text."""
    if pd.isna(raw_val):
        return "Unspecified"
    low = str(raw_val).strip().lower()
    if "convert" in low:
        return "VATS converted to Open"
    if "open" in low or "thoracotomy" in low or "clamshell" in low:
        if "vats" in low or "vat " in low or "vtas" in low:
            return "VATS / Thoracotomy"
        return "Open"
    if "vats" in low or "vat " in low or "vtas" in low or "thorascop" in low or "thoracoscop" in low:
        return "VATS"
    return "Unspecified"


def _normalize_sublobar_subtype(raw_val: Any, surg_code: Any) -> str:
    """Categorize sublobar procedure subtype from `Type of Surgery` + resection code."""
    if pd.isna(surg_code) or str(surg_code).strip().upper() not in {"W", "N"}:
        return "Non-sublobar"
    if pd.isna(raw_val):
        return "Unspecified"
    low = str(raw_val).strip().lower()
    has_wedge = "wedge" in low or "wege" in low
    has_seg = "segment" in low
    if has_wedge and has_seg:
        return "Wedge + Segment"
    if has_seg:
        return "Segment"
    if has_wedge:
        return "Wedge"
    if str(surg_code).strip().upper() == "N":
        return "Biopsy / No resection"
    return "Other sublobar"


def _derive_ppc_from_spss(spss_df: pd.DataFrame) -> pd.Series:
    """Derive binary PPC across postoperative `Pulmonary_*` and `Pleural_*` columns."""
    pp_cols = [
        c
        for c in spss_df.columns
        if (str(c).startswith("Pulmonary_") or str(c).startswith("Pleural_"))
        and ("Emboli" not in str(c))
    ]
    if not pp_cols:
        return pd.Series(np.nan, index=spss_df.index, dtype=float)
    any_pp = pd.Series(False, index=spss_df.index)
    for col in pp_cols:
        ser = spss_df[col]
        num = pd.to_numeric(ser, errors="coerce")
        any_pp |= (num.notna() & (num != 0)) | (ser.notna() & num.isna())
    return any_pp.astype(float)


def _load_indexed_allowlisted(
    xlsx_path: Path,
    sheet_name: str,
    allow_cols: Sequence[str],
    *,
    id_col: str = "Patient #",
    target_pids: list[int],
) -> pd.DataFrame:
    """Read strictly allowlisted columns from an Excel sheet indexed by integer patient ID."""
    available = pd.read_excel(xlsx_path, sheet_name=sheet_name, nrows=0).columns.tolist()
    cols_to_read = [c for c in allow_cols if c in available]
    if id_col not in cols_to_read:
        raise KeyError(f"ID column {id_col!r} missing in {xlsx_path.name}[{sheet_name!r}].")
    df = pd.read_excel(xlsx_path, sheet_name=sheet_name, usecols=cols_to_read)
    pid_num = pd.to_numeric(df[id_col], errors="coerce")
    valid = pid_num.notna()
    out = df.loc[valid].copy()
    out.index = pid_num.loc[valid].astype(int)
    out.index.name = "pid"
    out = out[~out.index.duplicated(keep="first")]
    return out.reindex(target_pids)


def build_combined_data(
    pvp_csv: str | Path = DEFAULT_PVP_CSV,
    master_xlsx: str | Path = DEFAULT_MASTER_XLSX,
    vent_csv: str | Path = DEFAULT_VENT_CSV,
) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, Any]]:
    """Build PHI-free `combined_data.csv` (N=225) and `vent_parameters_summary.csv` (N=260)."""
    pvp_path = Path(pvp_csv)
    master_path = Path(master_xlsx)
    vent_path = Path(vent_csv)
    for p in (pvp_path, master_path, vent_path):
        if not p.exists():
            raise FileNotFoundError(f"Required Stage 0 input not found: {p}")

    raw_pvp_cols = pd.read_csv(pvp_path, nrows=0).columns.tolist()
    redacted_present = [c for c in PVP_REDACTED_COLS if c in raw_pvp_cols]

    pvp = pd.read_csv(pvp_path, usecols=list(PVP_ALLOWLIST_COLS), low_memory=False)
    pvp["Patient #"] = pd.to_numeric(pvp["Patient #"], errors="raise").astype(int)
    pvp = pvp.sort_values("Patient #").reset_index(drop=True)
    pids = pvp["Patient #"].tolist()

    # Ingest allowlisted clinical fields from local master Excel workbook
    bc = _load_indexed_allowlisted(
        master_path,
        "Baseline CRF",
        ["Patient #", "Sex  ", "Height (cm)", "Weight  (kg)", "BMI", "Smoking Status (Pack Years)", "FEV1 (%)", "DLCO (%)", "FVC (%)", "FEV1/FVC (%)"],
        target_pids=pids,
    )
    orc = _load_indexed_allowlisted(
        master_path,
        "OR CRF",
        ["Patient #", "Type of Surgery", "Amount of lung resected", "Ventilated Lung"],
        target_pids=pids,
    )
    pi = _load_indexed_allowlisted(
        master_path,
        "Patient Info",
        ["Patient #", "DOB                            DD/MM/YYYY", "Surgery            DD/MM/YYYY"],
        target_pids=pids,
    )
    spss_all_cols = pd.read_excel(master_path, sheet_name="mastersheet_spss_August2025", nrows=0).columns.tolist()
    spss_allow = ["Number"] + [
        c
        for c in spss_all_cols
        if (str(c).startswith("Pulmonary_") or str(c).startswith("Pleural_"))
        and ("Emboli" not in str(c))
    ]
    spss = _load_indexed_allowlisted(
        master_path,
        "mastersheet_spss_August2025",
        spss_allow,
        id_col="Number",
        target_pids=pids,
    )

    # Compute age in-memory strictly for parity audit; dates are NEVER attached to output
    dob = pd.to_datetime(pi["DOB                            DD/MM/YYYY"], errors="coerce")
    surg_dt = pd.to_datetime(pi["Surgery            DD/MM/YYYY"], errors="coerce")
    age_master = (surg_dt - dob).dt.days / 365.0
    age_master[age_master < 0] = np.nan

    # Smoking pack-years: handle 'significant' text safely and track count only
    raw_smoke = bc["Smoking Status (Pack Years)"]
    n_smoke_significant = int((raw_smoke.astype(str).str.strip().str.lower() == "significant").sum())
    pack_years = pd.to_numeric(raw_smoke, errors="coerce")

    height_cm = pd.to_numeric(bc["Height (cm)"], errors="coerce")
    weight_kg = pd.to_numeric(bc["Weight  (kg)"], errors="coerce")
    sex_clean = bc["Sex  "].astype(str).str.strip().str.upper()
    pbw_kg = compute_pbw(height_cm, sex_clean)

    fvc_pct = pd.to_numeric(bc["FVC (%)"], errors="coerce")
    fev1_fvc_pct = pd.to_numeric(bc["FEV1/FVC (%)"], errors="coerce")
    pft_flags = classify_pft_patterns(fvc_pct, fev1_fvc_pct)

    out = pvp.copy()
    out["PBW_kg"] = pbw_kg.to_numpy(dtype=float)
    out["Height_cm"] = height_cm.to_numpy(dtype=float)
    out["Weight_kg"] = weight_kg.to_numpy(dtype=float)
    out["Smoking_Pack_Years"] = pack_years.to_numpy(dtype=float)
    out["Ventilated_Lung"] = orc["Ventilated Lung"].astype(str).str.strip().replace({"nan": np.nan}).to_numpy()
    out["Surgical_Approach"] = [
        _normalize_surgical_approach(v) for v in orc["Type of Surgery"].tolist()
    ]
    out["Sublobar_Subtype"] = [
        _normalize_sublobar_subtype(v, sc)
        for v, sc in zip(orc["Type of Surgery"].tolist(), out["feature_surg_type"].tolist())
    ]
    out["Resection_Group"] = [map_resection_group(c) for c in out["feature_surg_type"]]

    # Mutually exclusive & NaN-preserving PFT flags alongside legacy boolean features
    for col in ("pft_restrictive", "pft_obstructive", "pft_mixed", "pft_normal"):
        out[col] = pft_flags[col].to_numpy(dtype=float)

    # Exact algebraic reconstruction of absolute median TV (L) and TV/ABW (mL/kg)
    out["median_TV_L"] = out["label_med_Tv"] * out["PBW_kg"] / 1000.0
    out["median_TV_ABW_ml_kg"] = (out["median_TV_L"] * 1000.0) / out["Weight_kg"]

    # Enforce privacy guardrails on combined_data
    assert_no_phi_columns(out, allow_dates=False)
    assert_no_long_freetext(out, max_words=50)
    assert_shush_clean(out)

    # Validate vent_parameters_updated.csv (N=260, 126 numeric cols)
    vent_df = pd.read_csv(vent_path, low_memory=False)
    vent_df["patient_id"] = pd.to_numeric(vent_df["patient_id"], errors="raise").astype(int)
    vent_df = vent_df.sort_values("patient_id").reset_index(drop=True)
    assert_no_phi_columns(vent_df, allow_dates=False)
    assert_no_long_freetext(vent_df, max_words=50)
    assert_shush_clean(vent_df)

    # Aggregate-only parity & audit summary (zero patient-level data)
    ppc_spss_arr = _derive_ppc_from_spss(spss).to_numpy(dtype=float)
    ppc_legacy_arr = pd.to_numeric(
        out["PPC"].map({True: 1.0, False: 0.0, "True": 1.0, "False": 0.0}),
        errors="coerce",
    ).to_numpy(dtype=float)
    both_ppc = np.isfinite(ppc_legacy_arr) & np.isfinite(ppc_spss_arr)
    ppc_concordant = int(np.sum(ppc_legacy_arr[both_ppc] == ppc_spss_arr[both_ppc]))

    age_legacy_arr = pd.to_numeric(out["feature_age"], errors="coerce").to_numpy(dtype=float)
    age_master_arr = pd.to_numeric(age_master, errors="coerce").to_numpy(dtype=float)
    both_age = np.isfinite(age_legacy_arr) & np.isfinite(age_master_arr)
    age_diff = age_legacy_arr[both_age] - age_master_arr[both_age]

    vent_pids = set(vent_df["patient_id"].tolist())
    cohort_pids = set(pids)

    audit_meta: dict[str, Any] = {
        "n_cohort": int(len(out)),
        "n_ppc_true": int((out["PPC"] == True).sum()),  # noqa: E712
        "n_ppc_false": int((out["PPC"] == False).sum()),  # noqa: E712
        "n_ppc_missing": int(out["PPC"].isna().sum()),
        "redacted_columns_dropped": redacted_present,
        "smoking_significant_text_converted_to_nan": n_smoke_significant,
        "age_parity_n_both": int(both_age.sum()),
        "age_parity_max_abs_diff_years": round(float(np.max(np.abs(age_diff))), 6) if len(age_diff) else 0.0,
        "ppc_spss_parity_n_both": int(both_ppc.sum()),
        "ppc_spss_parity_concordant": ppc_concordant,
        "n_vent_summary": int(len(vent_df)),
        "n_overlap_cohort_and_vent": int(len(cohort_pids & vent_pids)),
        "n_in_cohort_only": int(len(cohort_pids - vent_pids)),
        "n_in_vent_only": int(len(vent_pids - cohort_pids)),
        "shush_findings_combined": 0,
        "shush_findings_vent": 0,
    }
    return out, vent_df, audit_meta


def main() -> None:
    parser = argparse.ArgumentParser(description="Stage 0: Redact PHI and build de-identified study CSVs.")
    parser.add_argument("--pvp-csv", type=Path, default=DEFAULT_PVP_CSV)
    parser.add_argument("--master-xlsx", type=Path, default=DEFAULT_MASTER_XLSX)
    parser.add_argument("--vent-csv", type=Path, default=DEFAULT_VENT_CSV)
    parser.add_argument("--output", type=Path, default=COMBINED_DATA_PATH)
    parser.add_argument("--vent-output", type=Path, default=VENT_SUMMARY_PATH)
    parser.add_argument("--audit-json", type=Path, default=DEFAULT_AUDIT_JSON)
    args = parser.parse_args()

    combined_df, vent_df, meta = build_combined_data(
        pvp_csv=args.pvp_csv,
        master_xlsx=args.master_xlsx,
        vent_csv=args.vent_csv,
    )

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.vent_output.parent.mkdir(parents=True, exist_ok=True)
    args.audit_json.parent.mkdir(parents=True, exist_ok=True)

    combined_df.to_csv(args.output, index=False)
    vent_df.to_csv(args.vent_output, index=False)
    args.audit_json.write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")

    print("=== Stage 0 Reconstruction & PHI Audit ===")
    print(f"Combined cohort: {combined_df.shape[0]} rows x {combined_df.shape[1]} cols -> {args.output}")
    print(f"Vent summary:    {vent_df.shape[0]} rows x {vent_df.shape[1]} cols -> {args.vent_output}")
    print(f"Redacted cols:   {meta['redacted_columns_dropped']}")
    print(f"PPC parity:      {meta['ppc_spss_parity_concordant']}/{meta['ppc_spss_parity_n_both']} concordant with SPSS sheet")
    print(f"Cohort overlap:  {meta['n_overlap_cohort_and_vent']} in both ({meta['n_in_cohort_only']} cohort-only, {meta['n_in_vent_only']} vent-only)")
    print(f"Audit JSON:      {args.audit_json}")


if __name__ == "__main__":
    main()
