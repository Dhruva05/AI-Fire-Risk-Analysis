import type { GeocodingCandidate } from "./contracts";
import type { FWIWeatherDay } from "./fwi";

const WEATHER_FIELDS = [
  "temperature_2m",
  "relative_humidity_2m",
  "precipitation",
  "wind_speed_10m",
  "wind_gusts_10m",
  "soil_moisture_0_to_1cm",
  "vapor_pressure_deficit",
  "snow_depth",
].join(",");

export async function geocodeLocation(query: string): Promise<GeocodingCandidate[]> {
  const url = new URL("https://geocoding-api.open-meteo.com/v1/search");
  url.search = new URLSearchParams({ name: query, count: "8", language: "en", format: "json" }).toString();
  const response = await fetch(url, { headers: { "User-Agent": "GlobalWildlandFireRiskExplorer/0.1 research" } });
  if (!response.ok) throw new Error(`Geocoding upstream returned ${response.status}`);
  const payload = (await response.json()) as { results?: Array<Record<string, unknown>> };
  return (payload.results ?? []).map((item, index) => {
    const name = String(item.name);
    const admin1 = item.admin1 ? String(item.admin1) : null;
    const country = item.country ? String(item.country) : null;
    return {
      id: Number(item.id ?? index),
      name,
      displayName: [name, admin1, country].filter(Boolean).join(", "),
      latitude: Number(item.latitude),
      longitude: Number(item.longitude),
      timezone: String(item.timezone ?? "UTC"),
      countryCode: item.country_code ? String(item.country_code) : null,
      admin1,
      country,
    };
  });
}

export async function fetchWeather(latitude: number, longitude: number, days: number) {
  const url = new URL("https://api.open-meteo.com/v1/forecast");
  url.search = new URLSearchParams({
    latitude: String(latitude),
    longitude: String(longitude),
    timezone: "auto",
    past_days: "92",
    forecast_days: String(days + 1),
    temperature_unit: "celsius",
    wind_speed_unit: "kmh",
    precipitation_unit: "mm",
    hourly: WEATHER_FIELDS,
    daily: "uv_index_max",
  }).toString();
  const response = await fetch(url, { headers: { "User-Agent": "GlobalWildlandFireRiskExplorer/0.1 research" } });
  if (!response.ok) throw new Error(`Weather upstream returned ${response.status}`);
  return response.json() as Promise<Record<string, unknown>>;
}

export async function fetchAirQuality(latitude: number, longitude: number, days: number) {
  const url = new URL("https://air-quality-api.open-meteo.com/v1/air-quality");
  url.search = new URLSearchParams({
    latitude: String(latitude),
    longitude: String(longitude),
    timezone: "auto",
    forecast_days: String(days + 1),
    hourly: "pm2_5,us_aqi,aerosol_optical_depth,uv_index",
  }).toString();
  const response = await fetch(url, { headers: { "User-Agent": "GlobalWildlandFireRiskExplorer/0.1 research" } });
  if (!response.ok) throw new Error(`Air-quality upstream returned ${response.status}`);
  return response.json() as Promise<Record<string, unknown>>;
}

type HourlyRow = Record<string, number | string | null> & { time: string };

function hourlyRows(payload: Record<string, unknown>): HourlyRow[] {
  const hourly = payload.hourly as Record<string, Array<number | string | null>> | undefined;
  if (!hourly?.time) return [];
  return hourly.time.map((time, index) => {
    const row: HourlyRow = { time: String(time) };
    for (const [key, values] of Object.entries(hourly)) {
      if (key !== "time") row[key] = values[index] ?? null;
    }
    return row;
  });
}

export function dailyNoonWeather(payload: Record<string, unknown>): FWIWeatherDay[] {
  const rows = hourlyRows(payload);
  const groups = new Map<string, HourlyRow[]>();
  rows.forEach((row) => {
    const day = row.time.slice(0, 10);
    groups.set(day, [...(groups.get(day) ?? []), row]);
  });
  const daily = payload.daily as { time?: string[]; uv_index_max?: Array<number | null> } | undefined;
  const uv = new Map((daily?.time ?? []).map((day, index) => [day, daily?.uv_index_max?.[index] ?? null]));
  return [...groups.entries()].sort(([a], [b]) => a.localeCompare(b)).map(([day, dayRows]) => {
    const noon = [...dayRows].sort((a, b) => Math.abs(Number(a.time.slice(11, 13)) - 12) - Math.abs(Number(b.time.slice(11, 13)) - 12))[0];
    const noonTime = Date.parse(noon.time);
    const prior = rows.filter((row) => {
      const difference = noonTime - Date.parse(row.time);
      return difference > 0 && difference <= 24 * 60 * 60 * 1000;
    });
    const humidities = dayRows.map((row) => numeric(row.relative_humidity_2m)).filter((value): value is number => value !== null);
    return {
      date: day,
      month: Number(day.slice(5, 7)),
      temperature: required(noon.temperature_2m, "temperature_2m"),
      relativeHumidity: required(noon.relative_humidity_2m, "relative_humidity_2m"),
      minimumHumidity: humidities.length ? Math.min(...humidities) : null,
      rain: prior.reduce((sum, row) => sum + (numeric(row.precipitation) ?? 0), 0),
      windSpeed: required(noon.wind_speed_10m, "wind_speed_10m"),
      windGusts: numeric(noon.wind_gusts_10m),
      soilMoisture: numeric(noon.soil_moisture_0_to_1cm),
      vpd: numeric(noon.vapor_pressure_deficit),
      snowDepth: numeric(noon.snow_depth),
      uvIndex: uv.get(day) ?? null,
    };
  });
}

export function dailyAirQuality(payload: Record<string, unknown>) {
  const groups = new Map<string, HourlyRow[]>();
  hourlyRows(payload).forEach((row) => {
    const day = row.time.slice(0, 10);
    groups.set(day, [...(groups.get(day) ?? []), row]);
  });
  return new Map([...groups.entries()].map(([day, rows]) => [day, {
    pm25: mean(rows.map((row) => row.pm2_5)),
    usAqi: maximum(rows.map((row) => row.us_aqi)),
    aerosolOpticalDepth: mean(rows.map((row) => row.aerosol_optical_depth)),
    uvIndex: maximum(rows.map((row) => row.uv_index)),
  }]));
}

function numeric(value: unknown): number | null {
  if (value === null || value === undefined || value === "") return null;
  const parsed = Number(value);
  return Number.isFinite(parsed) ? parsed : null;
}

function required(value: unknown, key: string) {
  const parsed = numeric(value);
  if (parsed === null) throw new Error(`Missing required Open-Meteo field ${key}`);
  return parsed;
}

function mean(values: unknown[]) {
  const clean = values.map(numeric).filter((value): value is number => value !== null);
  return clean.length ? clean.reduce((sum, value) => sum + value, 0) / clean.length : null;
}

function maximum(values: unknown[]) {
  const clean = values.map(numeric).filter((value): value is number => value !== null);
  return clean.length ? Math.max(...clean) : null;
}
