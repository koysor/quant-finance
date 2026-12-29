"""The check of simulated Wiener paths against theory."""

import numpy as np
import pytest
from scipy.stats import norm

from quant_finance.stochastic.paths import wiener_sample_is_consistent


def exact_sample(n, T):
    """Evenly spaced quantiles of N(0, T), so no random chance is involved."""
    return np.sqrt(T) * norm.ppf((np.arange(n) + 0.5) / n)


@pytest.mark.parametrize("T", [0.1, 1.0, 5.0])
def test_accepts_values_with_the_right_distribution(T):
    assert wiener_sample_is_consistent(exact_sample(500, T), T) is True


@pytest.mark.parametrize("n", [1, 2, 29])
def test_gives_no_verdict_on_too_few_paths(n):
    assert wiener_sample_is_consistent(exact_sample(n, 0.1), 0.1) is None


def test_rejects_the_wrong_variance():
    assert wiener_sample_is_consistent(1.3 * exact_sample(500, 1.0), 1.0) is False


def test_rejects_a_shifted_mean():
    assert wiener_sample_is_consistent(exact_sample(500, 1.0) + 0.2, 1.0) is False
