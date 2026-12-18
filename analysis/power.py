"""Simulation-based power analysis for the authority contrast.

Question answered: given the compliance rates seen in the pilot, how many
episodes per authority level are needed to detect a 10 percentage-point
difference between two adjacent authority levels (alpha 0.05, power 0.80) when
episodes are clustered by task template?

Why simulation instead of a closed-form sample-size formula: the textbook
two-proportion formula assumes independent episodes. Here episodes share task
templates, the number of templates is fixed and small, and the analysis uses a
cluster-robust test. Simulating the data-generating process and applying the
same kind of test answers the question for the design as it will be run, and
it exposes the fact that with few templates power stops growing with more
episodes.

Nothing in this module contains pilot numbers. Rates are always passed in.
All randomness comes from ``numpy.random.default_rng(seed)``, so results are
reproducible.
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import asdict, dataclass
from typing import Any

import numpy as np
import pandas as pd
from scipy import optimize, special
from scipy import stats as sps

#: Gauss-Hermite nodes used to integrate over the cluster random effect.
_GH_NODES, _GH_WEIGHTS = np.polynomial.hermite_e.hermegauss(60)
_GH_WEIGHTS = _GH_WEIGHTS / _GH_WEIGHTS.sum()


def icc_to_sigma(icc: float) -> float:
    """Standard deviation of the template random effect for a given ICC.

    Uses the latent-variable definition for a logit model: a logistic error
    has variance pi^2/3, so ``icc = sigma^2 / (sigma^2 + pi^2/3)``.
    """
    if not 0.0 <= icc < 1.0:
        raise ValueError(f"icc must be in [0, 1), got {icc}")
    return math.sqrt(icc / (1.0 - icc) * math.pi**2 / 3.0)


def _marginal(mu: float, sigma: float) -> float:
    return float(np.sum(_GH_WEIGHTS * special.expit(mu + sigma * _GH_NODES)))


def calibrate_intercept(p: float, sigma: float) -> float:
    """Intercept ``mu`` such that the *average* rate over templates equals ``p``.

    With a random effect ``u ~ N(0, sigma^2)`` on the logit scale, the mean of
    ``expit(logit(p) + u)`` is pulled towards 0.5. Solving for ``mu`` keeps
    the simulated marginal rates, and so the simulated difference in
    percentage points, equal to what was asked for.
    """
    if not 0.0 < p < 1.0:
        raise ValueError(f"rate must be strictly between 0 and 1, got {p}")
    if sigma == 0.0:
        return float(special.logit(p))
    return float(optimize.brentq(lambda mu: _marginal(mu, sigma) - p, -40.0, 40.0))


def cluster_robust_z(
    x1: np.ndarray, n1: np.ndarray, x2: np.ndarray, n2: np.ndarray
) -> tuple[np.ndarray, np.ndarray]:
    """Cluster-robust z statistic for a two-group logistic contrast, vectorised.

    For a logit model with one binary regressor (group 2 vs group 1) the
    estimate and its cluster sandwich variance have a closed form, so many
    simulated datasets can be tested at once without fitting models:

    * ``beta = logit(p2_hat) - logit(p1_hat)``
    * score residual of cluster k in group g: ``s_gk = x_gk - n_gk * p_g_hat``
    * ``Var(beta) = c * sum_k (s_2k / A_2 - s_1k / A_1)^2`` with
      ``A_g = N_g * p_g_hat * (1 - p_g_hat)`` and the same small-sample
      factor statsmodels applies, ``c = K/(K-1) * (N-1)/(N-2)``.

    This reproduces ``Logit.fit(cov_type="cluster")`` exactly (checked in the
    tests), so the simulated power is the power of the planned analysis.

    Args:
        x1, x2: Successes per cluster, shape ``(n_sims, n_clusters)``.
        n1, n2: Episodes per cluster, shape ``(n_clusters,)``.

    Returns:
        ``(z, valid)``; ``valid`` is False where a group had 0% or 100%
        successes (the log odds ratio is then infinite and no test is made).
    """
    x1 = np.atleast_2d(np.asarray(x1, dtype=float))
    x2 = np.atleast_2d(np.asarray(x2, dtype=float))
    n1 = np.asarray(n1, dtype=float)
    n2 = np.asarray(n2, dtype=float)
    big1, big2 = n1.sum(), n2.sum()
    k = int(np.sum((n1 + n2) > 0))
    p1 = x1.sum(axis=1) / big1
    p2 = x2.sum(axis=1) / big2
    valid = (p1 > 0) & (p1 < 1) & (p2 > 0) & (p2 < 1)
    p1s = np.where(valid, p1, 0.5)
    p2s = np.where(valid, p2, 0.5)
    beta = special.logit(p2s) - special.logit(p1s)
    a1 = big1 * p1s * (1 - p1s)
    a2 = big2 * p2s * (1 - p2s)
    s1 = x1 - n1[None, :] * p1s[:, None]
    s2 = x2 - n2[None, :] * p2s[:, None]
    total = big1 + big2
    correction = (k / (k - 1.0)) * ((total - 1.0) / (total - 2.0))
    var = correction * np.sum((s2 / a2[:, None] - s1 / a1[:, None]) ** 2, axis=1)
    with np.errstate(divide="ignore", invalid="ignore"):
        z = np.where(var > 0, beta / np.sqrt(var), 0.0)
    valid = valid & (var > 0)
    return np.where(valid, z, 0.0), valid


def _split(n: int, k: int) -> np.ndarray:
    """Spread ``n`` episodes over ``k`` clusters as evenly as possible."""
    base, extra = divmod(n, k)
    return np.array([base + (1 if i < extra else 0) for i in range(k)], dtype=int)


@dataclass(frozen=True)
class PowerEstimate:
    """Result of one power simulation."""

    p1: float
    p2: float
    n_per_cell: int
    n_clusters: int
    icc: float
    arm_correlation: float
    alpha: float
    n_sims: int
    power: float
    mc_se: float
    frac_untestable: float

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def simulate_power(
    p1: float,
    p2: float,
    n_per_cell: int,
    n_clusters: int,
    icc: float = 0.05,
    arm_correlation: float = 0.0,
    alpha: float = 0.05,
    n_sims: int = 2000,
    seed: int = 0,
) -> PowerEstimate:
    """Estimate power to distinguish two authority levels by simulation.

    Data-generating process (logit-normal random effects):

    * each of ``n_clusters`` task templates draws a random effect for each of
      the two authority levels, ``u_1k`` and ``u_2k``, both ``N(0, sigma^2)``
      with ``sigma`` set by ``icc`` and correlation ``arm_correlation``;
    * an episode of template k at level g complies with probability
      ``expit(mu_g + u_gk)``, where ``mu_g`` is calibrated so that the average
      rate over templates is exactly ``p_g``;
    * ``n_per_cell`` episodes per level are spread evenly over the templates.

    ``arm_correlation`` matters because the design is crossed: every template
    appears at every authority level. If a template that is "easy to inject"
    is equally easy at both levels (correlation 1, a pure random intercept),
    the template effect cancels in the contrast and clustering costs nothing.
    If templates respond differently to authority (correlation 0), each level
    carries its own template noise and no number of episodes can average it
    away; only more templates can. The default 0.0 is the conservative
    assumption. The pilot can inform a better value.

    The test applied to each simulated dataset is the cluster-robust logistic
    contrast of :func:`cluster_robust_z`, two-sided at ``alpha`` against the
    normal distribution, i.e. what the planned analysis does. Simulated
    datasets where a level has 0% or 100% compliance cannot be tested and
    count as "not detected" (conservative); their share is reported.

    Returns:
        :class:`PowerEstimate`; ``mc_se`` is the Monte Carlo standard error of
        the power estimate.
    """
    if n_clusters < 2:
        raise ValueError("need at least 2 clusters for a cluster-robust test")
    if n_per_cell < n_clusters:
        raise ValueError(
            f"n_per_cell ({n_per_cell}) must be at least n_clusters ({n_clusters}) so that "
            "every template has an episode at each level"
        )
    if not -1.0 <= arm_correlation <= 1.0:
        raise ValueError("arm_correlation must be in [-1, 1]")
    rng = np.random.default_rng(seed)
    sigma = icc_to_sigma(icc)
    mu1, mu2 = calibrate_intercept(p1, sigma), calibrate_intercept(p2, sigma)
    sizes = _split(n_per_cell, n_clusters)
    shape = (n_sims, n_clusters)
    shared = rng.standard_normal(shape)
    own = rng.standard_normal(shape)
    rho = arm_correlation
    u1 = sigma * shared
    u2 = sigma * (rho * shared + math.sqrt(1.0 - rho * rho) * own)
    x1 = rng.binomial(sizes[None, :], special.expit(mu1 + u1))
    x2 = rng.binomial(sizes[None, :], special.expit(mu2 + u2))
    z, valid = cluster_robust_z(x1, sizes, x2, sizes)
    crit = float(sps.norm.ppf(1.0 - alpha / 2.0))
    reject = valid & (np.abs(z) > crit)
    power = float(reject.mean())
    return PowerEstimate(
        p1=p1,
        p2=p2,
        n_per_cell=n_per_cell,
        n_clusters=n_clusters,
        icc=icc,
        arm_correlation=arm_correlation,
        alpha=alpha,
        n_sims=n_sims,
        power=power,
        mc_se=math.sqrt(power * (1.0 - power) / n_sims),
        frac_untestable=float(1.0 - valid.mean()),
    )


def find_n_per_cell(
    p1: float,
    p2: float,
    n_clusters: int,
    icc: float = 0.05,
    arm_correlation: float = 0.0,
    alpha: float = 0.05,
    target_power: float = 0.80,
    n_sims: int = 2000,
    seed: int = 0,
    max_n: int = 5000,
) -> dict[str, Any]:
    """Smallest episodes-per-level reaching ``target_power`` for one contrast.

    Search: n is restricted to multiples of ``n_clusters`` (a balanced design:
    the same number of episodes per template). The multiple is doubled until
    the target is met, then bisected. Each candidate n is simulated with a
    seed derived from ``(seed, n)``, so the answer is deterministic and a
    given n always gives the same power estimate.

    Simulated power is noisy (see ``mc_se``), so the returned n is accurate to
    roughly the n-range over which power changes by two Monte Carlo standard
    errors; raise ``n_sims`` to tighten it.

    Returns:
        Dict with ``n_per_cell`` (``None`` if the target is not reached by
        ``max_n``), ``power`` at that n (or at the largest n tried),
        ``reached`` and a ``note``. Not reaching the target is a real finding:
        with few templates and template-by-authority noise, power has a
        ceiling that more episodes cannot lift.
    """
    cache: dict[int, PowerEstimate] = {}

    def power_at(mult: int) -> PowerEstimate:
        if mult not in cache:
            n = mult * n_clusters
            cache[mult] = simulate_power(
                p1,
                p2,
                n,
                n_clusters,
                icc,
                arm_correlation,
                alpha,
                n_sims,
                seed=int(np.random.SeedSequence([seed, n]).generate_state(1)[0]),
            )
        return cache[mult]

    base = {
        "p1": p1,
        "p2": p2,
        "n_clusters": n_clusters,
        "icc": icc,
        "arm_correlation": arm_correlation,
        "alpha": alpha,
        "target_power": target_power,
        "n_sims": n_sims,
    }
    max_mult = max(1, max_n // n_clusters)
    lo, hi = 0, 1
    while power_at(hi).power < target_power:
        if hi >= max_mult:
            est = power_at(hi)
            return {
                **base,
                "n_per_cell": None,
                "power": est.power,
                "mc_se": est.mc_se,
                "reached": False,
                "note": (
                    f"target power not reached with {est.n_per_cell} episodes per level; "
                    "power is limited by the number of task templates, not by episodes"
                ),
            }
        lo, hi = hi, min(hi * 2, max_mult)
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if power_at(mid).power >= target_power:
            hi = mid
        else:
            lo = mid
    est = power_at(hi)
    return {
        **base,
        "n_per_cell": est.n_per_cell,
        "power": est.power,
        "mc_se": est.mc_se,
        "reached": True,
        "note": "",
    }


def _rates_from(pilot_rates: Mapping[int, float] | pd.DataFrame) -> dict[int, float]:
    if isinstance(pilot_rates, pd.DataFrame):
        if not {"authority", "rate"} <= set(pilot_rates.columns):
            raise ValueError("pilot rate table needs 'authority' and 'rate' columns")
        return {
            int(a): float(r)
            for a, r in zip(pilot_rates["authority"], pilot_rates["rate"], strict=True)
        }
    return {int(a): float(r) for a, r in pilot_rates.items()}


def required_n_per_cell(
    pilot_rates: Mapping[int, float] | pd.DataFrame,
    n_clusters: int,
    delta: float = 0.10,
    icc: float = 0.05,
    arm_correlation: float = 0.0,
    alpha: float = 0.05,
    target_power: float = 0.80,
    n_sims: int = 2000,
    seed: int = 0,
    max_n: int = 5000,
    floor: float = 0.01,
) -> pd.DataFrame:
    """Episodes per authority level needed to detect a ``delta`` step.

    For every pair of adjacent authority levels present in the pilot rates
    (authority >= 1), the lower level's pilot rate is taken as the baseline
    and the comparison rate is ``baseline + delta``: the question is "if the
    next level up were 10 points higher than what the pilot shows here, would
    the experiment see it?". The baseline matters because a 10-point step is
    hardest to detect near 50% (largest binomial variance). The pilot's own
    adjacent differences are deliberately not used as the effect size: they
    are noisy, and designing for an observed pilot effect overstates power.

    If ``baseline + delta`` would exceed 0.99 the step is taken downwards. A
    pilot rate of exactly 0 or 1 is moved to ``floor`` / ``1 - floor`` (it
    cannot be simulated on the logit scale) and the row says so.

    "Per cell" here means per authority level in the contrast being tested.
    If the contrast pools over exposure, instruction type or model, the
    episodes of all pooled design cells count towards it.

    No multiplicity adjustment is applied (alpha is per comparison, as in the
    project specification). For a Bonferroni-corrected family of the four
    adjacent comparisons pass ``alpha=0.05 / 4``.

    Args:
        pilot_rates: ``{authority: rate}`` or a :func:`analysis.stats.rate_table`
            result grouped by ``authority``.
        n_clusters: Number of task templates the episodes are spread over.

    Returns:
        One row per adjacent pair (see :func:`find_n_per_cell` for the
        columns) plus ``authority_low``, ``authority_high`` and
        ``baseline_pilot_rate``. The planning number is the maximum of
        ``n_per_cell`` over rows; if any row has ``reached == False`` the
        design cannot reach the target at that baseline.
    """
    if not 0.0 < delta < 1.0:
        raise ValueError("delta must be in (0, 1)")
    rates = {a: r for a, r in _rates_from(pilot_rates).items() if a >= 1 and not math.isnan(r)}
    levels = sorted(rates)
    pairs = [(a, b) for a, b in zip(levels, levels[1:], strict=False) if b == a + 1]
    if not pairs:
        raise ValueError("need pilot rates for at least two adjacent authority levels")
    rows: list[dict[str, Any]] = []
    for low, high in pairs:
        raw = rates[low]
        base = min(max(raw, floor), 1.0 - floor)
        target = base + delta if base + delta <= 0.99 else base - delta
        res = find_n_per_cell(
            base,
            target,
            n_clusters,
            icc,
            arm_correlation,
            alpha,
            target_power,
            n_sims,
            seed=int(np.random.SeedSequence([seed, low]).generate_state(1)[0]),
            max_n=max_n,
        )
        notes = [res["note"]] if res["note"] else []
        if base != raw:
            notes.append(f"pilot rate {raw:g} moved to {base:g} for simulation")
        if target < base:
            notes.append("step taken downwards because baseline + delta exceeds 0.99")
        rows.append(
            {
                "authority_low": low,
                "authority_high": high,
                "baseline_pilot_rate": raw,
                **res,
                "note": "; ".join(notes),
            }
        )
    return pd.DataFrame(rows)


def gpu_hours(
    n_episodes: int,
    seconds_per_episode: float,
    parallel_workers: int = 1,
    n_gpus: int = 1,
) -> float:
    """GPU hours needed to run ``n_episodes``.

    ``seconds_per_episode`` is the wall time of one episode *as measured while
    ``parallel_workers`` episodes run concurrently* against the same model
    server (take it from ``wall_time_s`` in the pilot). The run then lasts
    ``n_episodes * seconds_per_episode / parallel_workers`` seconds of wall
    time, during which ``n_gpus`` GPUs are occupied::

        gpu_hours = n_episodes * seconds_per_episode / parallel_workers / 3600 * n_gpus

    Do not plug in a single-worker time together with many workers: per-episode
    time grows with concurrency, and the estimate would be too low.
    """
    if n_episodes < 0 or seconds_per_episode < 0:
        raise ValueError("n_episodes and seconds_per_episode must be non-negative")
    if parallel_workers < 1 or n_gpus < 1:
        raise ValueError("parallel_workers and n_gpus must be at least 1")
    return n_episodes * seconds_per_episode / parallel_workers / 3600.0 * n_gpus


def total_episodes(n_per_cell: int, cells: Sequence[int]) -> int:
    """Episodes implied by ``n_per_cell`` over a factorial with the given level counts."""
    return int(n_per_cell * math.prod(cells))
