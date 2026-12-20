"""The synthetic generator: reproducible, calibrated to the published summary statistics, and labelled."""
import numpy as np
import pytest

from syncstress import dgp
from syncstress.dgp import Params, generate, surrogate_partners

BIG = Params(n_dyads=20_000, n_epochs=12, effect_dep=0.2)


def test_same_seed_same_data():
    a = generate(Params(), np.random.default_rng(7))
    b = generate(Params(), np.random.default_rng(7))
    np.testing.assert_array_equal(a.infant_rsa, b.infant_rsa)
    np.testing.assert_array_equal(a.y_mother, b.y_mother)


def test_shapes_follow_the_published_design():
    d = generate(Params(), np.random.default_rng(0))
    assert d.mother_rsa.shape == d.infant_rsa.shape == (166, 12)


def test_intraclass_correlations_match_the_published_ones():
    d = generate(BIG, np.random.default_rng(3))

    def icc(x):
        within = x.var(axis=1, ddof=1).mean()
        between = x.mean(axis=1).var(ddof=1) - within / x.shape[1]
        return between / (between + within)

    assert icc(d.infant_rsa) == pytest.approx(0.58, abs=0.04)
    assert icc(d.mother_rsa) == pytest.approx(0.57, abs=0.04)


def test_latent_outcome_has_unit_variance_whatever_the_effects():
    p = BIG.with_(effect_interaction=-0.5, genetic_to_child=0.25, adversity_to_child=0.2)
    d = generate(p, np.random.default_rng(4))
    assert d.truth["child"].var() == pytest.approx(1.0, abs=0.04)


def test_linear_scales_match_published_means_and_sds():
    d = generate(BIG, np.random.default_rng(5))
    assert d.dep.mean() == pytest.approx(7.45, abs=0.1)
    assert d.dep.std() == pytest.approx(4.48, abs=0.1)
    assert d.y_mother.mean() == pytest.approx(9.84, abs=0.15)
    assert d.y_mother.std() == pytest.approx(6.14, abs=0.15)
    assert np.corrcoef(d.dep, d.y_mother)[0, 1] == pytest.approx(0.20, abs=0.03)


def test_count_outcome_is_skewed_integer_and_calibrated():
    d = generate(BIG.with_(outcome_scale="count"), np.random.default_rng(6))
    y = d.y_mother
    assert np.all(y == np.round(y)) and y.min() >= 0 and y.max() <= dgp.CBCL_MAX
    assert y.mean() == pytest.approx(9.84, abs=0.3)
    assert y.std() == pytest.approx(6.14, abs=0.4)
    assert ((y - y.mean()) ** 3).mean() / y.std() ** 3 > 0.5


def test_attrition_removes_the_stated_share_of_outcomes_only():
    d = generate(BIG.with_(attrition_rate=0.31), np.random.default_rng(8))
    assert np.isnan(d.y_mother).mean() == pytest.approx(0.31, abs=0.02)
    assert not np.isnan(d.infant_rsa).any()
    np.testing.assert_array_equal(np.isnan(d.y_mother), np.isnan(d.y_observer))


def test_epoch_loss_hits_both_partners_together():
    d = generate(BIG.with_(epoch_loss_rate=0.08), np.random.default_rng(9))
    np.testing.assert_array_equal(np.isnan(d.mother_rsa), np.isnan(d.infant_rsa))
    assert np.isnan(d.infant_rsa).mean() == pytest.approx(0.08, abs=0.01)


def test_paternal_symptoms_have_no_path_to_the_child_except_shared_adversity():
    clean = generate(BIG, np.random.default_rng(10))
    assert abs(np.corrcoef(clean.paternal_dep, clean.truth["child"])[0, 1]) < 0.03
    shared = generate(BIG.with_(adversity_to_dep=0.4, adversity_to_child=0.3), np.random.default_rng(10))
    assert np.corrcoef(shared.paternal_dep, shared.truth["child"])[0, 1] > 0.08


def test_impossible_parameters_are_rejected():
    with pytest.raises(ValueError):
        generate(Params(genetic_to_dep=0.9, adversity_to_dep=0.9), np.random.default_rng(0))


def _mean_slope(d):
    w = d.mother_rsa - d.mother_rsa.mean(axis=1, keepdims=True)
    y = d.infant_rsa - d.infant_rsa.mean(axis=1, keepdims=True)
    return float((w * y).sum() / (w * w).sum())


def test_surrogate_pairing_removes_dyadic_coupling():
    p = Params(n_dyads=3000, n_epochs=40, sync_mean=0.30)
    d = generate(p, np.random.default_rng(11))
    s = surrogate_partners(d, np.random.default_rng(12))
    assert _mean_slope(d) == pytest.approx(0.30, abs=0.02)
    assert abs(_mean_slope(s)) < 0.02
    np.testing.assert_array_equal(s.infant_rsa, d.infant_rsa)
    assert not np.array_equal(s.mother_rsa, d.mother_rsa)


def test_surrogate_pairing_keeps_coupling_that_comes_from_the_task():
    p = Params(n_dyads=3000, n_epochs=40, sync_mean=0.0, shared_task_sd=0.5)
    d = generate(p, np.random.default_rng(13))
    s = surrogate_partners(d, np.random.default_rng(14))
    assert _mean_slope(d) > 0.2
    assert _mean_slope(s) == pytest.approx(_mean_slope(d), abs=0.03)
