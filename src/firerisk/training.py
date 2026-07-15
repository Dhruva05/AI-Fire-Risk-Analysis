"""Leakage-controlled climatology, logistic, XGBoost, calibration, and export."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import yaml
from sklearn.calibration import calibration_curve
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, brier_score_loss, log_loss, roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from xgboost import XGBClassifier


DEFAULT_FEATURES = [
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


@dataclass
class TrainingArtifacts:
    run_dir: Path
    metrics: dict[str, Any]


def load_config(path: str | Path) -> dict[str, Any]:
    with Path(path).open("r", encoding="utf-8") as handle:
        return yaml.safe_load(handle)


def train(config_path: str | Path, device: str = "cpu") -> TrainingArtifacts:
    config = load_config(config_path)
    data_path = Path(config["data"]["prepared_path"])
    if not data_path.exists():
        raise FileNotFoundError(
            f"Prepared data not found at {data_path}. Run the credentialed preparation workflow or use configs/fixture.yaml."
        )
    frame = pd.read_parquet(data_path) if data_path.suffix == ".parquet" else pd.read_csv(data_path)
    features = config.get("features", DEFAULT_FEATURES)
    _assert_no_leakage(frame, features)
    run_dir = Path(config["output"]["run_dir"])
    run_dir.mkdir(parents=True, exist_ok=True)

    train_rows = frame[frame["split"] == "train"]
    validation_rows = frame[frame["split"] == "validation"]
    calibration_rows = frame[frame["split"] == "calibration"]
    tests = {
        "temporal_test": frame[frame["split"] == "temporal_test"],
        "spatial_test": frame[frame["split"] == "spatial_test"],
    }
    if any(rows.empty for rows in [train_rows, validation_rows, calibration_rows, *tests.values()]):
        raise ValueError("every declared temporal split and the spatial holdout must contain rows")

    prevalence = float(np.average(train_rows["label"], weights=_weights(train_rows)))
    logistic = make_pipeline(StandardScaler(), LogisticRegression(max_iter=1000, class_weight="balanced", random_state=42))
    logistic.fit(train_rows[features], train_rows["label"], logisticregression__sample_weight=_weights(train_rows))
    params = {
        "n_estimators": 800,
        "max_depth": 7,
        "learning_rate": 0.04,
        "subsample": 0.8,
        "colsample_bytree": 0.8,
        "min_child_weight": 8,
        "reg_lambda": 2.0,
        "objective": "binary:logistic",
        "eval_metric": "logloss",
        "tree_method": "hist",
        "random_state": 42,
        "device": "cuda" if device == "cuda" else "cpu",
        "early_stopping_rounds": 60,
    }
    params.update(config.get("xgboost", {}))
    model = XGBClassifier(**params)
    model.fit(
        train_rows[features],
        train_rows["label"],
        sample_weight=_weights(train_rows),
        eval_set=[(validation_rows[features], validation_rows["label"])],
        verbose=False,
    )
    calibration_raw = model.predict_proba(calibration_rows[features])[:, 1]
    calibrator = IsotonicRegression(out_of_bounds="clip")
    calibrator.fit(calibration_raw, calibration_rows["label"], sample_weight=_population_weights(calibration_rows))

    metrics: dict[str, Any] = {"fixture": bool(config.get("fixture", False)), "splits": {}}
    release_eligible = True
    for name, rows in tests.items():
        xgb_raw = model.predict_proba(rows[features])[:, 1]
        xgb_calibrated = calibrator.predict(xgb_raw)
        logistic_probability = logistic.predict_proba(rows[features])[:, 1]
        climatology_probability = np.full(len(rows), prevalence)
        split_metrics = {
            "climatology": _metrics(rows["label"].to_numpy(), climatology_probability, _population_weights(rows)),
            "logistic": _metrics(rows["label"].to_numpy(), logistic_probability, _population_weights(rows)),
            "xgboost": _metrics(rows["label"].to_numpy(), xgb_calibrated, _population_weights(rows)),
        }
        split_metrics["xgboost"]["brier_skill_vs_climatology"] = 1.0 - split_metrics["xgboost"]["brier"] / split_metrics["climatology"]["brier"]
        split_metrics["xgboost"]["improves_pr_auc_vs_logistic"] = split_metrics["xgboost"]["pr_auc"] > split_metrics["logistic"]["pr_auc"]
        split_metrics["xgboost"]["breakdowns"] = _breakdowns(rows, xgb_calibrated, _population_weights(rows))
        split_ok = split_metrics["xgboost"]["brier_skill_vs_climatology"] > 0 and split_metrics["xgboost"]["improves_pr_auc_vs_logistic"]
        split_metrics["release_eligible"] = bool(split_ok and not config.get("fixture", False))
        release_eligible = release_eligible and split_metrics["release_eligible"]
        metrics["splits"][name] = split_metrics
    metrics["release_eligible"] = bool(release_eligible)
    metrics["release_reason"] = "passed" if release_eligible else "fixture-or-validation-gate-not-passed"

    model.save_model(run_dir / "model.ubj")
    _export_onnx(model, len(features), run_dir / "model.onnx")
    with (run_dir / "calibration.json").open("w", encoding="utf-8") as handle:
        json.dump({"x": calibrator.X_thresholds_.tolist(), "y": calibrator.y_thresholds_.tolist()}, handle, indent=2)
    with (run_dir / "feature_schema.json").open("w", encoding="utf-8") as handle:
        json.dump({"features": features, "target": "next_local_day_viirs_detection", "h3_resolution": 5}, handle, indent=2)
    with (run_dir / "metrics.json").open("w", encoding="utf-8") as handle:
        json.dump(metrics, handle, indent=2)
    with (run_dir / "model_card.json").open("w", encoding="utf-8") as handle:
        json.dump(
            {
                "modelVersion": run_dir.name,
                "fixture": bool(config.get("fixture", False)),
                "releaseEligible": bool(release_eligible),
                "probabilityDefinition": "next local-day H3 r5 S-NPP VIIRS occurrence",
                "limitations": ["Occurrence risk, not spread", "No probability release from fixture models"],
            },
            handle,
            indent=2,
        )
    _write_checksums(run_dir)
    return TrainingArtifacts(run_dir=run_dir, metrics=metrics)


def evaluate(run_dir: str | Path) -> dict[str, Any]:
    with (Path(run_dir) / "metrics.json").open("r", encoding="utf-8") as handle:
        return json.load(handle)


def _metrics(y_true: np.ndarray, probability: np.ndarray, weights: np.ndarray) -> dict[str, Any]:
    clipped = np.clip(probability, 1e-7, 1 - 1e-7)
    fraction_positive, mean_predicted = calibration_curve(y_true, clipped, n_bins=10, strategy="quantile")
    calibration_intercept, calibration_slope = _calibration_intercept_slope(y_true, clipped, weights)
    return {
        "n": int(len(y_true)),
        "prevalence": float(np.average(y_true, weights=weights)),
        "pr_auc": float(average_precision_score(y_true, clipped, sample_weight=weights)),
        "roc_auc": float(roc_auc_score(y_true, clipped, sample_weight=weights)),
        "brier": float(np.average((clipped - y_true) ** 2, weights=weights)),
        "log_loss": float(log_loss(y_true, clipped, sample_weight=weights)),
        "calibration_intercept": calibration_intercept,
        "calibration_slope": calibration_slope,
        "reliability": {"mean_predicted": mean_predicted.tolist(), "fraction_positive": fraction_positive.tolist()},
    }


def _calibration_intercept_slope(y_true: np.ndarray, probability: np.ndarray, weights: np.ndarray) -> tuple[float, float]:
    if len(np.unique(y_true)) < 2:
        return float("nan"), float("nan")
    logits = np.log(probability / (1.0 - probability)).reshape(-1, 1)
    calibration = LogisticRegression(C=1_000_000.0, solver="lbfgs", max_iter=1000)
    calibration.fit(logits, y_true, sample_weight=weights)
    return float(calibration.intercept_[0]), float(calibration.coef_[0, 0])


def _weights(rows: pd.DataFrame) -> np.ndarray:
    return rows["sample_weight"].to_numpy() if "sample_weight" in rows else np.ones(len(rows))


def _population_weights(rows: pd.DataFrame) -> np.ndarray:
    return rows["population_weight"].to_numpy() if "population_weight" in rows else _weights(rows)


def _breakdowns(rows: pd.DataFrame, probability: np.ndarray, weights: np.ndarray) -> dict[str, Any]:
    breakdowns: dict[str, Any] = {}
    for column in ("continent", "igbp_class", "season", "forecast_lead"):
        if column not in rows:
            continue
        values: dict[str, Any] = {}
        for key, indexes in rows.groupby(column, observed=True).groups.items():
            positions = rows.index.get_indexer(indexes)
            y_true = rows.loc[indexes, "label"].to_numpy()
            if len(y_true) < 30 or len(np.unique(y_true)) < 2:
                values[str(key)] = {"n": int(len(y_true)), "status": "insufficient-events"}
            else:
                values[str(key)] = _metrics(y_true, probability[positions], weights[positions])
        breakdowns[column] = values
    return breakdowns


def _assert_no_leakage(frame: pd.DataFrame, features: list[str]) -> None:
    forbidden = {"label", "next_day_label", "live_hotspot_count", "detection_count", "split", "year"}
    overlap = forbidden.intersection(features)
    if overlap:
        raise ValueError(f"leakage-prone features requested: {sorted(overlap)}")
    parent_splits = frame.groupby("parent_r3")["split"].nunique()
    if any((frame["split"] == "spatial_test") & frame["parent_r3"].isin(parent_splits[parent_splits > 1].index)):
        raise ValueError("spatial holdout parent appears in another split")


def _write_checksums(run_dir: Path) -> None:
    lines = []
    for path in sorted(run_dir.iterdir()):
        if path.is_file() and path.name != "checksums.sha256":
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            lines.append(f"{digest}  {path.name}")
    (run_dir / "checksums.sha256").write_text("\n".join(lines) + "\n", encoding="utf-8")


def _export_onnx(model: XGBClassifier, feature_count: int, destination: Path) -> None:
    error_path = destination.with_suffix(".onnx.error.txt")
    booster = model.get_booster()
    original_feature_names = booster.feature_names
    try:
        from onnxmltools import convert_xgboost
        from onnxmltools.convert.common.data_types import FloatTensorType

        # onnxmltools currently expects XGBoost's positional f0..fN names even
        # when training used a named pandas frame. The exported feature order is
        # still governed by feature_schema.json.
        booster.feature_names = [f"f{index}" for index in range(feature_count)]
        converted = convert_xgboost(model, initial_types=[("features", FloatTensorType([None, feature_count]))], target_opset=15)
        destination.write_bytes(converted.SerializeToString())
        error_path.unlink(missing_ok=True)
    except Exception as exc:
        destination.unlink(missing_ok=True)
        error_path.write_text(
            f"ONNX export failed: {type(exc).__name__}: {exc}\n",
            encoding="utf-8",
        )
    finally:
        booster.feature_names = original_feature_names
