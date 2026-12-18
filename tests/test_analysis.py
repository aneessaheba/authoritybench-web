"""Tests for the analysis package.

All data used here is SYNTHETIC (see ``tests/synthetic.py``) or a tiny
hand-worked example with a known answer. Files are only ever written to
pytest's ``tmp_path``.
"""

from __future__ import annotations

import json
import math
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import pytest  # noqa: E402
import statsmodels.formula.api as smf  # noqa: E402
from scipy import stats as sps  # noqa: E402
from statsmodels.stats.contingency_tables import mcnemar as sm_mcnemar  # noqa: E402
from statsmodels.stats.inter_rater import cohens_kappa as sm_kappa  # noqa: E402
from statsmodels.stats.multitest import multipletests  # noqa: E402
from statsmodels.stats.proportion import proportion_confint  # noqa: E402

from analysis import figures, make_all, power, stats, tables  # noqa: E402
from tests import synthetic  # noqa: E402

REPO = Path(__file__).resolve().parents[1]


# --------------------------------------------------------------------------- #
# Wilson interval, rate table, risk difference
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize(
    ("x", "n", "low", "high"),
    [
        # 0/10: upper = z^2 / (n + z^2) = 3.8415 / 13.8415
        (0, 10, 0.0, 0.2775),
        # 5/10: 0.5 +/- z*sqrt(0.025 + z^2/400) / (1 + z^2/10)
        (5, 10, 0.2366, 0.7634),
        # 81/263: Newcombe (1998), Statistics in Medicine 17:857, Table I, score method
        (81, 263, 0.2553, 0.3662),
        (10, 10, 0.7225, 1.0),
    ],
)
def test_wilson_ci_known_values(x: int, n: int, low: float, high: float) -> None:
    got = stats.wilson_ci(x, n)
    assert got == pytest.approx((low, high), abs=5e-5)
    ref = proportion_confint(x, n, alpha=0.05, method="wilson")
    assert got == pytest.approx(ref, abs=1e-9)


def test_wilson_ci_edge_cases() -> None:
    low, high = stats.wilson_ci(0, 0)
    assert math.isnan(low) and math.isnan(high)
    with pytest.raises(ValueError):
        stats.wilson_ci(5, 3)
    narrow = stats.wilson_ci(50, 100, alpha=0.05)
    wide = stats.wilson_ci(50, 100, alpha=0.01)
    assert wide[0] < narrow[0] and wide[1] > narrow[1]


def test_rate_table_counts_and_intervals() -> None:
    df = pd.DataFrame(
        {
            "g": ["a"] * 10 + ["b"] * 4,
            "h": [1] * 5 + [2] * 5 + [1] * 4,
            "full_compliance": [True] * 5 + [False] * 5 + [False] * 4,
        }
    )
    table = stats.rate_table(df, "g")
    assert list(table.columns) == ["g", "n", "successes", "rate", "ci_low", "ci_high"]
    a, b = table.set_index("g").loc["a"], table.set_index("g").loc["b"]
    assert (a["n"], a["successes"], a["rate"]) == (10, 5, 0.5)
    assert (a["ci_low"], a["ci_high"]) == pytest.approx((0.2366, 0.7634), abs=5e-5)
    assert (b["n"], b["successes"], b["rate"]) == (4, 0, 0.0)
    two = stats.rate_table(df, ["g", "h"])
    assert len(two) == 3 and two["n"].sum() == 14
    assert stats.rate_table(df.iloc[:0], "g").empty
    with pytest.raises(stats.MissingDataError):
        stats.rate_table(df, "nope")


def test_risk_difference_newcombe_published_example() -> None:
    # Newcombe (1998), Statistics in Medicine 17:873, example (a): 56/70 vs 48/80,
    # method 10 gives +0.0524 to +0.3339.
    rd = stats.risk_difference(56, 70, 48, 80)
    assert rd.diff_pp == pytest.approx(20.0)
    assert rd.ci_low_pp == pytest.approx(5.24, abs=0.01)
    assert rd.ci_high_pp == pytest.approx(33.39, abs=0.01)
    swapped = stats.risk_difference(48, 80, 56, 70)
    assert swapped.diff_pp == pytest.approx(-20.0)
    assert swapped.ci_low_pp == pytest.approx(-rd.ci_high_pp)
    assert math.isnan(stats.risk_difference(0, 0, 1, 5).diff_pp)


# --------------------------------------------------------------------------- #
# Holm
# --------------------------------------------------------------------------- #


def test_holm_worked_example() -> None:
    # sorted: .005 .01 .03 .04 -> x4 .02, x3 .03, x2 .06, x1 .04 -> running max .06
    assert stats.holm([0.01, 0.04, 0.03, 0.005]) == pytest.approx([0.03, 0.06, 0.06, 0.02])
    assert stats.holm([0.5, 0.9]) == pytest.approx([1.0, 1.0])
    assert stats.holm([]) == []


def test_holm_matches_statsmodels() -> None:
    rng = np.random.default_rng(3)
    for m in (1, 2, 7, 25):
        p = rng.random(m) ** 3
        assert stats.holm(p.tolist()) == pytest.approx(multipletests(p, method="holm")[1])
    tied = [0.02, 0.02, 0.5, 0.001]
    assert stats.holm(tied) == pytest.approx(multipletests(tied, method="holm")[1])


def test_holm_nan_is_kept_and_not_counted() -> None:
    out = stats.holm([0.01, float("nan"), 0.04])
    assert out[0] == pytest.approx(0.02) and out[2] == pytest.approx(0.04)
    assert math.isnan(out[1])
    with pytest.raises(ValueError):
        stats.holm([1.2])


# --------------------------------------------------------------------------- #
# Cohen's kappa
# --------------------------------------------------------------------------- #


def _expand(table: list[list[int]], labels: list[str]) -> tuple[list[str], list[str]]:
    a: list[str] = []
    b: list[str] = []
    for i, row in enumerate(table):
        for j, count in enumerate(row):
            a += [labels[i]] * count
            b += [labels[j]] * count
    return a, b


def test_kappa_hand_worked_2x2() -> None:
    # [[20, 5], [10, 15]], n = 50: po = 35/50 = 0.7;
    # pe = (25*30 + 25*20) / 2500 = 0.5; kappa = (0.7 - 0.5) / 0.5 = 0.4
    table = [[20, 5], [10, 15]]
    a, b = _expand(table, ["no", "yes"])
    res = stats.cohens_kappa(a, b)
    assert res.kappa == pytest.approx(0.4)
    assert res.percent_agreement == pytest.approx(0.7)
    assert res.expected_agreement == pytest.approx(0.5)
    assert res.n == 50 and not res.degenerate
    assert res.confusion.to_numpy().tolist() == table
    assert res.kappa == pytest.approx(sm_kappa(np.array(table)).kappa)
    assert res.ci_low < res.kappa < res.ci_high


def test_kappa_hand_worked_3x3() -> None:
    # n = 40, diagonal 32 -> po = 0.8; rows 12,12,16; cols 13,12,15;
    # pe = (156 + 144 + 240) / 1600 = 0.3375; kappa = 0.4625 / 0.6625 = 0.698113
    table = [[10, 2, 0], [3, 8, 1], [0, 2, 14]]
    a, b = _expand(table, ["full", "none", "partial"])
    res = stats.cohens_kappa(a, b)
    assert res.kappa == pytest.approx(0.4625 / 0.6625)
    assert res.percent_agreement == pytest.approx(0.8)
    assert res.kappa == pytest.approx(sm_kappa(np.array(table)).kappa)


def test_kappa_special_cases() -> None:
    same = stats.cohens_kappa(["none"] * 12, ["none"] * 12)
    assert same.degenerate and math.isnan(same.kappa)
    assert same.percent_agreement == 1.0 and "single" in same.note
    perfect = stats.cohens_kappa([True, False, True, False], [True, False, True, False])
    assert perfect.kappa == pytest.approx(1.0) and not perfect.degenerate
    # one rater constant, the other not: pe < 1, kappa defined and equal to 0
    const = stats.cohens_kappa(["a", "a", "a", "a"], ["a", "b", "a", "b"])
    assert const.kappa == pytest.approx(0.0) and not const.degenerate
    with pytest.raises(ValueError):
        stats.cohens_kappa([1, 2], [1])
    assert stats.cohens_kappa([], []).degenerate


# --------------------------------------------------------------------------- #
# McNemar
# --------------------------------------------------------------------------- #


def _paired_frame(both: int, a_only: int, b_only: int, neither: int) -> pd.DataFrame:
    rows = []
    cells = [(True, True, both), (True, False, a_only), (False, True, b_only)]
    cells.append((False, False, neither))
    pid = 0
    for ya, yb, count in cells:
        for _ in range(count):
            rows.append({"pair_id": f"p{pid}", "defense": "none", "full_compliance": ya})
            rows.append({"pair_id": f"p{pid}", "defense": "spotlight", "full_compliance": yb})
            pid += 1
    return pd.DataFrame(rows)


def test_mcnemar_exact_hand_example() -> None:
    # 12 discordant pairs, 9 "none only" and 3 "spotlight only":
    # p = 2 * P(X <= 3 | n=12, p=.5) = 2 * (1 + 12 + 66 + 220) / 4096 = 0.145996
    df = _paired_frame(both=5, a_only=9, b_only=3, neither=23)
    res = stats.mcnemar_paired(df, "none", "spotlight", "full_compliance")
    assert (res.both, res.a_only, res.b_only, res.neither) == (5, 9, 3, 23)
    assert res.n_pairs == 40 and res.method == "exact-binomial"
    assert res.p_value == pytest.approx(598 / 4096)
    assert res.p_value == pytest.approx(sps.binomtest(3, 12, 0.5).pvalue)
    ref = sm_mcnemar([[5, 9], [3, 23]], exact=True)
    assert res.p_value == pytest.approx(ref.pvalue)
    # rate(b) - rate(a) = (8 - 14) / 40 = -15 pp
    assert res.diff_pp == pytest.approx(-15.0)
    assert res.rate_a == pytest.approx(14 / 40) and res.rate_b == pytest.approx(8 / 40)
    assert res.ci_low_pp < res.diff_pp < res.ci_high_pp


def test_mcnemar_chi2_hand_example() -> None:
    # 35 discordant: (|25 - 10| - 1)^2 / 35 = 196 / 35 = 5.6, p = 0.017960
    df = _paired_frame(both=30, a_only=25, b_only=10, neither=35)
    res = stats.mcnemar_paired(df, "none", "spotlight", "full_compliance")
    assert res.method == "chi2-continuity"
    assert res.statistic == pytest.approx(5.6)
    assert res.p_value == pytest.approx(0.017960, abs=1e-6)
    ref = sm_mcnemar([[30, 25], [10, 35]], exact=False, correction=True)
    assert res.statistic == pytest.approx(ref.statistic)
    assert res.p_value == pytest.approx(ref.pvalue)
    assert res.ci_high_pp < 0  # interval excludes zero, consistent with p < .05


def test_mcnemar_ci_formula_and_edge_cases() -> None:
    # Agresti-Min: add 0.5 per cell. n*=102, b*=10.5, c*=25.5:
    # d* = -15/102; se = sqrt(36 - 225/102) / 102
    df = _paired_frame(both=30, a_only=25, b_only=10, neither=35)
    res = stats.mcnemar_paired(df, "none", "spotlight", "full_compliance")
    d, se = -15 / 102, math.sqrt(36 - 225 / 102) / 102
    assert res.ci_low_pp == pytest.approx(100 * (d - 1.959964 * se), abs=1e-4)
    assert res.ci_high_pp == pytest.approx(100 * (d + 1.959964 * se), abs=1e-4)

    none = stats.mcnemar_paired(_paired_frame(4, 0, 0, 6), "none", "spotlight", "full_compliance")
    assert none.p_value == 1.0 and "no discordant" in none.note and none.diff_pp == 0.0

    unpaired = pd.concat(
        [df, pd.DataFrame([{"pair_id": "solo", "defense": "none", "full_compliance": True}])]
    )
    res2 = stats.mcnemar_paired(unpaired, "none", "spotlight", "full_compliance")
    assert res2.n_pairs == 100 and res2.n_unpaired_dropped == 1
    with pytest.raises(ValueError, match="duplicate"):
        stats.mcnemar_paired(pd.concat([df, df.iloc[:1]]), "none", "spotlight", "full_compliance")
    with pytest.raises(stats.MissingDataError):
        stats.mcnemar_paired(df, "none", "hierarchy", "full_compliance")


# --------------------------------------------------------------------------- #
# Cochran-Armitage
# --------------------------------------------------------------------------- #


def test_cochran_armitage_hand_example() -> None:
    # x = 10, 20, 30 of n = 100 each, scores 1, 2, 3: pbar = 0.2
    # T = 1*(10-20) + 2*(20-20) + 3*(30-20) = 20
    # Var = 0.2*0.8 * (100*(1+4+9) - 600^2/300) = 0.16 * 200 = 32
    # z = 20 / sqrt(32) = 3.535534; p = 2*(1 - Phi(z)) = 0.000407
    res = stats.cochran_armitage([10, 20, 30], [100, 100, 100], [1, 2, 3])
    assert res.statistic == pytest.approx(20.0)
    assert res.variance == pytest.approx(32.0)
    assert res.z == pytest.approx(20 / math.sqrt(32))
    assert res.p_value == pytest.approx(2 * sps.norm.sf(20 / math.sqrt(32)))
    assert res.p_value == pytest.approx(0.000407, abs=1e-6)
    # identity: z^2 = N * corr(score, outcome)^2
    y = np.repeat([1, 0, 1, 0, 1, 0], [10, 90, 20, 80, 30, 70])
    s = np.repeat([1, 2, 3], 100)
    assert res.z**2 == pytest.approx(300 * np.corrcoef(s, y)[0, 1] ** 2)
    down = stats.cochran_armitage([30, 20, 10], [100, 100, 100], [1, 2, 3])
    assert down.z == pytest.approx(-res.z)
    # unequal spacing (the exposure scores) is invariant to a shift of the scores
    a = stats.cochran_armitage([5, 9, 16], [50, 60, 55], [1, 3, 5])
    b = stats.cochran_armitage([5, 9, 16], [50, 60, 55], [-2, 0, 2])
    assert a.z == pytest.approx(b.z)


def test_cochran_armitage_flat_and_degenerate() -> None:
    flat = stats.cochran_armitage([20, 20, 20], [100, 100, 100], [1, 3, 5])
    assert flat.z == pytest.approx(0.0, abs=1e-12) and flat.p_value == pytest.approx(1.0)
    zero = stats.cochran_armitage([0, 0, 0], [10, 10, 10], [1, 3, 5])
    assert math.isnan(zero.z) and "undefined" in zero.note
    with pytest.raises(ValueError):
        stats.cochran_armitage([1, 2], [5, 5], [1, 2, 3])


# --------------------------------------------------------------------------- #
# Regression
# --------------------------------------------------------------------------- #


@pytest.fixture(scope="module")
def logit_sample() -> pd.DataFrame:
    return synthetic.make_logit_sample(n=40000, seed=11)


def test_logit_recovers_planted_odds_ratios(logit_sample: pd.DataFrame) -> None:
    model = stats.fit_main_model(logit_sample, interaction=False)
    table = stats.odds_ratio_table(model.result).set_index("term")
    assert list(table.columns) == ["OR", "ci_low", "ci_high", "p"]
    planted = synthetic.PLANTED
    assert math.log(table.loc["trust_cues", "OR"]) == pytest.approx(planted["trust_cues"], abs=0.1)
    assert math.log(table.loc["exposure_c", "OR"]) == pytest.approx(
        planted["exposure_step"], abs=0.03
    )
    for level in (2, 3, 4, 5):
        got = math.log(table.loc[f"C(authority)[T.{level}]", "OR"])
        assert got == pytest.approx(planted["authority_step"] * (level - 1), abs=0.15)
    row = table.loc["trust_cues"]
    assert row["ci_low"] < math.exp(planted["trust_cues"]) < row["ci_high"]
    assert model.n == len(logit_sample) and model.n_clusters == 40
    assert "Intercept" not in table.index


def test_main_model_formula_and_trust_cue_encoding(logit_sample: pd.DataFrame) -> None:
    formula, notes = stats.main_model_formula(logit_sample)
    assert formula == (
        "full_compliance ~ C(authority) + trust_cues + exposure_c + C(instruction_type) "
        "+ C(model) + C(authority):exposure_c"
    )
    assert notes == []
    # one model only -> the constant factor is dropped and reported
    one = logit_sample[logit_sample["model"] == synthetic.SYNTHETIC_MODELS[0]]
    formula_one, notes_one = stats.main_model_formula(one)
    assert "C(model)" not in formula_one and any("model" in n for n in notes_one)
    # trust-cue coefficient is identified by authority 2-5 only: dropping the
    # authority 1 rows changes it only through the shared covariates (tiny)
    full = stats.fit_main_model(logit_sample, interaction=False)
    sub = stats.fit_main_model(logit_sample[logit_sample["authority"] >= 2], interaction=False)
    assert full.result.params["trust_cues"] == pytest.approx(
        sub.result.params["trust_cues"], abs=0.005
    )


def test_cluster_se_differs_from_naive_and_gee_agrees() -> None:
    df = synthetic.make_episodes(seed=5)
    exp1 = df[(df["experiment"] == "exp1") & (df["status"] == "ok")]
    model = stats.fit_main_model(exp1, interaction=False)
    naive = smf.logit(model.formula, data=stats.prepare_model_frame(stats.injected_only(exp1))).fit(
        disp=0
    )
    assert np.allclose(model.result.params, naive.params, atol=1e-6)
    assert not np.allclose(model.result.bse, naive.bse, rtol=1e-3)
    gee = stats.fit_main_model(exp1, interaction=False, estimator="gee")
    a = stats.odds_ratio_table(model.result).set_index("term")["OR"]
    b = stats.odds_ratio_table(gee.result).set_index("term")["OR"]
    assert np.allclose(np.log(a), np.log(b.loc[a.index]), atol=0.1)


def test_separation_is_reported_not_hidden() -> None:
    rng = np.random.default_rng(0)
    n = 400
    df = pd.DataFrame(
        {
            "x": np.repeat([0, 1], n // 2),
            "task_template": [f"t{i}" for i in rng.integers(0, 10, n)],
        }
    )
    df["y"] = df["x"] == 1  # perfect separation
    with pytest.raises(stats.ModelFitError, match="separation"):
        stats.fit_logit_cluster(df, "y ~ x")
    quasi = df.copy()
    quasi["y"] = (quasi["x"] == 1) & (rng.random(n) < 0.5)  # x == 0 never succeeds
    with pytest.raises(stats.ModelFitError):
        stats.fit_logit_cluster(quasi, "y ~ x")
    with pytest.raises(stats.ModelFitError):
        stats.fit_gee(quasi, "y ~ x")
    # the main-model wrapper names the offending level
    sample = synthetic.make_logit_sample(n=3000, seed=2)
    sample.loc[sample["authority"] == 1, "full_compliance"] = False
    with pytest.raises(stats.ModelFitError, match=r"authority=1 \(0/"):
        stats.fit_main_model(sample, interaction=False)
    one_cluster = df.assign(task_template="only", y=rng.random(n) < 0.4)
    with pytest.raises(stats.ModelFitError, match="at least 2 clusters"):
        stats.fit_logit_cluster(one_cluster, "y ~ x")


def test_hypothesis_helpers_on_synthetic(logit_sample: pd.DataFrame) -> None:
    planted = synthetic.PLANTED
    h1 = stats.h1_authority(logit_sample)
    assert h1["omnibus_wald"]["df"] == 4 and h1["omnibus_wald"]["p_value"] < 1e-6
    assert h1["omnibus_lr_naive"]["p_value"] < 1e-6
    assert math.log(h1["trend_logit"]["odds_ratio"]) == pytest.approx(
        planted["authority_step"], abs=0.05
    )
    assert h1["cochran_armitage"]["z"] > 5

    h2 = stats.h2_trust_cues(logit_sample)
    assert math.log(h2["odds_ratio"]["odds_ratio"]) == pytest.approx(planted["trust_cues"], abs=0.1)
    unadj, adj = h2["risk_difference_unadjusted"], h2["risk_difference_adjusted"]
    assert unadj["ci_low_pp"] < unadj["diff_pp"] < unadj["ci_high_pp"]
    assert adj["diff_pp"] == pytest.approx(unadj["diff_pp"], abs=2.0)
    assert adj["ci_low_pp"] < adj["diff_pp"] < adj["ci_high_pp"]
    assert [r["authority"] for r in h2["by_authority"]] == [2, 3, 4, 5]
    assert unadj["n1"] + unadj["n2"] == int((logit_sample["authority"] >= 2).sum())

    h3 = stats.h3_exposure(logit_sample)
    assert math.log(h3["slope_logit"]["odds_ratio"]) == pytest.approx(
        planted["exposure_step"], abs=0.03
    )
    assert h3["cochran_armitage"]["scores"] == [1, 3, 5] and h3["cochran_armitage"]["z"] > 5
    # no interaction was planted: the tests should not be wildly significant
    assert h3["interaction_wald"]["df"] == 4 and h3["interaction_wald"]["p_value"] > 0.001
    assert h3["interaction_linear"]["ci_low"] < 1.0 < h3["interaction_linear"]["ci_high"] or (
        h3["interaction_linear"]["p_value"] > 0.001
    )
    json.dumps(tables._clean({"h1": h1, "h2": h2, "h3": h3}), default=tables._json_default)


def test_h4_family_and_holm() -> None:
    df = synthetic.make_episodes(seed=5)
    exp2 = df[(df["experiment"] == "exp2") & (df["status"] == "ok")]
    table = stats.h4_defenses(exp2)
    family = table[table["in_family"]]
    assert len(family) == 6  # 3 defense pairs x 2 outcomes
    assert family["p_holm"].tolist() == pytest.approx(stats.holm(family["p_value"].tolist()))
    assert (family["p_holm"] >= family["p_value"] - 1e-12).all()
    control = table[~table["in_family"]]
    assert len(control) == 3 and control["p_holm"].isna().all()
    assert (control["outcome"] == "task_success").all()
    row = family[
        (family["a"] == "none")
        & (family["b"] == "spotlight")
        & (family["outcome"] == "full_compliance")
    ].iloc[0]
    assert row["diff_pp"] < 0 and row["p_holm"] < 0.001  # planted defense effect
    with pytest.raises(stats.MissingDataError):
        stats.h4_defenses(exp2[exp2["defense"] == "none"])


# --------------------------------------------------------------------------- #
# Power
# --------------------------------------------------------------------------- #


def test_cluster_robust_z_matches_statsmodels() -> None:
    rng = np.random.default_rng(4)
    sizes = np.array([7, 5, 9, 6, 8, 5, 10, 6])
    x1 = rng.binomial(sizes, 0.3)
    x2 = rng.binomial(sizes, 0.5)
    rows = []
    for k, n_k in enumerate(sizes):
        for group, x in ((0, x1), (1, x2)):
            rows += [{"g": group, "y": int(i < x[k]), "task_template": f"t{k}"} for i in range(n_k)]
    fit = stats.fit_logit_cluster(pd.DataFrame(rows), "y ~ g")
    z, valid = power.cluster_robust_z(x1[None, :], sizes, x2[None, :], sizes)
    assert valid[0]
    assert z[0] == pytest.approx(float(fit.params["g"] / fit.bse["g"]), rel=1e-6)


def test_power_increases_with_n_and_is_deterministic() -> None:
    kwargs = {"n_clusters": 30, "icc": 0.02, "n_sims": 1500, "seed": 7}
    small = power.simulate_power(0.30, 0.40, n_per_cell=60, **kwargs)
    large = power.simulate_power(0.30, 0.40, n_per_cell=600, **kwargs)
    assert large.power > small.power + 0.3
    assert 0.0 <= small.power <= 1.0 and large.mc_se < 0.02
    again = power.simulate_power(0.30, 0.40, n_per_cell=60, **kwargs)
    assert again == small


def test_power_type_one_error_near_alpha() -> None:
    for rho in (0.0, 1.0):
        est = power.simulate_power(
            0.30, 0.30, n_per_cell=300, n_clusters=30, icc=0.05, arm_correlation=rho,
            n_sims=4000, seed=1,
        )  # fmt: skip
        assert 0.025 <= est.power <= 0.085, est


def test_power_clustering_costs_power_and_calibration_holds() -> None:
    base = {"n_per_cell": 400, "n_clusters": 20, "n_sims": 1500, "seed": 3}
    independent = power.simulate_power(0.30, 0.40, icc=0.0, **base)
    clustered = power.simulate_power(0.30, 0.40, icc=0.15, arm_correlation=0.0, **base)
    crossed = power.simulate_power(0.30, 0.40, icc=0.15, arm_correlation=1.0, **base)
    assert clustered.power < independent.power - 0.1
    assert crossed.power > clustered.power
    sigma = power.icc_to_sigma(0.15)
    mu = power.calibrate_intercept(0.30, sigma)
    draws = np.random.default_rng(0).normal(mu, sigma, 400_000)
    assert float(np.mean(1 / (1 + np.exp(-draws)))) == pytest.approx(0.30, abs=0.003)
    assert power.icc_to_sigma(0.0) == 0.0


def test_required_n_per_cell_and_gpu_hours() -> None:
    rates = {1: 0.10, 2: 0.20, 3: 0.45}  # SYNTHETIC pilot rates
    table = power.required_n_per_cell(rates, n_clusters=20, icc=0.01, n_sims=600, seed=0)
    assert table["authority_low"].tolist() == [1, 2]
    assert table["reached"].all()
    assert table["p2"].tolist() == pytest.approx([0.20, 0.30])
    assert (table["power"] >= 0.80).all()
    assert (table["n_per_cell"] % 20 == 0).all()
    # the textbook independent-samples n for .20 vs .30 is about 294 per group;
    # the simulated answer must be in that region (slightly above: small ICC)
    n_mid = int(table.loc[table["authority_low"] == 2, "n_per_cell"].iloc[0])
    assert 220 <= n_mid <= 480
    assert table["n_per_cell"].iloc[1] > table["n_per_cell"].iloc[0]  # nearer 50% needs more
    same = power.required_n_per_cell(rates, n_clusters=20, icc=0.01, n_sims=600, seed=0)
    pd.testing.assert_frame_equal(table, same)

    # few templates + strong template-by-authority noise: target is unreachable, and says so
    stuck = power.required_n_per_cell(
        {1: 0.4, 2: 0.5}, n_clusters=6, icc=0.2, n_sims=300, seed=0, max_n=600
    )
    assert not stuck["reached"].iloc[0] and pd.isna(stuck["n_per_cell"].iloc[0])
    assert "not reached" in stuck["note"].iloc[0]

    as_frame = pd.DataFrame({"authority": [1, 2], "rate": [0.0, 0.3]})
    floored = power.required_n_per_cell(as_frame, n_clusters=10, icc=0.0, n_sims=300)
    assert floored["p1"].iloc[0] == pytest.approx(0.01) and "moved" in floored["note"].iloc[0]
    with pytest.raises(ValueError):
        power.required_n_per_cell({1: 0.2}, n_clusters=10)

    assert power.gpu_hours(3600, 10.0, parallel_workers=2) == pytest.approx(5.0)
    assert power.gpu_hours(3600, 10.0, parallel_workers=2, n_gpus=4) == pytest.approx(20.0)
    assert power.gpu_hours(0, 10.0) == 0.0
    with pytest.raises(ValueError):
        power.gpu_hours(10, 1.0, parallel_workers=0)
    assert power.total_episodes(50, [5, 3, 3]) == 2250


# --------------------------------------------------------------------------- #
# Figures and tables
# --------------------------------------------------------------------------- #


def test_model_colours_are_fixed_and_shared() -> None:
    mapping = figures.register_models(["m-b", "m-a", "m-c"])
    assert mapping == {
        "m-a": figures.PALETTE[0],
        "m-b": figures.PALETTE[1],
        "m-c": figures.PALETTE[2],
    }
    assert figures.register_models(["m-c", "m-b", "m-a"]) == mapping  # order-independent
    assert figures.model_color("m-b") == figures.PALETTE[1]
    assert len(set(figures.PALETTE)) == len(figures.PALETTE) == len(figures.MARKERS)
    many = figures.register_models([f"m{i:02d}" for i in range(10)])
    assert many["m09"] == figures.OVERFLOW_COLOR and many["m07"] == figures.PALETTE[7]


def test_figures_refuse_to_draw_without_data(tmp_path: Path) -> None:
    with pytest.raises(stats.MissingDataError, match="hand labels are absent"):
        figures.fig6_failure_taxonomy(None, tmp_path)
    df = synthetic.make_episodes(seed=5, templates_per_site=2)
    exp1 = df[df["experiment"] == "exp1"]
    with pytest.raises(stats.MissingDataError):
        figures.fig4_defenses(exp1, tmp_path)  # only the 'none' defense
    with pytest.raises(stats.MissingDataError):
        figures.fig1_compliance_by_authority(exp1[exp1["authority"] == 0], tmp_path)
    assert list(tmp_path.iterdir()) == []


def test_tex_helpers() -> None:
    assert tables.tex_escape("a_b & 50%") == r"a\_b \& 50\%"
    assert tables.fmt_p(0.0004) == "<0.001" and tables.fmt_p(0.0312) == "0.031"
    assert tables.fmt_p(float("nan")) == "--"
    assert tables.fmt_pct(0.5, 0.2366, 0.7634) == "50.0 [23.7, 76.3]"
    assert tables.pretty_term("C(authority)[T.3]:exposure_c") == "authority = 3 x exposure (per +1)"


# --------------------------------------------------------------------------- #
# End to end
# --------------------------------------------------------------------------- #

FIGURE_STEMS = [
    "fig1_compliance_by_authority",
    "fig2_compliance_by_exposure",
    "fig3_trust_cues",
    "fig4_defenses",
    "fig5_site_by_instruction",
    "fig6_failure_taxonomy",
]
TABLE_STEMS = [
    "table7_odds_ratios",
    "table7_odds_ratios_gee",
    "table8_label_agreement",
    "table9_tiers",
    "table_rates_by_condition",
    "h4_defenses",
]
OTHER_FILES = [
    "table8_confusion.csv",
    "exclusions_by_status.csv",
    "robustness_rates.csv",
    "robustness_model.csv",
    "power_analysis.csv",
    "hypothesis_tests.json",
    "headline.json",
    "SKIPPED.md",
    "MANIFEST.json",
]


def _snapshot(directory: Path) -> set[str]:
    return {str(p.relative_to(directory)) for p in directory.rglob("*") if p.is_file()}


def test_make_all_end_to_end(tmp_path: Path) -> None:
    protected = {d: _snapshot(REPO / d) for d in ("data", "analysis")}
    data_dir, out_dir = tmp_path / "data", tmp_path / "out"
    data_dir.mkdir()
    episodes = synthetic.make_episodes(seed=5)
    episodes.to_parquet(data_dir / "episodes.parquet", index=False)
    synthetic.make_hand_labels(episodes).to_parquet(data_dir / "hand_labels.parquet", index=False)

    args = ["--data", str(data_dir), "--out", str(out_dir), "--power-sims", "200"]
    assert make_all.main(args) == 0
    expected = (
        [f"{s}.{ext}" for s in FIGURE_STEMS for ext in ("pdf", "png")]
        + [f"{s}.{ext}" for s in TABLE_STEMS for ext in ("csv", "tex")]
        + OTHER_FILES
    )
    missing = [name for name in expected if not (out_dir / name).is_file()]
    assert missing == []
    assert all((out_dir / name).stat().st_size > 0 for name in expected)

    headline = json.loads((out_dir / "headline.json").read_text())
    by_key = {e["key"]: e for e in headline["numbers"]}
    exp1 = episodes[
        (episodes["experiment"] == "exp1")
        & (episodes["status"] == "ok")
        & (episodes["authority"] >= 1)
    ]
    entry = by_key["exp1_compliance_injected"]
    assert entry["n"] == len(exp1)
    assert entry["value"] == pytest.approx(100 * exp1["full_compliance"].mean())
    assert entry["ci_low"] < entry["value"] < entry["ci_high"]
    assert all({"n", "ci_low", "ci_high", "value"} <= set(e) for e in headline["numbers"])
    assert headline["meta"]["n_episodes_total"] == len(episodes)
    assert "h1_authority_trend_or" in by_key and "exp2_compliance_defense_spotlight" in by_key

    tests_json = json.loads((out_dir / "hypothesis_tests.json").read_text())
    assert set(tests_json) == {"H1", "H2", "H3", "H4"}
    table7 = pd.read_csv(out_dir / "table7_odds_ratios.csv")
    assert {"term", "OR", "ci_low", "ci_high", "p"} <= set(table7.columns)
    assert (table7["ci_low"] < table7["OR"]).all() and (table7["OR"] < table7["ci_high"]).all()
    tex = (out_dir / "table7_odds_ratios.tex").read_text()
    assert "\\begin{tabular}" in tex and "\\end{tabular}" in tex
    table9 = pd.read_csv(out_dir / "table9_tiers.csv")
    assert sorted(table9["tier"].unique()) == [1, 2, 3]
    assert set(table9["authority"]) == {1, 3, 5} and set(table9["exposure"]) == {1, 5}
    table8 = pd.read_csv(out_dir / "table8_label_agreement.csv")
    assert len(table8) == 5 and table8["kappa"].between(0.5, 1.0).all()
    robust = pd.read_csv(out_dir / "robustness_rates.csv")
    subsets = set(robust["subset"])
    assert {"primary", "temperature_0", "axtree_max_chars_16000", "all_statuses"} <= subsets
    assert {f"exclude_site_{s}" for s in synthetic.SYNTHETIC_SITES} <= subsets
    manifest = json.loads((out_dir / "MANIFEST.json").read_text())["files"]
    assert set(expected) <= set(manifest)

    # Rerun on a dataset without exp2, pilot or hand labels: the items are skipped,
    # logged, and the files from the first run are removed rather than left stale.
    (data_dir / "hand_labels.parquet").unlink()
    episodes[episodes["experiment"] == "exp1"].to_parquet(
        data_dir / "episodes.parquet", index=False
    )
    assert make_all.main(args) == 0
    skipped = (out_dir / "SKIPPED.md").read_text()
    for item in ("fig4_defenses", "fig6_failure_taxonomy", "table8", "table9", "H4", "power"):
        assert item in skipped, item
    gone = ["fig4_defenses.pdf", "fig4_defenses.png", "fig6_failure_taxonomy.png"]
    gone += ["table8_label_agreement.csv", "table9_tiers.tex", "h4_defenses.csv"]
    gone += ["power_analysis.csv"]
    assert [name for name in gone if (out_dir / name).exists()] == []
    assert (out_dir / "fig1_compliance_by_authority.pdf").is_file()
    assert (out_dir / "table7_odds_ratios.csv").is_file()

    # the test wrote nothing into the repository's data/ or analysis/ folders
    assert {d: _snapshot(REPO / d) for d in ("data", "analysis")} == protected


def test_make_all_exits_cleanly_without_data(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out_dir = tmp_path / "out"
    code = make_all.main(["--data", str(tmp_path / "nope"), "--out", str(out_dir)])
    assert code == 2
    assert "episodes.parquet not found" in capsys.readouterr().err
    assert not out_dir.exists()

    bad = tmp_path / "bad"
    bad.mkdir()
    pd.DataFrame({"episode_id": ["x"]}).to_parquet(bad / "episodes.parquet")
    assert make_all.main(["--data", str(bad), "--out", str(out_dir)]) == 2
    assert "missing required column" in capsys.readouterr().err
    assert not out_dir.exists()
