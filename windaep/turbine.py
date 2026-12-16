"""Curvas de potencia de aerogeneradores.

La curva oficial de la Vestas V110-2.0 MW no está publicada en abierto (Vestas la
distribuye en un documento de especificación de rendimiento). En su lugar se usa una
curva paramétrica construida con los datos públicos del aerogenerador y con un único
parámetro ajustado, el coeficiente de potencia efectivo, calibrado para reproducir el
gráfico de producción anual que Vestas sí publica (ver tests/test_turbine.py).

Si se dispone de la curva oficial, se puede cargar desde un CSV con `Turbine.from_csv`.
"""

from __future__ import annotations

import csv
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

RHO_STD = 1.225  # kg/m3, densidad de referencia de las curvas de potencia (IEC 61400-12-1)


@dataclass(frozen=True)
class Turbine:
    name: str
    rated_kw: float
    rotor_diameter_m: float
    cut_in_ms: float
    cut_out_ms: float
    cp_eff: float | None = None  # curva paramétrica: P = min(½·ρ·A·Cp·v³, P_nominal)
    table_ws: tuple[float, ...] = field(default=(), repr=False)  # curva tabulada (opcional)
    table_kw: tuple[float, ...] = field(default=(), repr=False)

    @property
    def swept_area_m2(self) -> float:
        return np.pi * (self.rotor_diameter_m / 2) ** 2

    def power_kw(self, wind_ms, air_density: float | np.ndarray = RHO_STD) -> np.ndarray:
        """Potencia eléctrica (kW) para un viento a altura de buje.

        La corrección por densidad sigue el método de IEC 61400-12-1 para máquinas con
        control de paso: se evalúa la curva de referencia en el viento equivalente
        v·(ρ/ρ₀)^(1/3), que conserva la energía cinética del flujo.
        """
        v = np.asarray(wind_ms, dtype=float)
        v_eq = v * np.cbrt(np.asarray(air_density, dtype=float) / RHO_STD)
        if self.table_ws:
            p = np.interp(v_eq, self.table_ws, self.table_kw, left=0.0, right=0.0)
        else:
            p_aero = 0.5 * RHO_STD * self.swept_area_m2 * self.cp_eff * v_eq**3 / 1000
            p = np.minimum(p_aero, self.rated_kw)
        # La parada por viento alto depende del viento real, no del equivalente.
        return np.where((v_eq >= self.cut_in_ms) & (v < self.cut_out_ms), p, 0.0)

    @classmethod
    def from_csv(cls, path: Path, name: str, rotor_diameter_m: float, cut_out_ms: float) -> "Turbine":
        """CSV con columnas wind_speed_ms,power_kw (curva a 1,225 kg/m3)."""
        with open(path, newline="", encoding="utf-8") as f:
            rows = [(float(r["wind_speed_ms"]), float(r["power_kw"])) for r in csv.DictReader(f)]
        ws, kw = zip(*sorted(rows))
        cut_in = next(w for w, p in zip(ws, kw) if p > 0)
        return cls(name, max(kw), rotor_diameter_m, cut_in, cut_out_ms, table_ws=ws, table_kw=kw)


# Datos públicos: Vestas V110-2.0 MW IEC IIIA. Rotor 110 m, 2.000 kW, arranque 3 m/s,
# parada 20 m/s. cp_eff ajustado al gráfico de AEP de Vestas (Rayleigh, 6,0-7,5 m/s).
V110_2MW = Turbine(
    name="Vestas V110-2.0 MW (curva paramétrica)",
    rated_kw=2000.0,
    rotor_diameter_m=110.0,
    cut_in_ms=3.0,
    cut_out_ms=20.0,
    cp_eff=0.445,
)

# Producción anual publicada por Vestas para la V110-2.0 MW (GWh), leída del gráfico de su
# web (reproducido en la pág. 17 del TFM). Condiciones estándar del fabricante: distribución
# de Rayleigh (Weibull k=2), 1,225 kg/m3, sin pérdidas. Lectura del gráfico: ±0,15 GWh.
V110_VESTAS_AEP_GWH = {6.0: 6.45, 6.5: 7.37, 7.0: 8.33, 7.5: 9.08}

TURBINES = {"v110": V110_2MW}
