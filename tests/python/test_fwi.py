import math

import pytest

from firerisk.fwi import FWIState, calculate_fwi_day, run_fwi_sequence


def test_reference_vector_northern_summer():
    result = calculate_fwi_day(FWIState(), 27.0, 28.0, 22.0, 0.0, 7, 56.73)
    assert result.to_dict() == {
        "ffmc": 92.0844,
        "dmc": 10.7516,
        "dc": 23.564,
        "isi": 17.4795,
        "bui": 10.6893,
        "fwi": 16.2263,
    }


def test_reference_vector_southern_spring_and_rain():
    result = calculate_fwi_day(FWIState(88.2, 12.1, 38.0), 18.0, 45.0, 15.0, 4.2, 10, -33.9)
    assert result.to_dict() == {
        "ffmc": 72.0646,
        "dmc": 8.8731,
        "dc": 37.4256,
        "isi": 1.4291,
        "bui": 11.1421,
        "fwi": 0.9148,
    }


def test_hemisphere_seasonal_factors_are_distinct():
    north = calculate_fwi_day(FWIState(), 20, 40, 10, 0, 7, 50)
    south = calculate_fwi_day(FWIState(), 20, 40, 10, 0, 7, -50)
    assert north.dmc > south.dmc
    assert north.dc > south.dc


def test_rain_reduces_short_term_danger_and_sequence_is_deterministic():
    dry = calculate_fwi_day(FWIState(), 28, 25, 24, 0, 8, 45)
    wet = calculate_fwi_day(FWIState(), 28, 25, 24, 20, 8, 45)
    assert wet.ffmc < dry.ffmc
    assert wet.fwi < dry.fwi
    rows = [{"temperature": 18.0, "relative_humidity": 42.0, "wind_speed": 12.0, "rain": 0.0, "month": 5.0}] * 92
    first = run_fwi_sequence(rows, 52.0)
    second = run_fwi_sequence(rows, 52.0)
    assert first[-1].to_dict() == second[-1].to_dict()
    assert all(math.isfinite(value) for value in first[-1].to_dict().values())


def test_invalid_month_is_rejected():
    with pytest.raises(ValueError):
        calculate_fwi_day(FWIState(), 20, 40, 10, 0, 13, 50)
