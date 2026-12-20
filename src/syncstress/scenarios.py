"""Named synthetic scenarios. Each is a claim about the world the analysis might be facing."""
from __future__ import annotations

from dataclasses import dataclass

from .dgp import Params

# An idealized version of the published design: 166 dyads, twelve 15-s epochs, 31% outcome
# attrition, and no missing exposure or epochs (the paper has both). See dgp.py.
PUBLISHED = Params(n_dyads=166, n_epochs=12, attrition_rate=0.31, effect_dep=0.20)
# A design this project proposes: ten times the within-dyad information, and enough dyads
# that about 600 keep the outcome after 25% loss, which the planning formula puts at 80%
# power for a standardized interaction of -0.15.
PROPOSED = PUBLISHED.with_(n_dyads=800, n_epochs=120, attrition_rate=0.25)
# The smallest effect of interest, -0.15, is defined on the scale of the primary outcome as observed
# (an independent informant's score). With that score's reliability at its default of 0.70, the
# structural coefficient on the latent child scale that produces it is -0.15 / sqrt(0.70).
SMALLEST_EFFECT = -0.15
PRIMARY_STRUCTURAL = SMALLEST_EFFECT / Params().observer_reliability ** 0.5

MESSY = dict(
    dep_reliability=0.76,
    negaff_reliability=0.5,
    epoch_loss_rate=0.08,
    epoch_loss_negaff_logodds=0.5,
    ar1=0.3,
    shared_task_sd=0.2,
    mother_var_dep_slope=-0.10,
    attrition_dep_logodds=0.4,
    attrition_child_logodds=0.4,
    outcome_scale="count",
)

CONFOUNDED = dict(
    effect_dep=0.0,
    genetic_to_dep=0.45,
    genetic_to_child=0.25,
    adversity_to_dep=0.40,
    adversity_to_child=0.20,
    informant_bias=0.15,
    dep_reliability=0.76,
    outcome_scale="count",
    attrition_dep_logodds=0.4,
)


@dataclass(frozen=True)
class Scenario:
    key: str
    title: str
    question: str
    params: Params
    reps: int
    battery: str = "full"
    permutation_reps: int = 0  # cohorts on which the shuffled-family permutation test is also run


SCENARIOS = (
    Scenario(
        "validation_large",
        "Estimator validation in a large, clean sample",
        "Do the estimators recover a known interaction when the design is generous?",
        Params(n_dyads=1000, n_epochs=60, effect_dep=0.20, effect_interaction=-0.20),
        300,
        "light",
    ),
    Scenario(
        "published_null",
        "Published design, synchrony inert",
        "How often does each analysis report moderation when there is none?",
        PUBLISHED,
        1000,
        permutation_reps=200,
    ),
    Scenario(
        "published_related_null",
        "Published design, synchrony related to symptoms and outcome but not a moderator",
        "Synchrony is lower when maternal symptoms are higher (r = -0.30) and predicts internalizing directly "
        "(-0.20), with no interaction. Which tests keep their false-positive rate when the families are not "
        "exchangeable?",
        PUBLISHED.with_(dep_to_sync=-0.30, effect_sync=-0.20),
        600,
        permutation_reps=200,
    ),
    Scenario(
        "published_signal",
        "Published design, modest true buffering",
        "If synchrony truly buffers (standardized interaction -0.15), what does the published design return?",
        PUBLISHED.with_(effect_interaction=-0.15),
        1000,
        permutation_reps=200,
    ),
    Scenario(
        "published_as_reported",
        "Published design, effect as large as reported",
        "If the true interaction equalled the published point estimate (-0.50), what would be seen?",
        PUBLISHED.with_(effect_interaction=-0.50),
        600,
        permutation_reps=200,
    ),
    Scenario(
        "published_hidden_moderator",
        "Published design, a hidden moderator that is not synchrony",
        "Something unmeasured and unrelated to physiology moderates the association (standardized -0.30), "
        "so the spread of child outcomes widens with maternal symptoms. Synchrony is inert. "
        "Does the analysis credit synchrony?",
        PUBLISHED.with_(effect_hidden_moderator_interaction=-0.30),
        1000,
        permutation_reps=200,
    ),
    Scenario(
        "published_hidden_moderator_small",
        "Published design, a weaker hidden moderator",
        "The same hidden moderator at half the strength (standardized -0.15). Synchrony is inert.",
        PUBLISHED.with_(effect_hidden_moderator_interaction=-0.15),
        600,
    ),
    Scenario(
        "published_hidden_moderator_large",
        "Published design, a stronger hidden moderator",
        "The same hidden moderator at standardized -0.50, the size of the published interaction. Synchrony is inert.",
        PUBLISHED.with_(effect_hidden_moderator_interaction=-0.50),
        600,
    ),
    Scenario(
        "confounded_null",
        "Confounded null",
        "No causal effect of maternal symptoms and no moderation. Shared liability, family adversity "
        "and informant bias create the association. What does each analysis conclude?",
        PUBLISHED.with_(**CONFOUNDED),
        1000,
    ),
    Scenario(
        "competing_moderator",
        "Competing moderator: the infant's own RSA level",
        "The infant's mean RSA moderates the association (-0.25) and correlates 0.4 with synchrony. Synchrony has "
        "no structural role, but an analysis that omits RSA level is estimating a real synchrony-by-symptoms "
        "pattern of about -0.10 that belongs to the other moderator. Is it credited to synchrony?",
        PROPOSED.with_(effect_rsa_level_interaction=-0.25, rsa_level_to_sync=0.4),
        250,
        "full+corr",
    ),
    Scenario(
        "pseudo_synchrony",
        "Pseudo-synchrony from a shared task time course",
        "Every dyad's RSA follows the same task time course, and infants differ in how strongly. That "
        "reactivity moderates the association. True dyadic coupling is inert. Do the analyses credit synchrony, "
        "and does a surrogate-partner control expose it?",
        PROPOSED.with_(shared_task_sd=0.35, task_reactivity_sd=0.4, effect_task_reactivity_interaction=-0.25),
        250,
    ),
    Scenario(
        "published_messy_signal",
        "Published design, true buffering, realistic measurement problems",
        "Modest true buffering with unreliable symptom scores, lost epochs tied to infant affect, "
        "autocorrelated RSA, a shared task time course, outcome-dependent attrition and a skewed outcome.",
        PUBLISHED.with_(effect_interaction=-0.15, **MESSY),
        1000,
    ),
    Scenario(
        "proposed_null",
        "Proposed design, synchrony inert",
        "Does the proposed design keep its false-positive rate, and how often does the preregistered decision "
        "rule declare H1 supported or refuted when there is nothing to find?",
        PROPOSED,
        250,
        "full+decision",
    ),
    Scenario(
        "proposed_primary_signal",
        "Proposed design, the smallest effect of interest on the primary outcome",
        "The interaction is -0.15 on the scale of the independent informant's score (reliability 0.70), which is "
        "-0.18 on the latent child scale. How often does the preregistered primary analysis detect it, and how "
        "often are all four conditions for supporting H1 met together?",
        PROPOSED.with_(effect_interaction=PRIMARY_STRUCTURAL),
        250,
        "full+decision",
    ),
    Scenario(
        "proposed_signal",
        "Proposed design, modest true buffering",
        "With 800 dyads and 30 minutes of epochs, is a -0.15 interaction on the latent child scale detectable "
        "and well estimated? On an independent informant's score the same effect is about -0.13.",
        PROPOSED.with_(effect_interaction=-0.15),
        250,
    ),
    Scenario(
        "proposed_messy_signal",
        "Proposed design, true buffering, realistic measurement problems",
        "Does the proposed design survive the same measurement problems?",
        PROPOSED.with_(effect_interaction=-0.15, **MESSY),
        250,
    ),
    Scenario(
        "proposed_hidden_moderator",
        "Proposed design, a hidden moderator that is not synchrony",
        "The same hidden moderator with a synchrony score of reliability near 0.6. Is the analysis still misled?",
        PROPOSED.with_(effect_hidden_moderator_interaction=-0.30),
        250,
    ),
    Scenario(
        "proposed_scale_artifact",
        "Proposed design, additive effects on a skewed outcome",
        "Synchrony lowers internalizing additively on the latent scale (-0.20) with no interaction. "
        "The sum score is skewed. Does a raw-score analysis report buffering?",
        PROPOSED.with_(effect_sync=-0.20, effect_dep=0.30, outcome_scale="count"),
        250,
    ),
)

BY_KEY = {s.key: s for s in SCENARIOS}

# Design grid: dyads by epochs, null and modest signal, light battery.
GRID_DYADS = (166, 400, 800)
GRID_EPOCHS = (12, 40, 120)
GRID_EFFECTS = (0.0, -0.15)
GRID_REPS = 200
