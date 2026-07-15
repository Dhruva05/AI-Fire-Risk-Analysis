"""Canadian Forest Fire Weather Index System (FWI1987) daily calculations.

Equations follow the Canadian Forest Service reference implementation. Inputs
are local-standard-noon temperature/RH/wind and prior-24-hour precipitation.
Wind is km/h, precipitation is mm, temperature is Celsius, RH is percent.
"""

from __future__ import annotations

from dataclasses import dataclass
from math import exp, log, sqrt


DAY_LENGTH_NORTH = (6.5, 7.5, 9.0, 12.8, 13.9, 13.9, 12.4, 10.9, 9.4, 8.0, 7.0, 6.0)
DAY_LENGTH_SOUTH = (12.4, 13.9, 13.9, 12.4, 10.9, 9.4, 8.0, 7.0, 6.0, 6.5, 7.5, 9.0)
DAY_LENGTH_EQUATOR = (9.0,) * 12
DC_SEASONAL_NORTH = (-1.6, -1.6, -1.6, 0.9, 3.8, 5.8, 6.4, 5.0, 2.4, 0.4, -1.6, -1.6)
DC_SEASONAL_SOUTH = (6.4, 5.0, 2.4, 0.4, -1.6, -1.6, -1.6, -1.6, -1.6, 0.9, 3.8, 5.8)
DC_SEASONAL_EQUATOR = (1.4,) * 12


@dataclass(frozen=True)
class FWIState:
    ffmc: float = 85.0
    dmc: float = 6.0
    dc: float = 15.0


@dataclass(frozen=True)
class FWIResult:
    ffmc: float
    dmc: float
    dc: float
    isi: float
    bui: float
    fwi: float

    @property
    def state(self) -> FWIState:
        return FWIState(self.ffmc, self.dmc, self.dc)

    def to_dict(self) -> dict[str, float]:
        return {
            "ffmc": round(self.ffmc, 4),
            "dmc": round(self.dmc, 4),
            "dc": round(self.dc, 4),
            "isi": round(self.isi, 4),
            "bui": round(self.bui, 4),
            "fwi": round(self.fwi, 4),
        }


def _latitude_band(latitude: float, north: tuple[float, ...], south: tuple[float, ...], equator: tuple[float, ...]) -> tuple[float, ...]:
    if latitude > 15.0:
        return north
    if latitude < -15.0:
        return south
    return equator


def fine_fuel_moisture_code(previous: float, temperature: float, relative_humidity: float, wind_speed: float, rain: float) -> float:
    rh = min(100.0, max(0.0, relative_humidity))
    wind = max(0.0, wind_speed)
    mo = 147.2 * (101.0 - previous) / (59.5 + previous)
    if rain > 0.5:
        rf = rain - 0.5
        mr = mo + 42.5 * rf * exp(-100.0 / (251.0 - mo)) * (1.0 - exp(-6.93 / rf))
        if mo > 150.0:
            mr += 0.0015 * (mo - 150.0) ** 2 * sqrt(rf)
        mo = min(mr, 250.0)

    ed = 0.942 * rh**0.679 + 11.0 * exp((rh - 100.0) / 10.0) + 0.18 * (21.1 - temperature) * (1.0 - exp(-0.115 * rh))
    if mo < ed:
        ew = 0.618 * rh**0.753 + 10.0 * exp((rh - 100.0) / 10.0) + 0.18 * (21.1 - temperature) * (1.0 - exp(-0.115 * rh))
        kl = 0.424 * (1.0 - ((100.0 - rh) / 100.0) ** 1.7) + 0.0694 * sqrt(wind) * (1.0 - ((100.0 - rh) / 100.0) ** 8)
        kw = kl * 0.581 * exp(0.0365 * temperature)
        moisture = ew - (ew - mo) * 10.0 ** (-kw)
    else:
        kl = 0.424 * (1.0 - (rh / 100.0) ** 1.7) + 0.0694 * sqrt(wind) * (1.0 - (rh / 100.0) ** 8)
        kw = kl * 0.581 * exp(0.0365 * temperature)
        moisture = ed + (mo - ed) * 10.0 ** (-kw)
    return min(101.0, max(0.0, 59.5 * (250.0 - moisture) / (147.2 + moisture)))


def duff_moisture_code(previous: float, temperature: float, relative_humidity: float, rain: float, month: int, latitude: float) -> float:
    rh = min(100.0, max(0.0, relative_humidity))
    value = max(0.0, previous)
    if rain > 1.5:
        re = 0.92 * rain - 1.27
        moisture = 20.0 + exp(5.6348 - value / 43.43)
        if value <= 33.0:
            b = 100.0 / (0.5 + 0.3 * value)
        elif value <= 65.0:
            b = 14.0 - 1.3 * log(value)
        else:
            b = 6.2 * log(value) - 17.2
        moisture_after = moisture + 1000.0 * re / (48.77 + b * re)
        value = max(0.0, 244.72 - 43.43 * log(max(moisture_after - 20.0, 1e-12)))
    day_length = _latitude_band(latitude, DAY_LENGTH_NORTH, DAY_LENGTH_SOUTH, DAY_LENGTH_EQUATOR)[month - 1]
    if temperature > -1.1:
        drying = 1.894 * (temperature + 1.1) * (100.0 - rh) * day_length * 1e-6
        value += 100.0 * max(0.0, drying)
    return max(0.0, value)


def drought_code(previous: float, temperature: float, rain: float, month: int, latitude: float) -> float:
    value = max(0.0, previous)
    if rain > 2.8:
        effective_rain = 0.83 * rain - 1.27
        moisture = 800.0 * exp(-value / 400.0)
        moisture_after = moisture + 3.937 * effective_rain
        value = max(0.0, 400.0 * log(800.0 / max(moisture_after, 1e-12)))
    seasonal = _latitude_band(latitude, DC_SEASONAL_NORTH, DC_SEASONAL_SOUTH, DC_SEASONAL_EQUATOR)[month - 1]
    potential = max(0.0, 0.36 * (max(temperature, -2.8) + 2.8) + seasonal)
    return max(0.0, value + 0.5 * potential)


def initial_spread_index(ffmc: float, wind_speed: float) -> float:
    moisture = 147.2 * (101.0 - ffmc) / (59.5 + ffmc)
    wind_factor = exp(0.05039 * max(0.0, wind_speed))
    fine_fuel = 91.9 * exp(-0.1386 * moisture) * (1.0 + moisture**5.31 / 49_300_000.0)
    return max(0.0, 0.208 * wind_factor * fine_fuel)


def buildup_index(dmc: float, dc: float) -> float:
    if dmc <= 0.4 * dc:
        denominator = dmc + 0.4 * dc
        return 0.0 if denominator == 0.0 else 0.8 * dmc * dc / denominator
    denominator = dmc + 0.4 * dc
    value = dmc - (1.0 - 0.8 * dc / denominator) * (0.92 + (0.0114 * dmc) ** 1.7)
    return max(0.0, value)


def fire_weather_index(isi: float, bui: float) -> float:
    if bui <= 80.0:
        drought_factor = 0.626 * bui**0.809 + 2.0
    else:
        drought_factor = 1000.0 / (25.0 + 108.64 * exp(-0.023 * bui))
    intermediate = 0.1 * isi * drought_factor
    if intermediate <= 1.0:
        return max(0.0, intermediate)
    return exp(2.72 * (0.434 * log(intermediate)) ** 0.647)


def calculate_fwi_day(state: FWIState, temperature: float, relative_humidity: float, wind_speed: float, rain: float, month: int, latitude: float) -> FWIResult:
    if month < 1 or month > 12:
        raise ValueError("month must be 1 through 12")
    ffmc = fine_fuel_moisture_code(state.ffmc, temperature, relative_humidity, wind_speed, max(0.0, rain))
    dmc = duff_moisture_code(state.dmc, temperature, relative_humidity, max(0.0, rain), month, latitude)
    dc = drought_code(state.dc, temperature, max(0.0, rain), month, latitude)
    isi = initial_spread_index(ffmc, wind_speed)
    bui = buildup_index(dmc, dc)
    fwi = fire_weather_index(isi, bui)
    return FWIResult(ffmc, dmc, dc, isi, bui, fwi)


def run_fwi_sequence(rows: list[dict[str, float]], latitude: float, initial: FWIState | None = None) -> list[FWIResult]:
    state = initial or FWIState()
    results: list[FWIResult] = []
    for row in rows:
        result = calculate_fwi_day(
            state,
            row["temperature"],
            row["relative_humidity"],
            row["wind_speed"],
            row["rain"],
            int(row["month"]),
            latitude,
        )
        results.append(result)
        state = result.state
    return results
