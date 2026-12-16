"""Cribado regional: recorre una malla de puntos y los ordena por factor de capacidad.

Con la resolución de ERA5 (~25 km) esto es un mapa de régimen de vientos para priorizar
zonas, no un estudio de implantación: las crestas donde se sitúan los parques gallegos
quedan promediadas dentro de cada celda.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from . import era5
from .site import assess
from .turbine import Turbine

# Rectángulo que contiene Galicia, alineado con la malla de ERA5 (múltiplos de 0,25°). Incluye
# franjas de Asturias, León, Zamora y el norte de Portugal; los puntos de mar se descartan por su cota.
GALICIA_BBOX = {"lat_min": 41.75, "lat_max": 43.75, "lon_min": -9.25, "lon_max": -6.75}


def grid(bbox: dict, step: float) -> list[tuple[float, float]]:
    lats = np.arange(bbox["lat_min"], bbox["lat_max"] + 1e-9, step)
    lons = np.arange(bbox["lon_min"], bbox["lon_max"] + 1e-9, step)
    return [(round(float(a), 4), round(float(o), 4)) for a in lats for o in lons]


def run(turbine: Turbine, hub_height_m: float, start: str, end: str, step: float = 0.25, bbox: dict = GALICIA_BBOX) -> pd.DataFrame:
    points = grid(bbox, step)
    print(f"Descargando {len(points)} puntos de ERA5 ({start} a {end})...")
    rows, sea = [], []
    for df in era5.fetch_many(points, start, end):
        elevation = df.attrs.get("elevation")
        if elevation is not None and elevation <= 1:  # mar
            sea.append((df.attrs["latitude"], df.attrs["longitude"]))
            continue
        a = assess(df, turbine, hub_height_m)
        rows.append(
            {
                "lat": a.latitude,
                "lon": a.longitude,
                "cota_m": elevation,
                "viento_buje_ms": round(a.mean_wind_hub_ms, 2),
                "weibull_k": round(a.weibull_hub.k, 2),
                "densidad_kgm3": round(a.mean_air_density, 3),
                "factor_capacidad_bruto": round(a.gross_timeseries.capacity_factor, 4),
                "horas_equivalentes_brutas": round(a.gross_timeseries.full_load_hours),
            }
        )
    out = pd.DataFrame(rows)
    # Una celda de tierra con una celda de mar al lado mezcla ambos regímenes de viento: sobre el
    # mar la rugosidad es menor y el viento, mayor. Se marca para no confundirla con un buen
    # emplazamiento en tierra.
    tol = step * 1.01
    out["costera"] = [
        any(abs(r.lat - a) <= tol and abs(r.lon - o) <= tol for a, o in sea) for r in out.itertuples()
    ]
    return out.sort_values("factor_capacidad_bruto", ascending=False).reset_index(drop=True)


def to_geojson(df: pd.DataFrame, path: Path) -> None:
    features = [
        {
            "type": "Feature",
            "geometry": {"type": "Point", "coordinates": [r.lon, r.lat]},
            "properties": {
                k: (None if pd.isna(v) else (v.item() if hasattr(v, "item") else v))
                for k, v in r._asdict().items()
                if k not in ("lat", "lon", "Index")
            },
        }
        for r in df.itertuples()
    ]
    path.write_text(json.dumps({"type": "FeatureCollection", "features": features}, ensure_ascii=False, indent=1))
