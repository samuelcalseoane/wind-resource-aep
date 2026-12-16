import numpy as np
import pandas as pd
import pytest

from windaep.energy import HOURS_PER_YEAR, Losses, aep_timeseries, aep_weibull
from windaep.resource import Weibull, air_density, density_at_height, extrapolate, shear_exponent
from windaep.turbine import RHO_STD, V110_2MW, V110_VESTAS_AEP_GWH, Turbine


# --- Curva de potencia -------------------------------------------------------------------

@pytest.mark.parametrize("mean_ms,vestas_gwh", V110_VESTAS_AEP_GWH.items())
def test_curve_reproduces_manufacturer_aep(mean_ms, vestas_gwh):
    """La curva paramétrica debe reproducir el gráfico de Vestas dentro de la incertidumbre
    de lectura del gráfico (±0,15 GWh ≈ ±2,3 % en el punto más bajo)."""
    model = aep_weibull(V110_2MW, Weibull.rayleigh(mean_ms)).aep_mwh / 1000
    assert model == pytest.approx(vestas_gwh, rel=0.023)


def test_curve_limits():
    v = np.array([0, 2.9, 3.0, 9.5, 15, 19.9, 20, 25])
    p = V110_2MW.power_kw(v)
    assert p[0] == p[1] == 0 and p[2] > 0  # arranque a 3 m/s
    assert p[-2] == p[-1] == 0 and p[-3] == 2000  # parada a 20 m/s
    assert np.all(p <= 2000)
    assert np.all(np.diff(V110_2MW.power_kw(np.linspace(3, 19.9, 200))) >= 0)  # monótona hasta la parada


def test_lower_air_density_reduces_power_below_rated_by_density_ratio():
    rho = 1.10
    v = 6.0  # muy por debajo de la nominal: P ∝ ρ·v³
    assert V110_2MW.power_kw(v, rho) == pytest.approx(V110_2MW.power_kw(v) * rho / RHO_STD, rel=1e-9)
    assert V110_2MW.power_kw(15.0, rho) == 2000  # a plena carga la densidad no importa


def test_tabulated_curve_from_csv(tmp_path):
    f = tmp_path / "curve.csv"
    f.write_text("wind_speed_ms,power_kw\n3,0\n4,100\n10,2000\n20,2000\n")
    t = Turbine.from_csv(f, "test", rotor_diameter_m=110, cut_out_ms=20)
    assert t.cut_in_ms == 4 and t.rated_kw == 2000
    assert float(t.power_kw(7.0)) == pytest.approx(100 + (7 - 4) / 6 * 1900)


# --- Recurso -----------------------------------------------------------------------------

def test_weibull_fit_recovers_parameters():
    rng = np.random.default_rng(0)
    sample = 7.5 * rng.weibull(2.1, size=50_000)
    w = Weibull.fit(sample)
    assert w.k == pytest.approx(2.1, rel=0.02)
    assert w.c == pytest.approx(7.5, rel=0.01)


def test_rayleigh_mean_and_pdf_normalisation():
    w = Weibull.rayleigh(6.8)
    assert w.k == 2 and w.mean == pytest.approx(6.8)
    v = np.linspace(0, 60, 60_001)
    assert np.trapezoid(w.pdf(v), v) == pytest.approx(1.0, abs=1e-6)


def test_standard_atmosphere_density():
    assert float(air_density(15.0, 1013.25)) == pytest.approx(1.225, abs=0.001)
    # A ~975 m (el páramo del TFM) la presión ronda los 905 hPa: ~9 % menos densidad.
    assert float(air_density(10.0, 905.0)) == pytest.approx(1.114, abs=0.002)
    assert float(density_at_height(1.2, 95, 10.0)) == pytest.approx(1.2 * np.exp(-95 / 8296), rel=1e-3)


def test_shear_exponent_recovered_from_power_law_profile():
    rng = np.random.default_rng(1)
    v10 = rng.uniform(4, 12, 5000)
    v100 = v10 * (100 / 10) ** 0.2
    assert shear_exponent(v10, v100, 10, 100) == pytest.approx(0.2, abs=1e-9)
    assert float(extrapolate(8.0, 100, 95, 0.2)) == pytest.approx(8.0 * 0.95**0.2)


# --- Energía -----------------------------------------------------------------------------

def test_constant_wind_gives_power_times_hours():
    idx = pd.date_range("2023-01-01", periods=HOURS_PER_YEAR, freq="h", tz="UTC")
    y, monthly = aep_timeseries(V110_2MW, pd.Series(15.0, index=idx))
    assert y.aep_mwh == pytest.approx(2000 * HOURS_PER_YEAR / 1000)
    assert y.capacity_factor == pytest.approx(1.0)
    assert monthly.sum() == pytest.approx(y.aep_mwh, rel=1e-6)


def test_timeseries_and_weibull_methods_agree():
    rng = np.random.default_rng(2)
    n = 10 * HOURS_PER_YEAR
    idx = pd.date_range("2015-01-01", periods=n, freq="h", tz="UTC")
    w = Weibull(2.0, 7.6)
    series = pd.Series(w.c * rng.weibull(w.k, n), index=idx)
    ts, _ = aep_timeseries(V110_2MW, series)
    assert ts.aep_mwh == pytest.approx(aep_weibull(V110_2MW, w).aep_mwh, rel=0.01)


def test_losses_compound_multiplicatively():
    loss = Losses(wake=0.1, availability=0.0, electrical=0.0, other=0.5)
    assert loss.net_factor == pytest.approx(0.9 * 0.5)
