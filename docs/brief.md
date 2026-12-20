# Reviewer brief

**For** a researcher in developmental psychophysiology or developmental neuroimaging who has ten minutes.
**What this is.** A proof of concept of how AI agents can work alongside a domain expert. It takes one published result, Lan et al. (2024) on mother-infant RSA synchrony, and carries it from literature to a testable design with a runnable stress test. It was prepared by an AI research agent at the request of the repository's owner. Nobody named in it was contacted, and nobody named has reviewed or endorsed it.

**What it is not.** Not a discovery, not a re-analysis and not a critique from people who know the data. It uses public sources and synthetic data only. The authors of the anchor study are the people best placed to say where this is wrong.

## The question

The anchor study reported that maternal depressive symptoms at 6 months predicted child internalizing at 24 months less strongly in dyads with higher RSA synchrony during play [C-LAN-01]. Is that interaction specific to dyadic co-regulation, or is it what a 3-minute measurement and a latent-moderator model would return anyway?

## What the work found

Each line says whether it is arithmetic on published numbers or behaviour on synthetic data. None is a finding about real families.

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

## What it does not show

- That the published finding is wrong. An independent sample found the same sign [C-SYN-01], and the simulation shows the published design would usually be silent about a modest true effect, not that the effect is absent.
- That the authors' software behaves like the model implemented here. The two were not compared.
- Anything causal, and anything about clinical use.

## Why it may be of interest beyond RSA

- **The same arithmetic governs imaging moderation.** A protective factor multiplied by maternal distress, predicting an infant brain measure, has the structure analysed here [C-NEU-03]. The design calculator takes a moderator's within-session reliability directly. One infant study reports reliabilities of 0.14 to 0.18 for single connectivity edges [C-NEU-06]. The calculator does not cover an unreliable outcome.
- **No confirmatory imaging hypothesis is proposed.** The evidence does not support one [C-NEU-11]. The reasons, and a narrow exploratory aim that would be defensible later, are in the scientific case.
- **Nothing assumes a cohort has the data.** The public sources this project checked do not document cardiac or interaction measures in the Pregnancy During the Pandemic cohort [C-NEU-12]. That is a statement about those pages, not about the cohort.

## The highest-value next step

A re-analysis of data that already exist, by the people who hold them. One command runs locally on two CSV files and reports the synchrony score's reliability, the interaction estimated four ways (including the latent model both searched and from one start, with a flag for improper solutions), a shuffled-family permutation test, re-paired mothers, own-RSA controls and the variance check.

```
uv run syncstress analyze --epochs epochs.csv --dyads dyads.csv --permutations 999
```

If the mean-structure estimate is as large as the published one and the real family assignment stands out, the buffering reading has survived tests it could have failed. If the estimate changes with the optimizer's starting values, if the fitted model's residual variance for the outcome is near zero, or if the evidence sits in outcome variance, that is worth knowing before another cohort is built on it. The synthetic results say an inconclusive answer is the most likely one at this design. That would itself make the case for a short measurement study before any new outcome study (`docs/preregistration_plan.md`).

## What was checked, and how

<!-- generated:checked -->
- 67 of 67 quotations matched verbatim against records fetched from PubMed, PubMed Central, Crossref or the public page (checked 2026-12-20). 39 of 39 numbers from the anchor study re-read, with their signs, from its table cells and sentences. Both checks rerun with one command, and tests confirm that a changed quote, a flipped sign or a moved number is caught. A matched quote shows the words are in the record. It does not show the reading of them is fair.
<!-- /generated -->
- The model's likelihood verified against a direct multivariate-normal calculation, and its multilevel part against an independent library. Design formulas compared with simulation.
- Five full independent review passes by AI models from two other vendors, and one narrow re-check. The first found fourteen problems, two of them serious: the model fit could stop at a wrong solution, and one headline statement about variance was false. The second reproduced the audit, every published number and every quotation, and then found that the model's likelihood has no maximum without a constraint, that convergence was not being checked before inference, and that the proposed design's power had been stated for the wrong outcome. The third proved the constrained likelihood bounded, then found that the simulated decision rule did not match the stated one and that a sensitivity model's search still missed solutions. The fourth found regressions that could not be estimated being reported as estimates. The fifth, by a different model, found that the primary estimator's standard errors ignored the uncertainty of the synchrony score, which left nominal 95% intervals covering 89% in one regime. The narrow re-check confirmed the correction and showed that it errs the other way with twelve epochs, where the test now rejects less often than its nominal rate. That is measured and stated as a limit. Each was corrected, and the simulation was rerun whenever a correction could change a number. The findings and responses are summarized in the README. That each pass found something is a reason to treat what remains as unreviewed, not as cleared.
- Two of this project's own ideas failed their checks and are recorded as failures (`docs/decisions.md`).

## Credit

The finding, the cohort and the latent-slope model are the work of Lan, Zhang, Lunkenheimer, Chang, Li and Wang (2024). The replication is Somers (2025). The imaging evidence cited is from the Lebel laboratory and others named in the evidence map. The statistical ideas used are established ones: design analysis (Gelman and Carlin), controlling confounds of interactions (Keller), correcting unreliable random slopes (Lai and Liu), surrogate pairings (Moulder and colleagues), negative controls (Lipsitch and colleagues). What this project adds is their assembly around one finding, the arithmetic and simulation specific to it, and the tooling to rerun all of it.
