"""Exact binomial tools, intervals and the AUC used by the gates and claims (plan v2, Sections 4.5, 5.7 and 6)."""
from __future__ import annotations

import math
import random

import numpy as np
from scipy import stats as st


def binom_lower_tail(k: int, n: int, p: float) -> float:
    """P(Bin(n, p) <= k): the p-value for 'the risk is at most p' when k bad events are seen in n (Eq. 11, 12, 18)."""
    if n <= 0:
        return 1.0
    return float(st.binom.cdf(k, n, p))


def max_certified_count(n: int, p: float, level: float) -> int:
    """Largest k with P(Bin(n, p) <= k) <= level; -1 when even zero events cannot certify."""
    if n <= 0:
        return -1
    k = int(st.binom.ppf(level, n, p))
    while k >= 0 and binom_lower_tail(k, n, p) > level:
        k -= 1
    while binom_lower_tail(k + 1, n, p) <= level:
        k += 1
    return k


def cp_interval(x: int, n: int, conf: float = 0.95):
    """Two-sided exact (Clopper-Pearson) interval for a binomial rate."""
    if n == 0:
        return (float("nan"), float("nan"))
    a = 1 - conf
    lo = 0.0 if x == 0 else float(st.beta.ppf(a / 2, x, n - x + 1))
    hi = 1.0 if x == n else float(st.beta.ppf(1 - a / 2, x + 1, n - x))
    return (lo, hi)


def cp_lower(x: int, n: int, conf: float = 0.975) -> float:
    """One-sided exact lower limit (claim C2 uses conf = 0.975)."""
    if n == 0 or x == 0:
        return 0.0
    return float(st.beta.ppf(1 - conf, x, n - x + 1))


def cp_upper(x: int, n: int, conf: float = 0.975) -> float:
    if n == 0 or x >= n:
        return 1.0
    return float(st.beta.ppf(conf, x + 1, n - x))


def auc(pos, neg) -> float:
    """Probability that a random positive scores above a random negative (ties count one half)."""
    pos, neg = np.asarray(pos, float), np.asarray(neg, float)
    if len(pos) == 0 or len(neg) == 0:
        return float("nan")
    allv = np.concatenate([pos, neg])
    ranks = st.rankdata(allv)
    r_pos = ranks[: len(pos)].sum()
    return float((r_pos - len(pos) * (len(pos) + 1) / 2) / (len(pos) * len(neg)))


def paired_bootstrap_diff(a, b, reps: int = 10000, seed: int = 0, conf: float = 0.95):
    """Mean of a minus mean of b over the same units, with a percentile bootstrap interval over units."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    assert a.shape == b.shape and a.ndim == 1
    n = len(a)
    if n == 0:
        return (float("nan"), float("nan"), float("nan"))
    d = a - b
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, n, size=(reps, n))
    boots = d[idx].mean(axis=1)
    lo, hi = np.quantile(boots, [(1 - conf) / 2, 1 - (1 - conf) / 2])
    return (float(d.mean()), float(lo), float(hi))


def hoeffding_lower_tail_holds(k: int, ps) -> bool:
    """Hoeffding (1956): for independent Bernoulli(p_i) with mean m = sum p_i, P(S <= k) <= P(Bin(n, m/n) <= k)
    whenever k <= m - 1. Returns whether that condition holds for this k (used to state when the mixed-stratum
    binomial p-value is valid and cautious)."""
    return k <= sum(ps) - 1


def poisson_binomial_cdf(k: int, ps) -> float:
    """Exact P(S <= k) for a sum of independent Bernoulli(p_i), by dynamic programming (used in the tests)."""
    dist = np.zeros(len(ps) + 1)
    dist[0] = 1.0
    for p in ps:
        dist[1:] = dist[1:] * (1 - p) + dist[:-1] * p
        dist[0] *= (1 - p)
    return float(dist[: k + 1].sum())
