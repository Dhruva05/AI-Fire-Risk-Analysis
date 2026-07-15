"use client";

import { AlertTriangle, Bookmark, Check, ChevronRight, CloudSun, Database, Droplets, Gauge, HeartPulse, LoaderCircle, MapPin, Search, ShieldAlert, Wind } from "lucide-react";
import dynamic from "next/dynamic";
import { FormEvent, useCallback, useEffect, useMemo, useState } from "react";
import type { FireDetection, GeocodingCandidate, PredictionResult } from "../../lib/contracts";
import { RISK_CATEGORIES } from "../../lib/categories";
import { SiteHeader } from "./SiteHeader";

const FireMap = dynamic(() => import("./FireMap").then((module) => module.FireMap), {
  ssr: false,
  loading: () => <section className="map-panel map-loading" aria-label="Loading geographic risk context"><LoaderCircle className="spin" /><span>Loading map…</span></section>,
});

const DEFAULT_LOCATION: GeocodingCandidate = {
  id: 0,
  name: "Fort McMurray",
  displayName: "Fort McMurray, Alberta, Canada",
  latitude: 56.7268,
  longitude: -111.3803,
  timezone: "America/Edmonton",
  countryCode: "CA",
  admin1: "Alberta",
  country: "Canada",
};

interface FirmsResponse {
  configured: boolean;
  detections: FireDetection[];
  sourceTimestamp: string | null;
  warning: string;
}

export function Explorer() {
  const [query, setQuery] = useState("Fort McMurray, Alberta, Canada");
  const [candidates, setCandidates] = useState<GeocodingCandidate[]>([]);
  const [result, setResult] = useState<PredictionResult | null>(null);
  const [detections, setDetections] = useState<FireDetection[]>([]);
  const [firmsWarning, setFirmsWarning] = useState("NASA observations have not loaded.");
  const [firmsTimestamp, setFirmsTimestamp] = useState<string | null>(null);
  const [selectedDay, setSelectedDay] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [recent, setRecent] = useState<GeocodingCandidate[]>(() => {
    if (typeof window === "undefined") return [];
    try { return JSON.parse(localStorage.getItem("firerisk:recent") || "[]") as GeocodingCandidate[]; }
    catch { return []; }
  });
  const [saved, setSaved] = useState(false);

  const runPrediction = useCallback(async (candidate: GeocodingCandidate) => {
    setLoading(true);
    setError(null);
    setCandidates([]);
    setSaved(false);
    try {
      const parameters = new URLSearchParams({
        latitude: String(candidate.latitude),
        longitude: String(candidate.longitude),
        days: "7",
        name: candidate.displayName,
        timezone: candidate.timezone,
        ...(candidate.countryCode ? { countryCode: candidate.countryCode } : {}),
        ...(candidate.admin1 ? { admin1: candidate.admin1 } : {}),
        ...(candidate.country ? { country: candidate.country } : {}),
      });
      const predictionResponse = await fetch(`/api/predict?${parameters}`);
      if (!predictionResponse.ok) {
        const payload = await predictionResponse.json() as { error?: string; detail?: string };
        throw new Error(payload.detail || payload.error || "Prediction context is unavailable.");
      }
      const next = await predictionResponse.json() as PredictionResult;
      setResult(next);
      setSelectedDay(0);
      const nextRecent = [candidate, ...recent.filter((item) => item.displayName !== candidate.displayName)].slice(0, 5);
      setRecent(nextRecent);
      localStorage.setItem("firerisk:recent", JSON.stringify(nextRecent));
      const radius = 2.5;
      const bbox = [candidate.longitude - radius, candidate.latitude - radius, candidate.longitude + radius, candidate.latitude + radius].join(",");
      const firmsResponse = await fetch(`/api/firms?bbox=${encodeURIComponent(bbox)}&days=2`);
      const firms = await firmsResponse.json() as FirmsResponse;
      setDetections(firms.detections ?? []);
      setFirmsWarning(firms.warning);
      setFirmsTimestamp(firms.sourceTimestamp);
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "The live services did not respond.");
    } finally {
      setLoading(false);
    }
  }, [recent]);

  useEffect(() => {
    // Initial client hydration intentionally starts the default live request.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    void runPrediction(DEFAULT_LOCATION);
    // The default location is intentionally loaded once on mount.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  async function submitSearch(event: FormEvent) {
    event.preventDefault();
    if (query.trim().length < 2) return;
    setLoading(true);
    setError(null);
    try {
      const response = await fetch(`/api/geocode?q=${encodeURIComponent(query.trim())}`);
      const payload = await response.json() as { candidates?: GeocodingCandidate[]; error?: string };
      if (!response.ok) throw new Error(payload.error || "Location search failed.");
      const matches = payload.candidates ?? [];
      if (!matches.length) throw new Error("No matching locations were found.");
      if (matches.length === 1) await runPrediction(matches[0]);
      else setCandidates(matches.slice(0, 6));
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Location search failed.");
    } finally {
      setLoading(false);
    }
  }

  function saveSnapshot() {
    if (!result) return;
    const key = "firerisk:snapshots";
    let snapshots: PredictionResult[] = [];
    try { snapshots = JSON.parse(localStorage.getItem(key) || "[]") as PredictionResult[]; } catch { snapshots = []; }
    localStorage.setItem(key, JSON.stringify([result, ...snapshots.filter((item) => item.cellId !== result.cellId)].slice(0, 12)));
    setSaved(true);
  }

  const day = result?.days[selectedDay] ?? null;
  const topScore = useMemo(() => result ? Math.max(...result.days.map((item) => item.dangerScore)) : null, [result]);

  return (
    <div className="app-shell">
      <SiteHeader />
      <main>
        <section className="hero-copy">
          <div>
            <span className="eyebrow">NEXT LOCAL-DAY OCCURRENCE · 7-DAY OUTLOOK</span>
            <h1>Wildland fire risk,<br /><em>without false precision.</em></h1>
          </div>
          <p>Explore live weather, Canadian FWI, air quality, UV, and recent satellite observations. Literal fire probability is released only after the archive-backed model passes every validation gate.</p>
        </section>

        <section className="search-workbench" aria-label="Location search and model status">
          <form onSubmit={submitSearch} className="search-form" role="search">
            <MapPin aria-hidden="true" size={19} />
            <label htmlFor="location-search" className="sr-only">Search a city, region, or geographic place</label>
            <input id="location-search" value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Search city, region, or coordinates" autoComplete="off" />
            <button type="submit" disabled={loading}><Search size={17} /> {loading ? "Loading" : "Search"}</button>
          </form>
          <div className="model-chip"><Database size={15} /><span><b>MODEL</b> global-v1 fixture</span><i>GATED</i></div>
        </section>

        {candidates.length > 1 && (
          <section className="candidate-panel" aria-live="polite">
            <div><strong>Choose the intended location</strong><span>Multiple matches found; no location was selected silently.</span></div>
            <div className="candidate-list">
              {candidates.map((candidate) => <button key={`${candidate.id}-${candidate.latitude}`} onClick={() => void runPrediction(candidate)}><MapPin size={15} /><span>{candidate.displayName}<small>{candidate.latitude.toFixed(4)}, {candidate.longitude.toFixed(4)} · {candidate.timezone}</small></span><ChevronRight size={16} /></button>)}
            </div>
          </section>
        )}

        {error && <div className="error-banner" role="alert"><AlertTriangle size={18} /><span><strong>Live context unavailable.</strong> {error}</span></div>}

        <section className="explorer-grid">
          <div className="summary-column">
            <article className="primary-card">
              <header>
                <div><span className="eyebrow">SELECTED DAY · {day ? formatDate(day.date) : "—"}</span><h2>{result?.location.name ?? "Resolving location"}</h2></div>
                <button className="quiet-button" onClick={saveSnapshot} disabled={!result}>{saved ? <Check size={15} /> : <Bookmark size={15} />}{saved ? "Saved locally" : "Save snapshot"}</button>
              </header>
              {loading && !result ? <div className="loading-state"><LoaderCircle className="spin" /><span>Collecting 92 prior weather days and forecast context…</span></div> : day && (
                <>
                  <div className="risk-readout">
                    <div className="score-orbit" style={{ "--risk-color": day.dangerCategory.color, "--score": `${day.dangerScore}%` } as React.CSSProperties}>
                      <span>{day.dangerScore.toFixed(0)}</span><small>/100</small>
                    </div>
                    <div className="risk-label"><span style={{ color: day.dangerCategory.color }}>{day.dangerCategory.icon} {day.dangerCategory.label.toUpperCase()}</span><h3>Danger percentile</h3><p>Top {Math.max(1, 100 - Math.round(day.dangerScore))}% of the current engineering reference. This is <b>not</b> an occurrence probability.</p></div>
                  </div>
                  <div className="probability-gate"><ShieldAlert size={18} /><div><span>CALIBRATED PROBABILITY</span><strong>Unavailable — validation gate</strong><small>Requires positive Brier skill and PR-AUC improvement on untouched temporal and spatial tests.</small></div></div>
                  <div className="driver-row">{day.contextualDrivers.map((driver) => <span key={driver}>{driver}</span>)}</div>
                </>
              )}
            </article>

            <section className="forecast-panel">
              <div className="section-heading"><div><span className="eyebrow">LOCAL CALENDAR DAYS</span><h2>Seven-day danger outlook</h2></div><span>Peak score <b>{topScore?.toFixed(0) ?? "—"}</b></span></div>
              <div className="forecast-strip" role="list" aria-label="Seven-day danger outlook">
                {result?.days.map((item, index) => (
                  <button key={item.date} aria-pressed={selectedDay === index} onClick={() => setSelectedDay(index)}>
                    <span>{index === 0 ? "NEXT" : new Date(`${item.date}T12:00:00`).toLocaleDateString("en", { weekday: "short" }).toUpperCase()}</span>
                    <b>{item.dangerScore.toFixed(0)}</b>
                    <i style={{ backgroundColor: item.dangerCategory.color }} aria-hidden="true" />
                    <small>{item.dangerCategory.icon} {item.dangerCategory.label}</small>
                  </button>
                ))}
              </div>
            </section>
          </div>
          <FireMap result={result} detections={detections} selectedDay={selectedDay} />
        </section>

        <section className="context-grid">
          <article className="conditions-card">
            <div className="section-heading"><div><span className="eyebrow">PREDICTIVE CONTEXT</span><h2>Weather & fire danger</h2></div><Gauge size={21} /></div>
            <div className="metric-grid">
              <Metric icon={<Droplets />} label="Minimum RH" value={formatMetric(day?.weather.minimumHumidityPercent, "%")} note="fuel drying input" />
              <Metric icon={<Wind />} label="Noon wind" value={formatMetric(day?.weather.windSpeedKmh, " km/h")} note="local standard noon" />
              <Metric icon={<CloudSun />} label="VPD" value={formatMetric(day?.weather.vpdKpa, " kPa", 2)} note="atmospheric dryness" />
              <Metric icon={<Gauge />} label="FWI" value={formatMetric(day?.fwi.fwi, "", 1)} note="Canadian system" />
            </div>
            <p className="context-note">Humidity matters through fuel moisture and drying, but no universal humidity-to-fire rule is assumed. Temperature, wind, prior rain, fuel, terrain, season, and ignition opportunity also matter.</p>
          </article>

          <article className="health-card">
            <div className="section-heading"><div><span className="eyebrow">SEPARATE HEALTH CONTEXT</span><h2>Air quality & UV</h2></div><HeartPulse size={21} /></div>
            <div className="health-values">
              <div><span>PM2.5</span><strong>{formatMetric(day?.healthConditions.pm25, " µg/m³", 1)}</strong><small>Primary smoke inhalation indicator; source not attributed.</small></div>
              <div><span>US AQI</span><strong>{formatMetric(day?.healthConditions.usAqi, "", 0)}</strong><small>Concurrent ambient air-quality forecast.</small></div>
              <div><span>UV INDEX</span><strong>{formatMetric(day?.healthConditions.uvIndex, "", 1)}</strong><small>Independent hazard. Smoke is not claimed to cause high UV.</small></div>
            </div>
          </article>

          <article className="observations-card">
            <div className="section-heading"><div><span className="eyebrow">OBSERVATIONS · NOT PREDICTIONS</span><h2>NASA live hotspots</h2></div><span className="observation-count">{detections.length}</span></div>
            <p>{firmsWarning}</p>
            <dl><div><dt>Sensors</dt><dd>NOAA-20 / NOAA-21 VIIRS</dd></div><div><dt>Feature use</dt><dd>Excluded from occurrence model</dd></div><div><dt>Freshness</dt><dd>{firmsTimestamp ? formatTime(firmsTimestamp) : "Unavailable"}</dd></div></dl>
          </article>
        </section>

        <section className="legend-section" aria-labelledby="legend-title">
          <div><span className="eyebrow">ACCESSIBLE SCALE</span><h2 id="legend-title">Danger score categories</h2><p>Percentile bands use text, icons, and exact boundaries in addition to color.</p></div>
          <div className="legend-bands">{RISK_CATEGORIES.map((category, index) => <div key={category.key}><i style={{ background: category.color }} /><span>{category.icon} {category.label}</span><small>{index === 4 ? "[80, 100]" : `[${category.lower}, ${category.upper})`}</small></div>)}</div>
        </section>

        <section className="audit-strip">
          <div><span>RESOLVED</span><strong>{result ? `${result.location.latitude.toFixed(4)}, ${result.location.longitude.toFixed(4)}` : "—"}</strong></div>
          <div><span>TIMEZONE</span><strong>{result?.location.timezone ?? "—"}</strong></div>
          <div><span>DATA TIME</span><strong>{result ? formatTime(result.dataTimestamp) : "—"}</strong></div>
          <div><span>PRIVACY</span><strong>Browser-local history only</strong></div>
        </section>

        {recent.length > 0 && <section className="recent-section"><span className="eyebrow">RECENT ON THIS DEVICE</span><div>{recent.map((item) => <button key={`${item.displayName}-${item.latitude}`} onClick={() => void runPrediction(item)}><MapPin size={13} /> {item.displayName}</button>)}</div></section>}

        <footer><AlertTriangle size={16} /><p><strong>Research software.</strong> Do not use this beta for emergency decisions, evacuation, suppression planning, or as a replacement for official agency guidance.</p></footer>
      </main>
    </div>
  );
}

function Metric({ icon, label, value, note }: { icon: React.ReactNode; label: string; value: string; note: string }) {
  return <div className="metric"><span>{icon}{label}</span><strong>{value}</strong><small>{note}</small></div>;
}

function formatMetric(value: number | null | undefined, suffix: string, digits = 0) {
  return value === null || value === undefined || Number.isNaN(value) ? "—" : `${value.toFixed(digits)}${suffix}`;
}

function formatDate(value: string) {
  return new Date(`${value}T12:00:00`).toLocaleDateString("en", { month: "short", day: "numeric", year: "numeric" }).toUpperCase();
}

function formatTime(value: string) {
  return new Date(value).toLocaleString("en", { month: "short", day: "numeric", hour: "2-digit", minute: "2-digit" });
}
