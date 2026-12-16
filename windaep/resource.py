"""Recurso eólico: distribución de Weibull, cizalladura vertical y densidad del aire."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy import special, stats

R_DRY_AIR = 287.05  # J/(kg·K)


@dataclass(frozen=True)
class Weibull:
    k: float  # forma
    c: float  # escala (m/s)

    @property
    def mean(self) -> float:
        return self.c * special.gamma(1 + 1 / self.k)

    def pdf(self, v):
        v = np.asarray(v, dtype=float)
        return (self.k / self.c) * (v / self.c) ** (self.k - 1) * np.exp(-((v / self.c) ** self.k))

    @classmethod
    def rayleigh(cls, mean_ms: float) -> "Weibull":
        """Weibull con k=2 y la media indicada: la convención de los fabricantes."""
        return cls(2.0, mean_ms / special.gamma(1.5))

    @classmethod
    def fit(cls, wind_ms) -> "Weibull":
        """Ajuste por máxima verosimilitud. Se descartan las calmas (v≈0), que la Weibull no admite."""
        v = np.asarray(wind_ms, dtype=float)
        v = v[np.isfinite(v) & (v > 0.1)]
        k, _, c = stats.weibull_min.fit(v, floc=0)
        return cls(float(k), float(c))


def air_density(temperature_c, pressure_hpa):
    """Densidad del aire seco: ρ = p / (R·T)."""
    return np.asarray(pressure_hpa, dtype=float) * 100 / (R_DRY_AIR * (np.asarray(temperature_c, dtype=float) + 273.15))


def density_at_height(rho_surface, height_m, temperature_c):
    """Corrige la densidad de superficie a la altura de buje con la atmósfera isoterma
    (escala de altura H = R·T/g). A 95 m la corrección es de ~1 %."""
    t = np.asarray(temperature_c, dtype=float) + 273.15
    return np.asarray(rho_surface) * np.exp(-9.80665 * height_m / (R_DRY_AIR * t))


def shear_exponent(v_low, v_high, h_low: float, h_high: float, min_speed: float = 3.0) -> float:
    """Exponente α de la ley potencial v(h) = v_ref·(h/h_ref)^α, estimado como mediana
    horaria. Se excluyen vientos flojos, donde el perfil no sigue la ley potencial."""
    v_low, v_high = np.asarray(v_low, float), np.asarray(v_high, float)
    ok = (v_low > min_speed) & (v_high > min_speed)
    return float(np.median(np.log(v_high[ok] / v_low[ok]) / np.log(h_high / h_low)))


def extrapolate(v_ref, h_ref: float, h_target: float, alpha: float):
    return np.asarray(v_ref, dtype=float) * (h_target / h_ref) ** alpha
