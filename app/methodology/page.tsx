import { AlertTriangle, ArrowUpRight, CheckCircle2, CircleSlash2, Database, Layers3, Scale, ShieldCheck } from "lucide-react";
import type { Metadata } from "next";
import Link from "next/link";
import { SiteHeader } from "../components/SiteHeader";

export const metadata: Metadata = { title: "Methodology", description: "Target definition, evidence, model card, validation gates, provenance, and limitations." };

const sources = [
  ["Canadian FWI system", "https://cwfis.cfs.nrcan.gc.ca/index.php/background/dsm/fwi", "Temperature, RH, wind, and prior rain drive the moisture codes and fire-danger indices."],
  ["CFS FWI reference code", "https://www.publications.gc.ca/site/eng/9.805607/publication.html", "Primary reference for the Python and TypeScript FWI1987 implementation."],
  ["NASA FIRMS", "https://firms.modaps.eosdis.nasa.gov/active_fire/", "Science archive labels and separately displayed near-real-time observations."],
  ["CEMS GEFF", "https://ewds.climate.copernicus.eu/datasets/cems-fire-historical-v1?tab=overview", "Global daily fire-danger archive on a 0.25° grid."],
  ["Open-Meteo", "https://open-meteo.com/en/docs", "Live geocoding, weather, PM2.5/AQI, aerosol optical depth, and UV under CC BY 4.0."],
  ["EPA wildfire smoke course", "https://www.epa.gov/wildfire-smoke-course/why-smoke-health-concern", "PM2.5 is the primary wildfire-smoke health concern."],
];

export default function MethodologyPage() {
  return <div className="app-shell"><SiteHeader active="methodology" /><main className="document-page">
    <header className="document-hero"><span className="eyebrow">MODEL CARD · VERSION global-v1-research-fixture.1</span><h1>Methodology built around <em>release gates.</em></h1><p>The beta is useful before it is certain: it shows live conditions and an explicitly provisional danger reference, while withholding literal fire probability until the global archive model earns it.</p></header>

    <section className="definition-grid">
      <article><Layers3 /><span>MODELING UNIT</span><strong>H3 resolution 5 cell/day</strong><p>Approximately 250 km². Every lead is evaluated on the searched location’s local calendar.</p></article>
      <article><Database /><span>POSITIVE LABEL</span><strong>≥1 qualifying VIIRS detection</strong><p>Nominal/high-confidence S-NPP science-archive detection in the following local day.</p></article>
      <article><Scale /><span>DANGER SCORE</span><strong>Local-seasonal percentile</strong><p>H3 r3 + month, then r2, then global cover/month when fewer than 150 observations exist.</p></article>
      <article><ShieldCheck /><span>PROBABILITY STATUS</span><strong>Currently withheld</strong><p>No archive-backed test results are included in this checkout, so no literal chance is shown.</p></article>
    </section>

    <section className="method-section"><div className="section-index">01</div><div className="method-copy"><span className="eyebrow">WHAT THE MODEL DOES</span><h2>Occurrence risk, not physical fire spread</h2><p>The target is a future satellite-detection event in a cell, not flame-front velocity, burned area, perimeter growth, or evacuation impact. Live hotspot counts are excluded from predictors so new occurrence risk is not blurred with continuation or spread.</p><div className="do-dont"><div><CheckCircle2 /><strong>In scope</strong><ul><li>Next-local-day occurrence</li><li>Seven separate forecast leads</li><li>Weather, FWI, vegetation, terrain, season</li><li>Calibrated probability when validated</li></ul></div><div><CircleSlash2 /><strong>Out of scope</strong><ul><li>Fire perimeter or rate of spread</li><li>Ignition attribution</li><li>Evacuation or suppression advice</li><li>Smoke-source attribution</li></ul></div></div></div></section>

    <section className="method-section"><div className="section-index">02</div><div className="method-copy"><span className="eyebrow">HUMIDITY RELATIONSHIP</span><h2>Important input; no universal rule</h2><p>Relative humidity and vapor-pressure deficit are associated with drying and observed fire activity, but their effect varies with fuel, biome, season, prior precipitation, wind, temperature, terrain, ignition opportunity, and satellite sampling. The FWI System therefore combines RH with temperature, wind, rain history, and persistent moisture codes.</p><p className="evidence-note"><b>Interpretation discipline:</b> decile plots, logistic coefficients, SHAP values, and partial dependence describe association or predictive contribution. They do not establish that changing humidity alone would cause or prevent fire.</p></div></section>

    <section className="method-section"><div className="section-index">03</div><div className="method-copy"><span className="eyebrow">DATA & SPLITS</span><h2>Spatial and temporal leakage are blocked by construction</h2><div className="timeline"><div><b>2013–2021</b><span>TRAIN</span></div><div><b>2022</b><span>HYPERPARAMETER VALIDATION</span></div><div><b>2023</b><span>ISOTONIC CALIBRATION</span></div><div><b>2024–2025</b><span>UNTOUCHED TEMPORAL TEST</span></div><div><b>10% H3 R3</b><span>WITHHELD SPATIAL TEST</span></div></div><p>Labels require at least 30% support from MODIS natural-vegetation classes 1–11. Cropland-, built-, water-, snow/ice-, and barren-dominated cells are excluded. Stratified negative sampling is corrected with inverse-probability weights.</p></div></section>

    <section className="method-section"><div className="section-index">04</div><div className="method-copy"><span className="eyebrow">THREE BENCHMARKS</span><h2>Complexity must beat simpler references</h2><ol className="model-list"><li><b>Local-seasonal climatology</b><span>How often qualifying detections historically occur in comparable local/seasonal conditions.</span></li><li><b>Weighted logistic regression</b><span>Interpretable humidity, temperature, wind, rain, and FWI baseline.</span></li><li><b>GPU XGBoost</b><span>Histogram training, early stopping, native missing values, and weighted calibration.</span></li></ol></div></section>

    <section className="release-gate"><AlertTriangle /><div><span className="eyebrow">PROBABILITY RELEASE POLICY</span><h2>“Unavailable” is a valid model output.</h2><p>A region/lead receives literal probability only when XGBoost has positive Brier skill against local-seasonal climatology, improves PR-AUC over logistic regression, retains spatial-holdout skill, and passes calibration review. Fixture results can never unlock this gate.</p></div></section>

    <section className="sources-section"><div><span className="eyebrow">PRIMARY MATERIALS</span><h2>Open, inspectable sources</h2><p>The repository records source roles and licensing. Credentialed archives are not redistributed.</p></div><div className="source-list">{sources.map(([title, href, note]) => <a key={title} href={href} target="_blank" rel="noreferrer"><span><strong>{title}</strong><small>{note}</small></span><ArrowUpRight size={17} /></a>)}</div></section>

    <section className="limitations"><h2>Known limitations</h2><ul><li>The deployed beta uses live forecast context plus an engineering-reference danger score; it does not include trained global archive weights.</li><li>Satellite detection is an imperfect proxy for ignition and depends on overpass, cloud, smoke, sensor, and confidence filtering.</li><li>Open-Meteo forecasts, CEMS/ERA5 reanalysis, and station/terrain conditions have different grids and error structures.</li><li>PM2.5 is not attributed to a nearby fire. UV is a separate concurrent hazard; biomass-burning aerosol often reduces surface UV irradiance.</li><li>Phase two may add a separate U.S. spread model using the Next Day Wildfire Spread dataset and Rothermel/FARSITE references. It will not reuse occurrence probability as spread.</li></ul></section>

    <footer className="document-footer"><Link href="/">← Return to explorer</Link><Link href="/report">Read the compiled report →</Link></footer>
  </main></div>;
}
