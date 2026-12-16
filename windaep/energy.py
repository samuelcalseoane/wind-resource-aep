"""Producción anual de energía (AEP): por serie temporal y por distribución de Weibull."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy import integrate

from .resource import Weibull
from .turbine import RHO_STD, Turbine

HOURS_PER_YEAR = 8766  # año medio, incluye bisiestos


@dataclass(frozen=True)
class Losses:
    """Pérdidas de un parque respecto a la producción bruta de sus aerogeneradores aislados.

    Valores por defecto: órdenes de magnitud habituales en evaluaciones de recurso; la
    disponibilidad es la garantizada en el TFM (98,6 %).
    """

    wake: float = 0.07  # estelas entre aerogeneradores
    availability: float = 0.014  # 1 - disponibilidad
    electrical: float = 0.02  # transformación y red interna
    other: float = 0.02  # degradación de palas, histéresis, paradas por fauna o ruido

    @property
    def net_factor(self) -> float:
        f = 1.0
        for loss in (self.wake, self.availability, self.electrical, self.other):
            f *= 1 - loss
        return f


@dataclass(frozen=True)
class Yield:
    aep_mwh: float  # por aerogenerador
    capacity_factor: float
    full_load_hours: float

    @classmethod
    def from_aep(cls, aep_mwh: float, rated_kw: float) -> "Yield":
        hours = aep_mwh * 1000 / rated_kw
        return cls(aep_mwh, hours / HOURS_PER_YEAR, hours)

    def scaled(self, factor: float, rated_kw: float) -> "Yield":
        return Yield.from_aep(self.aep_mwh * factor, rated_kw)


def aep_weibull(turbine: Turbine, dist: Weibull, air_density: float = RHO_STD) -> Yield:
    """AEP = horas/año · ∫ P(v)·f(v) dv."""
    integrand = lambda v: float(turbine.power_kw(v, air_density)) * float(dist.pdf(v))  # noqa: E731
    breaks = [turbine.cut_in_ms, turbine.cut_out_ms]
    mean_kw, _ = integrate.quad(integrand, 0, 40, points=breaks, limit=200)
    return Yield.from_aep(mean_kw * HOURS_PER_YEAR / 1000, turbine.rated_kw)


def aep_timeseries(turbine: Turbine, wind_hub_ms: pd.Series, air_density: pd.Series | float = RHO_STD) -> tuple[Yield, pd.Series]:
    """AEP a partir de una serie horaria: potencia media × horas del año.

    Devuelve también la producción mensual media (MWh) para ver la estacionalidad.
    """
    power = pd.Series(turbine.power_kw(wind_hub_ms.to_numpy(), np.asarray(air_density)), index=wind_hub_ms.index)
    years = len(power) / HOURS_PER_YEAR
    monthly = power.groupby(power.index.month).sum() / years / 1000
    return Yield.from_aep(float(power.mean()) * HOURS_PER_YEAR / 1000, turbine.rated_kw), monthly
