"""Prepared-data contracts and deterministic fixture generation."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
import hashlib
from pathlib import Path

import numpy as np
import pandas as pd


NATURAL_IGBP_CLASSES = tuple(range(1, 12))


@dataclass(frozen=True)
class SplitDefinition:
    train_end: int = 2021
    validation_year: int = 2022
    calibration_year: int = 2023
    test_start: int = 2024
    test_end: int = 2025


def split_name(year: int, spatial_holdout: bool) -> str:
    if spatial_holdout:
        return "spatial_test"
    if year <= 2021:
        return "train"
    if year == 2022:
        return "validation"
    if year == 2023:
        return "calibration"
    if 2024 <= year <= 2025:
        return "temporal_test"
    return "excluded"


def assign_spatial_holdout(parent_cell: str) -> bool:
    """Stable 10% holdout assignment; production preparation stratifies it."""
    return int(hashlib.sha256(parent_cell.encode("utf-8")).hexdigest()[:8], 16) % 10 == 0


def validate_label_rows(frame: pd.DataFrame) -> list[str]:
    issues: list[str] = []
    required = {"cell_id", "local_date", "label", "vegetation_fraction", "igbp_class"}
    missing = required - set(frame.columns)
    if missing:
        issues.append(f"missing required columns: {sorted(missing)}")
        return issues
    if frame.duplicated(["cell_id", "local_date"]).any():
        issues.append("duplicate H3 cell/local-day rows")
    if not frame["label"].isin([0, 1]).all():
        issues.append("labels must be binary")
    if not frame["vegetation_fraction"].between(0, 1).all():
        issues.append("vegetation_fraction must be between 0 and 1")
    if (~frame["igbp_class"].isin(NATURAL_IGBP_CLASSES)).any():
        issues.append("unsupported IGBP classes present")
    if (frame["vegetation_fraction"] < 0.30).any():
        issues.append("rows below the 30% supported-vegetation threshold")
    return issues


def create_fixture(path: str | Path, rows: int = 12_000, seed: int = 20250715) -> Path:
    """Create a deterministic synthetic fixture for engineering tests only."""
    rng = np.random.default_rng(seed)
    years = rng.integers(2013, 2026, rows)
    day_of_year = rng.integers(1, 366, rows)
    forecast_lead = rng.integers(1, 8, rows)
    latitude = rng.uniform(-55, 70, rows)
    temperature = 13 + 13 * np.sin((day_of_year - 172) / 365 * 2 * np.pi) * np.sign(latitude + 1e-3) + rng.normal(0, 6, rows)
    relative_humidity = np.clip(62 - 0.8 * temperature + rng.normal(0, 14, rows), 8, 100)
    wind_speed = np.clip(rng.gamma(2.2, 5.0, rows), 0, 70)
    wind_gust = np.clip(wind_speed * rng.uniform(1.1, 1.8, rows), wind_speed, 110)
    precipitation_24h = np.where(rng.random(rows) < 0.32, rng.gamma(1.2, 5.0, rows), 0.0)
    precipitation_7d = precipitation_24h + rng.gamma(1.3, 8.0, rows)
    vpd = np.clip((100 - relative_humidity) / 100 * np.exp(0.055 * temperature), 0, 8)
    fwi = np.clip(0.4 * temperature + 0.55 * (50 - relative_humidity) + 0.35 * wind_speed - 0.7 * precipitation_24h + rng.normal(0, 5, rows), 0, 80)
    snow_depth = np.where(temperature < 1, np.clip(rng.gamma(1.2, 0.08, rows), 0, 1.5), 0.0)
    ffmc = np.clip(78 + 0.22 * fwi - 0.25 * precipitation_24h + rng.normal(0, 3, rows), 0, 101)
    dmc = np.clip(4 + 1.1 * fwi + rng.normal(0, 8, rows), 0, 300)
    dc = np.clip(20 + 3.8 * fwi + rng.normal(0, 25, rows), 0, 900)
    isi = np.clip(0.22 * fwi + 0.08 * wind_speed + rng.normal(0, 1.5, rows), 0, 70)
    bui = np.clip(0.55 * dmc + 0.12 * dc + rng.normal(0, 8, rows), 0, 500)
    elevation = np.clip(rng.gamma(1.8, 260, rows), 0, 5000)
    slope = np.clip(rng.gamma(1.5, 5.0, rows), 0, 60)
    logits = -5.2 + 0.055 * fwi + 0.28 * vpd + 0.012 * wind_speed - 0.08 * (forecast_lead - 1)
    probability = 1 / (1 + np.exp(-logits))
    labels = rng.binomial(1, probability)
    parent = np.array([f"r3-{index % 700:03d}" for index in rng.integers(0, 700, rows)])
    spatial = np.array([assign_spatial_holdout(value) for value in parent])
    frame = pd.DataFrame(
        {
            "cell_id": [f"fixture-r5-{index:08d}" for index in range(rows)],
            "parent_r3": parent,
            "year": years,
            "local_date": [(date(int(year), 1, 1) + timedelta(days=int(day) - 1)).isoformat() for year, day in zip(years, day_of_year)],
            "day_of_year": day_of_year,
            "forecast_lead": forecast_lead,
            "latitude": latitude,
            "continent": rng.choice(["Africa", "Asia", "Europe", "North America", "Oceania", "South America"], rows),
            "igbp_class": rng.integers(1, 12, rows),
            "vegetation_fraction": rng.uniform(0.3, 1.0, rows),
            "temperature": temperature,
            "relative_humidity": relative_humidity,
            "minimum_humidity": np.clip(relative_humidity - rng.uniform(0, 18, rows), 3, 100),
            "wind_speed": wind_speed,
            "wind_gust": wind_gust,
            "precipitation_24h": precipitation_24h,
            "precipitation_7d": precipitation_7d,
            "vpd": vpd,
            "soil_moisture": np.clip(0.45 - 0.035 * vpd + rng.normal(0, 0.08, rows), 0.02, 0.7),
            "snow_depth": snow_depth,
            "ffmc": ffmc,
            "dmc": dmc,
            "dc": dc,
            "isi": isi,
            "bui": bui,
            "fwi": fwi,
            "elevation": elevation,
            "slope": slope,
            "doy_sin": np.sin(day_of_year / 365.25 * 2 * np.pi),
            "doy_cos": np.cos(day_of_year / 365.25 * 2 * np.pi),
            "season": [_season(int(day), float(lat)) for day, lat in zip(day_of_year, latitude)],
            "label": labels,
            "spatial_holdout": spatial,
        }
    )
    frame["split"] = [split_name(int(year), bool(holdout)) for year, holdout in zip(years, spatial)]
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.suffix == ".parquet":
        try:
            frame.to_parquet(destination, index=False)
        except ImportError:
            destination = destination.with_suffix(".csv")
            frame.to_csv(destination, index=False)
    else:
        frame.to_csv(destination, index=False)
    return destination


def _season(day_of_year: int, latitude: float) -> str:
    index = ((day_of_year - 1) // 91) % 4
    north = ("winter", "spring", "summer", "autumn")
    south = ("summer", "autumn", "winter", "spring")
    return (north if latitude >= 0 else south)[index]
