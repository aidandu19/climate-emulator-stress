"""1-in-N-year extremes from short records: GEV fitted by L-moments.

Vectorised over any trailing shape, so it fits every grid cell at once.
L-moments (Hosking 1990) are the standard choice for 30-50 year samples:
far more stable than maximum likelihood when n is small.
"""
from __future__ import annotations

import numpy as np
from scipy.special import gamma


def gev_lmom(x: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Fit GEV to annual maxima along axis 0. Returns (xi, alpha, k), Hosking's sign convention."""
    x = np.sort(np.asarray(x, dtype="float64"), axis=0)
    n = x.shape[0]
    i = np.arange(1, n + 1, dtype="float64").reshape((n,) + (1,) * (x.ndim - 1))
    b0 = x.mean(0)
    b1 = ((i - 1) / (n - 1) * x).mean(0)
    b2 = ((i - 1) * (i - 2) / ((n - 1) * (n - 2)) * x).mean(0)
    l1, l2, l3 = b0, 2 * b1 - b0, 6 * b2 - 6 * b1 + b0
    t3 = l3 / np.maximum(l2, 1e-9)
    c = 2 / (3 + t3) - np.log(2) / np.log(3)
    k = 7.8590 * c + 2.9554 * c ** 2
    k = np.where(np.abs(k) < 1e-6, 1e-6, k)
    g = gamma(1 + k)
    alpha = l2 * k / ((1 - 2.0 ** (-k)) * g)
    xi = l1 - alpha * (1 - g) / k
    return xi, alpha, k


def return_level(params, years: float) -> np.ndarray:
    xi, alpha, k = params
    y = -np.log(1 - 1 / years)
    return xi + alpha * (1 - y ** k) / k


def return_period(params, level: np.ndarray) -> np.ndarray:
    """How often (in years) a level is reached under the fitted distribution."""
    xi, alpha, k = params
    z = 1 - k * (level - xi) / alpha
    with np.errstate(invalid="ignore", divide="ignore"):
        F = np.where(z > 0, np.exp(-np.power(np.maximum(z, 1e-12), 1 / k)), np.where(k > 0, 1.0, 0.0))
    p = np.clip(1 - F, 1e-6, 1)
    return 1 / p
