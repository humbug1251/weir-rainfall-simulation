"""Bhagwanpur recharge weirs — monsoon 2026 rainfall-stage simulation (Streamlit).

Run from the repo root:
    streamlit run app.py
"""
from __future__ import annotations

import math
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

import simulation_core as core
import dupuit_core as dc

HERE = Path(__file__).resolve().parent

st.set_page_config(
    page_title="Bhagwanpur Weirs — Rainfall Simulation",
    page_icon="🌧️",
    layout="wide",
    initial_sidebar_state="expanded",
)


def _reset_curve_editors():
    for key in ("dup_curve_W1", "dup_curve_W2"):
        st.session_state.pop(key, None)


def fmt(v, n=2, dash="—"):
    if v is None:
        return dash
    try:
        if isinstance(v, (float, np.floating)) and math.isnan(float(v)):
            return dash
    except Exception:
        pass
    return f"{float(v):.{n}f}"


@st.cache_data(show_spinner=False)
def get_rain(forcing: str, bias_correct: bool, use_gauge: bool,
             start_date: date, end_date: date):
    return core.build_hourly_rain(forcing=forcing, bias_correct=bias_correct,
                                  use_gauge=use_gauge,
                                  start_date=start_date, end_date=end_date)


@st.cache_data(show_spinner=False)
def run_model(forcing: str, bias_correct: bool, use_gauge: bool,
              start_date: date, end_date: date,
              a1: float, f1: float, a2: float, f2: float, substeps: int):
    series, sources, meta = get_rain(forcing, bias_correct, use_gauge, start_date, end_date)
    sim1 = core.simulate("W1", series, a1, f1, substeps=substeps)
    sim2 = core.simulate("W2", series, a2, f2, substeps=substeps)
    return series, sources, meta, sim1, sim2


@st.cache_data(show_spinner=False)
def get_obs(w: str) -> pd.Series:
    return core.load_observed_hourly(w)


@st.cache_data(show_spinner=False)
def run_sensitivity(forcing: str, bias_correct: bool, use_gauge: bool,
                    start_date: date, end_date: date,
                    a1: float, f1: float, a2: float, f2: float, substeps: int):
    rows = []
    for product in core.FORCINGS:
        series, _, _ = get_rain(product, bias_correct if product != "IMD Yamuna Nagar district" else False,
                                use_gauge, start_date, end_date)
        s1 = core.simulate("W1", series, a1, f1, substeps=2)
        s2 = core.simulate("W2", series, a2, f2, substeps=2)
        st1 = core.comparison_stats("W1", s1)
        st2 = core.comparison_stats("W2", s2)
        rows.append(dict(forcing=product, w1_rmse=st1.get("rmse", np.nan),
                         w1_r=st1.get("corr", np.nan), w1_nse=st1.get("nse", np.nan),
                         w2_rmse=st2.get("rmse", np.nan), w2_r=st2.get("corr", np.nan),
                         w2_nse=st2.get("nse", np.nan)))
    return pd.DataFrame(rows)


def daily_figure(daily: pd.DataFrame) -> go.Figure:
    fig = make_subplots(rows=2, cols=1, shared_xaxes=True,
                        row_heights=[0.28, 0.72], vertical_spacing=0.06,
                        subplot_titles=("Daily rainfall (mm)", "Daily maximum weir height (m)"))
    fig.add_trace(go.Bar(x=daily["date"], y=daily["rain_mm"], name="Daily rain (mm)",
                         marker_color="#7dd3fc", marker_line_color="#38bdf8",
                         marker_line_width=0.4, hovertemplate="%{x}<br>Rain %{y:.1f} mm<extra></extra>"),
                  row=1, col=1)
    fig.add_trace(go.Scatter(x=daily["date"], y=daily["sim_w1_max_m"], name="Weir 1 — simulated",
                             mode="lines", line=dict(color="#2563eb", width=2.4),
                             hovertemplate="%{x}<br>Weir 1 sim %{y:.2f} m<extra></extra>"), row=2, col=1)
    fig.add_trace(go.Scatter(x=daily["date"], y=daily["sim_w2_max_m"], name="Weir 2 — simulated",
                             mode="lines", line=dict(color="#dc2626", width=2.4),
                             hovertemplate="%{x}<br>Weir 2 sim %{y:.2f} m<extra></extra>"), row=2, col=1)
    fig.add_trace(go.Scatter(x=daily["date"], y=daily["obs_w1_max_m"], name="Weir 1 — observed",
                             mode="markers", marker=dict(color="white", size=6, line=dict(color="#1d4ed8", width=1.6)),
                             hovertemplate="%{x}<br>Weir 1 obs %{y:.2f} m<extra></extra>"), row=2, col=1)
    fig.add_trace(go.Scatter(x=daily["date"], y=daily["obs_w2_max_m"], name="Weir 2 — observed",
                             mode="markers", marker=dict(color="white", size=6, line=dict(color="#b91c1c", width=1.6)),
                             hovertemplate="%{x}<br>Weir 2 obs %{y:.2f} m<extra></extra>"), row=2, col=1)
    fig.add_hline(y=core.GEOM["W1"]["crest"], line_dash="dash", line_color="#2563eb", opacity=0.35,
                  annotation_text="W1 crest 2.23 m", row=2, col=1)
    fig.add_hline(y=core.GEOM["W2"]["crest"], line_dash="dash", line_color="#dc2626", opacity=0.35,
                  annotation_text="W2 crest 1.80 m", row=2, col=1)
    fig.update_yaxes(range=[0, 2.3], title_text="stage (m)", row=2, col=1)
    fig.update_layout(height=640, margin=dict(l=50, r=20, t=45, b=40),
                      legend=dict(orientation="h", yanchor="bottom", y=1.02, x=1, xanchor="right"),
                      hovermode="x unified", template="plotly_white")
    return fig


def scatter_figure(w: str, daily: pd.DataFrame, stats: dict) -> go.Figure:
    col = "w1" if w == "W1" else "w2"
    sub = daily.dropna(subset=[f"obs_{col}_max_m", f"sim_{col}_max_m"])
    color = "#2563eb" if w == "W1" else "#dc2626"
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=[0, 1.9], y=[0, 1.9], mode="lines", name="1:1",
                             line=dict(color="#64748b", dash="dash", width=1.2)))
    fig.add_trace(go.Scatter(x=sub[f"obs_{col}_max_m"], y=sub[f"sim_{col}_max_m"], mode="markers",
                             name=core.GEOM[w]["name"],
                             marker=dict(color=color, size=8, opacity=0.7, line=dict(color="white", width=0.8)),
                             hovertemplate="obs %{x:.2f} m<br>sim %{y:.2f} m<extra></extra>"))
    fig.update_xaxes(range=[0, 1.9], title="Observed daily max (m)")
    fig.update_yaxes(range=[0, 1.9], title="Simulated daily max (m)")
    fig.update_layout(height=330, margin=dict(l=45, r=10, t=35, b=40),
                      title=dict(text=f"R = {fmt(stats.get('corr'), 2)} · NSE = {fmt(stats.get('nse'), 2)} · "
                                      f"RMSE = {fmt(stats.get('rmse'), 2)} m · n = {stats.get('n_days', 0)}",
                                 font=dict(size=12)),
                      showlegend=False, template="plotly_white")
    return fig


def hourly_overlap_figure(series: pd.Series, sim1: pd.DataFrame, sim2: pd.DataFrame,
                          obs1: pd.Series, obs2: pd.Series) -> go.Figure:
    lo = pd.Timestamp("2026-08-23", tz=core.TZ)
    hi = pd.Timestamp("2026-10-07", tz=core.TZ)
    r = series[(series.index >= lo) & (series.index < hi)]
    s1 = sim1[(sim1.index >= lo) & (sim1.index < hi)]
    s2 = sim2[(sim2.index >= lo) & (sim2.index < hi)]
    o1 = obs1[(obs1.index >= lo) & (obs1.index < hi)]
    o2 = obs2[(obs2.index >= lo) & (obs2.index < hi)]
    fig = make_subplots(rows=2, cols=1, shared_xaxes=True, row_heights=[0.22, 0.78],
                        vertical_spacing=0.07,
                        subplot_titles=("Hourly rainfall (mm/h) — gauge 6–25 Aug, reconstructed outside",
                                        "Hourly stage (m) — simulated vs observed"))
    fig.add_trace(go.Bar(x=r.index, y=r.values, name="Hourly rain", marker_color="#38bdf8",
                         hovertemplate="%{x}<br>%{y:.2f} mm/h<extra></extra>"), row=1, col=1)
    fig.add_trace(go.Scatter(x=s1.index, y=s1["h"], name="Weir 1 sim", line=dict(color="#2563eb", width=1.6)), row=2, col=1)
    fig.add_trace(go.Scatter(x=s2.index, y=s2["h"], name="Weir 2 sim", line=dict(color="#dc2626", width=1.6)), row=2, col=1)
    fig.add_trace(go.Scatter(x=o1.index, y=o1.values, name="Weir 1 obs", mode="lines",
                             line=dict(color="#1d4ed8", width=1.0, dash="dot")), row=2, col=1)
    fig.add_trace(go.Scatter(x=o2.index, y=o2.values, name="Weir 2 obs", mode="lines",
                             line=dict(color="#b91c1c", width=1.0, dash="dot")), row=2, col=1)
    fig.update_yaxes(range=[0, 2.3], title_text="stage (m)", row=2, col=1)
    fig.update_layout(height=580, margin=dict(l=50, r=20, t=45, b=40), legend=dict(orientation="h", y=1.03),
                      hovermode="x unified", template="plotly_white")
    return fig


def gauge_figure() -> go.Figure:
    hourly, _ = core.load_gauge_hourly()
    fig = go.Figure()
    fig.add_trace(go.Bar(x=hourly.index, y=hourly.values, marker_color="#0ea5e9",
                         name="CWD016 hourly rain", hovertemplate="%{x}<br>%{y:.2f} mm<extra></extra>"))
    fig.update_layout(height=320, margin=dict(l=50, r=20, t=35, b=40), template="plotly_white",
                      title=dict(text="Observed tipping-bucket hourly rainfall — CWD016 (6–25 Aug 2026)", font=dict(size=13)),
                      yaxis_title="mm per hour")
    return fig


def observed_figure(obs1: pd.Series, obs2: pd.Series) -> go.Figure:
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=obs1.index, y=obs1.values, name="Weir 1 (CWD013) observed",
                             line=dict(color="#2563eb", width=1.6)))
    fig.add_trace(go.Scatter(x=obs2.index, y=obs2.values, name="Weir 2 (CWD012) observed",
                             line=dict(color="#dc2626", width=1.6)))
    fig.add_hline(y=core.GEOM["W1"]["crest"], line_dash="dash", line_color="#2563eb", opacity=0.35,
                  annotation_text="W1 crest 2.23 m")
    fig.add_hline(y=core.GEOM["W2"]["crest"], line_dash="dash", line_color="#dc2626", opacity=0.35,
                  annotation_text="W2 crest 1.80 m")
    fig.update_layout(height=480, margin=dict(l=50, r=20, t=35, b=40), template="plotly_white",
                      yaxis_title="stage (m)", xaxis_title="datetime (IST)",
                      legend=dict(orientation="h", y=1.05), hovermode="x unified")
    return fig


# -----------------------------------------------------------------------------
# Sidebar
# -----------------------------------------------------------------------------
with st.sidebar:
    st.title("🌧️ Weir Rainfall Simulation")
    st.caption("Bhagwanpur recharge weirs · monsoon 2026 · rainfall → stage")
    st.markdown("### Simulation period (IST)")
    start_date = st.date_input("Start date", value=core.START_DATE,
                               min_value=core.START_DATE, max_value=core.END_DATE)
    end_date = st.date_input("End date", value=core.END_DATE,
                             min_value=core.START_DATE, max_value=core.END_DATE)
    if end_date < start_date:
        st.error("End date must be on/after start date.")
        st.stop()

    st.markdown("### Rainfall input")
    forcing = st.selectbox("Daily rainfall outside the gauge window", core.FORCINGS, index=0)
    bias_correct = st.checkbox("Bias-correct satellite to CWD016 gauge window", value=True,
                               disabled=forcing == "IMD Yamuna Nagar district",
                               help="Satellite daily totals are scaled so their total over the gauge rain days (6–25 Aug) matches the observed gauge (192.75 mm).")
    use_gauge = st.checkbox("Use observed CWD016 hourly rain (6–25 Aug)", value=True)

    st.markdown("### Model parameters")
    with st.expander("Weir 1 — CWD013 (upstream)", expanded=True):
        a1 = st.number_input("Effective catchment A_eff (ha)", min_value=10.0, max_value=600.0,
                             value=float(core.DEFAULT_PARAMS["W1"]["a_eff_ha"]), step=5.0, key="a1")
        f1 = st.number_input("Bed loss f (m/day)", min_value=0.01, max_value=2.0,
                             value=float(core.DEFAULT_PARAMS["W1"]["f_loss"]), step=0.01,
                             format="%.2f", key="f1")
    with st.expander("Weir 2 — CWD012 (downstream)", expanded=True):
        a2 = st.number_input("Effective catchment A_eff (ha)", min_value=10.0, max_value=600.0,
                             value=float(core.DEFAULT_PARAMS["W2"]["a_eff_ha"]), step=5.0, key="a2")
        f2 = st.number_input("Bed loss f (m/day)", min_value=0.01, max_value=2.0,
                             value=float(core.DEFAULT_PARAMS["W2"]["f_loss"]), step=0.01,
                             format="%.2f", key="f2")
    if st.button("Reset to calibrated defaults"):
        st.session_state["a1"] = float(core.DEFAULT_PARAMS["W1"]["a_eff_ha"])
        st.session_state["f1"] = float(core.DEFAULT_PARAMS["W1"]["f_loss"])
        st.session_state["a2"] = float(core.DEFAULT_PARAMS["W2"]["a_eff_ha"])
        st.session_state["f2"] = float(core.DEFAULT_PARAMS["W2"]["f_loss"])
        st.rerun()

    st.markdown("### Dupuit–Thiem parameters")
    K = st.number_input("Hydraulic conductivity K (m/day)", min_value=0.1, max_value=20.0,
                        value=3.0, step=0.1, key="K")
    R = st.number_input("Radius of influence R (m)", min_value=100.0, max_value=1000.0,
                        value=250.0, step=10.0, key="R")
    f_dup = st.number_input("Infiltration rate f for supply (m/day)", min_value=0.001, max_value=0.5,
                            value=0.021, step=0.001, format="%.3f", key="f_dup",
                            help="0.021 = measured night recession; 0.10 = field estimate; 0.28 = old dashboard.")
    dup_days = st.number_input("Period for annualised display (days)", min_value=1, max_value=3650,
                               value=100, step=1, key="dup_days")
    st.caption("Fixed per Methods: h0 = b = 10 m, h_w = 20 + stage.")

    with st.expander("Advanced / model details"):
        substeps = st.select_slider("Substeps per hour", options=[1, 2, 4, 6], value=6)
        st.caption("Design crests: Weir 1 2.23 m (capacity 269.1 ML), Weir 2 1.80 m (139.1 ML). "
                   "Simulation starts dry on 15 Jul 2026. Logger calibration window: 23 Aug – 1 Oct (W1), "
                   "23 Aug – 6 Oct (W2).")
    st.caption("Editable A_eff includes catchment area × runoff coefficient. "
               "See Method & formulas tab for assumptions and caveats.")

# -----------------------------------------------------------------------------
# Compute
# -----------------------------------------------------------------------------
with st.spinner("Running hourly water-balance simulation…"):
    series, sources, rain_meta, sim1, sim2 = run_model(
        forcing, bias_correct, use_gauge, start_date, end_date,
        a1, f1, a2, f2, substeps)
    obs1, obs2 = get_obs("W1"), get_obs("W2")
    stats1 = core.comparison_stats("W1", sim1, obs1)
    stats2 = core.comparison_stats("W2", sim2, obs2)
    full1 = core.full_period_summary("W1", sim1, series)
    full2 = core.full_period_summary("W2", sim2, series)
    daily = core.build_daily_table(sim1, sim2, series, sources, obs1, obs2)

rain_daily = series.groupby(series.index.date).sum()
rain_total = float(rain_daily.sum())
mon_days = [d for d in rain_daily.index if d <= date(2026, 9, 30)]
rain_mon = float(rain_daily.loc[mon_days].sum()) if mon_days else 0.0

# -----------------------------------------------------------------------------
# Header
# -----------------------------------------------------------------------------
st.markdown("## Bhagwanpur recharge weirs — Monsoon 2026 rainfall simulation")
st.markdown(
    "Hourly rainfall-driven pond water-balance model for the two gabion recharge weirs — "
    "**Weir 1 (upstream, CWD013)** and **Weir 2 (downstream, CWD012)** — at Bhagwanpur, Bilaspur, "
    "Haryana (30.41969° N, 77.38835° E). Calibrated against the logger time series."
)
st.caption(f"Period: {start_date} → {end_date} · Rainfall input: {forcing}"
           + (f" · bias factor {rain_meta['factor']:.3f}" if rain_meta['bias_correct'] else "")
           + f" · gauge window: {rain_meta['gauge_total_mm']:.2f} mm")

tab_overview, tab_cal, tab_hourly, tab_dupuit, tab_obs, tab_tables, tab_method = st.tabs(
    ["Overview", "Calibration & stats", "Hourly rain", "Dupuit recharge", "Weir time series",
     "Daily table & downloads", "Method & formulas"])

# -----------------------------------------------------------------------------
# Tab 1 — Overview
# -----------------------------------------------------------------------------
with tab_overview:
    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("Rainfall in period", f"{rain_total:.1f} mm",
              help="Sum of the hourly rainfall forcing over the selected period.")
    c1.caption(f"Monsoon (15 Jul–30 Sep): {rain_mon:.1f} mm")
    c2.metric("Weir 1 peak simulated", f"{full1['peak_stage_m']:.2f} m",
              help=full1["peak_stage_time"])
    c2.caption(f"{full1['peak_storage_ML']:.1f} ML · {full1['peak_stage_time'][:16]}")
    c3.metric("Weir 2 peak simulated", f"{full2['peak_stage_m']:.2f} m",
              help=full2["peak_stage_time"])
    c3.caption(f"{full2['spill_ML']:.1f} ML spilled · {full2['peak_stage_time'][:16]}")
    c4.metric("Weir 2 fit (logger)", f"NSE {stats2.get('nse', np.nan):.2f}",
              help="Nash–Sutcliffe efficiency on daily maximum stage, 23 Aug – 6 Oct 2026.")
    c4.caption(f"R {stats2.get('corr', np.nan):.2f} · RMSE {stats2.get('rmse', np.nan):.2f} m · n={stats2.get('n_days', 0)}")
    c5.metric("Weir 1 fit (logger)", f"R {stats1.get('corr', np.nan):.2f}",
              help="Full-period NSE is negative due to the drifting Weir 1 logger baseline; early-period NSE is shown on the stats tab.")
    c5.caption(f"early period NSE {stats1.get('early_period', {}).get('nse', float('nan')):.2f} · "
               f"hourly R {stats1.get('hourly_corr', float('nan')):.2f}")

    st.plotly_chart(daily_figure(daily), width="stretch")
    st.info("Simulated lines show the daily maximum pond stage; circles show the daily maximum of the observed "
            "logger hourly medians. Bars at the top are daily rainfall for the selected forcing. "
            "Observed Weir 1 record ends 1 Oct 2026; Weir 2 ends 6 Oct 2026 for the calibration window.")

    with st.expander("Water balance summary (selected period)"):
        wb = pd.DataFrame([
            ["Inflow — direct rain on pond (ML)", full1["direct_rain_ML"], full2["direct_rain_ML"]],
            ["Inflow — catchment runoff (ML)", full1["catchment_runoff_ML"], full2["catchment_runoff_ML"]],
            ["Infiltration / seepage (ML)", full1["infiltration_ML"], full2["infiltration_ML"]],
            ["Spill over crest (ML)", full1["spill_ML"], full2["spill_ML"]],
            ["Final storage (ML)", full1["final_storage_ML"], full2["final_storage_ML"]],
            ["Water-balance error (ML)", full1["water_balance_err_ML"], full2["water_balance_err_ML"]],
        ], columns=["Quantity", "Weir 1", "Weir 2"])
        st.dataframe(wb.style.format({"Weir 1": "{:.2f}", "Weir 2": "{:.2f}"}), hide_index=True, width="stretch")

# -----------------------------------------------------------------------------
# Tab 2 — Calibration & stats
# -----------------------------------------------------------------------------
with tab_cal:
    st.subheader("Observed vs simulated daily maximum stage")
    sc1, sc2 = st.columns(2)
    with sc1:
        st.plotly_chart(scatter_figure("W1", daily, stats1), width="stretch")
    with sc2:
        st.plotly_chart(scatter_figure("W2", daily, stats2), width="stretch")

    st.markdown("#### Performance statistics")
    rows = [
        ["Overlap period", f"{stats1.get('period_start')} → {stats1.get('period_end')}",
         f"{stats2.get('period_start')} → {stats2.get('period_end')}"],
        ["Days with observations", stats1.get("n_days", 0), stats2.get("n_days", 0)],
        ["RMSE (m)", fmt(stats1.get("rmse"), 3), fmt(stats2.get("rmse"), 3)],
        ["MAE (m)", fmt(stats1.get("mae"), 3), fmt(stats2.get("mae"), 3)],
        ["Bias sim − obs (m)", fmt(stats1.get("bias"), 3), fmt(stats2.get("bias"), 3)],
        ["Pearson R (daily max)", fmt(stats1.get("corr"), 3), fmt(stats2.get("corr"), 3)],
        ["R² (daily max)", fmt(stats1.get("r2"), 3), fmt(stats2.get("r2"), 3)],
        ["Spearman rank R (daily max)", fmt(stats1.get("spearman"), 3), fmt(stats2.get("spearman"), 3)],
        ["Hourly stage Pearson R", f"{fmt(stats1.get('hourly_corr'), 3)} ({stats1.get('hourly_n', 0)} h)",
         f"{fmt(stats2.get('hourly_corr'), 3)} ({stats2.get('hourly_n', 0)} h)"],
        ["Hourly stage Spearman R", fmt(stats1.get("hourly_spearman"), 3), fmt(stats2.get("hourly_spearman"), 3)],
        ["Hourly stage RMSE (m)", fmt(stats1.get("hourly_rmse"), 3), fmt(stats2.get("hourly_rmse"), 3)],
        ["Nash–Sutcliffe NSE (daily max)", fmt(stats1.get("nse"), 3), fmt(stats2.get("nse"), 3)],
    ]
    e1, e2 = stats1.get("early_period") or {}, stats2.get("early_period") or {}
    rows.append(["Early period 23 Aug–15 Sep — NSE / R / RMSE",
                 f"{fmt(e1.get('nse'))} / {fmt(e1.get('corr'))} / {fmt(e1.get('rmse'))}",
                 f"{fmt(e2.get('nse'))} / {fmt(e2.get('corr'))} / {fmt(e2.get('rmse'))}"])
    rows.append(["Peak observed daily max (m)",
                 f"{fmt(stats1.get('obs_peak_m'))} on {stats1.get('obs_peak_date')}",
                 f"{fmt(stats2.get('obs_peak_m'))} on {stats2.get('obs_peak_date')}"])
    rows.append(["Peak simulated on overlap (m)",
                 f"{fmt(stats1.get('sim_peak_overlap_m'))} on {stats1.get('sim_peak_overlap_date')}",
                 f"{fmt(stats2.get('sim_peak_overlap_m'))} on {stats2.get('sim_peak_overlap_date')}"])
    st.dataframe(pd.DataFrame(rows, columns=["Metric", "Weir 1 (CWD013)", "Weir 2 (CWD012)"]),
                 hide_index=True, width="stretch")

    # combined correlation over both weirs' daily-max calibration records
    c_obs, c_sim = [], []
    for w, col in (("W1", "w1"), ("W2", "w2")):
        sub = daily.dropna(subset=[f"obs_{col}_max_m", f"sim_{col}_max_m"]).copy()
        sub["_d"] = pd.to_datetime(sub["date"]).dt.date
        sub = sub[(sub["_d"] >= core.GEOM[w]["cal_start"]) & (sub["_d"] <= core.GEOM[w]["cal_end"])]
        c_obs.extend(sub[f"obs_{col}_max_m"].tolist())
        c_sim.extend(sub[f"sim_{col}_max_m"].tolist())
    if len(c_obs) >= 2 and np.std(c_obs) > 0 and np.std(c_sim) > 0:
        comb_r = float(np.corrcoef(c_sim, c_obs)[0, 1])
        comb_sp = core.spearman_corr(c_sim, c_obs)
        st.info(f"**Combined correlation (both weirs, daily-max records pooled):** "
                f"Pearson R = **{comb_r:.3f}**, R² = {comb_r ** 2:.3f}, Spearman = {comb_sp:.3f} "
                f"(n = {len(c_obs)} station-days).")
    st.warning(
        "**Weir 1 logger baseline drift:** the observed dry-stage floor rises over the record "
        "(~0.02 m on 23–26 Aug → ~0.30 m in early Sep → ~0.41 m from 14 Sep onwards). A single lumped "
        "model cannot follow a drifting logger datum, so full-period Weir 1 NSE is negative; the early "
        "period (23 Aug–15 Sep) fits much better (NSE ≈ 0.31, R ≈ 0.62). Weir 2 is clean: full-period "
        "R ≈ 0.82, NSE ≈ 0.65 (early period NSE ≈ 0.76, R ≈ 0.87)."
    )

    st.markdown("#### Parameters & full-period water balance")
    params = pd.DataFrame([
        ["Effective catchment A_eff (ha)", a1, a2, "Calibrated lumped parameter (includes runoff coefficient)"],
        ["Bed loss f (m/day)", f1, f2, "Calibrated loss on wetted pond area"],
        ["Design crest (m)", core.GEOM["W1"]["crest"], core.GEOM["W2"]["crest"], "Above pond bed"],
        ["Capacity at crest (ML)", core.CAPACITY_ML["W1"], core.CAPACITY_ML["W2"], "Design V(h)"],
        ["Peak simulated stage (m)", full1["peak_stage_m"], full2["peak_stage_m"],
         f"{full1['peak_stage_time'][:16]} / {full2['peak_stage_time'][:16]}"],
        ["Peak storage (ML)", full1["peak_storage_ML"], full2["peak_storage_ML"], ""],
        ["Monsoon peak stage (m)", full1["monsoon_peak_stage_m"], full2["monsoon_peak_stage_m"], "15 Jul – 30 Sep"],
        ["Monsoon mean daily max (m)", full1["monsoon_mean_daily_max_m"], full2["monsoon_mean_daily_max_m"], ""],
        ["Ponded days > 5 cm (full / monsoon)",
         f"{full1['ponded_days_gt_5cm']} / {full1['monsoon_ponded_days_gt_5cm']}",
         f"{full2['ponded_days_gt_5cm']} / {full2['monsoon_ponded_days_gt_5cm']}", ""],
        ["Days > 1.0 m", full1["high_stage_days_gt_1m"], full2["high_stage_days_gt_1m"], ""],
        ["Total inflow (ML)", full1["inflow_ML"], full2["inflow_ML"], "Direct rain + catchment runoff"],
        ["Infiltration / seepage (ML)", full1["infiltration_ML"], full2["infiltration_ML"], "∫ f·A(h) dt"],
        ["Spill over crest (ML)", full1["spill_ML"], full2["spill_ML"],
         f"W2: {full2['overflow_days']} days / {full2['overflow_hours']} h at crest"],
        ["Final storage (ML)", full1["final_storage_ML"], full2["final_storage_ML"], "At end of selected period"],
    ], columns=["Quantity", "Weir 1", "Weir 2", "Notes"])
    st.dataframe(params, hide_index=True, width="stretch")

    st.markdown("#### Rainfall-product sensitivity (same calibrated parameters, alternate rainfall inputs)")
    if st.button("Run sensitivity (5 rainfall products)"):
        with st.spinner("Simulating all rainfall products…"):
            sens = run_sensitivity(forcing, bias_correct, use_gauge, start_date, end_date,
                                   a1, f1, a2, f2, substeps)
        st.dataframe(sens.style.format({
            "w1_rmse": "{:.3f}", "w1_r": "{:.2f}", "w1_nse": "{:.2f}",
            "w2_rmse": "{:.3f}", "w2_r": "{:.2f}", "w2_nse": "{:.2f}"}), hide_index=True, width="stretch")
    else:
        st.caption("Click the button to compare how the same calibrated model performs when the daily rainfall "
                   "outside the 6–25 Aug gauge window is taken from another rainfall product.")

# -----------------------------------------------------------------------------
# Tab 3 — Hourly rain
# -----------------------------------------------------------------------------
with tab_hourly:
    st.subheader("Hourly rainfall")
    st.plotly_chart(gauge_figure(), width="stretch")
    hourly_g, _ = core.load_gauge_hourly()
    g1, g2, g3 = st.columns(3)
    g1.metric("Gauge window total (6–25 Aug)", f"{hourly_g.sum():.2f} mm")
    g2.metric("Peak gauge hour", f"{hourly_g.max():.2f} mm/h")
    g2.caption(str(hourly_g.idxmax()))
    g3.metric("Bias correction factor (IMERG-E)", f"{core.bias_factors()['IMERG_E']:.3f}")
    st.caption("This 20-day window is the only measured hourly rainfall in the project. Outside it, daily "
               "satellite/IMD rainfall is disaggregated to hourly with a 7-hour storm hyetograph.")
    st.plotly_chart(hourly_overlap_figure(series, sim1, sim2, obs1, obs2), width="stretch")
    src_counts = pd.Series(list(sources.values())).value_counts().rename_axis("source").reset_index(name="days")
    st.markdown("#### Rainfall source days in the selected period")
    st.dataframe(src_counts, hide_index=True, width="stretch")

# -----------------------------------------------------------------------------
# Tab 4 — Dupuit–Thiem recharge (editable A(h), like rechargecalucation)
# -----------------------------------------------------------------------------
with tab_dupuit:
    st.subheader("Dupuit–Thiem recharge from the weir stage series")
    st.markdown(
        "Compute aquifer acceptance **Q** from the pond stage of each weir using the same method as the "
        "companion **rechargecalucation** app: "
        "`Q_Dupuit = πK((20+h)² − 10²) / ln(R/r)` and `Q_Thiem = 2πK·10·(10+h) / ln(R/r)`, "
        "with `r = √(A/π)` from the stage–area curve. "
        "**Recharge = min(infiltration supply A·f, Dupuit acceptance Q).**"
    )

    with st.expander("Editable stage–area curves A(h) — control points (stage m, area ha)", expanded=True):
        st.caption("Piecewise linear between rows. Detailed default = the report design curves: "
                   "Weir 1 11 ha at 0.40 m ramping linearly to 16 ha at crest 2.23 m; "
                   "Weir 2 7.95 ha at 0.10 m and held flat to 1.80 m (the design assumes the shallow pond "
                   "is fully spread by 10 cm). The flat W2 segment is a design assumption, not a physical "
                   "limit. Choose the siltation preset to let W2 grow to 10 ha at crest, or add/edit rows freely.")
        preset = st.radio("Curve preset", list(dc.CURVE_PRESETS.keys()), horizontal=True,
                          key="dup_curve_preset", on_change=_reset_curve_editors)
        rc1, rc2 = st.columns([4, 1])
        with rc2:
            if st.button("Reset table to preset defaults", key="reset_dup_curves"):
                _reset_curve_editors()
                st.rerun()
        curve_editor = {}
        ce1, ce2 = st.columns(2)
        for col, w in ((ce1, "W1"), (ce2, "W2")):
            with col:
                st.markdown(f"**{core.GEOM[w]['label']}** — crest {core.GEOM[w]['crest']:g} m")
                curve_editor[w] = st.data_editor(
                    dc.preset_curve_df(preset, w), num_rows="dynamic", key=f"dup_curve_{w}",
                    column_config={
                        dc.COL_H: st.column_config.NumberColumn("Stage h (m)", min_value=0.0,
                                                               max_value=core.GEOM[w]["crest"], step=0.01, format="%.2f"),
                        dc.COL_A: st.column_config.NumberColumn("Area (ha)", min_value=0.0, step=0.1, format="%.2f"),
                    }, width="stretch",
                )
    curves = {}
    for w in ("W1", "W2"):
        stages, areas, issues, warns = dc.normalize_curve(curve_editor[w])
        if issues:
            st.error(f"{core.GEOM[w]['name']} curve issue: {' '.join(issues)} — falling back to default curve.")
            stages, areas, _, _ = dc.normalize_curve(dc.default_curve_df(w))
        elif warns:
            st.caption(f"{core.GEOM[w]['name']}: " + " ".join(warns))
        curves[w] = (stages, areas)

    # stage relationship curves (default view): A(h), V(h), Q(h), infiltration vs stage
    fig_rel = make_subplots(rows=2, cols=2,
                            subplot_titles=("Pond area A(h) — ha", "Stored volume V(h) — ML",
                                            "Dupuit & Thiem Q(h) — ML/day", "Infiltration supply A(h)·f — ML/day"))
    for w in ("W1", "W2"):
        st_w, ar_w = curves[w]
        col = core.GEOM[w]["color"]
        nm = core.GEOM[w]["name"]
        crest_w = float(core.GEOM[w]["crest"])
        hg = np.linspace(0.0, crest_w, 300)
        A_g = dc.area_ha(hg, st_w, ar_w)
        V_g = dc.volume_m3(hg, st_w, ar_w) / 1000.0
        qd, qt = dc.dupuit_thiem_m3_day(hg, st_w, ar_w, K, R)
        inf = A_g * 1e4 * f_dup / 1000.0
        fig_rel.add_trace(go.Scatter(x=hg, y=A_g, name=f"{nm} A(h)", line=dict(color=col, width=2),
                                     legendgroup=nm), row=1, col=1)
        fig_rel.add_trace(go.Scatter(x=hg, y=V_g, name=f"{nm} V(h)", line=dict(color=col, width=2),
                                     legendgroup=nm, showlegend=False), row=1, col=2)
        fig_rel.add_trace(go.Scatter(x=hg, y=qd / 1000.0, name=f"{nm} Dupuit", line=dict(color=col, width=2),
                                     legendgroup=nm, showlegend=False), row=2, col=1)
        fig_rel.add_trace(go.Scatter(x=hg, y=qt / 1000.0, name=f"{nm} Thiem", line=dict(color=col, width=1.4, dash="dot"),
                                     legendgroup=nm, showlegend=False), row=2, col=1)
        fig_rel.add_trace(go.Scatter(x=hg, y=inf, name=f"{nm} infiltration", line=dict(color=col, width=1.6, dash="dash"),
                                     legendgroup=nm, showlegend=False), row=2, col=2)
    fig_rel.update_xaxes(title_text="stage h (m)")
    fig_rel.update_layout(height=460, margin=dict(l=45, r=15, t=45, b=40), template="plotly_white",
                          legend=dict(orientation="h", y=1.04),
                          title=dict(text=f"Stage relationship — design curves, K={K:g} m/day, R={R:g} m, f={f_dup:.3f} m/day", font=dict(size=13)))
    st.plotly_chart(fig_rel, width="stretch")

    st.markdown("#### Stage series to use for Dupuit–Thiem")
    stage_source = st.radio(
        "Stage source", ["Simulated stage (from the rainfall model)", "Observed logger stage"],
        horizontal=True, key="dup_stage_source",
        help="Simulated stage uses this app's rainfall-driven model over the selected period. "
             "Observed logger stage uses the measured 15-min logger hourly medians (Weir 1 ends 1 Oct; "
             "Weir 2 continues past 6 Oct within the selected period).",
    )
    if stage_source.startswith("Simulated"):
        dup_hourly = {"W1": sim1["h"], "W2": sim2["h"]}
        stage_src_label = "Simulated stage (rainfall model)"
    else:
        lo = pd.Timestamp(start_date).tz_localize(core.TZ)
        hi = pd.Timestamp(end_date).tz_localize(core.TZ) + pd.Timedelta(days=1)
        dup_hourly = {}
        for w in ("W1", "W2"):
            oh = obs1.clip(upper=core.GEOM[w]["crest"]) if w == "W1" else obs2.clip(upper=core.GEOM[w]["crest"])
            dup_hourly[w] = oh[(oh.index >= lo) & (oh.index < hi)]
        stage_src_label = "Observed logger stage"

    dup_frames = {}
    dup_sum = {}
    for w in ("W1", "W2"):
        stages, areas = curves[w]
        dup_frames[w] = dc.compute_hourly_dupuit(dup_hourly[w], stages, areas, K, R, f_dup)
        dup_sum[w] = dc.summarize(dup_frames[w])
    comb = dc.combined_summary(dup_frames["W1"], dup_frames["W2"], dup_sum["W1"], dup_sum["W2"])

    st.caption(f"Stage source: **{stage_src_label}** · selected period {start_date} → {end_date} · "
               f"K = {K:g} m/day · R = {R:g} m · h0 = b = 10 m · f = {f_dup:.3f} m/day")
    if stage_source == "Observed logger stage":
        st.caption("Tip: set the simulation End date to **6 Oct 2026** to reproduce the final-report / "
                   "rechargecalucation window (Weir 2 logger data continues past 6 Oct at a low dry-stage reading).")
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Dupuit total — both weirs", f"{comb['qd_total_ml']:.1f} ML",
              f"W1 {dup_sum['W1']['qd_total_ml']:.1f} + W2 {dup_sum['W2']['qd_total_ml']:.1f}")
    m2.metric("Thiem total — both weirs", f"{comb['qt_total_ml']:.1f} ML")
    m3.metric("Infiltration supply — both", f"{comb['infil_total_ml']:.1f} ML",
              f"f = {f_dup:.3f} m/day")
    m4.metric("Recharge = min(supply, Dupuit)", f"{comb['recharge_total_ml']:.1f} ML",
              f"Peak combined storage {comb['peak_storage_ml']:.1f} ML")

    dup_table = pd.DataFrame([
        ["Hours in series", dup_sum["W1"]["hours"], dup_sum["W2"]["hours"]],
        ["First hour", dup_sum["W1"]["first_date"], dup_sum["W2"]["first_date"]],
        ["Last hour", dup_sum["W1"]["last_date"], dup_sum["W2"]["last_date"]],
        ["Max stage h (m)", dup_sum["W1"]["max_stage"], dup_sum["W2"]["max_stage"]],
        ["Max stored volume (ML)", dup_sum["W1"]["max_volume_ml"], dup_sum["W2"]["max_volume_ml"]],
        ["Max Dupuit Q (ML/day)", dup_sum["W1"]["max_qd_ml_day"], dup_sum["W2"]["max_qd_ml_day"]],
        ["Dupuit total (ML)", dup_sum["W1"]["qd_total_ml"], dup_sum["W2"]["qd_total_ml"]],
        ["Thiem total (ML)", dup_sum["W1"]["qt_total_ml"], dup_sum["W2"]["qt_total_ml"]],
        ["Infiltration supply (ML)", dup_sum["W1"]["infil_total_ml"], dup_sum["W2"]["infil_total_ml"]],
        ["Recharge = min(supply, Dupuit) (ML)", dup_sum["W1"]["recharge_total_ml"], dup_sum["W2"]["recharge_total_ml"]],
        ["Invalid hours (r ≥ R)", dup_sum["W1"]["invalid_hours"], dup_sum["W2"]["invalid_hours"]],
    ], columns=["Quantity", "Weir 1 (CWD013)", "Weir 2 (CWD012)"])
    st.dataframe(dup_table, hide_index=True, width="stretch")
    if comb["invalid_hours"] > 0:
        st.warning(f"{comb['invalid_hours']} hour(s) have equivalent radius r ≥ R (ln(R/r) invalid) — "
                   "these are flagged and treated as 0 in totals. Increase R or check the A(h) curve.")

    # charts: stage, Q(t), cumulative recharge
    fig_dup = make_subplots(rows=3, cols=1, shared_xaxes=True,
                            subplot_titles=("Stage h(t) — m", "Dupuit–Thiem Q(t) — ML/day",
                                            "Cumulative recharge — ML"),
                            vertical_spacing=0.07, row_heights=[0.28, 0.36, 0.36])
    for w in ("W1", "W2"):
        d = dup_frames[w]
        if len(d) == 0:
            continue
        col = core.GEOM[w]["color"]
        nm = core.GEOM[w]["name"]
        fig_dup.add_trace(go.Scatter(x=d["hour"], y=d["h"], name=f"{nm} stage h",
                                     line=dict(color=col, width=1.5),
                                     hovertemplate=f"{nm} h: %{{y:.2f}} m<extra></extra>"), row=1, col=1)
        fig_dup.add_trace(go.Scatter(x=d["hour"], y=d["qd_ml_day"], name=f"{nm} Dupuit Q",
                                     line=dict(color=col, width=1.5),
                                     hovertemplate=f"{nm} Dupuit: %{{y:.2f}} ML/day<extra></extra>"), row=2, col=1)
        fig_dup.add_trace(go.Scatter(x=d["hour"], y=d["qt_ml_day"], name=f"{nm} Thiem Q",
                                     line=dict(color=col, width=1.2, dash="dot"),
                                     hovertemplate=f"{nm} Thiem: %{{y:.2f}} ML/day<extra></extra>"), row=2, col=1)
        fig_dup.add_trace(go.Scatter(x=d["hour"], y=d["cum_qd_ml"], name=f"{nm} cum Dupuit",
                                     line=dict(color=col, width=1.8),
                                     hovertemplate=f"{nm} cum Dupuit: %{{y:.1f}} ML<extra></extra>"), row=3, col=1)
        fig_dup.add_trace(go.Scatter(x=d["hour"], y=d["cum_infil_ml"], name=f"{nm} cum infiltration",
                                     line=dict(color=col, width=1.3, dash="dash"),
                                     hovertemplate=f"{nm} cum infiltration: %{{y:.1f}} ML<extra></extra>"), row=3, col=1)
        fig_dup.add_trace(go.Scatter(x=d["hour"], y=d["cum_recharge_ml"], name=f"{nm} cum recharge=min",
                                     line=dict(color=col, width=1.5, dash="dot"),
                                     hovertemplate=f"{nm} cum recharge: %{{y:.1f}} ML<extra></extra>"), row=3, col=1)
    fig_dup.update_yaxes(title_text="stage (m)", row=1, col=1)
    fig_dup.update_yaxes(title_text="ML/day", row=2, col=1)
    fig_dup.update_yaxes(title_text="ML", row=3, col=1)
    fig_dup.update_layout(height=760, margin=dict(l=50, r=20, t=45, b=40), template="plotly_white",
                          legend=dict(orientation="h", y=1.03), hovermode="x unified")
    st.plotly_chart(fig_dup, width="stretch")
    st.caption("Q_Dupuit = πK((20+h)² − 10²) / ln(R/r) · Q_Thiem = 2πK·10·(10+h) / ln(R/r) · r = √(A/π). "
               "Storage is a state; recharge is a flux — do not add them.")

    st.markdown("#### Hourly Dupuit–Thiem table & CSV downloads")
    dcols = ["hour", "h", "A_ha", "A_m2", "r_m", "V_ml", "qd_ml_day", "qt_ml_day",
             "infil_ml_day", "recharge_ml_day", "cum_qd_ml", "cum_qt_ml", "cum_infil_ml", "cum_recharge_ml"]
    for w in ("W1", "W2"):
        d = dup_frames[w]
        with st.expander(f"{core.GEOM[w]['label']} — {len(d):,} hourly rows", expanded=False):
            if len(d):
                disp = d[dcols].tail(168).copy()
                for c in dcols:
                    if c != "hour":
                        disp[c] = disp[c].astype(float).round(3)
                st.dataframe(disp, hide_index=True, width="stretch", height=260)
                st.caption("Showing last 168 hourly rows; download has the complete series.")
                st.download_button(
                    f"Download {core.GEOM[w]['name'].replace(' ', '_').lower()}_dupuit_hourly.csv",
                    d.to_csv(index=False).encode("utf-8"),
                    file_name=f"{core.GEOM[w]['name'].replace(' ', '_').lower()}_dupuit_hourly.csv",
                    mime="text/csv", key=f"dl_dup_{w}")
            else:
                st.info("No stage data in the selected period for this weir.")

    st.markdown("### Stage calculator (editable curves + K, R, f)")
    cc1, cc2 = st.columns([1, 1])
    with cc1:
        calc_w = st.selectbox("Weir", ["W1", "W2"],
                              format_func=lambda w: core.GEOM[w]["label"], key="dup_calc_w")
    crest_w = float(core.GEOM[calc_w]["crest"])
    with cc2:
        h_sel = st.number_input(f"Stage h (m) — max {crest_w:g} m", min_value=0.0, max_value=crest_w,
                                value=float(min(0.50, crest_w)), step=0.01, format="%.2f",
                                key=f"dup_hsel_{calc_w}")
    stages_sel, areas_sel = curves[calc_w]
    mm = dc.stage_metrics(h_sel, stages_sel, areas_sel, K, R, f_dup, crest_w, days=dup_days)
    if mm["r_ge_R"]:
        st.error(f"Equivalent radius r = {mm['r']:.1f} m is ≥ R = {R:g} m — ln(R/r) invalid; "
                 "increase R or adjust the A(h) curve.")
    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Pond area A(h)", f"{mm['A_ha']:.2f} ha", f"{mm['A_m2']:,.0f} m²")
    k2.metric("Stored volume V(h)", f"{mm['V_ml']:.1f} ML")
    k3.metric("Equivalent radius r", f"{mm['r']:.1f} m", "r = √(A/π)")
    k4.metric("Infiltration supply", f"{mm['infil_ml_day']:.2f} ML/day", f"f = {f_dup:.3f} m/day")
    k5, k6, k7, k8 = st.columns(4)
    k5.metric("Dupuit Q", f"{mm['qd_ml_day']:.2f} ML/day" if mm["valid"] else "invalid",
              f"K={K:g} m/day, R={R:g} m")
    k6.metric("Dupuit Q (annualised)", f"{mm['qd_ml_yr']:.0f} ML/yr" if mm["valid"] else "—")
    k7.metric("Thiem Q", f"{mm['qt_ml_day']:.2f} ML/day" if mm["valid"] else "—")
    k8.metric("Recharge = min(infil, Dupuit)",
              f"{mm['recharge_ml_day']:.2f} ML/day" if mm["valid"] else "—",
              f"{mm['recharge_over_days']:.1f} ML over {dup_days} d")
    st.caption("Volume is storage (a state); Dupuit and infiltration are fluxes — do not add them.")

    st.markdown("#### Stage table (current edited curves)")
    tc1, tc2 = st.columns(2)
    with tc1:
        tab_w = st.selectbox("Weir for stage table", ["W1", "W2"],
                             format_func=lambda w: core.GEOM[w]["label"], key="dup_table_w")
    with tc2:
        step = st.selectbox("Stage step (m)", [0.05, 0.10, 0.02], index=0, key="dup_table_step")
    st_w, ar_w = curves[tab_w]
    crest_t = float(core.GEOM[tab_w]["crest"])
    hh = np.round(np.arange(0.0, crest_t + 1e-9, float(step)), 3)
    A = dc.area_ha(hh, st_w, ar_w)
    V = dc.volume_m3(hh, st_w, ar_w) / 1000.0
    r = np.sqrt(A * 1e4 / math.pi)
    qd, qt = dc.dupuit_thiem_m3_day(hh, st_w, ar_w, K, R)
    valid = ~np.isnan(qd)
    qd_day = qd / 1000.0
    qt_day = qt / 1000.0
    infil = A * 1e4 * f_dup / 1000.0
    rech = np.where(valid, np.minimum(infil, qd_day), np.nan)
    stage_tbl = pd.DataFrame({
        "Stage h (m)": hh, "Area (ha)": A, "Volume (ML)": V, "Radius r (m)": r,
        "Dupuit Q (m³/day)": qd, "Dupuit Q (ML/day)": qd_day, "Dupuit Q (ML/yr)": qd_day * 365.0,
        "Thiem Q (m³/day)": qt, "Thiem Q (ML/day)": qt_day,
        "Infiltration supply (ML/day)": infil, "Recharge = min (ML/day)": rech,
    })
    st.dataframe(stage_tbl.round(3), hide_index=True, width="stretch")
    st.download_button(f"Download {tab_w}_stage_dupuit_table.csv",
                       stage_tbl.to_csv(index=False).encode("utf-8"),
                       file_name=f"{tab_w}_stage_dupuit_table.csv", mime="text/csv",
                       key="dl_stage_table")

# -----------------------------------------------------------------------------
# Tab 5 — Weir time series (observed)
# -----------------------------------------------------------------------------
with tab_obs:
    st.subheader("Observed weir logger time series")
    st.plotly_chart(observed_figure(obs1, obs2), width="stretch")
    st.caption("Hourly median of 15-minute logger stage (IST). Record starts 23 Aug 2026; spikes h > 2.5 m "
               "removed; negative stages clipped to 0. Weir 1 logger ends 1 Oct 2026; Weir 2 continues to "
               "21 Dec 2026 (with gaps in Nov).")
    o_d1 = core.observed_daily_max("W1", obs1)
    o_d2 = core.observed_daily_max("W2", obs2)
    obs_df = pd.DataFrame({"date": pd.date_range(min(o_d1.index.min(), o_d2.index.min()),
                                                 max(o_d1.index.max(), o_d2.index.max()), freq="D")})
    obs_df["obs_w1_daily_max_m"] = [o_d1.get(d.date(), np.nan) for d in obs_df["date"]]
    obs_df["obs_w2_daily_max_m"] = [o_d2.get(d.date(), np.nan) for d in obs_df["date"]]
    obs_df = obs_df.dropna(subset=["obs_w1_daily_max_m", "obs_w2_daily_max_m"], how="all")
    st.markdown("#### Observed daily maximum stage")
    st.dataframe(obs_df.style.format({"obs_w1_daily_max_m": "{:.3f}", "obs_w2_daily_max_m": "{:.3f}"}),
                 hide_index=True, width="stretch", height=320)
    st.download_button("Download observed daily maxima CSV",
                       obs_df.to_csv(index=False).encode("utf-8"),
                       file_name="observed_weir_daily_max.csv", mime="text/csv")

# -----------------------------------------------------------------------------
# Tab 5 — Daily table & downloads
# -----------------------------------------------------------------------------
with tab_tables:
    st.subheader("Daily simulation table")
    show = daily.copy()
    show["date"] = pd.to_datetime(show["date"]).dt.strftime("%Y-%m-%d")
    st.dataframe(show, hide_index=True, width="stretch", height=520)
    c1, c2 = st.columns(2)
    c1.download_button("Download simulation_daily.csv", daily.to_csv(index=False).encode("utf-8"),
                       file_name="simulation_daily.csv", mime="text/csv")
    hourly = pd.DataFrame({
        "timestamp": series.index.strftime("%Y-%m-%d %H:%M%z"),
        "rain_mm": series.values,
        "sim_w1_stage_m": sim1["h"].values,
        "sim_w2_stage_m": sim2["h"].values,
        "sim_w1_storage_ML": sim1["V_m3"].values / 1000.0,
        "sim_w2_storage_ML": sim2["V_m3"].values / 1000.0,
        "sim_w1_area_ha": sim1["A_m2"].values / 1e4,
        "sim_w2_area_ha": sim2["A_m2"].values / 1e4,
    })
    c2.download_button("Download simulation_hourly.csv", hourly.to_csv(index=False).encode("utf-8"),
                       file_name="simulation_hourly.csv", mime="text/csv")

# -----------------------------------------------------------------------------
# Tab 6 — Method & formulas
# -----------------------------------------------------------------------------
with tab_method:
    method_path = HERE / "METHOD.md"
    if method_path.exists():
        st.markdown(method_path.read_text(encoding="utf-8"))
    else:
        st.info("METHOD.md not found.")
