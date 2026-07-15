export interface FWIState {
  ffmc: number;
  dmc: number;
  dc: number;
}

export interface FWIResult extends FWIState {
  isi: number;
  bui: number;
  fwi: number;
}

export interface FWIWeatherDay {
  date: string;
  month: number;
  temperature: number;
  relativeHumidity: number;
  minimumHumidity: number | null;
  rain: number;
  windSpeed: number;
  windGusts: number | null;
  soilMoisture: number | null;
  vpd: number | null;
  snowDepth: number | null;
  uvIndex: number | null;
}

const DAY_LENGTH_NORTH = [6.5, 7.5, 9, 12.8, 13.9, 13.9, 12.4, 10.9, 9.4, 8, 7, 6];
const DAY_LENGTH_SOUTH = [12.4, 13.9, 13.9, 12.4, 10.9, 9.4, 8, 7, 6, 6.5, 7.5, 9];
const DAY_LENGTH_EQUATOR = Array(12).fill(9) as number[];
const DC_NORTH = [-1.6, -1.6, -1.6, 0.9, 3.8, 5.8, 6.4, 5, 2.4, 0.4, -1.6, -1.6];
const DC_SOUTH = [6.4, 5, 2.4, 0.4, -1.6, -1.6, -1.6, -1.6, -1.6, 0.9, 3.8, 5.8];
const DC_EQUATOR = Array(12).fill(1.4) as number[];

function latitudeBand(latitude: number, north: number[], south: number[], equator: number[]) {
  if (latitude > 15) return north;
  if (latitude < -15) return south;
  return equator;
}

export function fineFuelMoistureCode(previous: number, temperature: number, relativeHumidity: number, windSpeed: number, rain: number) {
  const rh = Math.min(100, Math.max(0, relativeHumidity));
  const wind = Math.max(0, windSpeed);
  let moisture = (147.2 * (101 - previous)) / (59.5 + previous);
  if (rain > 0.5) {
    const effectiveRain = rain - 0.5;
    let rainMoisture = moisture + 42.5 * effectiveRain * Math.exp(-100 / (251 - moisture)) * (1 - Math.exp(-6.93 / effectiveRain));
    if (moisture > 150) rainMoisture += 0.0015 * (moisture - 150) ** 2 * Math.sqrt(effectiveRain);
    moisture = Math.min(rainMoisture, 250);
  }
  const equilibriumDrying = 0.942 * rh ** 0.679 + 11 * Math.exp((rh - 100) / 10) + 0.18 * (21.1 - temperature) * (1 - Math.exp(-0.115 * rh));
  let finalMoisture: number;
  if (moisture < equilibriumDrying) {
    const equilibriumWetting = 0.618 * rh ** 0.753 + 10 * Math.exp((rh - 100) / 10) + 0.18 * (21.1 - temperature) * (1 - Math.exp(-0.115 * rh));
    const logRate = 0.424 * (1 - ((100 - rh) / 100) ** 1.7) + 0.0694 * Math.sqrt(wind) * (1 - ((100 - rh) / 100) ** 8);
    const rate = logRate * 0.581 * Math.exp(0.0365 * temperature);
    finalMoisture = equilibriumWetting - (equilibriumWetting - moisture) * 10 ** -rate;
  } else {
    const logRate = 0.424 * (1 - (rh / 100) ** 1.7) + 0.0694 * Math.sqrt(wind) * (1 - (rh / 100) ** 8);
    const rate = logRate * 0.581 * Math.exp(0.0365 * temperature);
    finalMoisture = equilibriumDrying + (moisture - equilibriumDrying) * 10 ** -rate;
  }
  return Math.min(101, Math.max(0, (59.5 * (250 - finalMoisture)) / (147.2 + finalMoisture)));
}

export function duffMoistureCode(previous: number, temperature: number, relativeHumidity: number, rain: number, month: number, latitude: number) {
  const rh = Math.min(100, Math.max(0, relativeHumidity));
  let value = Math.max(0, previous);
  if (rain > 1.5) {
    const effectiveRain = 0.92 * rain - 1.27;
    const moisture = 20 + Math.exp(5.6348 - value / 43.43);
    const b = value <= 33 ? 100 / (0.5 + 0.3 * value) : value <= 65 ? 14 - 1.3 * Math.log(value) : 6.2 * Math.log(value) - 17.2;
    const after = moisture + (1000 * effectiveRain) / (48.77 + b * effectiveRain);
    value = Math.max(0, 244.72 - 43.43 * Math.log(Math.max(after - 20, 1e-12)));
  }
  const dayLength = latitudeBand(latitude, DAY_LENGTH_NORTH, DAY_LENGTH_SOUTH, DAY_LENGTH_EQUATOR)[month - 1];
  if (temperature > -1.1) {
    const drying = 1.894 * (temperature + 1.1) * (100 - rh) * dayLength * 1e-6;
    value += 100 * Math.max(0, drying);
  }
  return Math.max(0, value);
}

export function droughtCode(previous: number, temperature: number, rain: number, month: number, latitude: number) {
  let value = Math.max(0, previous);
  if (rain > 2.8) {
    const effectiveRain = 0.83 * rain - 1.27;
    const moisture = 800 * Math.exp(-value / 400);
    const after = moisture + 3.937 * effectiveRain;
    value = Math.max(0, 400 * Math.log(800 / Math.max(after, 1e-12)));
  }
  const seasonal = latitudeBand(latitude, DC_NORTH, DC_SOUTH, DC_EQUATOR)[month - 1];
  const potential = Math.max(0, 0.36 * (Math.max(temperature, -2.8) + 2.8) + seasonal);
  return Math.max(0, value + 0.5 * potential);
}

export function initialSpreadIndex(ffmc: number, windSpeed: number) {
  const moisture = (147.2 * (101 - ffmc)) / (59.5 + ffmc);
  const windFactor = Math.exp(0.05039 * Math.max(0, windSpeed));
  const fineFuel = 91.9 * Math.exp(-0.1386 * moisture) * (1 + moisture ** 5.31 / 49_300_000);
  return Math.max(0, 0.208 * windFactor * fineFuel);
}

export function buildupIndex(dmc: number, dc: number) {
  if (dmc <= 0.4 * dc) {
    const denominator = dmc + 0.4 * dc;
    return denominator === 0 ? 0 : (0.8 * dmc * dc) / denominator;
  }
  const denominator = dmc + 0.4 * dc;
  return Math.max(0, dmc - (1 - (0.8 * dc) / denominator) * (0.92 + (0.0114 * dmc) ** 1.7));
}

export function fireWeatherIndex(isi: number, bui: number) {
  const droughtFactor = bui <= 80 ? 0.626 * bui ** 0.809 + 2 : 1000 / (25 + 108.64 * Math.exp(-0.023 * bui));
  const intermediate = 0.1 * isi * droughtFactor;
  return intermediate <= 1 ? Math.max(0, intermediate) : Math.exp(2.72 * (0.434 * Math.log(intermediate)) ** 0.647);
}

export function calculateFWIDay(state: FWIState, day: FWIWeatherDay, latitude: number): FWIResult {
  const ffmc = fineFuelMoistureCode(state.ffmc, day.temperature, day.relativeHumidity, day.windSpeed, Math.max(0, day.rain));
  const dmc = duffMoistureCode(state.dmc, day.temperature, day.relativeHumidity, Math.max(0, day.rain), day.month, latitude);
  const dc = droughtCode(state.dc, day.temperature, Math.max(0, day.rain), day.month, latitude);
  const isi = initialSpreadIndex(ffmc, day.windSpeed);
  const bui = buildupIndex(dmc, dc);
  return { ffmc, dmc, dc, isi, bui, fwi: fireWeatherIndex(isi, bui) };
}

export function runFWISequence(days: FWIWeatherDay[], latitude: number, initial: FWIState = { ffmc: 85, dmc: 6, dc: 15 }) {
  let state = initial;
  return days.map((day) => {
    const result = calculateFWIDay(state, day, latitude);
    state = { ffmc: result.ffmc, dmc: result.dmc, dc: result.dc };
    return result;
  });
}
