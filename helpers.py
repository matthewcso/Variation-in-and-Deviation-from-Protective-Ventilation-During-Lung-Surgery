"""Shared constants, PHI guardrails, clinical derivations, statistics, and publication helpers."""

from __future__ import annotations

from datetime import datetime
from io import StringIO
import os
from pathlib import Path
import re
from typing import Any, Iterable, Sequence

import numpy as np
import pandas as pd
from scipy.signal import find_peaks, savgol_filter
from scipy.stats import mannwhitneyu
from statsmodels.stats.multitest import multipletests

# ---------------------------------------------------------------------------
# Paths & Global Constants
# ---------------------------------------------------------------------------

REPO_ROOT: Path = Path(__file__).resolve().parent
DATA_DIR: Path = REPO_ROOT / "data"
RAW_DATA_DIR: Path = DATA_DIR / "raw"
COMBINED_DATA_PATH: Path = DATA_DIR / "combined_data.csv"
VENT_SUMMARY_PATH: Path = DATA_DIR / "vent_parameters_summary.csv"
RESULTS_INTERMEDIATE_DIR: Path = REPO_ROOT / "results" / "intermediate"
RESULTS_FINAL_DIR: Path = REPO_ROOT / "results" / "final"

RANDOM_STATE: int = 42
DEFAULT_MAX_WORDS: int = 50

PROTECTIVE_THRESHOLDS: dict[str, float] = {
    "tv_ml_kg": 5.0,
    "peep_cmh2o": 5.0,
    "pip_cmh2o": 25.0,
    "driving_p_cmh2o": 15.0,
    "pplat_cmh2o": 25.0,
    "spo2_pct": 90.0,
    "fio2_pct": 90.0,
}

RESECTION_GROUP_ORDER: tuple[str, ...] = (
    "Sublobar / Wedge / Biopsy",
    "Lobectomy",
    "Bilobectomy / Pneumonectomy",
)

RESECTION_CODE_MAP: dict[str, str] = {
    "N": "Sublobar / Wedge / Biopsy",
    "W": "Sublobar / Wedge / Biopsy",
    "L": "Lobectomy",
    "B": "Bilobectomy / Pneumonectomy",
    "P": "Bilobectomy / Pneumonectomy",
}

FORBIDDEN_PHI_PATTERNS: tuple[str, ...] = (
    "name",
    "dob",
    "birth",
    "initial",
    "phin",
    "phn",
    "mrn",
    "chart",
    "accession",
    "address",
    "postal",
    "pcode",
    "report",
    "impression",
    "surgeon",
    "anesthesiologist",
    "comment",
    "notes",
    "consent",
    "discharge",
)

_CANADIAN_POSTAL_RE = re.compile(r"^[A-Z]\d[A-Z]\s?\d[A-Z]\d$", re.IGNORECASE)


# ---------------------------------------------------------------------------
# PHI & Shush Privacy Guardrails
# ---------------------------------------------------------------------------


def count_words(value: Any) -> int:
    """Count whitespace-delimited words in a scalar value (0 for missing or numeric)."""
    if value is None or (isinstance(value, float) and np.isnan(value)):
        return 0
    try:
        if pd.isna(value):
            return 0
    except (TypeError, ValueError):
        pass
    if isinstance(value, (int, float, np.integer, np.floating, bool, np.bool_)):
        return 0
    text = str(value).strip()
    if not text or text.lower() in {"nan", "none", "nat", "<na>"}:
        return 0
    return len(text.split())


def filter_long_freetext_rows(
    df: pd.DataFrame,
    max_words: int = DEFAULT_MAX_WORDS,
) -> tuple[pd.DataFrame, int]:
    """Drop rows where any string cell contains more than `max_words` words."""
    if df.empty:
        return df.copy(), 0
    mask_keep = pd.Series(True, index=df.index)
    for col in df.columns:
        ser = df[col]
        if pd.api.types.is_numeric_dtype(ser) or pd.api.types.is_bool_dtype(ser):
            continue
        mask_keep &= ser.map(count_words) <= max_words
    dropped = int((~mask_keep).sum())
    return df.loc[mask_keep].copy(), dropped


def assert_no_long_freetext(df: pd.DataFrame, max_words: int = DEFAULT_MAX_WORDS) -> None:
    """Raise ValueError if any cell in `df` exceeds `max_words` words."""
    offending: list[str] = []
    for col in df.columns:
        ser = df[col]
        if pd.api.types.is_numeric_dtype(ser) or pd.api.types.is_bool_dtype(ser):
            continue
        max_seen = int(ser.map(count_words).max()) if len(ser) else 0
        if max_seen > max_words:
            offending.append(f"{col} (max {max_seen} words)")
    if offending:
        raise ValueError(f"Free-text guardrail triggered (>{max_words} words): {offending}")


def assert_no_phi_columns(
    df: pd.DataFrame,
    *,
    allowed_cols: Iterable[str] = (),
    allow_dates: bool = False,
    check_postal_values: bool = True,
) -> None:
    """Raise ValueError if column names or values resemble direct PHI or clinical notes."""
    allowed = {str(c).strip().lower() for c in allowed_cols}
    flagged: list[str] = []
    for col in df.columns:
        low = str(col).strip().lower()
        if low in allowed:
            continue
        if any(pat in low for pat in FORBIDDEN_PHI_PATTERNS):
            flagged.append(str(col))
            continue
        if not allow_dates and re.fullmatch(r"(?:ct|surgery|or|study|birth|discharge)?_?date", low):
            flagged.append(str(col))
            continue
        if check_postal_values and not (
            pd.api.types.is_numeric_dtype(df[col]) or pd.api.types.is_bool_dtype(df[col])
        ):
            sample = df[col].dropna().astype(str).str.strip()
            if not sample.empty and sample.map(lambda v: bool(_CANADIAN_POSTAL_RE.match(v))).any():
                flagged.append(f"{col} (postal_value)")
    if flagged:
        raise ValueError(f"PHI guardrail triggered — forbidden columns/values: {flagged}")


def assert_shush_clean(
    df: pd.DataFrame,
    *,
    hashed_cols: Iterable[str] = (),
    allowed_non_phi_cols: Iterable[str] = (),
    ignored_labels: Iterable[str] = (),
) -> None:
    """Delegate fail-closed offline `shush` audit to `utils.shush_audit`."""
    from utils.shush_audit import assert_shush_clean as _fn

    _fn(
        df,
        hashed_cols=hashed_cols,
        allowed_non_phi_cols=allowed_non_phi_cols,
        ignored_labels=ignored_labels,
    )


def scan_dataframe_with_shush(
    df: pd.DataFrame,
    *,
    hashed_cols: Iterable[str] = (),
    allowed_non_phi_cols: Iterable[str] = (),
    ignored_labels: Iterable[str] = (),
) -> dict[str, dict[str, int]]:
    """Delegate DataFrame `shush` scan to `utils.shush_audit`."""
    from utils.shush_audit import scan_dataframe_with_shush as _fn

    return _fn(
        df,
        hashed_cols=hashed_cols,
        allowed_non_phi_cols=allowed_non_phi_cols,
        ignored_labels=ignored_labels,
    )


# ---------------------------------------------------------------------------
# Clinical Derivations & Cohort Loading
# ---------------------------------------------------------------------------


def compute_pbw(height_cm: float | pd.Series, sex: str | pd.Series) -> float | pd.Series:
    """Compute Devine predicted body weight (kg) from height (cm) and sex ('M'/'F')."""
    if isinstance(height_cm, pd.Series) or isinstance(sex, pd.Series):
        h = pd.to_numeric(height_cm, errors="coerce")
        s = pd.Series(sex).astype(str).str.strip().str.upper()
        base = pd.Series(np.nan, index=h.index, dtype=float)
        base.loc[s == "M"] = 50.0
        base.loc[s == "F"] = 45.5
        return base + 0.91 * (h - 152.4)

    if pd.isna(height_cm) or pd.isna(sex):
        return float("nan")
    sx = str(sex).strip().upper()
    if sx == "M":
        return 50.0 + 0.91 * (float(height_cm) - 152.4)
    if sx == "F":
        return 45.5 + 0.91 * (float(height_cm) - 152.4)
    raise ValueError(f"Sex must be 'M' or 'F', got {sex!r}")


def classify_pft_patterns(
    fvc_pct: pd.Series,
    fev1_fvc_pct: pd.Series,
) -> pd.DataFrame:
    """Classify mutually exclusive PFT patterns while preserving missingness as NaN."""
    fvc = pd.to_numeric(fvc_pct, errors="coerce")
    ratio = pd.to_numeric(fev1_fvc_pct, errors="coerce")
    valid = fvc.notna() & ratio.notna()

    out = pd.DataFrame(index=fvc.index)
    for col in ("pft_restrictive", "pft_obstructive", "pft_mixed", "pft_normal"):
        out[col] = pd.Series(np.nan, index=fvc.index, dtype=float)

    out.loc[valid, "pft_restrictive"] = ((fvc.loc[valid] < 80.0) & (ratio.loc[valid] >= 85.0)).astype(float)
    out.loc[valid, "pft_obstructive"] = ((fvc.loc[valid] >= 80.0) & (ratio.loc[valid] < 85.0)).astype(float)
    out.loc[valid, "pft_mixed"] = ((fvc.loc[valid] < 80.0) & (ratio.loc[valid] < 85.0)).astype(float)
    out.loc[valid, "pft_normal"] = ((fvc.loc[valid] >= 80.0) & (ratio.loc[valid] >= 85.0)).astype(float)
    return out


def map_resection_group(code: Any) -> str | float:
    """Map raw surgical resection code (`N/W/L/B/P`) to a standardized clinical category."""
    if pd.isna(code):
        return float("nan")
    key = str(code).strip().upper()
    if key in RESECTION_CODE_MAP:
        return RESECTION_CODE_MAP[key]
    raise ValueError(f"Unexpected resection code: {code!r}")


def load_combined_cohort(path: str | Path = COMBINED_DATA_PATH) -> pd.DataFrame:
    """Load de-identified `data/combined_data.csv` after enforcing PHI column guardrails."""
    df = pd.read_csv(path, low_memory=False)
    assert_no_phi_columns(df, allow_dates=False)
    return df


def load_vent_parameters_summary(path: str | Path = VENT_SUMMARY_PATH) -> pd.DataFrame:
    """Load de-identified `data/vent_parameters_summary.csv` after enforcing PHI guardrails."""
    df = pd.read_csv(path, low_memory=False)
    assert_no_phi_columns(df, allow_dates=False)
    return df


# ---------------------------------------------------------------------------
# Formatting & Statistical Helpers
# ---------------------------------------------------------------------------


def format_pval(p: float | None) -> str:
    """Format a p-value with 3 decimals and `<0.001` floor (NA-safe)."""
    if p is None or (isinstance(p, float) and np.isnan(p)):
        return "NA"
    val = float(p)
    if val < 0.001:
        return "<0.001"
    return f"{val:.3f}"


def format_event_count(count: int, total: int) -> str:
    """Format event count and 0-decimal percentage as `n/N (X%)`."""
    if total <= 0:
        return "0/0 (0%)"
    pct = round(100.0 * count / total)
    return f"{int(count)}/{int(total)} ({int(pct)}%)"


def format_median_iqr(series: pd.Series, decimals: int = 1) -> str:
    """Format a numeric Series as `median (Q1, Q3)` ignoring NaNs."""
    clean = pd.to_numeric(series, errors="coerce").dropna()
    if clean.empty:
        return "NA"
    q25, med, q75 = np.quantile(clean.to_numpy(dtype=float), [0.25, 0.5, 0.75])
    return f"{med:.{decimals}f} ({q25:.{decimals}f}, {q75:.{decimals}f})"


def cliffs_delta(x: Sequence[float] | np.ndarray, y: Sequence[float] | np.ndarray) -> float:
    """Compute Cliff's delta effect size `P(x > y) - P(x < y)` (NA-safe)."""
    xa = np.asarray(x, dtype=float)
    ya = np.asarray(y, dtype=float)
    xa = xa[np.isfinite(xa)]
    ya = ya[np.isfinite(ya)]
    if len(xa) == 0 or len(ya) == 0:
        return float("nan")
    diff = xa[:, None] - ya[None, :]
    return float((np.sum(diff > 0) - np.sum(diff < 0)) / (len(xa) * len(ya)))


def mannwhitney_summary(
    x: Sequence[float] | np.ndarray,
    y: Sequence[float] | np.ndarray,
) -> tuple[float, float, float]:
    """Return `(u_stat, p_value, cliffs_delta)` for two numeric arrays."""
    xa = np.asarray(x, dtype=float)
    ya = np.asarray(y, dtype=float)
    xa = xa[np.isfinite(xa)]
    ya = ya[np.isfinite(ya)]
    if len(xa) == 0 or len(ya) == 0:
        return float("nan"), float("nan"), float("nan")
    res = mannwhitneyu(xa, ya, alternative="two-sided")
    return float(res.statistic), float(res.pvalue), cliffs_delta(xa, ya)


def apply_bh_fdr(pvals: Sequence[float]) -> np.ndarray:
    """Return Benjamini-Hochberg FDR q-values preserving NaN positions."""
    arr = np.asarray(pvals, dtype=float)
    out = np.full(arr.shape, np.nan, dtype=float)
    mask = np.isfinite(arr)
    if mask.any():
        _, q, _, _ = multipletests(arr[mask], method="fdr_bh")
        out[mask] = q
    return out


def apply_holm_sidak(pvals: Sequence[float]) -> np.ndarray:
    """Return Holm-Sidak family-wise adjusted p-values preserving NaN positions."""
    arr = np.asarray(pvals, dtype=float)
    out = np.full(arr.shape, np.nan, dtype=float)
    mask = np.isfinite(arr)
    if mask.any():
        _, adj, _, _ = multipletests(arr[mask], method="holm-sidak")
        out[mask] = adj
    return out


# ---------------------------------------------------------------------------
# Publication Table Writer (.md + label-free .docx)
# ---------------------------------------------------------------------------


def _set_docx_table_borders(table: Any) -> None:
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn

    tbl_pr = table._tbl.tblPr
    borders = tbl_pr.first_child_found_in("w:tblBorders")
    if borders is None:
        borders = OxmlElement("w:tblBorders")
        tbl_pr.append(borders)
    for edge in ("top", "bottom", "insideH"):
        el = OxmlElement(f"w:{edge}")
        el.set(qn("w:val"), "single")
        el.set(qn("w:sz"), "6" if edge in ("top", "bottom") else "4")
        el.set(qn("w:space"), "0")
        el.set(qn("w:color"), "333333" if edge in ("top", "bottom") else "CCCCCC")
        borders.append(el)
    for edge in ("left", "right", "insideV"):
        el = OxmlElement(f"w:{edge}")
        el.set(qn("w:val"), "none")
        borders.append(el)


def _set_row_repeat_header(row: Any) -> None:
    from docx.oxml import OxmlElement

    tr_pr = row._tr.get_or_add_trPr()
    tr_pr.append(OxmlElement("w:tblHeader"))


def write_publication_table(
    df: pd.DataFrame,
    stem: str,
    *,
    out_dir: str | Path = RESULTS_FINAL_DIR,
    bold_cols: Sequence[str] = (),
    col_widths_inches: Sequence[float] | None = None,
) -> tuple[Path, Path]:
    """Write a label-free Markdown + Word `.docx` table (`include_title=False`, `include_caption=False`)."""
    from docx import Document
    from docx.enum.table import WD_TABLE_ALIGNMENT
    from docx.shared import Inches, Pt

    dest_dir = Path(out_dir)
    dest_dir.mkdir(parents=True, exist_ok=True)
    md_path = dest_dir / f"{stem}.md"
    docx_path = dest_dir / f"{stem}.docx"

    cols = [str(c) for c in df.columns]
    clean_df = df.fillna("")

    # 1. GitHub-Flavored Markdown (no title/caption prose)
    header_line = "| " + " | ".join(cols) + " |"
    sep_line = "| " + " | ".join("---" for _ in cols) + " |"
    body_lines = [
        "| " + " | ".join(str(row[c]).replace("\n", " ").replace("|", "\\|") for c in df.columns) + " |"
        for _, row in clean_df.iterrows()
    ]
    md_path.write_text("\n".join([header_line, sep_line, *body_lines]) + "\n", encoding="utf-8")

    # 2. Label-free Word `.docx` (table only, zero paragraphs outside table)
    doc = Document()
    normal_style = doc.styles["Normal"]
    normal_style.font.name = "Times New Roman"
    normal_style.font.size = Pt(10)

    table = doc.add_table(rows=1 + len(clean_df), cols=len(cols))
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    _set_docx_table_borders(table)

    if col_widths_inches is None:
        total_w = 6.5
        col_widths_inches = [total_w / max(len(cols), 1)] * len(cols)

    bold_set = {str(c) for c in bold_cols}
    hdr = table.rows[0]
    _set_row_repeat_header(hdr)
    for j, cname in enumerate(cols):
        cell = hdr.cells[j]
        cell.width = Inches(col_widths_inches[j])
        p = cell.paragraphs[0]
        p.paragraph_format.space_before = Pt(2)
        p.paragraph_format.space_after = Pt(2)
        r = p.add_run(cname)
        r.bold = True
        r.font.name = "Times New Roman"
        r.font.size = Pt(10)

    for i, (_, row) in enumerate(clean_df.iterrows()):
        trow = table.rows[i + 1]
        for j, cname in enumerate(df.columns):
            cell = trow.cells[j]
            cell.width = Inches(col_widths_inches[j])
            p = cell.paragraphs[0]
            p.paragraph_format.space_before = Pt(1)
            p.paragraph_format.space_after = Pt(1)
            r = p.add_run(str(row[cname]))
            r.bold = str(cname) in bold_set
            r.font.name = "Times New Roman"
            r.font.size = Pt(10)

    doc.save(str(docx_path))
    return md_path, docx_path


# ---------------------------------------------------------------------------
# Preserved Raw Waveform Processing Helpers (Require Raw OLV Recordings)
# ---------------------------------------------------------------------------


def subtract_times(t1: Any, t2: Any) -> Any:
    """Compute elapsed time `t2 - t1` on a common reference date."""
    arbitrary_date = datetime(2022, 4, 23)
    return datetime.combine(arbitrary_date, t2) - datetime.combine(arbitrary_date, t1)


def load_waveform_file(path: str | Path) -> pd.DataFrame:
    """Load a raw Datex-Ohmeda/Excel monitor export, handling semicolon-delimited CSVs."""
    fpath = Path(path)
    ext = fpath.suffix.lower()
    if ext == ".csv":
        malformed = False
        try:
            sheet = pd.read_csv(fpath, engine="python")
            if len(sheet.columns) <= 1:
                malformed = True
        except Exception:
            malformed = True
        if malformed:
            csv_text = fpath.read_text(encoding="utf-8", errors="replace").replace(",", ".")
            sheet = pd.read_csv(StringIO(csv_text), sep=";")
    elif ext in {".xlsx", ".xls"}:
        sheet = pd.read_excel(fpath)
    else:
        raise ValueError(f"Unsupported waveform file extension: {ext!r}")
    return sheet.replace("?", np.nan).dropna(axis=1, how="all")


def preprocess_waveform_df(
    df: pd.DataFrame,
    keep_cols: Sequence[str] | None,
    resample_rate: str,
    *,
    limit: int = 10,
    apply_interp: bool = True,
    drop_zero: bool = True,
    max_sample_period: str = "99999ms",
) -> pd.DataFrame | None:
    """Standardize units, resample, and interpolate raw monitor numeric or waveform frames."""
    sheet = df.copy()
    if "Milliseconds since 01.01.1970" in sheet.columns:
        sheet.index = pd.DatetimeIndex(
            pd.to_datetime(sheet["Milliseconds since 01.01.1970"], unit="ms", utc=True)
        ).tz_convert("America/Winnipeg")
        sheet.index.name = None
    elif ("Date" in sheet.columns) and ("Time" in sheet.columns):
        dt = pd.to_datetime(
            sheet["Date"].astype(str) + " " + sheet["Time"].astype(str),
            format="mixed",
            dayfirst=True,
        )
        sheet.index = pd.DatetimeIndex(dt)
        sheet.index.name = None

    if keep_cols is not None:
        for col in keep_cols:
            if col not in sheet.columns:
                sheet[col] = np.nan

    if len(sheet.index) > 1:
        rate = sheet.index.to_series().diff().median()
        if pd.notna(rate) and rate > pd.Timedelta(max_sample_period):
            return None

    if "PEEP-POS(mBar)" in sheet.columns:
        sheet["PEEP-POS(cmH2O)"] = pd.to_numeric(sheet["PEEP-POS(mBar)"], errors="coerce") * 1.0197162129779
        sheet = sheet.drop(columns=["PEEP-POS(mBar)"])
    if "TV-TIDAL(ml)" in sheet.columns:
        sheet["TV-TIDAL(l)"] = pd.to_numeric(sheet["TV-TIDAL(ml)"], errors="coerce") / 1000.0
        sheet = sheet.drop(columns=["TV-TIDAL(ml)"])
    if "PIP-MAX(mBar)" in sheet.columns:
        sheet["Ppeak-Ppeak(cmH2O)"] = pd.to_numeric(sheet["PIP-MAX(mBar)"], errors="coerce") * 1.0197162129779
        sheet = sheet.drop(columns=["PIP-MAX(mBar)"])

    renames = {
        "HR ": "HR-HR(bpm)",
        "SpO? ": "SpO2-O2(%)",
        "CO? - ET ": "CO2-ET(mmHg)",
        "PEEP ": "PEEP-POS(cmH2O)",
        "TV ": "TV-TIDAL(l)",
        "O? - INSP ": "O2-INSP(%)",
        "Ppeak ": "Ppeak-Ppeak(cmH2O)",
        "awRR ": "awRR-awRR(rpm)",
        "RRaw-RRaw(rpm)": "awRR-awRR(rpm)",
        "AWP-AWAY(mBar)": "AWP-AWAY(cmH2O)",
    }
    for src, dst in renames.items():
        if src in sheet.columns:
            sheet[dst] = sheet[src]
            sheet = sheet.drop(columns=[src])

    if "TV-TIDAL(l)" in sheet.columns:
        tv_num = pd.to_numeric(sheet["TV-TIDAL(l)"], errors="coerce")
        if tv_num.notna().any() and float(np.nanmedian(tv_num)) > 10.0:
            sheet["TV-TIDAL(l)"] = np.nan

    sheet = sheet.dropna(axis=0, how="all")
    if keep_cols is not None:
        sheet = sheet[list(keep_cols)]

    if apply_interp:
        sheet = sheet.apply(pd.to_numeric, errors="coerce")
        if drop_zero:
            sheet = sheet.replace(0, np.nan)
        sheet = sheet.resample(resample_rate).mean()
        sheet = sheet.interpolate(method="slinear", limit=limit)
    return sheet


def preprocess_merge_waveforms(
    frames: Sequence[pd.DataFrame],
    keep_cols: Sequence[str] | None,
    resample_rate: str,
    *,
    limit: int = 10,
    apply_interp: bool = True,
    drop_zero: bool = True,
    max_sample_period: str = "99999ms",
) -> pd.DataFrame | None:
    """Preprocess and chronologically concatenate multiple raw monitor DataFrames."""
    processed = [
        preprocess_waveform_df(
            f,
            keep_cols,
            resample_rate,
            limit=limit,
            apply_interp=apply_interp,
            drop_zero=drop_zero,
            max_sample_period=max_sample_period,
        )
        for f in frames
    ]
    valid = [p for p in processed if p is not None and not p.empty]
    if not valid:
        return None
    valid.sort(key=lambda d: d.index[0])
    return pd.concat(valid, axis=0).resample(resample_rate).mean()


def _integrate_flow(flow: np.ndarray, dx: float) -> np.ndarray:
    """Trapezoidal integration of airway flow (L/s) into volume (L)."""
    if len(flow) == 0:
        return np.array([], dtype=np.float64)
    out = np.zeros(len(flow), dtype=np.float64)
    if len(flow) > 1:
        out[1:] = np.cumsum(0.5 * (flow[:-1] + flow[1:]) * dx)
    return out


def compute_breath_start_idx(
    pressure: np.ndarray,
    flow: np.ndarray,
    period: float,
    *,
    insp_pressure_quantile: float = 0.75,
    insp_flow_quantile: float = 0.97,
    inspiratory_cooldown: float = 2.0,
) -> np.ndarray:
    """Detect inspiratory start indices from contiguous airway pressure and flow arrays."""
    if np.any(np.isnan(pressure)) or np.any(np.isnan(flow)):
        raise ValueError("pressure and flow must not contain NaNs.")
    if len(pressure) < 51:
        return np.array([], dtype=int)

    diff_pressure = savgol_filter(pressure, window_length=7, polyorder=2, deriv=1)
    diff_flow = savgol_filter(flow, window_length=7, polyorder=2, deriv=1)
    p_thresh = float(np.quantile(diff_pressure, insp_pressure_quantile))
    f_thresh = float(np.quantile(diff_flow, insp_flow_quantile))

    smoothed_awp = savgol_filter(pressure, 51, polyorder=2, deriv=0)
    cooldown_ticks = max(1, int(np.ceil(inspiratory_cooldown / period)))
    peaks = find_peaks(smoothed_awp, distance=cooldown_ticks, prominence=(1, None))[0]
    if len(peaks) == 0:
        return np.array([], dtype=int)

    breath_starts: list[int] = []
    inspiration = False
    peak_ptr = 0
    for i in range(len(pressure)):
        if not inspiration:
            if diff_flow[i] > f_thresh and diff_pressure[i] > p_thresh:
                breath_starts.append(i)
                while peak_ptr < len(peaks) - 1 and peaks[peak_ptr] <= i:
                    peak_ptr += 1
                inspiration = True
        else:
            if i > peaks[peak_ptr]:
                inspiration = False
    return np.asarray(breath_starts, dtype=int)


def compute_plateau_pressure(
    pressure: np.ndarray,
    flow: np.ndarray,
    period: float,
    *,
    min_breath_length: float = 2.0,
    max_breath_length: float = 10.0,
    max_plateau_prop: float = 0.9,
    min_plateau_prop: float = 0.25,
) -> np.ndarray:
    """Estimate breath-by-breath plateau pressure from contiguous pressure/flow waveforms."""
    pplats = np.full_like(pressure, np.nan, dtype=float)
    starts = compute_breath_start_idx(pressure, flow, period)
    if len(starts) < 2:
        return pplats

    sm_p = savgol_filter(pressure, window_length=7, polyorder=3, deriv=0)
    sm_f = savgol_filter(flow, window_length=7, polyorder=2, deriv=0)

    for b_idx in range(len(starts) - 1):
        i0, i1 = int(starts[b_idx]), int(starts[b_idx + 1])
        if (i1 - i0) < (min_breath_length / period) or (i1 - i0) > (max_breath_length / period):
            continue
        p_seg = sm_p[i0:i1]
        f_seg = sm_f[i0:i1] - sm_f[i0]
        max_p_idx = int(np.argmax(p_seg))
        if max_p_idx >= len(f_seg) - 1:
            continue
        end_drop = int(np.argmin(f_seg[max_p_idx:])) + max_p_idx
        diffs = np.diff(np.sign(f_seg), prepend=np.nan)[max_p_idx:end_drop]
        zero_cross = np.where(diffs != 0)[0]
        pplat_idx = max_p_idx + int(zero_cross[0]) if len(zero_cross) else max_p_idx

        peep_est = 0.5 * (p_seg[0] + p_seg[-1])
        pip_est = p_seg[max_p_idx]
        pplat_est = p_seg[pplat_idx]
        if pplat_est > peep_est + (pip_est - peep_est) * max_plateau_prop:
            continue
        if pplat_est < peep_est + (pip_est - peep_est) * min_plateau_prop:
            continue
        pplats[i0:i1] = pplat_est
    return pplats


def compute_pcv_or_vcv(pressure: np.ndarray, flow: np.ndarray, period: float) -> np.ndarray:
    """Classify each breath as PCV (True/1.0) or VCV (False/0.0) from pressure-flow shape."""
    starts = compute_breath_start_idx(pressure, flow, period=period, insp_flow_quantile=0.97)
    out = np.full_like(pressure, np.nan, dtype=float)
    if len(starts) < 2:
        return out

    for i in range(len(starts) - 1):
        i0, i1 = int(starts[i]), int(starts[i + 1])
        p_seg = pressure[i0:i1]
        f_seg = flow[i0:i1]
        vol = _integrate_flow(f_seg - np.mean(f_seg), dx=period)
        insp_end = int(np.argmax(vol))
        insp_p = p_seg[:insp_end]
        insp_f = f_seg[:insp_end] - np.mean(f_seg)
        if len(insp_p) == 0:
            continue
        p_span = float(np.max(insp_p) - np.min(insp_p))
        f_span = float(np.max(insp_f) - np.min(insp_f))
        if p_span <= 0 or f_span <= 0:
            continue
        insp_p = (insp_p - np.min(insp_p)) / p_span
        insp_f = (insp_f - np.min(insp_f)) / f_span
        err_f = np.abs(insp_f - np.quantile(insp_f, 0.9))
        err_p = np.abs(insp_p - np.quantile(insp_p, 0.9))
        adj_f = float(np.mean(err_f[err_f <= np.quantile(err_f, 0.5)]))
        adj_p = float(np.mean(err_p[err_p <= np.quantile(err_p, 0.5)]))
        out[i0:i1] = 1.0 if adj_f > adj_p else 0.0
    return out


def find_contiguous_subsections(
    pressure: np.ndarray,
    flow: np.ndarray,
    index: pd.DatetimeIndex,
    period: float,
) -> list[list[int]]:
    """Find contiguous `[start, end]` index ranges with valid finite pressure/flow and steady sampling."""
    breakpoints: list[list[int]] = []
    currently_valid = False
    max_dt = pd.Timedelta(seconds=period)
    for i in range(len(pressure)):
        invalid = np.isnan(pressure[i]) or np.isnan(flow[i])
        if not currently_valid:
            if not invalid:
                breakpoints.append([i])
                currently_valid = True
        else:
            if invalid or (i > 0 and (index[i] - index[i - 1]) > max_dt):
                breakpoints[-1].append(i - 1)
                currently_valid = False
    if breakpoints and len(breakpoints[-1]) == 1:
        breakpoints[-1].append(len(pressure) - 1)
    return breakpoints


def discontinuous_pplat_and_pcv(
    pressure: np.ndarray,
    flow: np.ndarray,
    period: float,
    index: pd.DatetimeIndex,
    min_continuous: int = 10000,
) -> pd.DataFrame:
    """Compute plateau pressure and PCV/VCV mode classification across discontinuous waveform runs."""
    subs = [
        idx
        for idx in find_contiguous_subsections(pressure, flow, index, period)
        if (idx[1] - idx[0]) > min_continuous
    ]
    all_pplat = np.full_like(pressure, np.nan, dtype=float)
    all_is_pcv = np.full_like(pressure, np.nan, dtype=float)
    for i0, i1 in subs:
        pplat = compute_plateau_pressure(pressure[i0:i1], flow[i0:i1], period)
        is_pcv = compute_pcv_or_vcv(pressure[i0:i1], flow[i0:i1], period)
        pplat[is_pcv == 1.0] = np.nan
        all_pplat[i0:i1] = pplat
        all_is_pcv[i0:i1] = is_pcv

    return pd.DataFrame({"pplat": all_pplat, "is_pcv": all_is_pcv}, index=index)
