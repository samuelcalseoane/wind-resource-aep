# wind-resource-aep

**English** · [Español](README.es.md)

Wind resource and annual energy production (AEP) from open reanalysis data. It downloads 10 years of hourly ERA5 wind, extrapolates it to hub height, corrects for the real air density, applies a turbine power curve validated against the manufacturer, and computes gross and net production and, optionally, project economics.

I built it to extend my master's thesis (2022), a construction project for a 20 MW wind farm, with the step that was outside its scope: **a wind resource assessment based on real data.** The tool also screens Galicia to rank areas by capacity factor.

Code comments and the command-line output are in Spanish.

## Case study: completing my thesis with a resource assessment

My thesis (Master's in Energy Efficiency and Renewable Energy) is the construction project of **"Vientos del Páramo"**: a 20 MW wind farm in Hontoria de la Cantera and Cogollos (Burgos, Spain), with 10 Vestas V110-2.0 MW turbines at 95 m hub height and ground elevations of 971–983 m. It covers the layout, civil works, electrical infrastructure, substation, permitting, bird protection and economics. The assignment brief provided no wind data, so the energy production was a starting assumption, not the result of a resource study, and different chapters work with slightly different figures (3,396–3,867 full-load hours). This tool provides that missing study.

`python -m windaep tfm` recomputes the farm with ERA5 2015–2024:

| | Full-load hours | Farm GWh/year | Mean wind at 95 m needed* |
|---|---|---|---|
| Thesis · wind resource table (gross) | 3,867 | 77.3 | 6.68 m/s |
| Thesis · avoided emissions chapter (net) | 3,665 | 73.3 | 6.44 m/s |
| Thesis · economic study | 3,396 | 67.9 | 6.15 m/s |
| ERA5 · gross, standard air density | 3,243 | 64.9 | ERA5: **5.98 m/s** |
| ERA5 · gross, real air density (1.098 kg/m³) | 3,006 | 60.1 | |
| **ERA5 · net** (11.9% farm losses) | **2,647** | **52.9** | |

\* Mean wind that would yield those gross hours under the manufacturer's standard conditions (Rayleigh distribution, 1.225 kg/m³).

- **Wind explains most of the gap.** The thesis's gross figure needs 6.68 m/s at hub height; ERA5 gives 5.98 m/s.
- **Air density takes another 7.3%.** At 976 m the air is about 10% thinner than the 1.225 kg/m³ that power curves assume, a correction that the thesis's starting figure did not include.
- **The economic study used 27% more energy than the ERA5 net estimate** (66,969 vs 52,937 MWh/year).

### What it does to the economics

`windaep/economics.py` reproduces the thesis's financial model: pre-tax operating margin, prices and costs indexed to 4% inflation, 20 years and an 8% hurdle rate. Before using it, the tests check that it reproduces the thesis's 11.86% IRR and all eight IRRs of its sensitivity table, to the hundredth.

| PPA at 51 €/MWh | Energy/year | IRR (pre-tax) | NPV at 8% | Discounted payback | Break-even price (IRR = 8%) |
|---|---|---|---|---|---|
| Thesis assumption | 66,969 MWh | 11.86% | 6.61 M€ | 13.1 years | 43.5 €/MWh |
| ERA5 net production | 52,937 MWh | **8.84%** | 1.35 M€ | 18.0 years | **49.1 €/MWh** |

**The thesis's conclusion holds: the farm is viable at the agreed price.** What changes is the margin. The break-even price rises from about 44 to about 49 €/MWh, so the cushion over the 51 €/MWh PPA shrinks from about 15% to about 4%. With this production estimate, the next step in a real project would be to secure a higher price or optimise the layout before investing.

Reproducing the model also surfaced a spreadsheet detail: the thesis's NPVs were discounted one extra year (the initial investment sat inside the NPV function), which understates them by a factor of 1.08. The IRR and the conclusions are unaffected; a test documents it.

![Thesis site: ERA5 wind distribution, energy rose and monthly production](figures/tfm_vientos_del_paramo.png)

## Screening Galicia

`python -m windaep cribado` evaluates the 99 ERA5 grid cells covering Galicia (2024) and ranks the 71 on land by gross capacity factor for the same turbine.

![ERA5 screening of Galicia](figures/cribado_galicia.png)

The first run put the best cells **on the coast at sea level**. That is an artefact: an ERA5 cell is about 25 km wide, so coastal cells blend land and sea, and wind over the sea is stronger because the surface is smoother. A land cell next to a sea cell is now flagged as coastal (22 of 71) and kept out of the main ranking.

Best interior cells:

| Lat | Lon | Elevation | Wind at 95 m | Gross capacity factor |
|---|---|---|---|---|
| 43.25 | -8.00 | 657 m | 6.43 m/s | 40.5% |
| 43.25 | -7.75 | 434 m | 6.00 m/s | 36.5% |
| 43.00 | -8.25 | 386 m | 5.97 m/s | 35.7% |
| 43.00 | -8.00 | 720 m | 6.01 m/s | 35.6% |
| 43.25 | -7.50 | 408 m | 5.77 m/s | 34.2% |

They lie in the interior of A Coruña and Lugo, the two provinces that produce most of Galicia's wind power (REE, 2024: Lugo 4,284 GWh, A Coruña 3,121 GWh, Pontevedra 991 GWh, Ourense 464 GWh). Most of the southern interior, around Ourense, stays below 15% (median 11%).

## How it works

| Step | Method |
|---|---|
| Wind data | ERA5 hourly reanalysis (ECMWF / Copernicus) via the Open-Meteo archive API: wind at 10 m and 100 m, direction, temperature and surface pressure. Wind is explicitly requested in m/s; the API defaults to km/h, and a test guards against that. Downloads are cached. |
| Hub height | Power-law shear `v(h) = v₁₀₀·(h/100)^α`, with α estimated as the hourly median of the 10 m → 100 m profile (0.197 at the thesis site). |
| Air density | `ρ = p / (R·T)` from ERA5 pressure and temperature, carried to hub height. Power-curve correction per IEC 61400-12-1 for pitch-regulated turbines: the reference curve is evaluated at `v·(ρ/ρ₀)^(1/3)`. |
| Power curve | The official V110-2.0 MW curve is not openly published. A parametric curve, `P = min(½·ρ₀·A·Cp·v³, 2 MW)` with cut-in at 3 m/s and cut-out at 20 m/s, has **one fitted parameter** (Cp = 0.445), calibrated so that the AEP matches the chart Vestas does publish. It reproduces the chart within ±1.1% at 6.0–7.5 m/s. An official curve can be loaded from a CSV instead. |
| Production | Hourly series: mean power × hours per year. Cross-check: a Weibull distribution fitted by maximum likelihood and integrated against the curve. The two methods agree within 0.3% at the thesis site. |
| Losses | Wakes 7%, availability 1.4% (the thesis's 98.6%), electrical 2%, other 2%: 11.9% combined. These are typical assumptions, not a wake model. |
| Economics | Thesis model, reproduced and tested; break-even price by root finding. |

![Power curve and validation against the manufacturer](figures/validacion_curva.png)

## Limitations

- **ERA5 is a ~25 km reanalysis, not a measurement.** At 100 m it can deviate by around ±10% from a met mast, and it smooths out ridges and gaps. The nearest ERA5 cell to the thesis farm is 12 km away. A real project needs on-site measurements; this tool is for screening and sanity checks.
- **The power curve is parametric.** It reproduces the manufacturer's published AEP, but it reaches rated power at about 9.2 m/s, whereas the real curve approaches it gradually up to 11.5 m/s. It is validated for mean winds of 6.0–7.5 m/s; the thesis site, at 5.98 m/s, is at the edge of that range.
- **Losses are fixed percentages**, not a wake model of the farm layout.
- **The screening uses one year (2024)** and ranks ~25 km cells, not turbine positions.
- **The economics are pre-tax** because the thesis computed its IRR that way; they keep its cost and price assumptions.

## Getting started

Requirements: Python 3.10+ and an internet connection (Open-Meteo is free and needs no key).

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

python -m windaep curva                          # validate the power curve against Vestas
python -m windaep tfm                            # thesis case + economics
python -m windaep sitio --lat 43.25 --lon -8.0   # any site, ERA5 2015-2024
python -m windaep cribado                        # Galicia screening (99 cells, a few minutes)
pytest                                           # 30 tests, no network needed
```

## Tests

The tests check the physics against known answers rather than only running the code:

- The power curve reproduces the manufacturer's AEP chart.
- A Weibull fit recovers the parameters of a known sample.
- The standard atmosphere gives 1.225 kg/m³.
- A constant wind gives power × hours.
- The time-series and Weibull methods agree on 10 synthetic years.
- The economics module reproduces the thesis's margin, IRR and full sensitivity table, and documents its NPV error.
- Downloads request m/s and use the cache.
- The screening drops sea cells and flags coastal ones.

GitHub Actions runs them on every push.

## Layout

```text
windaep/
  turbine.py     power curves and density correction
  resource.py    Weibull, shear and air density
  energy.py      AEP from hourly series and from Weibull; losses
  era5.py        Open-Meteo / ERA5 client with cache
  site.py        full assessment of a site
  economics.py   thesis financial model (IRR, NPV, payback, break-even price)
  tfm.py         thesis case: coordinates, turbines and its figures
  screening.py   regional grid ranking and coastal flag
  plots.py       figures
results/         JSON and CSV outputs of the runs shown above
figures/         figures shown above
```

## Data and license

Code under the MIT license. Wind data: ERA5, Copernicus Climate Change Service (C3S), served by [Open-Meteo](https://open-meteo.com) (CC BY 4.0). Provincial wind generation: [Red Eléctrica, *El sistema eléctrico en Galicia 2024*](https://www.ree.es/sites/default/files/publication/2025/07/downloadable/Galicia.pdf).
