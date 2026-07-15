import pandas as pd

from firerisk.data import assign_spatial_holdout, split_name, validate_label_rows


def test_split_contract_and_spatial_precedence():
    assert split_name(2018, False) == "train"
    assert split_name(2022, False) == "validation"
    assert split_name(2023, False) == "calibration"
    assert split_name(2024, False) == "temporal_test"
    assert split_name(2018, True) == "spatial_test"
    assert assign_spatial_holdout("832830fffffffff") == assign_spatial_holdout("832830fffffffff")


def test_label_quality_checks_duplicates_masks_and_classes():
    good = pd.DataFrame({
        "cell_id": ["a"], "local_date": ["2024-01-01"], "label": [1],
        "vegetation_fraction": [0.4], "igbp_class": [5],
    })
    assert validate_label_rows(good) == []
    bad = pd.concat([good, good], ignore_index=True)
    bad.loc[1, "vegetation_fraction"] = 0.2
    bad.loc[1, "igbp_class"] = 13
    issues = validate_label_rows(bad)
    assert "duplicate H3 cell/local-day rows" in issues
    assert any("30%" in issue for issue in issues)
    assert any("IGBP" in issue for issue in issues)
