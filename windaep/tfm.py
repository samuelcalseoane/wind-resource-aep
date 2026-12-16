"""Caso de estudio: parque eólico «Vientos del Páramo» (TFM del autor, 2022).

20 MW en Hontoria de la Cantera y Cogollos (Burgos): 10 × Vestas V110-2.0 MW, buje a 95 m,
cotas de 971 a 983 m. Coordenadas de los aerogeneradores en ETRS89 UTM 30N (Tabla 1 del
TFM), convertidas a latitud/longitud con pyproj (EPSG:25830 -> EPSG:4326).
"""

from __future__ import annotations

from scipy import optimize

from .energy import Yield, aep_weibull
from .resource import Weibull
from .turbine import Turbine

TURBINES_LATLON = [
    (42.17715, -3.65273),  # 01 · UTM 446092,7 / 4669651,0
    (42.17570, -3.65048),  # 02 · UTM 446277,1 / 4669489,6
    (42.17402, -3.64857),  # 03 · UTM 446433,3 / 4669300,9
    (42.17228, -3.64675),  # 04 · UTM 446582,5 / 4669106,6
    (42.17023, -3.64565),  # 05 · UTM 446671,2 / 4668878,2
    (42.16874, -3.64346),  # 06 · UTM 446851,4 / 4668712,2
    (42.16630, -3.65668),  # 07 · UTM 445757,4 / 4668449,8
    (42.16498, -3.65454),  # 08 · UTM 445932,7 / 4668301,5
    (42.16387, -3.65220),  # 09 · UTM 446124,7 / 4668176,2
    (42.16293, -3.64973),  # 10 · UTM 446328,5 / 4668070,7
]
CENTROID = (42.16962, -3.65008)
N_TURBINES = 10
HUB_HEIGHT_M = 95.0

# Cifras de producción que maneja el TFM (horas equivalentes a plena carga del parque).
TFM_FIGURES = {
    "Tabla 2 · recurso eólico (bruta)": 3867,
    "Cap. 11 · contaminación evitada (neta)": 3665,
    "Cap. 16 · estudio económico": 3396,
}


def implied_mean_wind(turbine: Turbine, full_load_hours: float) -> float:
    """Viento medio a altura de buje que daría esas horas equivalentes con una distribución
    de Rayleigh a 1,225 kg/m3 (las condiciones estándar del fabricante)."""
    f = lambda v: aep_weibull(turbine, Weibull.rayleigh(v)).full_load_hours - full_load_hours  # noqa: E731
    return float(optimize.brentq(f, 3.0, 15.0))


def park_gwh(y: Yield) -> float:
    return y.aep_mwh * N_TURBINES / 1000
