#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

LOCATION="${LOCATION:-Fort McMurray, Alberta, Canada}"
DAYS="${DAYS:-7}"
MODE="${1:-predict}"

python -m pip install --upgrade pip
python -m pip install -e '.[dev,notebook,onnx]'

python - <<'PY'
try:
    import xgboost as xgb
    print("XGBoost", xgb.__version__)
except Exception as exc:
    raise SystemExit(f"XGBoost unavailable: {exc}")

try:
    import subprocess
    print(subprocess.check_output(["nvidia-smi", "--query-gpu=name", "--format=csv,noheader"], text=True).strip())
except Exception:
    print("CUDA GPU not detected. Prediction and fixture smoke tests use CPU; full global training should use a Colab GPU runtime.")
PY

if [[ "$MODE" == "train-fixture" ]]; then
  firerisk prepare-fixture --output data/fixtures/global_fixture.csv
  firerisk train --config configs/fixture.yaml --device cpu
elif [[ "$MODE" == "train-global" ]]; then
  firerisk train --config configs/global_v1.yaml --device cuda
else
  firerisk predict --location "$LOCATION" --days "$DAYS"
fi
