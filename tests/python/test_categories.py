import pytest

from firerisk.categories import category_for_score


@pytest.mark.parametrize(
    ("score", "expected"),
    [(0, "Low"), (19.999, "Low"), (20, "Moderate"), (39.999, "Moderate"), (40, "Elevated"), (60, "High"), (80, "Extreme"), (100, "Extreme")],
)
def test_exact_category_boundaries(score, expected):
    assert category_for_score(score).label == expected


@pytest.mark.parametrize("score", [-0.01, 100.01])
def test_category_rejects_out_of_range(score):
    with pytest.raises(ValueError):
        category_for_score(score)
