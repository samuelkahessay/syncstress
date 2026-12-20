"""Documents must agree with the results they describe."""
import json
from pathlib import Path

import pytest

from syncstress import report

ROOT = Path(__file__).resolve().parents[1]
HAVE_RESULTS = (ROOT / "results" / "scenarios" / "published_signal.json").exists()


def test_refresh_fills_named_blocks_and_is_idempotent():
    text = "before\n<!-- generated:design_table -->\nstale\n<!-- /generated -->\nafter\n"
    once = report.refresh(text)
    assert "stale" not in once and "Reliability of the dyad score" in once
    assert once.startswith("before\n") and once.endswith("after\n")
    assert report.refresh(once) == once


def test_an_unknown_block_is_an_error_not_a_silent_blank():
    with pytest.raises(KeyError):
        report.refresh("<!-- generated:nonsense -->\n<!-- /generated -->")


def test_design_table_matches_the_design_module():
    import math

    from syncstress import design
    from syncstress.audit import ENROL_LOSS, OTHER_R2

    table = report.design_table()
    rel = design.score_reliability(120, *report.PUBLISHED_VARIANCES)
    assert f"| 30 min (120 epochs) | {rel:.2f} | " in table
    need = design.n_for_power(0.15, rel, other_r2=OTHER_R2)
    assert f"{need:,}" in table
    assert f"{math.ceil(need / (1 - ENROL_LOSS)):,}" in table


def test_checked_block_reports_the_verification_log():
    log = json.loads((ROOT / "evidence" / "verification_log.json").read_text())
    text = report.checked()
    matched = sum(r["status"] == "match" for r in log["records"])
    assert f"{matched} of {len(log['records'])} quotations" in text
    assert f"of {len(log['published_values'])} numbers" in text


def test_dag_table_lists_every_edge_with_its_claims():
    dag = json.loads((ROOT / "evidence" / "dag.json").read_text())
    table = report.dag_table()
    for edge in dag["edges"]:
        assert f"{edge['source']} → {edge['target']}" in table
    known = {c["id"] for c in json.loads((ROOT / "evidence" / "claims.json").read_text())}
    cited = {c for e in dag["edges"] for c in e["claims"]}
    assert cited <= known, sorted(cited - known)


@pytest.mark.skipif(not HAVE_RESULTS, reason="simulation results not present")
@pytest.mark.parametrize("path", report.documents(), ids=lambda p: p.name)
def test_documents_are_up_to_date_with_results(path):
    text = path.read_text()
    expected = report.results_markdown() if path.name == "results.md" else report.refresh(text)
    assert text == expected, f"{path.name} is stale. Run `uv run syncstress report`."


@pytest.mark.skipif(not HAVE_RESULTS, reason="simulation results not present")
def test_headline_numbers_come_from_the_results_files():
    sc = report.scenarios()
    text = report.headline()
    latent = sc["published_signal"]["methods"]["latent_joint"]
    assert report.pct(latent["reject"]["rate"], 1) in text
    assert f"{latent['median_significant_abs']:.2f}" in text
    for key in report.HIDDEN:
        assert report.pct(sc[key]["methods"]["latent_joint"]["reject"]["rate"], 1) in text, key
    for key in ("published_null", "published_hidden_moderator", "published_related_null"):
        assert report.pct(sc[key]["permutation"]["permutation"]["rate"], 1) in text, key
    lines = [line for line in text.splitlines() if line.startswith("- ")]
    assert lines and all(("*Synthetic data" in line) or ("*Arithmetic on published numbers" in line) for line in lines)


@pytest.mark.skipif(not HAVE_RESULTS, reason="simulation results not present")
def test_simulation_claims_quote_the_results_files():
    """C-AUD-08 and C-AUD-09 state measured rates, so they must match the files they cite."""
    claims = {c["id"]: c for c in json.loads((ROOT / "evidence" / "claims.json").read_text())}
    sc = report.scenarios()
    for key in report.HIDDEN:
        assert report.pct(sc[key]["methods"]["latent_joint"]["reject"]["rate"], 1) in claims["C-AUD-08"]["statement"], key
    check = json.loads((ROOT / "results" / "optimizer_check.json").read_text())
    total, statement = check["total"], claims["C-AUD-09"]["statement"]
    assert {k: v for k, v in total.items() if k != "largest_shortfall"} == {
        k: sum(w[k] for w in check["worlds"].values()) for k in total if k != "largest_shortfall"
    }
    assert total["search_and_wider_search_disagree_on_improper"] == 0
    assert f"on {total['cohorts']} synthetic cohorts" in statement
    assert f"improper in {total['wider_search_best_is_improper']} cohorts" in statement
    assert f"a {check['wider_search_starts']}-start search in {total['single_start_short_of_wider_search']} cohorts" in statement
    assert f"stopped short in {total['search_short_of_wider_search']}." in statement
    assert f"at least {check['residual_variance_floor']:.0%} of the outcome's variance" in statement
    assert f"opposite signs in {total['both_give_an_estimate_with_opposite_signs']} and" in statement
    assert f"significance in {total['significant_in_one_only_where_both_estimate']}." in statement
    assert total["root_start_best_called_improper_by_both"] == total["wider_search_best_came_from_a_root_start"]
    assert f"--seed {check['seed']} " in claims["C-AUD-09"]["basis"]


@pytest.mark.skipif(not HAVE_RESULTS, reason="simulation results not present")
def test_every_results_file_is_marked_synthetic_and_seeded():
    for path in (ROOT / "results" / "scenarios").glob("*.json"):
        data = json.loads(path.read_text())
        assert data["synthetic"] is True and isinstance(data["seed"], int), path.name
        assert data["replicates"] >= 100, path.name


def test_the_note_on_the_informant_scale_matches_the_design_module():
    """An independent reviewer computed 791 with the outcome, 1,055 enrolled and 68% power for this reading."""
    need = report.informant_scale_requirement()
    assert (need["with_outcome"], need["enrolled"]) == (791, 1055)
    assert need["power_at_800_enrolled"] == pytest.approx(0.6846, abs=0.001)
    assert need["power_at_800_enrolled_on_observed_scale"] == pytest.approx(0.8308, abs=0.001)
    assert "791 dyads with the outcome (1,055 enrolled)" in report.design_table()


@pytest.mark.skipif(not HAVE_RESULTS, reason="simulation results not present")
def test_the_decision_rule_section_quotes_the_results_files():
    sc = report.scenarios()
    text = report.results_markdown()
    assert "## 8. The preregistered decision rule, run as a whole" in text
    for key in ("proposed_null", "proposed_primary_signal"):
        d = sc[key]["decision"]
        for name in ("supported", "refuted", "neither_supported_nor_refuted"):
            assert f"{report.pct(d[name]['rate'], 1)} ± {report.pct(d[name]['mc_se'], 1)}" in text, (key, name)
    primary = sc["proposed_primary_signal"]
    assert primary["target_on_informant_scale"] == pytest.approx(-0.15)
    assert report.pct(primary["decision"]["supported"]["rate"]) in report.headline()
    for key in ("proposed_null", "proposed_primary_signal"):
        d = sc[key]["decision"]
        total = d["supported"]["rate"] + d["refuted"]["rate"] + d["neither_supported_nor_refuted"]["rate"]
        assert total == pytest.approx(1.0), key  # the three outcomes partition the cohorts
