"""How often does a wider search beat the latent model's multi-start search?

The model is fitted under a lower bound on the outcome's residual variance
(`estimators.RESIDUAL_FLOOR`), because its likelihood is unbounded without one.
For each synthetic cohort the package's search is compared with a wider one: 32
full joint optimizations. Eighteen start from a grid of coefficients and slope
SDs, two on the bound with latent synchrony standing in for the residual, and
twelve on the bound with the coefficient of latent synchrony zero at one of the
three largest or three smallest exposures (`_Joint.root_start`). No finite search
certifies a global maximum. This one measures how often the package's search is
beaten by the widest search tried. The single start the package used before an
independent review is reported for contrast, because a program run once from
default starting values behaves like it. Each solution is classified as improper
or not (`estimators._Joint.improper`).

A second pass refits the first world's cohorts with the bound at 0.001, 0.01 and
0.05 of the outcome's variance, to show what the choice of bound changes.
Writes results/optimizer_check.json. SYNTHETIC data only.

    uv run python tools/check_optimizer.py [--cohorts 120] [--workers 10] [--seed 8000]
"""
from __future__ import annotations

import argparse
import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from syncstress import estimators as est
from syncstress.dgp import generate
from syncstress.scenarios import PUBLISHED

ROOT = Path(__file__).resolve().parents[1]
WORLDS = {
    "synchrony inert": {},
    "hidden moderator -0.30": dict(effect_hidden_moderator_interaction=-0.30),
    "true interaction -0.15": dict(effect_interaction=-0.15),
}
GRID = [
    (c0, c1, sd, None)
    for sd in (None, 0.05, 0.12)
    for c0, c1 in ((0, 0.25), (0, -0.25), (0, 0.6), (0, -0.6), (0.3, 0.3), (-0.3, -0.3))
] + [(0.95, 0.0, None, 0.001), (-0.95, 0.0, None, 0.001)]
TOLERANCE = 0.05  # log-likelihood units
ROOTS_EACH_SIDE = 3
FLOOR = est.RESIDUAL_FLOOR
FLOORS = (0.001, 0.01, 0.05)


def _summary(e: est.Estimate) -> dict:
    return dict(
        nll=e.extra.get("nll"), ok=bool(e.ok), improper=bool(e.extra.get("improper", False)),
        zero_slope_variance=bool(e.extra.get("boundary", False)), c1=float(e.interaction) if e.ok else None,
        significant=bool(e.significant), converged=bool(e.extra.get("converged", True)),
    )


def one(task):
    changes, seed = task
    est.RESIDUAL_FLOOR = FLOOR  # worker processes are reused by the floor profile
    data = generate(PUBLISHED.with_(**changes), np.random.default_rng(seed))
    fit = est.fit_level1(est.level1_stats(data.mother_rsa, data.infant_rsa))
    joint = est._joint_setup(data, "y_mother", "dep", (), (), False, False, fit)
    starts = []
    for c0, c1, sd, resid in GRID:
        x = joint.start.copy()
        x[joint.i_c0], x[joint.i_c1] = c0, c1
        if sd:
            x[3] = np.log(sd)
        if resid:
            x[joint.i_c1 + 1] = np.log(resid)
        starts.append(("grid", x))
    starts += [("root", joint.root_start(i, sign)) for i in joint.extreme_dyads(ROOTS_EACH_SIDE) for sign in (1.0, -1.0)]
    found = []
    for kind, x in starts:
        b, ok_b, _, _ = est._minimize(joint.nll, x, fixed=joint.fixed)
        if ok_b:
            found.append((float(joint.nll(b)), kind, b))
    value, kind, best = min(found, key=lambda t: t[0])
    return dict(
        search=_summary(est.latent_joint(data, fit=fit)),
        single=_summary(est.latent_joint(data, fit=fit, thorough=False)),
        brute=dict(nll=value, improper=joint.improper(best)[0], c1=float(best[joint.i_c1]), from_root_start=kind == "root"),
    )


HETERO_SEED_OFFSET = 1000
HETERO_GRID = [(c0, lin, quad) for c0 in (None, 0.7, -0.7) for lin in (-1.0, 0.0, 1.0) for quad in (-1.5, -0.5, 0.5)]


def one_hetero(seed):
    """The exposure-dependent variance model: the package's search against 27 full optimizations."""
    est.RESIDUAL_FLOOR = FLOOR
    data = generate(PUBLISHED, np.random.default_rng(seed))
    fit = est.fit_level1(est.level1_stats(data.mother_rsa, data.infant_rsa))
    joint = est._joint_setup(data, "y_mother", "dep", (), (), True, False, fit)
    found = []
    for c0, lin, quad in HETERO_GRID:
        x = joint.start.copy()
        if c0 is not None:
            x[joint.i_c0], x[joint.i_c1] = c0, 0.0
        x[joint.i_c1 + 1 : joint.i_c1 + 4] = (0.0, lin, quad)
        b, ok_b, _, _ = est._minimize(joint.nll, x, fixed=joint.fixed)
        if ok_b:
            found.append((float(joint.nll(b)), b))
    value, best = min(found, key=lambda t: t[0])
    return dict(
        search=_summary(est.latent_joint(data, fit=fit, hetero=True, lrt=False)),
        brute=dict(nll=value, improper=joint.improper(best)[0]),
    )


def one_floor(task):
    floor, seed = task
    est.RESIDUAL_FLOOR = floor
    data = generate(PUBLISHED, np.random.default_rng(seed))
    out = _summary(est.latent_joint(data))
    est.RESIDUAL_FLOOR = FLOOR
    return out


def summarize(rows: list[dict]) -> dict:
    gap = lambda r, k: r[k]["nll"] - r["brute"]["nll"]  # noqa: E731
    short = [r for r in rows if gap(r, "search") > TOLERANCE]
    both = [r for r in rows if r["search"]["ok"] and r["single"]["ok"]]
    return {
        "cohorts": len(rows),
        "search_short_of_wider_search": len(short),
        "search_better_than_wider_search": sum(-gap(r, "search") > TOLERANCE for r in rows),
        "largest_shortfall": max([gap(r, "search") for r in rows] + [0.0]),
        "single_start_short_of_wider_search": sum(gap(r, "single") > TOLERANCE for r in rows),
        "wider_search_best_is_improper": sum(r["brute"]["improper"] for r in rows),
        "wider_search_best_came_from_a_root_start": sum(r["brute"]["from_root_start"] for r in rows),
        "search_reports_improper": sum(r["search"]["improper"] for r in rows),
        "search_and_wider_search_disagree_on_improper": sum(r["search"]["improper"] != r["brute"]["improper"] for r in rows),
        "root_start_best_called_improper_by_both": sum(
            r["brute"]["from_root_start"] and r["brute"]["improper"] and r["search"]["improper"] for r in rows
        ),
        "single_start_reports_improper": sum(r["single"]["improper"] for r in rows),
        "search_gives_an_estimate": sum(r["search"]["ok"] for r in rows),
        "single_start_gives_an_estimate": sum(r["single"]["ok"] for r in rows),
        "both_give_an_estimate": len(both),
        "both_give_an_estimate_with_opposite_signs": sum(np.sign(r["search"]["c1"]) != np.sign(r["single"]["c1"]) for r in both),
        "search_significant": sum(r["search"]["significant"] for r in rows),
        "single_start_significant": sum(r["single"]["significant"] for r in rows),
        "significant_in_one_but_not_the_other": sum(r["search"]["significant"] != r["single"]["significant"] for r in rows),
        "significant_in_one_only_where_both_estimate": sum(r["search"]["significant"] != r["single"]["significant"] for r in both),
        "search_not_converged": sum(not r["search"]["converged"] for r in rows),
        "search_no_estimate_for_another_reason": sum(
            not r["search"]["ok"] and not r["search"]["improper"] and not r["search"]["zero_slope_variance"] for r in rows
        ),
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cohorts", type=int, default=120)
    ap.add_argument("--workers", type=int, default=10)
    ap.add_argument("--seed", type=int, default=8000)
    ap.add_argument("--out", default=str(ROOT / "results" / "optimizer_check.json"))
    args = ap.parse_args()
    out = {
        "synthetic": True, "tolerance_loglik": TOLERANCE, "wider_search_starts": len(GRID) + 4 * ROOTS_EACH_SIDE,
        "seed": args.seed, "residual_variance_floor": FLOOR, "worlds": {},
    }
    for label, changes in WORLDS.items():
        with ProcessPoolExecutor(args.workers) as pool:
            rows = list(pool.map(one, [(changes, s) for s in range(args.seed, args.seed + args.cohorts)]))
        out["worlds"][label] = {k: (float(v) if isinstance(v, float) else int(v)) for k, v in summarize(rows).items()}
        print(label, out["worlds"][label], flush=True)
    keys = [k for k in next(iter(out["worlds"].values())) if k != "largest_shortfall"]
    out["total"] = {k: sum(w[k] for w in out["worlds"].values()) for k in keys}
    out["total"]["largest_shortfall"] = max(w["largest_shortfall"] for w in out["worlds"].values())
    seeds = range(args.seed, args.seed + args.cohorts)
    profile = {}
    for floor in FLOORS:
        with ProcessPoolExecutor(args.workers) as pool:
            profile[floor] = list(pool.map(one_floor, [(floor, s) for s in seeds]))
    middle = profile[FLOOR]
    out["floor_profile"] = {
        "world": "synchrony inert", "cohorts": args.cohorts,
        "floors": {
            str(floor): {
                "estimate": sum(r["ok"] for r in rows), "improper": sum(r["improper"] for r in rows),
                "significant": sum(r["significant"] for r in rows),
                "estimate_status_differs_from_floor_0.01": sum(a["ok"] != b["ok"] for a, b in zip(rows, middle)),
                "significance_differs_from_floor_0.01": sum(a["significant"] != b["significant"] for a, b in zip(rows, middle)),
                "largest_change_in_estimate_where_both_estimate": max(
                    [abs(a["c1"] - b["c1"]) for a, b in zip(rows, middle) if a["ok"] and b["ok"]] + [0.0]
                ),
            }
            for floor, rows in profile.items()
        },
    }
    print("floor profile", out["floor_profile"]["floors"], flush=True)
    # Fresh cohorts: the package's variance-function starts were chosen after looking at cohorts 8000 to 8119.
    hetero_seeds = range(args.seed + HETERO_SEED_OFFSET, args.seed + HETERO_SEED_OFFSET + args.cohorts)
    with ProcessPoolExecutor(args.workers) as pool:
        rows = list(pool.map(one_hetero, hetero_seeds))
    out["hetero"] = {
        "world": "synchrony inert", "cohorts": args.cohorts, "first_seed": hetero_seeds[0], "wider_search_starts": len(HETERO_GRID),
        "slope_limit": est.HETERO_SLOPE_LIMIT,
        "search_short_of_wider_search": sum(r["search"]["nll"] - r["brute"]["nll"] > TOLERANCE for r in rows),
        "largest_shortfall": max([r["search"]["nll"] - r["brute"]["nll"] for r in rows] + [0.0]),
        "wider_search_best_is_improper": sum(r["brute"]["improper"] for r in rows),
        "search_reports_improper": sum(r["search"]["improper"] for r in rows),
        "search_and_wider_search_disagree_on_improper": sum(r["search"]["improper"] != r["brute"]["improper"] for r in rows),
        "search_gives_an_estimate": sum(r["search"]["ok"] for r in rows),
    }
    print("hetero", out["hetero"], flush=True)
    Path(args.out).write_text(json.dumps(out, indent=1) + "\n")
    print("total", out["total"])
    print(f"wrote {args.out}")


if __name__ == "__main__":
    main()
