"""The one-dataset battery and its file format."""
import json

import numpy as np
import pytest

from syncstress import analysis
from syncstress import estimators as est
from syncstress.dgp import Params, generate, shuffled_families


def _write(path, text):
    path.write_text(text)
    return path


def test_dataset_round_trip_keeps_values_and_missingness(tmp_path):
    p = Params(n_dyads=40, n_epochs=12, attrition_rate=0.3, epoch_loss_rate=0.1, effect_dep=0.2)
    data = generate(p, np.random.default_rng(1))
    epochs, dyads = analysis.write_dataset(data, tmp_path)
    assert epochs.name.startswith("SYNTHETIC") and dyads.name.startswith("SYNTHETIC")
    back = analysis.read_dataset(epochs, dyads, "maternal_symptoms", "child_internalizing")
    np.testing.assert_allclose(back.infant_rsa, data.infant_rsa, atol=1e-4)
    np.testing.assert_allclose(back.mother_rsa, data.mother_rsa, atol=1e-4)
    np.testing.assert_allclose(back.y_mother, data.y_mother, atol=1e-4)
    np.testing.assert_array_equal(np.isnan(back.y_mother), np.isnan(data.y_mother))
    assert hasattr(back, "infant_negative_affect")


def test_an_epoch_with_one_partner_missing_is_dropped_for_both(tmp_path):
    epochs = _write(tmp_path / "e.csv", "dyad_id,epoch,mother_rsa,infant_rsa\na,1,5.0,3.0\na,2,,3.1\na,3,5.2,\n")
    dyads = _write(tmp_path / "d.csv", "dyad_id,x,y\na,1,2\n")
    data = analysis.read_dataset(epochs, dyads, "x", "y")
    assert np.isnan(data.mother_rsa[0, 1:]).all() and np.isnan(data.infant_rsa[0, 1:]).all()
    assert data.mother_rsa[0, 0] == 5.0


@pytest.mark.parametrize(
    "epochs_text, dyads_text, message",
    [
        ("dyad_id,epoch,mother_rsa\na,1,5\n", "dyad_id,x,y\na,1,2\n", "needs columns"),
        ("dyad_id,epoch,mother_rsa,infant_rsa\na,1,5,3\n", "dyad_id,x\na,1\n", "no column 'y'"),
        ("dyad_id,epoch,mother_rsa,infant_rsa\na,1,5,3\n", "dyad_id,x,y\na,1,2\na,3,4\n", "repeats a dyad_id"),
        ("dyad_id,epoch,mother_rsa,infant_rsa\nb,1,5,3\n", "dyad_id,x,y\na,1,2\n", "absent from"),
        ("dyad_id,epoch,mother_rsa,infant_rsa\na,1,5,3\na,1,6,4\n", "dyad_id,x,y\na,1,2\n", "more than one row"),
        ("dyad_id,epoch,mother_rsa,infant_rsa\na,1,5,3\n", "dyad_id,x,y,mother_mean_rsa\na,1,2,3\n", "uses internally"),
    ],
)
def test_malformed_input_is_refused_with_a_reason(tmp_path, epochs_text, dyads_text, message):
    epochs, dyads = _write(tmp_path / "e.csv", epochs_text), _write(tmp_path / "d.csv", dyads_text)
    with pytest.raises(ValueError, match=message):
        analysis.read_dataset(epochs, dyads, "x", "y")


def test_a_dyad_with_no_exposure_keeps_its_physiology_and_leaves_the_outcome_model(tmp_path):
    """149 of the 166 dyads in the anchor study had a symptom score. Such data must be readable."""
    p = Params(n_dyads=80, n_epochs=24, effect_dep=0.2)
    data = generate(p, np.random.default_rng(6))
    epochs, dyads = analysis.write_dataset(data, tmp_path)
    lines = dyads.read_text().splitlines()
    header = lines[0].split(",")
    col = header.index("maternal_symptoms")
    for i in range(1, 11):
        cells = lines[i].split(",")
        cells[col] = ""
        lines[i] = ",".join(cells)
    dyads.write_text("\n".join(lines) + "\n")
    back = analysis.read_dataset(epochs, dyads, "maternal_symptoms", "child_internalizing")
    assert np.isnan(back.dep).sum() == 10
    report = analysis.analyze(back, seed=1, n_permutations=9, n_repairings=2)
    assert report["design"]["dyads"] == 80
    assert report["design"]["dyads_with_exposure"] == 70
    assert report["design"]["dyads_in_outcome_model"] <= 70


def test_battery_runs_with_covariates_and_their_products(tmp_path):
    """Regression test: covariates once crashed the re-pairing step and were ignored by the permutation test."""
    p = Params(n_dyads=120, n_epochs=24, effect_dep=0.2, attrition_rate=0.2)
    data = generate(p, np.random.default_rng(7))
    epochs, dyads = analysis.write_dataset(data, tmp_path)
    back = analysis.read_dataset(epochs, dyads, "maternal_symptoms", "child_internalizing")
    report = analysis.analyze(back, covariates=["infant_negative_affect"], interact=["infant_negative_affect"], seed=2, n_permutations=9, n_repairings=3)
    json.dumps(report)
    assert report["falsification"]["repaired_mothers"]["pairings"] == 3
    assert 0 < report["falsification"]["shuffled_family_permutation"]["p"] <= 1
    assert report["not_done_by_this_command"]
    with pytest.raises(ValueError):
        analysis.analyze(back, covariates=["no_such_column"], seed=2, n_permutations=9, n_repairings=2)


def test_shuffling_families_keeps_covariates_with_their_family():
    data = generate(Params(n_dyads=30, effect_dep=0.2), np.random.default_rng(8))
    data.extra_covariate = np.arange(30.0)
    shuffled = shuffled_families(data, np.random.default_rng(9))
    moved = {(round(d, 6), c) for d, c in zip(shuffled.dep, shuffled.extra_covariate)}
    assert moved == {(round(d, 6), c) for d, c in zip(data.dep, data.extra_covariate)}
    assert not np.array_equal(shuffled.extra_covariate, data.extra_covariate)


def test_shuffling_families_keeps_recordings_and_keeps_each_family_together():
    data = generate(Params(n_dyads=50, attrition_rate=0.3, effect_dep=0.2), np.random.default_rng(2))
    shuffled = shuffled_families(data, np.random.default_rng(3))
    np.testing.assert_array_equal(shuffled.mother_rsa, data.mother_rsa)
    np.testing.assert_array_equal(shuffled.infant_rsa, data.infant_rsa)
    assert not np.array_equal(shuffled.dep, data.dep)
    original = {(round(d, 6), None if np.isnan(y) else round(y, 6)) for d, y in zip(data.dep, data.y_mother)}
    moved = {(round(d, 6), None if np.isnan(y) else round(y, 6)) for d, y in zip(shuffled.dep, shuffled.y_mother)}
    assert original == moved


def test_battery_on_a_clear_synthetic_signal(tmp_path):
    p = Params(n_dyads=500, n_epochs=60, effect_dep=0.2, effect_interaction=-0.4)
    data = generate(p, np.random.default_rng(4))
    report = analysis.analyze(data, seed=5, n_permutations=19, n_repairings=4)
    json.dumps(report)  # must serialize
    assert report["design"]["dyads"] == 500
    assert 0.3 < report["synchrony"]["reliability_of_dyad_score"] < 0.6
    mean_only = report["interaction"]["mean_structure_only"]
    assert mean_only["fitted"] and mean_only["p"] < 0.001 and mean_only["interaction"] < -0.2
    assert report["falsification"]["shuffled_family_permutation"]["p"] == pytest.approx(0.05)
    control = report["falsification"]["repaired_mothers"]
    assert control["significant"] == 0 and control["failure"] == 0 and control["passes"]
    assert control["collapse"] + control["quiet"] == control["pairings"]
    assert any("not causal" in line.lower() or "none of this is causal" in line.lower() for line in report["reading"])


def test_battery_reports_when_the_latent_and_mean_structure_results_disagree():
    report = {
        "synchrony": {"reliability_of_dyad_score": 0.1, "epochs_for_reliability_0.5": 81},
        "interaction": {
            "latent_model": {"fitted": True, "interaction": -0.5, "p": 0.003},
            "mean_structure_only": {"fitted": True, "interaction": -0.05, "p": 0.8},
        },
        "falsification": {
            "shuffled_family_permutation": {"p": 0.4, "n_permutations": 199, "statistic": 6.0, "shuffled_median": 5.0},
            "repaired_mothers": {
                **est.repaired_control(["quiet"] * 20), "median_reliability": 0.0,
            },
            "outcome_variance_changes_with_exposure_p": 0.001,
        },
        "design_analysis_at_this_standard_error": {"-0.15": {"power": 0.15, "exaggeration": 2.7, "wrong_sign": 0.01}},
    }
    text = " ".join(analysis._reading(report))
    assert "They disagree" in text and "unconfirmed" in text
    assert "does not stand out" in text and "not evidence that family assignment is irrelevant" in text
    assert "spread of the outcome depends on the exposure" in text


def _minimal_report(latent, one_start):
    return {
        "synchrony": {"reliability_of_dyad_score": 0.1, "epochs_for_reliability_0.5": 81},
        "interaction": {
            "latent_model": latent,
            "latent_model_fitted_from_one_start": one_start,
            "mean_structure_only": {"fitted": True, "interaction": -0.05, "p": 0.8},
        },
        "falsification": {
            "shuffled_family_permutation": {"p": 0.4, "n_permutations": 199, "statistic": 6.0, "shuffled_median": 5.0},
            "repaired_mothers": {
                **est.repaired_control(["quiet"] * 20), "median_reliability": 0.0,
            },
            "outcome_variance_changes_with_exposure_p": 0.6,
        },
        "design_analysis_at_this_standard_error": {"-0.15": {"power": 0.15, "exaggeration": 2.7, "wrong_sign": 0.01}},
    }


def test_reading_says_when_the_answer_depends_on_the_starting_values():
    improper = {"fitted": False, "why": "the solution is improper: the likelihood is as high where ..."}
    estimate = {"fitted": True, "interaction": -0.5, "p": 0.003}
    text = " ".join(analysis._reading(_minimal_report(improper, estimate)))
    assert "gave no estimate: the solution is improper" in text
    assert "an estimate from one start and none from the multi-start search" in text and "neither should be relied on" in text
    text = " ".join(analysis._reading(_minimal_report(estimate, {"fitted": True, "interaction": 0.3, "p": 0.4})))
    assert "more than one mode" in text
    text = " ".join(analysis._reading(_minimal_report(estimate, dict(estimate))))
    assert "more than one mode" not in text and "neither should be relied on" not in text


def _small_dataset(tmp_path, seed=6, **changes):
    data = generate(Params(n_dyads=80, n_epochs=24, effect_dep=0.2).with_(**changes), np.random.default_rng(seed))
    return data, analysis.write_dataset(data, tmp_path)


def test_a_covariate_may_share_a_name_with_an_unused_internal_field(tmp_path):
    """A column called neg_affect used to be dropped without a word, because the reader already had a field of that name."""
    data, (epochs, dyads) = _small_dataset(tmp_path)
    dyads.write_text(dyads.read_text().replace("infant_negative_affect", "neg_affect"))
    back = analysis.read_dataset(epochs, dyads, "maternal_symptoms", "child_internalizing")
    np.testing.assert_allclose(back.neg_affect, data.neg_affect, atol=1e-4)
    report = analysis.analyze(back, n_permutations=3, n_repairings=2, covariates=("neg_affect",))
    assert report["design"]["covariates"] == ["neg_affect"]


def test_a_mother_whose_rsa_never_changes_is_set_aside_and_counted(tmp_path):
    data, _ = _small_dataset(tmp_path)
    data.mother_rsa = data.mother_rsa.copy()
    data.mother_rsa[3] = 5.0
    report = analysis.analyze(data, n_permutations=3, n_repairings=2)
    assert report["design"]["dyads_dropped_for_unidentified_slope"] == 1
    assert report["design"]["dyads"] == 79


def test_a_mother_whose_rsa_is_a_straight_line_in_time_does_not_crash_the_battery(tmp_path):
    data, _ = _small_dataset(tmp_path)
    data.mother_rsa = data.mother_rsa.copy()
    data.mother_rsa[0] = np.arange(data.mother_rsa.shape[1], dtype=float)
    report = analysis.analyze(data, n_permutations=3, n_repairings=2)
    assert report["design"]["dyads"] == 79 and report["design"]["dyads_dropped_for_unidentified_slope"] == 1


def test_an_outcome_that_does_not_vary_is_refused(tmp_path):
    data, _ = _small_dataset(tmp_path)
    data.y_mother = np.full_like(data.y_mother, 3.0)
    with pytest.raises(ValueError, match="does not vary"):
        analysis.analyze(data, n_permutations=3, n_repairings=2)


def test_too_few_complete_dyads_is_refused_before_any_fit(tmp_path):
    data, _ = _small_dataset(tmp_path)
    data.y_mother = data.y_mother.copy()
    data.y_mother[14:] = np.nan
    with pytest.raises(ValueError, match="only 14 dyads have usable RSA, the exposure, the outcome"):
        analysis.analyze(data, n_permutations=3, n_repairings=2)


def test_the_variance_check_uses_the_outcome_model_sample_and_its_covariates(tmp_path):
    from syncstress import estimators as est

    data, _ = _small_dataset(tmp_path)
    everyone = np.ones(80, bool)
    assert analysis._variance_trend(data, everyone, ()) == pytest.approx(est.variance_trend_test(data), rel=1e-9)
    # An outcome whose spread is explained by a covariate's mean effect: adjusting for it changes the answer.
    data.y_mother = data.y_mother + 8.0 * data.neg_affect * (data.dep > np.median(data.dep))
    data.signal = data.neg_affect * (data.dep > np.median(data.dep))
    assert analysis._variance_trend(data, everyone, ("signal",)) > analysis._variance_trend(data, everyone, ())
    half = np.arange(80) < 40
    assert analysis._variance_trend(data, half, ()) != analysis._variance_trend(data, everyone, ())


def test_no_design_analysis_is_printed_when_no_model_gave_an_estimate():
    none = {"fitted": False, "why": "the model could not be fitted to these data"}
    report = _minimal_report(none, none)
    report["interaction"]["mean_structure_only"] = dict(none)
    report["design_analysis_at_this_standard_error"] = {}
    text = " ".join(analysis._reading(report))
    assert "no design analysis is shown" in text and "nan" not in text.lower()


def test_the_repairing_check_follows_the_stated_rule_for_mixed_outcomes():
    """Collapse passes, a failure makes the control inconclusive, and significance is judged among the fits that exist."""
    estimate = {"fitted": True, "interaction": -0.5, "p": 0.003}
    report = _minimal_report(estimate, dict(estimate))

    def reading(statuses):
        report["falsification"]["repaired_mothers"] = {**est.repaired_control(statuses), "median_reliability": 0.0}
        return " ".join(analysis._reading(report))

    assert "Every re-pairing collapsed" in reading(["collapse"] * 20)
    text = reading(["collapse"] * 17 + ["significant"] * 3)
    assert "17 left a synchrony score" in text and "3 gave an estimate, of which 3 were significant" in text
    assert "not about the dyad" in text and "This control fails" in text
    assert "This control fails" in reading(["quiet"] * 14 + ["significant"] * 6)
    assert "this control passes" in reading(["quiet"] * 19 + ["significant"])
    assert "inconclusive" in reading(["quiet"] * 19 + ["failure"])
    # An independent reviewer's replay of the example: 11 collapsed, 7 quiet, 2 significant. Two of nine is within chance.
    control = est.repaired_control(["collapse"] * 11 + ["quiet"] * 7 + ["significant"] * 2)
    assert control["passes"] and control["chance_of_this_many_or_more_at_5_percent"] == pytest.approx(0.0712, abs=0.0005)
    assert not est.repaired_control(["collapse"] * 13 + ["quiet"] * 5 + ["significant"] * 2)["passes"]  # two of seven is not


def test_an_exposure_with_two_values_is_analysed_without_the_variance_check(tmp_path):
    data, _ = _small_dataset(tmp_path)
    data.dep = (np.arange(data.dep.size) % 2).astype(float)
    report = analysis.analyze(data, n_permutations=3, n_repairings=2)
    assert report["falsification"]["outcome_variance_changes_with_exposure_p"] is None
    assert "not tested" in " ".join(report["reading"])
    json.dumps(report)


def test_a_covariate_that_repeats_the_exposure_gives_no_estimate_and_says_why(tmp_path):
    data, _ = _small_dataset(tmp_path)
    data.neg_affect = data.dep.copy()
    report = analysis.analyze(data, n_permutations=3, n_repairings=2, covariates=("neg_affect",))
    entry = report["interaction"]["mean_structure_only"]
    assert not entry["fitted"] and "not identified" in entry["why"]
    assert not report["interaction"]["latent_model"]["fitted"]
    json.dumps(report)


def test_infant_series_that_never_move_give_no_estimate(tmp_path):
    data, _ = _small_dataset(tmp_path)
    data.infant_rsa = np.full_like(data.infant_rsa, 3.0)
    with pytest.raises(ValueError, match="infant RSA"):
        analysis.analyze(data, n_permutations=3, n_repairings=2)


def test_the_one_start_entry_is_the_one_start_fit_the_simulation_uses(tmp_path):
    from syncstress import estimators as est
    from syncstress.scenarios import PUBLISHED

    data = generate(PUBLISHED, np.random.default_rng(40))
    report = analysis.analyze(data, n_permutations=3, n_repairings=2)
    direct = analysis._estimate(est.latent_joint(data, thorough=False))
    shown = report["interaction"]["latent_model_fitted_from_one_start"]
    assert shown["fitted"] == direct["fitted"] and shown.get("nll") == pytest.approx(direct.get("nll"))


def test_an_improper_fit_is_reported_with_its_reason():
    from syncstress import estimators as est
    from syncstress.scenarios import PUBLISHED

    e = est.latent_joint(generate(PUBLISHED, np.random.default_rng(40)))
    shown = analysis._estimate(e)
    assert shown["fitted"] is False and shown["why"].startswith("the solution is improper") and shown["improper"] is True


def test_an_infinite_cell_is_read_as_missing(tmp_path):
    data, (epochs, dyads) = _small_dataset(tmp_path)
    lines = epochs.read_text().splitlines()
    header = lines[0].split(",")
    cells = lines[1].split(",")
    cells[header.index("mother_rsa")] = "inf"
    lines[1] = ",".join(cells)
    epochs.write_text("\n".join(lines) + "\n")
    back = analysis.read_dataset(epochs, dyads, "maternal_symptoms", "child_internalizing")
    assert np.isfinite(back.mother_rsa[~np.isnan(back.mother_rsa)]).all()
    assert np.isnan(back.mother_rsa).sum() == np.isnan(data.mother_rsa).sum() + 1
    analysis.analyze(back, n_permutations=3, n_repairings=2)


def test_a_covariate_that_does_not_vary_is_refused(tmp_path):
    data, _ = _small_dataset(tmp_path)
    data.neg_affect = np.ones_like(data.neg_affect)
    with pytest.raises(ValueError, match="covariate 'neg_affect' does not vary"):
        analysis.analyze(data, n_permutations=3, n_repairings=2, covariates=("neg_affect",))


def test_infant_series_that_move_only_outside_the_outcome_model_are_refused(tmp_path):
    """One dyad without an outcome and with a moving infant series used to be enough to pass the check."""
    data, _ = _small_dataset(tmp_path)
    moving = data.infant_rsa[0].copy()
    data.infant_rsa = np.full_like(data.infant_rsa, 3.0)
    data.infant_rsa[0] = moving
    data.y_mother = data.y_mother.copy()
    data.y_mother[0] = np.nan
    with pytest.raises(ValueError, match="in the outcome model"):
        analysis.analyze(data, n_permutations=3, n_repairings=2)


def test_the_battery_needs_at_least_one_re_pairing(tmp_path):
    data, _ = _small_dataset(tmp_path)
    with pytest.raises(ValueError, match="at least one re-pairing"):
        analysis.analyze(data, n_permutations=3, n_repairings=0)


def test_an_outcome_the_exposure_reproduces_exactly_reports_no_variance_check(tmp_path):
    data, _ = _small_dataset(tmp_path)
    data.y_mother = 2 * data.dep + 1
    mask = ~np.isnan(data.y_mother)
    assert analysis._variance_trend(data, mask, ()) is None


def test_the_report_says_what_the_mean_structure_error_includes(tmp_path):
    data, _ = _small_dataset(tmp_path, effect_interaction=-0.3)
    entry = analysis.analyze(data, n_permutations=3, n_repairings=2)["interaction"]["mean_structure_only"]
    assert entry["fitted"] and "first-stage" in entry["se_is"]
    assert entry["se"] >= 0.9 * entry["se_ignoring_first_stage"]
