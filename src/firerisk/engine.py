"""Live prediction orchestration with explicit probability release gates."""

from __future__ import annotations

from datetime import date, datetime, timezone
from math import exp
from typing import Any

import h3

from .categories import category_for_score
from .contracts import HealthConditions, Location, PredictionDay, PredictionResult
from .fwi import FWIState, run_fwi_sequence
from .openmeteo import GeocodingCandidate, air_quality, daily_air_quality, daily_noon_weather, weather


MODEL_VERSION = "global-v1-research-fixture.1"
TARGET_DEFINITION = (
    "At least one nominal- or high-confidence science-quality S-NPP VIIRS detection "
    "in the searched H3 resolution 5 cell during the following local calendar day."
)
SCORE_DEFINITION = (
    "0-100 local-seasonal percentile. In this research fixture the fallback is a "
    "bundled global natural-cover/month engineering reference; it is not a probability."
)


def build_prediction(candidate: GeocodingCandidate, days: int = 7) -> PredictionResult:
    weather_payload = weather(candidate.latitude, candidate.longitude, days=days, past_days=92)
    air_payload = air_quality(candidate.latitude, candidate.longitude, days=days)
    return build_prediction_from_payloads(candidate, weather_payload, air_payload, days)


def build_prediction_from_payloads(
    candidate: GeocodingCandidate,
    weather_payload: dict[str, Any],
    air_payload: dict[str, Any],
    days: int = 7,
) -> PredictionResult:
    daily_weather = daily_noon_weather(weather_payload)
    if len(daily_weather) < days:
        raise ValueError("weather response did not contain enough daily rows")
    usable_rows = [row for row in daily_weather if _complete_fwi_weather(row)]
    if len(usable_rows) < days:
        raise ValueError("weather response has missing noon values required by FWI")
    fwi_results = run_fwi_sequence(usable_rows, candidate.latitude, FWIState())
    aq = daily_air_quality(air_payload)
    forecast_rows = usable_rows[-days:]
    forecast_fwi = fwi_results[-days:]
    output_days: list[PredictionDay] = []
    today = date.today()
    for lead, (row, fwi_result) in enumerate(zip(forecast_rows, forecast_fwi, strict=True), start=1):
        score = provisional_percentile(row, fwi_result.fwi)
        category = category_for_score(score)
        health_values = aq.get(row["date"], {})
        health = HealthConditions(
            pm25=health_values.get("pm25"),
            us_aqi=health_values.get("us_aqi"),
            aerosol_optical_depth=health_values.get("aerosol_optical_depth"),
            uv_index=health_values.get("uv_index") if health_values.get("uv_index") is not None else row.get("uv_index"),
            interpretation=(
                "PM2.5/AQI describe inhalation conditions without attributing them to fire. "
                "UV is an independent concurrent hazard; smoke is not presented as causing high UV."
            ),
            source_timestamp=_source_timestamp(air_payload),
        )
        output_days.append(
            PredictionDay(
                date=row["date"],
                lead_day=lead,
                probability=None,
                probability_status="unavailable-validation-gate",
                danger_score=round(score, 1),
                danger_category={
                    "key": category.key,
                    "label": category.label,
                    "color": category.color,
                    "icon": category.icon,
                    "range": f"{category.lower:g}-{category.upper:g}",
                },
                calibration_coverage="fixture-only-not-release-eligible",
                reference_level="global-natural-cover-month-fixture",
                weather={
                    "temperatureC": row.get("temperature"),
                    "relativeHumidityPercent": row.get("relative_humidity"),
                    "minimumHumidityPercent": row.get("minimum_humidity"),
                    "precipitation24hMm": row.get("rain"),
                    "windSpeedKmh": row.get("wind_speed"),
                    "windGustKmh": row.get("wind_gusts"),
                    "vpdKpa": row.get("vpd"),
                    "soilMoisture": row.get("soil_moisture"),
                    "snowDepthM": row.get("snow_depth"),
                },
                fwi=fwi_result.to_dict(),
                contextual_drivers=_drivers(row, fwi_result.fwi),
                health_conditions=health,
                warnings=[
                    "Calibrated probability is withheld until archive-backed temporal and spatial validation passes.",
                    "Danger score uses an engineering fixture reference and is not operational fire guidance.",
                ],
            )
        )

    now = datetime.now(timezone.utc).isoformat()
    return PredictionResult(
        model_version=MODEL_VERSION,
        model_mode="research-fixture-live-context",
        generated_at=now,
        data_timestamp=_source_timestamp(weather_payload) or now,
        location=Location(
            name=candidate.display_name,
            latitude=candidate.latitude,
            longitude=candidate.longitude,
            timezone=weather_payload.get("timezone") or candidate.timezone,
            country_code=candidate.country_code,
            admin1=candidate.admin1,
        ),
        cell_id=h3.latlng_to_cell(candidate.latitude, candidate.longitude, 5),
        target_definition=TARGET_DEFINITION,
        score_definition=SCORE_DEFINITION,
        days=output_days,
        live_detections=[],
        source_timestamps={
            "openMeteoWeather": _source_timestamp(weather_payload),
            "openMeteoAirQuality": _source_timestamp(air_payload),
            "nasaFirms": None,
        },
        warnings=[
            "Educational research beta—not emergency, evacuation, or agency fire-danger guidance.",
            "NASA live hotspots require FIRMS_MAP_KEY; absent observations are not evidence of no fire.",
            "Searched coordinates are not persisted server-side by this implementation.",
        ],
    )


def provisional_percentile(weather_row: dict[str, Any], fwi_value: float) -> float:
    """Engineering fixture score used only until archive percentiles are trained.

    A bounded monotonic transform combines FWI, VPD, minimum RH, wind, recent
    rain and snow. It deliberately does not emit a literal occurrence chance.
    """
    vpd = float(weather_row.get("vpd") or 0.0)
    minimum_rh = float(weather_row.get("minimum_humidity") or weather_row.get("relative_humidity") or 100.0)
    wind = float(weather_row.get("wind_speed") or 0.0)
    rain = float(weather_row.get("rain") or 0.0)
    snow = float(weather_row.get("snow_depth") or 0.0)
    linear = -2.1 + 0.075 * min(fwi_value, 60.0) + 0.55 * min(vpd, 5.0) + 0.018 * (50.0 - minimum_rh) + 0.018 * wind - 0.05 * min(rain, 30.0) - 8.0 * min(snow, 0.3)
    return min(100.0, max(0.0, 100.0 / (1.0 + exp(-linear))))


def _drivers(row: dict[str, Any], fwi: float) -> list[str]:
    candidates: list[tuple[float, str]] = []
    candidates.append((fwi / 20.0, f"FWI {fwi:.1f}"))
    if row.get("minimum_humidity") is not None:
        candidates.append(((50.0 - float(row["minimum_humidity"])) / 20.0, f"Minimum RH {row['minimum_humidity']:.0f}%"))
    if row.get("vpd") is not None:
        candidates.append((float(row["vpd"]) / 1.5, f"VPD {row['vpd']:.2f} kPa"))
    if row.get("wind_speed") is not None:
        candidates.append((float(row["wind_speed"]) / 25.0, f"Noon wind {row['wind_speed']:.1f} km/h"))
    if row.get("rain") is not None and float(row["rain"]) > 0.0:
        candidates.append((-float(row["rain"]) / 10.0, f"Prior 24 h rain {row['rain']:.1f} mm"))
    return [label for _, label in sorted(candidates, key=lambda item: abs(item[0]), reverse=True)[:3]]


def _complete_fwi_weather(row: dict[str, Any]) -> bool:
    return all(row.get(key) is not None for key in ("temperature", "relative_humidity", "wind_speed", "rain", "month"))


def _source_timestamp(payload: dict[str, Any]) -> str | None:
    generation = payload.get("generationtime_ms")
    if generation is None:
        return None
    return datetime.now(timezone.utc).isoformat()
