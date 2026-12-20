"""Write every simulation number that appears in a document, from results/ and evidence/.

`docs/results.md` is generated whole. Other documents hold blocks between
`<!-- generated:NAME -->` and `<!-- /generated -->`, which are refilled here, so
no number about the simulation is typed by hand. `tests/test_report.py` fails if
a document is out of date with the results.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from . import design
from .audit import ENROL_LOSS, OTHER_R2, PLANNING

ROOT = Path(__file__).resolve().parents[2]
BLOCK = re.compile(r"(<!-- generated:(\w+) -->\n)(.*?)(<!-- /generated -->)", re.S)
ROLE = {"target": "path under test", "confounding": "confounding", "measurement": "measurement", "selection": "selection", "bias": "hidden moderator"}
PUBLISHED_VARIANCES = (PLANNING["sync_sd"], PLANNING["mother_within_sd"], PLANNING["infant_resid_sd"])
HIDDEN = ("published_hidden_moderator_small", "published_hidden_moderator", "published_hidden_moderator_large")
INFORMANT_RELIABILITY = 0.70  # dgp.Params.observer_reliability, the reliability assumed for an independent informant's score


def informant_scale_requirement(minutes: int = 30) -> dict:
    """What the design needs if -0.15 is meant on the latent child scale and the outcome is an informant's score."""
    rel = design.score_reliability(minutes * 4, *PUBLISHED_VARIANCES)
    effect = 0.15 * INFORMANT_RELIABILITY**0.5
    need = design.n_for_power(effect, rel, other_r2=OTHER_R2)
    proposed = 800 * (1 - ENROL_LOSS)
    return {
        "effect": effect, "with_outcome": need, "enrolled": int(-(-need // (1 - ENROL_LOSS))),
        "power_at_800_enrolled": design.power(effect, design.interaction_se(proposed, rel, OTHER_R2)),
        "power_at_800_enrolled_on_observed_scale": design.power(0.15, design.interaction_se(proposed, rel, OTHER_R2)),
    }


def _load(path: Path):
    return json.loads(path.read_text()) if path.exists() else None


def scenarios() -> dict:
    from .scenarios import SCENARIOS

    found = {p.stem: json.loads(p.read_text()) for p in (ROOT / "results" / "scenarios").glob("*.json")}
    return {s.key: found[s.key] for s in SCENARIOS if s.key in found}


def pct(x, digits=0) -> str:
    return "n/a" if x is None or x != x else f"{100 * x:.{digits}f}%"


def num(x, digits=2) -> str:
    return "n/a" if x is None or x != x else f"{x:+.{digits}f}"


def _rate(sc: dict, method: str, digits=1) -> str:
    m = sc["methods"].get(method)
    return "" if m is None else f"{pct(m['reject']['rate'], digits)}"


def _table(head: list[str], rows: list[list[str]]) -> str:
    out = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    out += ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
    return "\n".join(out) + "\n"


# ----------------------------------------------------------------- snippets


def dag_table() -> str:
    dag = _load(ROOT / "evidence" / "dag.json")
    label = {n["id"]: n["label"] for n in dag["nodes"]}
    nodes = _table(["Node", "What it is", "When", "Status"], [[n["id"], n["label"], n["wave"], n["status"]] for n in dag["nodes"]])
    edges = _table(
        ["Edge", "Role", "Why it is there", "Evidence"],
        [
            [f"{e['source']} → {e['target']}", ROLE[e["role"]], e["note"] or f"{label[e['source']]} affects {label[e['target']].lower()}.",
             " ".join(f"[{c}]" for c in e["claims"])]
            for e in dag["edges"]
        ],
    )
    return nodes + "\n" + edges


def design_table() -> str:
    rows = []
    for minutes in (3, 10, 20, 30, 45):
        epochs = minutes * 4
        rel = design.score_reliability(epochs, *PUBLISHED_VARIANCES)
        need = [design.n_for_power(e, rel, other_r2=OTHER_R2) for e in (0.10, 0.15, 0.25)]
        rows.append(
            [f"{minutes} min ({epochs} epochs)", f"{rel:.2f}"]
            + [f"{n:,}" for n in need]
            + [f"{int(-(-need[1] // (1 - ENROL_LOSS))):,}"]
        )
    text = _table(
        ["Usable play recording per dyad", "Reliability of the dyad score", "Dyads with outcome for 80% power at -0.10", "at -0.15", "at -0.25",
         f"Enrolled for -0.15 at {ENROL_LOSS:.0%} loss"],
        rows,
    )
    grid = _load(ROOT / "results" / "design_grid.json")
    note = (
        "Planning arithmetic for the mean-structure analysis, not the joint likelihood. Reliability is that of the precision-weighted "
        "score, the one definition used for every power figure in this project. Inputs are the planning values derived from the "
        "published tables, with 15-second epochs, independent epochs, an error-free exposure independent of synchrony and a "
        f"main association of {OTHER_R2 ** 0.5:.2f} between exposure and outcome."
    )
    need = informant_scale_requirement()
    observed_r2 = OTHER_R2 * INFORMANT_RELIABILITY
    rel30 = design.score_reliability(120, *PUBLISHED_VARIANCES)
    note += (
        f" The main association of {OTHER_R2 ** 0.5:.2f} is likewise on the scale analysed. In the simulation it is {OTHER_R2 ** 0.5:.2f} on "
        f"the latent child scale, about {observed_r2 ** 0.5:.2f} on an informant's score, which moves the 30-minute requirement at -0.15 "
        f"from {design.n_for_power(0.15, rel30, other_r2=OTHER_R2):,} to {design.n_for_power(0.15, rel30, other_r2=observed_r2):,}."
    )
    note += (
        f" **Which scale.** Each effect size is on the scale of the outcome as analysed. If -0.15 is meant on the latent child scale and "
        f"the outcome is an independent informant's score with reliability {INFORMANT_RELIABILITY:.2f}, the coefficient on that score is "
        f"{-need['effect']:.3f}. Thirty minutes of recording then needs {need['with_outcome']:,} dyads with the outcome "
        f"({need['enrolled']:,} enrolled), and 800 enrolled gives {pct(need['power_at_800_enrolled'])} power where the table's reading gives "
        f"{pct(need['power_at_800_enrolled_on_observed_scale'])}."
    )
    if grid:
        cells = [c for c in grid["cells"] if c["effect"] != 0]
        gaps = [c["methods"]["calibrated_two_stage"]["reject"]["rate"] - c["analytic_power"] for c in cells]
        worst = max(gaps, key=abs)
        note += (
            f" In the {len(cells)} simulated design cells with a true effect, the formula's power differed from the simulated power of the "
            f"mean-structure analysis by at most {abs(worst) * 100:.0f} points ({'formula higher' if worst < 0 else 'simulation higher'}), "
            f"with {cells[0]['replicates']} cohorts a cell."
        )
    return text + "\n" + note + "\n"


def _lrt_rate(sc: dict) -> str:
    v = sc.get("latent_joint_test_variants", {})
    return pct(v["p_lrt"]["rate"], 1) if "p_lrt" in v else "n/a"


def headline() -> str:
    sc = scenarios()
    audit = _load(ROOT / "results" / "published_audit.json")
    check = _load(ROOT / "results" / "optimizer_check.json")
    lines = []
    if audit:
        d = audit["derived"]
        lo, hi = d["reliability_range"]
        lines.append(
            f"- **A planning estimate of reliability near {d['reliability_score']:.2f}.** Under stated assumptions, the paper's own variances put the "
            f"reliability of one dyad's 12-epoch synchrony score at about {d['reliability_score']:.2f}, and between {lo:.2f} and {hi:.2f} across "
            f"readings of the published inputs. Reaching 0.5 would take about {d['epochs_for_half']} epochs, {d['epochs_for_half'] // 4} minutes. "
            "The paper does not report this value and only the data can give it. *Arithmetic on published numbers.*"
        )
        lines.append(
            f"- **A very large effect, with a signature that can be looked for.** The reported interaction is {d['standardized_interaction']:.2f} in "
            f"standardized units, and the fitted term would generate {pct(d['variance_share'])} of the variance in 24-month internalizing. The "
            "fitted model also predicts that the spread of internalizing scores is U-shaped in maternal symptoms. These are model-implied "
            "quantities, not observed ones, and not inconsistencies. *Arithmetic on published numbers.*"
        )
    if "published_signal" in sc:
        m = sc["published_signal"]["methods"]["latent_joint"]
        lines.append(
            f"- **The published design would often miss a modest true effect.** With a true interaction of -0.15, the published model class reached "
            f"significance in {pct(m['reject']['rate'], 1)} of {sc['published_signal']['replicates']:,} synthetic cohorts, and gave no estimate "
            f"at all in {pct(m['failed'] / m['replicates'])}. Those significant "
            f"estimates had a median size of {m['median_significant_abs']:.2f}, and {pct(m['wrong_sign']['rate'])} had the wrong sign. *Synthetic data.*"
        )
    if all(k in sc for k in HIDDEN):
        s3 = [sc[k] for k in HIDDEN]
        size = [abs(x["params"]["effect_hidden_moderator_interaction"]) for x in s3]

        def above_nominal(rate: dict) -> bool:
            return rate["rate"] - 0.05 > 2 * (0.05 * 0.95 / rate["n"]) ** 0.5

        wald = any(above_nominal(x["methods"][m]["reject"]) for x in s3 for m in ("latent_joint", "latent_joint_single") if m in x["methods"])
        lrt = any(above_nominal(x["latent_joint_test_variants"]["p_lrt"]) for x in s3 if "p_lrt" in x.get("latent_joint_test_variants", {}))
        title = (
            "The model can credit synchrony for a moderator that is not synchrony, if that moderator is strong." if wald and lrt else
            "The model's likelihood-ratio test can credit synchrony for a moderator that is not synchrony. Its robust Wald test did not." if lrt else
            "The model's robust Wald test can credit synchrony for a moderator that is not synchrony." if wald else
            "A hidden moderator did not make this model credit synchrony once improper solutions were refused."
        )
        one = [x["methods"].get("latent_joint_single") for x in s3]
        lines.append(
            f"- **{title}** With synchrony inert and an unmeasured moderator of strength {size[0]:.2f}, {size[1]:.2f} and {size[2]:.2f}, the "
            f"latent model's robust Wald test reported synchrony moderation in {', '.join(_rate(x, 'latent_joint') for x in s3[:2])} and "
            f"{_rate(s3[2], 'latent_joint')} of cohorts (nominal 5%)"
            + (f", or {', '.join(pct(m['reject']['rate'], 1) for m in one[:2])} and {pct(one[2]['reject']['rate'], 1)} when fitted from one start" if all(one) else "")
            + f". Its likelihood-ratio test did so in {', '.join(_lrt_rate(x) for x in s3[:2])} and {_lrt_rate(s3[2])}, and a mean-structure-only "
            f"estimate in {', '.join(_rate(x, 'calibrated_two_stage') for x in s3[:2])} and {_rate(s3[2], 'calibrated_two_stage')}, with a "
            "standard error that is conservative at twelve epochs (results, section 9). The "
            "likelihood-ratio test also exceeds its nominal rate with no hidden moderator at all (results, section 4), so only the excess over "
            "that is attributable to one. *Synthetic data, this project's implementation of the model.*"
        )
    if check:
        t = check["total"]
        lines.append(
            f"- **At this design the model often has no proper solution, and its likelihood has no maximum without a constraint.** The "
            f"likelihood grows without limit as the outcome's residual variance goes to zero at a solution that fits one dyad exactly, so the "
            f"model is fitted here with that variance bounded below at {check['residual_variance_floor']:.0%} of the outcome's variance. In "
            f"{t['wider_search_best_is_improper']} of {t['cohorts']} synthetic cohorts the best solution found by a "
            f"{check['wider_search_starts']}-start search was improper: the bound was active, or a solution on the bound fitted as well. A "
            f"single optimizer start stopped short of that search in {t['single_start_short_of_wider_search']} cohorts, and the multi-start "
            f"search used here in {t['search_short_of_wider_search']}. Where the single start and the search both gave an estimate, the two had "
            f"opposite signs in {t['both_give_an_estimate_with_opposite_signs']} cohorts, and across all cohorts they disagreed about "
            f"significance in {t['significant_in_one_but_not_the_other']}. Two independent review passes found both problems, the second by constructing a "
            "cohort in which the unbounded solution beat the search. *Synthetic data, this project's implementation of the model.*"
        )
    perm = {k: sc[k]["permutation"]["permutation"] for k in ("published_null", "published_hidden_moderator", "published_related_null") if k in sc and "permutation" in sc[k]}
    if len(perm) == 3:
        f = lambda k: f"{pct(perm[k]['rate'], 1)}"  # noqa: E731
        lines.append(
            "- **The shuffled-family check is a diagnostic with a narrow guarantee.** It is exact only when a dyad's physiology is unrelated to its "
            f"family in every respect. It rejected in {f('published_null')} of cohorts with synchrony inert and {f('published_hidden_moderator')} "
            f"with a hidden moderator, and in {f('published_related_null')} when synchrony was related to symptoms and outcome without moderating "
            f"anything (nominal 5%, {perm['published_null']['n']} cohorts each). *Synthetic data.*"
        )
    if "competing_moderator" in sc and "pseudo_synchrony" in sc:
        c, p = sc["competing_moderator"], sc["pseudo_synchrony"]
        lines.append(
            f"- **Two controls catch two different impostors.** When the infant's own RSA level was the real moderator, the unadjusted analysis "
            f"credited synchrony in {_rate(c, 'calibrated_two_stage', 0)} of cohorts and the analysis with own-RSA products in "
            f"{_rate(c, 'adjusted.calibrated_two_stage', 0)}. When a shared task time course produced the slope, re-paired mothers showed the same "
            f"\"moderation\" in {_rate(p, 'surrogate.calibrated_two_stage', 0)} of cohorts, which exposes it. *Synthetic data.*"
        )
    if "proposed_signal" in sc:
        s = sc["proposed_signal"]
        m = s["methods"]["calibrated_two_stage"]
        informant = s["methods"].get("observer.calibrated_two_stage")
        lines.append(
            f"- **A larger design with a longer recording can see it.** With {s['params']['n_dyads']} dyads enrolled and "
            f"{s['params']['n_epochs'] // 4} minutes of epochs, the same -0.15 was detected in {pct(m['reject']['rate'])} of "
            f"{s['replicates']} cohorts by the mean-structure analysis of the mother-report outcome, with estimates averaging {m['mean']:.2f}"
            + (f", and in {pct(informant['reject']['rate'])} with an independent informant's score, on which the same effect is "
               f"{s['target_on_informant_scale']:.2f}" if informant else "")
            + ". *Synthetic data.*"
        )
    if "proposed_primary_signal" in sc and "decision" in sc["proposed_primary_signal"]:
        s, d = sc["proposed_primary_signal"], sc["proposed_primary_signal"]["decision"]
        line = (
            f"- **The preregistered rule, run as a whole.** With the smallest effect of interest on the primary outcome's own scale "
            f"({s['target_on_informant_scale']:.2f} on an independent informant's score), the primary test was significant in "
            f"{pct(d['condition_1_primary_negative_and_significant']['rate'])} of {s['replicates']} cohorts at the proposed design"
        )
        if "supported" in d:
            line += (
                f", and the rule declared H1 supported in {pct(d['supported']['rate'])} "
                f"(an abbreviated rule: {d['n_permutations']} shuffles where the plan specifies 999, and one re-pairing)"
            )
        if "proposed_null" in sc and "decision" in sc["proposed_null"]:
            n = sc["proposed_null"]["decision"]
            line += (
                f". With synchrony inert the rule declared H1 refuted in {pct(n['refuted']['rate'])} of cohorts"
                + (f", supported in {pct(n['supported']['rate'], 1)}" if "supported" in n else "")
                + (f" and neither in {pct(n['neither_supported_nor_refuted']['rate'])}" if "neither_supported_nor_refuted" in n else "")
            )
        lines.append(line + ". *Synthetic data.*")
    if "published_null" in sc:
        s = sc["published_null"]
        lines.append(
            f"- **One conjecture of this project failed.** The published model class did not produce false positives from outcome skew alone. "
            f"With synchrony inert its robust Wald test was significant in {_rate(s, 'latent_joint')} of cohorts on a linear outcome"
            + (f" ({_rate(s, 'latent_joint_single')} from one start)" if "latent_joint_single" in s["methods"] else "")
            + (f" and {_rate(sc['confounded_null'], 'latent_joint')} under a confounded, skewed null" if "confounded_null" in sc else "")
            + ". *Synthetic data.*"
        )
    return "\n".join(lines) + "\n"


def checked() -> str:
    """Counts from the last online verification, so documents cannot overstate them."""
    log = _load(ROOT / "evidence" / "verification_log.json")
    if not log:
        return "- The online source check has not been run.\n"
    quotes, numbers = log["records"], log["published_values"]
    ok_q = sum(r["status"] == "match" for r in quotes)
    ok_n = sum(r["status"] == "match" for r in numbers)
    return (
        f"- {ok_q} of {len(quotes)} quotations matched verbatim against records fetched from PubMed, PubMed Central, "
        f"Crossref or the public page (checked {log['checked_at'][:10]}). {ok_n} of {len(numbers)} numbers from the anchor study "
        "re-read, with their signs, from its table cells and sentences. Both checks rerun with one command, and tests "
        "confirm that a changed quote, a flipped sign or a moved number is caught. A matched quote shows the words are "
        "in the record. It does not show the reading of them is fair.\n"
    )


SNIPPETS = {"dag_table": dag_table, "design_table": design_table, "headline": headline, "checked": checked}

# ----------------------------------------------------------------- results.md

COLUMNS = [
    ("naive_two_stage", "Baseline"),
    ("latent_joint", "Latent model"),
    ("latent_joint_single", "Latent model, one start"),
    ("calibrated_two_stage", "Mean structure only"),
    ("adjusted.calibrated_two_stage", "+ own-RSA products"),
    ("surrogate.calibrated_two_stage", "Re-paired mothers"),
]


def _truth(s: dict) -> str:
    return "none" if s["target_interaction"] == 0 else f"{s['target_interaction']:.2f}"


def results_markdown() -> str:
    sc = scenarios()
    grid = _load(ROOT / "results" / "design_grid.json")
    check = _load(ROOT / "results" / "optimizer_check.json")
    if not sc:
        return "# Stress-test results\n\nNo results yet. Run `uv run syncstress run`.\n"
    total = sum(s["replicates"] + s.get("permutation", {}).get("replicates", 0) for s in sc.values())
    total += sum(c["replicates"] for c in grid["cells"]) if grid else 0
    seed = next(iter(sc.values()))["seed"]
    out = [
        "# Stress-test results",
        "",
        "**Everything in this file is synthetic.** The numbers describe how analyses behave on computer-generated cohorts in which the truth "
        "is set by the simulation. They say nothing directly about real families.",
        "",
        f"Generated by `syncstress report` from `results/`. {total:,} synthetic cohorts, seed {seed}. Do not edit by hand.",
        "",
        "## How to read the tables",
        "",
        "- An **interaction** is in standardized units: SD of the outcome per SD of maternal symptoms per SD of true synchrony.",
        "- **True interaction** is the structural role of synchrony in the simulation. In the competing-moderator world it is none, yet a "
        "regression that omits the infant's RSA level is estimating a real pattern of about -0.10 that belongs to the other moderator. "
        "A rejection there is a wrong attribution, not a statistical false positive.",
        "- **Significant** is the share of all cohorts with p < .05 for the interaction. A fit that failed counts as not significant, so this "
        "is the rate of the whole procedure. Table 2 gives the rate among fits that produced an estimate. Where synchrony is inert the "
        "rate should be near 5%. Where synchrony truly moderates it is power.",
        "- **Baseline** is the per-dyad observed slope with classical errors, in units of the noisy observed slope. **Latent model** is this "
        "project's implementation of the published model class with a robust Wald test of the raw coefficient, fitted from a fixed set of "
        "starting values with the best solution kept. **Latent model, one start** is the same model fitted once from regression starting "
        "values (and restarted from the null model's solution when that fits better), as a program run with its defaults would. The paper "
        "does not say how its model was started, so both are shown. **Mean structure only** "
        "is a calibrated score with robust errors that include the sampling error of the first-stage synchrony model. It ignores how "
        "outcome variance changes with the exposure. With twelve epochs its error is conservative, so its rate with synchrony inert sits "
        "below 5% (section 9).",
        "- The latent model is fitted under one constraint, in the full and the null model alike: the outcome's residual variance is at least "
        "1% of the outcome's variance. Without a lower bound its likelihood has no maximum (section 7).",
        "- A latent fit gives **no estimate** when its solution is improper (that bound is active, or a solution on the bound fits within 0.01 "
        "log-likelihood units of the one found), when the between-dyad synchrony variance is zero, when the Hessian is not positive definite, "
        "or when the solution is not a stationary point.",
        "- The **published design** here is idealized: every synthetic dyad has the exposure and, unless stated, all twelve epochs. The real "
        "sample has neither, so these worlds carry at least as much information as the published data.",
        "- A number after ± is the Monte Carlo standard error of a rate.",
        "",
        "## 1. Which analysis reports moderation in which world",
        "",
    ]
    rows = []
    for s in sc.values():
        perm = s.get("permutation")
        rows.append(
            [f"**{s['title']}** ({s['params']['n_dyads']} dyads, {s['params']['n_epochs']} epochs, {s['replicates']:,} cohorts)", _truth(s)]
            + [_rate(s, m) for m, _ in COLUMNS]
            + [f"{pct(perm['permutation']['rate'], 1)} ± {pct(perm['permutation']['mc_se'], 1)}" if perm else ""]
        )
    out.append(_table(["Synthetic world", "True interaction"] + [label for _, label in COLUMNS] + ["Shuffled-family permutation"], rows))
    out += [
        "The permutation test was run on 200 further cohorts in five published-design worlds because it is slow. "
        "Under “Re-paired mothers” a high value means the apparent moderation does not depend on who the infant was paired with.",
        "",
        "## 2. Fits that gave no estimate, and rates among fits that did",
        "",
        "An analyst whose software reported an improper solution or a zero slope variance would see a model that could not be estimated, "
        "not a null result. Improper is checked first, so a cohort with both problems is counted as improper.",
        "",
    ]
    rows = []
    for s in sc.values():
        lj, one, cal = (s["methods"].get(k) for k in ("latent_joint", "latent_joint_single", "calibrated_two_stage"))
        why = lj.get("failed_reasons", {})
        rows.append(
            [s["title"], _truth(s), f"{lj['failed']} of {lj['replicates']}",
             f"{why.get('improper', 0)} / {why.get('boundary', 0)} / {why.get('singular', 0) + why.get('not_converged', 0)}",
             pct(lj["reject"]["rate"], 1), pct(lj["reject_fitted"]["rate"], 1),
             f"{one['failed']}" if one else "", pct(one["reject"]["rate"], 1) if one else "", pct(one["reject_fitted"]["rate"], 1) if one else "",
             f"{cal['failed']}", pct(cal["reject"]["rate"], 1), pct(cal["reject_fitted"]["rate"], 1)]
        )
    out.append(
        _table(
            ["World", "True interaction", "Latent model: no estimate", "improper / zero slope variance / not a maximum", "Significant, all cohorts",
             "among estimates", "One start: no estimate", "Significant, all cohorts", "among estimates", "Mean structure: no estimate",
             "Significant, all cohorts", "among estimates"],
            rows,
        )
    )
    out += [
        "",
        "## 3. What a significant result looks like when synchrony truly moderates",
        "",
    ]
    rows = []
    for s in sc.values():
        if s["target_interaction"] == 0:
            continue
        for m, label in COLUMNS[:4]:
            x = s["methods"].get(m)
            if not x:
                continue
            baseline = m == "naive_two_stage"
            rows.append(
                [s["title"], label, f"{s['target_interaction']:.2f}", f"{x['mean']:.2f}", f"{pct(x['reject']['rate'], 1)} ± {pct(x['reject']['mc_se'], 1)}",
                 f"{x['median_significant_abs']:.2f}", f"×{x['exaggeration']:.1f}" if "exaggeration" in x else "other target",
                 pct(x["wrong_sign"]["rate"]) if "wrong_sign" in x else "", pct(x["coverage"]["rate"]) if "coverage" in x else "other target"]
            )
    out.append(
        _table(
            ["World", "Analysis", "Truth", "Mean estimate", "Significant", "Median size when significant", "Exaggeration", "Wrong sign when significant",
             "95% interval covers truth"],
            rows,
        )
    )
    out += [
        "Exaggeration and coverage are shown only where this project is confident that the fitted coefficient estimates the structural "
        "interaction: the latent model or the mean-structure estimate, in a world with a linear outcome, an error-free exposure, no "
        "outcome-dependent attrition and no other moderator. The rule is conservative. Elsewhere the fit may have another target (the "
        "baseline's coefficient is per SD of the noisy observed slope, a count outcome changes the scale) or the target was not worked "
        "out (under a hidden moderator independent of synchrony the mean-structure estimate still targets zero, and its coverage there "
        "is one minus its rejection rate). Intervals use normal quantiles. The regression tests use Student's t, which at these sample "
        "sizes differs in the third decimal. The latent model's interval is for the standardized coefficient "
        "and undercovers, which is why its test is on the raw coefficient: the two are different quantities.",
        "",
        "## 4. The latent model's three tests, and the permutation test",
        "",
    ]
    rows = []
    for s in sc.values():
        v = s.get("latent_joint_test_variants") or {}
        perm = s.get("permutation")
        if not v:
            continue
        rows.append(
            [s["title"], _truth(s), _rate(s, "latent_joint"),
             pct(v["p_lrt"]["rate"], 1) if "p_lrt" in v else "", pct(v["p_standardized_robust"]["rate"], 1) if "p_standardized_robust" in v else "",
             pct(perm["permutation"]["rate"], 1) if perm else ""]
        )
    out.append(_table(["World", "True interaction", "Robust Wald, raw coefficient", "Likelihood ratio, chi-square", "Robust Wald, standardized coefficient", "Shuffled-family permutation"], rows))
    out += [
        "The same fitted model gives different answers depending on the test. The likelihood-ratio statistic responds to outcome variance "
        "that changes with maternal symptoms. It compares the best solutions found for the two models under the variance bound and is "
        "computed for every cohort, including those whose solution is improper or whose slope variance is zero, which is one reason its "
        "chi-square reference fails. It is a diagnostic here, not a calibrated test. "
        "The permutation test compares a single-start version of that statistic with its distribution when each dyad's physiology is assigned "
        "to another family. It is exact when physiology is unrelated to the family in every respect, as in the first hidden-moderator world. "
        "It is not a test of moderation alone: see the world in which synchrony is related to symptoms and outcome without moderating.",
        "",
        "## 5. Falsification battery",
        "",
    ]
    rows = []
    for s in sc.values():
        if "variance_trend_reject" not in s:
            continue
        rows.append(
            [s["title"], _rate(s, "calibrated_two_stage"), _rate(s, "adjusted.calibrated_two_stage"), _rate(s, "surrogate.calibrated_two_stage"),
             _rate(s, "surrogate.latent_joint"), _rate(s, "observer.calibrated_two_stage"), pct(s["variance_trend_reject"]["rate"]),
             f"{s['main_mother']['maternal']:.2f}", f"{s['main_observer']['maternal']:.2f}", pct(s["main_mother"]["paternal_reject"]["rate"]),
             f"{s['cv_gain']['mean']:+.3f}"]
        )
    out.append(
        _table(
            ["World", "Mean structure only", "+ own-RSA products", "Re-paired mothers, mean structure", "Re-paired mothers, latent", "Independent informant",
             "Outcome variance changes with symptoms", "Main association, mother report", "Main association, independent informant",
             "Paternal negative control significant", "Out-of-sample R² gained by adding synchrony"],
            rows,
        )
    )
    out += [
        "The adjusted analysis enters infant negative affect as a main effect and each partner's mean RSA as a main effect and as a product "
        "with maternal symptoms. It does not enter products of covariates with synchrony. No stress-task context is simulated.",
    ]
    if grid:
        out += ["", "## 6. Design grid", "", "Planning inputs, clean measurement, 31% lost before the outcome.", ""]
        rows = []
        for c in grid["cells"]:
            m = c["methods"]
            rows.append(
                [c["n_dyads"], f"{c['n_epochs']} ({c['n_epochs'] // 4} min)", "none" if c["effect"] == 0 else f"{c['effect']:.2f}",
                 f"{c['analytic_reliability']:.2f}", f"{c['simulated_reliability']:.2f}", pct(c["analytic_power"]),
                 pct(m["calibrated_two_stage"]["reject"]["rate"]), pct(m["latent_joint"]["reject"]["rate"]), pct(m["naive_two_stage"]["reject"]["rate"]),
                 f"{c['replicates']}"]
            )
        out.append(
            _table(
                ["Dyads", "Epochs", "True interaction", "Reliability, formula", "Reliability, simulated", "Power, formula", "Mean structure only",
                 "Latent model", "Baseline", "Cohorts"],
                rows,
            )
        )
        out += [
            "The formula is for the mean-structure analysis with the precision-weighted score. It assumes the score is fitted in every cohort, "
            "which fails at twelve epochs, where many fits have no estimable slope variance.",
        ]
    if check:
        t = check["total"]
        out += [
            "",
            "## 7. The likelihood has no maximum without a bound, and what the search finds with one",
            "",
            "If the coefficient of latent synchrony, C0 + C1 x symptoms, is zero at one dyad's symptom score and the regression passes "
            "through that dyad's outcome, that dyad's outcome has only the residual variance. Shrinking the residual variance then raises "
            "the likelihood without limit. The model is therefore fitted with the outcome's residual variance bounded below at "
            f"{check['residual_variance_floor']:.0%} of the outcome's variance, in the full and the null model alike. A solution is called "
            "improper when the bound is active, or when a solution on the bound fits within 0.01 log-likelihood units of it. That happens in "
            "two ways. In the first the bound is reached at a point that fits one dyad with an extreme symptom score. In the second, more "
            "common at this design, the residual variance and the coefficient of latent synchrony trade off along a ridge, at one end of "
            "which latent synchrony stands in for the outcome's whole residual.",
            "",
            f"Each synthetic cohort at the published design was fitted three ways: one optimizer start, the multi-start search the package "
            f"uses, and a wider search of {check['wider_search_starts']} full optimizations, fourteen of them started on the bound. A fit is "
            f"short when its log-likelihood is more than {check['tolerance_loglik']} below the wider search's best. Written by "
            f"`tools/check_optimizer.py`, seed {check['seed']}, which was not used while the search was being developed.",
            "",
        ]
        cols = [
            ("cohorts", "Cohorts"), ("wider_search_best_is_improper", "Best solution is improper"),
            ("wider_search_best_came_from_a_root_start", "Best solution reached from a start aimed at one dyad"),
            ("search_and_wider_search_disagree_on_improper", "Search and wider search disagree on improper"),
            ("search_short_of_wider_search", "Search short"), ("single_start_short_of_wider_search", "One start short"),
            ("search_gives_an_estimate", "Search gives an estimate"), ("single_start_gives_an_estimate", "One start gives an estimate"),
            ("both_give_an_estimate_with_opposite_signs", "Both estimate, opposite signs"),
            ("significant_in_one_but_not_the_other", "Significant in one only, all cohorts"),
            ("search_not_converged", "Search not at a stationary point"),
        ]
        rows = [[name] + [w[k] for k, _ in cols] for name, w in check["worlds"].items()] + [["All"] + [t[k] for k, _ in cols]]
        out.append(_table(["World"] + [label for _, label in cols], rows))
        out += [
            f"The largest shortfall of the package's search was {t['largest_shortfall']:.3f} log-likelihood units. No finite search certifies "
            "a global maximum, so the counts of short fits are lower bounds. The likelihood also depends on the interaction through "
            "(C0 + C1 x symptoms)^2, which has mirror-image solutions.",
        ]
        profile = check.get("floor_profile")
        if profile:
            rows = [
                [f"{float(floor):.1%}", f["estimate"], f["improper"], f["significant"], f["estimate_status_differs_from_floor_0.01"],
                 f["significance_differs_from_floor_0.01"], f"{f['largest_change_in_estimate_where_both_estimate']:.4f}"]
                for floor, f in profile["floors"].items()
            ]
            out += [
                "",
                f"**Where the bound is put.** The {profile['cohorts']} cohorts of the first world, refitted with three bounds.",
                "",
                _table(
                    ["Bound, share of outcome variance", "Estimate given", "Improper", "Significant", "Estimate status differs from the 1% bound",
                     "Significance differs", "Largest change in an estimate"],
                    rows,
                ),
                "A bound is needed, and within this range its position did not matter in these cohorts. Far smaller bounds do matter: with the "
                "bound at 0.0006% a constructed cohort's best solution is the one that fits a single dyad (`tests/test_estimators.py`).",
            ]
        het = check.get("hetero")
        if het:
            out += [
                "",
                f"**The sensitivity model with exposure-dependent variance.** Its log variance is quadratic in the exposure, with the linear and the quadratic "
                f"coefficient each limited to ±{het['slope_limit']:.0f}, after an independent reviewer found an unlimited version fitting a spike. On "
                f"{het['cohorts']} further cohorts (seeds from {het['first_seed']}, used for nothing else) its search was compared with {het['wider_search_starts']} full optimizations: short in "
                f"{het['search_short_of_wider_search']} (largest shortfall {het['largest_shortfall']:.3f}), the two disagreed on improper in "
                f"{het['search_and_wider_search_disagree_on_improper']}, the best solution was improper in "
                f"{het['wider_search_best_is_improper']}, and the search gave an estimate in {het['search_gives_an_estimate']}. This check is "
                "narrower than the one above: one world and a smaller set of starts.",
            ]
    decided = {k: s for k, s in sc.items() if "supported" in s.get("decision", {})}
    if decided:
        out += [
            "",
            "## 8. The preregistered decision rule, run as a whole",
            "",
            "The primary analysis is the mean-structure-only estimate with an independent informant's outcome (reliability 0.70 in the "
            "simulation). H1 counts as refuted when the 90% interval of the primary estimate lies inside -0.10 to +0.10, and otherwise as "
            "supported when four conditions hold together (`docs/study_design.md`, section 2). Refutation takes priority, so the three "
            "outcomes partition the cohorts. Every condition is evaluated on the same synthetic cohort.",
            "",
        ]
        cols = [
            ("condition_1_primary_negative_and_significant", "1. Primary estimate negative, significant"),
            ("condition_2a_permutation_rejects", "2a. Real families stand out"),
            ("condition_2b_repaired_mothers_show_nothing", "2b. Nothing with re-paired mothers"),
            ("condition_3_survives_adjustment", "3. Survives the three products"), ("condition_4_mother_report_same_sign", "4. Mother report, same sign"),
            ("supported", "Supported"), ("refuted", "Refuted"), ("neither_supported_nor_refuted", "Neither"),
        ]
        rows = [
            [f"{s['title']} ({s['replicates']} cohorts)", f"{s['target_on_informant_scale']:.2f}"]
            + [f"{pct(s['decision'][k]['rate'], 1)} ± {pct(s['decision'][k]['mc_se'], 1)}" for k, _ in cols]
            for s in decided.values()
        ]
        out.append(_table(["World", "Interaction on the informant's score"] + [label for _, label in cols], rows))
        first = next(iter(decided.values()))["decision"]
        rows = [
            [s["title"]] + [pct(s["decision"]["repaired_mothers"][k]["rate"], 1) for k in ("collapse", "quiet", "significant", "failure")]
            + [pct(s["decision"]["significant_and_refuted"]["rate"], 1)]
            for s in decided.values()
        ]
        out += [
            f"This is an abbreviated version of the plan. The permutation used {first['n_permutations']} shuffles, the fewest that allow "
            "p = .05, where the plan specifies 999, and a 19-shuffle test is not a bound on a 999-shuffle test in either direction. One "
            "re-pairing of mothers was used where the analysis command uses 20. Measurement is clean. With synchrony inert the "
            "\"refuted\" column is the chance of a correct refutation, and the \"neither\" column is the chance that a true null is left "
            "unresolved.",
            "",
            "What the one re-pairing gave, and how often a significant primary estimate was also inside the refutation bound:",
            "",
            _table(
                ["World", "Re-paired score collapsed: estimated reliability under 0.01 (passes 2b)", "Estimate, not significant (passes 2b)",
                 "Estimate, significant (fails 2b)", "Fit failed (fails 2b)", "Primary estimate negative, significant and refuted"],
                rows,
            ),
        ]
    errors = _load(ROOT / "results" / "first_stage_error_check.json")
    if errors:
        worlds = errors["worlds"]
        rows = [
            [
                sc[key]["title"] if key in sc else key, f"{w['fitted']:,}", f"{w['sd_of_estimate']:.3f}",
                f"{w['with_first_stage']['mean_error']:.3f}", pct(w["with_first_stage"]["rejects"], 1),
                pct(w["with_first_stage"]["coverage"], 1) if "coverage" in w["with_first_stage"] else "-",
                f"{w['hc3_alone']['mean_error']:.3f}", pct(w["hc3_alone"]["rejects"], 1),
                pct(w["hc3_alone"]["coverage"], 1) if "coverage" in w["hc3_alone"] else "-",
            ]
            for key, w in worlds.items()
        ]
        cohorts = next(iter(worlds.values()))["cohorts"]
        fell_back = sum(w["error_is_hc3_alone"] for w in worlds.values())
        out += [
            "",
            "## 9. The mean-structure estimate's error, with and without the first stage",
            "",
            "The mean-structure estimate regresses the outcome on a synchrony score that is itself estimated. Its standard error adds the "
            "first stage's sampling error to the robust (HC3) error by a first-order expansion. An independent reviewer found the HC3 "
            "error alone too small when the interaction is large, and then found the expansion conservative when the recording is short, "
            f"because the between-dyad spread of synchrony is then weakly identified. {cohorts:,} fresh cohorts a world, mother-report "
            "outcome, separate from the cohorts of the other sections (`tools/check_first_stage_error.py`). Rates are among cohorts with "
            "an estimate.",
            "",
            _table(
                ["World", "Cohorts with an estimate", "SD of the estimate", "Mean error, first stage included", "Significant", "Coverage",
                 "Mean error, HC3 alone", "Significant", "Coverage"],
                rows,
            ),
            "",
            "At the published design the error with the first stage included is larger than the spread of the estimate, so the test rejects "
            "less often than 5% when there is nothing to find and has less power than an exact error would give. At the proposed design "
            "the two errors agree. Every rate elsewhere in this document uses the error with the first stage included. The first-stage "
            f"term could not be computed, leaving HC3 alone, in {fell_back} of the {sum(w['fitted'] for w in worlds.values()):,} fits here.",
        ]
    out += [
        "",
        "## What limits these numbers",
        "",
        "- **Monte Carlo error.** A rate near 5% from 1,000 cohorts has a standard error of about 0.7 points, from 600 about 0.9, from 250 "
        "about 1.4 and from 200 about 1.5. With this many rates, some will sit two standard errors from their true value by chance.",
        "- **The data-generating model.** Normal latent variables, linear effects, one synchrony slope per dyad that does not change within the "
        "task. Real RSA series are not like this in every respect.",
        "- **The implementation.** The latent model is written from the published equations. Its likelihood was checked against a direct "
        "multivariate-normal calculation by this project's tests and against numerical integration over the random effects by an independent "
        "reviewer, who also checked it against a full Gaussian covariance matrix. It centres time at mid-task where the paper uses the first "
        "epoch, it is not the software the authors used, and it was not compared with it. It is a constrained fit from a fixed set of "
        "starting values, which cannot certify a global maximum (section 7). The variance bound, the rule for calling a solution "
        "improper and the convergence test are this project's: commercial software may flag fewer or more, and may report a negative "
        "residual variance where this implementation reports a solution on the bound.",
        "- **Calibration.** Level-1 values come from summary statistics in one paper, through approximations described in the audit. The "
        "size of any hidden moderator in real data is unknown.",
        "- **Estimands.** The baseline, the latent model, the independent-informant analysis and the count-scale worlds do not all estimate "
        "the same quantity. Rates of significance are comparable across them. Sizes are not, and coverage is reported only where the "
        "fitted coefficient's target is the structural interaction.",
        "- **The decision rule.** Section 8 runs it with 19 permutations and on clean measurement. It is not run in the worlds with "
        "measurement problems, a hidden moderator or a competing moderator.",
        "- **Not simulated.** Missing exposure, a stress-task context, lagged coupling, respiration and movement artifacts, and more than two waves.",
        "",
    ]
    return "\n".join(out)


# ------------------------------------------------------------------- writing


def refresh(text: str) -> str:
    def fill(match: re.Match) -> str:
        name = match.group(2)
        if name not in SNIPPETS:
            raise KeyError(f"no generated block named {name!r}")
        return match.group(1) + SNIPPETS[name]() + match.group(4)

    return BLOCK.sub(fill, text)


def documents() -> list[Path]:
    return sorted((ROOT / "docs").glob("*.md")) + [ROOT / "README.md"]


def write_reports() -> list[Path]:
    written = []
    results = ROOT / "docs" / "results.md"
    new = results_markdown()
    if not results.exists() or results.read_text() != new:
        results.write_text(new)
        written.append(results)
    for path in documents():
        if path == results or not path.exists():
            continue
        old = path.read_text()
        new = refresh(old)
        if new != old:
            path.write_text(new)
            written.append(path)
    return written
