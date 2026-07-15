"""Stable command-line interface."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

from .data import create_fixture
from .engine import build_prediction
from .openmeteo import GeocodingCandidate, UpstreamError, geocode


def parser() -> argparse.ArgumentParser:
    root = argparse.ArgumentParser(prog="firerisk", description="Global Wildland Fire Risk Explorer research CLI")
    commands = root.add_subparsers(dest="command", required=True)
    predict = commands.add_parser("predict", help="Resolve a location and build a seven-day research risk result")
    location = predict.add_mutually_exclusive_group(required=True)
    location.add_argument("--location")
    location.add_argument("--latitude", type=float)
    predict.add_argument("--longitude", type=float)
    predict.add_argument("--days", type=int, default=7, choices=range(1, 8))
    predict.add_argument("--json", action="store_true", dest="as_json")
    predict.add_argument("--candidate", type=int, help="1-based candidate index for an ambiguous query")

    fixture = commands.add_parser("prepare-fixture", help="Create deterministic synthetic engineering data")
    fixture.add_argument("--output", default="data/fixtures/global_fixture.csv")
    fixture.add_argument("--rows", type=int, default=12000)

    training = commands.add_parser("train", help="Train baselines, XGBoost, calibrator, and export artifacts")
    training.add_argument("--config", required=True)
    training.add_argument("--device", choices=["cpu", "cuda"], default="cpu")

    evaluation = commands.add_parser("evaluate", help="Print saved evaluation metrics")
    evaluation.add_argument("--run", required=True)

    commands.add_parser("report", help="Compile the LaTeX technical report")
    return root


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    if args.command == "predict":
        try:
            candidate = _resolve_candidate(args)
        except UpstreamError as exc:
            print(f"Location service unavailable: {exc}", file=sys.stderr)
            return 3
        if candidate is None:
            return 2
        try:
            result = build_prediction(candidate, args.days)
        except UpstreamError as exc:
            print(f"Forecast service unavailable: {exc}", file=sys.stderr)
            return 3
        except ValueError as exc:
            print(f"Prediction input is unsupported: {exc}", file=sys.stderr)
            return 2
        if args.as_json:
            print(json.dumps(result.to_dict(), indent=2))
        else:
            _print_human(result.to_dict())
        return 0
    if args.command == "prepare-fixture":
        print(create_fixture(args.output, rows=args.rows))
        return 0
    if args.command == "train":
        from .training import train

        artifacts = train(args.config, args.device)
        print(json.dumps({"run": str(artifacts.run_dir), "metrics": artifacts.metrics}, indent=2))
        return 0
    if args.command == "evaluate":
        from .training import evaluate

        print(json.dumps(evaluate(args.run), indent=2))
        return 0
    if args.command == "report":
        root = Path(__file__).resolve().parents[2]
        compiler = Path("/Users/dhruvashekdar/.codex/plugins/cache/openai-bundled/latex/0.2.4/scripts/compile_latex.py")
        command = [sys.executable, str(compiler), str(root / "report/main.tex"), "--output-directory", str(root / "output/pdf")]
        return subprocess.call(command)
    return 1


def _resolve_candidate(args: argparse.Namespace) -> GeocodingCandidate | None:
    if args.latitude is not None:
        if args.longitude is None:
            raise SystemExit("--longitude is required with --latitude")
        return GeocodingCandidate(
            name=f"{args.latitude:.4f}, {args.longitude:.4f}",
            latitude=args.latitude,
            longitude=args.longitude,
            timezone="auto",
            country_code=None,
            admin1=None,
            country=None,
        )
    candidates = geocode(args.location)
    if not candidates:
        print(f"No location found for {args.location!r}.", file=sys.stderr)
        return None
    if args.candidate:
        if args.candidate < 1 or args.candidate > len(candidates):
            print("Candidate index is out of range.", file=sys.stderr)
            return None
        return candidates[args.candidate - 1]
    if _is_ambiguous(args.location, candidates):
        print("Ambiguous location. Re-run with --candidate N:", file=sys.stderr)
        for index, item in enumerate(candidates, start=1):
            print(f"  {index}. {item.display_name} ({item.latitude:.4f}, {item.longitude:.4f})", file=sys.stderr)
        return None
    return candidates[0]


def _is_ambiguous(query: str, candidates: list[GeocodingCandidate]) -> bool:
    if len(candidates) <= 1:
        return False
    normalized = query.strip().casefold()
    if "," in normalized:
        return False
    matching_names = [item for item in candidates if item.name.casefold() == normalized]
    return len(matching_names) > 1


def _print_human(result: dict[str, object]) -> None:
    location = result["location"]
    assert isinstance(location, dict)
    print(f"Location: {location['name']}")
    print(f"Coordinates: {location['latitude']}, {location['longitude']} | Timezone: {location['timezone']}")
    print(f"H3 r5 cell: {result['cellId']} | Model: {result['modelVersion']} ({result['modelMode']})")
    print(f"Data timestamp: {result['dataTimestamp']}")
    print(f"Probability: unavailable until archive-backed calibration passes")
    print(f"Danger score: {result['scoreDefinition']}")
    print()
    for day in result["days"]:
        category = day["dangerCategory"]
        print(f"{day['date']}  {day['dangerScore']:5.1f}  {category['icon']} {category['label']:<8}  probability unavailable")
    print()
    for warning in result["warnings"]:
        print(f"WARNING: {warning}")


if __name__ == "__main__":
    raise SystemExit(main())
