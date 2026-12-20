"""What the published summary statistics of Lan et al. (2024) imply.

Every number returned by published() is printed in the paper (PMC10932888,
Table 1, Table 2 or the Results text). Everything computed from them is this
project's inference, not a result reported by the authors.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
from scipy import stats

from . import design

ROOT = Path(__file__).resolve().parents[2]



def published() -> dict:
    """The numbers taken from the paper, read from evidence/published_values.json.

    That file names the table cell or sentence each number comes from, and
    `syncstress provenance --online` re-reads every one from the fetched record.
    """
    v = {e["key"]: e["value"] for e in json.loads((ROOT / "evidence" / "published_values.json").read_text())["values"]}
    v["sync_levels"] = (v["sync_low"], v["sync_mid"], v["sync_high"])
    v["simple_slopes"] = (v["slope_low"], v["slope_mid"], v["slope_high"])
    v["factor_score_range"] = (v["factor_score_min"], v["factor_score_max"])
    return v


def _expected_range_in_sd(n: int) -> float:
    """Expected range of n standard normal draws, by numerical integration."""
    x = np.linspace(-8, 8, 16001)
    cdf = stats.norm.cdf(x)
    return float(np.trapezoid(1 - cdf**n - (1 - cdf) ** n, x))


# Inputs used for every planning calculation in this project (the audit, the design table, the
# browser calculator and the synthetic-data generator): the derived values rounded to two decimals.
PLANNING = {"sync_sd": 0.09, "mother_within_sd": 0.70, "infant_resid_sd": 0.55}
ENROL_LOSS = 0.25  # loss to follow-up assumed when turning dyads-with-outcome into dyads enrolled
MAIN_ASSOCIATION = 0.20  # standardized association of exposure with outcome assumed in planning
OTHER_R2 = MAIN_ASSOCIATION**2  # outcome variance the main association explains, in every power figure


def audit_published() -> dict:
    P = published()
    checks = []

    def add(label, value, status, how):
        checks.append({"label": label, "value": value, "status": status, "how": how})

    recomputed = [round(P["b_dep_at_zero_sync"] + P["b_interaction"] * s, 2) for s in P["sync_levels"]]
    worst = max(abs(a - b) for a, b in zip(recomputed, P["simple_slopes"]))
    add(
        "Simple slopes recomputed from Table 2",
        f"{recomputed} against reported {list(P['simple_slopes'])}",
        "consistent" if worst <= 0.05 else "flag",
        "0.65 + (-7.60) x synchrony level; differences within rounding of the levels",
    )
    z = P["b_interaction"] / P["se_interaction"]
    p = 2 * stats.norm.sf(abs(z))
    add(
        "Wald z and p for the interaction",
        f"z = {z:.2f}, p = {p:.4f} against reported p = {P['p_interaction']}",
        "consistent" if abs(p - P["p_interaction"]) < 0.001 else "flag",
        "B / SE, two-sided normal",
    )

    # Four readings of the SD of latent synchrony from what the paper prints.
    sd_routes = {
        "plotted levels (-0.05, 0.04, 0.13)": (P["sync_levels"][2] - P["sync_levels"][0]) / 2,
        "simple slopes at +/-1 SD": (P["simple_slopes"][0] - P["simple_slopes"][2]) / 2 / abs(P["b_interaction"]),
        "region-of-significance bound (0.19 is 1.54 SD above the mean)": (P["johnson_neyman_bound"] - P["sync_fixed"]) / P["johnson_neyman_bound_in_sd"],
        "Table 2 variance of 0.01": float(np.sqrt(P["sync_variance_table"])),
    }
    sync_sd = sd_routes["plotted levels (-0.05, 0.04, 0.13)"]
    sd_rounding = (float(np.sqrt(0.005)), float(np.sqrt(0.015)))  # a variance printed as 0.01 lies in [0.005, 0.015)
    add(
        "SD of latent synchrony, four readings",
        "; ".join(f"{v:.3f} from {k}" for k, v in sd_routes.items()),
        "derived",
        f"The paper prints the variance to two decimals, which alone allows {sd_rounding[0]:.3f} to {sd_rounding[1]:.3f}. "
        "The first reading is used below.",
    )

    scale = P["epds_sd"] / P["cbcl_sd"]
    std = {name: P["b_interaction"] * scale * sd for name, sd in (("sd_0.09", sync_sd), ("sd_0.10", np.sqrt(P["sync_variance_table"])))}
    std_se = P["se_interaction"] * scale * sync_sd
    add(
        "Standardized interaction",
        f"{std['sd_0.09']:.2f} (synchrony SD 0.09) or {std['sd_0.10']:.2f} (SD 0.10); SE about {std_se:.3f}",
        "derived",
        "B x SD(EPDS) x SD(synchrony) / SD(CBCL). The SE treats the three SDs as known.",
    )
    share = {k: v**2 for k, v in std.items()}
    lower = (abs(P["b_interaction"]) - 1.96 * P["se_interaction"]) * scale * sync_sd
    add(
        "Outcome variance the fitted interaction term would generate",
        f"{share['sd_0.09']:.0%} to {share['sd_0.10']:.0%} of the outcome's variance; {lower**2:.1%} at the end of the 95% interval nearer zero",
        "flag",
        "Square of the standardized interaction: a model-implied variance component for centred, independent, normal "
        "synchrony and EPDS. It is not an observed incremental R-squared, and the interval end holds the SDs fixed. "
        f"For scale, the squared correlation of EPDS with the outcome is {P['r_dep_outcome']**2:.1%}, a different kind of summary.",
    )

    std_mother = P["b_interaction_mother_model"] * scale * np.sqrt(P["sync_variance_mother_model"])
    add(
        "The second reported model (mother RSA on infant RSA)",
        f"standardized interaction about {std_mother:.2f} (B = {P['b_interaction_mother_model']}, SE = {P['se_interaction_mother_model']}, "
        f"synchrony variance {P['sync_variance_mother_model']})",
        "derived",
        "Same dyads and same RSA series with the roles swapped, so it is a second view of one dataset, not a replication.",
    )
    within_mother = P["between_var_mother"] * (1 - P["icc_mother"]) / P["icc_mother"]
    within_infant = P["between_var_infant"] * (1 - P["icc_infant"]) / P["icc_infant"]
    add(
        "Within-person RSA variance, a proxy",
        f"mother {within_mother:.2f}, infant {within_infant:.2f} (ln ms^2)^2",
        "derived",
        "between-person variance x (1 - ICC) / ICC. Two approximations: the ICCs come from baseline random-intercept "
        "models, while the between-person variances are read from Table 2, where they are first-epoch intercept variances "
        "of models that also contain time and the partner's RSA. And the infant figure is total within-person variance, "
        "slightly more than the residual variance the calculation needs.",
    )
    derived_args = (P["n_epochs"], sync_sd, float(np.sqrt(within_mother)), float(np.sqrt(within_infant)))
    plan = (PLANNING["sync_sd"], PLANNING["mother_within_sd"], PLANNING["infant_resid_sd"])
    rel_ols = design.slope_reliability(P["n_epochs"], *plan)
    rel_score = design.score_reliability(P["n_epochs"], *plan)
    # Sensitivity: every reading of the synchrony SD, the rounding band of the printed variance,
    # and within-person variances 25% lower or higher than the proxy.
    grid = [
        design.score_reliability(P["n_epochs"], sd, plan[1] * np.sqrt(fm), plan[2] * np.sqrt(fi))
        for sd in list(sd_routes.values()) + list(sd_rounding)
        for fm in (0.75, 1.0, 1.25)
        for fi in (0.75, 1.0, 1.25)
    ]
    rel_low, rel_high = float(min(grid)), float(max(grid))
    add(
        "Reliability of one dyad's synchrony score at 12 epochs: a planning estimate",
        f"{rel_score:.2f} for the precision-weighted score ({rel_ols:.2f} for a raw per-dyad OLS slope); "
        f"{rel_low:.2f} to {rel_high:.2f} across the readings and rounding of the synchrony SD and within-person variances 25% either way",
        "flag",
        "true slope variance / (true + sampling variance of a 12-epoch slope), with inputs rounded to "
        f"SD(synchrony) {plan[0]}, within-person SD of mother RSA {plan[1]} and residual SD of infant RSA {plan[2]}. "
        "Assumes independent epochs with constant residual variance and all 12 epochs usable. The paper does not report "
        "this reliability, and it cannot be recovered uniquely from what is printed. The actual value needs the data.",
    )
    fs_sd = (P["factor_score_range"][1] - P["factor_score_range"][0]) / _expected_range_in_sd(P["n_enrolled"])
    rel_range = (fs_sd / sync_sd) ** 2
    add(
        "A separate rough heuristic: the range of the published factor scores",
        f"{rel_range:.2f} (factor-score SD about {fs_sd:.3f} against latent SD {sync_sd:.2f})",
        "flag",
        "range / expected range of 166 normal draws gives a factor-score SD, and its squared ratio to the latent SD is a "
        "reliability. Assumes normal scores of equal precision. If the scores also used the outcome, this overstates the "
        "reliability of the physiology alone.",
    )
    sim_path = ROOT / "results" / "scenarios" / "published_null.json"
    rel_sim = None
    if sim_path.exists():
        rel_sim = json.loads(sim_path.read_text())["reliability_hat"]["mean"]
        add(
            "Check of the arithmetic by simulation",
            f"{rel_sim:.2f}",
            "derived",
            "mean estimated score reliability across synthetic cohorts generated with the same inputs. It confirms the "
            "formula, not the inputs, so it is not independent evidence.",
        )

    retro = {t: design.retrodesign(t, std_se) for t in (-0.15, -0.25, -0.50)}
    add(
        "Design analysis at the published standard error",
        "; ".join(f"true {t}: power {r.power:.0%}, exaggeration x{r.exaggeration:.1f}, wrong sign {r.wrong_sign:.1%}" for t, r in retro.items()),
        "flag",
        "Gelman and Carlin (2014) for a normally distributed estimate with SE 0.166 standardized. The true effect sizes are assumptions.",
    )
    threshold = stats.norm.ppf(0.975) * std_se
    add(
        "Smallest standardized estimate that reaches p < .05 at the published SE",
        f"{threshold:.2f}; the published estimate is {abs(std['sd_0.09']):.2f}",
        "derived",
        "1.96 x SE",
    )
    e50 = design.epochs_for_reliability(0.5, *plan)
    e80 = design.epochs_for_reliability(0.8, *plan)
    add(
        "Epochs needed for a reliable dyad-level score",
        f"{e50} epochs ({e50 * 15 / 60:.0f} min at 15 s) for 0.5; {e80} epochs ({e80 * 15 / 60:.0f} min) for 0.8",
        "derived",
        "inverting the reliability calculation with the planning inputs",
    )
    n12 = design.n_for_power(0.15, rel_score, other_r2=OTHER_R2)
    n120 = design.n_for_power(0.15, design.score_reliability(120, *plan), other_r2=OTHER_R2)
    enrol = lambda n: int(np.ceil(n / (1 - ENROL_LOSS)))  # noqa: E731
    add(
        "Dyads needed for 80% power at a true interaction of -0.15",
        f"{n12:,} with the outcome ({enrol(n12):,} enrolled) at 12 epochs; {n120:,} with the outcome ({enrol(n120):,} enrolled) at 120 epochs",
        "derived",
        f"(z_alpha + z_power)^2 x (1 - R^2) / (effect^2 x reliability) for the mean-structure analysis, with R^2 = {OTHER_R2:.2f} "
        f"for the main association; enrolment assumes {ENROL_LOSS:.0%} loss to follow-up",
    )

    # Conditional variance the fitted model attributes to synchrony, as a function of EPDS.
    def component(epds_sd_units: float) -> float:
        return float((P["b_sync"] + P["b_interaction"] * epds_sd_units * P["epds_sd"]) ** 2 * sync_sd**2)

    floor = -P["epds_mean"] / P["epds_sd"]  # an EPDS score of zero
    levels = {"-1 SD": -1.0, "mean": 0.0, "+1 SD": 1.0, "+2 SD": 2.0}
    var_component = {k: component(v) for k, v in levels.items()}
    var_component["EPDS of 0"] = component(floor)
    lowest_at = -P["b_sync"] / P["b_interaction"]  # in EPDS points from the mean
    average = float((P["b_sync"] ** 2 + P["b_interaction"] ** 2 * P["epds_sd"] ** 2) * sync_sd**2)
    add(
        "Outcome variance the fitted model attributes to unobserved synchrony, by EPDS level",
        "; ".join(f"{v:.1f} at {k}" for k, v in var_component.items())
        + f". Averaged over EPDS: {average:.1f} of a total outcome variance of {P['cbcl_sd']**2:.1f}",
        "flag",
        "(B_sync + B_interaction x EPDS)^2 x Var(synchrony), EPDS centred. The pattern is U-shaped with its lowest point "
        f"{abs(lowest_at):.1f} EPDS points {'below' if lowest_at < 0 else 'above'} the mean. A conditional variance above the overall "
        "variance at one EPDS level is not a contradiction: only the average is bounded. It is a prediction about how the "
        "spread of internalizing scores changes with maternal symptoms, which the existing data could be compared with. "
        "With 115 outcomes such a comparison would be noisy.",
    )
    return {
        "source": "Lan et al. 2024, PMC10932888, Table 1, Table 2 and Results text",
        "note": "Values under 'published' are printed in the paper. Every check is this project's computation under the stated "
        "assumptions, not a result reported by the authors and not a finding about the cohort.",
        "published": {k: list(v) if isinstance(v, tuple) else v for k, v in P.items()},
        "planning_inputs": PLANNING,
        "derived": {
            "sync_sd": sync_sd,
            "sync_sd_readings": sd_routes,
            "standardized_interaction": std["sd_0.09"],
            "standardized_se": std_se,
            "smallest_significant": float(threshold),
            "variance_share": share["sd_0.09"],
            "variance_share_lower": lower**2,
            "within_var_mother": within_mother,
            "within_var_infant": within_infant,
            "reliability_ols": rel_ols,
            "reliability_score": rel_score,
            "reliability_score_unrounded_inputs": design.score_reliability(*derived_args),
            "reliability_range": [rel_low, rel_high],
            "reliability_from_range": rel_range,
            "reliability_simulated": rel_sim,
            "epochs_for_half": e50,
            "epochs_for_080": e80,
            "n_needed_12_epochs": n12,
            "n_needed_120_epochs": n120,
            "n_enrolled_needed_120_epochs": enrol(n120),
            "variance_component_by_epds": var_component,
            "variance_component_average": average,
            "retrodesign": {str(t): {"power": r.power, "exaggeration": r.exaggeration, "wrong_sign": r.wrong_sign} for t, r in retro.items()},
        },
        "checks": checks,
    }
