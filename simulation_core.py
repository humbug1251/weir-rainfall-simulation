"""Core calculations for the Bhagwanpur weir rainfall-stage simulation (2026 monsoon).

Bundled data (all inside this repository):
  weir_data/beak_cwd013_cat3_current.json  Weir 1 (upstream, CWD013) 15-min current logger
  weir_data/beak_cwd012_cat3_current.json  Weir 2 (downstream, CWD012) 15-min current logger
  rain_data/beak_cwd016_cat9_counter.json  CWD016 tipping-bucket pulses (0.25 mm/tip)
  rain_data/SATELLITE_daily_site_2026-08-06_to_2026-11-01.csv  daily satellite rainfall at site
  rain_data/IMD_Yamunanagar_daily_from_pdfs.csv  IMD daily district rainfall (PDF archive)
  rain_data/YAMUNANAGAR_IMD_district_daily.csv  dashboard IMD daily (fallback / gap fill)

Model: hourly pond water balance for each weir
    dV/dt = P(t) * [A(h) + A_eff] - f * A(h) - spill
    h = V^{-1}(V)  from the design stage-area-volume curve.
"""
from __future__ import annotations

import csv
import json
import math
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
WEIR_DIR = HERE / "weir_data"
RAIN_DIR = HERE / "rain_data"
TZ = "Asia/Kolkata"

START_DATE = date(2026, 7, 15)
END_DATE = date(2026, 12, 17)

GEOM = {
    "W1": dict(
        name="Weir 1", code="CWD013", label="Weir 1 — CWD013 (upstream)",
        crest=2.23, file="beak_cwd013_cat3_current.json",
        stage_fn=lambda v: (np.asarray(v, float) - 4.0) * 0.3125,
        stage_formula="h = (mA − 4) × 0.3125",
        color="#2563eb",
        cal_start=date(2026, 8, 23), cal_end=date(2026, 10, 1),
    ),
    "W2": dict(
        name="Weir 2", code="CWD012", label="Weir 2 — CWD012 (downstream)",
        crest=1.80, file="beak_cwd012_cat3_current.json",
        stage_fn=lambda v: np.asarray(v, float) * 2.5 - 1.25,
        stage_formula="h = V × 2.5 − 1.25",
        color="#dc2626",
        cal_start=date(2026, 8, 23), cal_end=date(2026, 10, 6),
    ),
}

# Calibrated defaults (daily-max RMSE minimisation against the logger)
DEFAULT_PARAMS = {
    "W1": dict(a_eff_ha=160.0, f_loss=0.20),
    "W2": dict(a_eff_ha=250.0, f_loss=0.40),
}

FORCINGS = [
    "IMERG-Early (satellite, bias-corrected)",
    "IMERG-Late (satellite, bias-corrected)",
    "IMERG/CHIRPS blend (bias-corrected)",
    "CHIRPS (bias-corrected)",
    "IMD Yamuna Nagar district",
]

# -----------------------------------------------------------------------------
# Geometry: design stage-area-volume curves (recharge report, README §2-3)
# -----------------------------------------------------------------------------
def area_m2(w: str, h):
    h = np.asarray(h, float)
    if w == "W1":
        hc = np.clip(h, 0.0, 2.23)
        return np.where(hc <= 0.40, 11.0 * hc / 0.40,
                        11.0 + 5.0 * (hc - 0.40) / 1.83) * 1e4
    hc = np.clip(h, 0.0, 1.80)
    return np.where(hc <= 0.10, 7.95 * hc / 0.10, 7.95) * 1e4


def volume_m3(w: str, h):
    h = np.asarray(h, float)
    if w == "W1":
        hc = np.clip(h, 0.0, 2.23)
        return np.where(hc <= 0.40,
                        11e4 * hc ** 2 / (2 * 0.40),
                        11e4 * 0.40 / 2 + 11e4 * (hc - 0.40)
                        + 5e4 * (hc - 0.40) ** 2 / (2 * 1.83))
    hc = np.clip(h, 0.0, 1.80)
    return np.where(hc <= 0.10,
                    7.95e4 * hc ** 2 / (2 * 0.10),
                    7.95e4 * 0.10 / 2 + 7.95e4 * (hc - 0.10))


LOOKUP = {}
for _w in ("W1", "W2"):
    _hg = np.linspace(0.0, GEOM[_w]["crest"], 5001)
    LOOKUP[_w] = (_hg, volume_m3(_w, _hg), area_m2(_w, _hg))

CAPACITY_ML = {w: float(volume_m3(w, GEOM[w]["crest"])) / 1000.0 for w in ("W1", "W2")}


def h_of_v(w: str, V: float) -> float:
    hg, Vg, _ = LOOKUP[w]
    return float(np.interp(V, Vg, hg))


# -----------------------------------------------------------------------------
# Weir logger time series (observed stage)
# -----------------------------------------------------------------------------
def load_observed_hourly(w: str, raw: bool = True) -> pd.Series:
    """Hourly median stage (IST) from 15-min logger records, QC applied.

    QC: record starts 23 Aug 2026; spikes h > 2.5 m removed; negative clipped to 0.
    `raw=True` leaves stages above crest uncapped (so overflow head is visible).
    """
    raw_data = json.loads((WEIR_DIR / GEOM[w]["file"]).read_text(encoding="utf-8"))
    df = pd.DataFrame([(pd.Timestamp(x["timestamp"]), float(x["value"])) for x in raw_data],
                      columns=["t", "v"])
    df["t"] = pd.to_datetime(df["t"], utc=True).dt.tz_convert(TZ)
    df["h"] = GEOM[w]["stage_fn"](df["v"].to_numpy())
    df = df[df["t"] >= pd.Timestamp("2026-08-23", tz=TZ)]
    df = df[df["h"] <= 2.5]
    df["h"] = df["h"].clip(lower=0.0)
    if not raw:
        df["h"] = df["h"].clip(upper=GEOM[w]["crest"])
    return df.set_index("t")["h"].resample("1h").median().dropna()


def observed_daily_max(w: str, obs_hourly: pd.Series | None = None) -> pd.Series:
    if obs_hourly is None:
        obs_hourly = load_observed_hourly(w)
    return obs_hourly.groupby(obs_hourly.index.date).max()


# -----------------------------------------------------------------------------
# Rainfall inputs & hourly construction
# -----------------------------------------------------------------------------
def _all_days(start: date = START_DATE, end: date = END_DATE) -> list[date]:
    return list(pd.date_range(start, end, freq="D").date)


def load_imd_daily() -> dict[date, float]:
    imd: dict[date, float] = {}
    pdf_csv = RAIN_DIR / "IMD_Yamunanagar_daily_from_pdfs.csv"
    for r in csv.DictReader(open(pdf_csv, encoding="utf-8")):
        imd[pd.Timestamp(r["date"]).date()] = float(r["daily_actual_mm"])
    dash_csv = RAIN_DIR / "YAMUNANAGAR_IMD_district_daily.csv"
    for r in csv.DictReader(open(dash_csv, encoding="utf-8-sig")):
        d = pd.Timestamp(r["Date"]).date()
        imd.setdefault(d, float(r["Daily Actual (mm)"]))
    for ds, val in (("2026-08-12", 0.0), ("2026-10-31", 0.0)):
        imd.setdefault(pd.Timestamp(ds).date(), val)
    return imd


def load_gauge_hourly() -> tuple[pd.Series, set[date]]:
    """Return CWD016 hourly totals and the full gauge window dates (6-25 Aug 2026).

    The gauge window spans every calendar day between the first and last recorded
    pulse (20 days); days with no tips inside the window are genuine 0 mm hours and
    must NOT fall back to satellite/IMD rain.
    """
    raw = json.loads((RAIN_DIR / "beak_cwd016_cat9_counter.json").read_text(encoding="utf-8"))
    df = pd.DataFrame([(pd.Timestamp(x["timestamp"]), float(x["value"])) for x in raw],
                      columns=["t", "mm"])
    df["t"] = pd.to_datetime(df["t"], utc=True).dt.tz_convert(TZ)
    df["hour"] = df["t"].dt.floor("h")
    hourly = df.groupby("hour")["mm"].sum()
    d0, d1 = df["t"].dt.date.min(), df["t"].dt.date.max()
    window_days = set(pd.date_range(d0, d1, freq="D").date)
    return hourly, window_days


def load_satellite() -> dict[str, dict[date, float]]:
    out: dict[str, dict[date, float]] = {"IMERG_E": {}, "IMERG_L": {}, "CHIRPS": {}}
    path = RAIN_DIR / "SATELLITE_daily_site_2026-08-06_to_2026-11-01.csv"
    for r in csv.DictReader(open(path, encoding="utf-8-sig")):
        d = pd.Timestamp(r["Date"]).date()
        for key, col in (("IMERG_E", "IMERG_V07_Early_0.1deg_mm"),
                         ("IMERG_L", "IMERG_V07_Late_0.1deg_mm"),
                         ("CHIRPS", "CHIRPS_v2_0.05deg_mm")):
            val = r.get(col, "")
            out[key][d] = float(val) if str(val).strip() != "" else 0.0
    return out


def _daily_to_hourly(day: date, total_mm: float) -> pd.Series:
    idx = pd.date_range(pd.Timestamp(day).tz_localize(TZ), periods=24, freq="h")
    vals = np.zeros(24)
    if total_mm <= 0:
        return pd.Series(vals, index=idx)
    if total_mm < 2.0:
        hrs, wt = [15, 16], np.array([0.4, 0.6])
    else:
        hrs = [13, 14, 15, 16, 17, 18, 19]
        wt = np.array([0.04, 0.08, 0.20, 0.30, 0.22, 0.11, 0.05])
    wt = wt / wt.sum()
    for h, ww in zip(hrs, wt):
        vals[h] = total_mm * ww
    return pd.Series(vals, index=idx)


def bias_factors() -> dict[str, float]:
    gauge_hour, gauge_days = load_gauge_hourly()
    gtot = float(gauge_hour.sum())
    sat = load_satellite()
    res = {}
    for key in ("IMERG_E", "IMERG_L", "CHIRPS"):
        stot = sum(sat[key].get(d, 0.0) for d in gauge_days)
        res[key] = gtot / stot if stot > 0 else 1.0
    blend = {d: (sat["IMERG_E"][d] + sat["CHIRPS"][d]) / 2.0 for d in sat["IMERG_E"]}
    btot = sum(blend.get(d, 0.0) for d in gauge_days)
    res["blend"] = gtot / btot if btot > 0 else 1.0
    return res


def build_hourly_rain(forcing: str = FORCINGS[0], bias_correct: bool = True,
                      use_gauge: bool = True,
                      start_date: date = START_DATE, end_date: date = END_DATE):
    """Return (hourly_rain Series, daily source map, meta dict)."""
    imd = load_imd_daily()
    gauge_hour, gauge_days = load_gauge_hourly()
    sat = load_satellite()
    bf = bias_factors()
    sat_dates = set(sat["IMERG_E"])

    if forcing == "IMD Yamuna Nagar district":
        daily = {d: imd.get(d, 0.0) for d in _all_days()}
        sat_label = "IMD"
        factor = 1.0
    else:
        if forcing.startswith("IMERG-Early"):
            base, key = sat["IMERG_E"], "IMERG_E"; lab = "IMERG-E"
        elif forcing.startswith("IMERG-Late"):
            base, key = sat["IMERG_L"], "IMERG_L"; lab = "IMERG-L"
        elif forcing.startswith("CHIRPS"):
            base, key = sat["CHIRPS"], "CHIRPS"; lab = "CHIRPS"
        else:
            base = {d: (sat["IMERG_E"][d] + sat["CHIRPS"][d]) / 2.0 for d in sat["IMERG_E"]}
            key = "blend"; lab = "IMERG/CHIRPS"
        factor = bf[key] if bias_correct else 1.0
        daily = {d: (base[d] * factor if d in base else imd.get(d, 0.0)) for d in _all_days()}
        sat_label = lab + (" (bias-corrected)" if bias_correct else " (raw)")

    parts, sources = [], {}
    for d in _all_days():
        ts = pd.Timestamp(d).tz_localize(TZ)
        if use_gauge and d in gauge_days:
            idx = pd.date_range(ts, periods=24, freq="h")
            s = gauge_hour.reindex(idx).fillna(0.0)
            sources[d] = "gauge"
        else:
            s = _daily_to_hourly(d, float(daily.get(d, 0.0)))
            sources[d] = sat_label if d in sat_dates and forcing != "IMD Yamuna Nagar district" else "IMD"
        parts.append(s)
    series = pd.concat(parts).sort_index()
    lo = pd.Timestamp(start_date).tz_localize(TZ)
    hi = pd.Timestamp(end_date).tz_localize(TZ) + pd.Timedelta(days=1)
    series = series[(series.index >= lo) & (series.index < hi)]
    meta = dict(forcing=forcing, bias_correct=bias_correct, factor=factor, use_gauge=use_gauge,
                gauge_total_mm=float(gauge_hour.sum()))
    return series, sources, meta


# -----------------------------------------------------------------------------
# Water-balance simulation
# -----------------------------------------------------------------------------
def simulate(w: str, rain_series: pd.Series, a_eff_ha: float, f_loss: float,
             substeps: int = 6) -> pd.DataFrame:
    """Hourly pond water-balance simulation for one weir."""
    crest = GEOM[w]["crest"]
    vmax = float(volume_m3(w, crest))
    hg, Vg, Ag = LOOKUP[w]
    A_eff = float(a_eff_ha) * 1e4
    V = 0.0
    P = rain_series.to_numpy(float)
    n = len(P)
    dt = 1.0 / substeps
    h_arr = np.empty(n)
    V_arr = np.empty(n)
    A_arr = np.empty(n)
    inf_arr = np.empty(n)
    spill_arr = np.empty(n)
    direct_arr = np.empty(n)
    runoff_arr = np.empty(n)
    for i in range(n):
        p_rate = P[i] / 1000.0
        sp = inf = direct = runoff = 0.0
        for _ in range(substeps):
            h = float(np.interp(V, Vg, hg))
            A = float(np.interp(h, hg, Ag))
            d_rain = p_rate * A * dt
            d_run = p_rate * A_eff * dt
            d_inf = f_loss * A * dt / 24.0
            V += d_rain + d_run - d_inf
            direct += d_rain
            runoff += d_run
            inf += d_inf
            if V < 0.0:
                V = 0.0
            if V > vmax:
                sp += V - vmax
                V = vmax
        h = float(np.interp(V, Vg, hg))
        A = float(np.interp(h, hg, Ag))
        h_arr[i] = h
        V_arr[i] = V
        A_arr[i] = A
        inf_arr[i] = inf
        spill_arr[i] = sp
        direct_arr[i] = direct
        runoff_arr[i] = runoff
    return pd.DataFrame({
        "rain_mm": P, "h": h_arr, "V_m3": V_arr, "A_m2": A_arr,
        "direct_m3": direct_arr, "runoff_m3": runoff_arr,
        "infil_m3": inf_arr, "spill_m3": spill_arr,
        "overflow": (spill_arr > 0).astype(float),
    }, index=rain_series.index)


def spearman_corr(a, b) -> float:
    """Spearman rank correlation without requiring scipy."""
    sa = pd.Series(np.asarray(a, float))
    sb = pd.Series(np.asarray(b, float))
    if len(sa) < 2 or sa.nunique() < 2 or sb.nunique() < 2:
        return float("nan")
    return float(sa.rank().corr(sb.rank()))


def comparison_stats(w: str, sim_df: pd.DataFrame, obs_hourly: pd.Series | None = None) -> dict:
    """Daily-maximum + hourly stage comparison over the calibration window of the logger."""
    if obs_hourly is None:
        obs_hourly = load_observed_hourly(w)
    obs_daily = observed_daily_max(w, obs_hourly)
    cal0, cal1 = GEOM[w]["cal_start"], GEOM[w]["cal_end"]
    sim_daily = sim_df["h"].groupby(sim_df.index.date).max()
    common = sorted(d for d in obs_daily.index if d in sim_daily.index and cal0 <= d <= cal1)
    if not common:
        return dict(n_days=0)
    s = np.array([sim_daily[d] for d in common])
    o = np.array([obs_daily[d] for d in common])
    rmse = float(np.sqrt(np.mean((s - o) ** 2)))
    mae = float(np.mean(np.abs(s - o)))
    bias = float(np.mean(s - o))
    corr = float(np.corrcoef(s, o)[0, 1]) if s.std() > 0 and o.std() > 0 else float("nan")
    r2 = float(corr ** 2) if not math.isnan(corr) else float("nan")
    spearman = spearman_corr(s, o)
    nse = float(1 - np.sum((s - o) ** 2) / np.sum((o - o.mean()) ** 2))

    # hourly stage comparison within the calibration window
    lo = pd.Timestamp(cal0).tz_localize(TZ)
    hi = pd.Timestamp(cal1).tz_localize(TZ) + pd.Timedelta(days=1)
    oh = obs_hourly[(obs_hourly.index >= lo) & (obs_hourly.index < hi)]
    sh = sim_df["h"].reindex(oh.index).dropna()
    oh2 = oh.reindex(sh.index)
    if len(sh) >= 2 and sh.std() > 0 and oh2.std() > 0:
        hourly_corr = float(np.corrcoef(sh.to_numpy(float), oh2.to_numpy(float))[0, 1])
        hourly_spearman = spearman_corr(sh.to_numpy(float), oh2.to_numpy(float))
        hourly_rmse = float(np.sqrt(np.mean((sh.to_numpy(float) - oh2.to_numpy(float)) ** 2)))
    else:
        hourly_corr = hourly_spearman = hourly_rmse = float("nan")
    hourly_n = int(len(sh))

    def sub(a: date, b: date):
        ds = [d for d in common if a <= d <= b]
        if len(ds) < 2:
            return None
        ss = np.array([sim_daily[d] for d in ds]); oo = np.array([obs_daily[d] for d in ds])
        return dict(n_days=len(ds), rmse=float(np.sqrt(np.mean((ss - oo) ** 2))),
                    corr=float(np.corrcoef(ss, oo)[0, 1]),
                    nse=float(1 - np.sum((ss - oo) ** 2) / np.sum((oo - oo.mean()) ** 2)),
                    obs_peak_m=float(oo.max()), sim_peak_m=float(ss.max()))

    peak_day = max(common, key=lambda d: obs_daily[d])
    sim_peak_day = max(common, key=lambda d: sim_daily[d])
    return dict(
        n_days=len(common), period_start=str(common[0]), period_end=str(common[-1]),
        rmse=rmse, mae=mae, bias=bias, corr=corr, r2=r2, spearman=spearman, nse=nse,
        hourly_corr=hourly_corr, hourly_spearman=hourly_spearman, hourly_rmse=hourly_rmse,
        hourly_n=hourly_n,
        obs_peak_m=float(obs_daily[peak_day]), obs_peak_date=str(peak_day),
        sim_peak_overlap_m=float(sim_daily[sim_peak_day]), sim_peak_overlap_date=str(sim_peak_day),
        early_period=sub(date(2026, 8, 23), date(2026, 9, 15)),
        late_period=sub(date(2026, 9, 16), date(2026, 10, 6)),
        daily_sim={str(k): float(v) for k, v in sim_daily.items()},
        daily_obs={str(k): float(v) for k, v in obs_daily.items()},
    )


def full_period_summary(w: str, sim_df: pd.DataFrame, rain_series: pd.Series) -> dict:
    daily_max = sim_df["h"].groupby(sim_df.index.date).max()
    mon_mask = sim_df.index.date <= date(2026, 9, 30)
    monsoon = sim_df[mon_mask]
    dmax_mon = daily_max[daily_max.index <= date(2026, 9, 30)]
    total_in = float((sim_df["direct_m3"] + sim_df["runoff_m3"]).sum())
    total_inf = float(sim_df["infil_m3"].sum())
    total_spill = float(sim_df["spill_m3"].sum())
    final_sto = float(sim_df["V_m3"].iloc[-1])
    return dict(
        peak_stage_m=float(sim_df["h"].max()),
        peak_stage_time=str(sim_df["h"].idxmax()),
        peak_storage_ML=float(sim_df["V_m3"].max() / 1000.0),
        monsoon_peak_stage_m=float(monsoon["h"].max()),
        monsoon_mean_daily_max_m=float(dmax_mon.mean()),
        ponded_days_gt_5cm=int((daily_max > 0.05).sum()),
        monsoon_ponded_days_gt_5cm=int((dmax_mon > 0.05).sum()),
        high_stage_days_gt_1m=int((daily_max > 1.0).sum()),
        overflow_hours=int(sim_df["overflow"].sum()),
        overflow_days=int((sim_df.groupby(sim_df.index.date)["overflow"].sum() > 0).sum()),
        inflow_ML=total_in / 1000.0,
        direct_rain_ML=float(sim_df["direct_m3"].sum() / 1000.0),
        catchment_runoff_ML=float(sim_df["runoff_m3"].sum() / 1000.0),
        infiltration_ML=total_inf / 1000.0,
        spill_ML=total_spill / 1000.0,
        final_storage_ML=final_sto / 1000.0,
        water_balance_err_ML=(total_in - total_inf - total_spill - final_sto) / 1000.0,
    )


def build_daily_table(sim1: pd.DataFrame, sim2: pd.DataFrame, rain_series: pd.Series,
                      sources: dict[date, str],
                      obs1: pd.Series | None = None, obs2: pd.Series | None = None) -> pd.DataFrame:
    """Daily simulation + observed summary table (date index)."""
    if obs1 is None:
        obs1 = load_observed_hourly("W1")
    if obs2 is None:
        obs2 = load_observed_hourly("W2")
    o1 = obs1.groupby(obs1.index.date).max()
    o2 = obs2.groupby(obs2.index.date).max()
    rain_daily = rain_series.groupby(rain_series.index.date).sum()
    days = sorted(set(rain_daily.index) | set(sim1.index.date) | set(sim2.index.date))
    rows = []
    for d in days:
        m1 = sim1.index.date == d
        m2 = sim2.index.date == d
        rows.append(dict(
            date=d,
            rain_mm=float(rain_daily.get(d, 0.0)),
            rain_source=sources.get(d, ""),
            rain_max_hourly_mm=float(rain_series[m1].max()) if m1.any() else 0.0,
            sim_w1_max_m=float(sim1["h"][m1].max()) if m1.any() else np.nan,
            sim_w2_max_m=float(sim2["h"][m2].max()) if m2.any() else np.nan,
            sim_w1_storage_max_ML=float(sim1["V_m3"][m1].max() / 1000.0) if m1.any() else np.nan,
            sim_w2_storage_max_ML=float(sim2["V_m3"][m2].max() / 1000.0) if m2.any() else np.nan,
            sim_w1_spill_m3=float(sim1["spill_m3"][m1].sum()) if m1.any() else 0.0,
            sim_w2_spill_m3=float(sim2["spill_m3"][m2].sum()) if m2.any() else 0.0,
            sim_w1_infil_ML=float(sim1["infil_m3"][m1].sum() / 1000.0) if m1.any() else 0.0,
            sim_w2_infil_ML=float(sim2["infil_m3"][m2].sum() / 1000.0) if m2.any() else 0.0,
            obs_w1_max_m=float(o1[d]) if d in o1.index else np.nan,
            obs_w2_max_m=float(o2[d]) if d in o2.index else np.nan,
        ))
    return pd.DataFrame(rows)
