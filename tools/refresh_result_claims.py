"""Rewrite the claims that state measured rates, from the results files they cite.

C-AUD-08 (a hidden moderator credited to synchrony) reads results/scenarios/.
C-AUD-09 (the likelihood and the search) reads results/optimizer_check.json.
A test compares both with those files, so run this after `syncstress run` or
`tools/check_optimizer.py` and before `syncstress report`.
"""
import json
from pathlib import Path

from syncstress import report

ROOT = Path(__file__).resolve().parents[1]
CLAIMS = ROOT / "evidence" / "claims.json"


def hidden_moderator(sc: dict) -> dict:
    def rates(method, field="reject"):
        return [report.pct(sc[key]["methods"][method][field]["rate"], 1) for key in report.HIDDEN]

    strengths = [f"{abs(sc[key]['params']['effect_hidden_moderator_interaction']):.2f}" for key in report.HIDDEN]
    reps = [f"{sc[key]['replicates']:,}" for key in report.HIDDEN]
    wald, mean = rates("latent_joint"), rates("calibrated_two_stage")

    def listed(items):
        return f"{', '.join(items[:-1])} and {items[-1]}"

    return {
        "id": "C-AUD-08",
        "kind": "inference",
        "stance": "challenges",
        "nodes": ["A1", "DESIGN"],
        "statement": (
            "In this project's re-implementation at the published design, with synchrony inert and an unmeasured moderator of the "
            f"symptom-to-outcome slope of strength {listed(strengths)}, the latent model's robust Wald test reported moderation by "
            f"synchrony in {listed(wald)} of synthetic cohorts (nominal 5%). The mean-structure estimate did so in {listed(mean)}, "
            "with a standard error that is conservative at twelve epochs."
        ),
        "sources": [],
        "basis": (
            f"results/scenarios/{', '.join(key + '.json' for key in report.HIDDEN)} ({listed(reps)} cohorts, 166 dyads, 12 epochs). "
            "The hidden moderator is independent of synchrony and of the RSA series. A cohort in which the model gave no estimate "
            "counts as not rejecting."
        ),
        "uncertainty": (
            "Synthetic data, one data-generating model and this project's implementation of the latent model, which is not the "
            "authors' software. The size of any such moderator in real data is unknown, and at the weakest strength the excess over "
            "5% is within a few Monte Carlo standard errors. The statement is about the robust Wald test of the raw coefficient. The "
            "likelihood-ratio test of the same fit responds more strongly (docs/results.md, section 4)."
        ),
    }


def likelihood_and_search(check: dict, claim: dict) -> dict:
    t = check["total"]
    claim["statement"] = (
        "The likelihood of the published model class can have no maximum unless the outcome's residual variance is bounded below, and at the "
        "published design the bounded fit often has no proper solution. With the residual variance held to at least "
        f"{check['residual_variance_floor']:.0%} of the outcome's variance, this project's check on {t['cohorts']} synthetic cohorts found the "
        f"best solution to be improper in {t['wider_search_best_is_improper']} cohorts: the bound was active or a solution on the bound fitted "
        f"as well, so latent synchrony stood in for the outcome's residual. A fit from a single set of starting values stopped more than "
        f"{check['tolerance_loglik']} log-likelihood units short of a {check['wider_search_starts']}-start search in "
        f"{t['single_start_short_of_wider_search']} cohorts, and the multi-start search this package uses stopped short in "
        f"{t['search_short_of_wider_search']}. Where the search and the single start both gave an estimate ({t['both_give_an_estimate']} "
        f"cohorts), the two had opposite signs in {t['both_give_an_estimate_with_opposite_signs']} and disagreed about significance in "
        f"{t['significant_in_one_only_where_both_estimate']}."
    )
    return claim


def main() -> None:
    claims = json.loads(CLAIMS.read_text())
    by_id = {c["id"]: i for i, c in enumerate(claims)}
    new = hidden_moderator(report.scenarios())
    if "C-AUD-08" in by_id:
        claims[by_id["C-AUD-08"]] = new
    else:
        claims.insert(by_id["C-AUD-07"] + 1, new)
        by_id = {c["id"]: i for i, c in enumerate(claims)}
    check = json.loads((ROOT / "results" / "optimizer_check.json").read_text())
    claims[by_id["C-AUD-09"]] = likelihood_and_search(check, claims[by_id["C-AUD-09"]])
    CLAIMS.write_text(json.dumps(claims, indent=1, ensure_ascii=False) + "\n")
    print(new["statement"])
    print(claims[by_id["C-AUD-09"]]["statement"])


if __name__ == "__main__":
    main()
