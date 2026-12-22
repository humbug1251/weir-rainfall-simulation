# Bhagwanpur Recharge Weirs — Monsoon 2026 Rainfall–Stage Simulation

Interactive **Streamlit** app for the two managed-aquifer-recharge gabion weirs at
Bhagwanpur, Bilaspur, Haryana, India (30.41969° N, 77.38835° E).

**Live app:** https://weir-rainfall-simulation.streamlit.app/ *(once deployed from this repo — see below)*

The app runs an **hourly rainfall-driven pond water-balance simulation** for the
whole 2026 monsoon and compares simulated daily maximum weir heights with the
actual weir logger records:

- **Weir 1 — CWD013** (upstream) and **Weir 2 — CWD012** (downstream) logger time series
  are bundled in `weir_data/` (15-minute current readings → hourly median stage).
- **Hourly rainfall**: observed CWD016 tipping-bucket pulses (0.25 mm/tip) for
  **6–25 Aug 2026**; outside that window daily satellite (IMERG/CHIRPS, bias-corrected
  to the gauge) or IMD Yamuna Nagar rainfall is disaggregated to hourly with a storm
  hyetograph derived from the gauge storms.
- **Model**: `dV/dt = P(t)·[A(h) + A_eff] − f·A(h) − spill`, solved hourly (6 substeps),
  using the project's design stage–area–volume curves.
- **Calibrated** separately for each weir against observed daily-maximum stage.
- **Dupuit–Thiem recharge tab** (same method as the companion
  [rechargecalucation](https://github.com/humbug1251/rechargecalucation) app):
  the editable stage–area curve `A(h)` is shown open by default with **detailed
  control points** (W1: 10 points from `(0,0)` to `(2.23,16.0)`, linear 11→16 ha
  above 0.40 m; W2: 7 points `(0,0) → (0.05,2.0) → (0.10,4.0) → (0.525,5.0) →
  (0.95,6.0) → (1.375,7.0) → (1.80,8.0)`, i.e. 4 ha at 0.10 m increasing linearly
  to 8 ha at crest 1.80 m). A **curve preset** selector also offers the project
  siltation curve where W2 grows exponentially to 10 ha at crest; rows can be
  edited/added freely, with a **Reset table to preset defaults** button and a
  default stage-relationship chart (area, volume, Dupuit/Thiem Q, infiltration vs
  stage). Editable `K`, `R`, `f` apply to either the **simulated stage** or the
  **observed logger stage**; computes Dupuit Q, Thiem Q, equivalent radius,
  infiltration supply and `recharge = min(supply, Dupuit)`, with hourly tables/CSV
  downloads, charts and a stage calculator.
- Interactive charts, calibration/validation statistics, water balance, monthly
  summary, rainfall-product sensitivity, full daily/hourly tables and CSV downloads.
- All model parameters are editable in the sidebar (plus `A(h)` control points in the
  Dupuit tab); results recalculate live.

The **daily maximum simulated weir height** is available for every day from
**15 July to 17 December 2026**; the logger comparison covers 23 Aug – 1 Oct (Weir 1)
and 23 Aug – 6 Oct 2026 (Weir 2).

![Python](https://img.shields.io/badge/Python-3.10%2B-blue)
![Streamlit](https://img.shields.io/badge/Streamlit-1.50%2B-red)

## Quick start

```bash
git clone https://github.com/humbug1251/weir-rainfall-simulation.git
cd weir-rainfall-simulation
pip install -r requirements.txt
streamlit run app.py
```

Open http://localhost:8501.

## Deploy on Streamlit Community Cloud

1. Go to <https://share.streamlit.io> → **New app**.
2. Pick repository **`humbug1251/weir-rainfall-simulation`**, branch **`main`**.
3. Set **Main file path** to **`app.py`**.
4. Click **Deploy**.

No API keys, secrets, or environment variables are required. The repository is
self-contained: weir logger data are in `weir_data/` and rainfall inputs in `rain_data/`.

### Keep-alive (GitHub Actions)

Streamlit Community Cloud apps sleep after inactivity. This repo includes
`.github/workflows/keep-streamlit-alive.yml`, which pings
`https://weir-rainfall-simulation.streamlit.app/` every day at **06:00 UTC** and can
also be run manually from **Actions → Keep Streamlit Apps Alive → Run workflow**.
If your Streamlit app subdomain differs, update the URL in that workflow file.

## Default results (calibrated parameters)

| Result | Weir 1 (CWD013) | Weir 2 (CWD012) |
|---|---:|---:|
| Calibrated `A_eff` (ha) | 160 | 250 |
| Calibrated `f` (m/day) | 0.20 | 0.40 |
| Design crest (m) / capacity (ML) | 2.23 / 269.1 | 1.80 / 139.1 |
| Simulated peak stage | **1.47 m** (11 Aug 2026 14:00) | **1.80 m crest** (11 Aug 2026 10:00) |
| Peak storage | 156.0 ML | 139.1 ML |
| Monsoon peak (15 Jul–30 Sep) | 1.47 m | 1.80 m |
| Monsoon mean daily max | 0.40 m | 0.49 m |
| Ponded days > 5 cm (monsoon) | 66 | 56 |
| Total inflow | 1,101.4 ML | 1,670.2 ML |
| Infiltration / seepage | 1,101.4 ML | 1,548.3 ML |
| Spill over crest | 0 ML | **122.0 ML** (2 days / 7 h) |
| Final storage (17 Dec) | 0 ML | 0 ML |

**Primary rainfall forcing (15 Jul – 17 Dec 2026):** **648.3 mm** total; monsoon
15 Jul – 30 Sep **544.9 mm** over 49 rain days; max daily 94.5 mm on 11 Aug
(observed gauge); max hourly 32.25 mm/h on 11 Aug 10:00 IST. Corrected hourly and
daily series are saved in `rain_data/hourly_rainfall_corrected_2026.csv` and
`rain_data/daily_rainfall_corrected_2026.csv`.
The gauge window (6–25 Aug, 20 calendar days) uses observed CWD016 hourly rain
including zero-rain hours; outside it, daily IMERG-Early is scaled by the corrected
gauge-window factor **0.6135** (192.75 mm gauge / 314.20 mm IMERG-Early over the
20 days) and disaggregated hourly.

### Dupuit–Thiem recharge (default K = 3 m/day, R = 250 m, f = 0.021 m/day)

Using the **simulated stage** over 15 Jul – 17 Dec 2026 (3,744 hourly steps) and the
default stage curves (W1 11→16 ha; W2 4→8 ha):

| Item | Weir 1 | Weir 2 | Both |
|---|---:|---:|---:|
| Max stored volume (ML) | 156.0 | 104.0 | — |
| Max Dupuit Q (ML/day) | 19.86 | 7.88 | — |
| Dupuit total (ML) | 547.5 | 235.9 | **783.4** |
| Thiem total (ML) | 358.3 | 153.7 | 512.0 |
| Infiltration supply (ML) | 115.5 | 53.5 | 169.0 |
| Recharge = min(supply, Dupuit) (ML) | 115.5 | 53.5 | **169.0** |

Using the **observed logger stage** (23 Aug – 6 Oct 2026) with the same defaults:
Dupuit **388.1 ML** (W1 277.1 + W2 111.0), Thiem 255.5 ML, infiltration 83.4 ML,
recharge = min **83.4 ML**. (With the previous flat 7.95 ha W2 curve these were
435.7 / 286.9 / 98.7 ML.)

### Validation against the weir logger (daily maximum stage)

| Metric | Weir 1 (36 days, 23 Aug–1 Oct) | Weir 2 (45 days, 23 Aug–6 Oct) |
|---|---:|---:|
| RMSE | 0.288 m | 0.309 m |
| MAE | 0.249 m | 0.197 m |
| Bias (sim − obs) | −0.128 m | −0.045 m |
| Pearson R (daily max) | 0.526 | **0.817** |
| R² (daily max) | 0.276 | 0.668 |
| Spearman rank R (daily max) | 0.232 | 0.827 |
| Hourly stage Pearson R | 0.211 (823 h) | 0.671 (1,051 h) |
| Hourly stage Spearman R | −0.073 | 0.589 |
| Nash–Sutcliffe NSE (daily max) | −0.174 | **0.651** |
| Early period (23 Aug–15 Sep) NSE / R | 0.30 / 0.61 | **0.75 / 0.87** |
| Observed peak daily max | 1.456 m (30 Aug) | 1.762 m (1 Sep) |
| Simulated peak on overlap | 0.883 m (29 Aug) | 1.540 m (29 Aug) |

**Combined correlation (both weirs, 81 pooled station-days):** daily-max Pearson
**R = 0.759**, R² = 0.577, Spearman = 0.681. The full machine-readable statistics are
in `validation_stats.json`.

Weir 1's observed dry-stage baseline drifts upward over the record
(~0.02 m on 23–26 Aug → ~0.30 m in early Sep → ~0.41 m from 14 Sep onwards), likely
a logger zero-drift/sediment-floor change. A single lumped model cannot reproduce a
drifting datum, which is why its full-period NSE is negative even though the event
peaks correlate (R ≈ 0.53; early period NSE ≈ 0.30).

## Bundled data

| File | Contents |
|---|---|
| `weir_data/beak_cwd013_cat3_current.json` | Weir 1 logger (15-min current, 2 Aug–1 Oct 2026), `h = (mA − 4) × 0.3125` |
| `weir_data/beak_cwd012_cat3_current.json` | Weir 2 logger (15-min current, 2 Aug–21 Dec 2026), `h = V × 2.5 − 1.25` |
| `rain_data/beak_cwd016_cat9_counter.json` | CWD016 tipping-bucket pulses, 0.25 mm per tip (6–25 Aug 2026) |
| `rain_data/SATELLITE_daily_site_2026-08-06_to_2026-11-01.csv` | Daily satellite rainfall at site (CHIRPS, IMERG Early/Late, PERSIANN, GPCP) |
| `rain_data/IMD_Yamunanagar_daily_from_pdfs.csv` | IMD Yamuna Nagar district daily rainfall extracted from IMD PDF reports (15 Jul–17 Dec 2026) |
| `rain_data/YAMUNANAGAR_IMD_district_daily.csv` | Dashboard IMD district daily CSV (fallback / gap fill) |
| `rain_data/hourly_rainfall_corrected_2026.csv` | **Corrected model hourly rainfall** (15 Jul–17 Dec 2026, 3,744 rows; 648.3 mm total) — gauge hourly 6–25 Aug, bias-corrected IMERG-Early / IMD elsewhere, with source column |
| `rain_data/daily_rainfall_corrected_2026.csv` | Daily totals and max hourly of the corrected rainfall (156 days) |

Weir logger QC: record starts 23 Aug 2026; logger spikes `h > 2.5 m` dropped;
negative stages clipped to 0; hourly stage = median of the 15-minute readings (IST).
Observed stages above the design crest are kept for display/validation (overflow head).

## Repository layout

```
app.py                  Streamlit user interface
simulation_core.py      Rainfall construction, geometry, water-balance model and statistics
dupuit_core.py          Editable A(h), Dupuit–Thiem recharge and stage calculator (like rechargecalucation)
METHOD.md               Methods, formulas, validation, sensitivity and caveats
requirements.txt        Python dependencies (streamlit, numpy, pandas, plotly)
weir_data/              Bundled weir logger time series (CWD012, CWD013)
rain_data/              Bundled rainfall data (gauge pulses, satellite daily, IMD daily)
validation_stats.json   Default-run validation statistics incl. daily/hourly correlations
.github/workflows/      Keep-alive workflow for Streamlit Community Cloud
```

## Important caveats

- **Hourly rainfall is measured only for 6–25 Aug 2026** (CWD016 gauge). Outside that
  window hourly timing is reconstructed from daily rainfall with a 7-hour storm
  hyetograph; daily totals are from bias-corrected satellite (26 Aug–1 Nov) or IMD
  district (before 6 Aug, after 1 Nov). Daily maximum stage is more robust than
  sub-daily timing.
- The calibrated **effective contributing area `A_eff`** is a lumped parameter
  (catchment area × runoff coefficient × rainfall bias), not a surveyed catchment.
- Weir 1 and Weir 2 are simulated independently; no explicit transfer of Weir 1 spill
  to Weir 2 (simulated Weir 1 never reaches its crest with default parameters).
- The stage–area–volume curves are the project **design curves**, not the surveyed DEM
  pond areas (which differ; see the `rechargecalucation` repo / `METHOD.md`).
- The 11 Oct 2026 simulated peak is driven by a bias-corrected IMERG spike
  (IMD district reported 0 mm that day) and should be treated with caution.
- Data start 15 July 2026 — the IMD PDF archive begins with the 15-07-2026 report, so
  1–14 July are not simulated.

Full methods, equations, rainfall construction and caveats are in **[METHOD.md](METHOD.md)** —
the app renders the same document in its **Method & formulas** tab.

*Bhagwanpur Managed Aquifer Recharge — CWD · HASTEN · ARPAN. December 2026.*
