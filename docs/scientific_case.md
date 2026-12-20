# The scientific case

Tags like [C-LAN-01] point to entries in `evidence/claims.json`. Each entry is one of three kinds. A **finding** carries a verbatim quote that has been matched against the source record. An **inference** is this project's own reasoning or arithmetic. A **gap** is something a search did not find. The workbench shows the quote, the source, its design, its sample and its limits for every tag.

## 1. The question

Lan and colleagues reported that the link between a mother's depressive symptoms at 6 months and her child's internalizing problems at 24 months was weaker in dyads whose respiratory sinus arrhythmia (RSA) moved together during play [C-LAN-01]. The reading offered is that physiological synchrony buffers the child.

This project asks one question about that result.

> Is the reported synchrony-by-depression interaction specific to dyadic co-regulation, or is it what the measurement and the model would return anyway?

The question is tractable because most of it can be answered from numbers already in print, from a simulation of the published design, and from a few analyses that anyone holding a dataset of this kind can run with one command.

## 2. Why it matters

**For the finding.** The result is being built on. An independent sample found the same sign for free play [C-SYN-01] [C-SYN-16]. Two reviews conclude that synchrony is neither uniformly protective nor uniformly risky [C-SYN-08] [C-SYN-09]. Related studies, which differ from the anchor study in exposure, in how synchrony is measured and in outcome, report the opposite sign in older children during conflict in a cross-sectional design [C-SYN-03], and susceptibility or amplification patterns elsewhere [C-SYN-04] [C-SYN-05] [C-SYN-06]. The field is deciding what synchrony means, and the anchor result is one of the few infant-age data points.

**For developmental neuroimaging.** The statistical shape of the problem is not specific to RSA. A noisy dyad-level or child-level moderator, a modest main association, a mother-reported or low-reliability outcome and a sample in the low hundreds describe many analyses of protective factors, including imaging ones. The Pregnancy During the Pandemic imaging work tested social support as a protective factor for infant brain connectivity [C-NEU-03], in a field where single connectivity edges have low within-session reliability in infants [C-NEU-06] and where brain-behaviour effects have turned out smaller than early studies suggested [C-NEU-07]. The design arithmetic built here carries over to any moderator whose reliability is known. The falsification tests do not carry over as they stand, because re-pairing and the latent-slope likelihood are specific to a dyadic slope. Nothing here assumes that any cohort holds the variables this question needs. This project found no documentation of cardiac or interaction measures in that cohort in the public sources it checked [C-NEU-12] [C-NEU-10].

## 3. What is known

| Statement | Evidence | Kind |
|---|---|---|
| The interaction was B = -7.60, SE = 2.53, in 166 dyads, 115 with the outcome | [C-LAN-01] [C-LAN-03] | finding |
| Synchrony was a latent random slope estimated from up to twelve 15-second epochs per dyad | [C-LAN-02] | finding |
| The slope's between-dyad variance was marginally significant in the main-effects model (p = .09) and significant in the interaction model (p = .03) | [C-LAN-04] | finding |
| The association being moderated is small, r = .18 | [C-LAN-08] | finding |
| The mother reported both the exposure and the outcome, and no 24-month maternal symptom measure is described | [C-LAN-07] | finding |
| No significant concurrent association of synchrony with maternal symptoms or infant negative affect was detected | [C-LAN-09] | finding |
| The authors flag that the direction of their effect runs against earlier work, and that reverse direction cannot be excluded | [C-LAN-10] [C-LAN-11] | finding |
| A conceptual replication found the same sign for free play | [C-SYN-01] [C-SYN-16] | finding |
| In that replication, "synchrony" between a mother and infant who were not interacting also moderated outcomes. For 36-month internalizing the interaction had the opposite sign to the free-play one | [C-SYN-02] [C-SYN-17] | finding |
| Mean mother-child RSA synchrony is positive but small | [C-SYN-07] | finding |
| Maternal depressive symptoms relate to each partner's own RSA but not to concordance in preschoolers | [C-SYN-12] | finding |
| Person-specific slopes are often unreliable, and using them as predictors biases results | [C-MEA-01] [C-MEA-02] | finding |
| Treating the slope as latent, as the anchor study did, gave generally unbiased coefficients in one simulation study, where two-step estimates were attenuated, at a cost in precision | [C-MEA-03] | finding |
| Synchrony measures can show synchrony between people who never interacted | [C-MEA-04] | finding |
| RSA measurement is affected by physical activity, and reading aloud raised RSA amplitude in adults | [C-MEA-07] [C-MEA-08] | finding |
| Partners who move or vocalize together could show RSA covariation without co-regulation | [C-MEA-09] | inference |
| Observational interaction tests are inefficient and typical moderator effects are tiny | [C-INT-04] [C-INT-05] | finding |
| A significant estimate from a noisy design can be badly exaggerated or wrong in sign | [C-INT-06] | finding |
| A confound must enter as products with the exposure and with the moderator to be controlled in an interaction | [C-INT-01] | finding |
| Interactions can come from omitted nonlinearity or from the outcome's scale | [C-INT-02] [C-INT-03] | finding |
| A well-known developmental moderation replicated across outcomes except mother-reported psychopathology | [C-INT-07] | finding |
| The main association is inflated when one parent reports both sides, though the size of the distortion is contested | [C-CON-01] [C-CON-02] [C-CON-03] | finding |
| Genetically informed designs attribute much of the perinatal association to shared liability and to concurrent symptoms, while an environmental path also exists | [C-CON-04] [C-CON-05] [C-CON-06] | finding |
| A 6-month symptom score partly indexes chronic depression | [C-CON-07] | finding |

The evidence for the anchor result is real. It is one same-sign replication, a teacher-reported analogue in preschoolers [C-SYN-11], and a model that handled the latent moderator more carefully than a two-step analysis would [C-MEA-03]. This project found no arithmetic inconsistency in the published table [C-AUD-05].

## 4. What is missing

Four searches came back empty. Each statement below means that a bounded search found nothing, not that nothing exists. The queries and their limits are in `docs/novelty_search.md`.

1. No published estimate of the reliability, test-retest stability or cross-task stability of a dyad's RSA synchrony [C-NOV-01].
2. No simulation or power analysis for moderation by a physiological-synchrony slope [C-NOV-02].
3. No use of surrogate (re-paired) dyads as a negative control for a moderation effect. Surrogates have been used only to show that mean synchrony exceeds chance [C-NOV-03].
4. No test of a risk-by-synchrony interaction in a low-stress and a stress task in the same dyads [C-NOV-04]. The anchor study's own discussion raises task stress as the explanation for the conflicting signs [C-LAN-10], and the same group recorded a still-face task at the same age [C-SYN-13].

## 5. What the published numbers imply

These are this project's calculations from numbers printed in the paper, under assumptions stated with each one. They are a sensitivity analysis of the published summary statistics. None is a finding about the cohort, and none shows an inconsistency in the paper. `syncstress audit` recomputes them, and `evidence/published_values.json` records the table cell or sentence each input is read from.

- **The effect is very large on a standardized scale.** One SD of synchrony changes the depression slope by about half an SD of the outcome per SD of depression [C-AUD-01]. Taken literally, the fitted interaction term would generate about a quarter of the variance in internalizing at 24 months [C-AUD-02]. That is a model-implied component under independent, normal predictors, not an observed R-squared. For scale, the squared correlation of maternal symptoms with the outcome is 3%.
- **One dyad's synchrony score is probably mostly noise at this design.** A planning estimate puts the reliability of a 12-epoch score near 0.11, and between 0.05 and 0.28 across the readings of the published inputs [C-AUD-03]. The estimate is model-based. The paper does not report this reliability, and only the data can give the actual value. The paper does report that dyads differ in synchrony, marginally in one model and significantly in the other [C-LAN-04], which answers a different question.
- **A design this noisy returns large estimates or nothing.** At the published standard error, a true standardized interaction of -0.15 would be detected about 15% of the time, and the significant estimates would overstate it about 2.7-fold. The smallest estimate that can reach significance at that standard error is 0.33 [C-AUD-04]. The true size is an assumption, so this describes the design and not the published estimate.
- **The fitted model predicts a pattern in the spread of outcomes.** The outcome variance it attributes to unobserved synchrony is U-shaped in maternal symptoms: 0.2 at the EPDS mean, 6.9 one SD below it, 12.2 one SD above and 43.0 two SDs above, averaging 9.6 of a total of 37.7 [C-AUD-07]. A conditional variance above the overall variance is not a contradiction. It is a prediction the existing data could be compared with, though with 115 outcomes the comparison would be noisy and the pattern has other possible causes.

## 6. The contribution proposed here

Everything in this section is provisional. It rests on arithmetic from one paper's summary statistics and on synthetic data. Nothing here shows that the published finding is wrong.

**6.1 A reliability and design calculation the literature appears to lack.** The reliability of a dyad's synchrony score follows from three quantities every such study estimates. At the planning inputs it takes about 20 minutes of usable 15-second epochs to reach 0.5. A study's power to detect moderation scales with that reliability. The workbench exposes the calculation, uses one definition of reliability throughout, and compares it with simulation.

**6.2 A way this model class can credit synchrony for something else.** When the moderator is a latent slope that is mostly unobserved, the mean of the outcome carries little information about the interaction. The likelihood can then draw on a second source, how the variance of the outcome changes with maternal symptoms. An unmeasured moderator of the depression association that is independent of the exposure produces a variance pattern of the same form. The stress test measures how often a re-implementation of the published model class reports synchrony moderation when synchrony is inert and such a moderator exists, at three strengths [C-AUD-08].

Four limits on that claim. How much the channel matters is an empirical question that the stress test answers only for the strengths it simulates [C-AUD-08]. The variance check is nonspecific, so a variance pattern does not identify a hidden moderator, and disagreement between two tests does not prove this channel is responsible. The likelihood of this model has no maximum unless the outcome's residual variance is bounded below, and with a bound it has several modes. In about one synthetic cohort in five at this design the best solution is improper, with latent synchrony standing in for the outcome's residual, so the answer can depend on where an optimizer starts, on how the software bounds that variance and on whether improper solutions are refused [C-AUD-09]. And all of this describes this project's implementation, which was checked against direct integration over the random effects and has not been compared with the software the authors used.

**6.3 A falsification battery for synchrony moderation.** Six checks, each aimed at one alternative explanation. The first four run with one command on any dataset of this kind (`syncstress analyze`). The last two need data that command does not take. In the simulation an independent informant is included and a stress task is not.

| Check | What it would expose | Needs |
|---|---|---|
| Mean-structure-only estimate with robust errors | Evidence that comes from outcome variance and not from which dyads were more synchronous | epoch RSA, exposure, outcome |
| Shuffled-family permutation | Whether the evidence depends on which family each dyad's physiology belongs to. It is exact only if physiology is unrelated to the family's symptoms, outcome and missingness in every respect, so it is a diagnostic and not a test of moderation alone | the same |
| Re-paired mothers | A slope that does not depend on who the infant was paired with [C-MEA-04] | the same |
| Products of the exposure with each partner's own RSA level | A partner-level moderator mistaken for a dyadic one. A partial form of the recommended control [C-INT-01] | the same |
| Outcome from an independent informant | Shared-reporter effects [C-CON-01] [C-INT-07] | a second informant |
| Low-stress and stress task in the same dyads | A sign that depends on context [C-NOV-04] | a second task |

**6.4 An honest negative.** This project's first conjecture was that the skew of a sum-score outcome alone would manufacture the interaction. The simulation did not support it [C-AUD-06]. That result is kept in the record.

**What may be non-obvious to a specialist.** Not that small samples are noisy. The specific points are that a planning value for the dyad-level reliability can be computed from the published tables and is low, that the published coefficients imply a specific pattern in the spread of outcomes that can be looked for, that a latent-moderator likelihood of this kind is unbounded without a constraint on the residual variance, has several modes, often has no proper solution when the moderator is this unreliable, and can draw evidence from outcome variance, and that re-pairing controls, common for mean synchrony, were not found applied to moderation.

## 7. Novelty

A targeted search found no prior work on items 1 to 4 of section 4 and no study relating RSA synchrony to child MRI [C-NEU-11]. This is a statement about what a few database queries returned on one day, screened by title and abstract. Dissertations, preprints, supplementary materials and conference abstracts were not searched systematically. The calibrated two-stage estimator used here has clear prior art [C-MEA-02], and no novelty is claimed for it.

## 8. Neuroimaging

The evidence does not support a confirmatory imaging hypothesis, so none is proposed.

- No study was found linking RSA synchrony to infant or child MRI, or testing synchrony as a moderator of a depression-to-brain association [C-NEU-11].
- In one developmental study, preschool resting RSA had no significant association with neonatal amygdala volume [C-NEU-08], and physiological and neural synchrony dissociate in the same dyads [C-NEU-09].
- The most relevant cohort reported no association between maternal distress and network connectivity at 2 years [C-NEU-04].
- Postnatal depression has been linked to cortical thickness and white matter [C-NEU-01] and to frontoamygdala connectivity [C-NEU-05], and prenatal depression to amygdala-frontal structure [C-NEU-02]. The directions and exposure windows differ across studies.
- By the planning arithmetic used here, a moderator with reliability near 0.1 predicting a connectivity edge with within-session reliability near 0.15 [C-NEU-06] would need samples far beyond any infant imaging cohort this project found. That is this project's inference, not a result from an imaging study.

What imaging could do later is listed as an exploratory aim in `docs/preregistration_plan.md`, conditional on the behavioural result surviving its falsification tests first.
