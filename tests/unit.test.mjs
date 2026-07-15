import assert from "node:assert/strict";
import test from "node:test";
import { categoryForScore } from "../lib/categories.ts";
import { calculateFWIDay } from "../lib/fwi.ts";
import { provisionalPercentile } from "../lib/prediction.ts";

test("exact category boundaries", () => {
  assert.equal(categoryForScore(0).label, "Low");
  assert.equal(categoryForScore(19.999).label, "Low");
  assert.equal(categoryForScore(20).label, "Moderate");
  assert.equal(categoryForScore(40).label, "Elevated");
  assert.equal(categoryForScore(60).label, "High");
  assert.equal(categoryForScore(80).label, "Extreme");
  assert.equal(categoryForScore(100).label, "Extreme");
  assert.throws(() => categoryForScore(-0.01), RangeError);
  assert.throws(() => categoryForScore(100.01), RangeError);
});

test("FWI daily calculation stays finite and physical", () => {
  const result = calculateFWIDay(
    { ffmc: 85, dmc: 6, dc: 15 },
    { date: "2026-07-15", month: 7, temperature: 27, relativeHumidity: 28, minimumHumidity: 22, rain: 0, windSpeed: 22, windGusts: 35, soilMoisture: 0.14, vpd: 2.8, snowDepth: 0, uvIndex: 7 },
    56.73,
  );
  for (const value of Object.values(result)) assert.ok(Number.isFinite(value) && value >= 0);
  assert.ok(result.ffmc <= 101);
  const expected = { ffmc: 92.0844, dmc: 10.7516, dc: 23.564, isi: 17.4795, bui: 10.6893, fwi: 16.2263 };
  for (const [key, value] of Object.entries(expected)) assert.ok(Math.abs(result[key] - value) < 0.0001, `${key} parity`);
});

test("danger reference responds monotonically to drying inputs", () => {
  const wet = provisionalPercentile({ vpd: 0.4, minimumHumidity: 75, relativeHumidity: 78, windSpeed: 5, rain: 15, snowDepth: 0 }, 2);
  const dry = provisionalPercentile({ vpd: 3.4, minimumHumidity: 18, relativeHumidity: 25, windSpeed: 28, rain: 0, snowDepth: 0 }, 35);
  assert.ok(dry > wet);
  assert.ok(wet >= 0 && dry <= 100);
});
