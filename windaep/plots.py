"""Figuras del informe (PNG)."""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from .energy import aep_weibull  # noqa: E402
from .resource import Weibull  # noqa: E402
from .site import SiteAssessment  # noqa: E402
from .turbine import V110_VESTAS_AEP_GWH, Turbine  # noqa: E402

MONTHS = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]


def curve_validation(turbine: Turbine, path: Path) -> None:
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11, 4))
    v = np.linspace(0, 22, 400)
    ax1.plot(v, turbine.power_kw(v), lw=2)
    ax1.set(xlabel="Viento a altura de buje (m/s)", ylabel="Potencia (kW)", title=turbine.name)
    ax1.grid(alpha=0.3)

    means = np.linspace(5.5, 8.0, 26)
    model = [aep_weibull(turbine, Weibull.rayleigh(m)).aep_mwh / 1000 for m in means]
    ax2.plot(means, model, lw=2, label="Curva paramétrica (Rayleigh, 1,225 kg/m³)")
    ax2.errorbar(list(V110_VESTAS_AEP_GWH), list(V110_VESTAS_AEP_GWH.values()), yerr=0.15, fmt="o",
                 color="black", capsize=3, label="Gráfico publicado por Vestas (±0,15 GWh de lectura)")
    ax2.set(xlabel="Viento medio anual a altura de buje (m/s)", ylabel="Producción anual (GWh)",
            title="Validación frente al fabricante")
    ax2.grid(alpha=0.3)
    ax2.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(path, dpi=130)
    plt.close(fig)


def site_report(a: SiteAssessment, title: str, path: Path) -> None:
    fig = plt.figure(figsize=(12, 4))

    ax1 = fig.add_subplot(1, 3, 1)
    bins = np.arange(0, 25.5, 0.5)
    ax1.hist(a.wind_hub_ms, bins=bins, density=True, alpha=0.5, label="ERA5 (horario)")
    x = np.linspace(0.1, 25, 300)
    ax1.plot(x, a.weibull_hub.pdf(x), lw=2, label=f"Weibull k={a.weibull_hub.k:.2f}, c={a.weibull_hub.c:.2f}")
    ax1.set(xlabel=f"Viento a {a.hub_height_m:.0f} m (m/s)", ylabel="Densidad de probabilidad", title="Distribución del viento")
    ax1.legend(fontsize=8)

    ax2 = fig.add_subplot(1, 3, 2, projection="polar")
    sectors = 16
    width = 2 * np.pi / sectors
    idx = (np.round(a.direction_deg.to_numpy() / (360 / sectors)) % sectors).astype(int)
    energy = pd.Series(a.wind_hub_ms.to_numpy() ** 3).groupby(idx).sum().reindex(range(sectors), fill_value=0)
    ax2.bar(np.arange(sectors) * width, energy / energy.sum() * 100, width=width * 0.9)
    ax2.set_theta_zero_location("N")
    ax2.set_theta_direction(-1)
    ax2.set_title("Rosa de energía (% de v³ por sector)", fontsize=10, pad=14)

    ax3 = fig.add_subplot(1, 3, 3)
    ax3.bar(MONTHS, a.monthly_mwh.reindex(range(1, 13)).to_numpy())
    ax3.set(ylabel="MWh por aerogenerador", title="Producción bruta mensual media")
    ax3.tick_params(axis="x", labelsize=8)

    fig.suptitle(title)
    fig.tight_layout(rect=(0, 0, 1, 0.92))
    fig.savefig(path, dpi=130)
    plt.close(fig)


def screening_map(df: pd.DataFrame, path: Path) -> None:
    fig, ax = plt.subplots(figsize=(7, 6))
    vmin, vmax = df["factor_capacidad_bruto"].min() * 100, df["factor_capacidad_bruto"].max() * 100
    coastal = df["costera"] if "costera" in df else pd.Series(False, index=df.index)
    sc = ax.scatter(df.loc[~coastal, "lon"], df.loc[~coastal, "lat"], c=df.loc[~coastal, "factor_capacidad_bruto"] * 100,
                    s=140, cmap="viridis", marker="s", vmin=vmin, vmax=vmax, label="Celda interior")
    ax.scatter(df.loc[coastal, "lon"], df.loc[coastal, "lat"], c=df.loc[coastal, "factor_capacidad_bruto"] * 100,
               s=140, cmap="viridis", marker="s", vmin=vmin, vmax=vmax, edgecolors="red", linewidths=1.5,
               label="Celda costera (mezcla tierra y mar)")
    for _, r in df[~coastal].head(5).iterrows():
        ax.annotate(f"{r.factor_capacidad_bruto * 100:.0f} %", (r.lon, r.lat), xytext=(5, 5), textcoords="offset points", fontsize=8)
    fig.colorbar(sc, label="Factor de capacidad bruto (%)")
    ax.set(xlabel="Longitud", ylabel="Latitud", title="Cribado eólico ERA5 · V110-2.0 MW a 95 m")
    ax.set_aspect(1 / np.cos(np.deg2rad(df["lat"].mean())))
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.12), ncol=2, fontsize=8, frameon=False)
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(path, dpi=130)
    plt.close(fig)
