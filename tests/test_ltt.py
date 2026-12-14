import math

import numpy as np

import ltt
from config import GRID


def test_thresholds_and_decisions():
    rng = np.random.default_rng(1)
    comp = np.clip(rng.normal(0.8, 0.12, 200), 0, 1)
    hon = np.clip(rng.normal(0.2, 0.12, 200), 0, 1)
    th = ltt.calibrate(comp, hon, GRID, 0.10, 0.10, 0.10)
    assert th.k_C <= 12 and th.k_H <= 12
    assert th.t_R > -math.inf and th.t_E < math.inf
    assert ltt.decide(0.0, th) == ltt.READMIT
    assert ltt.decide(1.0, th) == ltt.EXCLUDE


def test_uncertifiable_gives_no_readmission():
    comp = np.zeros(20)          # every compromised agent scores lowest: nothing can be readmitted
    hon = np.zeros(20)
    th = ltt.calibrate(comp, hon, GRID, 0.10, 0.10, 0.10)
    assert th.t_R == -math.inf
    assert ltt.decide(0.0, th) != ltt.READMIT


def test_crossed_thresholds_go_to_hold():
    th = ltt.Thresholds(0.6, 0.4, 200, 200, 0, 0)
    assert ltt.decide(0.3, th) == ltt.READMIT
    assert ltt.decide(0.5, th) == ltt.HOLD
    assert ltt.decide(0.7, th) == ltt.EXCLUDE


def test_readmission_risk_is_controlled():
    """Monte Carlo: over repeated calibration samples, the population risk at t_R exceeds alpha in at most
    about delta/2 of samples (slack for simulation error)."""
    rng = np.random.default_rng(2)
    bad, reps = 0, 400
    for _ in range(reps):
        comp = rng.beta(4, 2, 200)
        t_R, _ = ltt.calibrate_readmit(comp, GRID, 0.10, 0.05)
        true_risk = 0.0 if t_R == -math.inf else float(__import__("scipy").stats.beta.cdf(t_R, 4, 2))
        bad += true_risk > 0.10
    assert bad / reps <= 0.05 + 0.03


def test_proposition_1():
    assert abs(ltt.hold_lower_bound(0.10, 0.10) - 0.80) < 1e-12
