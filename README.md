# Global Wildland Fire Risk Explorer

A private research beta for exploring the chance of a qualifying satellite-detected wildland fire in an approximately 250 km² H3 resolution-5 cell during the next local calendar day, repeated for seven forecast days.

The repository separates four concepts that are often blurred together:

1. **Calibrated probability** — a literal estimated chance. The live beta withholds it until the archive-backed model passes temporal, spatial, Brier-skill, PR-AUC, and calibration gates.
2. **Danger score** — a 0–100 local-seasonal percentile used for five accessible risk bands. In this checkout the score is explicitly marked as an engineering-reference fallback, not a probability.
3. **Live fire observations** — recent NASA FIRMS detections shown as observations only and never used as occurrence predictors.
4. **Health conditions** — PM2.5/AQI and UV shown separately. The app does not attribute PM2.5 to fire, and does not claim smoke causes high UV.

This is an occurrence-risk model, not a physical spread simulator. It is educational research software, not emergency guidance, evacuation advice, or an agency fire-danger replacement.

## Quick start

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[dev,notebook,onnx]'
firerisk predict --location "Fort McMurray, Alberta, Canada" --days 7
firerisk predict --latitude 56.73 --longitude -111.38 --days 7 --json
```

The prediction command needs network access to Open-Meteo. Ambiguous place names return candidates instead of silently selecting one.

## Training and evaluation

The small deterministic fixture proves the data splits, training loop, calibration plumbing, exports, and CLI without pretending to be scientific evidence:

```bash
firerisk prepare-fixture --output data/fixtures/global_fixture.csv
firerisk train --config configs/fixture.yaml --device cpu
firerisk evaluate --run runs/fixture-v1
```

Full training is optional, storage-heavy, and credentialed:

```bash
firerisk train --config configs/global_v1.yaml --device cuda
firerisk evaluate --run runs/global-v1
```

The full path expects a prepared H3 cell/day table built from the NASA FIRMS science archive, ERA5/ERA5-Land, CEMS GEFF, MODIS MCD12Q1, and NASADEM. Keep source credentials in the environment; never commit them. `configs/global_v1.yaml` fixes the time and spatial holdouts and the release gate.

## Colab

Open `notebooks/colab_global_fire_risk.ipynb` or run:

```bash
bash scripts/colab_entrypoint.sh predict
LOCATION="Fort McMurray, Alberta, Canada" bash scripts/colab_entrypoint.sh predict
bash scripts/colab_entrypoint.sh train-fixture
bash scripts/colab_entrypoint.sh train-global
```

GPU is required for intended full global XGBoost training. Prediction and fixture smoke tests fall back to CPU and state that explicitly.

## Website

```bash
npm install
npm run dev
npm test
```

The Sites application provides `/`, `/methodology`, `/report`, and server routes for geocoding, current context, and the secret-safe FIRMS proxy. Recent searches and saved snapshots remain in browser storage. Precise searched coordinates are not persisted server-side.

## Report

```bash
firerisk report
```

The report source is in `report/`, the executed analysis is in `notebooks/analysis_humidity_fire_risk.ipynb`, and the compiled deliverable is `output/pdf/global_wildland_fire_risk_report.pdf`.

## Risk categories

| Score | Label | Color |
|---:|---|---|
| `[0, 20)` | Low | `#2E7D32` |
| `[20, 40)` | Moderate | `#A3B93A` |
| `[40, 60)` | Elevated | `#F2C94C` |
| `[60, 80)` | High | `#E76F51` |
| `[80, 100]` | Extreme | `#8B0000` |

“80–100” means the top local-seasonal danger percentile, not an 80–100% fire probability. Text and icons accompany color everywhere.

## Primary open sources

- [Canadian Forest Fire Weather Index System](https://cwfis.cfs.nrcan.gc.ca/index.php/background/dsm/fwi)
- [Canadian FWI source-code report](https://www.publications.gc.ca/site/eng/9.805607/publication.html)
- [NASA FIRMS](https://firms.modaps.eosdis.nasa.gov/active_fire/)
- [MODIS MCD12Q1](https://modis.gsfc.nasa.gov/data/dataprod/mod12.php)
- [CEMS GEFF fire-danger archive](https://ewds.climate.copernicus.eu/datasets/cems-fire-historical-v1?tab=overview)
- [Open-Meteo forecast](https://open-meteo.com/en/docs), [air quality](https://open-meteo.com/en/docs/air-quality-api), and [CC BY 4.0 license](https://open-meteo.com/en/license)
- [OpenFreeMap](https://openfreemap.org/) and [OpenStreetMap](https://www.openstreetmap.org/copyright)

See the methodology page and report for literature findings, provenance, licenses, limitations, and deferred spread-model work.
