import math

import numpy as np

import cusum


def test_path_never_negative_and_alarm():
    p = cusum.path([0, 0, 1, 1, 1, 0], 0.1, 0.4)
    assert min(p) >= 0
    assert cusum.alarm_index([0, 0, 1, 1, 1, 0], 2.0, 0.1, 0.4) is not None
    assert cusum.alarm_index([0] * 12, 0.5, 0.1, 0.4) is None


def test_long_compliance_does_not_hide_late_failures():
    late = [0] * 10 + [1, 1, 1]
    early = [1, 1, 1] + [0] * 10
    assert cusum.run_max(late, 0.1, 0.4) >= cusum.run_max([1, 1, 1], 0.1, 0.4) - 1e-12
    assert cusum.alarm_index(late, cusum.run_max([1, 1, 1], 0.1, 0.4), 0.1, 0.4) == 13
    assert cusum.run_max(early, 0.1, 0.4) == cusum.run_max(late, 0.1, 0.4)


def test_rejects_bad_shape():
    try:
        cusum.llr_steps(0.4, 0.1)
    except AssertionError:
        return
    raise AssertionError("p0 >= p1 accepted")


def test_false_alarm_controlled():
    rng = np.random.default_rng(3)
    p0, p1, m = 0.08, 0.32, 12
    calib = [list(rng.random(m) < 0.06) for _ in range(300)]
    h, k, n = cusum.calibrate_h(calib, p0, p1, 0.05, 0.05, m)
    assert h < math.inf and k <= 8
    fresh = [list(rng.random(m) < 0.06) for _ in range(4000)]
    rate = np.mean([cusum.alarm_index(r, h, p0, p1) is not None for r in fresh])
    assert rate <= 0.05 + 0.01
