<img src="assets/icon.svg" width="64" height="64" alt="">

# Synchrony stress test

<picture>
  <source media="(prefers-reduced-motion: reduce) and (prefers-color-scheme: dark)" srcset=".github/readme/reliability-dark-still.jpg">
  <source media="(prefers-reduced-motion: reduce)" srcset=".github/readme/reliability-light-still.jpg">
  <source media="(prefers-color-scheme: dark)" srcset=".github/readme/reliability-dark.svg">
  <img src=".github/readme/reliability-light.svg" width="100%" alt="Left, twelve-epoch traces from three synthetic mother and infant pairs. Right, the estimated reliability of one pair’s synchrony score rises from 0.11 at 12 epochs to 0.50 at 80.">
</picture>

*The traces are synthetic. The curve is a planning estimate computed from the paper's published variances, not a value the paper reports.*

An evidence-to-hypothesis workbench built around one published result: Lan et al. (2024), *Maternal postnatal depressive symptoms and children's internalizing problems: the moderating role of mother-infant RSA synchrony* ([PMC10932888](https://pmc.ncbi.nlm.nih.gov/articles/PMC10932888/)).

It asks whether the reported synchrony-by-depression interaction is specific to dyadic co-regulation, or is what a 3-minute measurement and a latent-moderator model would return anyway. It answers with sourced evidence, arithmetic on the published numbers, a study design with falsification tests, and a simulation in which the truth is known.

**Public sources and synthetic data only.** No cohort or patient data is in this repository or was used to make it. Nothing here shows that the published finding is wrong.

## Look at it

Open `workbench/index.html` in a browser, or read the same page at <https://samuelkahessay.github.io/syncstress/>. It is one self-contained file and makes no network requests.

| Tab | What it shows |
|---|---|
| Overview | The argument in eight figures: one dyad's recording, the reported finding, how well three minutes measures a dyad, what the published design returns when the truth is known, two impostors, and a design that could tell. |
| Evidence map | One mark per claim, laid out by hypothesis and by whether it supports or challenges the buffering reading. Every claim that bears on one hypothesis and five alternatives. Each published finding carries a verbatim quote, its source, design, sample and limits, and a record of the check that found the quote in the source. Inferences and search gaps are labelled as such. |
| Published numbers | What the paper's own tables imply, drawn: the reported simple slopes, the size a significant estimate must have, and the model-implied spread of the outcome. Then where each input is printed. |
| Causal design | The assumed diagram, estimand, bias risks, negative controls and sensitivity analyses. |
| Stress test | A matrix of every analysis in every synthetic world, where the truth is known. Selecting a world shows each of its cohorts as one dot. |
| Design calculator | Power and exaggeration for any sample size, recording length or moderator reliability, with a power map over dyads and minutes. |
| Documents | The reviewer brief, scientific case, study design, validation plan, novelty search and decision log. |

Start with `docs/brief.md` for the one-page version.

## What it found

<!-- generated:headline -->
- **A planning estimate of reliability near 0.11.** Under stated assumptions, the paper's own variances put the reliability of one dyad's 12-epoch synchrony score at about 0.11, and between 0.05 and 0.28 across readings of the published inputs. Reaching 0.5 would take about 80 epochs, 20 minutes. The paper does not report this value and only the data can give it. *Arithmetic on published numbers.*
- **A very large effect, with a signature that can be looked for.** The reported interaction is -0.50 in standardized units, and the fitted term would generate 25% of the variance in 24-month internalizing. The fitted model also predicts that the spread of internalizing scores is U-shaped in maternal symptoms. These are model-implied quantities, not observed ones, and not inconsistencies. *Arithmetic on published numbers.*
- **The published design would often miss a modest true effect.** With a true interaction of -0.15, the published model class reached significance in 10.8% of 1,000 synthetic cohorts, and gave no estimate at all in 20%. Those significant estimates had a median size of 0.32, and 12% had the wrong sign. *Synthetic data.*
- **The model can credit synchrony for a moderator that is not synchrony, if that moderator is strong.** With synchrony inert and an unmeasured moderator of strength 0.15, 0.30 and 0.50, the latent model's robust Wald test reported synchrony moderation in 6.7%, 9.6% and 14.2% of cohorts (nominal 5%), or 6.5%, 9.7% and 13.5% when fitted from one start. Its likelihood-ratio test did so in 12.3%, 23.1% and 58.0%, and a mean-structure-only estimate in 2.2%, 1.8% and 2.8%, with a standard error that is conservative at twelve epochs (results, section 9). The likelihood-ratio test also exceeds its nominal rate with no hidden moderator at all (results, section 4), so only the excess over that is attributable to one. *Synthetic data, this project's implementation of the model.*
- **At this design the model often has no proper solution, and its likelihood has no maximum without a constraint.** The likelihood grows without limit as the outcome's residual variance goes to zero at a solution that fits one dyad exactly, so the model is fitted here with that variance bounded below at 1% of the outcome's variance. In 68 of 360 synthetic cohorts the best solution found by a 32-start search was improper: the bound was active, or a solution on the bound fitted as well. A single optimizer start stopped short of that search in 35 cohorts, and the multi-start search used here in 1. Where the single start and the search both gave an estimate, the two had opposite signs in 6 cohorts, and across all cohorts they disagreed about significance in 2. Two independent review passes found both problems, the second by constructing a cohort in which the unbounded solution beat the search. *Synthetic data, this project's implementation of the model.*
- **The shuffled-family check is a diagnostic with a narrow guarantee.** It is exact only when a dyad's physiology is unrelated to its family in every respect. It rejected in 4.0% of cohorts with synchrony inert and 4.5% with a hidden moderator, and in 3.0% when synchrony was related to symptoms and outcome without moderating anything (nominal 5%, 200 cohorts each). *Synthetic data.*
- **Two controls catch two different impostors.** When the infant's own RSA level was the real moderator, the unadjusted analysis credited synchrony in 45% of cohorts and the analysis with own-RSA products in 4%. When a shared task time course produced the slope, re-paired mothers showed the same "moderation" in 100% of cohorts, which exposes it. *Synthetic data.*
- **A larger design with a longer recording can see it.** With 800 dyads enrolled and 30 minutes of epochs, the same -0.15 was detected in 82% of 250 cohorts by the mean-structure analysis of the mother-report outcome, with estimates averaging -0.15, and in 69% with an independent informant's score, on which the same effect is -0.13. *Synthetic data.*
- **The preregistered rule, run as a whole.** With the smallest effect of interest on the primary outcome's own scale (-0.15 on an independent informant's score), the primary test was significant in 82% of 250 cohorts at the proposed design, and the rule declared H1 supported in 71% (an abbreviated rule: 19 shuffles where the plan specifies 999, and one re-pairing). With synchrony inert the rule declared H1 refuted in 22% of cohorts, supported in 1.6% and neither in 76%. *Synthetic data.*
- **One conjecture of this project failed.** The published model class did not produce false positives from outcome skew alone. With synchrony inert its robust Wald test was significant in 5.2% of cohorts on a linear outcome (5.1% from one start) and 4.1% under a confounded, skewed null. *Synthetic data.*
<!-- /generated -->

## Run it

Requires [uv](https://docs.astral.sh/uv/) and Python 3.11 or later. `uv sync` creates a project-local environment with numpy and scipy, plus pytest and statsmodels for the tests.

```
uv sync
uv run pytest                      # core logic, provenance, documents
uv run syncstress audit            # recompute what the published numbers imply
uv run syncstress provenance       # offline rules over the evidence base
uv run syncstress report           # regenerate docs/results.md and the generated blocks
uv run syncstress build            # rebuild workbench/index.html
```

Slower, optional:

```
uv run syncstress provenance --online --refetch   # fetch every source again and re-match every quote and number (needs network, under a minute)
uv run syncstress run                   # rerun the whole simulation: about two hours on an 11-core laptop, under an hour on 150 cores
uv run syncstress run --scale 0.1       # a quick, noisier version
uv run python tools/check_optimizer.py  # compare the model's search with a wider one on synthetic cohorts
uv run python tools/check_first_stage_error.py  # the mean-structure test with and without the first stage's error
uv run pytest -m slow                   # Monte Carlo check of a false-positive rate
```

The simulation is seeded (`--seed`, default 20261219), with one seed sequence per scenario, so `--only <scenario>` gives the same cohorts whether a scenario runs alone or with the rest. Rerunning with the same seed and code on the same kind of machine gives the same results files.

The committed results were computed on rented Linux x86-64 machines. An Apple-silicon laptop does not reproduce them bit for bit: the optimizer takes slightly different paths under a different math library. One scenario was run on both with the code as of the third review. Of its 229 summary numbers, 138 were identical, and the largest difference was 0.014, in the share of significant estimates that are negative for a sensitivity model. Between two Linux machines of different types, one scenario of the final pass was run twice and all 4,792 of its numbers were identical. Expect differences of that size, not identical files.

## Use it on your own data

The same battery runs on any dataset with epoch-level RSA for two partners, an exposure and a later outcome. Everything stays on your machine.

```
uv run syncstress demo-data --out examples      # writes a SYNTHETIC example in the input format
uv run syncstress analyze --epochs examples/SYNTHETIC_epochs.csv --dyads examples/SYNTHETIC_dyads.csv
```

`analyze` prints a short reading and can write the full report with `--out report.json`. Input columns are described in `src/syncstress/analysis.py`. `--covariates` adds dyad-level columns as main effects and `--interact` also enters their products with the exposure. A dyad with no exposure contributes its physiology and is left out of the outcome model. The command does not impute, does not model why data are missing and does not correct for more than one test.

## Layout

```
evidence/    sources.json, claims.json, published_values.json, dag.json, verification_log.json
docs/        brief, scientific case, study design, validation plan, novelty search, decisions, results (generated)
src/syncstress/
    dgp.py          synthetic cohort generator, calibrated to published summary statistics
    estimators.py   baseline, latent model (searched and single-start, improper solutions refused), mean-structure estimator, permutation test
    design.py       closed-form reliability, power and exaggeration
    simulate.py     Monte Carlo runner        scenarios.py   the synthetic worlds
    audit.py        arithmetic on published numbers
    provenance.py   quote and number verification
    analysis.py     the battery for one dataset
    report.py       generated documents       workbench.py   page builder
results/     simulation output (synthetic), optimizer check, standard-error check, superseded runs
tools/       citation refresh, result-claim refresh, optimizer check, standard-error checks
tests/       pytest suite
workbench/   index.html
```

## How claims are kept honest

- A **finding** must cite exactly one source and carry a verbatim quote. `provenance --online` refetches the PubMed, PubMed Central or Crossref record, or the public page, and requires the quote to appear in it. The offline check fails if a quote has changed since it was verified.
- Citations are built from bibliographic records by `tools/refresh_citations.py`, not typed.
- Every number taken from the anchor paper is listed with the table cell or sentence position it comes from and is re-read, with its sign, from the fetched full text.
- An **inference** or **gap** must say what it rests on and may not carry a quote.
- Every simulation number in a document is generated from `results/`. A test fails if a document is stale.

## What this cannot establish

- Whether synchrony buffers children. That needs real data with a reliable measure.
- That the published estimate is inflated. The arithmetic shows it could be and how to check.
- That the authors' software behaves like the model implemented here. They were not compared.
- Anything causal or clinical.
- That any cohort holds the variables this question needs.

More in `docs/decisions.md`, including two of this project's own ideas that failed their checks.

## Independent review

Models from two other vendors reviewed the project over several rounds and found errors that changed its results, including a false headline statement that was withdrawn. No domain expert has reviewed it.

<details>
<summary>What each round found and what changed</summary>

A model from a different vendor reviewed the citations, the calculations and the critical assumptions without write access. It confirmed that the sampled quotes were present in their sources, that every published number matched, that its own arithmetic reproduced the audit, and that the model's likelihood agreed with numerical integration. It also found fourteen problems. The ones that changed results:

| Finding | Response |
|---|---|
| The latent model was fitted from one start and could stop at a solution with the wrong sign. | Multi-start search, a refit when the null model wins. Measured against a wider search in `results/optimizer_check.json`. The whole simulation was rerun, and the earlier results are in `results/superseded/`. Checking this fix exposed a further defect, improper solutions reported as estimates, which was fixed and the simulation run a third time. |
| A headline statement, that the published coefficients imply an impossible variance, was false. | Withdrawn. Replaced by the U-shaped variance prediction in [C-AUD-07]. |
| Reliability of 0.1 was presented as following from the paper. | Now a planning estimate with a range of 0.05 to 0.28. |
| Power figures mixed two definitions of reliability, and the proposed design fell short of its own target. | One definition everywhere. Proposed design raised from 600 to 800 dyads. |
| `analyze` crashed with covariates, ignored them in the permutation test and rejected a missing exposure. | Fixed and tested. |
| The check of published numbers ignored signs. | Signed match at a stated position. Tests for a flipped sign and a moved number. |
| The permutation test was described as exact without its condition, and a non-significant result was over-read. | Condition stated. A scenario measures its size when the condition fails. |
| Nineteen claims said more than their quotes. | Narrowed. |

A second independent pass, started fresh, then re-checked the corrected version. It reproduced every published number, every quotation, the whole audit and the likelihood. It judged six of the fourteen findings fixed and eight partly fixed, and found ten further problems. The ones that changed results:

| Finding | Response |
|---|---|
| The latent model's likelihood has no maximum. A constructed cohort beat the search with an estimate of the opposite sign. | Reproduced. The model is now fitted under an explicit lower bound on the outcome's residual variance, with starting points aimed at the unbounded solutions. Claims of finding "the highest likelihood" were removed. The simulation was run again. |
| The sensitivity model with exposure-dependent variance escaped the improper-solution check. | The check covers every dyad's fitted variance. |
| A fit could be significant without having converged. | An estimate requires positive curvature and a Newton decrement under 0.001. |
| The proposed design's 83% power was for the mother-report outcome, not the preregistered primary one (68%). | The effect of interest is defined on the primary outcome's scale, the other reading is costed (1,055 enrolled), and the primary analysis and the whole decision rule are simulated. |
| "One start" meant different procedures in two commands. | One procedure. |
| Coverage was computed against the wrong target for several analyses. | Reported only where the fitted coefficient estimates the structural interaction. |
| The analysis command mishandled six kinds of input. | Fixed and tested. |
| A quote could be re-filed under another source and still pass. | Quotes are bound to their source and address. |

A third independent pass re-checked that version. It proved the likelihood bounded under the constraint and reproduced the power figures under both readings of the effect size. It judged four of the ten second-round findings fixed and six partly fixed, and found eleven further problems. The ones that changed results:

| Finding | Response |
|---|---|
| The sensitivity model with exposure-dependent variance still missed a better solution. | Variance slopes are limited and a fit on the limit counts as improper. Nine more starting points get a full optimization. A benchmark on fresh cohorts measures what the search still misses. |
| The simulated decision rule was not the stated rule. Failed re-paired fits passed, the wrong outcome was re-paired, one product term was missing, and a cohort could both support and refute. | Rewritten to the stated rule, with refutation checked first. The simulation was run again. |
| The abbreviated permutation test was called a lower bound on the planned one. | Removed. |
| The likelihood-ratio statistic went stale when Newton steps moved a solution. | Recomputed after refinement. |
| Coverage was still reported against the wrong target in some synthetic worlds. | One tested rule for which fits target the structural interaction. |
| Two more inputs broke the analysis command, and the epoch search skipped part of its range. | Fixed and tested. |

A fourth pass by the same model re-checked those fixes and saw no reason to rerun the simulation. It found eight further problems. The ones that changed code:

| Finding | Response |
|---|---|
| The plan and the simulation defined the primary model differently. | The plan now says covariates are main effects in the primary model and their products with the exposure are a robustness condition. The simulated fit has no covariates, because none affects the child in the synthetic worlds, and says so. |
| Regressions that could not be estimated were reported as estimates, one with p = 3e-184. | The regression routine refuses a design that does not identify every coefficient. |
| The re-paired control was defined twice. | One function classifies a re-pairing and one rule decides the control, in the simulation and the analysis command. |
| A statistic went stale on an early exit after a Newton step. | Recomputed. |

The owner then asked for a different reviewer. A fifth pass, by a model from a second vendor, attacked something the first four had not examined: the standard errors of the primary estimator.

| Finding | Response |
|---|---|
| The mean-structure estimate's standard errors treated the synchrony score as known. With a large interaction and a noisy score, nominal 95% intervals covered 89%. | Errors now come from the stacked estimating equations of both stages. Measured coverage at that design: 95.7%, against 89.3% before. No change at the proposed design. The simulation was run again. |
| The closed-form planning error is a small-effect approximation and overstates power for a large interaction at low reliability. | Stated in the code, on the calculator and under Limits. The simulation is the check. |
| Four more inputs broke the analysis command, and zero re-pairings counted as a pass. | Refused or set aside, with tests. |
| Three diagnostics were wrong after a Newton step, a coverage rule missed four settings, and the published numbers were not bound to their source. | Corrected. No reported number depended on them. |

The same reviewer then re-checked the correction against an independent derivation and a weighted refit of both stages. Verdict: correct, with a stated limit.

| Finding | Response |
|---|---|
| The corrected error is first order. At the published design, where the spread of synchrony across dyads is weakly identified, it is conservative: the reviewer measured a 3.0% false-positive rate and 14.0% power for an interaction of -0.50, against 6.0% and 28.5% with the uncorrected error. | Stated as a limit and measured here on 4,000 cohorts a world: 1.4% against 4.0% with synchrony inert, and identical rates at the proposed design (`docs/results.md`, section 9). The estimator is unchanged. The analysis command reports both errors. |
| The fallback to the uncorrected error is not counted in the simulation, and the tests of the correction cannot see the sign of its cross term. | Both stated. No fallback in 21,401 fits counted here. The sign was confirmed by the reviewer against the weighted refit and here by a delete-one-dyad jackknife. |

</details>

The full list, with what was not acted on, is in `docs/decisions.md`.

## Sources and credit

The finding, cohort and model under study are the work of Lan, Zhang, Lunkenheimer, Chang, Li and Wang (2024). All sources are listed with links in `evidence/sources.json` and in the workbench. This repository was produced by an AI agent directing research sub-agents, with independent review by models from two other vendors. Its outputs have not been reviewed by a domain expert. Nobody named in it was contacted, and nobody named has reviewed or endorsed it.

## Licence

The code and the documents are under the MIT licence (`LICENSE`). The verbatim quotations in `evidence/claims.json` are short excerpts from the cited publications, reproduced for verification, and remain their publishers'. The fetched source records are not in the repository: `uv run syncstress provenance --online --refetch` downloads them.
