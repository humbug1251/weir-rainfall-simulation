"""Dupuit–Thiem recharge calculations for editable stage–area curves.

Mirrors the formulas and defaults of the companion `rechargecalucation` Streamlit app
(Bhagwanpur recharge weirs — editable A(h) control points and Dupuit–Thiem Q):

    A(h)  : piecewise-linear through editable control points (ha -> m2 x 1e4)
    V(h)  : exact integral of A(h)  (m3; ML = m3 / 1000)
    r     = sqrt(A / pi)            (equivalent pond radius, m)
    Q_D   = pi * K * ((20 + h)^2 - 10^2) / ln(R / r)      (Dupuit, m3/day)
    Q_T   = 2 * pi * K * 10 * (10 + h) / ln(R / r)        (Thiem, m3/day)
    I     = A * f                                          (bed infiltration supply, m3/day)
    recharge = min(infiltration supply, Dupuit acceptance)

Parameters: K = 3 m/day, h0 = b = 10 m, R = 250 m, f = 0.021 m/day default.
Validity requires R > r; hours with r >= R are flagged NaN and treated as 0 in totals.
"""
from __future__ import annotations

import math

import numpy as np
import pandas as pd

H0 = 10.0     # saturated thickness h0 = b (m)
B = 10.0      # aquifer thickness in Thiem (m)
HW0 = 20.0    # pond-side head at stage 0 (m above aquifer base)

# Detailed design-curve points (same piecewise-linear design curve as the report:
# W1 11 ha at 0.40 m -> 16 ha at 2.23 m; W2 7.95 ha at 0.10 m, held flat to 1.80 m).
# More rows are included for visibility/interpolation; the mid-segment W1 points are
# placed every 0.366 m so area increases exactly 1 ha per row.
DEFAULT_CURVES = {
    "W1": dict(
        name="Weir 1", code="CWD013", crest=2.23, color="#2563eb",
        points=[(0.0, 0.0), (0.10, 2.75), (0.20, 5.50), (0.30, 8.25), (0.40, 11.00),
                (0.766, 12.00), (1.132, 13.00), (1.498, 14.00), (1.864, 15.00), (2.23, 16.00)],
    ),
    "W2": dict(
        name="Weir 2", code="CWD012", crest=1.80, color="#dc2626",
        points=[(0.0, 0.0), (0.05, 3.975), (0.10, 7.95), (0.50, 7.95),
                (1.00, 7.95), (1.50, 7.95), (1.80, 7.95)],
    ),
}

# Alternative preset from the project's siltation stage-area function
# (recharge_trial/cumulative_weirs.py): W1 knee at 0.45 m / 11 ha -> 16 ha at 2.23 m;
# W2 exponential growth to 10 ha at crest 1.80 m (not flat).
_W2_SILT_H = [round(0.1 * i, 2) for i in range(0, 19)]
_W2_SILT_A = [round(10.0 * (math.exp(2.0 * h / 1.80) - 1.0) / (math.exp(2.0) - 1.0), 3) for h in _W2_SILT_H]
SILTATION_CURVES = {
    "W1": dict(
        name="Weir 1", code="CWD013", crest=2.23, color="#2563eb",
        points=[(0.0, 0.0), (0.225, 5.50), (0.45, 11.00), (0.806, 12.00), (1.162, 13.00),
                (1.518, 14.00), (1.874, 15.00), (2.23, 16.00)],
    ),
    "W2": dict(
        name="Weir 2", code="CWD012", crest=1.80, color="#dc2626",
        points=list(zip(_W2_SILT_H, _W2_SILT_A)),
    ),
}

CURVE_PRESETS = {
    "Detailed design curve (report default)": DEFAULT_CURVES,
    "Siltation curve (W2 rises to 10 ha at crest)": SILTATION_CURVES,
}

COL_H = "Stage h (m)"
COL_A = "Area (ha)"


def default_curve_df(w: str) -> pd.DataFrame:
    return pd.DataFrame(DEFAULT_CURVES[w]["points"], columns=[COL_H, COL_A])


def preset_curve_df(preset: str, w: str) -> pd.DataFrame:
    curves = CURVE_PRESETS.get(preset, DEFAULT_CURVES)
    return pd.DataFrame(curves[w]["points"], columns=[COL_H, COL_A])


def normalize_curve(points):
    """Return (stages, areas, issues, warnings) from control points.

    The curve is sorted by stage, starts at (0, 0), duplicate stages keep the last.
    """
    issues, warns = [], []
    if isinstance(points, pd.DataFrame):
        df = points.copy()
    else:
        df = pd.DataFrame(list(points), columns=[COL_H, COL_A])
    for col in (COL_H, COL_A):
        if col not in df.columns:
            return None, None, [f"Missing column {col}."], warns
        df[col] = pd.to_numeric(df[col], errors="coerce")
    df = df.dropna(subset=[COL_H, COL_A])
    df = df[df[COL_H] >= 0]
    if len(df) == 0:
        return None, None, ["Curve needs at least 2 control points (start at 0,0)."], warns
    if (df[COL_A] < 0).any():
        return None, None, ["Area values must be >= 0."], warns
    df = df.sort_values(COL_H).drop_duplicates(subset=[COL_H], keep="last").reset_index(drop=True)
    if df[COL_H].iloc[0] > 0:
        warns.append("Added control point stage 0 m / area 0 ha (curve must start at A(0)=0).")
        df = pd.concat([pd.DataFrame([[0.0, 0.0]], columns=[COL_H, COL_A]), df], ignore_index=True)
    elif df[COL_A].iloc[0] != 0:
        warns.append("Set area at stage 0 m to 0 ha.")
        df.loc[0, COL_A] = 0.0
    if len(df) < 2:
        return None, None, ["Curve needs at least one control point with stage > 0."], warns
    return df[COL_H].to_numpy(float), df[COL_A].to_numpy(float), issues, warns


def area_ha(h, stages, areas):
    """Pond area A(h) in ha: piecewise-linear through control points."""
    stages = np.asarray(stages, float)
    areas = np.asarray(areas, float)
    return np.interp(np.asarray(h, dtype=float), stages, areas, left=areas[0], right=areas[-1])


def _node_volumes_m3(stages, areas):
    stages = np.asarray(stages, float)
    areas = np.asarray(areas, float)
    cum = np.zeros(len(stages))
    for i in range(1, len(stages)):
        dh = stages[i] - stages[i - 1]
        cum[i] = cum[i - 1] + 0.5 * (areas[i] + areas[i - 1]) * dh * 1e4
    return cum


def volume_m3(h, stages, areas):
    """Stored volume V(h) in m3: exact integral of the piecewise-linear A(h)."""
    stages = np.asarray(stages, float)
    areas = np.asarray(areas, float)
    cum = _node_volumes_m3(stages, areas)
    h_arr = np.asarray(h, dtype=float)
    scalar = h_arr.ndim == 0
    flat = np.atleast_1d(h_arr).ravel()
    out = np.zeros(flat.shape, dtype=float)
    for k, hv in enumerate(flat):
        if hv <= stages[0]:
            out[k] = 0.0
        elif hv >= stages[-1]:
            out[k] = cum[-1] + areas[-1] * (hv - stages[-1]) * 1e4
        else:
            i = int(np.searchsorted(stages, hv, side="right") - 1)
            i = max(0, min(i, len(stages) - 2))
            dh_node = stages[i + 1] - stages[i]
            slope = (areas[i + 1] - areas[i]) / dh_node if dh_node > 0 else 0.0
            dx = hv - stages[i]
            out[k] = cum[i] + (areas[i] * dx + 0.5 * slope * dx * dx) * 1e4
    return float(out[0]) if scalar else out.reshape(h_arr.shape)


def dupuit_thiem_m3_day(h, stages, areas, K, R, h0=H0):
    """Dupuit and Thiem Q (m3/day). 0 where dry (A=0), NaN where r >= R."""
    h_arr = np.asarray(h, dtype=float)
    A_m2 = area_ha(h_arr, stages, areas) * 1e4
    r = np.sqrt(A_m2 / math.pi)
    dry = A_m2 <= 0
    invalid = (~dry) & (r >= R)
    with np.errstate(divide="ignore", invalid="ignore"):
        logterm = np.log(R / np.where(r > 0, r, 1.0))
        hw = HW0 + h_arr
        qd = np.pi * K * (hw ** 2 - h0 ** 2) / logterm
        qt = 2.0 * np.pi * K * B * (B + h_arr) / logterm
    qd = np.where(dry, 0.0, np.where(invalid, np.nan, qd))
    qt = np.where(dry, 0.0, np.where(invalid, np.nan, qt))
    return qd, qt


def stage_metrics(h: float, stages, areas, K: float, R: float, f: float,
                  crest: float, days: int = 100) -> dict:
    """Scalar calculator at a selected stage."""
    h = float(np.clip(h, 0.0, crest))
    A_ha = float(area_ha(h, stages, areas))
    A_m2 = A_ha * 1e4
    V_ml = float(volume_m3(h, stages, areas)) / 1000.0
    r = math.sqrt(A_m2 / math.pi) if A_m2 > 0 else 0.0
    qd, qt = dupuit_thiem_m3_day(h, stages, areas, K, R)
    qd, qt = float(qd), float(qt)
    valid = not math.isnan(qd)
    qd_ml_day = qd / 1000.0
    qt_ml_day = qt / 1000.0
    infil_ml_day = A_m2 * f / 1000.0
    recharge_ml_day = min(infil_ml_day, qd_ml_day) if valid else float("nan")
    return dict(
        h=h, A_ha=A_ha, A_m2=A_m2, V_ml=V_ml, r=r,
        qd_m3_day=qd, qd_ml_day=qd_ml_day, qd_ml_yr=qd_ml_day * 365.0,
        qt_m3_day=qt, qt_ml_day=qt_ml_day, qt_ml_yr=qt_ml_day * 365.0,
        infil_ml_day=infil_ml_day, recharge_ml_day=recharge_ml_day,
        qd_over_days=qd_ml_day * days, recharge_over_days=recharge_ml_day * days,
        valid=valid, r_ge_R=(A_m2 > 0 and r >= R),
    )


def compute_hourly_dupuit(hourly_h: pd.Series, stages, areas,
                          K: float, R: float, f: float) -> pd.DataFrame:
    """Hourly A(h), V(h), Dupuit/Thiem Q and cumulative recharge from a stage series."""
    cols = ["hour", "h", "A_ha", "A_m2", "r_m", "V_ml", "qd_m3_day", "qt_m3_day",
            "qd_ml_day", "qt_ml_day", "infil_ml_day", "recharge_ml_day",
            "cum_qd_ml", "cum_qt_ml", "cum_infil_ml", "cum_recharge_ml"]
    if hourly_h is None or len(hourly_h) == 0:
        return pd.DataFrame(columns=cols)
    h = hourly_h.to_numpy(float)
    A_ha = area_ha(h, stages, areas)
    A_m2 = A_ha * 1e4
    r = np.sqrt(A_m2 / math.pi)
    V_ml = volume_m3(h, stages, areas) / 1000.0
    qd, qt = dupuit_thiem_m3_day(h, stages, areas, K, R)
    qd = np.asarray(qd, float)
    qt = np.asarray(qt, float)
    qd_ml_day = qd / 1000.0
    qt_ml_day = qt / 1000.0
    infil_ml_day = A_m2 * f / 1000.0
    with np.errstate(invalid="ignore"):
        recharge_ml_day = np.where(np.isnan(qd_ml_day), np.nan, np.minimum(infil_ml_day, qd_ml_day))
    df = pd.DataFrame({
        "hour": hourly_h.index,
        "h": h, "A_ha": A_ha, "A_m2": A_m2, "r_m": r, "V_ml": V_ml,
        "qd_m3_day": qd, "qt_m3_day": qt,
        "qd_ml_day": qd_ml_day, "qt_ml_day": qt_ml_day,
        "infil_ml_day": infil_ml_day, "recharge_ml_day": recharge_ml_day,
    })
    df["cum_qd_ml"] = (np.nan_to_num(qd_ml_day, nan=0.0) / 24.0).cumsum()
    df["cum_qt_ml"] = (np.nan_to_num(qt_ml_day, nan=0.0) / 24.0).cumsum()
    df["cum_infil_ml"] = (infil_ml_day / 24.0).cumsum()
    df["cum_recharge_ml"] = (np.nan_to_num(recharge_ml_day, nan=0.0) / 24.0).cumsum()
    return df[cols]


def summarize(df: pd.DataFrame) -> dict:
    if df is None or len(df) == 0:
        return dict(hours=0, first_date="—", last_date="—", max_stage=0.0, max_volume_ml=0.0,
                    max_qd_ml_day=0.0, qd_total_ml=0.0, qt_total_ml=0.0,
                    infil_total_ml=0.0, recharge_total_ml=0.0, invalid_hours=0)
    qd_ml = df["qd_ml_day"].to_numpy(float)
    qt_ml = df["qt_ml_day"].to_numpy(float)
    invalid = int(np.isnan(qd_ml).sum())
    qd_total = float(np.nansum(qd_ml) / 24.0)
    qt_total = float(np.nansum(qt_ml) / 24.0)
    infil_total = float(df["infil_ml_day"].sum() / 24.0)
    recharge_total = min(infil_total, qd_total) if qd_total > 0 else infil_total
    first, last = df["hour"].iloc[0], df["hour"].iloc[-1]
    return dict(
        hours=int(len(df)),
        first_date=first.strftime("%d %b %Y %H:%M") if hasattr(first, "strftime") else str(first),
        last_date=last.strftime("%d %b %Y %H:%M") if hasattr(last, "strftime") else str(last),
        max_stage=float(df["h"].max()),
        max_volume_ml=float(df["V_ml"].max()),
        max_qd_ml_day=float(np.nanmax(qd_ml)) if len(qd_ml) else 0.0,
        qd_total_ml=qd_total, qt_total_ml=qt_total,
        infil_total_ml=infil_total, recharge_total_ml=float(recharge_total),
        invalid_hours=invalid,
    )


def combined_summary(df1: pd.DataFrame, df2: pd.DataFrame, s1: dict, s2: dict) -> dict:
    qd = s1["qd_total_ml"] + s2["qd_total_ml"]
    qt = s1["qt_total_ml"] + s2["qt_total_ml"]
    inf = s1["infil_total_ml"] + s2["infil_total_ml"]
    rech = min(inf, qd) if qd > 0 else inf
    peak_storage = 0.0
    s_a = pd.Series(dtype=float) if df1 is None or len(df1) == 0 else df1.set_index("hour")["V_ml"]
    s_b = pd.Series(dtype=float) if df2 is None or len(df2) == 0 else df2.set_index("hour")["V_ml"]
    if len(s_a) or len(s_b):
        peak_storage = float(s_a.add(s_b, fill_value=0.0).max())
    return dict(qd_total_ml=qd, qt_total_ml=qt, infil_total_ml=inf,
                recharge_total_ml=float(rech), peak_storage_ml=peak_storage,
                invalid_hours=s1["invalid_hours"] + s2["invalid_hours"])
