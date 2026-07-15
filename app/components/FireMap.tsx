"use client";

import { cellToBoundary } from "h3-js";
import maplibregl, { GeoJSONSource, Map as MapLibreMap } from "maplibre-gl";
import { useEffect, useRef } from "react";
import type { FireDetection, PredictionResult } from "../../lib/contracts";

interface FireMapProps {
  result: PredictionResult | null;
  detections: FireDetection[];
  selectedDay: number;
}

export function FireMap({ result, detections, selectedDay }: FireMapProps) {
  const container = useRef<HTMLDivElement>(null);
  const map = useRef<MapLibreMap | null>(null);

  useEffect(() => {
    if (!container.current || map.current) return;
    map.current = new maplibregl.Map({
      container: container.current,
      style: "https://tiles.openfreemap.org/styles/positron",
      center: [-111.38, 56.73],
      zoom: 5.6,
      attributionControl: false,
    });
    map.current.addControl(new maplibregl.NavigationControl({ showCompass: true }), "top-right");
    map.current.addControl(new maplibregl.AttributionControl({ compact: true }), "bottom-right");
    return () => {
      map.current?.remove();
      map.current = null;
    };
  }, []);

  useEffect(() => {
    if (!map.current || !result) return;
    const currentMap = map.current;
    const update = () => {
      const boundary = cellToBoundary(result.cellId, true) as [number, number][];
      const ring = [...boundary, boundary[0]];
      const day = result.days[selectedDay] ?? result.days[0];
      const cellData = {
        type: "FeatureCollection" as const,
        features: [{
          type: "Feature" as const,
          properties: { score: day.dangerScore, label: day.dangerCategory.label, color: day.dangerCategory.color },
          geometry: { type: "Polygon" as const, coordinates: [ring] },
        }],
      };
      const hotspotData = {
        type: "FeatureCollection" as const,
        features: detections.map((detection) => ({
          type: "Feature" as const,
          properties: { satellite: detection.satellite, acquiredAt: detection.acquiredAt },
          geometry: { type: "Point" as const, coordinates: [detection.longitude, detection.latitude] },
        })),
      };
      const cellSource = currentMap.getSource("risk-cell") as GeoJSONSource | undefined;
      if (cellSource) cellSource.setData(cellData);
      else {
        currentMap.addSource("risk-cell", { type: "geojson", data: cellData });
        currentMap.addLayer({ id: "risk-cell-fill", type: "fill", source: "risk-cell", paint: { "fill-color": ["get", "color"], "fill-opacity": 0.48 } });
        currentMap.addLayer({ id: "risk-cell-outline", type: "line", source: "risk-cell", paint: { "line-color": "#171914", "line-width": 2.2, "line-dasharray": [2, 1] } });
      }
      const hotspotSource = currentMap.getSource("hotspots") as GeoJSONSource | undefined;
      if (hotspotSource) hotspotSource.setData(hotspotData);
      else {
        currentMap.addSource("hotspots", { type: "geojson", data: hotspotData });
        currentMap.addLayer({ id: "hotspots", type: "circle", source: "hotspots", paint: { "circle-radius": 5, "circle-color": "#121310", "circle-stroke-color": "#ffffff", "circle-stroke-width": 1.5 } });
      }
      currentMap.easeTo({ center: [result.location.longitude, result.location.latitude], zoom: 6.2, duration: 800 });
    };
    if (currentMap.isStyleLoaded()) update();
    else currentMap.once("load", update);
  }, [result, detections, selectedDay]);

  const day = result?.days[selectedDay] ?? result?.days[0];
  return (
    <section className="map-panel" aria-label="Risk cell and live fire observations map">
      <div ref={container} className="map-canvas" role="img" aria-label={result && day ? `Map centered on ${result.location.name}. H3 cell ${result.cellId} has ${day.dangerCategory.label} danger score ${day.dangerScore}. ${detections.length} recent live detections shown.` : "Map awaiting a resolved location."} />
      <div className="map-overlay map-location">
        <span className="eyebrow">MODELING CELL · H3 R5</span>
        <strong>{result?.location.name ?? "Choose a location"}</strong>
        <code>{result?.cellId ?? "—"}</code>
      </div>
      <div className="map-overlay map-legend">
        <span><i className="cell-swatch" /> Forecast danger cell</span>
        <span><i className="hotspot-swatch" /> NASA hotspot observation</span>
        <small>Map © OpenFreeMap · Data © OpenStreetMap contributors</small>
      </div>
    </section>
  );
}
