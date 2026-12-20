"""Design arithmetic: reliability of a dyad's synchrony score, and what it does to power.

These are planning approximations under stated assumptions: independent normal
within-dyad fluctuations, constant residual variance, an exposure independent
of synchrony, and the mean-structure analysis (not the joint likelihood).
`syncstress run` compares them with simulation in results/design_grid.json.

One definition of reliability is used for every power calculation in this
project: `score_reliability`, the reliability of the precision-weighted
(empirical-Bayes) score that the mean-structure analysis uses. The reliability
of the raw per-dyad OLS slope, `slope_reliability`, is lower at short recordings
and is reported only to describe the simple baseline.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
from scipy import stats


def slope_sampling_variance(n_epochs: int, mother_within_sd: float, infant_resid_sd: float) -> float:
    """Expected sampling variance of one dyad's OLS synchrony slope.

    The centered, detrended mother series has sum of squares sd^2 * chi2(T-2),
    and E[1/chi2(k)] = 1/(k-2), so the expected variance is resid^2 / (sd^2 (T-4)).
    """
    if n_epochs <= 4:
        return float("inf")
    return infant_resid_sd**2 / (mother_within_sd**2 * (n_epochs - 4))


def slope_reliability(n_epochs: int, sync_sd: float, mother_within_sd: float, infant_resid_sd: float) -> float:
    """Share of between-dyad variance in OLS synchrony slopes that is true variance."""
    noise = slope_sampling_variance(n_epochs, mother_within_sd, infant_resid_sd)
    return sync_sd**2 / (sync_sd**2 + noise)


SIMPSON_STEPS = 2000


def score_reliability(n_epochs: float, sync_sd: float, mother_within_sd: float, infant_resid_sd: float) -> float:
    """Reliability of the precision-weighted (empirical-Bayes) synchrony score.

    The expectation of tau^2 / (tau^2 + resid^2 / SSx) over SSx = sd^2 * chi2(T-2),
    the sum of squares of the centred, detrended mother series. Computed by
    Simpson's rule on a fixed grid so that calc.js can reproduce it exactly.

    This is the reliability of a score from which each dyad's time trend has been
    removed exactly. The fitted multilevel model pools the time slope across
    dyads instead, which keeps a little more information when recordings are
    short. An independent reviewer's integration under the generator's time-slope
    variance gave 0.119 against this formula's 0.114 at 12 epochs, and no
    difference at 120. The formula is therefore slightly conservative for short
    recordings and is a planning approximation, not the fitted model's reliability.
    """
    k = n_epochs - 2
    if k <= 2:
        return 0.0
    c = infant_resid_sd**2 / mother_within_sd**2
    upper = k + 10 * math.sqrt(2 * k) + 40
    q = np.linspace(0.0, upper, SIMPSON_STEPS + 1)
    with np.errstate(divide="ignore"):
        log_density = (k / 2 - 1) * np.log(q) - q / 2 - (k / 2) * math.log(2) - math.lgamma(k / 2)
    values = np.exp(log_density) * sync_sd**2 * q / (sync_sd**2 * q + c)
    values[0] = 0.0
    weights = np.full(SIMPSON_STEPS + 1, 2.0)
    weights[1::2] = 4.0
    weights[0] = weights[-1] = 1.0
    return float((weights * values).sum() * (upper / SIMPSON_STEPS) / 3)


EPOCH_SEARCH_CAP = 2_000_000


def epochs_for_reliability(target: float, sync_sd: float, mother_within_sd: float, infant_resid_sd: float) -> int | None:
    """Smallest whole number of epochs whose score reliability reaches the target. None if no number up to the cap does."""
    reaches = lambda T: score_reliability(T, sync_sd, mother_within_sd, infant_resid_sd) >= target  # noqa: E731
    hi = 8
    while not reaches(hi):
        if hi >= EPOCH_SEARCH_CAP:
            return None
        hi = min(hi * 2, EPOCH_SEARCH_CAP)
    lo = hi // 2
    while hi - lo > 1:
        mid = (lo + hi) // 2
        lo, hi = (lo, mid) if reaches(mid) else (mid, hi)
    return hi


def interaction_se(n_outcome: int, reliability: float, other_r2: float = 0.0) -> float:
    """Approximate SE of the standardized interaction per SD of TRUE synchrony.

    With independent standardized D and synchrony score, Var(D * score) equals the
    reliability, so SE ~ sqrt((1 - R^2) / (n * reliability)).

    This is the small-effect form. It leaves out two terms that grow with the square
    of the interaction: the extra residual variance the unmeasured part of synchrony
    carries when the interaction is not zero, and the sampling error of the
    first-stage synchrony model. Both vanish at zero and are negligible at the
    proposed design. An independent reviewer derived them and measured their size:
    for an interaction of -0.15 at 800 dyads and 120 epochs the formula gives
    0.0517 against 0.0519. For -0.50 at the published design it gives 0.27 against
    0.36, so power computed from it there is too high: 45%, against a simulated 33%
    with the HC3 error and 17% with the error the estimator reports, among cohorts
    with an estimate (results, section 9).
    Do not use it for large effects at low reliability. The simulation is the check.
    """
    return float(np.sqrt((1 - other_r2) / (n_outcome * reliability)))


def power(effect: float, se: float, alpha: float = 0.05) -> float:
    z = stats.norm.ppf(1 - alpha / 2)
    ncp = abs(effect) / se
    return float(stats.norm.sf(z - ncp) + stats.norm.cdf(-z - ncp))


def n_for_power(effect: float, reliability: float, target: float = 0.8, alpha: float = 0.05, other_r2: float = 0.0) -> int:
    """Dyads WITH the outcome needed for the target power. Enrol more to allow for loss to follow-up."""
    z = stats.norm.ppf(1 - alpha / 2) + stats.norm.ppf(target)
    return int(np.ceil((z / abs(effect)) ** 2 * (1 - other_r2) / reliability))


@dataclass(frozen=True)
class Retrodesign:
    power: float
    wrong_sign: float  # P(estimate has the wrong sign | significant), Type S
    exaggeration: float  # E|estimate| / |true| given significant, Type M


def retrodesign(true_effect: float, se: float, alpha: float = 0.05) -> Retrodesign:
    """Gelman and Carlin (2014) design analysis for a normally distributed estimate."""
    z = stats.norm.ppf(1 - alpha / 2)
    lam = abs(true_effect) / se
    p_hi = stats.norm.sf(z - lam)
    p_lo = stats.norm.cdf(-z - lam)
    pw = p_hi + p_lo
    # E|X| over the two significant tails for X ~ N(lam, 1), in SE units
    upper = lam * p_hi + stats.norm.pdf(z - lam)
    lower = -lam * p_lo + stats.norm.pdf(-z - lam)
    return Retrodesign(power=float(pw), wrong_sign=float(p_lo / pw), exaggeration=float((upper + lower) / pw / lam))
