"""Command line entry point: `uv run syncstress <command>`."""
from __future__ import annotations

import argparse
import json
import os
import time
from dataclasses import asdict
from pathlib import Path

os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("VECLIB_MAXIMUM_THREADS", "1")

ROOT = Path(__file__).resolve().parents[2]
RESULTS = ROOT / "results"


def _write(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=1, sort_keys=True, allow_nan=True) + "\n")


def cmd_run(args) -> None:
    from . import design
    from .scenarios import GRID_DYADS, GRID_EFFECTS, GRID_EPOCHS, GRID_REPS, PUBLISHED, SCENARIOS
    from .simulate import run_scenario, summarize, summarize_permutation

    scale = args.scale
    chosen = [s for s in SCENARIOS if not args.only or s.key in args.only]
    for sc in chosen:
        reps = max(20, int(sc.reps * scale))
        t0 = time.time()
        rows = run_scenario(sc.params, reps, seed=args.seed, workers=args.workers, battery=sc.battery)
        summary = summarize(rows, sc.params)
        summary.update(
            key=sc.key, title=sc.title, question=sc.question, params=asdict(sc.params),
            seed=args.seed, battery=sc.battery, seconds=round(time.time() - t0, 1), synthetic=True,
        )
        if sc.permutation_reps:
            perm_reps = max(20, int(sc.permutation_reps * scale))
            perm = run_scenario(sc.params, perm_reps, seed=args.seed + 2, workers=args.workers, battery="permutation")
            summary["permutation"] = summarize_permutation(perm)
            summary["seconds"] = round(time.time() - t0, 1)
        _write(RESULTS / "scenarios" / f"{sc.key}.json", summary)
        print(f"{sc.key}: {reps} replicates in {summary['seconds']} s", flush=True)
    if args.only and "grid" not in args.only:
        return
    cells = []
    for n in GRID_DYADS:
        for T in GRID_EPOCHS:
            for effect in GRID_EFFECTS:
                p = PUBLISHED.with_(n_dyads=n, n_epochs=T, effect_interaction=effect)
                reps = max(20, int(GRID_REPS * scale))
                t0 = time.time()
                s = summarize(run_scenario(p, reps, seed=args.seed + 1, workers=args.workers, battery="light"), p)
                rel = design.score_reliability(T, p.sync_sd, p.mother_within_sd, p.infant_resid_sd)
                n_out = n * (1 - p.attrition_rate)
                se = design.interaction_se(n_out, rel, other_r2=p.effect_dep**2)
                cells.append(
                    dict(
                        n_dyads=n, n_epochs=T, effect=effect, replicates=reps,
                        analytic_reliability=rel, analytic_se=se,
                        analytic_power=design.power(effect, se) if effect else 0.05,
                        simulated_reliability=s["reliability_hat"]["mean"],
                        methods={k: v for k, v in s["methods"].items()},
                        latent_tests=s.get("latent_joint_test_variants", {}),
                    )
                )
                print(f"grid n={n} T={T} effect={effect}: {round(time.time() - t0, 1)} s", flush=True)
    _write(RESULTS / "design_grid.json", {"synthetic": True, "seed": args.seed + 1, "cells": cells})


def cmd_audit(args) -> None:
    from .audit import audit_published

    report = audit_published()
    _write(RESULTS / "published_audit.json", report)
    for row in report["checks"]:
        print(f"[{row['status']}] {row['label']}: {row['value']}")


def cmd_provenance(args) -> None:
    from .provenance import check_offline, verify_online

    if args.online:
        if args.refetch:
            from .provenance import CACHE

            for path in CACHE.glob("*"):
                path.unlink()
        log = verify_online()
        bad = [r for r in log["records"] if r["status"] != "match"]
        print(f"{len(log['records']) - len(bad)} of {len(log['records'])} quotes matched their fetched record")
        for r in bad:
            print("NOT MATCHED:", r["claim"], r["status"])
        values = log["published_values"]
        good = [v for v in values if v["status"] == "match"]
        print(f"{len(good)} of {len(values)} published numbers re-read from the paper's tables and text")
    problems = check_offline()
    for p in problems:
        print("PROBLEM:", p)
    print(f"offline checks: {len(problems)} problems")
    raise SystemExit(1 if problems else 0)


def cmd_demo_data(args) -> None:
    from .analysis import synthetic_example

    epochs, dyads = synthetic_example(Path(args.out), seed=args.seed)
    print(f"wrote {epochs}\nwrote {dyads}\nBoth files are SYNTHETIC. No real dyad is in them.")


def cmd_analyze(args) -> None:
    from .analysis import analyze, read_dataset

    data = read_dataset(Path(args.epochs), Path(args.dyads), args.exposure, args.outcome)
    report = analyze(
        data, seed=args.seed, n_permutations=args.permutations,
        covariates=tuple(args.covariates or ()), interact=tuple(args.interact or ()),
    )
    if args.out:
        _write(Path(args.out), report)
        print(f"wrote {args.out}")
    for line in report["reading"]:
        print("-", line)


def cmd_report(args) -> None:
    from .report import write_reports

    for path in write_reports():
        print(f"wrote {path}")


def cmd_build(args) -> None:
    from .workbench import build

    out = build()
    print(f"wrote {out}")


def main() -> None:
    parser = argparse.ArgumentParser(prog="syncstress", description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    run = sub.add_parser("run", help="run the synthetic stress test and write results/")
    run.add_argument("--scale", type=float, default=1.0, help="multiply replicate counts, e.g. 0.1 for a quick look")
    run.add_argument("--seed", type=int, default=20261219)
    run.add_argument("--workers", type=int, default=None)
    run.add_argument("--only", nargs="*", help="scenario keys, and/or 'grid'")
    run.set_defaults(func=cmd_run)
    audit = sub.add_parser("audit", help="recompute quantities implied by the published summary statistics")
    audit.set_defaults(func=cmd_audit)
    prov = sub.add_parser("provenance", help="check the evidence base; --online matches quotes against source records, fetching any not in evidence/cache/")
    prov.add_argument("--online", action="store_true")
    prov.add_argument("--refetch", action="store_true", help="with --online, discard evidence/cache/ first so every record is fetched again")
    prov.set_defaults(func=cmd_provenance)
    demo = sub.add_parser("demo-data", help="write a SYNTHETIC example dataset in the input format of `analyze`")
    demo.add_argument("--out", default="examples")
    demo.add_argument("--seed", type=int, default=1)
    demo.set_defaults(func=cmd_demo_data)
    an = sub.add_parser("analyze", help="run the falsification battery on one dataset (two local CSV files)")
    an.add_argument("--epochs", required=True, help="CSV: dyad_id, epoch, mother_rsa, infant_rsa")
    an.add_argument("--dyads", required=True, help="CSV: dyad_id, exposure, outcome, optional covariates")
    an.add_argument("--exposure", default="maternal_symptoms")
    an.add_argument("--outcome", default="child_internalizing")
    an.add_argument("--covariates", nargs="*", help="dyad-level columns entered as main effects")
    an.add_argument("--interact", nargs="*", help="dyad-level columns also entered as products with the exposure in the adjusted analyses")
    an.add_argument("--permutations", type=int, default=199, help="shuffled-family permutations (default 199)")
    an.add_argument("--seed", type=int, default=0)
    an.add_argument("--out", help="write the full report as JSON")
    an.set_defaults(func=cmd_analyze)
    rep = sub.add_parser("report", help="regenerate docs/results.md and the headline blocks from results/")
    rep.set_defaults(func=cmd_report)
    build = sub.add_parser("build", help="assemble workbench/index.html from evidence/, docs/ and results/")
    build.set_defaults(func=cmd_build)
    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
