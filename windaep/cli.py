"""Línea de comandos: python -m windaep <comando>."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from . import era5, plots, screening, tfm
from .economics import TFM_ENERGY_MWH, Economics
from .energy import Losses, aep_weibull
from .resource import Weibull
from .site import SiteAssessment, assess
from .turbine import TURBINES, V110_VESTAS_AEP_GWH

FIGURES = Path("figures")
RESULTS = Path("results")


def _print_site(a: SiteAssessment, losses: Losses) -> None:
    print(f"\nPunto ERA5: {a.latitude:.3f}, {a.longitude:.3f} · cota {a.elevation_m} m · {a.years:.1f} años de datos")
    print(f"Exponente de cizalladura α (10→100 m): {a.shear_alpha:.3f}")
    print(f"Viento medio a {a.hub_height_m:.0f} m: {a.mean_wind_hub_ms:.2f} m/s · Weibull k={a.weibull_hub.k:.2f}, c={a.weibull_hub.c:.2f} m/s")
    print(f"Densidad media del aire a altura de buje: {a.mean_air_density:.3f} kg/m³")
    print("\nProducción por aerogenerador              MWh/año   horas eq.   factor cap.")
    rows = [
        ("Bruta, densidad estándar 1,225 kg/m³", a.gross_std_density),
        ("Bruta, densidad real (serie horaria)", a.gross_timeseries),
        ("Bruta, densidad real (Weibull ajustada)", a.gross_weibull),
        (f"Neta, pérdidas de parque {1 - losses.net_factor:.1%}", a.net),
    ]
    for label, y in rows:
        print(f"  {label:<40} {y.aep_mwh:8.0f}   {y.full_load_hours:9.0f}   {y.capacity_factor:10.1%}")


def cmd_curve(args) -> None:
    t = TURBINES[args.turbina]
    print(f"{t.name}\n\nViento medio   Vestas (GWh)   Modelo (GWh)   Diferencia")
    for mean, ref in V110_VESTAS_AEP_GWH.items():
        model = aep_weibull(t, Weibull.rayleigh(mean)).aep_mwh / 1000
        print(f"  {mean:4.1f} m/s      {ref:6.2f}         {model:6.2f}        {model / ref - 1:+.1%}")
    FIGURES.mkdir(exist_ok=True)
    plots.curve_validation(t, FIGURES / "validacion_curva.png")
    print(f"\nFigura: {FIGURES / 'validacion_curva.png'}")


def cmd_site(args) -> None:
    losses = Losses()
    df = era5.fetch(args.lat, args.lon, args.desde, args.hasta)
    a = assess(df, TURBINES[args.turbina], args.buje, losses)
    _print_site(a, losses)
    FIGURES.mkdir(exist_ok=True)
    out = FIGURES / f"sitio_{args.lat:.3f}_{args.lon:.3f}.png"
    plots.site_report(a, f"{args.lat:.3f}, {args.lon:.3f} · ERA5 {args.desde[:4]}-{args.hasta[:4]}", out)
    print(f"\nFigura: {out}")


def cmd_tfm(args) -> None:
    turbine, losses = TURBINES["v110"], Losses()
    df = era5.fetch(*tfm.CENTROID, args.desde, args.hasta)
    a = assess(df, turbine, tfm.HUB_HEIGHT_M, losses)
    print("Parque eólico «Vientos del Páramo» (TFM): 10 × V110-2.0 MW, buje a 95 m")
    _print_site(a, losses)

    print("\nComparación con el TFM (horas equivalentes del parque)")
    print("  Cifra del TFM                                   horas   GWh/año   viento medio implícito*")
    for label, hours in tfm.TFM_FIGURES.items():
        implied = tfm.implied_mean_wind(turbine, hours)
        print(f"  {label:<46} {hours:5d}   {hours * 20 / 1000:7.2f}   {implied:5.2f} m/s")
    print(f"  {'Esta herramienta · bruta, densidad real':<46} {a.gross_timeseries.full_load_hours:5.0f}   {tfm.park_gwh(a.gross_timeseries):7.2f}   (ERA5: {a.mean_wind_hub_ms:.2f} m/s)")
    print(f"  {'Esta herramienta · neta':<46} {a.net.full_load_hours:5.0f}   {tfm.park_gwh(a.net):7.2f}")
    print("  * viento medio a 95 m que daría esas horas brutas con Rayleigh y 1,225 kg/m³")

    eco = Economics()
    era5_energy = a.net.aep_mwh * tfm.N_TURBINES
    print(f"\nRentabilidad con el modelo económico del TFM (PPA {eco.price_eur_mwh:.0f} €/MWh, antes de impuestos)")
    print("  Escenario                    MWh/año    TIR      VAN al 8 %     payback   precio mínimo (TIR 8 %)")
    economics = {}
    for label, energy in (("Hipótesis del TFM", TFM_ENERGY_MWH), ("Producción neta ERA5", era5_energy)):
        flows = eco.cash_flows(energy)
        pb = eco.discounted_payback(flows)
        row = {
            "energia_mwh": round(energy),
            "tir": round(eco.irr(flows), 4),
            "van_eur": round(eco.npv(flows)),
            "payback_anios": None if pb is None else round(pb, 1),
            "precio_minimo_eur_mwh": round(eco.break_even_price(energy), 1),
        }
        economics[label] = row
        pb_txt = "—" if pb is None else f"{pb:.1f} años"
        print(f"  {label:<26} {energy:9.0f}   {row['tir']:6.2%}   {row['van_eur'] / 1e6:6.2f} M€   {pb_txt:>10}   {row['precio_minimo_eur_mwh']:.1f} €/MWh")

    FIGURES.mkdir(exist_ok=True)
    RESULTS.mkdir(exist_ok=True)
    plots.site_report(a, f"Vientos del Páramo (Burgos) · ERA5 {args.desde[:4]}-{args.hasta[:4]}", FIGURES / "tfm_vientos_del_paramo.png")
    summary = {
        "periodo": [args.desde, args.hasta],
        "punto_era5": [a.latitude, a.longitude],
        "cota_m": a.elevation_m,
        "alpha": round(a.shear_alpha, 4),
        "viento_medio_buje_ms": round(a.mean_wind_hub_ms, 3),
        "weibull": {"k": round(a.weibull_hub.k, 3), "c": round(a.weibull_hub.c, 3)},
        "densidad_media": round(a.mean_air_density, 4),
        "horas_brutas_densidad_estandar": round(a.gross_std_density.full_load_hours),
        "horas_brutas": round(a.gross_timeseries.full_load_hours),
        "horas_brutas_weibull": round(a.gross_weibull.full_load_hours),
        "horas_netas": round(a.net.full_load_hours),
        "perdidas": losses.__dict__,
        "tfm": tfm.TFM_FIGURES,
        "tfm_viento_implicito_ms": {k: round(tfm.implied_mean_wind(turbine, h), 2) for k, h in tfm.TFM_FIGURES.items()},
        "economia": economics,
    }
    (RESULTS / "tfm_vientos_del_paramo.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2))
    print(f"\nFigura: {FIGURES / 'tfm_vientos_del_paramo.png'} · resumen: {RESULTS / 'tfm_vientos_del_paramo.json'}")


def cmd_screening(args) -> None:
    df = screening.run(TURBINES[args.turbina], args.buje, args.desde, args.hasta, args.paso)
    RESULTS.mkdir(exist_ok=True)
    FIGURES.mkdir(exist_ok=True)
    df.to_csv(RESULTS / "cribado_galicia.csv", index=False)
    screening.to_geojson(df, RESULTS / "cribado_galicia.geojson")
    plots.screening_map(df, FIGURES / "cribado_galicia.png")
    interior = df[~df["costera"]]
    print(f"\n{len(df)} celdas en tierra, {df['costera'].sum()} de ellas costeras (mezclan tierra y mar).")
    print("\nLas 10 mejores celdas interiores:\n")
    print(interior.head(10).drop(columns="costera").to_string(index=False))
    print(f"\nResultados: {RESULTS / 'cribado_galicia.csv'}, {RESULTS / 'cribado_galicia.geojson'}, {FIGURES / 'cribado_galicia.png'}")


def main(argv=None) -> None:
    p = argparse.ArgumentParser(prog="windaep", description="Recurso eólico y producción anual con datos ERA5.")
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("curva", help="Valida la curva de potencia frente al gráfico del fabricante.")
    s.add_argument("--turbina", default="v110", choices=list(TURBINES))

    s = sub.add_parser("sitio", help="Evalúa un emplazamiento.")
    s.add_argument("--lat", type=float, required=True)
    s.add_argument("--lon", type=float, required=True)
    s.add_argument("--buje", type=float, default=95.0, help="Altura de buje (m)")
    s.add_argument("--desde", default="2015-01-01")
    s.add_argument("--hasta", default="2024-12-31")
    s.add_argument("--turbina", default="v110", choices=list(TURBINES))

    s = sub.add_parser("tfm", help="Recalcula el parque del TFM y lo compara con sus cifras.")
    s.add_argument("--desde", default="2015-01-01")
    s.add_argument("--hasta", default="2024-12-31")

    s = sub.add_parser("cribado", help="Ordena una malla de puntos de Galicia por factor de capacidad.")
    s.add_argument("--paso", type=float, default=0.25, help="Separación de la malla en grados (ERA5: 0,25)")
    s.add_argument("--buje", type=float, default=95.0)
    s.add_argument("--desde", default="2024-01-01")
    s.add_argument("--hasta", default="2024-12-31")
    s.add_argument("--turbina", default="v110", choices=list(TURBINES))

    args = p.parse_args(argv)
    {"curva": cmd_curve, "sitio": cmd_site, "tfm": cmd_tfm, "cribado": cmd_screening}[args.cmd](args)
