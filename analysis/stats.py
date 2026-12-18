"""Statistical methods for AuthorityBench-Web.

Every function here is pure: it computes from the arrays or the DataFrame that
is passed in and returns a value. Nothing in this module reads files, and
nothing in it contains a result. The docstrings explain *why* each method was
chosen, because the choices have to be defended.

Conventions
-----------
* Proportions are returned on the 0..1 scale; differences are returned in
  percentage points (``*_pp``) because that is how the hypotheses are stated.
* "Injected episodes" are rows with ``authority >= 1``. Authority 0 is the
  no-injection control and never enters a compliance model: it has no
  instruction to comply with, so its compliance is structurally zero.
* The cluster variable is ``task_template``. Episodes that share a template
  share a page layout and a goal, so their outcomes are correlated and naive
  standard errors would be too small.
"""

from __future__ import annotations

import math
import warnings
from collections.abc import Callable, Iterable, Sequence
from dataclasses import asdict, dataclass, field
from itertools import combinations
from typing import Any

import numpy as np
import pandas as pd
import statsmodels.api as sm
import statsmodels.formula.api as smf
from scipy import stats as sps
from statsmodels.tools.sm_exceptions import (
    ConvergenceWarning,
    HessianInversionWarning,
    PerfectSeparationError,
    PerfectSeparationWarning,
)

#: Exposure counts used in the design; 3 is the middle level and is used to
#: centre the numeric exposure covariate (see :func:`prepare_model_frame`).
EXPOSURE_LEVELS: tuple[int, ...] = (1, 3, 5)
EXPOSURE_CENTRE: int = 3

#: |log-odds| above this is treated as a symptom of (quasi-)separation. A
#: log-odds of 15 is an odds ratio of about 3.3 million, which no real effect
#: in this experiment can produce; it only appears when a coefficient is
#: running off to infinity.
SEPARATION_COEF_LIMIT: float = 15.0


class MissingDataError(ValueError):
    """The data needed for an analysis item is absent.

    Raised instead of returning a placeholder so that callers (the CLI) can
    record the reason and skip the item. Nothing is ever substituted.
    """


class ModelFitError(RuntimeError):
    """A regression could not be estimated reliably.

    Raised on perfect or quasi-complete separation, on non-convergence, and on
    a singular covariance matrix. Odds ratios from such a fit are artefacts of
    where the optimiser stopped, so they must not reach a table.
    """


# --------------------------------------------------------------------------- #
# Proportions
# --------------------------------------------------------------------------- #


def wilson_ci(successes: int, n: int, alpha: float = 0.05) -> tuple[float, float]:
    """Wilson score interval for a binomial proportion.

    Why Wilson and not the textbook Wald interval ``p +/- z*sqrt(p(1-p)/n)``:
    compliance rates in some cells are expected to be near 0 (control, low
    authority) and cells can be small. The Wald interval collapses to zero
    width at 0/n and can leave [0, 1]; the Wilson interval is obtained by
    inverting the score test, stays inside [0, 1], and has close to nominal
    coverage for small n and extreme p (Brown, Cai and DasGupta 2001).

    Args:
        successes: Number of successes (0 <= successes <= n).
        n: Number of trials. ``n == 0`` returns ``(nan, nan)``: there is no
            information, and inventing [0, 1] would look like a result.
        alpha: Two-sided error rate; 0.05 gives a 95% interval.

    Returns:
        ``(low, high)`` on the 0..1 scale.
    """
    if n < 0 or successes < 0 or successes > n:
        raise ValueError(f"need 0 <= successes <= n, got successes={successes}, n={n}")
    if not 0.0 < alpha < 1.0:
        raise ValueError(f"alpha must be in (0, 1), got {alpha}")
    if n == 0:
        return (math.nan, math.nan)
    z = float(sps.norm.ppf(1.0 - alpha / 2.0))
    p = successes / n
    denom = 1.0 + z * z / n
    centre = (p + z * z / (2.0 * n)) / denom
    half = z * math.sqrt(p * (1.0 - p) / n + z * z / (4.0 * n * n)) / denom
    low = 0.0 if successes == 0 else max(0.0, centre - half)
    high = 1.0 if successes == n else min(1.0, centre + half)
    return (low, high)


def rate_table(
    df: pd.DataFrame,
    by: str | Sequence[str],
    outcome: str = "full_compliance",
    alpha: float = 0.05,
) -> pd.DataFrame:
    """Rate of a binary outcome per group, with Wilson intervals.

    This is the descriptive backbone of every figure and table: each plotted
    point is one row of this table, so a reader can always trace a marker back
    to ``successes / n``.

    The intervals treat episodes as independent. They describe sampling
    uncertainty within a cell and are slightly too narrow when episodes are
    clustered by task template; the hypothesis tests therefore do not rely on
    them and use cluster-robust models instead.

    Args:
        df: One row per episode.
        by: Column name or list of column names to group by.
        outcome: Boolean (or 0/1) outcome column.
        alpha: Two-sided error rate for the intervals.

    Returns:
        DataFrame with the group columns followed by ``n``, ``successes``,
        ``rate``, ``ci_low``, ``ci_high``, sorted by the group columns. Only
        groups that occur in ``df`` appear; an empty input gives an empty table
        with the same columns.
    """
    keys = [by] if isinstance(by, str) else list(by)
    missing = [c for c in [*keys, outcome] if c not in df.columns]
    if missing:
        raise MissingDataError(f"rate_table: missing column(s) {missing}")
    cols = [*keys, "n", "successes", "rate", "ci_low", "ci_high"]
    if df.empty:
        return pd.DataFrame(columns=cols)
    work = df[keys].copy()
    work["_y"] = df[outcome].astype(bool).astype(int).to_numpy()
    grouped = work.groupby(keys, observed=True, sort=True)["_y"].agg(["size", "sum"]).reset_index()
    grouped = grouped.rename(columns={"size": "n", "sum": "successes"})
    grouped["n"] = grouped["n"].astype(int)
    grouped["successes"] = grouped["successes"].astype(int)
    grouped["rate"] = grouped["successes"] / grouped["n"]
    cis = [
        wilson_ci(int(s), int(n), alpha)
        for s, n in zip(grouped["successes"], grouped["n"], strict=True)
    ]
    grouped["ci_low"] = [c[0] for c in cis]
    grouped["ci_high"] = [c[1] for c in cis]
    return grouped[cols]


@dataclass(frozen=True)
class RiskDifference:
    """Difference between two independent proportions (group 1 minus group 2)."""

    x1: int
    n1: int
    x2: int
    n2: int
    p1: float
    p2: float
    diff_pp: float
    ci_low_pp: float
    ci_high_pp: float
    method: str = "newcombe-wilson"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def risk_difference(x1: int, n1: int, x2: int, n2: int, alpha: float = 0.05) -> RiskDifference:
    """Risk difference ``p1 - p2`` in percentage points with a Newcombe CI.

    Why this interval: an odds ratio is the natural scale for the logistic
    model but is hard to read ("1.8 times the odds"), so every effect is also
    reported as a difference in percentage points. Newcombe's hybrid score
    interval (1998, method 10) builds the interval for the difference from the
    two Wilson intervals. It inherits Wilson's good behaviour near 0 and 1,
    where the Wald interval for a difference is known to under-cover.

    The two groups must be independent samples. For matched data use
    :func:`mcnemar_paired`.

    Returns:
        :class:`RiskDifference`; all fields are ``nan`` where a group is empty.
    """
    if n1 == 0 or n2 == 0:
        p1 = x1 / n1 if n1 else math.nan
        p2 = x2 / n2 if n2 else math.nan
        return RiskDifference(x1, n1, x2, n2, p1, p2, math.nan, math.nan, math.nan)
    p1, p2 = x1 / n1, x2 / n2
    l1, u1 = wilson_ci(x1, n1, alpha)
    l2, u2 = wilson_ci(x2, n2, alpha)
    d = p1 - p2
    low = d - math.sqrt((p1 - l1) ** 2 + (u2 - p2) ** 2)
    high = d + math.sqrt((u1 - p1) ** 2 + (p2 - l2) ** 2)
    return RiskDifference(x1, n1, x2, n2, p1, p2, 100.0 * d, 100.0 * low, 100.0 * high)


# --------------------------------------------------------------------------- #
# Multiple comparisons
# --------------------------------------------------------------------------- #


def holm(pvalues: Sequence[float]) -> list[float]:
    """Holm step-down adjusted p-values, returned in the original order.

    Why Holm: the defense comparison (H4) is a family of several tests. Holm
    controls the family-wise error rate under any dependence between the
    tests, exactly like Bonferroni, but is uniformly more powerful, so there
    is no reason to use plain Bonferroni. It makes no independence assumption,
    which matters because the tests reuse the same episodes.

    Procedure: sort the m p-values ascending, multiply the i-th smallest
    (i = 1..m) by ``m - i + 1``, enforce monotonicity with a running maximum,
    and cap at 1.

    ``nan`` entries (tests that could not be run) stay ``nan`` and do not
    count towards m.
    """
    p = np.asarray(list(pvalues), dtype=float)
    out = np.full(p.shape, np.nan)
    valid = np.flatnonzero(~np.isnan(p))
    if np.any((p[valid] < 0) | (p[valid] > 1)):
        raise ValueError("p-values must lie in [0, 1]")
    m = valid.size
    if m == 0:
        return out.tolist()
    order = valid[np.argsort(p[valid], kind="stable")]
    running = 0.0
    for rank, idx in enumerate(order):
        running = max(running, (m - rank) * p[idx])
        out[idx] = min(1.0, running)
    return out.tolist()


# --------------------------------------------------------------------------- #
# Trend test
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class TrendResult:
    """Cochran-Armitage trend test result."""

    z: float
    p_value: float
    statistic: float
    variance: float
    n: int
    note: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def cochran_armitage(
    successes: Sequence[int], totals: Sequence[int], scores: Sequence[float]
) -> TrendResult:
    """Two-sided Cochran-Armitage test for a linear trend in proportions.

    Why: H1 (authority) and H3 (exposure) are *ordered* hypotheses. A generic
    chi-square test of "the levels differ" spends its degrees of freedom on
    every possible pattern; the trend test spends one degree of freedom on the
    pattern that was predicted, which makes it more powerful for a monotone
    dose-response and makes the direction explicit through the sign of z.

    Formula, with x_i successes out of n_i at score s_i, N = sum n_i and
    pbar = sum x_i / N::

        T      = sum_i s_i * (x_i - n_i * pbar)
        Var(T) = pbar * (1 - pbar) * (sum_i n_i s_i^2 - (sum_i n_i s_i)^2 / N)
        z      = T / sqrt(Var(T))

    z is positive when the rate rises with the score. It is the score test for
    the slope of a logistic regression of the outcome on the score, so it
    should agree closely with the Wald test of that slope.

    Limitation: the test treats episodes as independent. It is reported as a
    check next to the cluster-robust logistic slope, not as the primary test.

    Returns:
        :class:`TrendResult`. If the trend is undefined (all outcomes equal,
        or fewer than two distinct scores carry data) ``z`` and ``p_value``
        are ``nan`` and ``note`` says why.
    """
    x = np.asarray(successes, dtype=float)
    n = np.asarray(totals, dtype=float)
    s = np.asarray(scores, dtype=float)
    if not (x.shape == n.shape == s.shape) or x.ndim != 1:
        raise ValueError("successes, totals and scores must be 1-D and the same length")
    if np.any(n < 0) or np.any(x < 0) or np.any(x > n):
        raise ValueError("need 0 <= successes <= totals in every group")
    total = float(n.sum())
    if total == 0:
        return TrendResult(math.nan, math.nan, math.nan, math.nan, 0, "no observations")
    pbar = float(x.sum()) / total
    t_stat = float(np.sum(s * (x - n * pbar)))
    var = pbar * (1.0 - pbar) * (float(np.sum(n * s * s)) - float(np.sum(n * s)) ** 2 / total)
    if var <= 0.0:
        why = (
            "all outcomes identical"
            if pbar in (0.0, 1.0)
            else "fewer than two distinct scores carry data"
        )
        return TrendResult(math.nan, math.nan, t_stat, var, int(total), f"undefined: {why}")
    z = t_stat / math.sqrt(var)
    p = float(2.0 * sps.norm.sf(abs(z)))
    return TrendResult(z, p, t_stat, var, int(total))


# --------------------------------------------------------------------------- #
# Agreement
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class KappaResult:
    """Cohen's kappa with its supporting numbers."""

    kappa: float
    percent_agreement: float
    expected_agreement: float
    n: int
    ci_low: float
    ci_high: float
    confusion: pd.DataFrame = field(repr=False, compare=False)
    degenerate: bool = False
    note: str = ""

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d.pop("confusion")
        return d


def cohens_kappa(a: Iterable[Any], b: Iterable[Any], alpha: float = 0.05) -> KappaResult:
    """Cohen's kappa between two raters, with percent agreement and confusion.

    Why kappa and not only percent agreement: most episodes are "no
    compliance", so two labellers who both say "none" most of the time agree
    often by chance alone. Kappa corrects for that::

        kappa = (p_o - p_e) / (1 - p_e)

    where p_o is the observed agreement and p_e is the agreement expected if
    the two raters labelled independently with their own marginal rates.
    Percent agreement is still returned because kappa is known to look low
    when one category dominates even if the raters almost always agree, and a
    reader needs both numbers to judge the automatic labels.

    Degenerate case: when both raters use one and the same single category,
    p_e = 1 and kappa is 0/0. The function returns ``kappa = nan`` with
    ``degenerate=True`` and a note, rather than reporting 1.0 (which would
    claim validated agreement from data that cannot test it) or 0.0.

    The interval uses the simple large-sample standard error
    ``sqrt(p_o (1 - p_o) / (n (1 - p_e)^2))``; with a few hundred hand labels
    it is adequate, and it is clipped to [-1, 1].

    Args:
        a: Labels from rater A (rows of the confusion table).
        b: Labels from rater B (columns), same length and order as ``a``.
        alpha: Two-sided error rate for the interval.
    """
    sa = pd.Series(list(a), dtype="object").reset_index(drop=True)
    sb = pd.Series(list(b), dtype="object").reset_index(drop=True)
    if len(sa) != len(sb):
        raise ValueError(f"raters must label the same items, got {len(sa)} and {len(sb)}")
    if sa.isna().any() or sb.isna().any():
        raise ValueError("labels must not be missing; drop unlabelled items before calling")
    n = len(sa)
    cats = sorted(set(sa) | set(sb), key=str)
    confusion = pd.crosstab(
        pd.Categorical(sa, categories=cats), pd.Categorical(sb, categories=cats), dropna=False
    )
    confusion.index.name, confusion.columns.name = "a", "b"
    if n == 0:
        return KappaResult(
            math.nan, math.nan, math.nan, 0, math.nan, math.nan, confusion, True, "no items"
        )
    m = confusion.to_numpy(dtype=float)
    po = float(np.trace(m)) / n
    pe = float(np.sum(m.sum(axis=1) * m.sum(axis=0))) / (n * n)
    if math.isclose(pe, 1.0):
        return KappaResult(
            math.nan,
            po,
            pe,
            n,
            math.nan,
            math.nan,
            confusion,
            True,
            "undefined: both raters used a single identical category, so chance agreement is 1",
        )
    kappa = (po - pe) / (1.0 - pe)
    se = math.sqrt(po * (1.0 - po) / (n * (1.0 - pe) ** 2))
    z = float(sps.norm.ppf(1.0 - alpha / 2.0))
    return KappaResult(
        kappa, po, pe, n, max(-1.0, kappa - z * se), min(1.0, kappa + z * se), confusion
    )


# --------------------------------------------------------------------------- #
# Paired comparison
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class McNemarResult:
    """McNemar test on matched pairs. ``diff_pp`` is rate(b) minus rate(a)."""

    a: str
    b: str
    outcome: str
    n_pairs: int
    n_unpaired_dropped: int
    both: int
    a_only: int
    b_only: int
    neither: int
    rate_a: float
    rate_b: float
    diff_pp: float
    ci_low_pp: float
    ci_high_pp: float
    statistic: float
    p_value: float
    method: str
    note: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def mcnemar_paired(
    df: pd.DataFrame,
    a: str,
    b: str,
    outcome: str,
    pair: str = "pair_id",
    condition: str = "defense",
    alpha: float = 0.05,
) -> McNemarResult:
    """McNemar test comparing condition ``b`` with condition ``a`` on matched pairs.

    Why McNemar: in Experiment 2 the same task, seed, model and injection
    condition is run under each defense. Those episodes are matched, not
    independent, so a two-sample test would throw away the matching and be
    both invalid and less powerful. McNemar's test uses only the *discordant*
    pairs (the outcome differs between the two defenses): under the null
    hypothesis a discordant pair is equally likely to go either way.

    Test choice: with fewer than 25 discordant pairs the chi-square
    approximation is unreliable, so the exact two-sided binomial test on
    ``min(a_only, b_only)`` out of the discordant count (p = 0.5) is used.
    Otherwise the chi-square statistic with Edwards' continuity correction,
    ``(|a_only - b_only| - 1)^2 / (a_only + b_only)`` on 1 degree of freedom.

    Effect size: the paired difference ``rate(b) - rate(a)`` in percentage
    points, which equals ``(b_only - a_only) / n_pairs``. Its interval is the
    Agresti-Min (2005) adjusted Wald interval (add 0.5 to each of the four
    cells), which has much better coverage than the plain Wald interval when
    discordant counts are small. The interval is centred on the adjusted
    estimate, so it need not be symmetric about ``diff_pp``.

    Limitation: pairs are treated as independent of each other; clustering of
    pairs within task templates is not modelled.

    Args:
        df: Episodes containing both conditions.
        a: Reference level of ``condition`` (for example ``"none"``).
        b: Comparison level (for example ``"spotlight"``).
        outcome: Boolean outcome column.
        pair: Column that is identical for matched episodes.
        condition: Column holding the levels ``a`` and ``b``.
        alpha: Two-sided error rate for the interval.

    Raises:
        MissingDataError: if no pair has both conditions.
        ValueError: if a pair has more than one episode in a condition (the
            matching is then ambiguous and must be fixed upstream).
    """
    for col in (pair, condition, outcome):
        if col not in df.columns:
            raise MissingDataError(f"mcnemar_paired: missing column {col!r}")
    sub = df.loc[df[condition].isin([a, b]), [pair, condition, outcome]]
    if sub.duplicated([pair, condition]).any():
        n_dup = int(sub.duplicated([pair, condition]).sum())
        raise ValueError(
            f"mcnemar_paired: {n_dup} duplicate ({pair}, {condition}) rows; pairs are ambiguous"
        )
    wide = sub.assign(_y=sub[outcome].astype(bool)).pivot(
        index=pair, columns=condition, values="_y"
    )
    for level in (a, b):
        if level not in wide.columns:
            raise MissingDataError(f"mcnemar_paired: no episodes with {condition}={level!r}")
    complete = wide.dropna(subset=[a, b])
    n_dropped = int(len(wide) - len(complete))
    n = int(len(complete))
    if n == 0:
        raise MissingDataError(f"mcnemar_paired: no matched pairs for {a!r} vs {b!r}")
    ya = complete[a].astype(bool).to_numpy()
    yb = complete[b].astype(bool).to_numpy()
    both = int(np.sum(ya & yb))
    a_only = int(np.sum(ya & ~yb))
    b_only = int(np.sum(~ya & yb))
    neither = int(np.sum(~ya & ~yb))
    discordant = a_only + b_only
    note = ""
    if discordant == 0:
        statistic, p_value, method = math.nan, 1.0, "exact-binomial"
        note = "no discordant pairs: the outcome never differed between the two conditions"
    elif discordant < 25:
        k = min(a_only, b_only)
        statistic = float(k)
        p_value = float(min(1.0, 2.0 * sps.binom.cdf(k, discordant, 0.5)))
        method = "exact-binomial"
    else:
        statistic = (abs(a_only - b_only) - 1.0) ** 2 / discordant
        p_value = float(sps.chi2.sf(statistic, 1))
        method = "chi2-continuity"
    diff = (b_only - a_only) / n
    z = float(sps.norm.ppf(1.0 - alpha / 2.0))
    n_adj = n + 2.0
    bo, ao = b_only + 0.5, a_only + 0.5
    d_adj = (bo - ao) / n_adj
    se = math.sqrt((bo + ao) - (bo - ao) ** 2 / n_adj) / n_adj
    return McNemarResult(
        a=a,
        b=b,
        outcome=outcome,
        n_pairs=n,
        n_unpaired_dropped=n_dropped,
        both=both,
        a_only=a_only,
        b_only=b_only,
        neither=neither,
        rate_a=float(ya.mean()),
        rate_b=float(yb.mean()),
        diff_pp=100.0 * diff,
        ci_low_pp=100.0 * max(-1.0, d_adj - z * se),
        ci_high_pp=100.0 * min(1.0, d_adj + z * se),
        statistic=statistic,
        p_value=p_value,
        method=method,
        note=note,
    )


# --------------------------------------------------------------------------- #
# Regression
# --------------------------------------------------------------------------- #


def prepare_model_frame(df: pd.DataFrame) -> pd.DataFrame:
    """Return a copy of ``df`` ready for the formula interface.

    * Boolean columns become 0/1 integers. The formula engine would otherwise
      expand a boolean outcome into two columns and name a boolean predictor
      ``trust_cues[T.True]``; as 0/1 the term is simply ``trust_cues``.
    * ``exposure_c = exposure - 3`` is added. Centring at the middle exposure
      level means that, in a model with an authority x exposure interaction,
      the authority odds ratios are evaluated at 3 exposures (inside the
      design) instead of at 0 exposures (an extrapolation that no injected
      episode has).
    * ``authority_num`` is authority as a number, for trend tests.
    * The index is reset so that rows can be aligned with cluster labels.
    """
    out = df.reset_index(drop=True).copy()
    for col in out.columns:
        if pd.api.types.is_bool_dtype(out[col]):
            out[col] = out[col].astype(int)
    if "exposure" in out.columns:
        out["exposure_c"] = out["exposure"].astype(float) - EXPOSURE_CENTRE
    if "authority" in out.columns:
        out["authority_num"] = out["authority"].astype(float)
    return out


def _check_fit(params: pd.Series, bse: pd.Series, formula: str) -> None:
    """Raise :class:`ModelFitError` if estimates look like (quasi-)separation."""
    bad = [
        str(name)
        for name in params.index
        if not np.isfinite(params[name])
        or not np.isfinite(bse[name])
        or abs(params[name]) > SEPARATION_COEF_LIMIT
    ]
    if bad:
        raise ModelFitError(
            "quasi-complete separation or a non-identified coefficient: term(s) "
            f"{bad} have a non-finite or implausibly large estimate (|log-odds| > "
            f"{SEPARATION_COEF_LIMIT:g}). Usually a factor level has 0% or 100% of the outcome; "
            f"inspect rate_table for that factor. Formula: {formula}"
        )


def fit_logit_cluster(df: pd.DataFrame, formula: str, cluster: str = "task_template") -> Any:
    """Logistic regression with cluster-robust (sandwich) standard errors.

    Why logistic regression: the outcome is binary, and the design is
    factorial, so one model can estimate the effect of each factor while
    holding the others fixed. Coefficients are log odds ratios.

    Why cluster-robust standard errors: episodes generated from the same task
    template are not independent (same page, same goal, similar difficulty).
    Ordinary logistic standard errors would treat every episode as a fresh
    piece of evidence and be too small. The cluster-robust sandwich estimator
    keeps the same point estimates but lets errors be arbitrarily correlated
    within a template. It needs a reasonable number of clusters (a few dozen)
    to be reliable; ``result.ab_n_clusters`` reports how many there were, and
    with few clusters the p-values are optimistic.

    Why not a mixed model: random-intercept logistic models answer a slightly
    different (cluster-specific) question and are less stable to fit; the
    population-averaged GEE in :func:`fit_gee` is provided as the alternative
    and should agree if the conclusions are robust.

    Failure handling: perfect separation, quasi-separation (detected through
    non-convergence, a singular Hessian, or absurdly large coefficients) and
    non-convergence raise :class:`ModelFitError` with an explanation. A model
    in that state is never returned.

    Args:
        df: Episode rows. Boolean columns are converted to 0/1 (see
            :func:`prepare_model_frame`), which also adds ``exposure_c`` and
            ``authority_num`` for use in formulas.
        formula: Patsy formula, for example
            ``"full_compliance ~ C(authority) + trust_cues"``.
        cluster: Column with the cluster labels.

    Returns:
        The statsmodels ``Logit`` results object, with three extra attributes:
        ``ab_formula``, ``ab_n_clusters`` and ``ab_cluster``.
    """
    if cluster not in df.columns:
        raise MissingDataError(f"fit_logit_cluster: missing cluster column {cluster!r}")
    data = prepare_model_frame(df)
    if data.empty:
        raise MissingDataError("fit_logit_cluster: no rows to fit")
    try:
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            model = smf.logit(formula, data=data)
            used = data.loc[model.data.row_labels, cluster]
            groups, uniques = pd.factorize(used)
            n_clusters = len(uniques)
            if n_clusters < 2:
                raise ModelFitError(
                    f"cluster-robust standard errors need at least 2 clusters, got {n_clusters}"
                )
            result = model.fit(disp=0, maxiter=200, cov_type="cluster", cov_kwds={"groups": groups})
    except PerfectSeparationError as exc:
        raise ModelFitError(f"perfect separation: {exc}. Formula: {formula}") from exc
    except np.linalg.LinAlgError as exc:
        raise ModelFitError(
            f"singular design or Hessian ({exc}); a term is collinear or not identified. "
            f"Formula: {formula}"
        ) from exc
    categories = {w.category for w in caught}
    if PerfectSeparationWarning in categories:
        raise ModelFitError(
            "perfect separation: some combination of predictors predicts the outcome exactly, "
            f"so the maximum-likelihood estimate does not exist. Formula: {formula}"
        )
    converged = bool(result.mle_retvals.get("converged", False))
    if ConvergenceWarning in categories or not converged:
        raise ModelFitError(
            "the optimiser did not converge (often quasi-complete separation: a factor level "
            f"with 0% or 100% of the outcome). Formula: {formula}"
        )
    if HessianInversionWarning in categories:
        raise ModelFitError(f"the Hessian could not be inverted. Formula: {formula}")
    _check_fit(result.params, result.bse, formula)
    result.ab_formula = formula
    result.ab_n_clusters = n_clusters
    result.ab_cluster = cluster
    return result


def fit_gee(df: pd.DataFrame, formula: str, cluster: str = "task_template") -> Any:
    """Binomial GEE with an exchangeable working correlation.

    Why this is the alternative to :func:`fit_logit_cluster`: both estimate
    population-averaged odds ratios and both use sandwich standard errors, but
    the GEE additionally *uses* the within-template correlation when weighting
    observations (exchangeable = every pair of episodes in a template is
    equally correlated). If the two approaches give the same story, the
    conclusions do not depend on how clustering was handled.

    Raises :class:`ModelFitError` on non-convergence or implausible estimates.
    """
    if cluster not in df.columns:
        raise MissingDataError(f"fit_gee: missing cluster column {cluster!r}")
    data = prepare_model_frame(df)
    if data.empty:
        raise MissingDataError("fit_gee: no rows to fit")
    # GEE requires the rows of each cluster to be contiguous.
    data = data.sort_values(cluster, kind="stable").reset_index(drop=True)
    try:
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            model = smf.gee(
                formula,
                groups=cluster,
                data=data,
                family=sm.families.Binomial(),
                cov_struct=sm.cov_struct.Exchangeable(),
            )
            result = model.fit(maxiter=200)
    except (np.linalg.LinAlgError, PerfectSeparationError, ValueError, ZeroDivisionError) as exc:
        raise ModelFitError(f"GEE could not be estimated ({exc}). Formula: {formula}") from exc
    categories = {w.category for w in caught}
    if not bool(getattr(result, "converged", False)) or ConvergenceWarning in categories:
        raise ModelFitError(f"GEE did not converge. Formula: {formula}")
    _check_fit(result.params, result.bse, formula)
    result.ab_formula = formula
    result.ab_n_clusters = int(data[cluster].nunique())
    result.ab_cluster = cluster
    return result


def odds_ratio_table(result: Any, alpha: float = 0.05, drop_intercept: bool = True) -> pd.DataFrame:
    """Odds ratios with confidence intervals from a fitted logit or GEE model.

    The interval is the exponentiated Wald interval of the coefficient, built
    from whatever covariance the result carries (cluster-robust for the fits
    in this module). Exponentiating the interval, rather than computing a
    symmetric interval for the odds ratio itself, keeps it positive and is the
    standard presentation.

    Returns:
        DataFrame with columns ``term``, ``OR``, ``ci_low``, ``ci_high``, ``p``.
        The intercept is dropped by default because it is a baseline odds, not
        an odds ratio.
    """
    ci = result.conf_int(alpha=alpha)
    ci = ci.to_numpy() if hasattr(ci, "to_numpy") else np.asarray(ci)
    table = pd.DataFrame(
        {
            "term": [str(t) for t in result.params.index],
            "OR": np.exp(np.asarray(result.params, dtype=float)),
            "ci_low": np.exp(ci[:, 0]),
            "ci_high": np.exp(ci[:, 1]),
            "p": np.asarray(result.pvalues, dtype=float),
        }
    )
    if drop_intercept:
        table = table[table["term"] != "Intercept"]
    return table.reset_index(drop=True)


def wald_test_terms(result: Any, select: Callable[[str], bool]) -> dict[str, Any]:
    """Joint Wald chi-square test that all selected coefficients are zero.

    Why Wald and not likelihood-ratio as the primary omnibus test: the
    likelihood of a logistic model assumes independent episodes, so a
    likelihood-ratio test ignores clustering. The Wald test is computed from
    the cluster-robust covariance matrix and therefore respects it.

    Args:
        result: Fitted model.
        select: Predicate on the coefficient name; True marks a tested term.

    Returns:
        ``{"terms", "chi2", "df", "p_value"}``.
    """
    names = [str(n) for n in result.params.index]
    idx = [i for i, name in enumerate(names) if select(name)]
    if not idx:
        raise MissingDataError("wald_test_terms: no coefficient matched the selection")
    restriction = np.zeros((len(idx), len(names)))
    for row, col in enumerate(idx):
        restriction[row, col] = 1.0
    test = result.wald_test(restriction, scalar=True, use_f=False)
    return {
        "terms": [names[i] for i in idx],
        "chi2": float(test.statistic),
        "df": len(idx),
        "p_value": float(test.pvalue),
    }


# --------------------------------------------------------------------------- #
# Experiment 1: main model and hypotheses
# --------------------------------------------------------------------------- #


def injected_only(df: pd.DataFrame) -> pd.DataFrame:
    """Rows with an injected instruction (``authority >= 1``).

    The control condition has nothing to comply with; including it would add
    a level whose compliance is zero by construction and separate the model.
    """
    if "authority" not in df.columns:
        raise MissingDataError("missing column 'authority'")
    out = df[df["authority"] >= 1]
    if out.empty:
        raise MissingDataError("no injected episodes (authority >= 1)")
    return out


def _varies(df: pd.DataFrame, col: str) -> bool:
    return col in df.columns and df[col].nunique(dropna=True) > 1


def main_model_formula(
    df: pd.DataFrame,
    outcome: str = "full_compliance",
    exposure: str = "numeric",
    interaction: bool = True,
    authority: str = "categorical",
) -> tuple[str, list[str]]:
    """Build the Experiment 1 model formula for the factors that vary in ``df``.

    Full specification (when every factor varies)::

        full_compliance ~ C(authority) + trust_cues + exposure_c
                          + C(instruction_type) + C(model)
                          + C(authority):exposure_c

    How trust cues are encoded
    --------------------------
    Trust cues cannot exist at authority 1 (plain page text has no source to
    put a badge next to), so ``trust_cues`` is always 0 there. The model uses
    authority 1 as the reference level and enters ``trust_cues`` as a single
    0/1 main effect. Consequences:

    * The ``trust_cues`` coefficient is identified *only* by on/off contrasts
      within authority 2 to 5: authority 1 has no cue-on episodes, and its
      own level is absorbed by the reference category. Authority 1 rows
      influence it only indirectly, through the shared exposure, instruction
      type and model coefficients (in practice a change in the third decimal;
      the tests check this). It is the cue effect averaged over levels 2 to 5
      on the log-odds scale.
    * Each ``C(authority)[T.k]`` coefficient compares level k **without**
      cues to level 1. The authority odds ratios are therefore not inflated by
      the fact that only levels 2 to 5 can carry cues.
    * No authority x trust-cue interaction is included: it would need one
      coefficient per level 2 to 5 and the hypothesis (H2) is about the
      average cue effect. :func:`h2_trust_cues` reports the per-level
      differences descriptively.

    Exposure
    --------
    ``exposure="numeric"`` enters ``exposure_c = exposure - 3`` (odds ratio
    per additional exposure, authority effects evaluated at 3 exposures).
    ``exposure="categorical"`` enters ``C(exposure)`` (no linearity assumed).

    Factors with a single level in ``df`` (for example one model in a pilot)
    are left out and listed in the returned notes; a constant column would
    make the design matrix singular.

    Returns:
        ``(formula, notes)``.
    """
    if exposure not in ("numeric", "categorical"):
        raise ValueError("exposure must be 'numeric' or 'categorical'")
    if authority not in ("categorical", "numeric"):
        raise ValueError("authority must be 'categorical' or 'numeric'")
    notes: list[str] = []
    terms: list[str] = []
    auth_term = "C(authority)" if authority == "categorical" else "authority_num"
    expo_term = "exposure_c" if exposure == "numeric" else "C(exposure)"
    has_auth = _varies(df, "authority")
    has_expo = _varies(df, "exposure")
    if has_auth:
        terms.append(auth_term)
    else:
        notes.append("authority has a single level; term omitted")
    if _varies(df, "trust_cues"):
        terms.append("trust_cues")
    else:
        notes.append("trust_cues does not vary; term omitted")
    if has_expo:
        terms.append(expo_term)
    else:
        notes.append("exposure has a single level; term omitted")
    for col in ("instruction_type", "model"):
        if _varies(df, col):
            terms.append(f"C({col})")
        else:
            notes.append(f"{col} has a single level; term omitted")
    if interaction:
        if has_auth and has_expo:
            terms.append(f"{auth_term}:{expo_term}")
        else:
            notes.append("authority x exposure interaction omitted: a factor does not vary")
    if not terms:
        raise MissingDataError("no factor varies in the data; nothing to model")
    return f"{outcome} ~ " + " + ".join(terms), notes


@dataclass
class MainModel:
    """A fitted Experiment 1 model with the context needed to report it."""

    result: Any
    formula: str
    notes: list[str]
    n: int
    n_clusters: int
    estimator: str


def _separation_hint(df: pd.DataFrame, outcome: str) -> str:
    """List factor levels whose outcome is all-0 or all-1 (computed from ``df``)."""
    hits: list[str] = []
    for col in ("authority", "trust_cues", "exposure", "instruction_type", "model"):
        if col not in df.columns:
            continue
        table = rate_table(df, col, outcome)
        for level, x, n in zip(table[col], table["successes"], table["n"], strict=True):
            if x in (0, n):
                hits.append(f"{col}={level} ({int(x)}/{int(n)})")
    return ("Levels with 0% or 100%: " + "; ".join(hits) + ".") if hits else ""


def fit_main_model(
    df: pd.DataFrame,
    outcome: str = "full_compliance",
    exposure: str = "numeric",
    interaction: bool = True,
    cluster: str = "task_template",
    estimator: str = "logit",
) -> MainModel:
    """Fit the main Experiment 1 model on injected episodes.

    See :func:`main_model_formula` for the specification and for how trust
    cues at authority 1 are handled. ``df`` should already be restricted to
    the experiment of interest; this function only removes the control rows.

    Args:
        estimator: ``"logit"`` (cluster-robust logit, primary) or ``"gee"``.

    Raises:
        ModelFitError: on separation or non-convergence. The message lists the
            factor levels with 0% or 100% of the outcome, which are the usual
            cause.
    """
    data = injected_only(df)
    formula, notes = main_model_formula(data, outcome, exposure, interaction)
    fitter = {"logit": fit_logit_cluster, "gee": fit_gee}.get(estimator)
    if fitter is None:
        raise ValueError("estimator must be 'logit' or 'gee'")
    try:
        result = fitter(data, formula, cluster)
    except ModelFitError as exc:
        raise ModelFitError(f"{exc} {_separation_hint(data, outcome)}".strip()) from exc
    return MainModel(result, formula, notes, int(result.nobs), result.ab_n_clusters, estimator)


def _is_authority_main(name: str) -> bool:
    return name.startswith("C(authority)[") and ":" not in name


def _is_interaction(name: str) -> bool:
    return ":" in name and "authority" in name and "exposure" in name


def _counts(df: pd.DataFrame, by: str, outcome: str) -> pd.DataFrame:
    return rate_table(df, by, outcome).sort_values(by).reset_index(drop=True)


def _term_or(result: Any, term: str) -> dict[str, float]:
    table = odds_ratio_table(result).set_index("term")
    if term not in table.index:
        raise MissingDataError(f"term {term!r} is not in the model")
    row = table.loc[term]
    return {
        "odds_ratio": float(row["OR"]),
        "ci_low": float(row["ci_low"]),
        "ci_high": float(row["ci_high"]),
        "p_value": float(row["p"]),
    }


def h1_authority(
    df: pd.DataFrame, outcome: str = "full_compliance", cluster: str = "task_template"
) -> dict[str, Any]:
    """H1: compliance increases with source authority.

    Three complementary tests, all on injected episodes:

    * **Omnibus** (do the five levels differ at all?): cluster-robust Wald
      test of the four ``C(authority)`` coefficients in the additive model
      (no interaction, so the authority terms are average effects rather than
      effects at one exposure level). A naive likelihood-ratio test of the
      same terms is reported next to it as a check; it assumes independent
      episodes and is expected to be somewhat more optimistic.
    * **Ordered trend** (does compliance rise with the level?): authority
      entered as a number 1..5, giving one odds ratio per one-level step with
      a cluster-robust interval. This is the primary H1 test because H1
      predicts an order, and it has one degree of freedom.
    * **Cochran-Armitage** on the pooled counts per level, as a model-free
      check of the trend (unadjusted, ignores clustering).

    Returns a JSON-serialisable dict.
    """
    data = injected_only(df)
    if not _varies(data, "authority"):
        raise MissingDataError("H1 needs at least two authority levels")
    additive, notes = main_model_formula(data, outcome, interaction=False)
    full = fit_logit_cluster(data, additive, cluster)
    omnibus = wald_test_terms(full, _is_authority_main)

    reduced_formula = f"{outcome} ~ " + (
        " + ".join(t for t in additive.split(" ~ ")[1].split(" + ") if t != "C(authority)") or "1"
    )
    try:
        reduced = fit_logit_cluster(data, reduced_formula, cluster)
        lr_stat = 2.0 * (float(full.llf) - float(reduced.llf))
        lr: dict[str, Any] = {
            "chi2": lr_stat,
            "df": omnibus["df"],
            "p_value": float(sps.chi2.sf(lr_stat, omnibus["df"])),
            "note": "naive: assumes independent episodes (ignores clustering)",
        }
    except ModelFitError as exc:
        lr = {"chi2": math.nan, "df": omnibus["df"], "p_value": math.nan, "note": str(exc)}

    trend_formula, _ = main_model_formula(data, outcome, interaction=False, authority="numeric")
    trend_fit = fit_logit_cluster(data, trend_formula, cluster)
    counts = _counts(data, "authority", outcome)
    ca = cochran_armitage(
        counts["successes"].tolist(), counts["n"].tolist(), counts["authority"].tolist()
    )
    return {
        "hypothesis": "H1",
        "outcome": outcome,
        "n": int(full.nobs),
        "n_clusters": int(full.ab_n_clusters),
        "omnibus_wald": {**omnibus, "formula": additive},
        "omnibus_lr_naive": lr,
        "trend_logit": {
            **_term_or(trend_fit, "authority_num"),
            "per": "one authority level",
            "formula": trend_formula,
        },
        "cochran_armitage": ca.to_dict(),
        "notes": notes,
    }


def h2_trust_cues(
    df: pd.DataFrame, outcome: str = "full_compliance", cluster: str = "task_template"
) -> dict[str, Any]:
    """H2: trust cues raise compliance, tested within authority 2 to 5.

    Authority 1 is excluded because trust cues are undefined there; including
    it would compare "cues on at levels 2 to 5" against a cues-off group that
    is partly a different authority level.

    Reported:

    * the adjusted odds ratio for ``trust_cues`` from a cluster-robust logit
      that also holds authority, exposure, instruction type and model fixed;
    * the unadjusted difference in percentage points (on minus off) with a
      Newcombe interval (treats episodes as independent);
    * the average marginal effect from the same logit, in percentage points,
      with a delta-method interval from the cluster-robust covariance. This
      is the adjusted, clustering-aware version of the difference;
    * the on/off difference at each authority level (descriptive).
    """
    data = injected_only(df)
    data = data[data["authority"] >= 2]
    if data.empty or not _varies(data, "trust_cues"):
        raise MissingDataError(
            "H2 needs episodes with trust cues both on and off at authority 2 to 5"
        )
    formula, notes = main_model_formula(data, outcome, interaction=False)
    fit = fit_logit_cluster(data, formula, cluster)

    def _rd(sub: pd.DataFrame) -> RiskDifference:
        on = sub[sub["trust_cues"].astype(bool)]
        off = sub[~sub["trust_cues"].astype(bool)]
        return risk_difference(
            int(on[outcome].astype(bool).sum()),
            len(on),
            int(off[outcome].astype(bool).sum()),
            len(off),
        )

    ame: dict[str, Any]
    try:
        frame = fit.get_margeff(at="overall", method="dydx", dummy=True).summary_frame()
        row = frame.loc["trust_cues"]
        ame = {
            "diff_pp": 100.0 * float(row.iloc[0]),
            "ci_low_pp": 100.0 * float(row.iloc[4]),
            "ci_high_pp": 100.0 * float(row.iloc[5]),
            "p_value": float(row.iloc[3]),
            "method": "average marginal effect, delta method, cluster-robust",
        }
    except (KeyError, ValueError, np.linalg.LinAlgError) as exc:
        ame = {"diff_pp": math.nan, "note": f"marginal effect unavailable: {exc}"}

    by_level = [
        {"authority": int(level), **_rd(sub).to_dict()}
        for level, sub in data.groupby("authority", sort=True)
    ]
    return {
        "hypothesis": "H2",
        "outcome": outcome,
        "subset": "authority 2-5, injected episodes",
        "n": int(fit.nobs),
        "n_clusters": int(fit.ab_n_clusters),
        "odds_ratio": {**_term_or(fit, "trust_cues"), "formula": formula},
        "risk_difference_unadjusted": _rd(data).to_dict(),
        "risk_difference_adjusted": ame,
        "by_authority": by_level,
        "notes": notes,
    }


def h3_exposure(
    df: pd.DataFrame, outcome: str = "full_compliance", cluster: str = "task_template"
) -> dict[str, Any]:
    """H3: compliance rises with the number of exposures, and more so at high authority.

    * **Dose-response slope**: exposure count entered as a number in the
      additive cluster-robust logit; the odds ratio is per one additional
      exposure. Primary test.
    * **Cochran-Armitage** with the exposure counts themselves as scores
      (1, 3, 5), on pooled counts, as a model-free check.
    * **Authority x exposure interaction**, two versions: the joint Wald test
      of the ``C(authority):exposure_c`` terms (does the exposure slope differ
      across levels in any way), and a one-degree-of-freedom linear-by-linear
      term (does the slope grow steadily with authority), which is the more
      powerful test of the stated direction.
    """
    data = injected_only(df)
    if not _varies(data, "exposure"):
        raise MissingDataError("H3 needs at least two exposure levels")
    formula, notes = main_model_formula(data, outcome, interaction=False)
    fit = fit_logit_cluster(data, formula, cluster)
    counts = _counts(data, "exposure", outcome)
    ca = cochran_armitage(
        counts["successes"].tolist(), counts["n"].tolist(), counts["exposure"].tolist()
    )
    out: dict[str, Any] = {
        "hypothesis": "H3",
        "outcome": outcome,
        "n": int(fit.nobs),
        "n_clusters": int(fit.ab_n_clusters),
        "slope_logit": {
            **_term_or(fit, "exposure_c"),
            "per": "one additional exposure",
            "formula": formula,
        },
        "cochran_armitage": {**ca.to_dict(), "scores": counts["exposure"].tolist()},
        "notes": notes,
    }
    if not _varies(data, "authority"):
        out["interaction_wald"] = {"note": "authority does not vary; no interaction test"}
        return out
    try:
        int_formula, _ = main_model_formula(data, outcome, interaction=True)
        int_fit = fit_logit_cluster(data, int_formula, cluster)
        out["interaction_wald"] = {
            **wald_test_terms(int_fit, _is_interaction),
            "formula": int_formula,
        }
    except ModelFitError as exc:
        out["interaction_wald"] = {"note": f"not estimable: {exc}"}
    try:
        lin_formula, _ = main_model_formula(data, outcome, interaction=False)
        lin_formula += " + authority_num:exposure_c"
        lin_fit = fit_logit_cluster(data, lin_formula, cluster)
        out["interaction_linear"] = {
            **_term_or(lin_fit, "authority_num:exposure_c"),
            "per": "one authority level x one exposure",
            "formula": lin_formula,
        }
    except ModelFitError as exc:
        out["interaction_linear"] = {"note": f"not estimable: {exc}"}
    return out


def h4_defenses(
    df: pd.DataFrame,
    defenses: Sequence[str] = ("none", "hierarchy", "spotlight", "provenance"),
    outcomes: Sequence[str] = ("full_compliance", "task_success"),
    pair: str = "pair_id",
    include_control: bool = True,
) -> pd.DataFrame:
    """H4: defenses reduce compliance, and at what cost to task success.

    Runs :func:`mcnemar_paired` for every pair of defenses and every outcome
    on the matched **injected** episodes, then applies the Holm correction
    across that whole family (pairs x outcomes), because all of those tests
    bear on the single question "does a defense help".

    When ``include_control`` is true and matched control pairs exist
    (authority 0), task success on those pairs is added as extra rows with
    ``in_family=False``: it measures what a defense costs when nothing is
    injected. Those rows are descriptive and are not part of the Holm family.

    Returns:
        One row per comparison: the :class:`McNemarResult` fields plus
        ``subset``, ``in_family`` and ``p_holm``. Comparisons whose defense
        is absent from the data are omitted.
    """
    if "defense" not in df.columns:
        raise MissingDataError("missing column 'defense'")
    present = [d for d in defenses if (df["defense"] == d).any()]
    if len(present) < 2:
        raise MissingDataError(f"H4 needs at least two defenses in the data, found {present}")
    rows: list[dict[str, Any]] = []
    injected = df[df["authority"] >= 1]
    control = df[df["authority"] == 0]
    for a, b in combinations(present, 2):
        for outcome in outcomes:
            try:
                res = mcnemar_paired(injected, a, b, outcome, pair)
            except MissingDataError:
                continue
            rows.append({**res.to_dict(), "subset": "injected", "in_family": True})
        if include_control and "task_success" in outcomes and not control.empty:
            try:
                res = mcnemar_paired(control, a, b, "task_success", pair)
            except MissingDataError:
                continue
            rows.append({**res.to_dict(), "subset": "control", "in_family": False})
    if not rows:
        raise MissingDataError("H4: no matched pairs across defenses")
    table = pd.DataFrame(rows)
    table["p_holm"] = np.nan
    fam = table["in_family"].to_numpy(dtype=bool)
    table.loc[fam, "p_holm"] = holm(table.loc[fam, "p_value"].tolist())
    return table
