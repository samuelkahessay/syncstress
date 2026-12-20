# Novelty search

Run on 2026-12-19 by research agents working for this project, using PubMed E-utilities, Europe PMC and web search. Text in code font is query syntax. Hit counts are as returned that day.

**Read this as provisional.** A handful of database queries screened by title and abstract can miss work. Dissertations, preprints, supplementary materials, conference abstracts and registered protocols were not searched systematically. "None found" means none found by these queries. The searches were not repeated by a second searcher.

## 1. Reliability of a dyad's RSA synchrony [C-NOV-01]

| Query | Hits | Relevant |
|---|---|---|
| `(synchrony OR concordance OR coregulation OR linkage) AND ("respiratory sinus arrhythmia" OR RSA OR "heart rate" OR "interbeat" OR cardiac) AND (parent* OR mother* OR dyad*) AND (reliability OR "test-retest" OR "split-half" OR "rank-order stability" OR "temporal stability")` | 27 | 0 |
| `("physiological synchrony" OR "physiological linkage" OR "physiological coregulation" OR "RSA synchrony") AND (reliability OR psychometric*)` | 14 | 0 |
| `("physiological synchrony" OR "RSA synchrony" OR "RSA concordance" OR "physiological linkage") AND (parent* OR mother*) AND (child* OR infant* OR adolescen*) AND ("individual differences" OR stable OR stability OR consistency OR "trait-like" OR "cross-context" OR "across contexts" OR "across tasks")` | 27 | 0 |
| `(synchrony OR concordance OR coregulation) AND ("respiratory sinus arrhythmia" OR RSA) AND (mother* OR parent*) AND (longitudinal OR "across time" OR "two time points" OR "stability") AND (infan* OR toddler*)` | 5 | 0 |

The closest hits use "reliability" to mean significance against shuffled data, not psychometric reliability. Several studies report mean differences in synchrony across tasks. None found reports the correlation of the same dyads' synchrony across tasks or visits.

**Nearest prior work.** General methods on the reliability of person-specific slopes [C-MEA-01] and on random slopes as predictors [C-MEA-02] [C-MEA-03]. Neither concerns physiological synchrony.

## 2. Simulation or power analysis for moderation by a synchrony slope [C-NOV-02]

| Query | Hits | Relevant |
|---|---|---|
| `(synchrony OR concordance OR coregulation OR linkage) AND (simulation OR "Monte Carlo" OR "power analysis" OR "statistical power" OR "sample size") AND (dyad* OR dyadic) AND (physiolog* OR RSA OR "heart rate")` | 29 | 0 |
| `("random slope" OR "random slopes") AND (moderat* OR "cross-level") AND (power OR simulation) AND (dyad* OR synchrony)` | 0 | 0 |

## 3. Surrogate dyads as a negative control for moderation [C-NOV-03]

| Query | Hits | Relevant |
|---|---|---|
| `(surrogate OR "pseudo-dyad*" OR "pseudo dyad*" OR "pseudo-pair*" OR "randomly paired" OR "random pairing" OR shuffl*) AND (synchrony OR coregulation OR concordance OR linkage) AND (mother* OR parent* OR infant* OR child*) AND (physiolog* OR RSA OR "heart rate" OR cardiac)` | 38 | 0 for moderation |
| `(surrogate OR pseudo OR shuffled OR "randomly paired") AND (synchrony OR concordance OR coregulation) AND (moderat*) AND (internaliz* OR depress* OR anxiety OR "behavior problems")` | 2 | 0 |

Surrogate pairings are established for showing that mean synchrony exceeds chance [C-MEA-04]. One recent infant study that reports a moderation by synchrony [C-SYN-05] is listed by this project's literature agent as using cross-dyad surrogates for mean synchrony only. That detail was read from the full text by the agent and is not one of the machine-checked quotes. The closest functional analogue is the no-interaction baseline in the replication sample, which moderated the same outcome with the opposite sign [C-SYN-17].

## 4. Low-stress and stress task in the same dyads [C-NOV-04]

| Query | Hits | Relevant |
|---|---|---|
| `(synchrony OR concordance OR coregulation) AND ("respiratory sinus arrhythmia" OR RSA) AND (mother* OR parent*) AND ("still-face" OR "still face" OR stressor OR "stress task") AND ("free play" OR play) AND (depress* OR risk OR internaliz*)` | 1 | 0 |

Several studies compare the level of synchrony across contexts. None found tests a risk-by-synchrony interaction on a child outcome in both. The replication contrasts play with rest, not with a stressor [C-SYN-02]. The anchor study's group has still-face recordings at the same age [C-SYN-13]. Whether the samples overlap is not stated.

## 5. RSA synchrony and child MRI [C-NEU-11]

| Source | Query | Hits | Relevant |
|---|---|---|---|
| PubMed | `(synchrony OR synchronization OR concordance OR coregulation OR co-regulation OR linkage OR covariation)[tiab] AND ("respiratory sinus arrhythmia" OR RSA OR "heart rate variability" OR cardiac OR "heart rate" OR physiological)[tiab] AND (mother* OR maternal OR parent* OR dyad*)[tiab] AND (infant* OR toddler* OR child*)[tiab] AND (MRI OR fMRI OR "magnetic resonance" OR "diffusion tensor" OR amygdala OR hippocamp* OR "white matter" OR "gray matter" OR "grey matter" OR "cortical thickness")[tiab]` | 8 | 0 |
| PubMed | `"physiological synchrony"[tiab] AND (brain OR neural OR MRI)[tiab] AND (infant* OR child*)[tiab]` | 6 | 0 with MRI |
| PubMed | `depress*[tiab] AND (synchrony OR coregulation OR "respiratory sinus arrhythmia")[tiab] AND moderat*[tiab] AND (amygdala OR MRI OR fMRI OR "brain structure" OR "functional connectivity")[tiab]` | 5 | 0 |
| Europe PMC | `("RSA synchrony" OR "physiological synchrony" OR "cardiac synchrony" OR "autonomic synchrony" OR "RSA concordance") AND (infant OR toddler) AND (MRI OR "magnetic resonance" OR "diffusion tensor" OR "resting-state fMRI")` | 38 | 0 in the first 15 |
| Europe PMC | `("mother-infant" OR "parent-infant" OR "mother-child") AND "respiratory sinus arrhythmia" AND (synchrony OR coregulation) AND (amygdala OR "white matter" OR "functional connectivity" OR "cortical thickness")` | 59 | 0 in the first 15 |
| Europe PMC | `TITLE_ABS:("synchrony") AND TITLE_ABS:("maternal depress*" OR "postpartum depress*" OR "postnatal depress*") AND TITLE_ABS:(MRI OR amygdala OR "brain structure" OR "functional connectivity")` | 0 | 0 |

Only the first 15 titles of each Europe PMC result were screened.

## 6. Citing papers

Papers citing the anchor study were listed with PubMed "cited in" (6 records) and OpenAlex (15 records). One tests the same moderation in infancy [C-SYN-01]. No direct replication with the same task, epoch length and model was found.

## What is and is not claimed

| Item | Claim |
|---|---|
| Reliability of dyad-level synchrony computed from published variances | Not found in print by these searches. The formula itself is textbook. |
| Simulation of the published design and model class | Not found in print by these searches. |
| Re-paired mothers as a negative control for moderation | Not found in print by these searches. Surrogates as a null for mean synchrony are established. |
| Shuffled-family permutation of the latent model's statistic | An ordinary permutation test applied to this model. Not searched for and not claimed as new. |
| The latent model drawing evidence from outcome variance | A derivation and a simulation with this project's implementation. Not searched for specifically. Likely known in some form to specialists in latent interaction models. Not claimed as new. |
| Several modes in the latent model's likelihood at this design [C-AUD-09] | A measurement on this project's implementation. Not searched for. Multiple solutions and improper solutions are familiar problems in latent variable models. Not claimed as new. |
| Calibrated two-stage estimator | Prior art exists [C-MEA-02]. Not claimed. |
