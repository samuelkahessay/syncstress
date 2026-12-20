# Study design

This document states what would be estimated, under which assumptions, and what would count against each explanation. It describes a design. It does not assume that any cohort holds these variables or that anyone has agreed to run it.

## 1. Three different questions

The published paper's language ("buffers", "protective") reads as causal. The design supports a narrower claim. The three questions below need different evidence and are kept apart throughout.

| Question | What it asks | What the two-wave design can say |
|---|---|---|
| **Association (effect-measure modification)** | Does the slope of 24-month internalizing on 6-month maternal symptoms differ across levels of synchrony? | This is what the interaction coefficient estimates, if the model's form is right and measurement is not differential. |
| **Causal inference** | Would changing maternal symptoms change child internalizing less in high-synchrony dyads? Would changing synchrony change what maternal symptoms do? | Neither. The first needs the exposure to be as-if randomized within levels of synchrony. The second needs that for synchrony as well [C-CAU-01]. |
| **Explanation (mechanism)** | Is physiological co-regulation the process that protects the child? | Not addressed. A moderation pattern is compatible with co-regulation, with a marker of some other dyadic or infant property, and with artifact. |
| **Prediction** | Does a dyad's measured synchrony improve the forecast of a child's later internalizing? | Testable by cross-validation. In the synthetic stress test a 12-epoch score adds nothing out of sample even when the true interaction is large (see `docs/results.md`). No clinical utility is assumed. |

## 2. Hypotheses

**H1, dyad-specific buffering.** In the population of mother-infant dyads at about 6 months, the standardized slope of 24-month child internalizing on maternal depressive symptoms falls as dyad-level play synchrony rises. In symbols, the interaction is negative. To count as support, all of the following must hold in a design with at least 80% power for an interaction of -0.15.

1. The primary estimate is negative and its 95% interval excludes zero. The primary estimate is the mean-structure-only estimate with the outcome from an informant other than the mother. Its model holds the covariates of section 3 as main effects. Their products with the exposure are not in it: those enter at condition 3. Its standard error is robust and includes the sampling error of the first-stage synchrony model.
2. The two controls are consistent with a dyadic effect. (a) The real family assignment stands out: shuffled-family permutation p at most .05 on the primary outcome. (b) No interaction appears when mothers are re-paired. Each of 20 re-pairings is analysed like the primary estimate and lands in one of four places: collapsed (the re-paired score has estimated reliability under 0.01, so there is nothing to moderate with), quiet (an estimate that is not significant), significant, or failed for another reason. The control passes when none failed and, among those that gave an estimate, no more are significant than chance allows (binomial at 5% each, p above .05). Twenty collapsed re-pairings pass: that is what a score that depends on the real pairing predicts. A failed fit shows nothing either way and does not count as a pass. Passing is necessary and not sufficient, because the permutation also rejects when synchrony is related to symptoms or to the outcome without moderating anything (section 8).
3. The primary estimate stays negative, with a 95% interval excluding zero, after adding the products of maternal symptoms with each partner's own mean RSA and with infant negative affect [C-INT-01]. The stress test fits all three products. `syncstress analyze --interact` adds the product for any named covariate.
4. The mean-structure-only estimate with the mother-reported outcome has the same sign.

**H1 is refuted** for practical purposes if, in that design, the 90% interval of the primary estimate lies inside -0.10 to +0.10. That is a demanding rule: when the true interaction is zero the proposed design meets it in a minority of cohorts (`docs/results.md`, section 8), so a true null will often be left unresolved.

The two verdicts cannot both hold. Refutation is checked first: an estimate that is significantly below zero and whose 90% interval still lies inside -0.10 to +0.10 is a detectable interaction too small to matter, and it counts as refuted. Every cohort is then supported, refuted or neither. An independent reviewer found that an earlier wording allowed both at once.

The simulation of this rule (`docs/results.md`, section 8) differs from it in three ways. It uses 19 shuffles where the plan uses 999, and one re-pairing where the plan uses 20, both for run time. And its primary model has no main-effect covariates, because no measured covariate affects the child in these synthetic worlds: infant negative affect is related only to how many epochs are lost, in the scenarios with messy measurement. An independent reviewer refitted the primary model with negative affect and its product with the exposure on the cohorts of an earlier run. Condition 1 was then met in 202 of 250 signal cohorts against 206, and in 6 of 250 null cohorts against 5. The simulated rates describe the abbreviated rule and are not bounds on the planned one.

Conditions 1 and 3 use Student's t on the residual degrees of freedom. The refutation interval uses the normal quantile 1.645. At the proposed sample size the two differ in the third decimal.

The value -0.15 is this project's choice of a smallest effect of interest. It is defined on the scale of the scores as observed: SD of the primary outcome score per SD of the symptom score, per SD of true synchrony. It means that at one SD above mean synchrony, an association of 0.20 would fall to 0.05. Defined on the latent child scale instead, the same number would be about -0.13 on an informant score of reliability 0.70 and would need a larger sample (`docs/preregistration_plan.md`, Stage 3). It is generous next to typical moderator effects [C-INT-05].

**Alternatives.** Each makes a prediction that separates it from H1.

| | Alternative | Why it is credible | What it predicts that H1 does not |
|---|---|---|---|
| A1 | **Noise, selection and a model that cannot tell synchrony from any hidden moderator.** The true interaction is near zero or small. A 12-epoch slope is probably mostly noise, significant estimates from such a design are large by construction, and a latent-moderator model can draw evidence from outcome variance and has several likelihood modes. | [C-AUD-03] [C-AUD-04] [C-AUD-08] [C-AUD-09] [C-INT-06] | The mean-structure-only estimate is much smaller than the latent-model estimate. The real family assignment does not stand out among shuffled ones, which is weak evidence taken alone, since failing to reject is not equivalence. A study with a reliable score finds an interaction under 0.2 in size. |
| A2 | **Not dyadic.** The moderator is a property of one partner (own RSA level, reactivity to the task, movement and vocalization) and not of the coupling. | [C-MEA-04] [C-MEA-07] [C-MEA-08] [C-SYN-02] [C-SYN-17] | The interaction appears with re-paired mothers. It vanishes when the exposure is multiplied by each partner's own RSA level. "Synchrony" from a period without interaction moderates as well. |
| A3 | **Context-dependent sign.** Synchrony marks openness to the partner. It buffers in calm play and amplifies under stress. | [C-SYN-03] [C-SYN-04] [C-SYN-05] [C-SYN-08] [C-LAN-10] | In the same dyads, the interaction is negative in play and positive after a stressor. H1 as stated is silent on stress contexts, so this refines H1 more than it refutes it. |
| A4 | **The association being moderated is not an effect of exposure.** Shared liability, persisting symptoms and the mother as sole informant produce it. | [C-CON-01] [C-CON-04] [C-CON-05] [C-CON-07] [C-LAN-07] | The main association shrinks with an independent informant and after adjusting for concurrent symptoms. A paternal-symptom negative control shows a similar association. Whatever synchrony moderates is then not the harm done by depression. |
| A5 | **Scale and functional form.** The outcome is a bounded, skewed sum score and the effects may be nonlinear. | [C-INT-02] [C-INT-03] | The interaction disappears on a log or count scale, with an item-response score, or when squared terms of both predictors are added. |

Evidence against the alternatives is recorded too. The view that depressed mothers distort reports is contested [C-CON-02] [C-CON-03]. An environmental path from parent to child symptoms exists [C-CON-06]. The simulation found the published model class keeps its false-positive rate under A5-style skew [C-AUD-06].

## 3. Definitions

| Element | Definition |
|---|---|
| Population | Mother-infant dyads recruited from the community when the infant is about 6 months old. Whether findings transfer across cultures or risk levels is not established by any source here (inference: the anchor sample is one rural community, and no cited study compares populations). |
| Exposure D | Maternal depressive symptoms at the 6-month visit, continuous EPDS total. A symptom score, not a diagnosis. Its reliability enters the model. |
| Moderator S | Within-dyad slope of infant RSA on the mother's person-mean-centered RSA across epochs of one task, as in the anchor study. A latent quantity. What is observed is a noisy estimate. |
| Outcome Y | Child internalizing problems at 24 months. Primary: a score from an informant who is not the mother. Secondary: mother-reported CBCL, to compare with published work. |
| Covariates | Fixed before analysis. Prenatal depressive symptoms, maternal history of depression, socioeconomic position, infant sex and age, infant negative affect, antidepressant use (which alters heart rate variability), feeding and sleep state at the session. |
| Negative-control exposure | Partner's depressive symptoms at 6 months. |
| Negative-control moderator | Synchrony computed after re-pairing mothers and infants, and synchrony from a period without interaction. |

## 4. Estimand

**Primary, associational.** The change in the slope of Y on D per SD of true S, with all three standardized, among enrolled dyads, adjusted for the covariates. Products of the covariates with D are a robustness condition (section 2, condition 3) and not part of the primary model:

> theta = d/ds of ( d/dd of E[ Y | D = d, S = s, C ] )

Under a linear model this is the interaction coefficient. It is a contrast on the additive scale. A different scale gives a different estimand [C-INT-03].

**Not targeted.** A causal interaction, the effect on Y of setting both D and S, is not identified here and no estimate of it is offered [C-CAU-01].

## 5. Timing

| Wave | Measures |
|---|---|
| Pregnancy or enrolment | Prenatal symptoms, history, socioeconomic position. These come before exposure and can be adjusted for. |
| 6 months, visit A | EPDS. ECG for both partners with respiration and movement sensors. Tasks in fixed order: resting period without interaction, free play, mild stressor (for example still-face), reunion. |
| 6 months, visit B, within two weeks | The same recording, to estimate test-retest stability. |
| 24 months | Internalizing from mother and from a second informant. Maternal symptoms again. |

The exposure and the moderator are measured at the same visit, so their order is ambiguous. The anchor study detected no significant association between them [C-LAN-09]. The replication reports a small positive one [C-SYN-18].

## 6. Causal diagram

The assumed structure is in `evidence/dag.json` and is drawn in the workbench. The table lists every edge with its role.

<!-- generated:dag_table -->
| Node | What it is | When | Status |
|---|---|---|---|
| G | Maternal heritable liability, history of depression | before birth | unmeasured |
| A | Family adversity, low SES, partner support | before birth | partly measured |
| P | Prenatal depressive symptoms | before birth | unmeasured in the anchor study |
| N | Infant temperament and early regulation | 6 months | measured with error |
| D | Maternal depressive symptoms (EPDS) | 6 months | self-report, reliability about .76 |
| S | True dyadic RSA coupling during play | 6 months | latent |
| R | Each partner's own RSA level and reactivity | 6 months | measurable from the same recording |
| M | Movement, vocalizing, respiration, posture, contact | 6 months | unmeasured in the anchor study |
| Sm | Measured synchrony slope (12 epochs) | 6 months | observed, reliability about 0.1 |
| U | Other moderators of the D to Y association | any | unmeasured |
| D2 | Maternal depressive symptoms | 24 months | unmeasured in the anchor study |
| Y | Child internalizing problems | 24 months | latent |
| Ym | Mother-reported internalizing (CBCL) | 24 months | observed |
| Z | Retained at 24 months | 24 months | 69% retained |

| Edge | Role | Why it is there | Evidence |
|---|---|---|---|
| D → Y | path under test | The association of interest. Whether it is causal is not established by this design. | [C-LAN-08] [C-CON-06] |
| S → Y | path under test | H1 says S changes the size of the D to Y path. A DAG cannot draw an interaction, so it is listed here. | [C-LAN-01] [C-CAU-01] |
| U → Y | hidden moderator | Any unmeasured moderator of D to Y makes the outcome fan out with D. A latent-moderator model with an unreliable moderator can credit that fan to S. | [C-AUD-07] [C-AUD-08] |
| G → D | confounding | Shared genetic liability opens a path from D to Y that is not an effect of exposure. | [C-CON-05] |
| G → Y | confounding | Maternal heritable liability, history of depression affects child internalizing problems. | [C-CON-05] |
| A → D | confounding | Adversity raises both maternal symptoms and child problems. |  |
| A → Y | confounding | Family adversity, low SES, partner support affects child internalizing problems. |  |
| P → D | confounding | Prenatal symptoms precede and predict postnatal symptoms, and have their own associations with child outcomes. | [C-NEU-02] |
| P → Y | confounding | Prenatal depressive symptoms affects child internalizing problems. |  |
| D → D2 | confounding | Symptoms persist, so D at 6 months partly stands for exposure and reporter state at 24 months. | [C-CON-07] [C-CON-04] |
| D2 → Y | confounding | Concurrent symptoms were the robust predictor in a sibling comparison. | [C-CON-04] |
| D2 → Ym | measurement | The mother's state when she rates the child may colour the rating. Contested. | [C-CON-01] [C-CON-02] [C-CON-03] [C-LAN-07] |
| Y → Ym | measurement | Child internalizing problems affects mother-reported internalizing (cbcl). |  |
| S → Sm | measurement | Twelve epochs carry little information about one dyad's slope. | [C-LAN-02] [C-AUD-03] |
| R → Sm | measurement | A partner's own level or task reactivity can enter the slope without any coupling. | [C-MEA-04] [C-SYN-02] |
| M → Sm | measurement | Movement and speech change RSA through respiration and activity. | [C-MEA-07] [C-MEA-08] |
| N → S | confounding | Infant traits may shape both coupling and later problems. The anchor study found no association with negative affect. | [C-LAN-09] [C-LAN-11] |
| N → Y | confounding | Infant temperament and early regulation affects child internalizing problems. |  |
| N → M | measurement | Fussy infants move and vocalize more. |  |
| D → S | confounding | Reported as absent in the anchor study and in preschoolers. | [C-LAN-09] [C-SYN-12] |
| D → Z | selection | If dropout depends on maternal symptoms and on the child's problems, conditioning on retention biases the interaction. | [C-LAN-03] |
| Y → Z | selection | Child internalizing problems affects retained at 24 months. | [C-LAN-03] |
<!-- /generated -->

**What the diagram says about identification.**

- The D to Y association is confounded by shared liability, adversity and prenatal symptoms, and partly reflects concurrent symptoms and the reporter. None of these is measured in the anchor study, so the main association cannot be read as an effect of exposure.
- An interaction is biased by an omitted variable when that variable predicts the part of the exposure-by-synchrony product that the exposure and synchrony themselves do not explain. A confounder with a constant, additive effect can do that, for instance when its relation to the exposure differs across levels of synchrony. An interaction can therefore be less confounded than a main effect, which is a reason it might survive A4. It is not a guarantee.
- The measured slope has three parents: true coupling, each partner's own physiology and behaviour during the task. Only the first is the construct.
- Retention depends plausibly on both D and Y. Analysing the retained dyads conditions on a common effect.

## 7. Bias risks

**Confounding.** Listed in the diagram. The key unmeasured ones are prenatal symptoms, maternal history and concurrent symptoms.

**Selection.** The anchor study lost 31% of dyads before the outcome, and 17 of the 166 have no symptom score [C-LAN-03]. Full-information likelihood assumes the loss depends only on observed variables. The stress test includes loss that depends on maternal symptoms and on the child's problems. Within dyads, epochs lost to movement or crying are not lost at random, since they depend on infant state.

**Measurement.**

- Moderator. A planning estimate puts the reliability of a 12-epoch score near 0.11, with a range of 0.05 to 0.28 [C-AUD-03]. The adult implementation described by Lewis and colleagues used 30-second epochs, and the anchor study used 15 seconds [C-MEA-06]. The source cited for short epochs supports them for infants [C-MEA-05] [C-LAN-12]. Physical activity and speech affect measured RSA [C-MEA-07] [C-MEA-08], so partners who move or vocalize together could show coupled series for that reason [C-MEA-09]. Recording respiration and movement would allow a check.
- Outcome. One informant for exposure and outcome [C-LAN-07]. A moderation that failed only for mother-reported psychopathology has precedent [C-INT-07].
- Exposure. Internal consistency of the symptom scale was .76. Error in one factor of a product lowers the reliability of the product.

## 8. Negative controls and falsification tests

| Test | Logic | Passes if | Assumption it needs |
|---|---|---|---|
| Shuffled-family permutation | Each dyad's whole recording is assigned to another family's symptoms, outcome and covariates. The slopes and the outcome's variance pattern are both kept, and every link between physiology and family is broken. | The real assignment ranks in the top 5% | Exact only under exchangeability: the recording, with its level, quality and number of usable epochs, is unrelated to the family's symptoms, outcome and missingness. That is stronger than "no moderation". If synchrony is related to symptoms, as one sample reports [C-SYN-18], or predicts the outcome directly, the test can reject with no moderation. A non-significant result does not show that the evidence is as strong under shuffling. It is a diagnostic of whether family assignment matters. The stress test measures its behaviour in such a world (`docs/results.md`). |
| Re-paired mothers | Every infant keeps its own data and outcome and gets another dyad's mother. A slope that survives is not about the dyad [C-MEA-04]. | No re-paired fit fails, and among re-pairings that leave a usable score (estimated reliability at least 0.01) no more are significant than chance allows. A re-pairing with no usable score has collapsed, which is what a dyadic score predicts | Re-paired series share the task structure of real ones |
| No-interaction period | Two people who are not interacting cannot co-regulate behaviourally. | No moderation by "synchrony" from that period | The period is truly free of interaction. One sample already fails this test [C-SYN-17]. |
| Own-RSA products | A partner-level moderator must be removed as a product with the exposure [C-INT-01]. | The interaction is unchanged | Own level is measured well by the series mean. Products of covariates with synchrony, which the same source also recommends, are not entered |
| Outcome-variance pattern and mean-structure estimate | The latent model can read exposure-dependent outcome variance as moderation. | The mean-structure-only estimate agrees with the latent estimate | Robust errors are adequate at this sample size. A variance pattern is nonspecific and does not identify its cause |
| Partner's symptoms as exposure | Shares family-level confounding with the mother's symptoms but not the dyadic pathway [C-CAU-02]. | Weaker association than the mother's | The partner's own effect on the child is smaller. Low power in small samples (see results). |
| Outcome measured before exposure | Synchrony at 6 months cannot buffer an association with something measured earlier. | No interaction on an earlier infant measure | The earlier measure shares the reporter and scale problems of the outcome |
| Independent informant | Removes the reporter path from D2 to the outcome score. | Same sign, similar size | The second informant is not influenced by the mother |

Triangulation carries weight only when the approaches have different biases [C-CAU-03]. The tests here overlap less than they could and more than is ideal: most reuse the same RSA recordings, and all but the independent-informant test reuse the mother's report. Agreement among them is weaker evidence than agreement among independent designs would be.

## 9. Sensitivity analyses

1. **Scale.** Raw sum, log-transformed, negative binomial and item-response scores for the outcome.
2. **Form.** Squared terms of exposure and moderator [C-INT-02].
3. **Random-effect structure.** Covariances among the random intercept, synchrony slope and time slope fixed at zero and freely estimated, with the time origin at the first epoch (as in the anchor study) and at mid-task (as in this project's implementation). In the stress test the covariance choice changes how often a competing moderator is mistaken for synchrony.
4. **Starting values and improper solutions.** The latent model refitted from several starts, reporting every distinct solution, its likelihood, and the outcome's residual variance at each. A solution whose residual variance is at or near zero, or negative where the software allows it, is improper and is not an estimate. Any lower bound the software places on that variance is reported, because without one the likelihood has no maximum [C-AUD-09].
5. **Epoch length.** 15 and 30 seconds for mothers [C-MEA-06].
6. **Physiology.** Adjusting each series for respiration rate and movement. Lagged in place of concurrent coupling.
7. **Missing data.** Likelihood under missing-at-random, then pattern-mixture shifts of the missing outcomes by 0.2 and 0.5 SD.
8. **Exclusions.** Without antidepressant users. Without dyads under a minimum number of epochs.
9. **Unmeasured confounding of the main association.** A bias analysis stating how strong a confounder would have to be to remove it.
10. **Specification curve.** Every defensible combination of the above, reported in full, with the primary specification fixed in advance.

## 10. What the stress test adds to this design

The simulation in `docs/results.md` runs these analyses on synthetic cohorts in which the truth is known: a real modest signal, no signal, a confounded null, a hidden moderator, a competing partner-level moderator, task-driven pseudo-synchrony, and realistic measurement problems. It shows which test catches which failure, and which failures no test here catches. Its version of the published design is idealized: every synthetic dyad has the exposure and all twelve epochs, which the real sample does not, so it carries at least as much information as the published data.
