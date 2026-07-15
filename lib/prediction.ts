import { latLngToCell } from "h3-js";
import { categoryForScore } from "./categories";
import type { GeocodingCandidate, PredictionResult } from "./contracts";
import { runFWISequence, type FWIResult } from "./fwi";
import { dailyAirQuality, dailyNoonWeather, fetchAirQuality, fetchWeather } from "./openmeteo";

export const MODEL_VERSION = "global-v1-research-fixture.1";

export async function predictForLocation(candidate: GeocodingCandidate, days = 7): Promise<PredictionResult> {
  const [weatherPayload, airPayload] = await Promise.all([
    fetchWeather(candidate.latitude, candidate.longitude, days),
    fetchAirQuality(candidate.latitude, candidate.longitude, days),
  ]);
  const weather = dailyNoonWeather(weatherPayload);
  if (weather.length < days) throw new Error("Weather response did not contain enough daily rows");
  const fwi = runFWISequence(weather, candidate.latitude);
  const health = dailyAirQuality(airPayload);
  const forecastWeather = weather.slice(-days);
  const forecastFWI = fwi.slice(-days);
  const generatedAt = new Date().toISOString();
  return {
    modelVersion: MODEL_VERSION,
    modelMode: "research-fixture-live-context",
    generatedAt,
    dataTimestamp: generatedAt,
    location: {
      name: candidate.displayName,
      latitude: candidate.latitude,
      longitude: candidate.longitude,
      timezone: String(weatherPayload.timezone ?? candidate.timezone),
      countryCode: candidate.countryCode,
      admin1: candidate.admin1,
    },
    cellId: latLngToCell(candidate.latitude, candidate.longitude, 5),
    targetDefinition: "At least one nominal- or high-confidence science-quality S-NPP VIIRS detection in the searched H3 resolution 5 cell during the following local calendar day.",
    scoreDefinition: "0-100 local-seasonal percentile. This research fixture uses a bundled global natural-cover/month engineering reference; it is not a probability.",
    days: forecastWeather.map((row, index) => {
      const result = forecastFWI[index];
      const score = provisionalPercentile(row, result.fwi);
      const air = health.get(row.date);
      return {
        date: row.date,
        leadDay: index + 1,
        probability: null,
        probabilityStatus: "unavailable-validation-gate",
        dangerScore: Math.round(score * 10) / 10,
        dangerCategory: categoryForScore(score),
        calibrationCoverage: "fixture-only-not-release-eligible",
        referenceLevel: "global-natural-cover-month-fixture",
        weather: {
          temperatureC: row.temperature,
          relativeHumidityPercent: row.relativeHumidity,
          minimumHumidityPercent: row.minimumHumidity,
          precipitation24hMm: row.rain,
          windSpeedKmh: row.windSpeed,
          windGustKmh: row.windGusts,
          vpdKpa: row.vpd,
          soilMoisture: row.soilMoisture,
          snowDepthM: row.snowDepth,
        },
        fwi: roundFWI(result),
        contextualDrivers: drivers(row, result.fwi),
        healthConditions: {
          pm25: air?.pm25 ?? null,
          usAqi: air?.usAqi ?? null,
          aerosolOpticalDepth: air?.aerosolOpticalDepth ?? null,
          uvIndex: air?.uvIndex ?? row.uvIndex,
          interpretation: "PM2.5/AQI describe inhalation conditions without attributing them to fire. UV is an independent concurrent hazard; smoke is not presented as causing high UV.",
          sourceTimestamp: generatedAt,
        },
        warnings: [
          "Calibrated probability is withheld until archive-backed temporal and spatial validation passes.",
          "Danger score uses an engineering fixture reference and is not operational fire guidance.",
        ],
      };
    }),
    liveDetections: [],
    sourceTimestamps: { openMeteoWeather: generatedAt, openMeteoAirQuality: generatedAt, nasaFirms: null },
    warnings: [
      "Educational research beta—not emergency, evacuation, or agency fire-danger guidance.",
      "NASA live hotspots require FIRMS_MAP_KEY; absent observations are not evidence of no fire.",
      "Searched coordinates are not persisted server-side by this implementation.",
    ],
    privacy: "Precise searches are processed transiently and saved only in this browser when requested.",
  };
}

export function provisionalPercentile(row: { vpd: number | null; minimumHumidity: number | null; relativeHumidity: number; windSpeed: number; rain: number; snowDepth: number | null }, fwi: number) {
  const minimumRh = row.minimumHumidity ?? row.relativeHumidity;
  const linear = -2.1 + 0.075 * Math.min(fwi, 60) + 0.55 * Math.min(row.vpd ?? 0, 5) + 0.018 * (50 - minimumRh) + 0.018 * row.windSpeed - 0.05 * Math.min(row.rain, 30) - 8 * Math.min(row.snowDepth ?? 0, 0.3);
  return Math.min(100, Math.max(0, 100 / (1 + Math.exp(-linear))));
}

function roundFWI(result: FWIResult) {
  return Object.fromEntries(Object.entries(result).map(([key, value]) => [key, Math.round(value * 10_000) / 10_000])) as PredictionResult["days"][number]["fwi"];
}

function drivers(row: { vpd: number | null; minimumHumidity: number | null; windSpeed: number; rain: number }, fwi: number) {
  const candidates: Array<[number, string]> = [[fwi / 20, `FWI ${fwi.toFixed(1)}`]];
  if (row.minimumHumidity !== null) candidates.push([(50 - row.minimumHumidity) / 20, `Minimum RH ${row.minimumHumidity.toFixed(0)}%`]);
  if (row.vpd !== null) candidates.push([row.vpd / 1.5, `VPD ${row.vpd.toFixed(2)} kPa`]);
  candidates.push([row.windSpeed / 25, `Noon wind ${row.windSpeed.toFixed(1)} km/h`]);
  if (row.rain > 0) candidates.push([-row.rain / 10, `Prior 24 h rain ${row.rain.toFixed(1)} mm`]);
  return candidates.sort((a, b) => Math.abs(b[0]) - Math.abs(a[0])).slice(0, 3).map(([, label]) => label);
}
