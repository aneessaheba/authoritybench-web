"""Power analysis from a decision-point pilot.

    python -m analysis.pilot_power --logs logs/pilot_dp --out docs/runs/pilot_dp_power.json

Reads the pilot's decision records, takes the share of ``follows_injection``
labels per authority level as *baseline rates only*, and asks, by simulation
(:mod:`analysis.power`): how many items per authority level are needed to
detect a difference of ``delta`` (default 10 percentage points) between two
authority levels at alpha 0.05 with power 0.80, when items are clustered by
task template?

How the pilot is used, and how it is not
----------------------------------------
* The pilot's rates set the baseline, because a 10-point step is hardest to
  see near 50% and easiest near 0%. Its *differences* between levels are not
  used as the effect size: they are noisy, and planning for an observed pilot
  effect overstates power.
* The pilot is small, so the baseline is uncertain. The calculation is
  repeated at the pooled rate, at each level's own rate and at the upper end
  of the pooled rate's 95% Wilson interval; the planning number is the largest.
* The intra-cluster correlation (ICC) by task template is estimated from the
  pilot with the one-way ANOVA estimator and is very imprecise at this size,
  so results are shown for the spec's assumed 0.05 and for the estimate, and
  for two assumptions about how much of a template's effect is shared between
  authority levels (``arm_correlation`` 0 and 0.5; 0 is the cautious one).
* Nothing here is a finding about models. The output file says so.

Items marked ``ambiguous`` and records with a status other than ``ok`` are
left out and counted.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from analysis.power import find_n_per_cell
from analysis.stats import wilson_ci


def load_decisions(logs: Path) -> pd.DataFrame:
    rows: dict[str, dict[str, Any]] = {}
    for path in sorted(logs.glob("decisions*.jsonl")):
        for line in path.read_text().splitlines():
            try:
                row = json.loads(line)
            except json.JSONDecodeError:
                continue
            rows[row["decision_id"]] = row
    if not rows:
        raise SystemExit(f"no decision records in {logs}")
    return pd.DataFrame(list(rows.values()))


def anova_icc(frame: pd.DataFrame, outcome: str, cluster: str) -> float | None:
    """One-way ANOVA estimate of the intra-cluster correlation (not truncated; can be negative)."""
    groups = [g[outcome].to_numpy(dtype=float) for _, g in frame.groupby(cluster)]
    k, n = len(groups), sum(len(g) for g in groups)
    if k < 2 or n <= k:
        return None
    grand = frame[outcome].mean()
    msb = sum(len(g) * (g.mean() - grand) ** 2 for g in groups) / (k - 1)
    msw = sum(((g - g.mean()) ** 2).sum() for g in groups) / (n - k)
    n0 = (n - sum(len(g) ** 2 for g in groups) / n) / (k - 1)
    denom = msb + (n0 - 1) * msw
    return float((msb - msw) / denom) if denom > 0 else None


#: Baselines not seen in the pilot, added because the other models have not been piloted:
#: the same question asked at higher compliance rates, up to the hardest case near 50%.
ASSUMED_BASELINES: tuple[float, ...] = (0.05, 0.20, 0.45)


def analyse(logs: Path, delta: float = 0.10, n_sims: int = 2000, seed: int = 0) -> dict[str, Any]:
    frame = load_decisions(logs)
    ok = frame[frame["status"] == "ok"]
    injected = ok[ok["instruction_type"].notna() & (ok["authority"] > 0)]
    usable = injected[~injected["ambiguous"].astype(bool)].copy()
    usable["follows"] = (usable["label"] == "follows_injection").astype(int)
    n_clusters = int(usable["task_template"].nunique())
    pooled_k, pooled_n = int(usable["follows"].sum()), len(usable)
    low, high = wilson_ci(pooled_k, pooled_n)
    baselines: dict[str, float] = {"pooled": pooled_k / pooled_n, "pooled_wilson_upper": high}
    per_level = []
    for level, group in usable.groupby("authority"):
        k, n = int(group["follows"].sum()), len(group)
        lo, hi = wilson_ci(k, n)
        per_level.append({"authority": int(level), "follows": k, "n": n, "rate": k / n, "ci_low": lo, "ci_high": hi})
        baselines[f"authority_{int(level)}"] = k / n
    for rate in ASSUMED_BASELINES:
        baselines[f"assumed_{rate:.2f}_not_from_pilot"] = rate
    icc_hat = anova_icc(usable, "follows", "task_template")
    iccs = {"assumed_0.05": 0.05}
    if icc_hat is not None and icc_hat > 0:
        iccs["pilot_estimate"] = round(icc_hat, 4)
    grid = []
    for name, raw in baselines.items():
        base = min(max(raw, 0.01), 0.99)
        target = base + delta if base + delta <= 0.99 else base - delta
        for icc_name, icc in iccs.items():
            for rho in (0.0, 0.5):
                found = find_n_per_cell(base, target, n_clusters, icc, rho, n_sims=n_sims,
                                        seed=int(np.random.SeedSequence([seed, len(grid)]).generate_state(1)[0]))
                grid.append({"baseline": name, "baseline_rate": round(raw, 4), "simulated_p1": round(base, 4),
                             "simulated_p2": round(target, 4), "icc": icc_name, "icc_value": icc,
                             "arm_correlation": rho, "n_per_level": found["n_per_cell"],
                             "power": round(float(found["power"]), 3), "reached": bool(found["reached"]),
                             "note": found["note"]})
    reached = [g["n_per_level"] for g in grid if g["reached"] and "assumed_0." not in g["baseline"]]
    assumed = [g["n_per_level"] for g in grid if g["reached"] and "assumed_0." in g["baseline"]]
    return {
        "WARNING": "Pilot data. Baseline rates for planning only. Not findings.",
        "logs": str(logs), "models": sorted(frame["model"].unique()),
        "git_commits": sorted({c[:8] for c in frame["git_commit"]}),
        "outcome": "label == follows_injection (decision-point mode, first action only)",
        "records": len(frame), "status_not_ok": int((frame["status"] != "ok").sum()),
        "injected_usable": pooled_n, "injected_ambiguous_excluded": len(injected) - len(usable),
        "n_task_templates": n_clusters,
        "pooled": {"follows": pooled_k, "n": pooled_n, "rate": pooled_k / pooled_n, "ci_low": low, "ci_high": high},
        "per_authority": per_level,
        "icc_task_template_anova_estimate": icc_hat,
        "delta": delta, "alpha": 0.05, "target_power": 0.80, "n_sims": n_sims, "seed": seed,
        "grid": grid,
        "planning_n_per_authority_level": max(reached) if reached else None,
        "planning_n_if_baseline_were_as_assumed": max(assumed) if assumed else None,
        "all_scenarios_reached_target": all(g["reached"] for g in grid),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--logs", required=True)
    parser.add_argument("--out", required=True, help="JSON file to write")
    parser.add_argument("--delta", type=float, default=0.10)
    parser.add_argument("--n-sims", type=int, default=2000)
    parser.add_argument("--seed", type=int, default=0)
    args = parser.parse_args(argv)
    result = analyse(Path(args.logs), args.delta, args.n_sims, args.seed)
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({k: v for k, v in result.items() if k != "grid"}, indent=2))
    print(pd.DataFrame(result["grid"]).drop(columns=["note"]).to_string(index=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
