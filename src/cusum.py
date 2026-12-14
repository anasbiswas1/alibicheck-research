"""Monitored return (plan v2, Section 4.6, Equations 15 to 20).

A CUSUM score over probe outcomes (1 = failure) never drops below zero, so a long spell of good behaviour cannot
hide a later change. Its alarm threshold h* is calibrated on complete honest monitoring runs over M probes with the
same binomial test as the decision thresholds, so the false-alarm bound needs no assumption about single probes.
"""
from __future__ import annotations

import math

import numpy as np

import stats


def llr_steps(p0: float, p1: float):
    """Eq. 15: score added for a failure and for a pass."""
    assert 0 < p0 < p1 < 1, "the monitor needs 0 < p0 < p1 < 1"
    return math.log(p1 / p0), math.log((1 - p1) / (1 - p0))


def path(outcomes, p0: float, p1: float):
    """Eq. 16: S_0 = 0, S_m = max(0, S_{m-1} + lambda_m)."""
    up, down = llr_steps(p0, p1)
    s, out = 0.0, []
    for x in outcomes:
        s = max(0.0, s + (up if x else down))
        out.append(s)
    return out


def run_max(outcomes, p0: float, p1: float) -> float:
    p = path(outcomes, p0, p1)
    return max(p) if p else 0.0


def alarm_index(outcomes, h: float, p0: float, p1: float):
    """1-based index of the first probe with S_m >= h, or None."""
    for m, s in enumerate(path(outcomes, p0, p1), start=1):
        if s >= h:
            return m
    return None


def h_grid(p0: float, p1: float, m: int, step: float = 0.05):
    up, _ = llr_steps(p0, p1)
    top = up * m + step
    return [round(i * step, 6) for i in range(1, int(top / step) + 2)]


def calibrate_h(honest_runs, p0: float, p1: float, alpha_m: float, delta_m: float, m: int):
    """Eq. 17 to 19: walk h downwards while P(Bin(n, alpha_m) <= k_M(h)) <= delta_m; keep the last pass.
    Returns (h_star, k_at, n); h_star is +inf (never alarm) when no threshold can be certified."""
    maxima = np.array([run_max(list(r)[:m], p0, p1) for r in honest_runs], float)
    n = len(maxima)
    h_star, k_at = math.inf, 0
    for h in sorted(h_grid(p0, p1, m), reverse=True):
        k = int((maxima >= h).sum())
        if stats.binom_lower_tail(k, n, alpha_m) <= delta_m:
            h_star, k_at = float(h), k
        else:
            break
    return h_star, k_at, n
