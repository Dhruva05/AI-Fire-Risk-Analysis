"""Stable JSON contract for Python, website routes, and saved snapshots."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass
class Location:
    name: str
    latitude: float
    longitude: float
    timezone: str
    country_code: str | None = None
    admin1: str | None = None


@dataclass
class HealthConditions:
    pm25: float | None
    us_aqi: float | None
    aerosol_optical_depth: float | None
    uv_index: float | None
    interpretation: str
    source_timestamp: str | None


@dataclass
class PredictionDay:
    date: str
    lead_day: int
    probability: float | None
    probability_status: str
    danger_score: float
    danger_category: dict[str, Any]
    calibration_coverage: str
    reference_level: str
    weather: dict[str, float | None]
    fwi: dict[str, float]
    contextual_drivers: list[str]
    health_conditions: HealthConditions
    warnings: list[str] = field(default_factory=list)


@dataclass
class PredictionResult:
    model_version: str
    model_mode: str
    generated_at: str
    data_timestamp: str
    location: Location
    cell_id: str
    target_definition: str
    score_definition: str
    days: list[PredictionDay]
    live_detections: list[dict[str, Any]]
    source_timestamps: dict[str, str | None]
    warnings: list[str]
    privacy: str = "Precise searches are processed transiently and saved only in this browser when requested."

    def to_dict(self) -> dict[str, Any]:
        raw = asdict(self)
        return _camelize_mapping(raw)


def _camelize(name: str) -> str:
    first, *rest = name.split("_")
    return first + "".join(part.capitalize() for part in rest)


def _camelize_mapping(value: Any) -> Any:
    if isinstance(value, dict):
        return {_camelize(key): _camelize_mapping(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_camelize_mapping(item) for item in value]
    return value
