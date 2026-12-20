"""Estimators checked against independent calculations and against known truth."""
from dataclasses import replace

import numpy as np
import pytest
import statsmodels.api as sm
from scipy import stats

from syncstress import design
from syncstress import estimators as est
from syncstress.dgp import Params, generate, surrogate_partners


def test_ols_matches_statsmodels_classical_and_hc3():
    rng = np.random.default_rng(0)
    X = np.column_stack([np.ones(80), rng.standard_normal((80, 3))])
    y = X @ np.array([1.0, 0.5, -0.3, 0.0]) + rng.standard_normal(80) * (1 + np.abs(X[:, 1]))
    ref = sm.OLS(y, X).fit()
    beta, se, df = est.ols(X, y, robust=False)
    np.testing.assert_allclose(beta, ref.params, rtol=1e-9)
    np.testing.assert_allclose(se, ref.bse, rtol=1e-9)
    assert df == ref.df_resid
    _, se_hc3, _ = est.ols(X, y, robust=True)
    np.testing.assert_allclose(se_hc3, ref.get_robustcov_results("HC3").bse, rtol=1e-9)


def _dense(theta, mother, infant):
    """Design matrix and marginal covariance for one dyad, built the slow obvious way."""
    gamma, L, s2 = est._unpack_level1(theta)
    T = mother.size
    X = np.column_stack([mother - mother.mean(), np.ones(T), np.arange(T) - (T - 1) / 2])
    return X, gamma, L, s2


THETA = np.array([0.05, 3.0, 0.01, np.log(0.12), 0.0, np.log(0.6), 0.0, 0.0, np.log(0.04), np.log(0.3)])
THETA_CORR = THETA.copy()
THETA_CORR[[4, 6, 7]] = [0.2, -0.01, 0.02]


@pytest.mark.parametrize("theta", [THETA, THETA_CORR], ids=["uncorrelated", "correlated"])
def test_level1_likelihood_matches_multivariate_normal(theta):
    d = generate(Params(n_dyads=6, n_epochs=9), np.random.default_rng(1))
    ll, m, v = est._level1_terms(theta, est.level1_stats(d.mother_rsa, d.infant_rsa))
    for j in range(6):
        X, gamma, L, s2 = _dense(theta, d.mother_rsa[j], d.infant_rsa[j])
        V = X @ L @ L.T @ X.T + s2 * np.eye(9)
        r = d.infant_rsa[j] - X @ gamma
        assert ll[j] == pytest.approx(stats.multivariate_normal(np.zeros(9), V).logpdf(r), rel=1e-9)
        gain = (X @ L)[:, 0] @ np.linalg.inv(V)
        assert m[j] == pytest.approx(gain @ r, rel=1e-8, abs=1e-10)
        assert v[j] == pytest.approx(1 - gain @ (X @ L)[:, 0], rel=1e-8)


def test_joint_likelihood_matches_one_big_multivariate_normal():
    """The critical derivation: Y | RSA series is normal with mean W a + C m and variance C^2 v + s2e.

    Checked against the joint (T+1)-dimensional normal of the RSA series and the outcome.
    """
    d = generate(Params(n_dyads=5, n_epochs=8), np.random.default_rng(2))
    l1 = est.level1_stats(d.mother_rsa, d.infant_rsa)
    yz = np.array([0.3, -1.1, 0.8, 0.1, 2.0])
    dz = np.array([-0.5, 1.2, 0.4, -1.8, 0.9])
    W = np.column_stack([np.ones(5), dz])
    alpha, c0, c1, log_s2e = np.array([0.1, 0.2]), -0.3, 0.45, np.log(0.7)
    theta = np.concatenate([THETA_CORR, alpha, [c0, c1, log_s2e]])
    got = est._joint_terms(theta, l1, yz, W, dz, np.ones(5, bool), hetero=False)
    for j in range(5):
        X, gamma, L, s2 = _dense(THETA_CORR, d.mother_rsa[j], d.infant_rsa[j])
        C = c0 + c1 * dz[j]
        load = (X @ L)[:, 0] * C  # Cov(rsa series, outcome)
        V = np.block(
            [[X @ L @ L.T @ X.T + s2 * np.eye(8), load[:, None]], [load[None, :], np.array([[C**2 + np.exp(log_s2e)]])]]
        )
        resid = np.concatenate([d.infant_rsa[j] - X @ gamma, [yz[j] - W[j] @ alpha]])
        assert got[j] == pytest.approx(stats.multivariate_normal(np.zeros(9), V).logpdf(resid), rel=1e-9)


def test_level1_fit_agrees_with_statsmodels_mixedlm():
    """Independent software check of the multilevel synchrony model (uncorrelated random effects)."""
    import pandas as pd

    p = Params(n_dyads=150, n_epochs=30, sync_sd=0.25, time_slope_sd=0.0)
    d = generate(p, np.random.default_rng(3))
    fit = est.fit_level1(est.level1_stats(d.mother_rsa, d.infant_rsa))
    T = p.n_epochs
    centered = d.mother_rsa - d.mother_rsa.mean(axis=1, keepdims=True)
    frame = pd.DataFrame(
        {
            "infant": d.infant_rsa.ravel(),
            "mother": centered.ravel(),
            "time": np.tile(np.arange(T) - (T - 1) / 2, p.n_dyads),
            "dyad": np.repeat(np.arange(p.n_dyads), T),
        }
    )
    model = sm.MixedLM.from_formula(
        "infant ~ mother + time", frame, groups="dyad", re_formula="1", vc_formula={"mother": "0 + mother"}
    )
    ref = model.fit(reml=False, method="lbfgs")
    assert fit.sync_mean == pytest.approx(ref.params["mother"], abs=0.004)
    assert fit.sync_sd == pytest.approx(np.sqrt(ref.vcomp[0]), abs=0.02)
    assert fit.resid_sd == pytest.approx(np.sqrt(ref.scale), rel=0.02)


def test_large_clean_sample_recovers_the_interaction():
    p = Params(n_dyads=3000, n_epochs=60, effect_dep=0.2, effect_interaction=-0.30)
    d = generate(p, np.random.default_rng(4))
    fit = est.fit_level1(est.level1_stats(d.mother_rsa, d.infant_rsa))
    truth = np.corrcoef(fit.s_mean, d.truth["sync"])[0, 1] ** 2
    assert fit.reliability == pytest.approx(truth, abs=0.04)
    assert fit.sync_sd == pytest.approx(0.09, abs=0.01)
    calibrated = est.calibrated_two_stage(d, fit=fit)
    latent = est.latent_joint(d, fit=fit, lrt=False)
    naive = est.naive_two_stage(d)
    assert calibrated.interaction == pytest.approx(-0.30, abs=0.08)
    assert latent.interaction == pytest.approx(-0.30, abs=0.08)
    # the baseline is attenuated by the square root of the OLS slope reliability
    expected = -0.30 * np.sqrt(design.slope_reliability(60, 0.09, 0.70, 0.55))
    assert naive.interaction == pytest.approx(expected, abs=0.05)
    assert abs(naive.interaction) < abs(calibrated.interaction)


def test_estimated_reliability_matches_design_arithmetic_at_the_published_design():
    p = Params(n_dyads=4000, n_epochs=12)
    d = generate(p, np.random.default_rng(5))
    fit = est.fit_level1(est.level1_stats(d.mother_rsa, d.infant_rsa))
    assert fit.reliability == pytest.approx(design.score_reliability(12, 0.09, 0.70, 0.55), abs=0.03)
    assert fit.reliability < 0.2


def test_dyads_with_too_few_epochs_are_dropped_not_guessed():
    d = generate(Params(n_dyads=60, n_epochs=12), np.random.default_rng(6))
    d.infant_rsa[0, :9] = np.nan
    d.mother_rsa[0, :9] = np.nan
    l1 = est.level1_stats(d.mother_rsa, d.infant_rsa)
    assert not l1.usable[0] and l1.usable[1:].all()
    assert np.isnan(est.per_dyad_slopes(l1)[0])
    assert np.isnan(est.fit_level1(l1).s_mean[0])


def test_moderated_ols_refuses_a_constant_moderator():
    d = generate(Params(n_dyads=60), np.random.default_rng(7))
    out = est._moderated_ols("x", d, "y_mother", "dep", np.zeros(60), (), (), robust=True)
    assert not out.ok and not out.significant


def test_variance_trend_test_sees_a_fan_and_ignores_a_flat_outcome():
    flat = generate(Params(n_dyads=4000, effect_dep=0.2), np.random.default_rng(8))
    fan = generate(Params(n_dyads=4000, effect_dep=0.2, effect_interaction=-0.5), np.random.default_rng(8))
    assert est.variance_trend_test(flat) > 0.01
    assert est.variance_trend_test(fan) < 1e-6


def test_surrogate_control_separates_dyadic_from_task_driven_moderation():
    """Negative control: a moderator that survives re-pairing mothers is not dyadic."""
    base = Params(n_dyads=1500, n_epochs=120, effect_dep=0.2)
    dyadic = generate(base.with_(effect_interaction=-0.3), np.random.default_rng(9))
    task = generate(
        base.with_(shared_task_sd=0.35, task_reactivity_sd=0.4, effect_task_reactivity_interaction=-0.3),
        np.random.default_rng(9),
    )
    rng = np.random.default_rng(10)
    assert est.calibrated_two_stage(dyadic).p < 0.001
    # With re-paired mothers there is no between-dyad synchrony variance left, so the
    # estimator declines to fit or finds nothing.
    repaired = est.calibrated_two_stage(surrogate_partners(dyadic, rng))
    assert repaired.reliability < 0.05 and not repaired.significant
    assert est.calibrated_two_stage(task).p < 0.001
    assert est.calibrated_two_stage(surrogate_partners(task, rng)).p < 0.001


def test_moderator_controls_remove_a_competing_moderator():
    """Keller (2014): the competing moderator must enter as a product with the exposure."""
    p = Params(
        n_dyads=3000, n_epochs=120, effect_dep=0.2, effect_rsa_level_interaction=-0.3, rsa_level_to_sync=0.5
    )
    d = generate(p, np.random.default_rng(11))
    fit = est.fit_level1(est.level1_stats(d.mother_rsa, d.infant_rsa))
    plain = est.calibrated_two_stage(d, fit=fit)
    main_only = est.calibrated_two_stage(d, fit=fit, covariates=("infant_mean_rsa",))
    full = est.calibrated_two_stage(d, fit=fit, moderator_controls=("infant_mean_rsa",))
    assert plain.p < 0.001 and plain.interaction < -0.08
    assert main_only.p < 0.001
    assert abs(full.interaction) < 0.07 and full.p > 0.01


def _published_cohort(seed, **changes):
    from syncstress.scenarios import PUBLISHED

    return generate(PUBLISHED.with_(**changes), np.random.default_rng(seed))


def test_multi_start_search_is_never_worse_than_a_single_start_and_sometimes_better():
    """The likelihood has several modes at the published design. In these cohorts one start stops short."""
    gains = []
    for seed in (122, 132, 152):
        data = _published_cohort(seed, effect_hidden_moderator_interaction=-0.30)
        joint = est._joint_setup(data, "y_mother", "dep", (), (), False, False, None)
        _, ok, _, searched = est._fit_joint(joint, thorough=True)
        _, ok1, _, single = est._fit_joint(joint, thorough=False)
        assert ok and ok1
        assert searched["nll"] <= single["nll"] + 1e-6
        gains.append(single["nll"] - searched["nll"])
    assert max(gains) > 0.2


def test_likelihood_ratio_statistic_is_never_negative_and_the_null_is_nested():
    for seed in (40, 41, 44):
        joint = est._joint_setup(_published_cohort(seed), "y_mother", "dep", (), (), False, False, None)
        theta, ok, _, info, lrt = est._fit_with_null(joint)
        null, ok0, _, info0 = est._fit_joint(joint, restrict=True, extra_starts=(theta,))
        assert ok and ok0 and lrt >= 0
        assert null[joint.i_c1] == 0.0
        assert info["nll"] <= info0["nll"] + 1e-6


def test_an_improper_solution_is_never_reported_as_an_estimate():
    """Regression test. With an unreliable score the likelihood can peak where the outcome's residual variance is zero.

    Seed 40 is such a cohort. The search finds the collapsed solution. A single start stops on the flat
    ridge that leads to it, or at its collapsed end, with the same likelihood. Neither is an estimate.
    """
    data = _published_cohort(40)
    joint = est._joint_setup(data, "y_mother", "dep", (), (), False, False, None)
    for thorough in (True, False):
        e = est.latent_joint(data, thorough=thorough)
        assert not e.ok and e.extra["improper"] is True and e.extra["improper_seen"] >= 1
        assert np.isnan(e.interaction) and not e.significant
    stopped, ok, _, info = est._fit_with_null(joint, thorough=False)[:4]
    assert ok and joint.improper(stopped) == (True, True)
    if joint.proper(stopped):
        # Where a single start stops on the flat ridge depends on the platform's arithmetic. When it stops short of
        # the bound, the collapsed end of the ridge must lie further out and fit as well.
        end = joint.ridge_end(stopped)
        assert not joint.proper(end) and abs(end[joint.i_c0]) > abs(stopped[joint.i_c0])


def test_an_ordinary_solution_is_not_called_improper():
    data = _published_cohort(41)
    e = est.latent_joint(data)
    assert e.ok and e.extra["improper"] is False
    big = generate(Params(n_dyads=600, n_epochs=60, effect_dep=0.2, effect_interaction=-0.3), np.random.default_rng(3))
    e = est.latent_joint(big)
    assert e.ok and e.extra["improper"] is False and e.interaction == pytest.approx(-0.3, abs=0.1)


def test_an_estimate_is_given_only_at_a_stationary_point_with_positive_curvature(monkeypatch):
    data = _published_cohort(41)
    e = est.latent_joint(data)
    assert e.ok and e.extra["converged"] is True
    assert 0 <= e.extra["newton_decrement"] <= est.CONVERGENCE_DECREMENT
    # The same solution under a test it cannot pass: no estimate, and the reason is recorded.
    monkeypatch.setattr(est, "CONVERGENCE_DECREMENT", -1.0)
    refused = est.latent_joint(data)
    assert not refused.ok and refused.extra["not_converged"] is True and refused.extra["converged"] is False
    assert np.isnan(refused.interaction) and not refused.significant


def _with_an_isolated_dyad(seed: int = 41, row: int = 125):
    """A cohort in which one dyad has the largest possible exposure, the case an independent review constructed."""
    data = _published_cohort(seed)
    data.dep, data.y_mother = data.dep.copy(), data.y_mother.copy()
    data.dep[row], data.y_mother[row] = 30.0, 16.0
    return data


def test_without_a_variance_bound_the_likelihood_rewards_fitting_one_dyad_exactly(monkeypatch):
    data = _with_an_isolated_dyad()
    bounded = est.latent_joint(data)
    assert bounded.ok and bounded.extra["improper"] is False
    # Lower the bound to almost nothing: a solution that fits the isolated dyad exactly now has the higher likelihood.
    monkeypatch.setattr(est, "RESIDUAL_FLOOR", float(np.exp(-12.0)))
    loose = est.latent_joint(data)
    assert not loose.ok and loose.extra["improper"] is True
    assert loose.extra["nll"] < bounded.extra["nll"] - 1.0
    joint = est._joint_setup(data, "y_mother", "dep", (), (), False, False, None)
    theta = est._fit_joint(joint)[0]
    C = theta[joint.i_c0] + theta[joint.i_c1] * joint.dz
    assert np.abs(C[joint.have_y]).min() < 1e-3  # the coefficient of latent synchrony is zero at one dyad's exposure
    assert theta[joint.i_c1 + 1] < np.log(1e-4)


def test_the_bound_makes_the_search_insensitive_to_where_the_bound_is(monkeypatch):
    data = _with_an_isolated_dyad()
    found = {}
    for floor in (0.001, 0.01, 0.05):
        monkeypatch.setattr(est, "RESIDUAL_FLOOR", floor)
        e = est.latent_joint(data)
        found[floor] = (e.ok, round(e.interaction, 4))
    assert len(set(found.values())) == 1 and found[0.01][0]


def test_root_start_puts_one_dyad_on_the_bound_with_its_outcome_fitted():
    data = _with_an_isolated_dyad()
    joint = est._joint_setup(data, "y_mother", "dep", (), (), False, False, None)
    largest, smallest = joint.extreme_dyads()
    assert joint.dz[largest] == joint.dz[joint.have_y].max() and joint.dz[smallest] == joint.dz[joint.have_y].min()
    x = joint.root_start(largest, 1.0)
    k = joint.W.shape[1]
    assert x[joint.i_c0] + x[joint.i_c1] * joint.dz[largest] == pytest.approx(0.0, abs=1e-12)
    assert joint.W[largest] @ x[10 : 10 + k] == pytest.approx(joint.yz[largest])
    assert not joint.proper(x)
    assert len(joint.extreme_dyads(3)) == 6


def test_a_variance_function_on_the_bound_is_improper_too():
    # An exposure-dependent residual variance can reach the bound for most dyads while its intercept looks ordinary.
    e = est.latent_joint(_published_cohort(45), hetero=True, lrt=False)
    assert not e.ok and e.extra["improper"] is True
    joint = est._joint_setup(_published_cohort(45), "y_mother", "dep", (), (), True, False, None)
    theta = joint.start.copy()
    assert joint.proper(theta)
    theta[joint.i_c1 + 3] = -3.0  # variance falling steeply away from the mean exposure
    assert not joint.proper(theta)


def test_variance_slopes_are_limited_so_a_spike_in_the_exposure_is_not_in_the_model():
    """An independent reviewer's case: slopes near -277 put 101 of 114 dyads on the bound and beat the search by 0.75."""
    data = _published_cohort(42)
    joint = est._joint_setup(data, "y_mother", "dep", (), (), True, False, None)
    found = est.latent_joint(data, hetero=True, lrt=False)
    start = joint.start.copy()
    start[-5:] = [0.7, 0.0, 0.0, 0.0, -2.0]
    other, ok, _, _ = est._minimize(joint.nll, start, fixed=joint.fixed)
    assert ok and found.extra["nll"] <= joint.nll(other) + 0.05
    # Slopes beyond the limit do not change the likelihood, and a fit resting on the limit is not proper.
    beyond = other.copy()
    beyond[joint.i_c1 + 2 : joint.i_c1 + 4] = (150.0, -277.0)
    at_limit = other.copy()
    at_limit[joint.i_c1 + 2 : joint.i_c1 + 4] = (est.HETERO_SLOPE_LIMIT, -est.HETERO_SLOPE_LIMIT)
    assert joint.nll(beyond) == pytest.approx(joint.nll(at_limit))
    assert not joint.proper(at_limit)


def test_the_likelihood_ratio_statistic_is_recomputed_when_newton_steps_move_the_solution(monkeypatch):
    data = _published_cohort(41)
    settled = est.latent_joint(data)
    real = est._fit_with_null

    handed = {}

    def nudged(joint, thorough=True):
        """The search's answer moved off the optimum, with the statistic that belongs to the moved point."""
        theta, ok, free, info, _ = real(joint, thorough)
        theta = theta.copy()
        theta[10] += 0.02  # the outcome intercept
        handed["nll"] = float(joint.nll(theta))
        handed["lrt"] = 2 * (info["null_nll"] - handed["nll"])
        return theta, ok, free, {**info, "nll": handed["nll"]}, handed["lrt"]

    monkeypatch.setattr(est, "_fit_with_null", nudged)
    refined = est.latent_joint(data)
    assert refined.ok and refined.extra["refined"] is True
    assert refined.extra["nll"] == pytest.approx(settled.extra["nll"], abs=1e-4)
    assert refined.extra["lrt"] == pytest.approx(2 * (refined.extra["null_nll"] - refined.extra["nll"]), abs=1e-9)
    assert refined.extra["lrt"] == pytest.approx(settled.extra["lrt"], abs=1e-3)
    assert refined.extra["lrt"] - handed["lrt"] > 0.02  # the statistic handed in described a worse point

    # The same when the curvature fails after a step: no estimate, and diagnostics for the point reached.
    hessian, calls = est._numerical_hessian, []

    def fails_second_time(f, x, h, free):
        calls.append(1)
        H = hessian(f, x, h, free)
        return -H if len(calls) == 2 else H

    monkeypatch.setattr(est, "_numerical_hessian", fails_second_time)
    stopped = est.latent_joint(data)
    assert not stopped.ok and stopped.extra["singular"] and stopped.extra["refined"] is True
    assert stopped.extra["nll"] < handed["nll"] - 0.01
    assert stopped.extra["lrt"] == pytest.approx(2 * (stopped.extra["null_nll"] - stopped.extra["nll"]), abs=1e-9)


def test_a_dyad_whose_regression_is_not_identified_is_not_usable():
    data = _published_cohort(41)
    data.mother_rsa = data.mother_rsa.copy()
    data.mother_rsa[0] = np.arange(12.0)  # a straight line in time: collinear with the time trend
    data.mother_rsa[1] = 5.0  # constant
    l1 = est.level1_stats(data.mother_rsa, data.infant_rsa)
    assert not l1.usable[0] and not l1.usable[1] and l1.usable[2:].all()
    assert est.fit_level1(l1).ok and np.isnan(est.per_dyad_slopes(l1)[:2]).all()


def test_a_regression_that_is_not_identified_is_refused_not_inverted():
    """An independent reviewer's case: one dyad carries the whole exposure, and the adjusted fit gave p = 3e-184."""
    data = generate(Params(n_dyads=40, n_epochs=30, effect_dep=0.2, effect_interaction=-0.25), np.random.default_rng(129))
    data.dep = (np.arange(40) == 0).astype(float)
    for fitted in (
        est.calibrated_two_stage(data),
        est.calibrated_two_stage(data, moderator_controls=("infant_mean_rsa", "mother_mean_rsa")),
        est.naive_two_stage(data),
    ):
        assert not fitted.ok and fitted.extra.get("rank_deficient") and not np.isfinite(fitted.p)
    rng = np.random.default_rng(0)
    x = rng.normal(size=50)
    binary = (np.arange(50) % 2).astype(float)
    y = rng.normal(size=50)
    for design in (
        np.column_stack([np.ones(50), x, x]),  # a covariate that repeats the exposure
        np.column_stack([np.ones(50), binary, binary**2]),  # a binary exposure and its square
        np.column_stack([np.ones(3), x[:3], y[:3]]),  # no residual degrees of freedom
        np.column_stack([np.ones(50), x, np.zeros(50)]),  # an empty column
    ):
        with pytest.raises(est.RankDeficient):
            est.ols(design, y[: len(design)], robust=False)
    with pytest.raises(est.RankDeficient):  # one observation fixes a coefficient: HC3 divides by zero there
        est.ols(np.column_stack([np.ones(50), x, np.arange(50) == 7]), y, robust=True)
    beta, se, df = est.ols(np.column_stack([np.ones(50), x]), y, robust=True)
    assert np.isfinite(beta).all() and np.isfinite(se).all() and df == 48
    assert np.isnan(est.variance_trend_test(generate(Params(n_dyads=60, n_epochs=12), rng).__class__(**{
        **generate(Params(n_dyads=60, n_epochs=12), np.random.default_rng(3)).__dict__, "dep": (np.arange(60) % 2).astype(float)
    })))


def test_infant_series_that_never_move_give_no_moderator():
    data = _published_cohort(41)
    data.infant_rsa = np.full_like(data.infant_rsa, 3.0)
    assert not est.naive_two_stage(data).ok and not est.calibrated_two_stage(data).ok


def test_one_rule_classifies_a_repaired_analysis_for_the_simulation_and_the_command():
    data = _published_cohort(41)
    fit = est.fit_level1(est.level1_stats(data.mother_rsa, data.infant_rsa))
    estimate = est.calibrated_two_stage(data, fit=fit)
    assert est.repaired_status(fit, estimate) in ("quiet", "significant")
    from dataclasses import replace

    assert est.repaired_status(replace(fit, ok=False), estimate) == "failure"
    assert est.repaired_status(replace(fit, reliability=0.0074), estimate) == "collapse"  # some slope variance, no usable score
    assert est.repaired_status(fit, replace(estimate, ok=False)) == "failure"
    assert est.repaired_status(fit, replace(estimate, p=np.nan)) == "failure"
    assert est.repaired_status(fit, replace(estimate, p=0.049)) == "significant"
    assert est.repaired_status(fit, replace(estimate, p=0.05)) == "quiet"
    # With one re-pairing the rule is: collapse or quiet passes.
    assert [est.repaired_control([s])["passes"] for s in est.REPAIRED_STATUS] == [False, True, True, False]
    assert not est.repaired_control([])["passes"] and est.repaired_control(["collapse"] * 20)["passes"]
    assert not est.repaired_control(["quiet"] * 19 + ["failure"])["passes"]


def test_a_regression_on_a_constant_outcome_is_refused():
    data = _published_cohort(41)
    data.y_mother = np.where(np.isnan(data.y_mother), np.nan, 7.0)
    assert not est.naive_two_stage(data).ok and not est.calibrated_two_stage(data).ok


def test_one_start_with_the_null_model_fitted_finds_the_improper_solution_the_bare_start_misses():
    data = _published_cohort(40)
    with_null = est.latent_joint(data, thorough=False)
    bare = est.latent_joint(data, thorough=False, lrt=False)
    assert not with_null.ok and with_null.extra["improper"] is True
    assert with_null.extra["nll"] <= bare.extra["nll"] + 1e-6


def test_dyads_without_an_exposure_contribute_physiology_only():
    data = _published_cohort(41)
    data.dep = data.dep.copy()
    data.dep[:17] = np.nan
    joint = est._joint_setup(data, "y_mother", "dep", (), (), False, False, None)
    assert not joint.have_y[:17].any()
    assert joint.l1.n_obs.size == 166
    assert est.naive_two_stage(data).ok and np.isfinite(est.variance_trend_test(data))


@pytest.mark.slow
def test_false_positive_rate_of_the_baseline_is_nominal():
    from syncstress.simulate import run_scenario, summarize

    p = Params(n_dyads=166, n_epochs=12, attrition_rate=0.31, effect_dep=0.2)
    rows = run_scenario(p, 400, seed=99, workers=4, battery="light")
    s = summarize(rows, p)["methods"]
    assert 0.02 <= s["naive_two_stage"]["reject"]["rate"] <= 0.085
    assert s["latent_joint"]["reject"]["rate"] <= 0.085


def test_the_mean_structure_error_includes_the_first_stage():
    """With a real interaction and a noisy score, the error is larger than HC3 alone. With none it is the same.

    An independent reviewer derived the missing term and measured 89% coverage for a nominal 95% without it.
    """
    noisy = dict(n_dyads=2000, n_epochs=12, attrition_rate=0.0, effect_dep=0.2)
    strong = est.calibrated_two_stage(generate(Params(effect_interaction=-0.50, **noisy), np.random.default_rng(1)))
    none = est.calibrated_two_stage(generate(Params(effect_interaction=0.0, **noisy), np.random.default_rng(1)))
    assert strong.ok and none.ok
    assert strong.se / strong.extra["se_ignoring_first_stage"] > 1.10
    assert 0.97 < none.se / none.extra["se_ignoring_first_stage"] < 1.05


def test_a_shared_first_stage_gives_the_same_answer_as_a_fresh_one():
    data = generate(Params(effect_dep=0.2, effect_interaction=-0.3), np.random.default_rng(3))
    l1 = est.level1_stats(data.mother_rsa, data.infant_rsa)
    fit = est.fit_level1(l1)
    shared = est.calibrated_two_stage(data, fit=fit, first=est.first_stage_influence(l1, fit))
    fresh = est.calibrated_two_stage(data)
    assert shared.ok and shared.se == pytest.approx(fresh.se, rel=1e-9) and shared.interaction == pytest.approx(fresh.interaction)


def test_the_first_stage_term_matches_a_brute_force_derivative():
    """The stacked-equations error against refitting the second stage at shifted first-stage estimates."""
    data = generate(Params(n_dyads=600, n_epochs=12, attrition_rate=0.0, effect_dep=0.2, effect_interaction=-0.5), np.random.default_rng(8))
    l1 = est.level1_stats(data.mother_rsa, data.infant_rsa)
    fit = est.fit_level1(l1)
    first = est.first_stage_influence(l1, fit)
    reported = est.calibrated_two_stage(data, fit=fit, first=first)

    def interaction_at(theta):
        m = first.score_at(theta)
        y = (data.y_mother - data.y_mother.mean()) / data.y_mother.std()
        d = (data.dep - data.dep.mean()) / data.dep.std()
        X = np.column_stack([np.ones_like(d), d, m, d * m])
        return est.ols(X, y, robust=True)[0][3]

    # Delta method by hand: d(interaction)/d(theta) by refitting, times the first stage's covariance of theta.
    slope = np.empty(first.free.size)
    for j, i in enumerate(first.free):
        up, down = first.theta.copy(), first.theta.copy()
        up[i] += first.step[i]
        down[i] -= first.step[i]
        slope[j] = (interaction_at(up) - interaction_at(down)) / (2 * first.step[i])
    added = slope @ (first.influence.T @ first.influence) @ slope
    hc3 = reported.extra["se_ignoring_first_stage"]
    # The two parts are uncorrelated in expectation, so the squared errors add up to sampling noise in their cross term.
    assert reported.se**2 == pytest.approx(hc3**2 + added, rel=0.15)
    assert added > 0.2 * hc3**2


def test_no_re_pairings_is_not_a_pass():
    assert est.repaired_control([])["passes"] is False


def test_an_outcome_the_exposure_reproduces_exactly_has_no_variance_pattern():
    data = generate(Params(), np.random.default_rng(2))
    exact = replace(data, y_mother=2 * data.dep + 1)
    assert np.isnan(est.variance_trend_test(exact))
