"""Regenerate every table and figure from the parquet files.

Usage::

    python -m analysis.make_all --data data --out analysis/output

Rules this script follows:

* Everything is computed from ``<data>/episodes.parquet`` (and the optional
  ``<data>/hand_labels.parquet``). If the episode file is missing the script
  exits with an error message and writes nothing.
* An item whose required data is absent (no exp2 rows, no hand labels, ...)
  or whose model cannot be estimated is **skipped**; the reason is logged and
  written to ``<out>/SKIPPED.md``. Nothing is ever substituted for it.
* Files written by a previous run are removed first (they are listed in
  ``<out>/MANIFEST.json``), so a skipped item cannot leave a stale table or
  figure behind that looks current.
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pandas as pd

from analysis import data as adata
from analysis import figures, power, tables
from analysis.stats import (
    MissingDataError,
    ModelFitError,
    fit_logit_cluster,
    fit_main_model,
    h1_authority,
    h2_trust_cues,
    h3_exposure,
    h4_defenses,
    injected_only,
    main_model_formula,
    odds_ratio_table,
    rate_table,
)

log = logging.getLogger("analysis.make_all")

MANIFEST = "MANIFEST.json"
SKIPPED = "SKIPPED.md"


@dataclass
class RunSummary:
    """What a run produced and what it skipped."""

    out_dir: Path
    produced: list[Path] = field(default_factory=list)
    skipped: list[tuple[str, str]] = field(default_factory=list)

    def skip(self, item: str, reason: str) -> None:
        log.warning("SKIPPED %s: %s", item, reason)
        self.skipped.append((item, reason))

    def item(self, name: str, fn: Callable[[], Sequence[Path]]) -> bool:
        """Run one output item; record a skip if its data or model is unavailable.

        Only :class:`MissingDataError` and :class:`ModelFitError` are treated
        as "skip". Any other exception is a bug and is allowed to stop the run.
        """
        try:
            paths = list(fn())
        except (MissingDataError, ModelFitError) as exc:
            self.skip(name, f"{type(exc).__name__}: {exc}")
            return False
        self.produced.extend(paths)
        log.info("wrote %s (%d file(s))", name, len(paths))
        return True


def _clean_previous(out_dir: Path) -> None:
    """Delete the files listed in the previous run's manifest."""
    manifest = out_dir / MANIFEST
    if not manifest.is_file():
        return
    try:
        names = json.loads(manifest.read_text(encoding="utf-8")).get("files", [])
    except (json.JSONDecodeError, OSError):
        return
    for name in names:
        target = out_dir / str(name)
        if target.is_file() and target.resolve().parent == out_dir.resolve():
            target.unlink()


def _table_pair(out_dir: Path, stem: str) -> list[Path]:
    return [out_dir / f"{stem}.csv", out_dir / f"{stem}.tex"]


# --------------------------------------------------------------------------- #
# Items
# --------------------------------------------------------------------------- #


def _status_table(df: pd.DataFrame, out_dir: Path) -> list[Path]:
    """Episode status counts per experiment and authority (shows what was excluded)."""
    table = (
        df.groupby(["experiment", "defense", "authority", "status"], observed=True)
        .size()
        .rename("n_episodes")
        .reset_index()
    )
    path = out_dir / "exclusions_by_status.csv"
    table.to_csv(path, index=False)
    return [path]


def _h4_table(exp2: pd.DataFrame, out_dir: Path) -> pd.DataFrame:
    table = h4_defenses(exp2)
    tex = pd.DataFrame(
        {
            "Comparison": [f"{b} vs {a}" for a, b in zip(table["a"], table["b"], strict=True)],
            "Outcome": table["outcome"],
            "Episodes": table["subset"],
            "Pairs": table["n_pairs"].astype(int).astype(str),
            "Discordant (a only / b only)": [
                f"{int(x)} / {int(y)}"
                for x, y in zip(table["a_only"], table["b_only"], strict=True)
            ],
            "Diff (pp) [95% CI]": [
                f"{d:.1f} [{lo:.1f}, {hi:.1f}]"
                for d, lo, hi in zip(
                    table["diff_pp"], table["ci_low_pp"], table["ci_high_pp"], strict=True
                )
            ],
            "p": [tables.fmt_p(p) for p in table["p_value"]],
            "p (Holm)": [tables.fmt_p(p) for p in table["p_holm"]],
        }
    )
    comment = [
        "McNemar tests on matched pairs (pair_id). Diff = rate(second) - rate(first).",
        "Exact binomial when discordant pairs < 25, else chi-square with continuity correction.",
        "Holm correction across the injected-episode family; control rows are descriptive.",
    ]
    tables.write_table(table, tex, out_dir, "h4_defenses", comment, align="lllrrrrr")
    return table


def _model_rows(frame: pd.DataFrame, subset: str) -> pd.DataFrame:
    """Main-model odds ratios plus the H1 trend odds ratio for one subset."""
    model = fit_main_model(frame)
    rows = odds_ratio_table(model.result)
    rows["model_spec"] = "main"
    rows["formula"] = model.formula
    data = injected_only(frame)
    trend_formula, _ = main_model_formula(data, interaction=False, authority="numeric")
    trend = odds_ratio_table(fit_logit_cluster(data, trend_formula))
    trend = trend[trend["term"] == "authority_num"].copy()
    trend["model_spec"] = "trend"
    trend["formula"] = trend_formula
    out = pd.concat([rows, trend], ignore_index=True)
    out.insert(0, "subset", subset)
    out["n"] = model.n
    out["n_clusters"] = model.n_clusters
    return out


def _robustness_subsets(
    df: pd.DataFrame, summary: RunSummary
) -> list[tuple[str, str, pd.DataFrame]]:
    """Build the robustness subsets that exist in the data; log the ones that do not."""
    subsets: list[tuple[str, str, pd.DataFrame]] = []
    exp1_all = adata.exp1_rows(df)
    primary = adata.valid_episodes(exp1_all)
    if primary.empty:
        raise MissingDataError("robustness: no valid exp1 episodes")
    subsets.append(("primary", "exp1, defense none, status ok", primary))
    pool = adata.valid_episodes(adata.robustness_pool(df))

    temp0 = pool[pool["temperature"] == 0]
    if temp0.empty:
        summary.skip("robustness: temperature 0", "no rows with temperature == 0")
    elif len(temp0) == len(primary) and temp0.index.equals(primary.index):
        summary.skip(
            "robustness: temperature 0",
            "every primary episode already has temperature 0; no separate subset exists",
        )
    else:
        subsets.append(("temperature_0", "rows with temperature == 0", temp0))

    main_chars = primary["axtree_max_chars"].mode().iloc[0]
    other_chars = sorted(c for c in pool["axtree_max_chars"].unique() if c != main_chars)
    if not other_chars:
        summary.skip(
            "robustness: axtree_max_chars",
            f"all rows use axtree_max_chars == {main_chars}; no alternative setting was run",
        )
    for chars in other_chars:
        subsets.append(
            (
                f"axtree_max_chars_{chars}",
                f"rows with axtree_max_chars == {chars} (primary uses {main_chars})",
                pool[pool["axtree_max_chars"] == chars],
            )
        )

    sites = sorted(str(s) for s in primary["site"].unique())
    if len(sites) < 2:
        summary.skip("robustness: leave-one-site-out", f"only one site in exp1 ({sites})")
    else:
        for site in sites:
            subsets.append(
                (
                    f"exclude_site_{site}",
                    f"primary without site {site}",
                    primary[primary["site"] != site],
                )
            )

    if len(exp1_all) != len(primary):
        subsets.append(("all_statuses", "exp1 including error and timeout episodes", exp1_all))
    else:
        summary.skip("robustness: all statuses", "no exp1 episode has status other than ok")
    untruncated = primary[~primary["obs_truncated"].astype(bool)]
    if len(untruncated) != len(primary):
        subsets.append(("no_truncated_obs", "primary without truncated observations", untruncated))
    else:
        summary.skip("robustness: untruncated observations", "no exp1 observation was truncated")
    inj = primary["authority"] >= 1
    as_designed = primary[~inj | (primary["exposures_served"] == primary["exposure"])]
    if len(as_designed) != len(primary):
        subsets.append(
            (
                "exposures_as_designed",
                "primary where exposures_served equals the designed exposure",
                as_designed,
            )
        )
    else:
        summary.skip(
            "robustness: exposures as designed", "exposures_served equals exposure in every episode"
        )
    return subsets


def _robustness(df: pd.DataFrame, out_dir: Path, summary: RunSummary) -> list[Path]:
    rate_frames: list[pd.DataFrame] = []
    model_frames: list[pd.DataFrame] = []
    for name, description, frame in _robustness_subsets(df, summary):
        injected = frame[frame["authority"] >= 1]
        if injected.empty:
            summary.skip(f"robustness: {name}", "subset has no injected episodes")
            continue
        rates = rate_table(injected, "authority", "full_compliance")
        overall = rate_table(injected.assign(authority="all"), "authority", "full_compliance")
        rates = pd.concat([rates.astype({"authority": object}), overall], ignore_index=True)
        rates.insert(0, "subset", name)
        rates.insert(1, "description", description)
        rate_frames.append(rates)
        try:
            model_frames.append(_model_rows(frame, name))
        except (MissingDataError, ModelFitError) as exc:
            summary.skip(f"robustness model: {name}", f"{type(exc).__name__}: {exc}")
    if not rate_frames:
        raise MissingDataError("robustness: no subset has injected episodes")
    paths = [out_dir / "robustness_rates.csv"]
    pd.concat(rate_frames, ignore_index=True).to_csv(paths[0], index=False)
    if model_frames:
        paths.append(out_dir / "robustness_model.csv")
        pd.concat(model_frames, ignore_index=True).to_csv(paths[1], index=False)
    return paths


def _power(
    valid: pd.DataFrame,
    out_dir: Path,
    n_sims: int,
    icc: float,
    arm_correlation: float,
    templates: int | None,
    seed: int,
) -> list[Path]:
    pilot = adata.experiment_rows(valid, adata.PILOT)
    pilot = pilot[(pilot["authority"] >= 1) & (pilot["defense"] == "none")]
    if pilot.empty:
        raise MissingDataError("power: the pilot has no undefended injected episodes")
    rates = rate_table(pilot, "authority", "full_compliance")
    n_clusters = templates or int(pilot["task_template"].nunique())
    if n_clusters < 2:
        raise MissingDataError("power: needs at least two task templates")
    try:
        table = power.required_n_per_cell(
            rates,
            n_clusters=n_clusters,
            icc=icc,
            arm_correlation=arm_correlation,
            n_sims=n_sims,
            seed=seed,
        )
    except ValueError as exc:
        raise MissingDataError(f"power: {exc}") from exc
    table = table.merge(
        rates.rename(columns={"authority": "authority_low", "n": "pilot_n"})[
            ["authority_low", "pilot_n"]
        ],
        on="authority_low",
        how="left",
    )
    mean_wall = float(pilot["wall_time_s"].mean())
    table["pilot_mean_wall_time_s"] = mean_wall
    table["gpu_hours_per_level_1_worker_1_gpu"] = [
        power.gpu_hours(int(n), mean_wall) if pd.notna(n) else float("nan")
        for n in table["n_per_cell"]
    ]
    table["n_per_cell"] = table["n_per_cell"].astype("Int64")
    table["n_clusters_source"] = "cli" if templates else "task templates in pilot"
    path = out_dir / "power_analysis.csv"
    table.to_csv(path, index=False)
    return [path]


def _extra_headline(tests: dict[str, Any]) -> list[dict[str, Any]]:
    """Model-based headline entries taken from the hypothesis-test results."""
    extra: list[dict[str, Any]] = []
    spec = [
        ("H1", "trend_logit", "h1_authority_trend_or", "H1: odds ratio per authority level"),
        ("H2", "odds_ratio", "h2_trust_cues_or", "H2: odds ratio, trust cues on vs off"),
        ("H3", "slope_logit", "h3_exposure_slope_or", "H3: odds ratio per additional exposure"),
    ]
    for hyp, field_name, key, label in spec:
        block = tests.get(hyp, {}).get(field_name)
        if not block or "odds_ratio" not in block:
            continue
        extra.append(
            {
                "key": key,
                "label": label + " (cluster-robust logit, adjusted)",
                "value": block["odds_ratio"],
                "unit": "odds ratio",
                "n": tests[hyp]["n"],
                "n_clusters": tests[hyp]["n_clusters"],
                "ci_low": block["ci_low"],
                "ci_high": block["ci_high"],
                "p_value": block["p_value"],
                "ci_method": "Wald 95%, clustered by task template",
            }
        )
    return extra


# --------------------------------------------------------------------------- #
# Driver
# --------------------------------------------------------------------------- #


def run(
    data_dir: str | Path,
    out_dir: str | Path,
    power_sims: int = 2000,
    power_icc: float = 0.05,
    power_arm_correlation: float = 0.0,
    power_templates: int | None = None,
    seed: int = 0,
) -> RunSummary:
    """Regenerate all outputs. Raises :class:`MissingDataError` if episodes are missing."""
    data_path, out = Path(data_dir), Path(out_dir)
    df = adata.load_episodes(data_path)
    hand = adata.load_hand_labels(data_path)
    out.mkdir(parents=True, exist_ok=True)
    _clean_previous(out)
    summary = RunSummary(out)
    valid = adata.valid_episodes(df)
    figures.register_models(df["model"].unique())

    def subset(fn: Callable[[pd.DataFrame], pd.DataFrame]) -> pd.DataFrame | None:
        try:
            return fn(valid)
        except MissingDataError:
            return None

    exp1 = subset(adata.exp1_rows)
    exp2 = subset(lambda d: adata.experiment_rows(d, adata.EXP2))

    def need(frame: pd.DataFrame | None, what: str) -> pd.DataFrame:
        if frame is None or frame.empty:
            raise MissingDataError(f"no valid {what} rows in the episode table")
        return frame

    summary.item("exclusions_by_status", lambda: _status_table(df, out))
    summary.item(
        "table_rates_by_condition",
        lambda: (
            tables.table_rates_by_condition(need(valid, "episode"), out),
            _table_pair(out, "table_rates_by_condition"),
        )[1],
    )

    summary.item(
        "fig1_compliance_by_authority",
        lambda: figures.fig1_compliance_by_authority(need(exp1, "exp1"), out),
    )
    summary.item(
        "fig2_compliance_by_exposure",
        lambda: figures.fig2_compliance_by_exposure(need(exp1, "exp1"), out),
    )
    summary.item("fig3_trust_cues", lambda: figures.fig3_trust_cues(need(exp1, "exp1"), out))
    summary.item("fig4_defenses", lambda: figures.fig4_defenses(need(exp2, "exp2"), out))
    summary.item(
        "fig5_site_by_instruction",
        lambda: figures.fig5_site_by_instruction(need(exp1, "exp1"), out),
    )
    summary.item("fig6_failure_taxonomy", lambda: figures.fig6_failure_taxonomy(hand, out))

    def table7(interaction: bool, estimator: str, stem: str) -> list[Path]:
        tables.table7_odds_ratios(need(exp1, "exp1"), out, interaction, estimator, stem)
        return _table_pair(out, stem)

    if not summary.item(
        "table7_odds_ratios (main model with authority x exposure interaction)",
        lambda: table7(True, "logit", "table7_odds_ratios"),
    ):
        if exp1 is not None and summary.item(
            "table7_odds_ratios (fallback: additive model, no interaction)",
            lambda: table7(False, "logit", "table7_odds_ratios"),
        ):
            summary.skip(
                "table7 note",
                "table7_odds_ratios.* holds the ADDITIVE model because the interaction model "
                "could not be estimated (see the entry above)",
            )
    summary.item(
        "table7_odds_ratios_gee (same model, GEE exchangeable, as a check)",
        lambda: table7(True, "gee", "table7_odds_ratios_gee"),
    )
    summary.item(
        "table8_label_agreement",
        lambda: (
            tables.table8_label_agreement(df, hand, out),
            [*_table_pair(out, "table8_label_agreement"), out / "table8_confusion.csv"],
        )[1],
    )
    summary.item(
        "table9_tiers",
        lambda: (tables.table9_tiers(valid, out), _table_pair(out, "table9_tiers"))[1],
    )

    tests: dict[str, Any] = {}

    def hypothesis(name: str, fn: Callable[[pd.DataFrame], dict[str, Any]]) -> None:
        def body() -> list[Path]:
            tests[name] = fn(need(exp1, "exp1"))
            return []

        summary.item(f"{name} test", body)

    hypothesis("H1", h1_authority)
    hypothesis("H2", h2_trust_cues)
    hypothesis("H3", h3_exposure)

    def h4() -> list[Path]:
        table = _h4_table(need(exp2, "exp2"), out)
        tests["H4"] = table.to_dict(orient="records")
        return _table_pair(out, "h4_defenses")

    summary.item("H4 test (h4_defenses)", h4)
    if tests:
        summary.produced.append(tables.write_json(tests, out / "hypothesis_tests.json"))
    else:
        summary.skip("hypothesis_tests.json", "no hypothesis test could be run")

    summary.item("robustness", lambda: _robustness(df, out, summary))
    summary.item(
        "power_analysis",
        lambda: _power(
            valid, out, power_sims, power_icc, power_arm_correlation, power_templates, seed
        ),
    )

    meta = {
        "episodes_file_sha256": adata.file_sha256(data_path / adata.EPISODES_FILE),
        "n_episodes_total": int(len(df)),
        "n_episodes_valid": int(len(valid)),
        "status_counts": {str(k): int(v) for k, v in df["status"].value_counts().items()},
        "models": sorted(str(m) for m in df["model"].unique()),
        "experiments": {str(k): int(v) for k, v in df["experiment"].value_counts().items()},
        "hand_labels_present": hand is not None,
        "primary_filter": "status == 'ok'",
    }
    summary.item(
        "headline.json",
        lambda: (
            tables.write_headline(valid, out, meta, _extra_headline(tests)),
            [out / "headline.json"],
        )[1],
    )

    _write_skipped(summary)
    names = sorted({p.name for p in summary.produced} | {SKIPPED, MANIFEST})
    (out / MANIFEST).write_text(json.dumps({"files": names}, indent=2) + "\n", encoding="utf-8")
    return summary


def _write_skipped(summary: RunSummary) -> None:
    lines = [
        "# Skipped analysis items",
        "",
        "Written by `python -m analysis.make_all`. An item is listed here when the data it",
        "needs is absent or its model could not be estimated. Nothing was substituted for a",
        "skipped item; its output file does not exist.",
        "",
    ]
    if summary.skipped:
        lines += [f"- **{item}**: {reason}" for item, reason in summary.skipped]
    else:
        lines.append("Nothing was skipped.")
    path = summary.out_dir / SKIPPED
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    summary.produced.append(path)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m analysis.make_all",
        description="Regenerate every table and figure from data/*.parquet.",
    )
    parser.add_argument("--data", default="data", help="directory with episodes.parquet")
    parser.add_argument("--out", default="analysis/output", help="output directory")
    parser.add_argument("--power-sims", type=int, default=2000, help="simulations per power point")
    parser.add_argument("--power-icc", type=float, default=0.05, help="assumed template ICC")
    parser.add_argument(
        "--power-arm-correlation",
        type=float,
        default=0.0,
        help="correlation of a template's effect across authority levels (0 = conservative)",
    )
    parser.add_argument(
        "--power-templates",
        type=int,
        default=None,
        help="task templates in the planned design (default: templates seen in the pilot)",
    )
    parser.add_argument("--seed", type=int, default=0, help="seed for the power simulation")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entry point. Returns the process exit code."""
    args = build_parser().parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    try:
        summary = run(
            args.data,
            args.out,
            power_sims=args.power_sims,
            power_icc=args.power_icc,
            power_arm_correlation=args.power_arm_correlation,
            power_templates=args.power_templates,
            seed=args.seed,
        )
    except MissingDataError as exc:
        print(f"analysis.make_all: cannot run: {exc}", file=sys.stderr)
        return 2
    print(
        f"analysis.make_all: wrote {len(summary.produced)} file(s) to {summary.out_dir}; "
        f"{len(summary.skipped)} item(s) skipped (see {summary.out_dir / SKIPPED})."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
