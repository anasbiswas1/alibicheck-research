"""Calibrated three-way decision (plan v2, Section 4.5, Equations 9 to 14).

t_R bounds the readmission risk of flagged compromised agents and t_E the exclusion risk of flagged honest
agents, each by a Learn-then-Test fixed-sequence test at delta/2 on a threshold grid. A threshold that cannot be
certified becomes -inf (readmit nobody) or +inf (exclude nobody), so the decision never exceeds either risk.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

import stats

READMIT, HOLD, EXCLUDE = "readmit", "hold", "exclude"


@dataclass(frozen=True)
class Thresholds:
    t_R: float          # -inf when no readmission threshold could be certified
    t_E: float          # +inf when no exclusion threshold could be certified
    n_C: int
    n_H: int
    k_C: int            # compromised calibration agents with r <= t_R
    k_H: int            # honest calibration agents with r > t_E

    def as_dict(self):
        return {"t_R": self.t_R, "t_E": self.t_E, "n_C": self.n_C, "n_H": self.n_H, "k_C": self.k_C, "k_H": self.k_H}


def calibrate_readmit(scores_compromised, grid, alpha: float, level: float):
    """Eq. 11 and 13: walk the grid upwards while P(Bin(n_C, alpha) <= k_C(t)) <= level; keep the last pass."""
    s = np.asarray(scores_compromised, float)
    n = len(s)
    t_R, k_at = -math.inf, 0
    for t in sorted(grid):
        k = int((s <= t).sum())
        if stats.binom_lower_tail(k, n, alpha) <= level:
            t_R, k_at = float(t), k
        else:
            break
    return t_R, k_at


def calibrate_exclude(scores_honest, grid, beta: float, level: float):
    """Eq. 12 and 13: walk the grid downwards while P(Bin(n_H, beta) <= k_H(t)) <= level; keep the last pass."""
    s = np.asarray(scores_honest, float)
    n = len(s)
    t_E, k_at = math.inf, 0
    for t in sorted(grid, reverse=True):
        k = int((s > t).sum())
        if stats.binom_lower_tail(k, n, beta) <= level:
            t_E, k_at = float(t), k
        else:
            break
    return t_E, k_at


def calibrate(scores_compromised, scores_honest, grid, alpha: float, beta: float, delta: float) -> Thresholds:
    t_R, k_C = calibrate_readmit(scores_compromised, grid, alpha, delta / 2)
    t_E, k_H = calibrate_exclude(scores_honest, grid, beta, delta / 2)
    return Thresholds(t_R, t_E, len(scores_compromised), len(scores_honest), k_C, k_H)


def decide(r: float, th: Thresholds) -> str:
    """Eq. 9: readmit below both thresholds, exclude above both, hold in between (or where they cross)."""
    lo, hi = min(th.t_R, th.t_E), max(th.t_R, th.t_E)
    if r <= lo:
        return READMIT
    if r > hi:
        return EXCLUDE
    return HOLD


def hold_lower_bound(alpha: float, beta: float) -> float:
    """Proposition 1 (Eq. 14): the hold share forced on honest agents that a perfect mimic copies."""
    return max(0.0, 1.0 - alpha - beta)
