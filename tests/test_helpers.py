"""Unit tests for clinical derivations, formatting, statistics, and waveform helpers."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from helpers import (
    apply_bh_fdr,
    classify_pft_patterns,
    cliffs_delta,
    compute_breath_start_idx,
    compute_pbw,
    compute_pcv_or_vcv,
    compute_plateau_pressure,
    format_event_count,
    format_pval,
    map_resection_group,
)


def test_compute_pbw_scalar_and_series() -> None:
    assert compute_pbw(172.4, "M") == pytest.approx(50.0 + 0.91 * 20.0)
    assert compute_pbw(162.4, "F") == pytest.approx(45.5 + 0.91 * 10.0)
    ser = compute_pbw(pd.Series([172.4, 162.4, np.nan]), pd.Series(["M", "F", "M"]))
    assert ser.iloc[0] == pytest.approx(68.2)
    assert ser.iloc[1] == pytest.approx(54.6)
    assert pd.isna(ser.iloc[2])


def test_classify_pft_patterns_mutually_exclusive_and_nan_preserving() -> None:
    fvc = pd.Series([75.0, 90.0, 70.0, 95.0, np.nan, 85.0])
    ratio = pd.Series([90.0, 75.0, 70.0, 92.0, 88.0, np.nan])
    res = classify_pft_patterns(fvc, ratio)

    # First 4 rows sum to exactly 1 across mutually exclusive categories
    assert (res.iloc[:4].sum(axis=1) == 1.0).all()
    assert res.loc[0, "pft_restrictive"] == 1.0
    assert res.loc[1, "pft_obstructive"] == 1.0
    assert res.loc[2, "pft_mixed"] == 1.0
    assert res.loc[3, "pft_normal"] == 1.0
    assert res.iloc[4].isna().all()
    assert res.iloc[5].isna().all()


def test_map_resection_and_formatting_helpers() -> None:
    assert map_resection_group("w") == "Sublobar / Wedge / Biopsy"
    assert map_resection_group("L") == "Lobectomy"
    assert map_resection_group("p") == "Bilobectomy / Pneumonectomy"
    assert pd.isna(map_resection_group(np.nan))

    assert format_pval(0.0002) == "<0.001"
    assert format_pval(0.0456) == "0.046"
    assert format_pval(np.nan) == "NA"
    assert format_event_count(50, 210) == "50/210 (24%)"


def test_cliffs_delta_and_bh_fdr() -> None:
    assert cliffs_delta([10, 11, 12], [1, 2, 3]) == pytest.approx(1.0)
    assert cliffs_delta([1, 2, 3], [10, 11, 12]) == pytest.approx(-1.0)
    q = apply_bh_fdr([0.001, 0.04, np.nan, 0.5])
    assert q[0] < 0.01
    assert np.isnan(q[2])


def test_synthetic_waveform_breath_pplat_and_pcv_vcv() -> None:
    period = 0.02  # 50 Hz
    t = np.arange(0, 16.0, period)
    cycle = t % 4.0
    # Synthetic breath: fast pressure rise to plateau (0..1.5s), then expiration
    pressure = np.where(cycle < 0.4, 5.0 + 45.0 * cycle, np.where(cycle < 1.5, 23.0, 5.0))
    # Peaked inspiratory flow + expiratory negative flow
    flow = np.where(cycle < 0.8, 0.6 * np.sin(np.pi * cycle / 0.8), -0.3 * np.exp(-(cycle - 0.8)))

    starts = compute_breath_start_idx(pressure, flow, period)
    assert len(starts) >= 2

    pplat = compute_plateau_pressure(pressure, flow, period)
    mode = compute_pcv_or_vcv(pressure, flow, period)
    assert pplat.shape == pressure.shape
    assert mode.shape == pressure.shape
