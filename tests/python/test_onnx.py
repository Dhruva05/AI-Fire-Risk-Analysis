import math
from pathlib import Path

import numpy as np
import onnxruntime as ort


def test_fixture_onnx_matches_documented_linear_score():
    model = Path("artifacts/global-v1-research-fixture/model.onnx")
    session = ort.InferenceSession(str(model), providers=["CPUExecutionProvider"])
    features = np.zeros((1, 23), dtype=np.float32)
    features[0, 2] = 18.0  # minimum humidity
    features[0, 3] = 28.0  # wind
    features[0, 5] = 0.0   # rain
    features[0, 7] = 3.4   # vpd
    features[0, 9] = 0.0   # snow
    features[0, 15] = 35.0 # fwi
    actual = float(session.run(None, {"features": features})[0][0, 0])
    linear = -1.2 - 0.018 * 18 + 0.018 * 28 + 0.55 * 3.4 + 0.075 * 35
    expected = 1 / (1 + math.exp(-linear))
    assert actual == pytest_approx(expected, 1e-6)


def pytest_approx(value, tolerance):
    class Approx:
        def __eq__(self, other):
            return abs(other - value) <= tolerance
    return Approx()
