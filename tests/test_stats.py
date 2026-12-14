import numpy as np
from scipy import stats as st

import stats


def test_certified_counts():
    assert stats.max_certified_count(200, 0.10, 0.05) == 12
    assert stats.max_certified_count(150, 0.10, 0.05) == 8
    assert stats.max_certified_count(300, 0.10, 0.05) == 21
    assert abs(stats.binom_lower_tail(12, 200, 0.10) - 0.0320465) < 1e-6
    assert abs(stats.binom_lower_tail(13, 200, 0.10) - 0.0565620) < 1e-6


def test_clopper_pearson():
    for x, n in [(0, 50), (3, 50), (25, 50), (50, 50), (12, 200)]:
        lo, hi = stats.cp_interval(x, n)
        assert 0 <= lo <= x / n <= hi <= 1
        assert stats.cp_lower(x, n) <= x / n <= stats.cp_upper(x, n)


def test_auc():
    assert stats.auc([2, 3], [0, 1]) == 1.0
    assert stats.auc([0, 1], [2, 3]) == 0.0
    assert stats.auc([1, 1], [1, 1]) == 0.5


def test_hoeffding_mixture_is_cautious():
    rng = np.random.default_rng(0)
    for _ in range(50):
        ps = list(rng.uniform(0.0, 0.4, 50)) + list(rng.uniform(0.0, 0.2, 150))
        mean = sum(ps)
        for k in range(0, int(mean)):
            if stats.hoeffding_lower_tail_holds(k, ps):
                exact = stats.poisson_binomial_cdf(k, ps)
                assert exact <= st.binom.cdf(k, len(ps), mean / len(ps)) + 1e-12


def test_paired_bootstrap():
    d, lo, hi = stats.paired_bootstrap_diff([1, 1, 1, 0], [0, 0, 1, 0], reps=2000)
    assert abs(d - 0.5) < 1e-12 and lo <= d <= hi
