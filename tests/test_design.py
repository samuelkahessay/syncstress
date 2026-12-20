"""Design arithmetic, each formula checked against a brute-force simulation."""
import numpy as np
import pytest

from syncstress import design

PUBLISHED = dict(sync_sd=0.09, mother_within_sd=0.70, infant_resid_sd=0.55)


def test_slope_sampling_variance_matches_brute_force():
    rng = np.random.default_rng(1)
    T, n = 12, 40_000
    w = 0.70 * rng.standard_normal((n, T))
    t = np.arange(T) - (T - 1) / 2
    y = 0.55 * rng.standard_normal((n, T))
    slopes = np.empty(n)
    for i in range(n):
        X = np.column_stack([w[i] - w[i].mean(), np.ones(T), t])
        slopes[i] = np.linalg.lstsq(X, y[i], rcond=None)[0][0]
    expected = design.slope_sampling_variance(T, 0.70, 0.55)
    assert slopes.var() == pytest.approx(expected, rel=0.05)


def test_reliability_at_published_design_is_about_one_tenth():
    assert design.slope_reliability(12, **PUBLISHED) == pytest.approx(0.095, abs=0.005)
    assert design.score_reliability(12, **PUBLISHED) == pytest.approx(0.11, abs=0.01)


def test_reliability_rises_with_epochs_and_is_bounded():
    values = [design.slope_reliability(T, **PUBLISHED) for T in (12, 24, 60, 120, 240, 2400)]
    assert values == sorted(values)
    assert 0 < values[0] < values[-1] < 1


def test_score_reliability_matches_brute_force():
    """E[tau^2 / (tau^2 + resid^2 / SSx)] with SSx from simulated, detrended mother series."""
    rng = np.random.default_rng(3)
    for T in (12, 40, 120):
        n = 20_000
        w = 0.70 * rng.standard_normal((n, T))
        X = np.column_stack([np.ones(T), np.arange(T) - (T - 1) / 2])
        resid = w - w @ X @ np.linalg.inv(X.T @ X) @ X.T
        ssx = (resid**2).sum(axis=1)
        brute = np.mean(0.09**2 / (0.09**2 + 0.55**2 / ssx))
        assert design.score_reliability(T, **PUBLISHED) == pytest.approx(brute, rel=0.02)


def test_score_reliability_is_zero_without_degrees_of_freedom():
    assert design.score_reliability(4, **PUBLISHED) == 0.0


def test_epochs_for_reliability_inverts_score_reliability():
    for target in (0.3, 0.5, 0.7, 0.8):
        T = design.epochs_for_reliability(target, **PUBLISHED)
        assert design.score_reliability(T, **PUBLISHED) >= target
        assert design.score_reliability(T - 1, **PUBLISHED) < target
    assert design.epochs_for_reliability(0.5, **PUBLISHED) == 80
    assert design.epochs_for_reliability(0.8, **PUBLISHED) == 309


def test_an_unreachable_reliability_is_reported_as_unreachable():
    # With almost no between-dyad variance no recording in the search range reaches 0.5: say so, do not return the cap.
    assert design.epochs_for_reliability(0.5, 0.00013, 0.7, 0.55) is None
    assert design.score_reliability(design.EPOCH_SEARCH_CAP, 0.00013, 0.7, 0.55) < 0.5
    # A target first reached between the last doubling and the cap is found, not skipped.
    found = design.epochs_for_reliability(0.5, 0.0008, 1.0, 1.0)
    assert 1_048_576 < found <= design.EPOCH_SEARCH_CAP
    assert design.score_reliability(found, 0.0008, 1.0, 1.0) >= 0.5 > design.score_reliability(found - 1, 0.0008, 1.0, 1.0)


def test_n_for_power_inverts_power():
    for reliability in (0.1, 0.5, 0.9):
        for other_r2 in (0.0, 0.04):
            n = design.n_for_power(0.15, reliability, other_r2=other_r2)
            assert design.power(0.15, design.interaction_se(n, reliability, other_r2)) >= 0.80
            assert design.power(0.15, design.interaction_se(n - 5, reliability, other_r2)) < 0.80


def test_proposed_design_reaches_its_own_target():
    """The proposed design must not fall short of the power it is proposed for."""
    from syncstress.audit import ENROL_LOSS
    from syncstress.scenarios import PROPOSED

    assert PROPOSED.attrition_rate == ENROL_LOSS
    reliability = design.score_reliability(PROPOSED.n_epochs, **PUBLISHED)
    with_outcome = PROPOSED.n_dyads * (1 - PROPOSED.attrition_rate)
    assert design.power(0.15, design.interaction_se(with_outcome, reliability, 0.04)) >= 0.80


def test_power_is_alpha_at_zero_effect():
    assert design.power(0.0, 0.2) == pytest.approx(0.05, abs=1e-9)


def test_retrodesign_matches_brute_force():
    rng = np.random.default_rng(2)
    true, se = -0.15, 0.166
    draws = true + se * rng.standard_normal(2_000_000)
    sig = np.abs(draws) > 1.959964 * se
    r = design.retrodesign(true, se)
    assert r.power == pytest.approx(sig.mean(), abs=0.002)
    assert r.wrong_sign == pytest.approx((draws[sig] > 0).mean(), abs=0.003)
    assert r.exaggeration == pytest.approx(np.abs(draws[sig]).mean() / abs(true), rel=0.01)


def test_retrodesign_exaggeration_shrinks_as_power_grows():
    ratios = [design.retrodesign(t, 0.166).exaggeration for t in (0.05, 0.15, 0.3, 0.6, 1.2)]
    assert ratios == sorted(ratios, reverse=True)
    assert ratios[-1] == pytest.approx(1.0, abs=0.01)
