"""Modelo económico del TFM, reproducido para recalcularlo con la producción de ERA5.

El TFM calcula la TIR, el VAN y el payback sobre el margen de explotación de cada año
(ingresos − O&M − otros costes − peajes), antes de impuestos y con los precios y costes
creciendo con el IPC. Con estas hipótesis, el modelo reproduce al centésimo la TIR del TFM
(11,86 %) y las ocho TIR de su análisis de sensibilidad (ver tests).

Los VAN del TFM salen divididos por 1,08 respecto a los de este modelo, porque la inversión
inicial quedó dentro de la función VNA de la hoja de cálculo y se descontó un año. No cambia
la TIR ni las conclusiones. Aquí el VAN se calcula con la inversión en el año 0.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy import optimize


@dataclass(frozen=True)
class Economics:
    investment_eur: float = 18_495_397.99
    years: int = 20
    price_eur_mwh: float = 51.0  # PPA
    opex_eur_mwh: float = 9.8 + 12.4 + 0.5  # O&M + otros costes de explotación + peaje de acceso
    inflation: float = 0.04  # IPC aplicado a precio y costes
    discount_rate: float = 0.08  # TIR mínima exigida

    def cash_flows(self, energy_mwh: float, price_eur_mwh: float | None = None) -> np.ndarray:
        price = self.price_eur_mwh if price_eur_mwh is None else price_eur_mwh
        growth = (1 + self.inflation) ** np.arange(self.years)
        return energy_mwh * (price - self.opex_eur_mwh) * growth

    def npv(self, flows: np.ndarray, rate: float | None = None) -> float:
        r = self.discount_rate if rate is None else rate
        return float(-self.investment_eur + np.sum(flows / (1 + r) ** np.arange(1, len(flows) + 1)))

    def irr(self, flows: np.ndarray) -> float:
        return float(optimize.brentq(lambda r: self.npv(flows, r), -0.9, 1.0))

    def discounted_payback(self, flows: np.ndarray) -> float | None:
        discounted = flows / (1 + self.discount_rate) ** np.arange(1, len(flows) + 1)
        balance = -self.investment_eur
        for year, value in enumerate(discounted):
            if balance + value >= 0:
                return year + (-balance) / value
            balance += value
        return None

    def break_even_price(self, energy_mwh: float) -> float:
        """Precio de venta con el que el VAN es cero (TIR = tasa mínima exigida)."""
        return float(optimize.brentq(lambda p: self.npv(self.cash_flows(energy_mwh, p)), 0.0, 500.0))


# Energía vendida en el TFM: 20 MW × 3.396 h × 98,6 % de disponibilidad.
TFM_ENERGY_MWH = 20 * 3396 * 0.986
# Análisis de sensibilidad del TFM (Tabla 9): precio (€/MWh) -> TIR.
TFM_SENSITIVITY_IRR = {30: -0.0196, 38: 0.0464, 43: 0.0769, 44: 0.0825, 46: 0.0933, 54: 0.1328, 62: 0.1684, 70: 0.2018}
TFM_IRR = 0.1186
