# Validation and preregistration plan

A staged path from what exists to a confirmatory test. Each stage has a decision rule and a cost. Nothing here has been run on real data. No stage assumes access to a cohort, a scanner or funding. Stages 0 and 1 need only someone who already holds a suitable dataset.

## Stage 0. Re-analysis of data that already exist

**Who.** The holders of a dataset with epoch-level RSA for both partners, a maternal symptom score and a later child outcome. Two are known from the literature: the anchor study's and the replication's [C-LAN-01] [C-SYN-01]. This project has neither and has not asked for them.

**What.** One command, run locally, on two CSV files. Nothing leaves the machine.

```
uv run syncstress analyze --epochs epochs.csv --dyads dyads.csv \
    --exposure <column> --outcome <column> --permutations 999
```

A dyad without the exposure, the outcome or a named covariate contributes its physiology only, so the 17 anchor-study dyads without a symptom score would be kept for estimating synchrony and dropped from the outcome model. That is close to, and not the same as, the full-information likelihood the authors used.

It reports, with plain-language readings:

1. The estimated reliability of a dyad's synchrony score, and the epochs needed to reach 0.5.
2. The interaction from an observed-slope baseline, from a mean-structure-only estimate with robust errors that include the first stage's sampling error, and from the latent model fitted two ways: from a fixed set of starting values with the best solution kept, and from a single start. An improper solution is reported as no estimate, with the reason [C-AUD-09]. In a sample the size of the published one, the mean-structure error with the first stage included is conservative, so the report also gives the error without it and both should be read (`docs/decisions.md`, item 51).
3. The same after adding the products of the exposure with each partner's own mean RSA, and with any covariate named under `--interact`. Infant negative affect should be named there if the dataset holds it.
4. A shuffled-family permutation p-value, read as a diagnostic of whether family assignment matters, and the mean-structure analysis with mothers re-paired 20 times. The report counts the re-pairings that left any synchrony variance to analyse and gives the chance of that many significant results at the 5% level.
5. A test of whether the outcome's variance changes with the exposure.
6. A design analysis at the precision implied by the primary p-value.
7. The latent model's convergence diagnostics, and a statement when the two ways of fitting it disagree.

Three further checks need a few lines in any statistics package.

8. The outcome on a log or count scale, and with squared terms.
9. If the still-face recordings of the same group [C-SYN-13] cover the same dyads, the interaction in the stress task. Whether they do is not stated in print.
10. In the replication sample, treating the no-interaction period as the control it is [C-SYN-17].

**Decision rule.**

| Result | Reading | Next |
|---|---|---|
| Mean-structure estimate negative, real family assignment stands out, nothing with re-paired mothers, estimate survives own-RSA products | H1 has passed checks it could have failed. Not confirmation: the permutation also responds to a direct association of synchrony with symptoms or outcome | Stage 2 and 3 are worth their cost |
| Latent estimate significant, mean-structure estimate near zero, outcome variance changes with the exposure, real family assignment does not stand out | Consistent with A1: the latent result may rest on outcome variance. Each of these checks is weak alone, and together they do not prove it | Report it. Stage 2 before any new outcome study |
| Interaction disappears with own-RSA products, or appears with re-paired mothers | A2 | Redefine the moderator before going further |
| Reliability under 0.3 and everything inconclusive | The design cannot answer the question | Stage 2 |

In the synthetic stress test the published design has low power for a modest true effect on every test taken singly (`docs/results.md`, sections 1 and 4), so an inconclusive Stage 0 would be unsurprising if H1 were true and is not evidence against it. The probability of each row as a whole was not simulated at the published design.

## Stage 1. An independent dataset

The same battery on a second existing dataset. The replication recorded five minutes of time-varying RSA per task [C-SYN-14] in 129 dyads with play data [C-SYN-15], so its within-dyad information differs from the anchor study's. Agreement between two datasets on the mean-structure estimate would be worth more than either latent-model result alone.

## Stage 2. A measurement study

**Purpose.** Establish whether dyad-level synchrony is a stable property that can be measured, before any outcome is involved. No such estimate was found in print [C-NOV-01].

**Design.** About 60 dyads at 6 months. Two visits one to two weeks apart. Four periods per visit: no interaction, free play, mild stressor, reunion. At least 15 minutes of usable play recording at each visit. ECG for both partners, respiration belt for the mother, movement sensors for both.

**Estimates.** Two quantities kept apart, each with an interval. Measurement error: the reliability of the score within a session, from the multilevel model and from split halves of the recording. Stability: the correlation of a dyad's true synchrony across visits, estimated in a model that separates it from within-session error. Then the correlation of a dyad's synchrony across tasks, the mean and spread of surrogate-pair slopes, and the change in all of these after adjusting for respiration and movement.

**Decision rule.** A feasibility criterion, not a verdict on the construct. At the planning inputs a 15-minute score has reliability of about 0.43, so two visits of a perfectly stable property would correlate at about 0.43. An observed test-retest correlation near 0.4 therefore says nothing against stability. The rule is applied to the two estimates separately. If the within-session reliability cannot reach 0.5 at a recording length families tolerate, or if the stability of true synchrony across two weeks has an interval lying below 0.5, a 24-month moderation study built on a single-session score is not worth running as designed. Otherwise the estimated variances go into the design calculator for Stage 3.

**Why about 60.** A correlation of 0.5 is estimated to within roughly plus or minus 0.2 at that size, and a disattenuated stability less precisely than that. The number is a starting point to be checked by simulating this design with the stress-test generator before any recruitment.

## Stage 3. A confirmatory cohort

**Sample size.** From the design calculator, using the planning inputs derived from the published tables, and compared with simulation in `docs/results.md`. The columns give dyads with the outcome. Enrolment must be larger by the expected loss to follow-up: at 25% loss, 554 dyads with the outcome means about 739 enrolled. The proposed design in the stress test enrols 800 to leave a margin. The numbers change with Stage 2's estimates.

The effect size is on the scale of the outcome as analysed, here an independent informant's score. An earlier draft left that unstated, and an independent reviewer showed the consequence: if -0.15 were meant on the latent child scale, an informant score with reliability 0.70 would carry a coefficient of about -0.13, and 800 enrolled would give about 68% power, not 83%. The note under the table gives the enrolment that reading needs. Section 8 of `docs/results.md` simulates the primary analysis and the whole decision rule under the definition used here.

<!-- generated:design_table -->
| Usable play recording per dyad | Reliability of the dyad score | Dyads with outcome for 80% power at -0.10 | at -0.15 | at -0.25 | Enrolled for -0.15 at 25% loss |
|---|---|---|---|---|---|
| 3 min (12 epochs) | 0.11 | 6,628 | 2,946 | 1,061 | 3,928 |
| 10 min (40 epochs) | 0.33 | 2,292 | 1,019 | 367 | 1,359 |
| 20 min (80 epochs) | 0.50 | 1,500 | 667 | 240 | 890 |
| 30 min (120 epochs) | 0.61 | 1,246 | 554 | 200 | 739 |
| 45 min (180 epochs) | 0.70 | 1,079 | 480 | 173 | 640 |

Planning arithmetic for the mean-structure analysis, not the joint likelihood. Reliability is that of the precision-weighted score, the one definition used for every power figure in this project. Inputs are the planning values derived from the published tables, with 15-second epochs, independent epochs, an error-free exposure independent of synchrony and a main association of 0.20 between exposure and outcome. The main association of 0.20 is likewise on the scale analysed. In the simulation it is 0.20 on the latent child scale, about 0.17 on an informant's score, which moves the 30-minute requirement at -0.15 from 554 to 561. **Which scale.** Each effect size is on the scale of the outcome as analysed. If -0.15 is meant on the latent child scale and the outcome is an independent informant's score with reliability 0.70, the coefficient on that score is -0.125. Thirty minutes of recording then needs 791 dyads with the outcome (1,055 enrolled), and 800 enrolled gives 68% power where the table's reading gives 83%. In the 9 simulated design cells with a true effect, the formula's power differed from the simulated power of the mean-structure analysis by at most 10 points (formula higher), with 200 cohorts a cell.
<!-- /generated -->

**Primary analysis, fixed in advance.**

- Estimand and definitions as in `docs/study_design.md`, sections 3 and 4.
- Outcome from an informant other than the mother. The smallest effect of interest, -0.15, is defined on the scale of that score as observed.
- Estimator: mean-structure-only, with HC3 errors plus the sampling error of the first-stage synchrony model, and the latent model reported beside it.
- Covariates, listed before data collection, as main effects in the primary model. Their products with the exposure enter the adjusted analysis of condition 3.
- One test, two-sided, alpha .05, of the play-task interaction.
- Confirmation requires the four conditions of H1. Refutation is a 90% interval inside -0.10 to +0.10, and it is checked first, so a cohort cannot be both. The adjusted analysis of condition 3 includes the products of the exposure with each partner's own mean RSA and with infant negative affect. Condition 2 uses 999 shuffles and 20 re-pairings on the primary outcome. A re-paired fit that fails does not count as a pass. A re-pairing whose score has estimated reliability under 0.01 has collapsed and does not count against the control. Among the rest, no more may be significant than chance allows (binomial at 5% each, p above .05).

**Secondary, fixed in advance.** The contrast of the interaction between play and stressor in the same dyads (A3). Shuffled-family permutation with 999 shuffles (A1). Re-paired mothers (A2). The no-interaction period. The partner-symptom negative control (A4). The sensitivity analyses of `docs/study_design.md`, section 9.

**Before unblinding.** The whole analysis is run on synthetic data produced by this repository with the real design's dimensions, and the code is frozen. The stress test is rerun at the achieved sample size and epoch counts. That gives the false-positive rate of the planned analysis in the simulated worlds at those dimensions. It does not make the rate known for the real data, whose departures from the simulation are the open question.

## Stage 4. Exploratory imaging

Only if Stage 3 confirms H1. No confirmatory imaging hypothesis is justified now [C-NEU-11].

One pre-specified frontoamygdala measure, to be fixed before any data are seen. Postnatal maternal mental health [C-NEU-05] and a protective-factor analysis in infants [C-NEU-03] both implicate amygdala-prefrontal connectivity in general terms. They do not single out one shared edge, so the choice of edge would be this project's and would need its own justification. The aim would be an effect size with an interval and a reliability estimate for the circuit, not a test. Edge-level reliability in infants is low [C-NEU-06], recent results from the most relevant cohort are null at the network level [C-NEU-04], and effects in this field are small [C-NEU-07]. A moderation test on a brain outcome would need pooled multi-site data.

## What would change this plan

- A published reliability or test-retest estimate for dyadic RSA synchrony. Stage 2 would shrink or disappear.
- Evidence that the authors' software does not respond to outcome variance in the way this project's implementation does. Section 6.2 of the scientific case would be withdrawn.
- A Stage 0 result in which the mean-structure estimate is as large as the published one. A1 would lose most of its force.

## Threats this plan does not remove

- Confounding of the main association by liability and adversity. Only a genetically informed or intervention design addresses it.
- Whether a questionnaire score at 24 months measures the same thing across levels of maternal symptoms.
- Generalization beyond the population sampled.
- The possibility that the alternatives listed are not exhaustive.
