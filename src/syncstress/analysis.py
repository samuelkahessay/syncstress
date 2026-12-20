"""Run the falsification battery on one dataset: a synthetic example, or your own files.

Nothing leaves the machine. Two CSV files are read:

epochs file   one row per dyad per epoch:  dyad_id, epoch, mother_rsa, infant_rsa
dyads file    one row per dyad:            dyad_id, <exposure>, <outcome>, any covariates

Blank cells are missing values. The exposure is assumed to be measured at the
synchrony visit and the outcome later. A dyad without the exposure, the outcome
or a named covariate still contributes its RSA to the synchrony model and is
left out of the outcome model. Nothing is imputed.
"""
from __future__ import annotations

import copy
import warnings
import csv
from pathlib import Path

import numpy as np

from . import design
from . import estimators as est
from scipy import stats

from .dgp import DyadData, Params, generate, surrogate_partners

EPOCH_COLUMNS = ("dyad_id", "epoch", "mother_rsa", "infant_rsa")
# Names the program uses for the RSA series and what it derives from them. A covariate cannot take one.
RESERVED = ("mother_rsa", "infant_rsa", "dep", "y_mother", "truth", "infant_mean_rsa", "mother_mean_rsa")
MIN_OUTCOME_DYADS = 20


def _num(cell: str | None) -> float:
    try:
        value = float(cell) if cell not in (None, "") else np.nan
    except ValueError:
        return np.nan
    return value if np.isfinite(value) else np.nan  # "inf" is not a measurement


def read_dataset(epochs_path: Path, dyads_path: Path, exposure: str, outcome: str) -> DyadData:
    with open(dyads_path, newline="") as fh:
        dyad_rows = list(csv.DictReader(fh))
    if not dyad_rows:
        raise ValueError(f"{dyads_path} has no rows")
    for needed in ("dyad_id", exposure, outcome):
        if needed not in dyad_rows[0]:
            raise ValueError(f"{dyads_path} has no column {needed!r}")
    ids = [r["dyad_id"] for r in dyad_rows]
    if len(set(ids)) != len(ids):
        raise ValueError(f"{dyads_path} repeats a dyad_id")
    index = {d: i for i, d in enumerate(ids)}

    with open(epochs_path, newline="") as fh:
        epoch_rows = list(csv.DictReader(fh))
    missing = [c for c in EPOCH_COLUMNS if not epoch_rows or c not in epoch_rows[0]]
    if missing:
        raise ValueError(f"{epochs_path} needs columns {EPOCH_COLUMNS}; missing {missing}")
    labels = sorted({r["epoch"] for r in epoch_rows}, key=_num)
    position = {e: i for i, e in enumerate(labels)}
    mother = np.full((len(ids), len(labels)), np.nan)
    infant = np.full((len(ids), len(labels)), np.nan)
    unknown = set()
    seen = set()
    for r in epoch_rows:
        i = index.get(r["dyad_id"])
        if i is None:
            unknown.add(r["dyad_id"])
            continue
        if (i, r["epoch"]) in seen:
            raise ValueError(f"{epochs_path} has more than one row for dyad {r['dyad_id']!r}, epoch {r['epoch']!r}")
        seen.add((i, r["epoch"]))
        mother[i, position[r["epoch"]]] = _num(r["mother_rsa"])
        infant[i, position[r["epoch"]]] = _num(r["infant_rsa"])
    if unknown:
        raise ValueError(f"{len(unknown)} dyad_id values in {epochs_path} are absent from {dyads_path}")
    # an epoch counts only when both partners have a value
    both = ~np.isnan(mother) & ~np.isnan(infant)
    mother, infant = np.where(both, mother, np.nan), np.where(both, infant, np.nan)

    nan = np.full(len(ids), np.nan)
    data = DyadData(
        mother_rsa=mother, infant_rsa=infant,
        dep=np.array([_num(r[exposure]) for r in dyad_rows]),
        paternal_dep=nan, neg_affect=nan,
        y_mother=np.array([_num(r[outcome]) for r in dyad_rows]),
        y_observer=nan, truth={},
    )
    for name in dyad_rows[0]:
        if name in ("dyad_id", exposure, outcome):
            continue
        if name in RESERVED:
            raise ValueError(f"{dyads_path} has a column named {name!r}, which this program uses internally. Rename it.")
        setattr(data, name, np.array([_num(r[name]) for r in dyad_rows]))
    if np.isnan(data.dep).all():
        raise ValueError(f"the exposure column {exposure!r} has no numeric values")
    return data


def write_dataset(data: DyadData, folder: Path, prefix: str = "SYNTHETIC") -> tuple[Path, Path]:
    folder.mkdir(parents=True, exist_ok=True)
    epochs_path, dyads_path = folder / f"{prefix}_epochs.csv", folder / f"{prefix}_dyads.csv"
    n, T = data.mother_rsa.shape
    fmt = lambda x: "" if np.isnan(x) else f"{x:.4f}"  # noqa: E731
    with open(epochs_path, "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(EPOCH_COLUMNS)
        for i in range(n):
            for t in range(T):
                w.writerow([f"S{i + 1:04d}", t + 1, fmt(data.mother_rsa[i, t]), fmt(data.infant_rsa[i, t])])
    with open(dyads_path, "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["dyad_id", "maternal_symptoms", "child_internalizing", "infant_negative_affect"])
        for i in range(n):
            w.writerow([f"S{i + 1:04d}", fmt(data.dep[i]), fmt(data.y_mother[i]), fmt(data.neg_affect[i])])
    return epochs_path, dyads_path


def synthetic_example(folder: Path, seed: int = 1, **changes) -> tuple[Path, Path]:
    """A synthetic dataset in the input format. Default: the published design with a true interaction of -0.15."""
    params = Params(n_dyads=166, n_epochs=12, attrition_rate=0.31, effect_dep=0.20, effect_interaction=-0.15)
    return write_dataset(generate(params.with_(**changes), np.random.default_rng(seed)), folder)


def _estimate(e: est.Estimate) -> dict:
    latent = e.method.startswith("latent")
    kept = ("nll", "converged", "newton_decrement", "max_gradient", "refitted_from_null", "nesting_failed", "improper", "improper_seen")
    diagnostics = {k: e.extra[k] for k in kept if k in e.extra}
    if not e.ok:
        why = (
            "the solution is improper: the bound on the outcome's residual variance is active, or a solution on the bound "
            "fits as well, so latent synchrony is standing in for the outcome's residual" if e.extra.get("improper") else
            "the Hessian is not positive definite, so the solution is not a maximum" if e.extra.get("singular") else
            "the optimizer did not reach a stationary point" if e.extra.get("not_converged") else
            "the between-dyad synchrony variance was estimated at or near zero" if e.extra.get("boundary") else
            "the regression is not identified: a covariate repeats another term, the exposure has too few distinct "
            "values, or one dyad determines a coefficient" if e.extra.get("rank_deficient") else
            "every dyad has the same synchrony slope, so there is no moderator" if e.extra.get("no_moderator_variance") else
            "the synchrony score has no usable variance in these data" if not latent else
            "the model could not be fitted to these data"
        )
        out = {"fitted": False, "why": why}
        out.update({k: v for k, v in e.extra.items() if k in ("lrt", "p_lrt")})
        return {**out, **diagnostics}
    out = {
        "fitted": True, "interaction": e.interaction, "se": e.se, "p": e.p,
        # The same reference distribution as the p-value: Student's t for the regressions, normal for the latent model.
        "ci95": [e.interaction - _critical(e) * e.se, e.interaction + _critical(e) * e.se],
        "exposure_slope_at_mean_synchrony": e.main_dep,
    }
    if latent:
        # Two different quantities: the test is on the raw coefficient, the interval on the standardized one.
        out["p_is"] = "cluster-robust Wald test of the unstandardized interaction"
        out["se_and_ci95_are"] = "for the standardized interaction; this interval undercovers when reliability is low"
    if e.method == "calibrated_two_stage":
        hc3 = e.extra.get("se_ignoring_first_stage")
        out["se_is"] = (
            "robust (HC3) plus the sampling error of the first-stage synchrony model" if hc3 is not None else
            "robust (HC3) only: the first stage's sampling error could not be added, so the interval may be too narrow"
        )
        if hc3 is not None:
            out["se_ignoring_first_stage"] = hc3
    out.update({k: v for k, v in e.extra.items() if k.startswith("p_") or k == "lrt"})
    return {**out, **diagnostics}


def _critical(e: est.Estimate) -> float:
    df = e.extra.get("df")
    return float(stats.t.ppf(0.975, df)) if df else 1.959964


def _variance_trend(data: DyadData, mask: np.ndarray, covariates: tuple[str, ...]) -> float | None:
    """est.variance_trend_test among the dyads in the outcome model, with the covariates in the mean model.

    None when the regressions are not identified: an exposure with two values has no
    quadratic term, and a covariate can repeat the exposure.
    """
    yz = est._z(data.y_mother, mask)[mask]
    dz = est._z(data.dep, mask)[mask]
    X = np.column_stack([np.ones_like(dz), dz] + [est._z(getattr(data, c), mask)[mask] for c in covariates])
    Z = np.column_stack([np.ones_like(dz), dz, dz**2])
    try:
        beta, _, _ = est.ols(X, yz, robust=False)
        e2 = (yz - X @ beta) ** 2
        g, _, _ = est.ols(Z, e2, robust=False)
    except est.RankDeficient:
        return None
    spread = ((e2 - e2.mean()) ** 2).sum()
    if not spread > est.NO_RESIDUAL_SPREAD:
        return None  # the mean model reproduces the outcome exactly: rounding error, not a variance pattern
    r2 = 1 - ((e2 - Z @ g) ** 2).sum() / spread
    return float(stats.chi2.sf(mask.sum() * r2, 2))


def analyze(
    data: DyadData, seed: int = 0, n_permutations: int = 199, n_repairings: int = 20,
    covariates: tuple[str, ...] = (), interact: tuple[str, ...] = (),
    plausible_effects: tuple[float, ...] = (-0.10, -0.15, -0.25),
) -> dict:
    """The battery on one dataset. Interactions are in SD of outcome per SD of exposure per SD of synchrony.

    covariates enter every analysis as main effects. Each name in `interact` also
    enters the adjusted analyses as a product with the exposure, alongside the
    products with each partner's own mean RSA.
    """
    covariates, interact = tuple(covariates or ()), tuple(interact or ())
    for name in covariates + interact:
        if not hasattr(data, name):
            raise ValueError(f"no dyad-level column named {name!r}")
        if np.isnan(getattr(data, name)).all():
            raise ValueError(f"the column {name!r} has no numeric values")
    covariates = tuple(c for c in covariates if c not in interact)
    if n_repairings < 1:
        raise ValueError("the re-paired control needs at least one re-pairing")
    rng = np.random.default_rng(seed)
    l1 = est.level1_stats(data.mother_rsa, data.infant_rsa)
    have_y = ~np.isnan(data.y_mother)
    in_outcome_model = l1.usable & have_y & ~np.isnan(data.dep)
    for name in covariates + interact:
        in_outcome_model &= ~np.isnan(getattr(data, name))
    enough_epochs = np.sum(~np.isnan(data.mother_rsa) & ~np.isnan(data.infant_rsa), axis=1) >= est.MIN_EPOCHS
    with np.errstate(invalid="ignore"), warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        within = data.infant_rsa - np.nanmean(data.infant_rsa, axis=1, keepdims=True)
        moves = np.nanstd(within, axis=1) > 1e-10
    if not moves.any():
        raise ValueError("the infant RSA series do not vary within any dyad, so there is no synchrony to estimate")
    if in_outcome_model.any() and not moves[in_outcome_model].any():
        raise ValueError(
            "the infant RSA series do not vary within any dyad in the outcome model, so those dyads have no synchrony to estimate"
        )
    named = [(f"covariate {name!r}", getattr(data, name)) for name in covariates + interact]
    for label, values in [("outcome", data.y_mother), ("exposure", data.dep)] + named:
        if in_outcome_model.sum() >= 2 and not np.std(values[in_outcome_model]) > 1e-10:
            raise ValueError(f"the {label} does not vary among the dyads in the outcome model")
    if in_outcome_model.sum() < MIN_OUTCOME_DYADS:
        raise ValueError(
            f"only {int(in_outcome_model.sum())} dyads have usable RSA, the exposure, the outcome and every covariate. "
            f"At least {MIN_OUTCOME_DYADS} are needed."
        )
    fit = est.fit_level1(l1)
    epochs = l1.n_obs[l1.usable]
    centered = data.mother_rsa - np.nanmean(data.mother_rsa, axis=1, keepdims=True)
    mother_within_sd = float(np.sqrt(np.nansum(centered**2) / max((l1.n_obs - 1).clip(min=0).sum(), 1)))
    variances = (max(fit.sync_sd, 1e-6), mother_within_sd, fit.resid_sd)
    own_level = ("infant_mean_rsa", "mother_mean_rsa") + interact
    everything = covariates + interact

    naive = est.naive_two_stage(data, covariates=everything)
    first = est.first_stage_influence(l1, fit) if fit.ok else None
    calibrated = est.calibrated_two_stage(data, covariates=everything, fit=fit, first=first)
    latent = est.latent_joint(data, covariates=everything, fit=fit)
    latent_one_start = est.latent_joint(data, covariates=everything, fit=fit, thorough=False, lrt=True)
    adjusted = est.calibrated_two_stage(data, covariates=covariates, moderator_controls=own_level, fit=fit, first=first)
    adjusted_latent = est.latent_joint(data, covariates=covariates, moderator_controls=own_level, fit=fit, lrt=False)
    permutation = est.permutation_test(data, rng, n_permutations, covariates=everything, fit=fit)
    permutation["covariates"] = list(everything)
    permutation["exact_under"] = (
        "exchangeability: a dyad's whole RSA recording is unrelated to the family's exposure, outcome, covariates and missingness"
    )
    repaired_statuses, repaired_reliability = [], []
    for _ in range(n_repairings):
        other = surrogate_partners(data, rng)
        other_fit = est.fit_level1(est.level1_stats(other.mother_rsa, other.infant_rsa))
        repaired_statuses.append(
            est.repaired_status(other_fit, est.calibrated_two_stage(other, covariates=everything, fit=other_fit))
        )
        repaired_reliability.append(other_fit.reliability)
    trend_p = _variance_trend(data, in_outcome_model, everything)

    # Precision implied by the primary test, so the design analysis matches the reported p-value. Both
    # candidates are per SD of true synchrony. The baseline is per SD of the observed slope and is never used.
    reference = latent if latent.ok else calibrated if calibrated.ok else None
    retro = {}
    if reference is not None:
        z = stats.norm.isf(min(max(reference.p, 1e-12), 0.999999) / 2)
        reference_se = abs(reference.interaction) / z if z > 1e-6 else reference.se
        retro = {
            str(t): dict(zip(("power", "wrong_sign", "exaggeration"), (r.power, r.wrong_sign, r.exaggeration)))
            for t in plausible_effects
            for r in [design.retrodesign(t, reference_se)]
        }
    epochs_needed = {
        str(target): design.epochs_for_reliability(target, *variances) for target in (0.5, 0.8)
    }
    report = {
        "design": {
            "dyads": int(l1.usable.sum()),
            "dyads_with_outcome": int((have_y & l1.usable).sum()),
            "dyads_with_exposure": int((~np.isnan(data.dep) & l1.usable).sum()),
            "dyads_in_outcome_model": int(in_outcome_model.sum()),
            "covariates": list(covariates),
            "covariates_also_multiplied_by_exposure": list(interact),
            "dyads_dropped_for_too_few_epochs": int((~enough_epochs).sum()),
            # Enough epochs, but the mother's series is constant or a straight line in time, so no slope is identified.
            "dyads_dropped_for_unidentified_slope": int((enough_epochs & ~l1.usable).sum()),
            "median_epochs_per_dyad": float(np.median(epochs)),
        },
        "synchrony": {
            "mean_slope": fit.sync_mean,
            "between_dyad_sd": fit.sync_sd,
            "reliability_of_dyad_score": fit.reliability,
            "epochs_for_reliability_0.5": epochs_needed["0.5"],
            "epochs_for_reliability_0.8": epochs_needed["0.8"],
        },
        "interaction": {
            "baseline_observed_slope": _estimate(naive),
            "mean_structure_only": _estimate(calibrated),
            "latent_model": _estimate(latent),
            "latent_model_fitted_from_one_start": _estimate(latent_one_start),
            "mean_structure_only_adjusted_for_own_rsa_level": _estimate(adjusted),
            "latent_model_adjusted_for_own_rsa_level": _estimate(adjusted_latent),
        },
        "falsification": {
            "shuffled_family_permutation": permutation,
            # failure, collapse, quiet, significant, and whether the control passes (est.repaired_control).
            "repaired_mothers": {
                **est.repaired_control(repaired_statuses),
                "collapse_means": f"estimated reliability of the re-paired score below {est.COLLAPSE_RELIABILITY}",
                "median_reliability": float(np.nanmedian(repaired_reliability)) if np.isfinite(repaired_reliability).any() else None,
            },
            "outcome_variance_changes_with_exposure_p": trend_p,
            "outcome_variance_test_uses": "the dyads in the outcome model, with the covariates in the mean model",
        },
        "design_analysis_at_this_standard_error": retro,
        "design_analysis_reference": None if reference is None else
        "latent model" if reference is latent else "mean structure only (the latent model gave no estimate)",
        "design_analysis_note": "Uses the standard error implied by the reference estimate's p-value. "
        "The true effect sizes are assumptions. Omitted when neither model gave an estimate.",
        "not_done_by_this_command": [
            "an outcome from a second informant", "the same analysis in a stress task", "a log or count scale for the outcome",
            "a comparison with the authors' software or its starting values",
            "products of covariates with synchrony",
        ],
    }
    report["reading"] = _reading(report)
    return report


def _reading(r: dict) -> list[str]:
    """Plain statements a reader can check against the numbers above."""
    lines = []
    d = r.get("design", {})
    if d.get("dyads_in_outcome_model") is not None and d["dyads_in_outcome_model"] < d.get("dyads", 0):
        lines.append(
            f"{d['dyads']} dyads have enough epochs for the synchrony model and {d['dyads_in_outcome_model']} of them have "
            "the exposure, the outcome and every covariate. The rest contribute their physiology only."
        )
    rel = r["synchrony"]["reliability_of_dyad_score"]
    lines.append(
        f"A dyad's synchrony score has estimated reliability {rel:.2f} (itself imprecise with few epochs). "
        + ("Most of what distinguishes one dyad from another on this score is sampling noise. " if rel < 0.5 else "")
        + (f"About {r['synchrony']['epochs_for_reliability_0.5']} usable epochs per dyad would give 0.5."
           if r["synchrony"]["epochs_for_reliability_0.5"] is not None else
           "At the variances estimated here no recording length in the range searched would give 0.5.")
    )
    latent, mean_only = r["interaction"]["latent_model"], r["interaction"]["mean_structure_only"]
    if latent["fitted"] and mean_only["fitted"]:
        agree = (latent["p"] < 0.05) == (mean_only["p"] < 0.05)
        lines.append(
            f"Latent model: {latent['interaction']:+.2f} (p = {latent['p']:.3f}). "
            f"Mean structure only: {mean_only['interaction']:+.2f} (p = {mean_only['p']:.3f}). "
            + ("The two agree on significance."
               if agree else
               "They disagree. The latent model also uses how outcome variance changes with the exposure, which a hidden "
               "moderator can produce. The disagreement does not show that is the reason, but the latent result should "
               "be treated as unconfirmed.")
        )
    elif not latent["fitted"]:
        lines.append("The latent model gave no estimate: " + latent["why"] + ".")
    one = r["interaction"].get("latent_model_fitted_from_one_start")
    if one and one["fitted"] != latent["fitted"]:
        lines.append(
            "The latent model gave an estimate from " + ("the multi-start search" if latent["fitted"] else "one start")
            + " and none from " + ("one start" if latent["fitted"] else "the multi-start search")
            + ". The answer depends on how the optimizer is started, so neither should be relied on."
        )
    elif one and one["fitted"] and (abs(one["interaction"] - latent["interaction"]) > 0.1 or (one["p"] < 0.05) != (latent["p"] < 0.05)):
        lines.append(
            f"Fitted from one start the latent model gives {one['interaction']:+.2f} (p = {one['p']:.3f}), which differs from the searched "
            "solution. The likelihood has more than one mode in these data. Report both and their likelihoods."
        )
    if latent.get("converged") is False:
        lines.append("The latent model's search did not converge to the tolerance used here. Refit before relying on it.")
    s = r["falsification"]["shuffled_family_permutation"]
    if np.isfinite(s["p"]):
        lines.append(
            f"Shuffled families: the real assignment's evidence ranks at p = {s['p']:.3f} among {s['n_permutations']} "
            f"shuffles (statistic {s['statistic']:.2f}, shuffled median {s['shuffled_median']:.2f}). "
            + ("The real assignment does not stand out. That is not evidence that family assignment is irrelevant, only "
               "that this check did not detect that it matters."
               if s["p"] > 0.05 else
               "The real assignment stands out from shuffled ones. That fits moderation, and it also fits synchrony "
               "being related to the exposure or the outcome without moderating anything.")
        )
    m = r["falsification"]["repaired_mothers"]
    chance = m.get("chance_of_this_many_or_more_at_5_percent")
    lines.append(
        f"Re-paired mothers: of {m['pairings']} re-pairings, {m['collapse']} left a synchrony score with estimated reliability "
        f"under {est.COLLAPSE_RELIABILITY} (nothing to moderate with), {m['gave_an_estimate']} gave an estimate, of which "
        f"{m['significant']} were significant, and {m['failure']} failed for another reason. "
        + ("A failed fit shows nothing either way, so this control is inconclusive and does not count as passed."
           if m["failure"] else
           "Every re-pairing collapsed, which is what a score that depends on the real pairing predicts. This control passes."
           if not m["gave_an_estimate"] else
           f"That many significant results would be unusual if each had a 5% chance (binomial p = {chance:.3f}; the re-pairings "
           "share the same families, so this is a rough guide). Moderation that survives re-pairing is not about the dyad. "
           "This control fails."
           if not m["passes"] else
           f"That count is within what chance alone gives (binomial p = {chance:.3f}), so this control passes. It did not find "
           "that the score reflects one partner, and it cannot show that it does not.")
    )
    p = r["falsification"]["outcome_variance_changes_with_exposure_p"]
    lines.append(
        "Outcome variance changes with the exposure: not tested, because the exposure has too few distinct values or a "
        "covariate repeats it."
        if p is None or not np.isfinite(p) else
        f"Outcome variance changes with the exposure: p = {p:.3f}. "
        + ("The spread of the outcome depends on the exposure. The latent model can read that as moderation by an "
           "unobserved moderator. The pattern has other possible causes, such as a bounded or skewed scale."
           if p < 0.05 else "No clear dependence of the outcome's spread on the exposure.")
    )
    worst = r["design_analysis_at_this_standard_error"]
    if worst:
        key = "-0.15" if "-0.15" in worst else next(iter(worst))
        lines.append(
            f"If the true interaction were {key}, a design with this precision would detect it {worst[key]['power']:.0%} of the "
            f"time and a significant estimate would overstate it {worst[key]['exaggeration']:.1f}-fold on average "
            f"(precision taken from the {r.get('design_analysis_reference') or 'reference estimate'})."
        )
    else:
        lines.append("Neither the latent model nor the mean-structure-only analysis gave an estimate, so no design analysis is shown.")
    lines.append(
        "None of this is causal. An interaction here says the association differs across dyads, not that changing "
        "synchrony would change what maternal symptoms do."
    )
    return lines
