"""Descarga de series horarias del reanálisis ERA5 a través de la API histórica de Open-Meteo.

ERA5 (ECMWF / Copernicus) tiene una resolución de ~0,25° (~25 km). Representa bien el
régimen de vientos regional, pero no los efectos locales de una cresta o un collado: para
micro-implantación hacen falta mediciones in situ (la torre meteorológica del proyecto).
"""

from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path

import pandas as pd
import requests

API = "https://archive-api.open-meteo.com/v1/archive"
VARIABLES = ["wind_speed_10m", "wind_speed_100m", "wind_direction_100m", "temperature_2m", "surface_pressure"]
CACHE_DIR = Path("data/cache")


def _cache_path(params: dict) -> Path:
    key = hashlib.sha1(json.dumps(params, sort_keys=True).encode()).hexdigest()[:16]
    return CACHE_DIR / f"era5_{key}.json"


def _get(params: dict, retries: int = 4) -> list[dict]:
    path = _cache_path(params)
    if path.exists():
        return json.loads(path.read_text())
    for attempt in range(retries):
        r = requests.get(API, params=params, timeout=120)
        if r.status_code == 429:  # límite de la API gratuita: esperar y reintentar
            time.sleep(15 * (attempt + 1))
            continue
        r.raise_for_status()
        data = r.json()
        data = data if isinstance(data, list) else [data]
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data))
        return data
    raise RuntimeError("Open-Meteo sigue devolviendo 429 (límite de peticiones). Prueba más tarde.")


def _to_frame(block: dict) -> pd.DataFrame:
    hourly = block["hourly"]
    df = pd.DataFrame(hourly).set_index("time")
    df.index = pd.to_datetime(df.index, utc=True)
    df.attrs.update(latitude=block["latitude"], longitude=block["longitude"], elevation=block.get("elevation"))
    return df.dropna()


def fetch(lat: float, lon: float, start: str, end: str) -> pd.DataFrame:
    """Serie horaria de un punto. Viento en m/s (la API usa km/h por defecto)."""
    params = {
        "latitude": round(lat, 4),
        "longitude": round(lon, 4),
        "start_date": start,
        "end_date": end,
        "hourly": ",".join(VARIABLES),
        "wind_speed_unit": "ms",
        "timezone": "UTC",
        "models": "era5",
    }
    return _to_frame(_get(params)[0])


def fetch_many(points: list[tuple[float, float]], start: str, end: str, batch: int = 10) -> list[pd.DataFrame]:
    """Varios puntos, en lotes (la API acepta listas de coordenadas en una sola petición)."""
    frames: list[pd.DataFrame] = []
    for i in range(0, len(points), batch):
        chunk = points[i : i + batch]
        params = {
            "latitude": ",".join(f"{p[0]:.4f}" for p in chunk),
            "longitude": ",".join(f"{p[1]:.4f}" for p in chunk),
            "start_date": start,
            "end_date": end,
            "hourly": ",".join(VARIABLES),
            "wind_speed_unit": "ms",
            "timezone": "UTC",
            "models": "era5",
        }
        frames.extend(_to_frame(b) for b in _get(params))
        print(f"  {min(i + batch, len(points))}/{len(points)} puntos", flush=True)
    return frames
