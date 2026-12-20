"""What does adding the first stage's sampling error do to the mean-structure estimate's test?

The mean-structure estimate regresses the outcome on a synchrony score that is
itself estimated. Its standard error adds the first stage's sampling error to the
HC3 error by a first-order expansion (`estimators._two_stage_se`). An independent
reviewer showed that the expansion is conservative where the between-dyad spread
of synchrony is weakly identified, as at the published design. This tool measures
that. For each synthetic world it fits fresh cohorts and reports, with each of
the two errors, how often the test rejects, the mean error against the spread of
the estimate, and coverage where the coefficient estimates the structural
interaction. It also counts the cohorts in which the first-stage term could not
be computed and the error is HC3 alone, which the simulation does not count.
Writes results/first_stage_error_check.json. SYNTHETIC data only.

    uv run python tools/check_first_stage_error.py [--cohorts 4000] [--workers 10] [--seed 9000]
"""
from __future__ import annotations

import argparse
import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from scipy import stats

from syncstress import estimators as est
from syncstress.dgp import generate
from syncstress.scenarios import BY_KEY
from syncstress.simulate import estimates_structural

ROOT = Path(__file__).resolve().parents[1]
WORLDS = (
    "published_null", "published_hidden_moderator", "published_signal", "published_as_reported",
    "proposed_null", "proposed_signal",
)
METHOD = "calibrated_two_stage"
SEED_STRIDE = 1_000_000


def one(task) -> dict | None:
    key, seed = task
    e = est.calibrated_two_stage(generate(BY_KEY[key].params, np.random.default_rng(seed)))
    if not e.ok:
        return None
    hc3 = e.extra.get("se_ignoring_first_stage")
    return {"interaction": e.interaction, "se": e.se, "hc3": hc3 if hc3 is not None else e.se, "df": e.extra["df"], "fell_back": hc3 is None}


def _with(error: np.ndarray, b: np.ndarray, df: np.ndarray, target: float, structural: bool) -> dict:
    critical = stats.t.ppf(0.975, df)
    rejects = float(np.mean(np.abs(b / error) > critical))
    out = {
        "rejects": rejects, "rejects_mc_se": float(np.sqrt(rejects * (1 - rejects) / b.size)),
        "mean_error": float(error.mean()), "largest_error": float(error.max()),
    }
    if structural:
        out["coverage"] = float(np.mean(np.abs(b - target) <= critical * error))
    return out


def world(key: str, rows: list[dict | None]) -> dict:
    params = BY_KEY[key].params
    fitted = [r for r in rows if r is not None]
    b, df = (np.array([r[k] for r in fitted]) for k in ("interaction", "df"))
    structural = estimates_structural(params, METHOD)
    return {
        "dyads": params.n_dyads, "epochs": params.n_epochs, "true_interaction": params.effect_interaction,
        "coefficient_estimates_the_true_interaction": structural,
        "cohorts": len(rows), "fitted": len(fitted), "error_is_hc3_alone": sum(r["fell_back"] for r in fitted),
        "sd_of_estimate": float(b.std(ddof=1)),
        "with_first_stage": _with(np.array([r["se"] for r in fitted]), b, df, params.effect_interaction, structural),
        "hc3_alone": _with(np.array([r["hc3"] for r in fitted]), b, df, params.effect_interaction, structural),
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cohorts", type=int, default=4000)
    ap.add_argument("--workers", type=int, default=10)
    ap.add_argument("--seed", type=int, default=9000)
    ap.add_argument("--out", default=str(ROOT / "results" / "first_stage_error_check.json"))
    args = ap.parse_args()
    out = {"synthetic": True, "method": METHOD, "outcome": "y_mother", "first_seed": args.seed, "seed_stride_between_worlds": SEED_STRIDE, "worlds": {}}
    with ProcessPoolExecutor(args.workers) as pool:
        for w, key in enumerate(WORLDS):
            # Each world gets its own cohorts, so that the worlds' rates are independent of each other.
            first = args.seed + SEED_STRIDE * w
            rows = list(pool.map(one, [(key, first + i) for i in range(args.cohorts)], chunksize=20))
            out["worlds"][key] = world(key, rows)
            print(key, out["worlds"][key], flush=True)
    Path(args.out).write_text(json.dumps(out, indent=1) + "\n")
    print(f"wrote {args.out}")


if __name__ == "__main__":
    main()
