from datetime import datetime, timedelta

from firerisk.openmeteo import daily_air_quality, daily_noon_weather


def _weather_payload(start="2024-02-28T00:00", hours=72):
    beginning = datetime.fromisoformat(start)
    times = [(beginning + timedelta(hours=index)).isoformat(timespec="minutes") for index in range(hours)]
    return {
        "timezone": "America/Edmonton",
        "hourly": {
            "time": times,
            "temperature_2m": [10 + index / 24 for index in range(hours)],
            "relative_humidity_2m": [60 - (index % 24) / 2 for index in range(hours)],
            "precipitation": [1.0 if index in (20, 35) else 0.0 for index in range(hours)],
            "wind_speed_10m": [12.0] * hours,
            "wind_gusts_10m": [20.0] * hours,
            "soil_moisture_0_to_1cm": [0.2] * hours,
            "vapor_pressure_deficit": [1.1] * hours,
            "snow_depth": [0.0] * hours,
        },
        "daily": {"time": ["2024-02-28", "2024-02-29", "2024-03-01"], "uv_index_max": [2.0, 2.1, 2.2]},
    }


def test_local_noon_leap_day_and_prior_24h_rain():
    rows = daily_noon_weather(_weather_payload())
    assert [row["date"] for row in rows] == ["2024-02-28", "2024-02-29", "2024-03-01"]
    leap = rows[1]
    assert leap["month"] == 2
    assert leap["temperature"] == 11.5
    assert leap["rain"] == 2.0
    assert leap["minimum_humidity"] == 48.5


def test_missing_optional_weather_stays_none():
    payload = _weather_payload(hours=24)
    payload["hourly"]["snow_depth"] = [None] * 24
    assert daily_noon_weather(payload)[0]["snow_depth"] is None


def test_air_quality_daily_aggregation():
    payload = {
        "hourly": {
            "time": ["2026-07-15T00:00", "2026-07-15T12:00"],
            "pm2_5": [8, 12],
            "us_aqi": [30, 46],
            "aerosol_optical_depth": [0.1, 0.2],
            "uv_index": [0, 7],
        }
    }
    result = daily_air_quality(payload)["2026-07-15"]
    assert result == {"pm25": 10.0, "us_aqi": 46.0, "aerosol_optical_depth": 0.15000000000000002, "uv_index": 7.0}
