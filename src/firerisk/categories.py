"""Exact danger-score categories shared by CLI, report, and website."""

from __future__ import annotations

from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class DangerCategory:
    key: str
    label: str
    lower: float
    upper: float
    color: str
    icon: str


CATEGORIES = (
    DangerCategory("low", "Low", 0.0, 20.0, "#2E7D32", "●"),
    DangerCategory("moderate", "Moderate", 20.0, 40.0, "#A3B93A", "▲"),
    DangerCategory("elevated", "Elevated", 40.0, 60.0, "#F2C94C", "◆"),
    DangerCategory("high", "High", 60.0, 80.0, "#E76F51", "■"),
    DangerCategory("extreme", "Extreme", 80.0, 100.0, "#8B0000", "✦"),
)


def category_for_score(score: float) -> DangerCategory:
    """Return the category for a score using [0,20), ..., [80,100]."""
    if not 0.0 <= score <= 100.0:
        raise ValueError("danger score must be between 0 and 100 inclusive")
    for category in CATEGORIES[:-1]:
        if category.lower <= score < category.upper:
            return category
    return CATEGORIES[-1]


def categories_as_dicts() -> list[dict[str, object]]:
    return [asdict(category) for category in CATEGORIES]
