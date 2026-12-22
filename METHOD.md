# Bhagwanpur Recharge Weirs — Rainfall–Stage Simulation Methods

**Hourly rainfall → pond water balance → weir stage**  
Bhagwanpur managed aquifer recharge site, Haryana, India (30.41969° N, 77.38835° E)  
CWD · HASTEN · ARPAN — December 2026

---

## 1. Purpose

Simulate the water level (stage) in the two gabion recharge weirs through the 2026
monsoon from rainfall, compute the **simulated daily maximum weir height** for every
day from 15 July to 17 December 2026, and test the model against the observed weir
logger time series (23 August – 6 October 2026).

Weirs:

| | Weir 1 | Weir 2 |
|---|---|---|
| Code | CWD013 (upstream, east) | CWD012 (downstream, west) |
| Logger file | `weir_data/beak_cwd013_cat3_current.json` | `weir_data/beak_cwd012_cat3_current.json` |
| Stage conversion | `h = (mA − 4) × 0.3125` m | `h = V × 2.5 − 1.25` m |
| Design crest | 2.23 m | 1.80 m |
| Design capacity at crest | 269.1 ML | 139.1 ML |
| Logger record in file | 2 Aug – 1 Oct 2026 | 2 Aug – 21 Dec 2026 |
| Calibration window | 23 Aug – 1 Oct 2026 (36 days) | 23 Aug – 6 Oct 2026 (45 days) |

Flow direction: Weir 1 (east, upstream) → Weir 2 (west, downstream).

---

## 2. Observed logger stage

15-minute current readings → stage with each weir's linear conversion → hourly
median stage (IST). QC:

- Record starts **23 Aug 2026** (one pre-installation reading on 2 Aug and the
  Weir 2 19–22 Aug logger spikes are excluded).
- Rows with `h > 2.5 m` are dropped (logger spikes); negative stages are clipped to 0.
- Observed stages above the design crest are kept (overflow head), not capped.
- Daily observed maximum = maximum of the hourly medians for that calendar day.

---

## 3. Rainfall inputs & hourly construction

### 3.1 Bundled data

| Data | File | Period |
|---|---|---|
| CWD016 tipping-bucket pulses (0.25 mm/tip, timestamps IST) | `rain_data/beak_cwd016_cat9_counter.json` | 6–25 Aug 2026 |
| Satellite daily at site (CHIRPS, IMERG V07 Early/Late, PERSIANN, GPCP) | `rain_data/SATELLITE_daily_site_2026-08-06_to_2026-11-01.csv` | 6 Aug – 1 Nov 2026 |
| IMD Yamuna Nagar district daily rainfall from IMD PDF reports | `rain_data/IMD_Yamunanagar_daily_from_pdfs.csv` | 15 Jul – 17 Dec 2026 (148 report days) |
| Dashboard IMD district daily CSV (fallback/gap fill) | `rain_data/YAMUNANAGAR_IMD_district_daily.csv` | 19 Aug – 16 Dec 2026 |

Gaps in the IMD PDF archive: 17, 18 and 20 July 2026 are not present (set 0 mm);
12 Aug and 31 Oct 2026 are filled from the dashboard CSV / known dry days;
the 10 Dec report day is filled from the dashboard CSV.

### 3.2 Primary hourly rainfall series

- **6–25 Aug 2026** — observed CWD016 hourly totals (0.25 mm per tip, aggregated by
  clock hour IST). Total **192.75 mm** over the full 20-day gauge window (480 hours,
  including zero-rain hours); peak **32.25 mm/h** on 11 Aug 10:00 IST.
- **26 Aug – 1 Nov 2026** — IMERG V07 Early daily rainfall at the site,
  **bias-corrected** to the gauge window: factor = gauge total (192.75 mm) / satellite
  total over the full 20-day window (314.20 mm) = **0.6135** (computed automatically
  by the app from the bundled data), then disaggregated to hourly.
- **15 Jul – 5 Aug and 2 Nov – 17 Dec 2026** — IMD Yamuna Nagar district daily
  rainfall, disaggregated to hourly.

> Correction note: zero-rain hours inside the 6–25 Aug gauge window are kept as
> gauge 0 mm (they do not fall back to satellite). The bias factor uses the full
> 20-day gauge window. The corrected hourly series is bundled as
> `rain_data/hourly_rainfall_corrected_2026.csv` (and daily totals as
> `rain_data/daily_rainfall_corrected_2026.csv`): 3,744 hourly rows; 648.3 mm total;
> 544.9 mm monsoon.

### 3.3 Daily → hourly storm hyetograph

For dates without observed hourly rain, a deterministic 7-hour convective storm
shape (derived from the observed CWD016 storms) is applied:

| Daily total | Hours (IST) | Relative weights |
|---|---|---|
| ≥ 2 mm | 13, 14, 15, 16, 17, 18, 19 | 0.04, 0.08, 0.20, 0.30, 0.22, 0.11, 0.05 |
| < 2 mm | 15, 16 | 0.4, 0.6 |

This preserves daily totals and gives plausible afternoon-peaked monsoon storms.
It is a reconstruction — only 6–25 Aug has measured hourly rainfall.

### 3.4 Bias factors (full gauge window 6–25 Aug, 20 days; gauge total 192.75 mm)

| Satellite product | Bias factor |
|---|---:|
| IMERG V07 Early 0.1° | 0.6135 |
| IMERG V07 Late 0.1° | 0.6359 |
| CHIRPS v2 0.05° | 0.6181 |
| IMERG/CHIRPS blend | 0.6158 |

The same bias-correction approach is applied to each satellite product when selected
in the app (toggle off to use raw satellite totals).

---

## 4. Stage–area–volume geometry (design curves)

From the project final report (`rechargecalucation` / `recharge_trial/README.md`
§2–3, `dynamic_storage_check.py`):

```
Weir 1:  A(h) = 11.0 · h / 0.40 ha                        0 ≤ h ≤ 0.40 m
         A(h) = 11.0 + 5.0 · (h − 0.40) / 1.83 ha       0.40 < h ≤ 2.23 m
         V(h) = ∫₀ʰ A(s) ds → V(2.23) = 269.1 ML

Weir 2:  A(h) = 7.95 · h / 0.10 ha                        0 ≤ h ≤ 0.10 m
         A(h) = 7.95 ha                                  0.10 < h ≤ 1.80 m
         V(h) = ∫₀ʰ A(s) ds → V(1.80) = 139.1 ML
```

Area is in hectares ×10⁴ = m²; volume in m³; 1 ML = 1,000 m³. These are **design
curves**; the surveyed DEM pond areas differ (11.4 ha / 5.3 ha at design crest in the
DEM analysis, and an alternative weir datum exists in the project reports). The app
uses the same design curves as the final recharge report so numbers can be compared
with the `rechargecalucation` Streamlit app.

---

## 5. Water-balance model

Solved forward in time with explicit Euler at a 10-minute substep (6 substeps per
hour; results are stable from 1 to 6 substeps):

```
dV/dt = P(t) · [ A(h) + A_eff ]  −  f · A(h)  −  spill
h(t)  = V⁻¹( V(t) )        (dense lookup of the design curve)
```

- `P(t)` — hourly rainfall (m/h), from the constructed hourly series.
- `A(h)` — ponded area (m²) at stage `h`.
- `A_eff` — **effective contributing catchment area** (m²; calibrated). It lumps
  catchment area × runoff coefficient (and any rainfall-bias residual) into one
  parameter: `A_eff = C · A_catch`.
- `f` — bed infiltration/seepage loss (m/day) applied to the wetted pond area `A(h)`.
- `spill` — if `V > V_crest` (269.1 ML W1, 139.1 ML W2), the excess spills and `V` is
  capped at the crest capacity. No explicit transfer of Weir 1 spill to Weir 2
  (Weir 1 never reaches its crest under default parameters, so there is no spill).
- Start: dry (`V = 0`, `h = 0`) on **15 July 2026 00:00 IST**; end **17 December 2026
  23:00 IST**.
- No evaporation term (small compared with infiltration/spill; not calibrated).

Water balance closure is checked: `inflow − infiltration − spill − final storage ≈ 0`
(error < 0.1 ML over the full run).

---

## 6. Calibration

Calibrated separately for each weir by grid search + local refinement minimising the
**RMSE between simulated and observed daily-maximum stage** over the logger window
(observed = hourly median of 15-min readings, daily max = max of hourly medians):

| Parameter | Search range | Weir 1 | Weir 2 |
|---|---|---:|---:|
| `A_eff` (ha) | 80–280 (W1) / 120–340 (W2) | **160** | **250** |
| `f` (m/day) | 0.10–0.60 | **0.20** | **0.40** |
| substeps | 1–6 per hour | 6 | 6 |

---

## 7. Default results

### 7.1 Simulated stage & water balance (15 Jul – 17 Dec 2026)

| Item | Weir 1 (CWD013) | Weir 2 (CWD012) |
|---|---:|---:|
| Simulated peak stage | **1.47 m** (11 Aug 2026 14:00 IST) | **1.80 m crest** (11 Aug 2026 10:00 IST) |
| Peak storage | 156.0 ML | 139.1 ML |
| Monsoon peak stage (15 Jul–30 Sep) | 1.47 m | 1.80 m |
| Monsoon mean daily max | 0.40 m | 0.49 m |
| Ponded days > 5 cm (full / monsoon) | 84 / 66 | 69 / 56 |
| Days > 1.0 m | 5 | 17 |
| Total inflow | 1,101.4 ML | 1,670.2 ML |
| — direct rain on pond | 64.2 ML | 49.4 ML |
| — catchment runoff | 1,037.3 ML | 1,620.7 ML |
| Infiltration / seepage | 1,101.4 ML | 1,548.3 ML |
| Spill over crest | 0 ML | **122.0 ML** (2 days / 7 hours at crest) |
| Final storage 17 Dec | 0 ML | 0 ML |
| Water-balance error | 0.00 ML | −0.06 ML |

### 7.2 Rainfall summary (primary forcing, bias-corrected IMERG Early + gauge)

| Period | Rainfall | Rain days (>0.1 mm) |
|---|---:|---:|
| Full period 15 Jul – 17 Dec 2026 | 648.3 mm | 58 |
| Monsoon 15 Jul – 30 Sep 2026 | **544.9 mm** | 49 |
| Post-monsoon 1 Oct – 17 Dec 2026 | 103.4 mm | 9 |
| Observed gauge window 6–25 Aug 2026 | 192.75 mm | 13 rain days (20 days total) |

Max daily 94.5 mm (11 Aug, gauge); max hourly 32.25 mm/h (11 Aug 10:00 IST).

### 7.3 Validation vs logger daily maximum stage

| Metric | Weir 1 (36 days, 23 Aug–1 Oct) | Weir 2 (45 days, 23 Aug–6 Oct) |
|---|---:|---:|
| RMSE (m) | 0.288 | 0.309 |
| MAE (m) | 0.249 | 0.197 |
| Bias sim − obs (m) | −0.128 | −0.045 |
| Pearson R (daily max) | 0.526 | **0.817** |
| R² (daily max) | 0.276 | 0.668 |
| Spearman rank R (daily max) | 0.232 | 0.827 |
| Hourly stage Pearson R | 0.211 (823 h) | 0.671 (1,051 h) |
| Hourly stage Spearman R | −0.073 | 0.589 |
| Nash–Sutcliffe NSE (daily max) | −0.174 | **0.651** |
| Early period 23 Aug–15 Sep: NSE / R / RMSE | 0.30 / 0.61 / 0.27 | **0.75 / 0.87 / 0.29** |
| Observed peak daily max | 1.456 m (30 Aug) | 1.762 m (1 Sep) |
| Simulated peak on overlap | 0.883 m (29 Aug) | 1.540 m (29 Aug) |

**Combined correlation (both weirs, 81 pooled station-days):** daily-max Pearson
R = 0.759, R² = 0.577, Spearman = 0.681. Machine-readable default-run statistics are
stored in `validation_stats.json`; the app recomputes them live for any parameter set.

**Weir 1 baseline drift:** the observed dry-stage floor rises from ~0.02 m
(23–26 Aug) to ~0.30 m (early Sep) and ~0.41 m from 14 Sep onwards — a drifting
logger datum/sediment-floor change. A single lumped model cannot follow that drift,
so Weir 1's full-period NSE is negative; its event peaks still correlate (R ≈ 0.53)
and the early period (before the drift) fits with NSE ≈ 0.30, R ≈ 0.61. Weir 2 is
clean and calibrates well (R ≈ 0.82, NSE ≈ 0.65; early period NSE ≈ 0.75, R ≈ 0.87).

### 7.4 Rainfall-product sensitivity

Same calibrated parameters, alternate daily rainfall outside the gauge window
(bias-corrected to the full 20-day gauge window; diagnostics in the app):

| Forcing | W1 RMSE (m) | W1 R | W1 NSE | W2 RMSE (m) | W2 R | W2 NSE |
|---|---:|---:|---:|---:|---:|---:|
| Primary: IMERG-Early (bias-corrected) + gauge | 0.29 | 0.53 | −0.17 | 0.31 | 0.82 | 0.65 |
| IMD district + gauge | 0.40 | 0.05 | −1.32 | 0.59 | 0.25 | −0.29 |
| IMERG-Late (bias-corrected) + gauge | 0.29 | 0.48 | −0.21 | 0.35 | 0.78 | 0.56 |
| CHIRPS (bias-corrected) + gauge | 0.41 | 0.11 | −1.34 | 0.52 | 0.45 | 0.02 |
| IMERG/CHIRPS blend + gauge | 0.33 | 0.38 | −0.55 | 0.44 | 0.69 | 0.31 |

IMERG Early gives the best fit to the local weir response because its daily events
line up with the observed stage peaks (e.g. 27–30 Aug, 14 Sep, 27 Sep). IMD district
daily rainfall is a larger-area average and lags/misses some local storms.

---

## 8. Dupuit–Thiem recharge (Dupuit recharge tab)

The app includes the same Dupuit–Thiem calculation as the companion
`rechargecalucation` Streamlit app, driven by either the **simulated stage** (this
rainfall model, default) or the **observed logger stage** (23 Aug–1 Oct Weir 1,
23 Aug–6 Oct Weir 2 within the selected period).

Editable in the app: stage–area control points `A(h)` for each weir (piecewise
linear; shown open by default with **detailed points** pre-filled:
W1 10 points `(0,0) → (0.10,2.75) → ... → (0.40,11.0) → ... → (2.23,16.0)`
(same as the simulation design curve);
**W2 default 7 points** `(0,0) → (0.05,2.0) → (0.10,4.0) → (0.525,5.0) → (0.95,6.0)
→ (1.375,7.0) → (1.80,8.0)` — **4 ha at 0.10 m increasing linearly to 8 ha at crest
1.80 m**). A **curve preset** selector offers the project **siltation curve**
(`recharge_trial/cumulative_weirs.py`): W1 knee at 0.45 m / 11 ha → 16 ha at
2.23 m; W2 exponential growth to **10 ha** at crest 1.80 m. Rows can be edited/added
freely and a **Reset table to preset defaults** button restores them. `K`, `R`, `f`
(infiltration supply) and the annualisation period are editable; a
stage-relationship chart (area, volume, Dupuit/Thiem Q and infiltration supply vs
stage) is displayed by default for the active curves. Parameters fixed:
`h0 = b = 10 m`, `h_w = 20 + h`.
*(The rainfall-stage simulation still uses the fixed report design curves in §4;
only the Dupuit–Thiem curves were changed to the new W2 default.)*

```
r(h)   = sqrt(A(h) / pi)                                   equivalent pond radius (m)
Q_D    = pi * K * ((20 + h)^2 - 10^2) / ln(R / r)          Dupuit acceptance (m3/day)
Q_T    = 2 * pi * K * 10 * (10 + h) / ln(R / r)            Thiem acceptance (m3/day)
I      = A(h) * f                                          bed infiltration supply (m3/day)
recharge = min(I, Q_D)                                     supply / acceptance limit
ML/hour = Q[ML/day] / 24 ;  total ML = sum over hours
```

Defaults: `K = 3 m/day`, `R = 250 m`, `f = 0.021 m/day`. Validity requires `R > r`;
hours with `r >= R` are flagged invalid (`ln(R/r)` undefined) and treated as 0 in
totals. Storage is a state and recharge is a flux — do not add them.

**Default results with simulated stage (15 Jul – 17 Dec 2026, 3,744 hourly steps):**

| Item | Weir 1 (CWD013) | Weir 2 (CWD012) | Both |
|---|---:|---:|---:|
| Max stage (m) | 1.47 | 1.80 | — |
| Max stored volume (ML) | 156.0 | 104.0 | — |
| Max Dupuit Q (ML/day) | 19.86 | 7.88 | — |
| Dupuit total (ML) | 547.5 | 235.9 | **783.4** |
| Thiem total (ML) | 358.3 | 153.7 | 512.0 |
| Infiltration supply, f=0.021 (ML) | 115.5 | 53.5 | 169.0 |
| Recharge = min(supply, Dupuit) (ML) | 115.5 | 53.5 | **169.0** |
| Invalid hours (r ≥ R) | 0 | 0 | 0 |

**Observed logger stage (23 Aug – 6 Oct 2026) with default curves/parameters:**
Dupuit 277.1 ML (W1) + 111.0 ML (W2) = **388.1 ML**; Thiem 255.5 ML; infiltration
83.4 ML; recharge = min = **83.4 ML**. (With the previous flat 7.95 ha W2 curve the
totals were 435.7 / 286.9 / 98.7 ML.)

---

## 9. Key caveats

1. **Hourly rainfall is measured only for 6–25 Aug 2026**; outside that window hourly
   timing is reconstructed from daily data. Daily maximum stage is more robust than
   sub-daily peak timing.
2. **`A_eff` is a lumped calibrated parameter** (catchment area × runoff coefficient),
   not a surveyed catchment. Default values: 160 ha (W1), 250 ha (W2).
3. **Design curves vs DEM**: the design stage–area curves are used (as in the final
   recharge report). The DEM-based pond curves in `recharge_trial` give much smaller
   areas/volumes; results depend on which geometry is adopted.
4. **Weir 1 logger drift**: observed dry-stage baseline drifts upward; comparison
   statistics for Weir 1 are affected, especially after 14 Sep.
5. **Weir 2 overflow**: the design crest is 1.80 m; observed stages above 1.5 m and
   simulated stages up to 1.80 m are treated as storage in the design curve (capacity
   139.1 ML); spill only occurs above 1.80 m. Observed peak 1.762 m (1 Sep) is below
   the design crest, so the simulated crest spill (122.0 ML over 2 events: 11 Aug and
   11 Oct) occurs on days outside the logger overlap.
6. **11 Oct 2026** simulated peak is driven by a bias-corrected IMERG spike
   (IMD reported 0 mm that day) — treat with caution.
7. **No transfer from Weir 1 spill to Weir 2**; simulated Weir 1 never reaches its
   crest with default parameters.
8. **Data start 15 July 2026** — the IMD PDF archive starts with the 15-07-2026
   report; 1–14 July are not simulated. 17, 18, 20 July reports are missing from the
   archive (set 0 mm).
9. **No evaporation**, no groundwater interaction, constant `f`; single-event routing
   is instantaneous (catchment runoff enters the pond in the same hour).

---

## 10. Reproducibility

```bash
pip install -r requirements.txt
streamlit run app.py
```

All rainfall–stage calculations are in `simulation_core.py`; Dupuit–Thiem
calculations are in `dupuit_core.py`. The app calls:

- `build_hourly_rain(forcing, bias_correct, use_gauge, start_date, end_date)`
- `simulate(weir, rain_series, a_eff_ha, f_loss, substeps=6)`
- `comparison_stats(weir, sim_df, obs_hourly)`
- `full_period_summary(weir, sim_df, rain_series)`
- `build_daily_table(sim1, sim2, rain_series, sources, obs1, obs2)`
- `dupuit_core.normalize_curve`, `compute_hourly_dupuit`, `summarize`,
  `combined_summary`, `stage_metrics` (Dupuit–Thiem recharge tab)

To change the period, rainfall product, bias correction, gauge usage, `A_eff`, `f`
or substeps, use the sidebar — all outputs, charts and statistics update live.

---

*Bhagwanpur Managed Aquifer Recharge — CWD · HASTEN · ARPAN. December 2026.*
