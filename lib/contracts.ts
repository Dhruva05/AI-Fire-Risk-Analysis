export type DangerKey = "low" | "moderate" | "elevated" | "high" | "extreme";

export interface DangerCategory {
  key: DangerKey;
  label: string;
  color: string;
  icon: string;
  range: string;
}

export interface HealthConditions {
  pm25: number | null;
  usAqi: number | null;
  aerosolOpticalDepth: number | null;
  uvIndex: number | null;
  interpretation: string;
  sourceTimestamp: string | null;
}

export interface PredictionDay {
  date: string;
  leadDay: number;
  probability: number | null;
  probabilityStatus: string;
  dangerScore: number;
  dangerCategory: DangerCategory;
  calibrationCoverage: string;
  referenceLevel: string;
  weather: {
    temperatureC: number | null;
    relativeHumidityPercent: number | null;
    minimumHumidityPercent: number | null;
    precipitation24hMm: number | null;
    windSpeedKmh: number | null;
    windGustKmh: number | null;
    vpdKpa: number | null;
    soilMoisture: number | null;
    snowDepthM: number | null;
  };
  fwi: Record<"ffmc" | "dmc" | "dc" | "isi" | "bui" | "fwi", number>;
  contextualDrivers: string[];
  healthConditions: HealthConditions;
  warnings: string[];
}

export interface FireDetection {
  latitude: number;
  longitude: number;
  acquiredAt: string;
  satellite: string;
  confidence: string;
  source: "NASA FIRMS observation";
}

export interface PredictionResult {
  modelVersion: string;
  modelMode: string;
  generatedAt: string;
  dataTimestamp: string;
  location: {
    name: string;
    latitude: number;
    longitude: number;
    timezone: string;
    countryCode: string | null;
    admin1: string | null;
  };
  cellId: string;
  targetDefinition: string;
  scoreDefinition: string;
  days: PredictionDay[];
  liveDetections: FireDetection[];
  sourceTimestamps: Record<string, string | null>;
  warnings: string[];
  privacy: string;
}

export interface GeocodingCandidate {
  id: number;
  name: string;
  displayName: string;
  latitude: number;
  longitude: number;
  timezone: string;
  countryCode: string | null;
  admin1: string | null;
  country: string | null;
}
