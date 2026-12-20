"""Summaries of the Monte Carlo output: which comparisons are made, and the decision rule."""
import numpy as np
import pytest

from syncstress import scenarios, simulate
from syncstress.dgp import Params


def _rows(n, **columns):
    """n replicate rows. Each column is a constant or a sequence of length n."""
    cols = {k: (list(v) if np.ndim(v) else [v] * n) for k, v in columns.items()}
    return [{k: v[i] for k, v in cols.items()} for i in range(n)]


def _method(prefix, est, se, p, ok=1.0):
    return {f"{prefix}.ok": ok, f"{prefix}.est": est, f"{prefix}.se": se, f"{prefix}.p": p}


def test_coverage_is_reported_only_where_the_fit_targets_the_structural_effect():
    clean = Params(effect_interaction=-0.15)
    for name in ("latent_joint", "adjusted.latent_joint", "observer.latent_joint", "calibrated_two_stage",
                 "observer.calibrated_two_stage", "observer_adjusted.calibrated_two_stage"):
        assert simulate.estimates_structural(clean, name), name
    # The baseline has a noisy moderator on another scale, and re-paired mothers have no dyadic effect to estimate.
    for name in ("naive_two_stage", "surrogate.latent_joint", "surrogate.calibrated_two_stage", "surrogate_observer.calibrated_two_stage"):
        assert not simulate.estimates_structural(clean, name), name
    for change in (
        dict(dep_reliability=0.76), dict(attrition_child_logodds=0.4), dict(effect_hidden_moderator_interaction=-0.3),
        dict(effect_rsa_level_interaction=-0.25), dict(effect_task_reactivity_interaction=-0.25),
        dict(dep_to_sync=-0.3), dict(negaff_to_sync=0.5), dict(rsa_level_to_sync=0.4),
        # Found by an independent reviewer: none is set alone in a scenario, and each moves what the coefficient estimates.
        dict(ar1=0.3), dict(shared_task_sd=0.35), dict(attrition_dep_logodds=0.5), dict(negaff_sq_to_child=0.2),
    ):
        world = clean.with_(**change)
        assert not simulate.estimates_structural(world, "latent_joint"), change
        assert not simulate.estimates_structural(world, "observer.calibrated_two_stage"), change
    # A count scale or report bias changes the mother's score, not an independent informant's.
    for change in (dict(outcome_scale="count"), dict(informant_bias=0.15)):
        world = clean.with_(**change)
        assert not simulate.estimates_structural(world, "latent_joint"), change
        assert simulate.estimates_structural(world, "observer.latent_joint"), change

    rows = _rows(4, **_method("m", [-0.4, -0.1, 0.1, -0.2], 0.1, [0.001, 0.3, 0.3, 0.04]))
    with_target = simulate.summarize_method(rows, "m", -0.15, structural=True)
    assert with_target["coverage"]["rate"] == pytest.approx(0.5)  # -0.1 and -0.2 are within 1.96 SE of -0.15
    assert with_target["exaggeration"] == pytest.approx(0.3 / 0.15)
    other = simulate.summarize_method(rows, "m", -0.15, structural=False)
    assert "coverage" not in other and "exaggeration" not in other
    assert other["wrong_sign"]["rate"] == 0.0 and other["reject"]["rate"] == 0.5
    assert other["estimates_structural_effect"] is False


def test_a_fit_without_an_estimate_counts_as_not_significant_and_is_counted():
    rows = _rows(4, **_method("m", [-0.4, np.nan, np.nan, -0.2], [0.1, np.nan, np.nan, 0.1], [0.001, np.nan, np.nan, 0.04],
                              ok=[1.0, 0.0, 0.0, 1.0]))
    for r, reason in zip(rows, (None, "improper", "not_converged", None)):
        r["m.improper_seen"] = 1.0
        if reason:
            r[f"m.failed_{reason}"] = 1.0
    s = simulate.summarize_method(rows, "m", -0.15)
    assert s["failed"] == 2 and s["reject"]["rate"] == 0.5 and s["reject_fitted"]["rate"] == 1.0
    assert s["failed_reasons"] == {"boundary": 0, "improper": 1, "singular": 0, "not_converged": 1}


def _decision_rows(primary, adjusted, mother, repaired, permutation_p):
    """One row per cohort from (estimate, se, p) triples and the status of the one re-pairing."""
    rows = []
    for a, b, c, status, pp in zip(primary, adjusted, mother, repaired, permutation_p):
        row = {}
        row.update(_method("observer.calibrated_two_stage", *a))
        row.update(_method("observer_adjusted.calibrated_two_stage", *b))
        row.update(_method("calibrated_two_stage", *c))
        row["decision.repaired_status"] = float(simulate.REPAIRED_STATUS.index(status))
        row["decision.permutation_p"] = pp
        rows.append(row)
    return rows


NEG, NULL, POS = (-0.20, 0.05, 0.0001), (0.0, 0.05, 1.0), (0.20, 0.05, 0.0001)


def test_the_decision_rule_requires_every_condition_on_the_same_cohort():
    rows = _decision_rows(
        primary=[NEG, NEG, NEG, NEG, NEG, NULL, POS, (0.0, 0.2, 1.0), NEG, NEG],
        adjusted=[NEG, NULL, NEG, NEG, NEG, NULL, POS, NULL, NEG, NEG],
        mother=[NEG, NEG, (0.05, 0.05, 0.3), NEG, NEG, NULL, POS, NULL, NEG, NEG],
        repaired=["quiet", "quiet", "quiet", "significant", "quiet", "quiet", "quiet", "quiet", "collapse", "failure"],
        permutation_p=[0.05, 0.05, 0.05, 0.05, 0.30, 0.5, 0.05, 0.5, 0.05, 0.05],
    )
    d = simulate.decision_rates(rows)
    n = len(rows)
    assert d["condition_1_primary_negative_and_significant"]["rate"] == 7 / n  # a significant positive estimate is not support
    assert d["condition_3_survives_adjustment"]["rate"] == 6 / n
    assert d["condition_4_mother_report_same_sign"]["rate"] == 6 / n
    assert d["condition_2a_permutation_rejects"]["rate"] == 7 / n
    # A re-pairing with no synchrony variance left passes. One whose fit failed does not: it showed nothing either way.
    assert d["condition_2b_repaired_mothers_show_nothing"]["rate"] == 8 / n
    assert {k: v["rate"] for k, v in d["repaired_mothers"].items()} == {"failure": 1 / n, "collapse": 1 / n, "quiet": 7 / n, "significant": 1 / n}
    assert d["supported"]["rate"] == 2 / n  # the first cohort and the one whose re-pairing collapsed
    # Refuted: the 90% interval inside +/- 0.10. A zero estimate with SE 0.05 qualifies, with SE 0.2 it does not.
    assert d["refuted"]["rate"] == 1 / n
    assert d["neither_supported_nor_refuted"]["rate"] == 7 / n
    assert simulate.REFUTATION_BOUND == 0.10 and d["n_permutations"] == simulate.N_PERMUTATIONS


def test_condition_4_asks_for_the_sign_only_and_a_failed_primary_fit_decides_nothing():
    weak_negative = (-0.02, 0.05, 0.69)
    d = simulate.decision_rates(_decision_rows([NEG], [NEG], [weak_negative], ["quiet"], [0.05]))
    assert d["condition_4_mother_report_same_sign"]["rate"] == 1.0 and d["supported"]["rate"] == 1.0
    failed = _decision_rows([NEG], [NEG], [NEG], ["quiet"], [0.05])
    failed[0]["observer.calibrated_two_stage.ok"] = 0.0
    failed[0]["observer.calibrated_two_stage.est"] = failed[0]["observer.calibrated_two_stage.se"] = float("nan")
    d = simulate.decision_rates(failed)
    assert (d["supported"]["rate"], d["refuted"]["rate"], d["neither_supported_nor_refuted"]["rate"]) == (0.0, 0.0, 1.0)
    unadjusted_only = _decision_rows([NEG], [NEG], [NEG], ["quiet"], [0.05])
    unadjusted_only[0]["observer_adjusted.calibrated_two_stage.ok"] = 0.0
    assert simulate.decision_rates(unadjusted_only)["supported"]["rate"] == 0.0


def test_a_detectable_but_negligible_interaction_is_refuted_not_supported():
    """-0.05 with SE 0.02 is significantly below zero and its 90% interval lies inside +/- 0.10. Refutation takes priority."""
    tiny = (-0.05, 0.02, 0.0124)
    d = simulate.decision_rates(_decision_rows([tiny], [tiny], [tiny], ["quiet"], [0.05]))
    assert d["all_four_conditions"]["rate"] == 1.0 and d["significant_and_refuted"]["rate"] == 1.0
    assert (d["supported"]["rate"], d["refuted"]["rate"], d["neither_supported_nor_refuted"]["rate"]) == (0.0, 1.0, 0.0)


def test_supported_refuted_and_neither_partition_the_cohorts():
    rng = np.random.default_rng(0)
    n = 500
    triples = lambda: [(e, s, float(2 * (1 - 0.5 * (1 + np.tanh(abs(e / s) / 1.4))))) for e, s in zip(rng.normal(-0.05, 0.1, n), rng.uniform(0.01, 0.1, n))]  # noqa: E731
    rows = _decision_rows(triples(), triples(), triples(), rng.choice(simulate.REPAIRED_STATUS, n), rng.uniform(0, 1, n))
    d = simulate.decision_rates(rows)
    assert d["supported"]["rate"] + d["refuted"]["rate"] + d["neither_supported_nor_refuted"]["rate"] == pytest.approx(1.0)
    assert d["refuted"]["rate"] > 0 and d["significant_and_refuted"]["rate"] > 0


def test_the_refutation_boundary_is_the_90_percent_interval():
    def refuted(est, se):
        rows = _decision_rows([(est, se, 1.0)], [(est, se, 1.0)], [(est, se, 1.0)], ["quiet"], [0.5])
        return simulate.decision_rates(rows)["refuted"]["rate"] == 1.0

    assert refuted(0.0, 0.0607) and not refuted(0.0, 0.0609)  # 0.10 / 1.645 = 0.0608
    assert not refuted(0.0, 0.10 / 1.6448536)  # an interval that touches the bound is not inside it
    assert refuted(-0.05, 0.030) and not refuted(-0.05, 0.031)
    assert simulate.decision_rates([{"calibrated_two_stage.ok": 1.0}]) is None


def test_the_decision_battery_fits_the_models_the_rule_names(monkeypatch):
    """One synthetic cohort through the battery, recording which data, outcome and products each mean-structure fit used."""
    from syncstress import estimators as est

    real_fit, real_repair = est.calibrated_two_stage, simulate.surrogate_partners
    calls, repaired = [], []

    def recorded(data, outcome="y_mother", exposure="dep", covariates=(), moderator_controls=(), fit=None, first=None):
        result = real_fit(data, outcome, exposure, covariates, moderator_controls, fit, first)
        calls.append(dict(data=data, outcome=outcome, covariates=tuple(covariates), products=tuple(moderator_controls), result=result))
        return result

    def repair(data, rng):
        repaired.append(real_repair(data, rng))
        return repaired[-1]

    monkeypatch.setattr(est, "calibrated_two_stage", recorded)
    monkeypatch.setattr(simulate, "surrogate_partners", repair)
    params = Params(n_dyads=120, n_epochs=40, effect_dep=0.2, effect_interaction=-0.3)
    out = simulate.run_replicate((params, np.random.SeedSequence(5), "full"))

    def one(**want):
        found = [c for c in calls if all(c[k] == v for k, v in want.items())]
        assert len(found) == 1, want
        return found[0]

    real = [c for c in calls if c["data"] is not repaired[0]]
    # The synthetic primary fits carry no main-effect covariates: the third abbreviation of the planned rule.
    assert all(c["covariates"] == () for c in calls if c["outcome"] == "y_observer")
    primary = next(c for c in real if c["outcome"] == "y_observer" and not c["products"])
    adjusted = next(c for c in real if c["outcome"] == "y_observer" and c["products"])
    assert adjusted["products"] == ("infant_mean_rsa", "mother_mean_rsa", "neg_affect") == simulate.PRIMARY_ADJUSTMENT["moderator_controls"]
    assert out["observer.calibrated_two_stage.est"] == primary["result"].interaction
    # The re-paired control is the primary analysis on re-paired mothers: the informant outcome, not the mother's report.
    control = next(c for c in calls if c["data"] is repaired[0] and c["outcome"] == "y_observer")
    assert control["products"] == () and out["surrogate_observer.calibrated_two_stage.ok"] == float(control["result"].ok)
    status = simulate.REPAIRED_STATUS[int(out["decision.repaired_status"])]
    if control["result"].ok:
        assert status == ("significant" if control["result"].p < 0.05 else "quiet")
    else:
        assert status in ("collapse", "failure")
    mother_report = [c for c in calls if c["data"] is repaired[0] and c["outcome"] == "y_mother"]
    assert mother_report and (len(mother_report) == 1)


def test_the_smallest_effect_of_interest_is_on_the_primary_outcomes_scale():
    reliability = Params().observer_reliability
    assert scenarios.PRIMARY_STRUCTURAL * np.sqrt(reliability) == pytest.approx(scenarios.SMALLEST_EFFECT)
    primary = scenarios.BY_KEY["proposed_primary_signal"]
    assert primary.params.effect_interaction == scenarios.PRIMARY_STRUCTURAL and primary.battery == "full+decision"
    assert scenarios.BY_KEY["proposed_null"].battery == "full+decision"
    rows = _rows(2, **_method("latent_joint", -0.1, 0.1, 0.3), **_method("latent_joint_single", -0.1, 0.1, 0.3),
                 **_method("naive_two_stage", -0.1, 0.1, 0.3), **_method("calibrated_two_stage", -0.1, 0.1, 0.3))
    summary = simulate.summarize(rows, primary.params)
    assert summary["target_on_informant_scale"] == pytest.approx(-0.15)
