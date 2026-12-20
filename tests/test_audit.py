"""The audit of published numbers: arithmetic and the claims that quote it."""
import json
from pathlib import Path

import pytest

from syncstress import design
from syncstress.audit import OTHER_R2, audit_published, published

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def audit():
    return audit_published()


def test_standardized_interaction_and_variance_share(audit):
    d = audit["derived"]
    assert d["standardized_interaction"] == pytest.approx(-7.60 * 4.48 * 0.09 / 6.14, rel=1e-12)
    assert d["standardized_interaction"] == pytest.approx(-0.50, abs=0.005)
    assert d["variance_share"] == pytest.approx(0.25, abs=0.005)
    assert d["standardized_se"] == pytest.approx(0.166, abs=0.001)


def test_published_table_is_internally_consistent(audit):
    by_label = {c["label"]: c for c in audit["checks"]}
    assert by_label["Simple slopes recomputed from Table 2"]["status"] == "consistent"
    assert by_label["Wald z and p for the interaction"]["status"] == "consistent"


def test_within_person_variances_follow_from_icc(audit):
    d, P = audit["derived"], published()
    assert d["within_var_infant"] / (d["within_var_infant"] + P["between_var_infant"]) == pytest.approx(1 - 0.58)
    assert d["within_var_mother"] / (d["within_var_mother"] + P["between_var_mother"]) == pytest.approx(1 - 0.57)


def test_reliability_is_a_planning_estimate_with_a_stated_range(audit):
    d = audit["derived"]
    low, high = d["reliability_range"]
    assert low < d["reliability_score"] < high
    assert low == pytest.approx(0.05, abs=0.005) and high == pytest.approx(0.28, abs=0.005)
    assert d["reliability_score"] == pytest.approx(design.score_reliability(12, **audit["planning_inputs"]), rel=1e-12)
    assert d["reliability_ols"] < d["reliability_score"]
    if d["reliability_simulated"] is not None:
        assert d["reliability_simulated"] == pytest.approx(d["reliability_score"], abs=0.03)


def test_sync_sd_readings_span_the_planning_value(audit):
    readings = audit["derived"]["sync_sd_readings"].values()
    assert len(readings) == 4
    assert min(readings) == pytest.approx(audit["planning_inputs"]["sync_sd"]) and max(readings) == pytest.approx(0.10)


def test_implied_variance_is_u_shaped_and_its_average_is_below_the_total(audit):
    """Regression test for a withdrawn claim: a conditional variance above the total is not a contradiction."""
    d, P = audit["derived"], published()
    by = d["variance_component_by_epds"]
    assert by["mean"] < by["-1 SD"] < by["+1 SD"] < by["+2 SD"]
    assert by["+2 SD"] > P["cbcl_sd"] ** 2  # one level may exceed the total
    assert d["variance_component_average"] < P["cbcl_sd"] ** 2  # the average may not
    assert d["variance_component_average"] / P["cbcl_sd"] ** 2 == pytest.approx(d["variance_share"], abs=0.01)


def test_planning_sample_sizes_follow_from_the_design_module(audit):
    d = audit["derived"]
    assert d["epochs_for_half"] == design.epochs_for_reliability(0.5, **audit["planning_inputs"])
    rel = design.score_reliability(120, **audit["planning_inputs"])
    assert d["n_needed_120_epochs"] == design.n_for_power(0.15, rel, other_r2=OTHER_R2)
    assert d["n_enrolled_needed_120_epochs"] >= d["n_needed_120_epochs"] / 0.75
    assert d["smallest_significant"] == pytest.approx(1.959964 * d["standardized_se"], rel=1e-6)


def test_retrodesign_numbers_quoted_in_the_claims(audit):
    r = audit["derived"]["retrodesign"]["-0.15"]
    assert r["power"] == pytest.approx(0.147, abs=0.005)
    assert r["exaggeration"] == pytest.approx(2.73, abs=0.05)
    ref = design.retrodesign(-0.15, audit["derived"]["standardized_se"])
    assert r["power"] == ref.power


def test_epochs_needed_exceed_what_a_three_minute_task_gives(audit):
    assert audit["derived"]["epochs_for_half"] > 5 * published()["n_epochs"]


def test_audit_claims_quote_the_numbers_the_audit_computes(audit):
    """The inference claims in the evidence base must not drift from the code."""
    claims = {c["id"]: c for c in json.loads((ROOT / "evidence" / "claims.json").read_text())}
    d = audit["derived"]
    assert f"{d['standardized_interaction']:.2f}" in claims["C-AUD-01"]["statement"]
    assert f"{d['variance_share']:.0%}" in claims["C-AUD-02"]["statement"]
    assert f"{d['variance_share_lower']:.0%}" in claims["C-AUD-02"]["statement"]
    low, high = d["reliability_range"]
    assert f"{d['reliability_score']:.2f}" in claims["C-AUD-03"]["statement"]
    assert f"{low:.2f} to {high:.2f}" in claims["C-AUD-03"]["statement"]
    assert "2.7-fold" in claims["C-AUD-04"]["statement"] and "15%" in claims["C-AUD-04"]["statement"]
    assert f"{d['smallest_significant']:.2f}" in claims["C-AUD-04"]["statement"]
    assert "1.03, 0.35, -0.34" in claims["C-AUD-05"]["statement"]
    by = d["variance_component_by_epds"]
    for key in ("mean", "-1 SD", "+1 SD", "+2 SD"):
        assert f"{by[key]:.1f}" in claims["C-AUD-07"]["statement"], key
    assert f"{d['variance_component_average']:.1f}" in claims["C-AUD-07"]["statement"]
