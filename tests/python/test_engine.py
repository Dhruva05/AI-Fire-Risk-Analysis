from datetime import datetime, timedelta

from firerisk.engine import build_prediction_from_payloads
from firerisk.openmeteo import GeocodingCandidate


def _payloads(days=100):
    start = datetime(2026, 4, 1)
    hours = days * 24
    times = [(start + timedelta(hours=index)).isoformat(timespec="minutes") for index in range(hours)]
    dates = [(start + timedelta(days=index)).date().isoformat() for index in range(days)]
    weather = {
        "timezone": "America/Edmonton", "generationtime_ms": 2.1,
        "hourly": {
            "time": times,
            "temperature_2m": [20.0] * hours,
            "relative_humidity_2m": [35.0] * hours,
            "precipitation": [0.0] * hours,
            "wind_speed_10m": [18.0] * hours,
            "wind_gusts_10m": [28.0] * hours,
            "soil_moisture_0_to_1cm": [0.16] * hours,
            "vapor_pressure_deficit": [2.0] * hours,
            "snow_depth": [0.0] * hours,
        },
        "daily": {"time": dates, "uv_index_max": [6.0] * days},
    }
    air = {"generationtime_ms": 1.0, "hourly": {"time": times, "pm2_5": [9.0] * hours, "us_aqi": [38.0] * hours, "aerosol_optical_depth": [0.12] * hours, "uv_index": [4.0] * hours}}
    return weather, air


def test_contract_withholds_probability_and_separates_health():
    weather, air = _payloads()
    candidate = GeocodingCandidate("Fort McMurray", 56.7268, -111.3803, "America/Edmonton", "CA", "Alberta", "Canada")
    result = build_prediction_from_payloads(candidate, weather, air, 7)
    assert len(result.days) == 7
    assert result.cell_id.startswith("85")
    assert all(day.probability is None for day in result.days)
    assert all(day.probability_status == "unavailable-validation-gate" for day in result.days)
    assert result.days[0].health_conditions.pm25 == 9.0
    assert "without attributing" in result.days[0].health_conditions.interpretation
    assert "independent concurrent hazard" in result.days[0].health_conditions.interpretation
