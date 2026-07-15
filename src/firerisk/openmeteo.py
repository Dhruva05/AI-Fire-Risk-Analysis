"""Small, dependency-light Open-Meteo geocoding, weather, and AQ client."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen


class UpstreamError(RuntimeError):
    pass


@dataclass(frozen=True)
class GeocodingCandidate:
    name: str
    latitude: float
    longitude: float
    timezone: str
    country_code: str | None
    admin1: str | None
    country: str | None

    @property
    def display_name(self) -> str:
        parts = [self.name, self.admin1, self.country]
        return ", ".join(str(part) for part in parts if part)


def _get_json(base: str, params: dict[str, Any], timeout: float = 20.0) -> dict[str, Any]:
    query = urlencode({key: value for key, value in params.items() if value is not None})
    request = Request(f"{base}?{query}", headers={"User-Agent": "GlobalWildlandFireRiskExplorer/0.1 research"})
    try:
        with urlopen(request, timeout=timeout) as response:
            return json.loads(response.read().decode("utf-8"))
    except HTTPError as exc:
        raise UpstreamError(f"Open-Meteo returned HTTP {exc.code}") from exc
    except (URLError, TimeoutError, json.JSONDecodeError) as exc:
        raise UpstreamError(f"Open-Meteo request failed: {exc}") from exc


def geocode(query: str, count: int = 8) -> list[GeocodingCandidate]:
    payload = _get_json(
        "https://geocoding-api.open-meteo.com/v1/search",
        {"name": query, "count": count, "language": "en", "format": "json"},
    )
    return [
        GeocodingCandidate(
            name=item["name"],
            latitude=float(item["latitude"]),
            longitude=float(item["longitude"]),
            timezone=item.get("timezone") or "UTC",
            country_code=item.get("country_code"),
            admin1=item.get("admin1"),
            country=item.get("country"),
        )
        for item in payload.get("results", [])
    ]


def weather(latitude: float, longitude: float, days: int = 7, past_days: int = 92) -> dict[str, Any]:
    return _get_json(
        "https://api.open-meteo.com/v1/forecast",
        {
            "latitude": latitude,
            "longitude": longitude,
            "timezone": "auto",
            "past_days": past_days,
            "forecast_days": days + 1,
            "temperature_unit": "celsius",
            "wind_speed_unit": "kmh",
            "precipitation_unit": "mm",
            "hourly": ",".join(
                [
                    "temperature_2m",
                    "relative_humidity_2m",
                    "precipitation",
                    "wind_speed_10m",
                    "wind_gusts_10m",
                    "soil_moisture_0_to_1cm",
                    "vapor_pressure_deficit",
                    "snow_depth",
                ]
            ),
            "daily": "uv_index_max",
        },
    )


def air_quality(latitude: float, longitude: float, days: int = 7) -> dict[str, Any]:
    return _get_json(
        "https://air-quality-api.open-meteo.com/v1/air-quality",
        {
            "latitude": latitude,
            "longitude": longitude,
            "timezone": "auto",
            "forecast_days": days + 1,
            "hourly": "pm2_5,us_aqi,aerosol_optical_depth,uv_index",
        },
    )


def _hourly_rows(payload: dict[str, Any]) -> list[dict[str, Any]]:
    hourly = payload.get("hourly", {})
    times = hourly.get("time", [])
    return [
        {key: values[index] if index < len(values) else None for key, values in hourly.items() if key != "time"}
        | {"time": datetime.fromisoformat(timestamp)}
        for index, timestamp in enumerate(times)
    ]


def daily_noon_weather(payload: dict[str, Any]) -> list[dict[str, Any]]:
    """Aggregate local hourly data to official-style noon/prior-24h inputs."""
    rows = _hourly_rows(payload)
    daily: list[dict[str, Any]] = []
    by_date: dict[date, list[dict[str, Any]]] = {}
    for row in rows:
        by_date.setdefault(row["time"].date(), []).append(row)
    uv_dates = payload.get("daily", {}).get("time", [])
    uv_values = payload.get("daily", {}).get("uv_index_max", [])
    uv_map = {date.fromisoformat(day): uv_values[index] for index, day in enumerate(uv_dates) if index < len(uv_values)}
    ordered_dates = sorted(by_date)
    all_rows = sorted(rows, key=lambda item: item["time"])
    for day in ordered_dates:
        noon = min(by_date[day], key=lambda item: abs(item["time"].hour - 12))
        cutoff = noon["time"]
        prior = [item for item in all_rows if 0 < (cutoff - item["time"]).total_seconds() <= 24 * 3600]
        precipitation = sum(float(item.get("precipitation") or 0.0) for item in prior)
        humidities = [float(item["relative_humidity_2m"]) for item in by_date[day] if item.get("relative_humidity_2m") is not None]
        daily.append(
            {
                "date": day.isoformat(),
                "month": day.month,
                "temperature": _float(noon.get("temperature_2m")),
                "relative_humidity": _float(noon.get("relative_humidity_2m")),
                "minimum_humidity": min(humidities) if humidities else None,
                "rain": precipitation,
                "wind_speed": _float(noon.get("wind_speed_10m")),
                "wind_gusts": _float(noon.get("wind_gusts_10m")),
                "soil_moisture": _float(noon.get("soil_moisture_0_to_1cm")),
                "vpd": _float(noon.get("vapor_pressure_deficit")),
                "snow_depth": _float(noon.get("snow_depth")),
                "uv_index": _float(uv_map.get(day)),
            }
        )
    return daily


def daily_air_quality(payload: dict[str, Any]) -> dict[str, dict[str, float | None]]:
    by_date: dict[date, list[dict[str, Any]]] = {}
    for row in _hourly_rows(payload):
        by_date.setdefault(row["time"].date(), []).append(row)
    result: dict[str, dict[str, float | None]] = {}
    for day, rows in by_date.items():
        result[day.isoformat()] = {
            "pm25": _mean(row.get("pm2_5") for row in rows),
            "us_aqi": _max(row.get("us_aqi") for row in rows),
            "aerosol_optical_depth": _mean(row.get("aerosol_optical_depth") for row in rows),
            "uv_index": _max(row.get("uv_index") for row in rows),
        }
    return result


def _float(value: Any) -> float | None:
    return None if value is None else float(value)


def _mean(values: Any) -> float | None:
    clean = [float(value) for value in values if value is not None]
    return None if not clean else sum(clean) / len(clean)


def _max(values: Any) -> float | None:
    clean = [float(value) for value in values if value is not None]
    return None if not clean else max(clean)
