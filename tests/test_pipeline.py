"""Pruebas del flujo completo sin red: la descarga se sustituye por datos sintéticos."""

import json

import numpy as np
import pandas as pd
import pytest

from windaep import era5, screening, tfm
from windaep.energy import HOURS_PER_YEAR
from windaep.site import assess
from windaep.turbine import V110_2MW


def synthetic_era5(n_years: int = 2, alpha: float = 0.18, pressure_hpa: float = 905.0, seed: int = 3) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    n = n_years * HOURS_PER_YEAR
    idx = pd.date_range("2020-01-01", periods=n, freq="h", tz="UTC")
    v100 = 7.4 * rng.weibull(2.0, n)
    df = pd.DataFrame(
        {
            "wind_speed_10m": v100 / (100 / 10) ** alpha,
            "wind_speed_100m": v100,
            "wind_direction_100m": rng.uniform(0, 360, n),
            "temperature_2m": 10 + 8 * np.sin(np.arange(n) * 2 * np.pi / HOURS_PER_YEAR),
            "surface_pressure": np.full(n, pressure_hpa),
        },
        index=idx,
    )
    df.attrs.update(latitude=42.17, longitude=-3.65, elevation=975.0)
    return df


def test_assessment_on_synthetic_site():
    a = assess(synthetic_era5(), V110_2MW, hub_height_m=95)
    assert a.shear_alpha == pytest.approx(0.18, abs=1e-6)
    assert a.mean_wind_hub_ms < 7.4 * 0.8863  # 95 m < 100 m: algo menos de viento
    assert 1.08 < a.mean_air_density < 1.13
    # La densidad baja del páramo resta energía respecto a la curva estándar.
    assert a.gross_timeseries.aep_mwh < a.gross_std_density.aep_mwh * 0.95
    assert a.gross_weibull.aep_mwh == pytest.approx(a.gross_timeseries.aep_mwh, rel=0.03)
    assert a.net.aep_mwh < a.gross_timeseries.aep_mwh
    assert a.monthly_mwh.sum() == pytest.approx(a.gross_timeseries.aep_mwh, rel=1e-6)


def test_fetch_requests_metres_per_second_and_uses_cache(tmp_path, monkeypatch):
    """La API de Open-Meteo devuelve el viento en km/h salvo que se pida m/s: un olvido aquí
    multiplicaría el viento por 3,6 y la energía por mucho más."""
    monkeypatch.setattr(era5, "CACHE_DIR", tmp_path)
    calls = []

    class FakeResponse:
        status_code = 200

        def raise_for_status(self):
            pass

        def json(self):
            return {
                "latitude": 42.17, "longitude": -3.65, "elevation": 975.0,
                "hourly": {
                    "time": ["2024-01-01T00:00", "2024-01-01T01:00"],
                    "wind_speed_10m": [5.0, 6.0], "wind_speed_100m": [7.0, 8.0],
                    "wind_direction_100m": [270, 280], "temperature_2m": [5.0, 5.5],
                    "surface_pressure": [905.0, 905.1],
                },
            }

    def fake_get(url, params, timeout):
        calls.append(params)
        return FakeResponse()

    monkeypatch.setattr(era5.requests, "get", fake_get)
    df = era5.fetch(42.17, -3.65, "2024-01-01", "2024-01-01")
    df_again = era5.fetch(42.17, -3.65, "2024-01-01", "2024-01-01")
    assert calls[0]["wind_speed_unit"] == "ms" and calls[0]["models"] == "era5"
    assert len(calls) == 1  # la segunda vez sale de la caché
    assert df["wind_speed_100m"].tolist() == [7.0, 8.0] and df.attrs["elevation"] == 975.0
    assert df.equals(df_again)
    assert json.loads(next(tmp_path.iterdir()).read_text())[0]["latitude"] == 42.17


def test_screening_skips_sea_points_and_ranks_by_capacity_factor(monkeypatch, tmp_path):
    land_windy = synthetic_era5(1, seed=4)
    land_calm = synthetic_era5(1, seed=5)
    land_calm["wind_speed_100m"] *= 0.7
    land_calm["wind_speed_10m"] *= 0.7
    sea = synthetic_era5(1, seed=6)
    # Malla de una fila: mar en lon 0, tierra en lon 0,25 (costera) y 0,5 (interior).
    sea.attrs.update(latitude=0.0, longitude=0.0, elevation=0.0)
    land_windy.attrs.update(latitude=0.0, longitude=0.25)
    land_calm.attrs.update(latitude=0.0, longitude=0.5)
    monkeypatch.setattr(screening.era5, "fetch_many", lambda points, start, end: [land_calm, sea, land_windy])
    df = screening.run(V110_2MW, 95, "2024-01-01", "2024-12-31", bbox={"lat_min": 0, "lat_max": 0, "lon_min": 0, "lon_max": 0.5}, step=0.25)
    assert len(df) == 2
    assert df["factor_capacidad_bruto"].is_monotonic_decreasing
    assert df.set_index("lon")["costera"].to_dict() == {0.25: True, 0.5: False}
    out = tmp_path / "c.geojson"
    screening.to_geojson(df, out)
    features = json.loads(out.read_text())["features"]
    assert len(features) == 2 and isinstance(features[0]["properties"]["costera"], bool)


def test_grid_and_tfm_helpers():
    assert len(screening.grid(screening.GALICIA_BBOX, 0.25)) == 9 * 11
    hours = 3000
    implied = tfm.implied_mean_wind(V110_2MW, hours)
    from windaep.energy import aep_weibull
    from windaep.resource import Weibull
    assert aep_weibull(V110_2MW, Weibull.rayleigh(implied)).full_load_hours == pytest.approx(hours, rel=1e-6)
    lat = np.mean([p[0] for p in tfm.TURBINES_LATLON])
    lon = np.mean([p[1] for p in tfm.TURBINES_LATLON])
    assert (lat, lon) == pytest.approx(tfm.CENTROID, abs=1e-4)
