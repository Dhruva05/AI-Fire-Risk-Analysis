"""Build the versioned, non-release-eligible ONNX engineering fixture."""

from __future__ import annotations

import hashlib
from pathlib import Path

import numpy as np
import onnx
from onnx import TensorProto, helper, numpy_helper


ROOT = Path(__file__).resolve().parents[1]
DESTINATION = ROOT / "artifacts/global-v1-research-fixture"
FEATURES = [
    "temperature",
    "relative_humidity",
    "minimum_humidity",
    "wind_speed",
    "wind_gust",
    "precipitation_24h",
    "precipitation_7d",
    "vpd",
    "soil_moisture",
    "snow_depth",
    "ffmc",
    "dmc",
    "dc",
    "isi",
    "bui",
    "fwi",
    "elevation",
    "slope",
    "latitude",
    "doy_sin",
    "doy_cos",
    "forecast_lead",
    "vegetation_fraction",
]


def main() -> None:
    DESTINATION.mkdir(parents=True, exist_ok=True)
    weights = np.zeros((len(FEATURES), 1), dtype=np.float32)
    for feature, weight in {
        "minimum_humidity": -0.018,
        "wind_speed": 0.018,
        "precipitation_24h": -0.05,
        "vpd": 0.55,
        "snow_depth": -8.0,
        "fwi": 0.075,
    }.items():
        weights[FEATURES.index(feature), 0] = weight
    intercept = np.array([-1.2], dtype=np.float32)
    graph = helper.make_graph(
        [
            helper.make_node("MatMul", ["features", "weights"], ["linear"]),
            helper.make_node("Add", ["linear", "intercept"], ["shifted"]),
            helper.make_node("Sigmoid", ["shifted"], ["engineering_score_fraction"]),
        ],
        "global-v1-research-fixture",
        [helper.make_tensor_value_info("features", TensorProto.FLOAT, [None, len(FEATURES)])],
        [helper.make_tensor_value_info("engineering_score_fraction", TensorProto.FLOAT, [None, 1])],
        [numpy_helper.from_array(weights, "weights"), numpy_helper.from_array(intercept, "intercept")],
    )
    model = helper.make_model(
        graph,
        producer_name="Global Wildland Fire Risk Explorer",
        doc_string="Engineering fixture only. Output is a provisional score fraction, not a calibrated occurrence probability.",
        opset_imports=[helper.make_opsetid("", 15)],
    )
    model.ir_version = min(model.ir_version, 10)
    onnx.checker.check_model(model)
    onnx.save(model, DESTINATION / "model.onnx")
    checksums = []
    for path in sorted(DESTINATION.iterdir()):
        if path.is_file() and path.name != "checksums.sha256":
            checksums.append(f"{hashlib.sha256(path.read_bytes()).hexdigest()}  {path.name}")
    (DESTINATION / "checksums.sha256").write_text("\n".join(checksums) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
