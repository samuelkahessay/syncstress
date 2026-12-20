"""Is the sign of the cross term in the mean-structure estimate's standard error right?

`estimators._two_stage_se` adds the first stage's sampling error to the HC3 error.
The two parts have a cross term that averages zero in a correctly specified world,
so the test suite cannot see its sign (an independent reviewer pointed this out).
This tool builds a cohort in which the cross term is large, by adding to the
outcome a multiple of each dyad's influence on the first stage's estimate of the
between-dyad synchrony SD. It then compares the reported error with a
delete-one-dyad jackknife that refits both stages for every dyad, and with the
error the code would report if the cross term had the other sign. One refit a
dyad, so minutes for 800 dyads. SYNTHETIC data only.

    uv run python tools/check_cross_term_sign.py DYADS SEED SCALE

Run on 20 December 2026 with 800 8 10 and with 800 9 3: reported 0.103 and 0.167,
jackknife 0.101 and 0.175, other sign 0.176 and 0.259.
"""
import sys, time
from dataclasses import replace
import numpy as np
from syncstress import estimators as est
from syncstress.dgp import Params, generate

n, seed, scale = int(sys.argv[1]), int(sys.argv[2]), float(sys.argv[3])
data = generate(Params(n_dyads=n, n_epochs=12, attrition_rate=0.0, effect_dep=0.2, effect_interaction=-0.3), np.random.default_rng(seed))
l1 = est.level1_stats(data.mother_rsa, data.infant_rsa)
fit = est.fit_level1(l1)
first = est.first_stage_influence(l1, fit)
col = list(first.free).index(3)
inf = np.zeros(n); inf[l1.usable] = first.influence[:, col]
d = data.dep - np.nanmean(data.dep)
m = np.zeros(n); m[l1.usable] = first.score_at(first.theta)
y = data.y_mother + scale * np.sign(d * m) * inf / inf.std()
data = replace(data, y_mother=y)
t = time.time()
rep = est.calibrated_two_stage(data, fit=fit, first=first)
hc3 = rep.extra["se_ignoring_first_stage"]
print("n_usable", int(l1.usable.sum()), "have_y", int(np.isfinite(y).sum()), "est", rep.interaction, "se", rep.se, "hc3", hc3, "one fit s", time.time() - t, flush=True)

def interaction_at(theta):
    mm = first.score_at(theta)
    yy = (data.y_mother - data.y_mother.mean()) / data.y_mother.std()
    dd = (data.dep - data.dep.mean()) / data.dep.std()
    return est.ols(np.column_stack([np.ones_like(dd), dd, mm, dd * mm]), yy, robust=True)[0][3]
slope = np.empty(first.free.size)
for j, i in enumerate(first.free):
    up, down = first.theta.copy(), first.theta.copy()
    up[i] += first.step[i]; down[i] -= first.step[i]
    slope[j] = (interaction_at(up) - interaction_at(down)) / (2 * first.step[i])
added = slope @ (first.influence.T @ first.influence) @ slope
print("se if the cross term had the other sign", np.sqrt(max(2 * (hc3**2 + added) - rep.se**2, 0)), "no cross term", np.sqrt(hc3**2 + added), flush=True)

ests = []
t = time.time()
for i in range(n):
    keep = np.arange(n) != i
    part = replace(data, **{f: getattr(data, f)[keep] for f in data.__dataclass_fields__ if isinstance(getattr(data, f), np.ndarray) and getattr(data, f).shape[:1] == (n,)})
    e = est.calibrated_two_stage(part)
    ests.append(e.interaction if e.ok else np.nan)
ests = np.array(ests)
ok = np.isfinite(ests)
jk = np.sqrt((ok.sum() - 1) / ok.sum() * ((ests[ok] - ests[ok].mean()) ** 2).sum())
print("jackknife se", jk, "refits ok", int(ok.sum()), "s", time.time() - t)
