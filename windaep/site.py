"""Evaluación completa de un emplazamiento a partir de una serie horaria de ERA5."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from .energy import Losses, Yield, aep_timeseries, aep_weibull
from .resource import Weibull, air_density, density_at_height, extrapolate, shear_exponent
from .turbine import Turbine


@dataclass
class SiteAssessment:
    latitude: float
    longitude: float
    elevation_m: float | None
    years: float
    hub_height_m: float
    shear_alpha: float
    mean_wind_hub_ms: float
    weibull_hub: Weibull
    mean_air_density: float
    gross_timeseries: Yield  # aerogenerador aislado, densidad real del emplazamiento
    gross_weibull: Yield  # misma Weibull, densidad real (comprobación cruzada)
    gross_std_density: Yield  # serie temporal suponiendo 1,225 kg/m3 (para aislar el efecto de la densidad)
    net: Yield  # tras pérdidas de parque
    monthly_mwh: pd.Series
    wind_hub_ms: pd.Series
    direction_deg: pd.Series


def assess(df: pd.DataFrame, turbine: Turbine, hub_height_m: float, losses: Losses = Losses()) -> SiteAssessment:
    alpha = shear_exponent(df["wind_speed_10m"], df["wind_speed_100m"], 10, 100)
    v_hub = pd.Series(extrapolate(df["wind_speed_100m"], 100, hub_height_m, alpha), index=df.index)
    rho_surface = air_density(df["temperature_2m"], df["surface_pressure"])
    rho_hub = pd.Series(density_at_height(rho_surface, hub_height_m, df["temperature_2m"]), index=df.index)

    gross, monthly = aep_timeseries(turbine, v_hub, rho_hub)
    gross_std, _ = aep_timeseries(turbine, v_hub)
    dist = Weibull.fit(v_hub)

    return SiteAssessment(
        latitude=df.attrs.get("latitude", np.nan),
        longitude=df.attrs.get("longitude", np.nan),
        elevation_m=df.attrs.get("elevation"),
        years=len(df) / 8766,
        hub_height_m=hub_height_m,
        shear_alpha=alpha,
        mean_wind_hub_ms=float(v_hub.mean()),
        weibull_hub=dist,
        mean_air_density=float(rho_hub.mean()),
        gross_timeseries=gross,
        gross_weibull=aep_weibull(turbine, dist, float(rho_hub.mean())),
        gross_std_density=gross_std,
        net=gross.scaled(losses.net_factor, turbine.rated_kw),
        monthly_mwh=monthly,
        wind_hub_ms=v_hub,
        direction_deg=df["wind_direction_100m"],
    )
