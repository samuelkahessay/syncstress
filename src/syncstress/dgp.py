"""Synthetic data generator for the synchrony stress test.

Everything produced here is SYNTHETIC. No cohort data is read anywhere in this
package. Default level-1 values are calibrated to summary statistics printed in
Lan et al. (2024), Table 1 and Table 2 (see evidence/claims.json, C-LAN-*), so the
simulated design has the same shape as the published one: 166 dyads, twelve 15-s
RSA epochs each, 31% outcome attrition.

It is an idealized version of that design. The paper reports maternal symptoms
for 149 of the 166 dyads and incomplete RSA for 41, handled by full-information
ML. Here every dyad has the exposure and, unless a scenario says otherwise, all
twelve epochs. The simulated design therefore carries at least as much
information as the published one, which favours the published analysis.

Structure
---------
Level 2 (one row per dyad), all latent variables on a unit-variance scale:

    A   family adversity shared by both parents      (unmeasured)
    G   maternal heritable liability                 (unmeasured)
    N   infant negative affectivity                  (measured with error)
    D   maternal depressive symptoms at T1           (measured with error)
    P   paternal depressive symptoms                 (negative-control exposure)
    S   true dyad-level RSA synchrony                (never observed directly)
    R   infant's own mean RSA level                  (observed as the series mean)
    K   infant reactivity to the shared task course  (unmeasured)
    U   a moderator of the D effect that has nothing to do with physiology (unmeasured)
    L   child internalizing at T2                    (reported by mother or observer)

    L = b_D*D + b_S*S + b_DS*D*S + b_DR*D*R + b_DK*D*K + b_DU*D*U + b_N*N + b_NN*(N^2-1) + b_G*G + b_A*A + e

Level 1 (epochs within dyad): infant RSA follows the mother's within-person RSA
fluctuation with dyad-specific slope beta_j = sync_mean + sync_sd * S_j. An optional
task time course shared by every dyad enters both series; the infant's share is
scaled by 1 + task_reactivity_sd * K_j. That produces "synchrony" with any mother.
"""
from __future__ import annotations

import copy
from dataclasses import dataclass, replace
from functools import lru_cache

import numpy as np

EPDS_MEAN, EPDS_SD = 7.45, 4.48
CBCL_MEAN, CBCL_SD = 9.84, 6.14
# Poisson-lognormal with the published CBCL mean and SD:
# m = exp(mu + s^2/2) = 9.84 and m + m^2 (exp(s^2) - 1) = 6.14^2.
_COUNT_LOG_SD = float(np.sqrt(np.log1p((CBCL_SD**2 - CBCL_MEAN) / CBCL_MEAN**2)))
_COUNT_LOG_MEAN = float(np.log(CBCL_MEAN) - _COUNT_LOG_SD**2 / 2)
CBCL_MAX = 50  # 25 items scored 0-2


@dataclass(frozen=True)
class Params:
    # design
    n_dyads: int = 166
    n_epochs: int = 12
    # level 1, natural-log RSA units
    sync_mean: float = 0.04
    sync_sd: float = 0.09
    mother_within_sd: float = 0.70
    infant_resid_sd: float = 0.55
    mother_between_sd: float = 0.81
    infant_between_sd: float = 0.65
    time_slope_sd: float = 0.045
    ar1: float = 0.0
    shared_task_sd: float = 0.0
    mother_var_dep_slope: float = 0.0  # log within-SD of mother RSA per SD of D
    # level 2 structural coefficients, standardized
    effect_dep: float = 0.0
    effect_sync: float = 0.0
    effect_interaction: float = 0.0
    effect_rsa_level_interaction: float = 0.0  # D x infant mean RSA, a competing moderator
    rsa_level_to_sync: float = 0.0  # correlation of true synchrony with infant mean RSA
    task_reactivity_sd: float = 0.0  # between-infant SD of reactivity to the shared task course
    effect_task_reactivity_interaction: float = 0.0  # D x K, a moderator that is not dyadic
    effect_hidden_moderator_interaction: float = 0.0  # D x U, U unmeasured and unrelated to RSA
    genetic_to_dep: float = 0.0
    genetic_to_child: float = 0.0
    adversity_to_dep: float = 0.0
    adversity_to_child: float = 0.0
    negaff_to_dep: float = 0.0
    negaff_to_sync: float = 0.0
    negaff_to_child: float = 0.0
    negaff_sq_to_child: float = 0.0
    dep_to_sync: float = 0.0
    # measurement
    dep_reliability: float = 1.0
    negaff_reliability: float = 1.0
    informant_bias: float = 0.0  # shift in mother's report per SD of her T2 symptoms
    dep_stability: float = 0.5  # correlation of maternal symptoms T1 with T2
    observer_reliability: float = 0.7
    outcome_scale: str = "linear"  # "linear" or "count"
    # missingness
    attrition_rate: float = 0.0
    attrition_dep_logodds: float = 0.0
    attrition_child_logodds: float = 0.0
    epoch_loss_rate: float = 0.0
    epoch_loss_negaff_logodds: float = 0.0

    def with_(self, **changes) -> "Params":
        return replace(self, **changes)


@dataclass
class DyadData:
    mother_rsa: np.ndarray  # (n, T), nan where the epoch is unusable
    infant_rsa: np.ndarray  # (n, T), nan where the epoch is unusable
    dep: np.ndarray  # observed maternal symptoms, EPDS-like scale
    paternal_dep: np.ndarray  # negative-control exposure, same scale
    neg_affect: np.ndarray  # observed infant negative affect, z-scale
    y_mother: np.ndarray  # mother-reported outcome, nan if lost to follow-up
    y_observer: np.ndarray  # independent-informant outcome, nan if lost
    truth: dict  # latent variables, for evaluation only


def _unit(x: np.ndarray) -> np.ndarray:
    return (x - x.mean()) / x.std()


def _level2(p: Params, n: int, rng: np.random.Generator) -> dict:
    a = rng.standard_normal(n)
    g = rng.standard_normal(n)
    neg = rng.standard_normal(n)
    rsa_level = rng.standard_normal(n)
    reactivity = rng.standard_normal(n)
    hidden = rng.standard_normal(n)
    dep_explained = p.genetic_to_dep**2 + p.adversity_to_dep**2 + p.negaff_to_dep**2
    if dep_explained >= 1:
        raise ValueError("depression loadings explain more than all of its variance")
    dep = (
        p.genetic_to_dep * g
        + p.adversity_to_dep * a
        + p.negaff_to_dep * neg
        + np.sqrt(1 - dep_explained) * rng.standard_normal(n)
    )
    pat = p.adversity_to_dep * a + np.sqrt(1 - p.adversity_to_dep**2) * rng.standard_normal(n)
    sync_explained = (
        p.dep_to_sync**2
        + p.negaff_to_sync**2
        + p.rsa_level_to_sync**2
        + 2 * p.dep_to_sync * p.negaff_to_sync * p.negaff_to_dep
    )
    if sync_explained >= 1:
        raise ValueError("synchrony loadings explain more than all of its variance")
    sync = (
        p.dep_to_sync * dep
        + p.negaff_to_sync * neg
        + p.rsa_level_to_sync * rsa_level
        + np.sqrt(1 - sync_explained) * rng.standard_normal(n)
    )
    structural = (
        p.effect_dep * dep
        + p.effect_sync * sync
        + p.effect_interaction * dep * sync
        + p.effect_rsa_level_interaction * dep * rsa_level
        + p.effect_task_reactivity_interaction * dep * reactivity
        + p.effect_hidden_moderator_interaction * dep * hidden
        + p.negaff_to_child * neg
        + p.negaff_sq_to_child * (neg**2 - 1)
        + p.genetic_to_child * g
        + p.adversity_to_child * a
    )
    return {
        "A": a, "G": g, "N": neg, "D": dep, "P": pat, "S": sync, "R": rsa_level, "K": reactivity,
        "structural": structural,
    }


@lru_cache(maxsize=256)
def population(p: Params) -> dict:
    """Population constants for a parameter set, from one large fixed-seed draw."""
    rng = np.random.default_rng(20260101)
    lv = _level2(p, 400_000, rng)
    explained = float(lv["structural"].var())
    if explained >= 1:
        raise ValueError(f"structural part of the outcome has variance {explained:.2f} >= 1")
    return {"child_resid_sd": float(np.sqrt(1 - explained)), "explained_var": explained}


def true_standardized_interaction(p: Params) -> float:
    """Target estimand: change in the D slope (SD of L per SD of D) per SD of true S."""
    return p.effect_interaction


def _ar1(rng: np.random.Generator, shape: tuple, rho: float) -> np.ndarray:
    z = rng.standard_normal(shape)
    if rho == 0:
        return z
    out = np.empty(shape)
    out[:, 0] = z[:, 0]
    scale = np.sqrt(1 - rho**2)
    for t in range(1, shape[1]):
        out[:, t] = rho * out[:, t - 1] + scale * z[:, t]
    return out


def generate(p: Params, rng: np.random.Generator) -> DyadData:
    n, T = p.n_dyads, p.n_epochs
    lv = _level2(p, n, rng)
    dep, sync, neg = lv["D"], lv["S"], lv["N"]
    latent_child = lv["structural"] + population(p)["child_resid_sd"] * rng.standard_normal(n)

    # level 1
    mother_sd = p.mother_within_sd * np.exp(p.mother_var_dep_slope * dep)
    w = _ar1(rng, (n, T), p.ar1) * mother_sd[:, None]
    shared = p.shared_task_sd * _ar1(rng, (1, T), 0.5)
    t = np.arange(T) - (T - 1) / 2
    beta = p.sync_mean + p.sync_sd * sync
    mother = p.mother_between_sd * rng.standard_normal(n)[:, None] + 4.70 + w + shared
    infant = (
        3.05
        + p.infant_between_sd * lv["R"][:, None]
        + beta[:, None] * w
        + (1 + p.task_reactivity_sd * lv["K"])[:, None] * shared
        + (p.time_slope_sd * rng.standard_normal(n))[:, None] * t[None, :]
        + p.infant_resid_sd * _ar1(rng, (n, T), p.ar1)
    )
    if p.epoch_loss_rate > 0:
        base = np.log(p.epoch_loss_rate / (1 - p.epoch_loss_rate))
        prob = 1 / (1 + np.exp(-(base + p.epoch_loss_negaff_logodds * neg)))
        lost = rng.random((n, T)) < prob[:, None]
        mother = np.where(lost, np.nan, mother)
        infant = np.where(lost, np.nan, infant)

    # measurement at level 2
    def noisy(x: np.ndarray, rel: float) -> np.ndarray:
        return np.sqrt(rel) * x + np.sqrt(1 - rel) * rng.standard_normal(n)

    dep_obs = EPDS_MEAN + EPDS_SD * noisy(dep, p.dep_reliability)
    pat_obs = EPDS_MEAN + EPDS_SD * noisy(lv["P"], p.dep_reliability)
    neg_obs = noisy(neg, p.negaff_reliability)
    dep_t2 = p.dep_stability * dep + np.sqrt(1 - p.dep_stability**2) * rng.standard_normal(n)
    reported = latent_child + p.informant_bias * dep_t2
    if p.outcome_scale == "linear":
        y_mother = CBCL_MEAN + CBCL_SD * reported
    elif p.outcome_scale == "count":
        y_mother = np.minimum(
            rng.poisson(np.exp(_COUNT_LOG_MEAN + _COUNT_LOG_SD * reported)), CBCL_MAX
        ).astype(float)
    else:
        raise ValueError(f"unknown outcome_scale {p.outcome_scale!r}")
    y_observer = noisy(latent_child, p.observer_reliability)

    if p.attrition_rate > 0:
        base = np.log(p.attrition_rate / (1 - p.attrition_rate))
        logit = base + p.attrition_dep_logodds * dep + p.attrition_child_logodds * latent_child
        gone = rng.random(n) < 1 / (1 + np.exp(-logit))
        y_mother = np.where(gone, np.nan, y_mother)
        y_observer = np.where(gone, np.nan, y_observer)

    return DyadData(
        mother_rsa=mother,
        infant_rsa=infant,
        dep=dep_obs,
        paternal_dep=pat_obs,
        neg_affect=neg_obs,
        y_mother=y_mother,
        y_observer=y_observer,
        truth={"sync": sync, "dep": dep, "child": latent_child, "beta": beta},
    )


def surrogate_partners(data: DyadData, rng: np.random.Generator) -> DyadData:
    """Re-pair every infant with another dyad's mother (same epoch index).

    Dyad-specific coupling is destroyed. Anything shared by all dyads at a given
    epoch (task structure) survives. Used as a negative-control moderator.
    """
    n = data.mother_rsa.shape[0]
    shift = int(rng.integers(1, n))
    idx = (np.arange(n) + shift) % n
    out = copy.copy(data)  # keeps any dyad-level columns added by the caller
    out.mother_rsa = data.mother_rsa[idx]
    return out


def dyad_level_columns(data: DyadData) -> list[str]:
    """Names of every per-dyad vector on the object, including columns a caller attached."""
    n = data.mother_rsa.shape[0]
    return [k for k, v in vars(data).items() if isinstance(v, np.ndarray) and v.shape == (n,)]


def shuffled_families(data: DyadData, rng: np.random.Generator) -> DyadData:
    """Give each dyad's RSA recording to another family's symptoms, outcome and covariates.

    Both partners' series stay together, so the synchrony slopes and their
    variance are untouched. Everything about how the outcome relates to maternal
    symptoms, including any change in its variance, is untouched too. Every link
    between a dyad's physiology and its family is broken: moderation, but also
    any association of synchrony with the exposure, the outcome or missingness.
    """
    idx = rng.permutation(data.mother_rsa.shape[0])
    out = copy.copy(data)
    for name in dyad_level_columns(data):
        setattr(out, name, getattr(data, name)[idx])
    out.truth = {}
    return out
