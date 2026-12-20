"""Monte Carlo runner: generate synthetic cohorts, apply every estimator, summarize."""
from __future__ import annotations

import os
from concurrent.futures import ProcessPoolExecutor

import numpy as np

from . import estimators as est
from .dgp import Params, generate, surrogate_partners

METHODS = (
    "naive_two_stage",
    "calibrated_two_stage",
    "latent_joint", "latent_joint_single",
    "latent_joint_hetero",
    "latent_joint_corr",
)
GROUPS = ("", "adjusted.", "surrogate.", "observer.", "observer_adjusted.", "surrogate_observer.")
# Condition 3 of the decision rule: products of the exposure with each partner's own RSA level and with negative affect.
PRIMARY_ADJUSTMENT = dict(moderator_controls=("infant_mean_rsa", "mother_mean_rsa", "neg_affect"))
REPAIRED_STATUS = est.REPAIRED_STATUS
REFUTATION_BOUND = 0.10  # H1 is refuted when the 90% interval of the primary estimate lies inside +/- this
N_PERMUTATIONS = 19  # the smallest number that allows p = .05
DRAW_METHODS = ("naive_two_stage", "calibrated_two_stage", "latent_joint", "latent_joint_single")
ADJUSTMENT = dict(covariates=("neg_affect",), moderator_controls=("infant_mean_rsa", "mother_mean_rsa"))


# Why a latent fit gave no estimate: slope variance at zero, a solution on the residual-variance bound,
# a Hessian that is not positive definite, a solution that is not a stationary point.
FAILURE_REASONS = ("boundary", "improper", "singular", "not_converged")


def estimates_structural(params: Params, name: str) -> bool:
    """Is the structural interaction what this fit's own coefficient estimates in this synthetic world?

    Only then are interval coverage and exaggeration statements about the estimator.
    The answer depends on the estimator, the outcome and the world.

    Estimator: the latent model, and the calibrated score (the posterior mean of
    synchrony, whose regression coefficient is on the scale of true synchrony when
    synchrony is independent of the other predictors). Not the baseline, whose
    moderator is a noisy slope on another scale, and not re-paired mothers.
    Outcome: the mother's report must be on the linear scale and free of report
    bias. An independent informant's score is unaffected by either.
    World: an error-free exposure, no attrition that depends on the child or the
    exposure, no other moderator, synchrony unrelated to the exposure, to infant
    negative affect and to the infant's RSA level, independent epochs with no
    shared task course, and no curved effect of negative affect. Where one of these fails the truth is
    still zero or still the structural value, and the rejection rate still means
    what it says, but the fitted coefficient has a different target.
    """
    group, _, method = name.rpartition(".")
    estimator = method.startswith("latent_joint") or method == "calibrated_two_stage"
    informant = group in ("observer", "observer_adjusted")
    outcome = informant or (params.outcome_scale == "linear" and params.informant_bias == 0)
    world = (
        params.dep_reliability == 1.0 and params.attrition_child_logodds == 0
        and params.effect_hidden_moderator_interaction == 0 and params.effect_task_reactivity_interaction == 0
        and params.effect_rsa_level_interaction == 0 and params.dep_to_sync == 0 and params.negaff_to_sync == 0
        and params.rsa_level_to_sync == 0
        # The first-stage model assumes independent epochs and no shared task course, the standardized slope is
        # rescaled when loss depends on the exposure, and a curved effect of negative affect loads on the product.
        and params.ar1 == 0 and params.shared_task_sd == 0 and params.attrition_dep_logodds == 0
        and params.negaff_sq_to_child == 0
    )
    return bool(estimator and outcome and world and (informant or group in ("", "adjusted")))


def _record(out: dict, prefix: str, e: est.Estimate) -> None:
    out[f"{prefix}.ok"] = float(e.ok)
    out[f"{prefix}.est"] = e.interaction
    out[f"{prefix}.se"] = e.se
    out[f"{prefix}.p"] = e.p
    out[f"{prefix}.main_dep"] = e.main_dep
    for key, val in e.extra.items():
        if key.startswith("p_"):
            out[f"{prefix}.{key}"] = val
    if "converged" in e.extra:
        out[f"{prefix}.converged"] = float(e.extra["converged"])
    if "improper_seen" in e.extra:
        out[f"{prefix}.improper_seen"] = float(e.extra["improper_seen"] > 0)
    for reason in FAILURE_REASONS:
        if e.extra.get(reason):
            out[f"{prefix}.failed_{reason}"] = 1.0


def run_replicate(task: tuple) -> dict:
    """One synthetic cohort through the analysis battery.

    battery "light": the three estimators only. "full": adds the falsification
    tests. "full+corr": also fits the latent model with correlated random effects.
    "full+decision": also runs the shuffled-family permutation test on the same
    cohort, so that every condition of the preregistered decision rule is
    evaluated together. "permutation": the latent model and its permutation test only.
    """
    params, seed, battery = task
    full = battery != "light"
    rng = np.random.default_rng(seed)
    data = generate(params, rng)
    out: dict = {}
    l1 = est.level1_stats(data.mother_rsa, data.infant_rsa)
    fit = est.fit_level1(l1)
    if battery == "permutation":
        latent = est.latent_joint(data, fit=fit)
        test = est.permutation_test(data, rng, N_PERMUTATIONS, fit=fit)
        return {
            "wald_p": latent.p if latent.ok else np.nan,
            "lrt_p": latent.extra.get("p_lrt", np.nan),
            "permutation_p": test["p"],
            "statistic": test["statistic"],
            "shuffled_median": test["shuffled_median"],
        }
    out["sync_sd_hat"] = fit.sync_sd
    out["reliability_hat"] = fit.reliability
    _record(out, "naive_two_stage", est.naive_two_stage(data))
    # One first stage serves every mean-structure fit on these dyads, and its sampling error enters each standard error.
    first = est.first_stage_influence(l1, fit) if fit.ok else None
    _record(out, "calibrated_two_stage", est.calibrated_two_stage(data, fit=fit, first=first))
    _record(out, "latent_joint", est.latent_joint(data, fit=fit))
    # The same model fitted from one start, as a program run once with default starting values would.
    _record(out, "latent_joint_single", est.latent_joint(data, fit=fit, thorough=False))
    if not full:
        return out
    _record(out, "latent_joint_hetero", est.latent_joint(data, fit=fit, hetero=True, lrt=False))
    if battery == "full+corr":
        _record(out, "latent_joint_corr", est.latent_joint(data, correlated=True, lrt=False))
    _record(out, "adjusted.calibrated_two_stage", est.calibrated_two_stage(data, fit=fit, first=first, **ADJUSTMENT))
    _record(out, "adjusted.latent_joint", est.latent_joint(data, fit=fit, lrt=False, **ADJUSTMENT))

    # falsification battery
    sur = surrogate_partners(data, rng)
    sur_l1 = est.level1_stats(sur.mother_rsa, sur.infant_rsa)
    sur_fit = est.fit_level1(sur_l1)
    sur_first = est.first_stage_influence(sur_l1, sur_fit) if sur_fit.ok else None
    out["surrogate.sync_sd_hat"] = sur_fit.sync_sd
    _record(out, "surrogate.naive_two_stage", est.naive_two_stage(sur))
    _record(out, "surrogate.calibrated_two_stage", est.calibrated_two_stage(sur, fit=sur_fit, first=sur_first))
    _record(out, "surrogate.latent_joint", est.latent_joint(sur, fit=sur_fit, lrt=False))
    # The preregistered primary analysis: the mean-structure-only estimate with an independent informant's outcome.
    _record(out, "observer.calibrated_two_stage", est.calibrated_two_stage(data, outcome="y_observer", fit=fit, first=first))
    _record(
        out, "observer_adjusted.calibrated_two_stage",
        est.calibrated_two_stage(data, outcome="y_observer", fit=fit, first=first, **PRIMARY_ADJUSTMENT),
    )
    # The re-paired control for the primary analysis, and why it gave or did not give an estimate.
    repaired = est.calibrated_two_stage(sur, outcome="y_observer", fit=sur_fit, first=sur_first)
    _record(out, "surrogate_observer.calibrated_two_stage", repaired)
    out["decision.repaired_status"] = float(REPAIRED_STATUS.index(est.repaired_status(sur_fit, repaired)))
    _record(out, "observer.latent_joint", est.latent_joint(data, outcome="y_observer", fit=fit, lrt=False))
    if battery == "full+decision":
        out["decision.permutation_p"] = est.permutation_test(data, rng, N_PERMUTATIONS, outcome="y_observer", fit=fit)["p"]
    out["variance_trend.p"] = est.variance_trend_test(data)

    # main-effect checks: mother report, independent informant, paternal negative control
    for label, outcome in (("mother", "y_mother"), ("observer", "y_observer")):
        y = getattr(data, outcome)
        mask = ~np.isnan(y)
        yz = (y[mask] - y[mask].mean()) / y[mask].std()
        dz = (data.dep[mask] - data.dep[mask].mean()) / data.dep[mask].std()
        pz = (data.paternal_dep[mask] - data.paternal_dep[mask].mean()) / data.paternal_dep[mask].std()
        beta, se, _ = est.ols(np.column_stack([np.ones_like(dz), dz, pz]), yz, robust=True)
        out[f"main.{label}.maternal"] = beta[1]
        out[f"main.{label}.paternal"] = beta[2]
        out[f"main.{label}.paternal_p"] = float(2 * est.stats.norm.sf(abs(beta[2] / se[2])))
    out["cv_gain"] = est.cross_validated_gain(data, rng)
    return out


def run_scenario(
    params: Params, reps: int, seed: int, workers: int | None = None, battery: str = "full"
) -> list[dict]:
    seeds = np.random.SeedSequence(seed).spawn(reps)
    tasks = [(params, s, battery) for s in seeds]
    workers = workers or max(1, (os.cpu_count() or 2) - 2)
    if workers == 1:
        return [run_replicate(t) for t in tasks]
    with ProcessPoolExecutor(max_workers=workers) as pool:
        return list(pool.map(run_replicate, tasks, chunksize=max(1, reps // (workers * 4))))


def _rate(flags: np.ndarray) -> dict:
    n = flags.size
    rate = float(flags.mean()) if n else float("nan")
    return {"rate": rate, "mc_se": float(np.sqrt(rate * (1 - rate) / n)) if n else float("nan"), "n": int(n)}


def summarize_method(rows: list[dict], prefix: str, target: float, structural: bool = True) -> dict | None:
    if f"{prefix}.ok" not in rows[0]:
        return None
    ok = np.array([r[f"{prefix}.ok"] for r in rows]) > 0
    est_ = np.array([r[f"{prefix}.est"] for r in rows])
    se = np.array([r[f"{prefix}.se"] for r in rows])
    p = np.array([r[f"{prefix}.p"] for r in rows])
    sig = ok & (p < 0.05)
    good = ok & np.isfinite(est_) & np.isfinite(se)
    out = {
        "replicates": len(rows),
        "failed": int((~ok).sum()),
        "mean": float(np.mean(est_[good])),
        "median": float(np.median(est_[good])),
        "empirical_sd": float(np.std(est_[good], ddof=1)),
        "mean_se": float(np.mean(se[good])),
        "reject": _rate(sig.astype(float)),  # a fit that failed counts as not significant
        "reject_fitted": _rate(sig[ok].astype(float)),  # among fits that produced an estimate
        "median_significant_abs": float(np.median(np.abs(est_[sig]))) if sig.any() else float("nan"),
        "estimates_structural_effect": bool(structural),
    }
    if structural:
        out["coverage"] = _rate((np.abs(est_[good] - target) <= 1.96 * se[good]).astype(float))
    if target != 0 and sig.any():
        if structural:
            out["exaggeration"] = float(np.mean(np.abs(est_[sig])) / abs(target))
        # Attenuation and rescaling do not change the sign a fit is aiming at.
        out["wrong_sign"] = _rate((np.sign(est_[sig]) != np.sign(target)).astype(float))
    if sig.any():
        out["significant_negative_share"] = float(np.mean(est_[sig] < 0))
    conv = [r[f"{prefix}.converged"] for r in rows if f"{prefix}.converged" in r]
    if conv:
        out["not_converged"] = int(len(conv) - sum(conv))
    seen = [r[f"{prefix}.improper_seen"] for r in rows if f"{prefix}.improper_seen" in r]
    if seen:
        out["improper_seen"] = int(sum(seen))
        out["failed_reasons"] = {k: int(sum(r.get(f"{prefix}.failed_{k}", 0.0) for r in rows)) for k in FAILURE_REASONS}
    return out


def decision_rates(rows: list[dict]) -> dict | None:
    """How often each outcome of the preregistered decision rule occurs (docs/study_design.md, section 2).

    Condition 1: the primary estimate (mean structure only, independent informant)
    is negative and significant at .05, two-sided, by Student's t on the residual
    degrees of freedom. The synthetic primary fit has no covariates: the plan's
    are main effects that these synthetic worlds do not contain.
    Condition 2a: the shuffled-family permutation rejects.
    Condition 2b: one re-pairing of mothers, analysed like the primary estimate,
    either collapses (estimated reliability of the re-paired score under 0.01) or
    gives an interaction that is not significant (est.repaired_control, which is
    the same rule the analysis command applies to 20 re-pairings). A re-paired
    fit that fails for another reason does not pass.
    Condition 3: the primary estimate stays negative and significant with the
    products of the exposure with each partner's RSA level and with negative affect.
    Condition 4: the mother-report estimate is negative.
    Refuted: the 90% interval of the primary estimate (normal quantile 1.645) lies
    strictly inside +/- REFUTATION_BOUND.
    That takes priority. A cohort that meets all four conditions and is also
    refuted has a detectable but negligible interaction and counts as refuted.
    So supported, refuted and neither partition the cohorts.

    This is an abbreviated version of the plan: N_PERMUTATIONS shuffles where the
    plan specifies 999, and one re-pairing where the analysis command uses 20. A
    19-shuffle test is not a bound on a 999-shuffle test in either direction.
    """
    primary, adjusted = "observer.calibrated_two_stage", "observer_adjusted.calibrated_two_stage"
    if "decision.repaired_status" not in rows[0]:
        return None

    def col(key):
        return np.array([r.get(key, np.nan) for r in rows], float)

    def negative(prefix):
        return (col(f"{prefix}.ok") > 0) & (col(f"{prefix}.est") < 0) & (col(f"{prefix}.p") < 0.05)

    ok = col(f"{primary}.ok") > 0
    c1 = negative(primary)
    c3 = negative(adjusted)
    c4 = (col("calibrated_two_stage.ok") > 0) & (col("calibrated_two_stage.est") < 0)
    status = col("decision.repaired_status")
    is_ = {name: status == i for i, name in enumerate(REPAIRED_STATUS)}
    c2b = is_["collapse"] | is_["quiet"]
    refuted = ok & (np.abs(col(f"{primary}.est")) + 1.6448536 * col(f"{primary}.se") < REFUTATION_BOUND)
    out = {
        "condition_1_primary_negative_and_significant": _rate(c1.astype(float)),
        "condition_2b_repaired_mothers_show_nothing": _rate(c2b.astype(float)),
        "condition_3_survives_adjustment": _rate(c3.astype(float)),
        "condition_4_mother_report_same_sign": _rate(c4.astype(float)),
        "repaired_mothers": {name: _rate(flag.astype(float)) for name, flag in is_.items()},
        "refuted": _rate(refuted.astype(float)),
        "significant_and_refuted": _rate((c1 & refuted).astype(float)),
    }
    if "decision.permutation_p" in rows[0]:
        c2a = col("decision.permutation_p") <= 0.05
        all_four = c1 & c2a & c2b & c3 & c4
        supported = all_four & ~refuted
        out["condition_2a_permutation_rejects"] = _rate(c2a.astype(float))
        out["all_four_conditions"] = _rate(all_four.astype(float))
        out["supported"] = _rate(supported.astype(float))
        out["neither_supported_nor_refuted"] = _rate((~supported & ~refuted).astype(float))
        out["n_permutations"] = N_PERMUTATIONS
    return out


def summarize(rows: list[dict], params: Params) -> dict:
    target = params.effect_interaction
    out: dict = {"target_interaction": target, "replicates": len(rows), "methods": {}}
    # An independent informant's score has reliability observer_reliability, so the coefficient on its scale is smaller.
    out["target_on_informant_scale"] = float(target * np.sqrt(params.observer_reliability))
    decision = decision_rates(rows)
    if decision:
        out["decision"] = decision
    for group in GROUPS:
        for m in METHODS:
            # Re-paired mothers have no dyadic effect to find. An informant's score attenuates the coefficient.
            aim = 0.0 if group.startswith("surrogate") else out["target_on_informant_scale"] if group.startswith("observer") else target
            s = summarize_method(rows, group + m, aim, estimates_structural(params, group + m))
            if s is not None:
                out["methods"][group + m] = s
    for key in ("sync_sd_hat", "reliability_hat", "surrogate.sync_sd_hat", "cv_gain"):
        if key in rows[0]:
            vals = np.array([r[key] for r in rows])
            out[key] = {"mean": float(np.nanmean(vals)), "sd": float(np.nanstd(vals))}
    if "variance_trend.p" in rows[0]:
        out["variance_trend_reject"] = _rate(np.array([r["variance_trend.p"] < 0.05 for r in rows], float))
    for label in ("mother", "observer"):
        if f"main.{label}.maternal" in rows[0]:
            out[f"main_{label}"] = {
                "maternal": float(np.mean([r[f"main.{label}.maternal"] for r in rows])),
                "paternal": float(np.mean([r[f"main.{label}.paternal"] for r in rows])),
                "paternal_reject": _rate(np.array([r[f"main.{label}.paternal_p"] < 0.05 for r in rows], float)),
            }
    ok = np.array([r["latent_joint.ok"] for r in rows]) > 0
    for variant in ("p_lrt", "p_standardized_robust", "p_raw_model", "p_standardized_model"):
        key = f"latent_joint.{variant}"
        if any(key in r for r in rows):
            pv = np.array([r.get(key, np.nan) for r in rows])
            # The likelihood-ratio statistic exists even when the slope variance is estimated at zero.
            usable = np.isfinite(pv) if variant == "p_lrt" else ok
            out.setdefault("latent_joint_test_variants", {})[variant] = _rate((usable & (pv < 0.05)).astype(float))
            if variant == "p_lrt":
                out["latent_joint_lrt_undefined"] = int((~np.isfinite(pv)).sum())
    if "latent_joint_single.ok" in rows[0]:
        # The same model, the same cohorts: does the answer depend on how the optimizer was started?
        fit = {m: np.array([r[f"{m}.ok"] > 0 for r in rows]) for m in ("latent_joint", "latent_joint_single")}
        value = {m: np.array([r[f"{m}.est"] for r in rows]) for m in fit}
        sig = {m: fit[m] & (np.array([r[f"{m}.p"] for r in rows]) < 0.05) for m in fit}
        both = fit["latent_joint"] & fit["latent_joint_single"]
        out["search_vs_single_start"] = {
            "both_estimate": int(both.sum()),
            "opposite_signs": int((np.sign(value["latent_joint"][both]) != np.sign(value["latent_joint_single"][both])).sum()),
            "differ_by_more_than_0.1": int((np.abs(value["latent_joint"][both] - value["latent_joint_single"][both]) > 0.1).sum()),
            "significant_in_both": int((sig["latent_joint"] & sig["latent_joint_single"]).sum()),
            "significant_in_one_only": int((sig["latent_joint"] != sig["latent_joint_single"]).sum()),
        }
    out["draws"] = {}
    for m in DRAW_METHODS:
        good = np.array([r[f"{m}.ok"] > 0 and np.isfinite(r[f"{m}.est"]) for r in rows])
        out["draws"][m] = {
            "estimate": [round(float(r[f"{m}.est"]), 4) for r, g in zip(rows, good) if g],
            "significant": [int(r[f"{m}.p"] < 0.05) for r, g in zip(rows, good) if g],
        }
    return out


def summarize_permutation(rows: list[dict]) -> dict:
    """Rejection rates of three tests of the same latent model on the same synthetic cohorts."""
    cols = {k: np.array([r[k] for r in rows], float) for k in rows[0]}
    usable = np.isfinite(cols["permutation_p"])
    return {
        "replicates": len(rows),
        "usable": int(usable.sum()),
        "n_permutations": N_PERMUTATIONS,
        "wald": _rate((cols["wald_p"][usable] < 0.05).astype(float)),
        "lrt_chi2": _rate((cols["lrt_p"][usable] < 0.05).astype(float)),
        "permutation": _rate((cols["permutation_p"][usable] <= 0.05).astype(float)),
        "median_statistic": float(np.nanmedian(cols["statistic"])),
        "median_shuffled_statistic": float(np.nanmedian(cols["shuffled_median"])),
    }
