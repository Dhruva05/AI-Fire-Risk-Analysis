"""Create the Colab and reproducible fixture-analysis notebooks with nbformat."""

from __future__ import annotations

from pathlib import Path

import nbformat as nbf


ROOT = Path(__file__).resolve().parents[1]
NOTEBOOKS = ROOT / "notebooks"


def markdown(text: str):
    return nbf.v4.new_markdown_cell(text.strip())


def code(text: str):
    return nbf.v4.new_code_cell(text.strip())


def build_colab() -> None:
    notebook = nbf.v4.new_notebook()
    notebook["metadata"] = {
        "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
        "language_info": {"name": "python", "version": "3"},
        "colab": {"name": "colab_global_fire_risk.ipynb", "provenance": []},
    }
    notebook["cells"] = [
        markdown("""
# Global Wildland Fire Risk Explorer — Colab runner

## Goal

Clone the repository, install the package, verify CUDA, optionally mount Google Drive for credentialed archive caches, and run either a live location prediction or model training. GPU is intended for full global XGBoost training. Prediction and the engineering fixture can run on CPU.

> Research software only. This notebook does not provide emergency or evacuation guidance. Fixture models never release literal fire probability.
        """),
        markdown("## Setup\n\nChoose a repository URL and runtime mode. In Colab, select **Runtime → Change runtime type → T4 GPU** before full training."),
        code("""
REPOSITORY_URL = "https://github.com/YOUR_ORG/global-wildland-fire-risk-explorer.git"
BRANCH = "main"
LOCATION = "Fort McMurray, Alberta, Canada"
DAYS = 7
MODE = "predict"  # predict | train-fixture | train-global
MOUNT_DRIVE = False
        """),
        code("""
import os, pathlib, subprocess, sys

if "google.colab" in sys.modules and MOUNT_DRIVE:
    from google.colab import drive
    drive.mount("/content/drive")
    os.environ["FIRERISK_CACHE"] = "/content/drive/MyDrive/firerisk-cache"

root = pathlib.Path("/content/global-wildland-fire-risk-explorer")
if not root.exists():
    subprocess.run(["git", "clone", "--branch", BRANCH, REPOSITORY_URL, str(root)], check=True)
os.chdir(root)
subprocess.run([sys.executable, "-m", "pip", "install", "-e", ".[dev,notebook,onnx]"], check=True)
print("Working directory:", root)
        """),
        markdown("## Checks\n\nVerify the accelerator and state the fallback explicitly."),
        code("""
import shutil, subprocess
if shutil.which("nvidia-smi"):
    print(subprocess.check_output(["nvidia-smi", "--query-gpu=name", "--format=csv,noheader"], text=True).strip())
    DEVICE = "cuda"
else:
    DEVICE = "cpu"
    print("CUDA GPU not detected. Prediction and fixture QA use CPU; do not start the full global training run here.")
        """),
        markdown("## Steps\n\nRun the selected stable CLI interface."),
        code("""
if MODE == "predict":
    subprocess.run(["firerisk", "predict", "--location", LOCATION, "--days", str(DAYS)], check=True)
elif MODE == "train-fixture":
    subprocess.run(["firerisk", "prepare-fixture", "--output", "data/fixtures/global_fixture.csv"], check=True)
    subprocess.run(["firerisk", "train", "--config", "configs/fixture.yaml", "--device", "cpu"], check=True)
elif MODE == "train-global":
    if DEVICE != "cuda":
        raise RuntimeError("Full global training requires a GPU runtime for this workflow.")
    required = ["EARTHDATA_USERNAME", "EARTHDATA_PASSWORD", "COPERNICUS_API_KEY"]
    missing = [name for name in required if not os.environ.get(name)]
    if missing:
        raise RuntimeError(f"Add these secrets to the Colab environment: {missing}")
    subprocess.run(["firerisk", "train", "--config", "configs/global_v1.yaml", "--device", "cuda"], check=True)
else:
    raise ValueError(f"Unknown MODE: {MODE}")
        """),
        markdown("## Next steps\n\nUse `firerisk evaluate --run runs/global-v1` only after the credentialed archive preparation finishes. A probability can be published only when the saved release gate is true for both untouched temporal and spatial tests."),
    ]
    nbf.write(notebook, NOTEBOOKS / "colab_global_fire_risk.ipynb")


def build_analysis() -> None:
    notebook = nbf.v4.new_notebook()
    notebook["metadata"] = {
        "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
        "language_info": {"name": "python", "version": "3.12"},
    }
    notebook["cells"] = [
        markdown("""
# Humidity, FWI, and fire-occurrence modeling — reproducible engineering analysis

## tl;dr

- This notebook uses a deterministic **synthetic fixture**. It validates analysis, plotting, training, calibration, SHAP, partial-dependence, and lead-degradation code; it cannot establish real-world performance or causality.
- The simulated data intentionally contain a dryness–occurrence association, so directionally plausible humidity/VPD plots are expected by construction.
- Literal fire probability remains unavailable until the same workflow is rerun on the credentialed 2013–2025 science archive and passes the temporal and spatial release gates.
        """),
        markdown("""
## Context & Methods

The intended observational unit is one H3 resolution-5 cell and forecast lead, with a binary next-local-day VIIRS detection label. The production split is train 2013–2021, validation 2022, isotonic calibration 2023, untouched temporal test 2024–2025, plus a 10% H3 resolution-3 parent spatial holdout.

### Key Assumptions

1. Fixture rows are synthetic and are labeled as such in every exported figure.
2. Humidity/VPD plots show association; coefficients, SHAP, and partial dependence show predictive contribution under the fitted model; none are causal estimates.
3. Live hotspots are absent from the feature list.
4. Population weights default to one in the fixture; the production path uses population-weighted calibration and inverse negative-sampling weights.
        """),
        code("""
from pathlib import Path
import json
import warnings

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import shap
from sklearn.calibration import calibration_curve
from sklearn.inspection import PartialDependenceDisplay
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, brier_score_loss, roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from xgboost import XGBClassifier

ROOT = Path.cwd()
if not (ROOT / "pyproject.toml").exists():
    ROOT = ROOT.parent
DATA = ROOT / "data/fixtures/global_fixture.csv"
FIGURES = ROOT / "report/figures"
TABLES = ROOT / "report/tables"
FIGURES.mkdir(parents=True, exist_ok=True)
TABLES.mkdir(parents=True, exist_ok=True)

plt.rcParams.update({"figure.dpi": 130, "font.size": 9, "axes.titlesize": 11, "axes.labelsize": 9})
OLIVE, GOLD, INK, GRID = "#66710D", "#C49A24", "#24251F", "#D4D5CC"
SEED = 42
        """),
        markdown("## Data\n\n### 1. Load and validate the deterministic fixture"),
        code("""
frame = pd.read_csv(DATA)
assert len(frame) >= 10_000
assert frame[["cell_id", "local_date"]].duplicated().sum() == 0
assert set(frame["label"].unique()) <= {0, 1}
assert frame["vegetation_fraction"].between(0.30, 1.0).all()
assert not {"live_hotspot_count", "detection_count"}.intersection(frame.columns)

quality = pd.DataFrame({
    "check": ["rows", "duplicate cell/date", "label prevalence", "minimum vegetation support", "missing feature cells"],
    "value": [len(frame), frame[["cell_id", "local_date"]].duplicated().sum(), frame.label.mean(), frame.vegetation_fraction.min(), frame.isna().sum().sum()],
})
quality
        """),
        markdown("## Results\n\n### 2. Humidity and VPD deciles in the simulated fixture\n\nThese plots are expected to show increasing simulated detection rates toward drier humidity deciles and higher VPD deciles because the fixture generator encodes that association."),
        code("""
frame["humidity_decile"] = pd.qcut(frame["minimum_humidity"], 10, labels=False, duplicates="drop") + 1
frame["vpd_decile"] = pd.qcut(frame["vpd"], 10, labels=False, duplicates="drop") + 1
humidity_rates = frame.groupby("humidity_decile", observed=True).agg(rate=("label", "mean"), n=("label", "size")).reset_index()
vpd_rates = frame.groupby("vpd_decile", observed=True).agg(rate=("label", "mean"), n=("label", "size")).reset_index()

fig, axes = plt.subplots(1, 2, figsize=(9.3, 3.4), constrained_layout=True)
axes[0].bar(humidity_rates.humidity_decile, humidity_rates.rate * 100, color=OLIVE, edgecolor=INK, linewidth=.5)
axes[0].set(title="Simulated detection rate by minimum-RH decile", xlabel="Minimum-RH decile (1 = driest)", ylabel="Detection rate (%)")
axes[1].bar(vpd_rates.vpd_decile, vpd_rates.rate * 100, color=GOLD, edgecolor=INK, linewidth=.5)
axes[1].set(title="Simulated detection rate by VPD decile", xlabel="VPD decile (10 = highest)", ylabel="Detection rate (%)")
for axis in axes: axis.grid(axis="y", color=GRID, linewidth=.5); axis.set_axisbelow(True)
fig.suptitle("Synthetic engineering fixture — not observational evidence", color=INK, fontsize=10)
fig.savefig(FIGURES / "humidity_vpd_deciles.png", bbox_inches="tight")
humidity_rates.to_csv(TABLES / "humidity_deciles.csv", index=False)
vpd_rates.to_csv(TABLES / "vpd_deciles.csv", index=False)
plt.show()
        """),
        markdown("### 3. Biome-season stratification\n\nThe matrix is a coverage and pipeline check. It is not a real biome comparison because IGBP classes and continents are simulated."),
        code("""
biome_season = frame.pivot_table(index="igbp_class", columns="season", values="label", aggfunc="mean", observed=True) * 100
fig, axis = plt.subplots(figsize=(7.4, 4.3), constrained_layout=True)
image = axis.imshow(biome_season, cmap="YlOrBr", aspect="auto")
axis.set(title="Simulated detection rate by IGBP class and season", xlabel="Season", ylabel="IGBP natural-vegetation class")
axis.set_xticks(range(len(biome_season.columns)), biome_season.columns)
axis.set_yticks(range(len(biome_season.index)), biome_season.index)
fig.colorbar(image, ax=axis, label="Detection rate (%)")
fig.suptitle("Synthetic engineering fixture — not observational evidence", color=INK, fontsize=9)
fig.savefig(FIGURES / "biome_season_matrix.png", bbox_inches="tight")
biome_season.to_csv(TABLES / "biome_season_matrix.csv")
plt.show()
        """),
        markdown("### 4. Fit weighted logistic and XGBoost benchmark models\n\nThe logistic model is the interpretable benchmark. XGBoost uses histogram training, missing-value support, and early stopping. CPU is used for this small fixture; the global path uses CUDA."),
        code("""
features = [
    "temperature", "relative_humidity", "minimum_humidity", "wind_speed", "wind_gust",
    "precipitation_24h", "precipitation_7d", "vpd", "soil_moisture", "snow_depth",
    "ffmc", "dmc", "dc", "isi", "bui", "fwi", "elevation", "slope", "latitude",
    "doy_sin", "doy_cos", "forecast_lead", "vegetation_fraction",
]
train = frame[frame.split == "train"]
validation = frame[frame.split == "validation"]
calibration = frame[frame.split == "calibration"]
temporal = frame[frame.split == "temporal_test"]

logistic = make_pipeline(StandardScaler(), LogisticRegression(max_iter=1000, class_weight="balanced", random_state=SEED))
logistic.fit(train[features], train.label)

xgb = XGBClassifier(n_estimators=220, max_depth=5, learning_rate=.05, subsample=.8, colsample_bytree=.8, min_child_weight=6, reg_lambda=2, tree_method="hist", device="cpu", eval_metric="logloss", random_state=SEED, early_stopping_rounds=25)
xgb.fit(train[features], train.label, eval_set=[(validation[features], validation.label)], verbose=False)

raw_calibration = xgb.predict_proba(calibration[features])[:, 1]
isotonic = IsotonicRegression(out_of_bounds="clip").fit(raw_calibration, calibration.label)
temporal_raw = xgb.predict_proba(temporal[features])[:, 1]
temporal_probability = isotonic.predict(temporal_raw)
logistic_probability = logistic.predict_proba(temporal[features])[:, 1]
climatology_probability = np.full(len(temporal), train.label.mean())
        """),
        markdown("### 5. Weighted logistic coefficients\n\nStandardized coefficient direction is inspectable but remains a conditional association in a synthetic dataset."),
        code("""
coefficient_table = pd.DataFrame({"feature": features, "coefficient": logistic.named_steps["logisticregression"].coef_[0]}).sort_values("coefficient")
coefficient_table.to_csv(TABLES / "logistic_coefficients.csv", index=False)
shown = pd.concat([coefficient_table.head(7), coefficient_table.tail(7)])
fig, axis = plt.subplots(figsize=(7.5, 4.6), constrained_layout=True)
colors = [GOLD if value > 0 else "#A7A99F" for value in shown.coefficient]
axis.barh(shown.feature, shown.coefficient, color=colors, edgecolor=INK, linewidth=.4)
axis.axvline(0, color=INK, linewidth=.8)
axis.set(title="Weighted logistic standardized coefficients", xlabel="Coefficient (synthetic fixture)", ylabel="")
axis.grid(axis="x", color=GRID, linewidth=.5); axis.set_axisbelow(True)
fig.savefig(FIGURES / "logistic_coefficients.png", bbox_inches="tight")
plt.show()
        """),
        markdown("### 6. XGBoost ablation and test metrics\n\nAblation asks whether humidity/VPD inputs add predictive signal beyond the remaining synthetic features. Metrics are fixture QA only."),
        code("""
without_dryness = [feature for feature in features if feature not in {"relative_humidity", "minimum_humidity", "vpd"}]
ablated = XGBClassifier(n_estimators=160, max_depth=5, learning_rate=.06, subsample=.8, colsample_bytree=.8, tree_method="hist", device="cpu", eval_metric="logloss", random_state=SEED)
ablated.fit(train[without_dryness], train.label, verbose=False)
ablated_probability = ablated.predict_proba(temporal[without_dryness])[:, 1]

metrics = pd.DataFrame([
    {"model": "Climatology", "pr_auc": average_precision_score(temporal.label, climatology_probability), "roc_auc": .5, "brier": brier_score_loss(temporal.label, climatology_probability)},
    {"model": "Logistic", "pr_auc": average_precision_score(temporal.label, logistic_probability), "roc_auc": roc_auc_score(temporal.label, logistic_probability), "brier": brier_score_loss(temporal.label, logistic_probability)},
    {"model": "XGBoost calibrated", "pr_auc": average_precision_score(temporal.label, temporal_probability), "roc_auc": roc_auc_score(temporal.label, temporal_probability), "brier": brier_score_loss(temporal.label, temporal_probability)},
    {"model": "XGBoost without RH/VPD", "pr_auc": average_precision_score(temporal.label, ablated_probability), "roc_auc": roc_auc_score(temporal.label, ablated_probability), "brier": brier_score_loss(temporal.label, ablated_probability)},
])
metrics["brier_skill_vs_climatology"] = 1 - metrics.brier / metrics.loc[metrics.model == "Climatology", "brier"].iloc[0]
metrics.to_csv(TABLES / "fixture_model_metrics.csv", index=False)
metrics
        """),
        code("""
fig, axis = plt.subplots(figsize=(7.4, 3.7), constrained_layout=True)
axis.barh(metrics.model, metrics.pr_auc, color=["#A7A99F", GOLD, OLIVE, "#D4D5CC"], edgecolor=INK, linewidth=.5)
axis.set(title="Temporal-test PR-AUC by benchmark", xlabel="PR-AUC (synthetic fixture)", ylabel="")
axis.set_xlim(left=0); axis.grid(axis="x", color=GRID, linewidth=.5); axis.set_axisbelow(True)
fig.savefig(FIGURES / "fixture_model_comparison.png", bbox_inches="tight")
plt.show()
        """),
        markdown("### 7. SHAP and partial-dependence checks\n\nSHAP summarizes fitted predictive contribution. Partial dependence varies one modeled input while averaging over the fixture distribution. Both are model diagnostics, not causal effects."),
        code("""
sample = temporal[features].sample(min(500, len(temporal)), random_state=SEED)
explainer = shap.TreeExplainer(xgb)
shap_values = explainer.shap_values(sample)
importance = pd.DataFrame({"feature": features, "mean_abs_shap": np.abs(shap_values).mean(axis=0)}).sort_values("mean_abs_shap").tail(12)
importance.to_csv(TABLES / "shap_importance.csv", index=False)
fig, axis = plt.subplots(figsize=(7.5, 4.6), constrained_layout=True)
axis.barh(importance.feature, importance.mean_abs_shap, color=OLIVE, edgecolor=INK, linewidth=.4)
axis.set(title="Mean absolute SHAP contribution", xlabel="Mean |SHAP| (log-odds contribution)", ylabel="")
axis.grid(axis="x", color=GRID, linewidth=.5); axis.set_axisbelow(True)
fig.savefig(FIGURES / "shap_importance.png", bbox_inches="tight")
plt.show()
        """),
        code("""
fig, axes = plt.subplots(1, 2, figsize=(9.2, 3.6), constrained_layout=True)
PartialDependenceDisplay.from_estimator(xgb, sample, ["minimum_humidity", "vpd"], ax=axes, line_kw={"color": OLIVE, "linewidth": 2})
axes[0].set_title("Partial dependence: minimum RH")
axes[1].set_title("Partial dependence: VPD")
for axis in axes: axis.grid(color=GRID, linewidth=.5); axis.set_axisbelow(True)
fig.suptitle("Synthetic fixture model diagnostics — not causal effects", fontsize=10)
fig.savefig(FIGURES / "partial_dependence_humidity_vpd.png", bbox_inches="tight")
plt.show()
        """),
        markdown("### 8. Calibration and forecast-lead degradation\n\nThe reliability curve compares predicted and observed fixture rates. Lead-level metrics verify the reporting path; they do not validate a real forecast."),
        code("""
fraction_positive, mean_predicted = calibration_curve(temporal.label, temporal_probability, n_bins=8, strategy="quantile")
fig, axis = plt.subplots(figsize=(4.8, 4.4), constrained_layout=True)
axis.plot([0, 1], [0, 1], color=INK, linestyle="--", linewidth=1, label="Ideal")
axis.plot(mean_predicted, fraction_positive, color=OLIVE, marker="o", linewidth=2, label="Fixture XGBoost")
axis.set(title="Temporal-test reliability curve", xlabel="Mean predicted score fraction", ylabel="Observed detection rate", xlim=(0, max(.04, mean_predicted.max() * 1.1)), ylim=(0, max(.04, fraction_positive.max() * 1.1)))
axis.legend(frameon=False); axis.grid(color=GRID, linewidth=.5); axis.set_axisbelow(True)
fig.savefig(FIGURES / "reliability_curve.png", bbox_inches="tight")
plt.show()

lead_rows = []
for lead, group in temporal.assign(probability=temporal_probability).groupby("forecast_lead"):
    lead_rows.append({"lead": int(lead), "n": len(group), "events": int(group.label.sum()), "pr_auc": average_precision_score(group.label, group.probability), "brier": brier_score_loss(group.label, group.probability)})
lead_metrics = pd.DataFrame(lead_rows)
lead_metrics.to_csv(TABLES / "forecast_lead_metrics.csv", index=False)
lead_metrics
        """),
        code("""
fig, axis = plt.subplots(figsize=(6.8, 3.5), constrained_layout=True)
axis.plot(lead_metrics.lead, lead_metrics.pr_auc, color=OLIVE, marker="o", linewidth=2)
axis.set(title="PR-AUC by forecast lead", xlabel="Forecast lead (days)", ylabel="PR-AUC (synthetic fixture)", xticks=range(1, 8))
axis.grid(color=GRID, linewidth=.5); axis.set_axisbelow(True)
fig.savefig(FIGURES / "forecast_lead_degradation.png", bbox_inches="tight")
plt.show()
        """),
        markdown("""
## Takeaways

1. **Association:** the synthetic generator produces the intended relationship between lower humidity / higher VPD and higher event rates. This only confirms the analysis path.
2. **Prediction:** the notebook fits and compares climatology, weighted logistic, full XGBoost, and humidity/VPD ablation; exports diagnostics and calibration evidence reproducibly.
3. **Causality:** no analysis here identifies a causal humidity effect. Real-world confounding, ignition, fuels, season, weather history, and satellite observation processes remain.
4. **Release status:** because the evidence is synthetic, the probability release gate remains closed regardless of fixture metric values.
        """),
    ]
    nbf.write(notebook, NOTEBOOKS / "analysis_humidity_fire_risk.ipynb")


def main() -> None:
    NOTEBOOKS.mkdir(parents=True, exist_ok=True)
    build_colab()
    build_analysis()


if __name__ == "__main__":
    main()
