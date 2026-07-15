# Data layout

The repository deliberately does not redistribute credentialed or multi-terabyte archives.

- `fixtures/` contains deterministic **synthetic** rows for engineering tests. It is never evidence for a scientific performance claim.
- `raw/` is ignored and may hold user-downloaded FIRMS, ERA5/ERA5-Land, GEFF, MCD12Q1, and NASADEM inputs.
- `prepared/` is ignored and holds partitioned H3-resolution-5 cell/day model tables.

The production preparation contract is described by `configs/global_v1.yaml`. NASA Earthdata/FIRMS and Copernicus credentials are required for the full 2013–2025 build. Live FIRMS hotspots are excluded from model features.
