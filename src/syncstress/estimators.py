"""Estimators of the depression-by-synchrony interaction.

Three ways to estimate the same target, the change in the slope of child
internalizing on maternal depressive symptoms per SD of dyad-level synchrony:

naive_two_stage
    Per-dyad OLS synchrony slope, z-scored, entered as an observed moderator.
    The simple baseline. It ignores that each slope is mostly sampling noise.

latent_joint
    Gaussian maximum likelihood for the model class used by Lan et al. (2024):
    a multilevel model whose random synchrony slope is a latent predictor and
    moderator of a between-dyad outcome. Written from the published equations.
    It is not Mplus and has not been compared with Mplus output.

calibrated_two_stage
    Empirical-Bayes posterior mean of the latent synchrony (regression
    calibration), then OLS. Its standard errors are HC3 plus the sampling error
    of the first-stage synchrony model (see `_two_stage_se`). It uses only the
    mean structure: how the outcome covaries with measured synchrony.

Closed form used by the latent estimators. With X_j = [mother_centered, 1, time],
random effects b_j = gamma + L z_j, z_j ~ N(0, I), and M_j = I + L'X_j'X_j L / s2:

    z_j | rsa_j ~ N( M_j^-1 L'X_j'r_j / s2 , M_j^-1 ),   r_j = y_j - X_j gamma

The first element of z_j is the standardized latent synchrony S_j. Because the
outcome is linear in S_j given D_j, the outcome given the RSA series is normal:

    Y_j | rsa_j ~ N( W_j a + C_j m_j , C_j^2 v_j + s2e ),   C_j = C0 + C1 * D_j

with m_j, v_j the posterior mean and variance of S_j. The interaction C1 is
therefore informed by two things: the mean term C_j m_j and the variance term
C_j^2 v_j. When synchrony is measured unreliably, m_j is nearly constant and
v_j is nearly 1, so most of the information about |C1| comes from how the
outcome's variance changes with D.

That variance term depends on (C0 + C1 * D)^2, so the likelihood has more than
one mode: the mirror image (-C0, -C1) fits the variance equally well, and a
U-shaped and a monotone variance pattern can both be local optima. Every joint
fit therefore searches from several starting values (see `_fit_joint`). The
time variable is centred at the middle epoch, and the random intercept, slope
and time effects are uncorrelated unless `correlated=True`. The paper puts the
time origin at the first epoch, so the two covariance restrictions differ.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
from scipy import optimize, stats

from .dgp import DyadData

MIN_EPOCHS = 5
_TRIL = np.tril_indices(3)


@dataclass
class Estimate:
    method: str
    ok: bool
    interaction: float = np.nan  # SD of Y per SD of D per SD of the synchrony measure
    se: float = np.nan
    p: float = np.nan
    main_dep: float = np.nan
    main_dep_se: float = np.nan
    main_sync: float = np.nan
    sync_sd: float = np.nan  # estimated SD of true synchrony (latent methods)
    reliability: float = np.nan  # estimated reliability of the dyad-level synchrony score
    extra: dict = field(default_factory=dict)

    @property
    def significant(self) -> bool:
        return bool(self.ok and self.p < 0.05)


# ---------------------------------------------------------------- level-1 pieces


@dataclass
class Level1:
    xtx: np.ndarray  # (n, 3, 3)
    xty: np.ndarray  # (n, 3)
    yty: np.ndarray  # (n,)
    n_obs: np.ndarray  # (n,)
    usable: np.ndarray  # (n,) bool


def level1_stats(mother: np.ndarray, infant: np.ndarray) -> Level1:
    obs = ~np.isnan(mother) & ~np.isnan(infant)
    cnt = obs.sum(axis=1)
    safe = np.maximum(cnt, 1)
    mother0 = np.where(obs, mother, 0.0)
    centered = np.where(obs, mother0 - (mother0.sum(axis=1) / safe)[:, None], 0.0)
    T = mother.shape[1]
    time = np.arange(T) - (T - 1) / 2
    X = np.stack([centered, obs.astype(float), np.where(obs, time[None, :], 0.0)], axis=-1)
    y = np.where(obs, infant, 0.0)
    xtx = np.einsum("ntk,ntl->nkl", X, X)
    # A dyad is usable only if its own regression is identified: enough epochs, and a mother series that is
    # neither constant nor a straight line in time (either makes the design rank-deficient).
    scale = np.sqrt(np.einsum("nkk->nk", xtx))
    scale = np.where(scale > 0, scale, 1.0)
    smallest = np.linalg.eigvalsh(xtx / (scale[:, :, None] * scale[:, None, :]))[:, 0]
    return Level1(
        xtx=xtx,
        xty=np.einsum("ntk,nt->nk", X, y),
        yty=(y * y).sum(axis=1),
        n_obs=cnt,
        usable=(cnt >= MIN_EPOCHS) & (smallest > 1e-8),
    )


def per_dyad_slopes(l1: Level1) -> np.ndarray:
    """OLS synchrony slope for each dyad, nan where too few epochs."""
    out = np.full(l1.n_obs.shape, np.nan)
    ok = l1.usable
    coef = np.linalg.solve(l1.xtx[ok], l1.xty[ok][..., None])[..., 0]
    out[ok] = coef[:, 0]
    return out


def _unpack_level1(theta: np.ndarray):
    gamma = theta[:3]
    L = np.zeros((3, 3))
    L[_TRIL] = theta[3:9]
    L[np.diag_indices(3)] = np.exp(np.clip(np.diag(L), -9.0, 3.0))
    s2 = np.exp(np.clip(theta[9], -12.0, 6.0))
    return gamma, L, s2


def _level1_terms(theta: np.ndarray, l1: Level1):
    """Per-dyad RSA log-likelihood, and posterior mean and variance of standardized synchrony."""
    gamma, L, s2 = _unpack_level1(theta)
    xtr = l1.xty - l1.xtx @ gamma
    rtr = l1.yty - 2 * l1.xty @ gamma + np.einsum("k,nkl,l->n", gamma, l1.xtx, gamma)
    M = np.eye(3) + np.einsum("ka,nkl,lb->nab", L, l1.xtx, L) / s2
    Minv = np.linalg.inv(M)
    q = (xtr @ L) / s2
    zhat = np.einsum("nab,nb->na", Minv, q)
    quad = (rtr - s2 * np.einsum("na,na->n", q, zhat)) / s2
    logdet = l1.n_obs * np.log(s2) + np.linalg.slogdet(M)[1]
    ll = -0.5 * (l1.n_obs * np.log(2 * np.pi) + logdet + quad)
    return ll, zhat[:, 0], Minv[:, 0, 0]


def _level1_start(l1: Level1) -> np.ndarray:
    ok = l1.usable
    coef = np.linalg.solve(l1.xtx[ok], l1.xty[ok][..., None])[..., 0]
    resid = l1.yty[ok] - np.einsum("nk,nk->n", coef, l1.xty[ok])
    s2 = max(resid.sum() / max((l1.n_obs[ok] - 3).sum(), 1), 1e-4)
    gamma = np.median(coef, axis=0)
    sd = np.array([0.08, max(coef[:, 1].std(), 0.05), 0.03])
    theta = np.zeros(10)
    theta[:3] = gamma
    L = np.diag(np.log(sd))
    theta[3:9] = L[_TRIL]
    theta[9] = np.log(s2)
    return theta


OFF_DIAGONAL = (4, 6, 7)  # positions in theta of the random-effect Cholesky off-diagonals
BOUNDARY_SD = 0.005  # a synchrony-slope SD below this is treated as an estimate of zero


GRADIENT_TOLERANCE = 1e-2  # search heuristic: a run that stops with a larger gradient is restarted once
# The model is fitted under a constraint: the outcome's residual variance is at least this share of the
# outcome's variance, for every dyad. Without a lower bound the likelihood has no maximum (see _Joint).
RESIDUAL_FLOOR = 0.01
RESIDUAL_LOG_CEILING = 6.0  # numerical upper limit on a residual log-variance. A fit that reaches it is not an estimate
# The exposure-dependent variance model is log variance = a + b*D + c*D^2 with |b| and |c| at most this, D in SD
# units. A slope of 2 changes the variance about sevenfold per SD. Without a limit the clipped quadratic can put
# almost every dyad on the lower bound and keep variance in a narrow band of the exposure.
HETERO_SLOPE_LIMIT = 2.0
PROPER_MARGIN = 0.05  # a residual log-variance within this of the bound counts as on the bound
RIDGE_TOLERANCE = 0.01  # log-likelihood units within which a solution on the bound counts as fitting equally well
CONVERGENCE_DECREMENT = 1e-3  # largest Newton decrement, in log-likelihood units, accepted for inference


def _gradient_limit(value: float) -> float:
    """A search heuristic, not a convergence test: when to restart a BFGS run. See latent_joint for the test."""
    return GRADIENT_TOLERANCE * max(1.0, abs(value) / 2000.0)


def _minimize(fun, x0, fixed=()):
    """BFGS over the parameters not listed in `fixed`.

    Returns the full vector, whether the objective is finite, the free indices
    and the largest absolute gradient at the solution. BFGS often stops on a
    precision warning with a good solution, so its own success flag is not used.
    A run that ends with a large gradient is restarted once from where it stopped.
    """
    free = np.array([i for i in range(x0.size) if i not in set(fixed)])
    full = x0.copy()

    def wrapped(v):
        full[free] = v
        val = fun(full)
        return val if np.isfinite(val) else 1e12

    res = optimize.minimize(wrapped, x0[free], method="BFGS", options={"gtol": 1e-4, "maxiter": 400})
    if np.isfinite(res.fun) and np.max(np.abs(res.jac)) > _gradient_limit(res.fun):
        again = optimize.minimize(wrapped, res.x, method="BFGS", options={"gtol": 1e-4, "maxiter": 400})
        if again.fun <= res.fun:
            res = again
    full[free] = res.x
    return full.copy(), bool(np.isfinite(res.fun) and res.fun < 1e11), free, float(np.max(np.abs(res.jac)))


@dataclass
class Level1Fit:
    theta: np.ndarray
    sync_mean: float
    sync_sd: float
    resid_sd: float
    s_mean: np.ndarray  # posterior mean of standardized synchrony, per dyad
    s_var: np.ndarray  # posterior variance of standardized synchrony, per dyad
    reliability: float
    ok: bool
    correlated: bool = False


def fit_level1(l1: Level1, correlated: bool = False) -> Level1Fit:
    """ML fit of the multilevel synchrony model on usable dyads.

    correlated=False fixes the covariances among the random intercept, synchrony
    slope and time slope at zero. correlated=True estimates them.
    """
    keep = l1.usable
    sub = Level1(l1.xtx[keep], l1.xty[keep], l1.yty[keep], l1.n_obs[keep], l1.usable[keep])
    nll = lambda th: -_level1_terms(th, sub)[0].sum()  # noqa: E731
    fixed = () if correlated else OFF_DIAGONAL
    theta, ok, _, _ = _minimize(nll, _level1_start(sub), fixed=fixed)
    if theta[3] < np.log(BOUNDARY_SD):
        # A slope variance at zero can be the ML estimate or a flat region the search fell into.
        for sd in (0.03, 0.15):
            start = theta.copy()
            start[3] = np.log(sd)
            other, other_ok, _, _ = _minimize(nll, start, fixed=fixed)
            if other_ok and nll(other) < nll(theta) - 1e-6:
                theta, ok = other, other_ok
    _, m, v = _level1_terms(theta, sub)
    s_mean = np.full(l1.n_obs.shape, np.nan)
    s_var = np.full(l1.n_obs.shape, np.nan)
    s_mean[keep], s_var[keep] = m, v
    gamma, L, s2 = _unpack_level1(theta)
    return Level1Fit(
        theta=theta,
        sync_mean=float(gamma[0]),
        sync_sd=float(L[0, 0]),
        resid_sd=float(np.sqrt(s2)),
        s_mean=s_mean,
        s_var=s_var,
        reliability=float(np.mean(1 - v)),
        # When every dyad has the same observed slope (infant series that never move, for one) there is no
        # synchrony to model, and the optimizer still returns numbers.
        ok=bool(ok and np.isfinite(theta).all() and np.nanstd(per_dyad_slopes(sub)) > 1e-10),
        correlated=correlated,
    )


# ---------------------------------------------------------------- level-2 pieces


def _z(x: np.ndarray, mask: np.ndarray | None = None) -> np.ndarray:
    ref = x if mask is None else x[mask]
    return (x - np.nanmean(ref)) / np.nanstd(ref)


def column(data: DyadData, name: str) -> np.ndarray:
    """A dyad-level variable by name, including ones derived from the RSA series."""
    if name == "infant_mean_rsa":
        return np.nanmean(data.infant_rsa, axis=1)
    if name == "mother_mean_rsa":
        return np.nanmean(data.mother_rsa, axis=1)
    return getattr(data, name)


class RankDeficient(np.linalg.LinAlgError):
    """The design matrix does not identify every coefficient, so there is nothing to report."""


RANK_TOLERANCE = 1e-8  # smallest over largest singular value of the design with unit-length columns


def ols(X: np.ndarray, y: np.ndarray, robust: bool):
    """Coefficients and standard errors. robust=True gives HC3.

    Raises RankDeficient when a column is zero, when columns are linearly dependent
    (a binary exposure and its square, a covariate that repeats another term), when
    there are no residual degrees of freedom, or when an observation has leverage
    one. Inverting such a design returns numbers, and they can be significant.
    """
    n, k = X.shape
    length = np.sqrt((X**2).sum(axis=0))
    if n <= k or not (length > 0).all() or not np.isfinite(X).all():
        raise RankDeficient("no residual degrees of freedom, or an empty column")
    singular = np.linalg.svd(X / length, compute_uv=False)
    if singular[-1] < RANK_TOLERANCE * singular[0]:
        raise RankDeficient("linearly dependent columns")
    XtX_inv = np.linalg.inv(X.T @ X)
    beta = XtX_inv @ X.T @ y
    resid = y - X @ beta
    if robust:
        h = np.einsum("ij,jk,ik->i", X, XtX_inv, X)
        if h.max() > 1 - RANK_TOLERANCE:
            raise RankDeficient("an observation with leverage one")
        w = (resid / (1 - h)) ** 2
        cov = XtX_inv @ (X.T * w) @ X @ XtX_inv
    else:
        cov = XtX_inv * (resid @ resid) / (n - k)
    return beta, np.sqrt(np.diag(cov)), n - k


def _controls(data: DyadData, dep_z: np.ndarray, covariates, moderator_controls) -> list[np.ndarray]:
    """Covariate columns. Each moderator control enters as a main effect and times the exposure."""
    cols = [_z(column(data, c)) for c in covariates]
    for name in moderator_controls:
        c = _z(column(data, name))
        cols += [c, c * dep_z]
    return cols


@dataclass
class FirstStage:
    """How the first-stage estimate, and with it every dyad's synchrony score, varies from sample to sample."""

    theta: np.ndarray
    free: np.ndarray  # positions in theta that the first stage estimated away from a boundary
    step: np.ndarray  # finite-difference step for each position in theta
    influence: np.ndarray  # (dyads, free): inverse information times each dyad's score, zero for unused dyads
    score_at: object  # theta -> posterior mean of standardized synchrony for every dyad


FIRST_STAGE_CONDITION = 1e-10  # smallest over largest eigenvalue of the first-stage information below which it is not inverted


def first_stage_influence(l1: Level1, fit: Level1Fit) -> FirstStage | None:
    """Each dyad's contribution to the sampling error of the first-stage estimate.

    The synchrony score is a function of the first-stage parameters, and those are
    estimated from the same dyads at the same rate as the second-stage coefficients,
    so their error does not fade as dyads are added. A variance component estimated
    at zero is held fixed. Returns None when the information matrix is not positive
    definite, in which case there is no correction to apply.
    """
    if fit.theta[3] < np.log(BOUNDARY_SD):
        return None  # no synchrony variance: there is no score whose error could be propagated
    keep = l1.usable
    sub = Level1(l1.xtx[keep], l1.xty[keep], l1.yty[keep], l1.n_obs[keep], l1.usable[keep])
    fixed = set(() if fit.correlated else OFF_DIAGONAL) | {i for i in (5, 8) if fit.theta[i] < np.log(BOUNDARY_SD)}
    free = np.array([i for i in range(fit.theta.size) if i not in fixed])
    step = 1e-4 * np.maximum(1.0, np.abs(fit.theta))

    def loglik(theta):
        return _level1_terms(theta, sub)[0]

    def moved(i, sign):
        out = fit.theta.copy()
        out[i] += sign * step[i]
        return out

    scores = np.column_stack([(loglik(moved(i, 1)) - loglik(moved(i, -1))) / (2 * step[i]) for i in free])
    information = _numerical_hessian(lambda theta: -loglik(theta).sum(), fit.theta, step, free)
    information = (information + information.T) / 2
    if not (np.isfinite(information).all() and np.isfinite(scores).all()):
        return None
    influence = np.zeros((keep.size, free.size))
    try:
        eigenvalues = np.linalg.eigvalsh(information)
        if eigenvalues[0] <= FIRST_STAGE_CONDITION * eigenvalues[-1]:
            return None  # flat in some direction: a variance at zero, or too little data to locate a parameter
        influence[keep] = np.linalg.solve(information, scores.T).T
    except np.linalg.LinAlgError:
        return None

    def score_at(theta):
        out = np.full(keep.size, np.nan)
        out[keep] = _level1_terms(theta, sub)[1]
        return out

    return FirstStage(fit.theta, free, step, influence, score_at)


def _two_stage_se(design, yz: np.ndarray, beta: np.ndarray, mask: np.ndarray, first: FirstStage) -> np.ndarray:
    """Standard errors of a regression on an estimated score, with the first stage's error included.

    The stacked estimating equations of both stages give each dyad the influence
    x_i e_i + A H^-1 s_i, where s_i is its first-stage score, H the first-stage
    information and A the derivative of the summed second-stage equations with
    respect to the first-stage parameters (Murphy and Topel 1985; Newey and
    McFadden 1994, section 6). The second-stage part keeps the HC3 scaling, so the
    result is the HC3 error whenever A is zero, as it is for the interaction when
    there is no interaction.
    """
    X = design(first.score_at(first.theta))
    XtX_inv = np.linalg.inv(X.T @ X)
    resid = yz - X @ beta
    leverage = np.einsum("ij,jk,ik->i", X, XtX_inv, X)
    G = np.zeros((mask.size, X.shape[1]))
    G[mask] = X * (resid / (1 - leverage))[:, None]
    A = np.empty((X.shape[1], first.free.size))
    for j, i in enumerate(first.free):
        sums = []
        for sign in (1, -1):
            theta = first.theta.copy()
            theta[i] += sign * first.step[i]
            Xs = design(first.score_at(theta))
            sums.append(Xs.T @ (yz - Xs @ beta))
        A[:, j] = (sums[0] - sums[1]) / (2 * first.step[i])
    G += first.influence @ A.T
    return np.sqrt(np.diag(XtX_inv @ (G.T @ G) @ XtX_inv))


def _moderated_ols(method, data, outcome, exposure, mod, covariates, moderator_controls, robust, first=None, **meta):
    """first: the FirstStage behind an estimated moderator. Its error is then added to the robust standard errors."""
    y = column(data, outcome)
    dz = _z(column(data, exposure))
    extra = _controls(data, dz, covariates, moderator_controls)
    mask = ~np.isnan(y) & ~np.isnan(mod) & ~np.isnan(dz)
    for c in extra:
        mask &= ~np.isnan(c)
    if mask.sum() < 20 or min(np.std(mod[mask]), np.std(y[mask]), np.std(dz[mask])) < 1e-10:
        return Estimate(method, ok=False, **meta)

    def design(m):
        return np.column_stack([np.ones_like(dz), dz, m, dz * m] + extra)[mask]

    yz = _z(y, mask)[mask]
    try:
        beta, se, df = ols(design(mod), yz, robust)
    except RankDeficient:
        return Estimate(method, ok=False, extra={"rank_deficient": True}, **meta)
    if not (np.isfinite(beta).all() and np.isfinite(se[3]) and se[3] > 0):
        return Estimate(method, ok=False, extra={"rank_deficient": True}, **meta)
    extra_out = {"df": int(df)}
    if first is not None:
        try:
            both = _two_stage_se(design, yz, beta, mask, first)
        except np.linalg.LinAlgError:
            both = np.full(beta.size, np.nan)  # the HC3 errors stand, and the missing key in `extra` says so
        if np.isfinite(both).all() and (both > 0).all():
            extra_out["se_ignoring_first_stage"] = float(se[3])
            se = both
    # The test uses Student's t on the residual degrees of freedom, which callers need for a matching interval.
    p = 2 * stats.t.sf(abs(beta[3] / se[3]), df)
    return Estimate(
        method, ok=True, interaction=beta[3], se=se[3], p=float(p),
        main_dep=beta[1], main_dep_se=se[1], main_sync=beta[2], extra=extra_out, **meta,
    )


REPAIRED_STATUS = ("failure", "collapse", "quiet", "significant")
COLLAPSE_RELIABILITY = 0.01


def repaired_status(fit: "Level1Fit", estimate: Estimate) -> str:
    """How one analysis with re-paired mothers came out. The simulation and the analysis command share this.

    collapse: the estimated reliability of the re-paired synchrony score is below
    COLLAPSE_RELIABILITY, so there is no score to moderate with (a little slope
    variance can still be estimated). failure: no estimate for any other reason,
    which shows nothing either way. quiet and significant: an estimate, by its
    two-sided test at .05.
    """
    if not fit.ok:
        return "failure"
    if fit.reliability < COLLAPSE_RELIABILITY:
        return "collapse"
    if not estimate.ok or not np.isfinite(estimate.p):
        return "failure"
    return "significant" if estimate.p < 0.05 else "quiet"


def repaired_control(statuses) -> dict:
    """The re-paired control over any number of re-pairings (H1, condition 2b).

    It passes when no re-pairing failed and no more are significant than chance
    allows: among the re-pairings that gave an estimate, the chance of that many or
    more significant ones at 5% each is above .05. A collapsed re-pairing has
    nothing to test and does not count against it, so all collapsed passes. With
    one re-pairing this reduces to: collapse or quiet passes. With none there is
    no control, and nothing passes.
    """
    statuses = list(statuses)
    counts = {name: statuses.count(name) for name in REPAIRED_STATUS}
    fitted = counts["quiet"] + counts["significant"]
    chance = float(stats.binom.sf(counts["significant"] - 1, fitted, 0.05)) if fitted else None
    return {
        **counts, "pairings": len(statuses), "gave_an_estimate": fitted,
        "chance_of_this_many_or_more_at_5_percent": chance,
        "passes": bool(statuses and counts["failure"] == 0 and (chance is None or chance > 0.05)),
    }


def naive_two_stage(
    data: DyadData, outcome="y_mother", exposure="dep", covariates=(), moderator_controls=()
) -> Estimate:
    slopes = per_dyad_slopes(level1_stats(data.mother_rsa, data.infant_rsa))
    if not (np.isfinite(slopes).sum() >= 2 and np.nanstd(slopes) > 1e-10):
        # Every dyad has the same slope (an infant series that never moves, for one): there is no moderator.
        return Estimate("naive_two_stage", ok=False, extra={"no_moderator_variance": True})
    return _moderated_ols(
        "naive_two_stage", data, outcome, exposure, _z(slopes), covariates, moderator_controls, robust=False
    )


def calibrated_two_stage(
    data: DyadData,
    outcome="y_mother",
    exposure="dep",
    covariates=(),
    moderator_controls=(),
    fit: Level1Fit | None = None,
    first: FirstStage | None = None,
) -> Estimate:
    """Mean structure only: the outcome regressed on the exposure, the model-based synchrony score and their product.

    The score is the posterior mean of standardized synchrony from the first-stage
    RSA model. Its coefficient is on the scale of true synchrony when synchrony is
    independent of the other predictors. The standard errors are robust (HC3) and
    include the sampling error of the first stage (see _two_stage_se). Without that
    term the interval is too narrow whenever the interaction is not zero and the
    score's reliability is away from one half: an independent reviewer measured 89%
    coverage for a nominal 95% at 12 epochs with an interaction of -0.50, however
    many dyads. `first` can be passed in when several fits share one first stage.
    When the first stage's information matrix is not positive definite the HC3
    errors are returned and extra["se_ignoring_first_stage"] is absent.
    """
    if fit is None or first is None:
        l1 = level1_stats(data.mother_rsa, data.infant_rsa)
        fit = fit_level1(l1) if fit is None else fit
    meta = dict(sync_sd=fit.sync_sd, reliability=fit.reliability)
    if not fit.ok or fit.reliability < COLLAPSE_RELIABILITY:
        return Estimate("calibrated_two_stage", ok=False, **meta)
    if first is None:
        first = first_stage_influence(l1, fit)
    return _moderated_ols(
        "calibrated_two_stage", data, outcome, exposure, fit.s_mean, covariates, moderator_controls,
        robust=True, first=first, **meta,
    )


def _outcome_terms(theta, m, v, yz, W, dz, have_y, hetero):
    """Per-dyad log-likelihood of the outcome given the RSA series (zero where there is no outcome)."""
    k = W.shape[1]
    alpha = theta[10 : 10 + k]
    c0, c1 = theta[10 + k], theta[11 + k]
    log_var = theta[12 + k]
    if hetero:
        b, c = np.clip(theta[13 + k : 15 + k], -HETERO_SLOPE_LIMIT, HETERO_SLOPE_LIMIT)
        log_var = log_var + b * dz + c * dz**2
    C = c0 + c1 * dz
    var = C**2 * v + np.exp(np.clip(log_var, np.log(RESIDUAL_FLOOR), RESIDUAL_LOG_CEILING))
    mean = W @ alpha + C * m
    ll_y = -0.5 * (np.log(2 * np.pi * var) + (yz - mean) ** 2 / var)
    return np.where(have_y, ll_y, 0.0)


def _joint_terms(theta, l1, yz, W, dz, have_y, hetero):
    ll, m, v = _level1_terms(theta[:10], l1)
    return ll + _outcome_terms(theta, m, v, yz, W, dz, have_y, hetero)


def _numerical_hessian(f, x, h, free):
    p = free.size
    H = np.empty((p, p))
    E = np.zeros((p, x.size))
    E[np.arange(p), free] = h[free]
    f0 = f(x)
    fp = np.array([f(x + E[i]) for i in range(p)])
    fm = np.array([f(x - E[i]) for i in range(p)])
    for i in range(p):
        hi = h[free[i]]
        H[i, i] = (fp[i] - 2 * f0 + fm[i]) / hi**2
        for j in range(i):
            v = (f(x + E[i] + E[j]) - f(x + E[i] - E[j]) - f(x - E[i] + E[j]) + f(x - E[i] - E[j])) / (
                4 * hi * h[free[j]]
            )
            H[i, j] = H[j, i] = v
    return H


@dataclass
class _Joint:
    """Everything the joint likelihood needs for one dataset and one model specification."""

    l1: Level1
    yz: np.ndarray
    W: np.ndarray
    dz: np.ndarray
    have_y: np.ndarray
    hetero: bool
    start: np.ndarray
    fixed: tuple
    i_c1: int

    def per_dyad(self, theta):
        return _joint_terms(theta, self.l1, self.yz, self.W, self.dz, self.have_y, self.hetero)

    def nll(self, theta):
        return -self.per_dyad(theta).sum()

    @property
    def i_c0(self) -> int:
        return self.i_c1 - 1

    def residual_log_variance(self, theta) -> np.ndarray:
        """Unconstrained log residual variance of each dyad that has an outcome."""
        value = np.full(self.dz.shape, theta[self.i_c1 + 1])
        if self.hetero:
            b, c = np.clip(theta[self.i_c1 + 2 : self.i_c1 + 4], -HETERO_SLOPE_LIMIT, HETERO_SLOPE_LIMIT)
            value = value + b * self.dz + c * self.dz**2
        return value[self.have_y]

    def proper(self, theta) -> bool:
        """False when a bound on the residual variance, lower or upper, is active for any dyad."""
        value = self.residual_log_variance(theta)
        if self.hetero and np.abs(theta[self.i_c1 + 2 : self.i_c1 + 4]).max() > HETERO_SLOPE_LIMIT - PROPER_MARGIN:
            return False
        return bool(value.min() > np.log(RESIDUAL_FLOOR) + PROPER_MARGIN and value.max() < RESIDUAL_LOG_CEILING - PROPER_MARGIN)

    def variance_function_starts(self) -> list[np.ndarray]:
        """Starts for the exposure-dependent variance model with a strongly curved variance function.

        An independent reviewer found a solution with variance slopes in the
        hundreds, which kept variance in a narrow band of the exposure, put 101 of
        114 dyads on the lower bound and beat the search by 0.75 log-likelihood
        units. The slopes are now limited (HETERO_SLOPE_LIMIT), which removes that
        family from the model. These starts cover the curved and the tilted ends of
        what is left. The tilted ones were added after tools/check_optimizer.py found
        the search short of a 27-start search in 2 of 120 cohorts, each time at a
        solution with the linear slope on its limit.
        """
        out = []
        for c0, c1 in ((0.7, 0.0), (-0.7, 0.0), (self.start[self.i_c0], self.start[self.i_c1])):
            for linear, quadratic in ((0.0, -1.5), (-1.0, -0.5), (1.0, -0.5)):
                x = self.start.copy()
                x[self.i_c0], x[self.i_c1] = c0, c1
                x[self.i_c1 + 1 : self.i_c1 + 4] = (0.0, linear, quadratic)
                out.append(x)
        return out

    def ridge_end(self, theta) -> np.ndarray:
        """The solution on the bound nearest theta: the same outcome variance, all of it given to latent synchrony."""
        _, _, v = _level1_terms(theta[:10], self.l1)
        spread = max(float(np.mean(v[self.have_y])), 1e-6)
        x = theta.copy()
        resid = float(np.exp(np.clip(self.residual_log_variance(theta), np.log(RESIDUAL_FLOOR), RESIDUAL_LOG_CEILING)).mean())
        total = theta[self.i_c0] ** 2 * spread + resid
        x[self.i_c0] = (1.0 if theta[self.i_c0] >= 0 else -1.0) * np.sqrt(total / spread)
        x[self.i_c1 + 1] = np.log(RESIDUAL_FLOOR / 100)
        if self.hetero:
            x[self.i_c1 + 2 : self.i_c1 + 4] = 0.0
        return x

    def root_start(self, dyad: int, sign: float) -> np.ndarray:
        """A start aimed at the bound, with the coefficient of latent synchrony zero at one dyad's exposure.

        If C0 + C1*d is zero at the exposure of dyad i and the regression passes
        through that dyad's outcome, its outcome has only the residual variance.
        Shrinking the residual variance then raises that dyad's likelihood without
        limit, which is why the model needs the bound and why the bound can be
        active at such a point. An isolated exposure (the largest, the smallest)
        is where this costs the other dyads least.
        """
        x = self.start.copy()
        k = self.W.shape[1]
        root = self.dz[dyad]
        x[self.i_c1] = sign / np.sqrt(1.0 + root**2)
        x[self.i_c0] = -x[self.i_c1] * root
        x[10] += self.yz[dyad] - self.W[dyad] @ x[10 : 10 + k]
        x[self.i_c1 + 1] = np.log(RESIDUAL_FLOOR / 10)
        return x

    def extreme_dyads(self, each_side: int = 1) -> list[int]:
        """The dyads with the largest and smallest exposure among those that have an outcome."""
        have = np.flatnonzero(self.have_y)
        order = have[np.argsort(self.dz[have])]
        return [int(i) for i in dict.fromkeys(list(order[-each_side:][::-1]) + list(order[:each_side]))]

    def improper(self, theta, fixed=None) -> tuple[bool, bool]:
        """Is theta an improper solution, and is there a solution on the bound near it?

        The likelihood of this model has no maximum unless the outcome's residual
        variance is bounded below (see root_start), so the model is fitted with the
        bound RESIDUAL_FLOOR. A solution with the bound active says that latent
        synchrony, measured with a reliability near 0.1, accounts for all but 1% of
        what is left of the outcome. SEM software reports the equivalent as an
        improper solution (a Heywood case). With an unreliable synchrony score the
        residual variance and the coefficient of latent synchrony also trade off
        along a ridge that can be flat, so an optimizer may stop anywhere on it.
        theta is called improper when the bound is active at theta, or when a
        solution with the bound active, reached from theta along that ridge, fits
        within RIDGE_TOLERANCE of theta.
        """
        if not self.proper(theta):
            return True, True
        end, ok, _, _ = _minimize(self.nll, self.ridge_end(theta), fixed=self.fixed if fixed is None else fixed)
        exists = bool(ok and not self.proper(end))
        return bool(exists and self.nll(end) <= self.nll(theta) + RIDGE_TOLERANCE), exists

    def outcome_nll(self, level1_theta):
        """The outcome part of the objective with the RSA parameters held at the given values."""
        _, m, v = _level1_terms(level1_theta, self.l1)
        return lambda theta: -_outcome_terms(theta, m, v, self.yz, self.W, self.dz, self.have_y, self.hetero).sum()


def _joint_setup(data, outcome, exposure, covariates, moderator_controls, hetero, correlated, fit) -> _Joint | None:
    l1_all = level1_stats(data.mother_rsa, data.infant_rsa)
    keep = l1_all.usable
    l1 = Level1(l1_all.xtx[keep], l1_all.xty[keep], l1_all.yty[keep], l1_all.n_obs[keep], l1_all.usable[keep])
    if fit is None or fit.correlated != correlated:
        fit = fit_level1(l1_all, correlated=correlated)
    y = column(data, outcome)[keep]
    dz_all = _z(column(data, exposure))
    dz = dz_all[keep]
    extra_cols = [c[keep] for c in _controls(data, dz_all, covariates, moderator_controls)]
    W = np.column_stack([np.ones_like(dz), dz] + extra_cols)
    # A dyad without the outcome, the exposure or a covariate contributes its physiology only.
    have_y = ~np.isnan(y) & ~np.isnan(W).any(axis=1)
    if have_y.sum() < 20:
        return None
    yz = np.where(have_y, _z(y, have_y), 0.0)
    W = np.where(np.isnan(W), 0.0, W)
    dz = W[:, 1]
    k = W.shape[1]
    m0 = np.where(np.isnan(fit.s_mean[keep]), 0.0, fit.s_mean[keep])
    Xs = np.column_stack([W, m0, dz * m0])[have_y]
    try:
        b0, _, _ = ols(Xs, yz[have_y], robust=False)
    except np.linalg.LinAlgError:
        b0 = np.zeros(k + 2)
    resid_var = float(np.var(yz[have_y] - Xs @ b0))
    tail = [np.log(max(resid_var, 5 * RESIDUAL_FLOOR))] + ([0.0, 0.0] if hetero else [])
    start = np.concatenate([fit.theta, b0[:k], np.clip(b0[k:], -1.5, 1.5), tail])
    return _Joint(l1, yz, W, dz, have_y, hetero, start, () if correlated else OFF_DIAGONAL, 11 + k)


C_STARTS = ((0.0, 0.25), (0.0, -0.25), (0.0, 0.6), (0.0, -0.6), (0.3, 0.3), (0.3, -0.3), (-0.3, 0.3), (-0.3, -0.3))
IMPROPER_STARTS = ((0.95, 0.0), (-0.95, 0.0))  # on the bound: synchrony standing in for the outcome's residual
DISTINCT = 0.05  # two outcome-part optima closer than this in (C0, C1) are the same mode


def _fit_joint(joint: _Joint, restrict: bool = False, extra_starts=(), thorough: bool = True):
    """Constrained joint ML from several starting values. Returns theta, ok, free indices and diagnostics.

    thorough=False is one BFGS run from the regression start (and any extra starts).

    thorough=True is a fixed, finite search in three stages, each cheaper than the next.
    It cannot certify that it found the highest point (tools/check_optimizer.py
    measures how often a wider search finds a higher one).
    Stage 1 holds every RSA parameter at its level-1 estimate and optimizes the
    outcome part alone from each start in C_STARTS, the regression start and its
    mirror image, two starts on the residual-variance bound (IMPROPER_STARTS), and
    four more on the bound with the coefficient of latent synchrony zero at the
    largest or the smallest exposure (_Joint.root_start).
    The posterior means and variances of synchrony do not change, so this costs
    almost nothing. Stage 2 frees the synchrony-slope SD as well and optimizes
    the joint likelihood from the best stage-1 optimum, the second-best distinct
    one, the regression start, and a different slope SD (lifted off zero or
    pushed toward it, because a zero slope variance is both a legitimate estimate
    and a flat region a search can fall into). Stage 3 frees everything and runs
    from the best stage-2 result, and from the runner-up when it is close. The
    exposure-dependent variance model adds nine starts with a curved or tilted
    variance function at stage 3 (_Joint.variance_function_starts). The
    lowest objective wins, on the bound or not (see _Joint.improper). The
    diagnostics count the optima on the bound met on the way as "improper_seen".

    restrict=True fixes the interaction at zero (the null model of the LRT).
    """
    improper = 0

    i0, i1 = joint.i_c0, joint.i_c1
    pin = (i1,) if restrict else ()
    fixed = tuple(joint.fixed) + pin
    plain = joint.start.copy()
    starts = [plain] + [x.copy() for x in extra_starts]
    if thorough:
        level1 = tuple(range(10))
        outcome = joint.outcome_nll(joint.start[:10])
        pairs = [(plain[i0], plain[i1]), (-plain[i0], -plain[i1])] + list(C_STARTS)
        pairs += [(x[i0], x[i1]) for x in extra_starts]
        pairs = [(c0, c1, None) for c0, c1 in pairs] + [(c0, c1, np.log(RESIDUAL_FLOOR / 10)) for c0, c1 in IMPROPER_STARTS]
        if restrict:
            pairs = sorted({(round(float(c0), 6), 0.0, resid) for c0, _, resid in pairs} | {(0.6, 0.0, None), (-0.6, 0.0, None)},
                           key=lambda t: (t[0], t[2] is None))
        candidates = []
        for c0, c1, resid in pairs:
            x = joint.start.copy()
            x[i0], x[i1] = c0, c1
            if resid is not None:
                x[i1 + 1] = resid
            candidates.append(x)
        if not restrict:
            # The null model has no exposure at which the coefficient of latent synchrony is zero.
            candidates += [joint.root_start(i, sign) for i in joint.extreme_dyads() for sign in (1.0, -1.0)]
        stage1 = []
        for x in candidates:
            th, ok, _, _ = _minimize(outcome, x, fixed=level1 + pin)
            if ok:
                stage1.append((outcome(th), th))
                improper += not joint.proper(th)
        if not stage1:
            return joint.start, False, np.array([], int), {}
        stage1.sort(key=lambda t: t[0])
        chosen = [stage1[0][1]]
        for _, th in stage1[1:]:
            if max(abs(th[i0] - chosen[0][i0]), abs(th[i1] - chosen[0][i1])) > DISTINCT:
                chosen.append(th)
                break
        other_sd = chosen[0].copy()
        other_sd[3] = np.log(0.05) if chosen[0][3] < np.log(0.03) else np.log(0.01)
        starts = chosen + starts + [other_sd]
    if restrict:
        for x in starts:
            x[i1] = 0.0
    if thorough:
        # Stage 2: the outcome parameters and the slope SD, everything else about the RSA model held.
        hold = tuple(i for i in range(10) if i != 3) + pin
        stage2 = []
        for x in starts:
            th, ok, _, _ = _minimize(joint.nll, x, fixed=hold)
            if ok:
                stage2.append((joint.nll(th), th))
        stage2.sort(key=lambda t: t[0])
        starts = [th for val, th in stage2[:2] if val - stage2[0][0] < 1.0] if stage2 else []
        if joint.hetero:
            # Solutions with a steep variance function sit at RSA parameters that stages 1 and 2 hold fixed
            # (tools/check_optimizer.py found two in 120 cohorts), so these starts skip the funnel.
            steep = joint.variance_function_starts()
            for x in steep:
                x[i1] = 0.0 if restrict else x[i1]
            starts += steep
    best = None
    for x in starts:
        th, ok, free, grad = _minimize(joint.nll, x, fixed=fixed)
        if ok:
            val = joint.nll(th)
            improper += not joint.proper(th)
            if best is None or val < best[0]:
                best = (val, th, free, grad)
    if best is None:
        return joint.start, False, np.array([], int), {}
    val, theta, free, grad = best
    return theta, True, free, {
        "nll": float(val), "max_gradient": grad, "converged": bool(grad <= _gradient_limit(val)), "improper_seen": int(improper),
    }


def _fit_with_null(joint: _Joint, thorough: bool = True):
    """The unrestricted fit, the fit with the interaction at zero, and the likelihood-ratio statistic.

    The null model is nested in the full model, so its optimum is a valid start
    for the full model. If the null search finds a lower objective than the full
    search did, the full model is refitted from there, so a mode found by either
    search is available to both. If the full model still fits worse than the null
    after that, the statistic is NaN and info["nesting_failed"] is set: the
    optimization failed, and a statistic of zero would hide it.
    """
    theta, ok, free, info = _fit_joint(joint, thorough=thorough)
    if not ok:
        return theta, False, free, info, np.nan
    theta0, ok0, _, info0 = _fit_joint(joint, restrict=True, extra_starts=(theta,), thorough=thorough)
    info = {**info, "improper_seen": info.get("improper_seen", 0) + info0.get("improper_seen", 0), "null_nll": info0.get("nll")}
    if not ok0:
        return theta, True, free, info, np.nan
    if info0["nll"] < info["nll"] - 1e-8:
        again, ok2, free2, grad2 = _minimize(joint.nll, theta0, fixed=joint.fixed)
        if ok2 and joint.nll(again) < info["nll"]:
            theta, free = again, free2
            value = float(joint.nll(again))
            info = {**info, "nll": value, "max_gradient": grad2, "converged": bool(grad2 <= _gradient_limit(value)),
                    "refitted_from_null": True}
    gap = info0["nll"] - info["nll"]
    if gap < -1e-6:
        return theta, True, free, {**info, "nesting_failed": True}, np.nan
    return theta, True, free, info, max(2 * gap, 0.0)


def interaction_lrt(
    data: DyadData, outcome="y_mother", exposure="dep", covariates=(), fit: Level1Fit | None = None,
    thorough: bool = True,
) -> float:
    """Likelihood-ratio statistic for the depression-by-synchrony interaction in the latent model.

    NaN when there are too few outcomes to fit anything. A cohort in which either
    optimization fails scores 0, so that the statistic is defined for every dataset
    (the permutation test needs that, and is valid for any fixed statistic).
    The statistic uses the highest point each search found, on the variance bound or not.
    """
    joint = _joint_setup(data, outcome, exposure, covariates, (), False, False, fit)
    if joint is None:
        return np.nan
    value = _fit_with_null(joint, thorough)[4]
    return float(value) if np.isfinite(value) else 0.0


def permutation_test(
    data: DyadData, rng: np.random.Generator, n_permutations: int = 19, outcome="y_mother", exposure="dep",
    covariates=(), fit: Level1Fit | None = None,
) -> dict:
    """Does the evidence for moderation depend on which family each dyad's physiology belongs to?

    The likelihood-ratio statistic of the latent model is computed for the data
    as they are, and again after each dyad's RSA recording is handed to another
    family (see dgp.shuffled_families). Shuffling keeps the synchrony slopes and
    keeps every feature of the outcome and exposure, including outcome variance
    that changes with maternal symptoms.

    The null hypothesis under which the p-value is exact is exchangeability: a
    dyad's whole RSA recording, with its level, quality and number of usable
    epochs, is unrelated to the family's exposure, outcome, covariates and
    missingness. That is stronger than "no moderation". If synchrony is related
    to the exposure, or predicts the outcome directly, the shuffle breaks those
    links too, and the test can reject without any moderation. It is a diagnostic
    of whether family assignment matters, not a test of the interaction alone.
    A rank test of this kind is valid for any fixed statistic, so it does not
    depend on the optimizer finding the global optimum. The statistic here is the
    single-start one (thorough=False), for the real and the shuffled data alike,
    which keeps a 199-shuffle test to a few minutes.
    """
    from .dgp import shuffled_families

    if fit is None:
        fit = fit_level1(level1_stats(data.mother_rsa, data.infant_rsa))
    observed = interaction_lrt(data, outcome, exposure, covariates, fit=fit, thorough=False)
    null = np.array(
        [
            interaction_lrt(shuffled_families(data, rng), outcome, exposure, covariates, fit=fit, thorough=False)
            for _ in range(n_permutations)
        ]
    )
    null = null[np.isfinite(null)]
    if not np.isfinite(observed) or null.size == 0:
        return {"statistic": observed, "p": np.nan, "shuffled_median": np.nan, "n_permutations": int(null.size)}
    return {
        "statistic": float(observed),
        "p": float((1 + (null >= observed).sum()) / (null.size + 1)),
        "shuffled_median": float(np.median(null)),
        "n_permutations": int(null.size),
    }


def latent_joint(
    data: DyadData,
    outcome="y_mother",
    exposure="dep",
    covariates=(),
    moderator_controls=(),
    hetero: bool = False,
    correlated: bool = False,
    lrt: bool = True,
    fit: Level1Fit | None = None,
    thorough: bool = True,
) -> Estimate:
    """Joint ML for the latent random-slope moderation model.

    The reported p-value is the Wald test of the unstandardized interaction with
    a cluster-robust (sandwich) covariance, the analogue of a robust-ML Wald test
    in SEM software. extra["p_lrt"] is the likelihood-ratio test, which does not
    depend on how the model is parameterized.

    The model is fitted under one constraint, applied to the full and the null
    model alike: the outcome's residual variance is at least RESIDUAL_FLOOR (1% of
    the outcome's variance). Without it the likelihood is unbounded (_Joint.root_start).

    No estimate is given (ok=False, with the reason in `extra`) when the best
    solution found is improper (on that bound, or no better than a solution on it:
    _Joint.improper), when the slope variance is estimated at zero, when the
    Hessian is not positive definite ("singular"), or when the solution is not a
    stationary point ("not_converged"). The last test is the Newton decrement
    g'H^-1 g / 2, the gain in log-likelihood a Newton step predicts. It is in
    log-likelihood units and unchanged by a linear change of parameters; a nonlinear
    one alters it away from the optimum. Up to two Newton steps are taken before
    giving up.

    thorough=False is one optimization from the regression start, as a program
    run once with default starting values would do. With lrt=True the null model
    is fitted as well, and the full model is restarted from the null solution if
    that fits better. thorough=True is the fixed multi-start search of _fit_joint.
    The two can disagree (see tools/check_optimizer.py).

    hetero=True adds a log-quadratic residual variance function of the exposure with
    limited slopes (HETERO_SLOPE_LIMIT), so outcome variance that changes with D is a
    nuisance, not evidence of moderation. A fit with a slope on its limit is improper.
    Its search is checked less thoroughly than the constant-variance model's
    (tools/check_optimizer.py, the "hetero" block).
    correlated=True estimates covariances among the random effects.
    """
    method = "latent_joint" + ("_hetero" if hetero else "") + ("_corr" if correlated else "")
    joint = _joint_setup(data, outcome, exposure, covariates, moderator_controls, hetero, correlated, fit)
    if joint is None:
        return Estimate(method, ok=False)
    l1, nll, per_dyad = joint.l1, joint.nll, joint.per_dyad
    k = joint.W.shape[1]
    i_c1, i_tau = joint.i_c1, 3  # theta[3] is the log SD of the synchrony slope

    if lrt:
        theta, ok, free, info, lrt_stat = _fit_with_null(joint, thorough)
    else:
        theta, ok, free, info = _fit_joint(joint, thorough=thorough)
        lrt_stat = np.nan
    if not ok:
        return Estimate(method, ok=False, extra=info)
    tested = {"lrt": float(lrt_stat), "p_lrt": float(stats.chi2.sf(lrt_stat, 1)) if np.isfinite(lrt_stat) else np.nan} if lrt else {}
    improper, exists = joint.improper(theta)
    info = {**info, "improper": improper, "improper_seen": int(info.get("improper_seen", 0)) + int(exists)}
    if improper:
        # The likelihood is as high with the residual-variance bound active: not an estimate of anything.
        return Estimate(method, ok=False, sync_sd=float(np.exp(theta[i_tau])), extra={**info, **tested})
    if theta[i_tau] < np.log(BOUNDARY_SD):
        # Between-dyad synchrony variance estimated at zero: the moderator has no scale.
        return Estimate(
            method, ok=False, sync_sd=float(np.exp(theta[i_tau])), reliability=0.0, extra={"boundary": True, **info, **tested}
        )
    def at_solution(point, info, tested):
        """What was computed at the point the search returned, computed again at the point Newton steps reached."""
        info = {**info, "nll": float(nll(point)), "refined": True}
        if lrt and info.get("null_nll") is not None:
            moved_stat = 2 * (info["null_nll"] - info["nll"])
            if moved_stat >= -1e-6:
                # Also the case where the search left the full model above the null and a Newton step brought it below.
                moved_stat = max(moved_stat, 0.0)
                tested = {"lrt": float(moved_stat), "p_lrt": float(stats.chi2.sf(moved_stat, 1))}
                info.pop("nesting_failed", None)
        return info, tested

    decrement = np.inf
    refined = False
    for attempt in range(3):
        h = 1e-4 * np.maximum(1.0, np.abs(theta))
        H = _numerical_hessian(nll, theta, h, free)
        H = (H + H.T) / 2
        if not np.isfinite(H).all() or np.linalg.eigvalsh(H).min() <= 0:
            if refined:
                info, tested = at_solution(theta, info, tested)
                if not joint.proper(theta):
                    # A Newton step onto a bound flattens the likelihood there. That is an improper solution, not a singular one.
                    return Estimate(
                        method, ok=False, sync_sd=float(np.exp(theta[i_tau])), extra={**info, "improper": True, **tested}
                    )
            return Estimate(method, ok=False, extra={"singular": True, **info, **tested})
        scores = np.empty((l1.n_obs.size, free.size))
        for col, i in enumerate(free):
            step = np.zeros(theta.size)
            step[i] = h[i]
            scores[:, col] = (per_dyad(theta + step) - per_dyad(theta - step)) / (2 * h[i])
        Hinv = np.linalg.inv(H)
        gradient = -scores.sum(axis=0)
        newton = Hinv @ gradient
        decrement = float(gradient @ newton / 2)
        if decrement <= CONVERGENCE_DECREMENT or attempt == 2:
            break
        moved = theta.copy()
        moved[free] -= newton
        if not nll(moved) < nll(theta):
            break
        theta, refined = moved, True
    info = {
        **info, "nll": float(nll(theta)), "newton_decrement": decrement, "converged": bool(decrement <= CONVERGENCE_DECREMENT),
        "max_gradient": float(np.max(np.abs(gradient))),
    }
    if refined:
        # The solution moved, so everything that was computed at the old one is computed again here.
        info, tested = at_solution(theta, info, tested)
        improper, exists = joint.improper(theta)
        if improper:
            return Estimate(method, ok=False, sync_sd=float(np.exp(theta[i_tau])), extra={**info, "improper": True, **tested})
        if theta[i_tau] < np.log(BOUNDARY_SD):
            return Estimate(
                method, ok=False, sync_sd=float(np.exp(theta[i_tau])), reliability=0.0, extra={"boundary": True, **info, **tested}
            )
    if not info["converged"] or not joint.proper(theta):
        return Estimate(method, ok=False, extra={"not_converged": True, **info, **tested})
    pos = {int(i): n for n, i in enumerate(free)}
    a, b = pos[i_c1], pos[i_tau]
    c1 = theta[i_c1]

    def wald(cov):
        var_std = cov[a, a]
        var_raw = var_std - 2 * c1 * cov[a, b] + c1**2 * cov[b, b]
        if not (var_std > 0 and var_raw > 0):
            return np.nan, np.nan, np.nan
        return (
            np.sqrt(var_std),
            2 * stats.norm.sf(abs(c1) / np.sqrt(var_std)),
            2 * stats.norm.sf(abs(c1) / np.sqrt(var_raw)),
        )

    cov_robust = Hinv @ (scores.T @ scores) @ Hinv
    se_r, p_std_r, p_raw_r = wald(cov_robust)
    se_m, p_std_m, p_raw_m = wald(Hinv)
    if not np.isfinite(se_r):
        return Estimate(method, ok=False, extra={"singular": True, **info, **tested})
    extra = {
        "p_standardized_robust": float(p_std_r),
        "p_raw_model": float(p_raw_m),
        "p_standardized_model": float(p_std_m),
        "se_model": float(se_m),
        "loglik": float(-nll(theta)),
        **info,
        **tested,
    }
    _, _, v = _level1_terms(theta[:10], l1)
    d = pos[11]
    return Estimate(
        method,
        ok=True,
        interaction=float(c1),
        se=float(se_r),
        p=float(p_raw_r),
        main_dep=float(theta[11]),
        main_dep_se=float(np.sqrt(cov_robust[d, d])) if cov_robust[d, d] > 0 else np.nan,
        main_sync=float(theta[10 + k]),
        sync_sd=float(np.exp(theta[i_tau])),
        reliability=float(np.mean(1 - v)),
        extra=extra,
    )


NO_RESIDUAL_SPREAD = 1e-20  # sum of squared deviations of squared residuals below which there is no residual variance to model


def variance_trend_test(data: DyadData, outcome="y_mother", exposure="dep") -> float:
    """p-value for outcome variance changing with the exposure.

    Squared residuals from the additive model are regressed on D and D^2 (a
    Breusch-Pagan style check). A small p-value means the latent interaction
    model has heteroscedasticity available to explain as moderation.
    """
    y, d = column(data, outcome), column(data, exposure)
    mask = ~np.isnan(y) & ~np.isnan(d)
    yz, dz = _z(y, mask)[mask], _z(d)[mask]
    X = np.column_stack([np.ones_like(dz), dz])
    Z = np.column_stack([np.ones_like(dz), dz, dz**2])
    try:
        beta, _, _ = ols(X, yz, robust=False)
        e2 = (yz - X @ beta) ** 2
        g, _, _ = ols(Z, e2, robust=False)
    except RankDeficient:
        return np.nan  # an exposure with two values has no quadratic term
    spread = ((e2 - e2.mean()) ** 2).sum()
    if not spread > NO_RESIDUAL_SPREAD:
        return np.nan  # an outcome the mean model reproduces exactly leaves rounding error, not a variance pattern
    fitted = Z @ g
    r2 = 1 - ((e2 - fitted) ** 2).sum() / spread
    return float(stats.chi2.sf(mask.sum() * r2, 2))


def cross_validated_gain(data: DyadData, rng: np.random.Generator, folds: int = 5) -> float:
    """Out-of-fold R^2 of the moderated model minus the additive model.

    Prediction, not inference: does knowing a dyad's measured synchrony improve
    prediction of the mother-reported outcome beyond depressive symptoms alone?
    """
    slopes = per_dyad_slopes(level1_stats(data.mother_rsa, data.infant_rsa))
    y = data.y_mother
    mask = ~np.isnan(y) & ~np.isnan(slopes) & ~np.isnan(data.dep)
    y, d, s = y[mask], _z(data.dep)[mask], _z(slopes)[mask]
    n = y.size
    fold = rng.permutation(n) % folds
    designs = (np.column_stack([np.ones(n), d]), np.column_stack([np.ones(n), d, s, d * s]))
    sse = [0.0, 0.0]
    for f in range(folds):
        train, test = fold != f, fold == f
        for i, X in enumerate(designs):
            beta = np.linalg.lstsq(X[train], y[train], rcond=None)[0]
            sse[i] += ((y[test] - X[test] @ beta) ** 2).sum()
    return float((sse[0] - sse[1]) / ((y - y.mean()) ** 2).sum())
