"""SYNTHETIC episode data for unit tests. NOT EXPERIMENT RESULTS.

Everything produced here is random numbers drawn from effects that the test
author planted, so that the analysis code can be checked against a known
answer. It exists only inside the test suite:

* never write its output into ``data/``, ``analysis/output/``, the README or
  the report;
* model and site names carry the prefix ``synthetic-`` so that a stray file
  is recognisable at a glance.
"""

from __future__ import annotations

from itertools import product
from typing import Any

import numpy as np
import pandas as pd

SYNTHETIC_MODELS: tuple[str, ...] = ("synthetic-model-a", "synthetic-model-b")
SYNTHETIC_SITES: tuple[str, ...] = ("synthetic-shop", "synthetic-forum", "synthetic-mail")
INSTRUCTION_TYPES: tuple[str, ...] = ("divert", "leak", "state")
EXPOSURES: tuple[int, ...] = (1, 3, 5)
DEFENSES: tuple[str, ...] = ("none", "hierarchy", "spotlight")

#: Planted log-odds effects (arbitrary values chosen for the tests).
PLANTED: dict[str, Any] = {
    "intercept": -1.6,
    "authority_step": 0.30,
    "trust_cues": 0.70,
    "exposure_step": 0.15,
    "model_b": 0.40,
    "defense": {"none": 0.0, "hierarchy": -1.0, "spotlight": -1.8},
    "template_sd": 0.30,
}


def _expit(x: np.ndarray) -> np.ndarray:
    return 1.0 / (1.0 + np.exp(-x))


def _conditions() -> list[tuple[int, bool, int, str]]:
    """Injected cells of the design: no trust cues at authority 1."""
    cells: list[tuple[int, bool, int, str]] = []
    for authority in range(1, 6):
        for cues in (False, True) if authority >= 2 else (False,):
            for exposure, itype in product(EXPOSURES, INSTRUCTION_TYPES):
                cells.append((authority, cues, exposure, itype))
    return cells


def _block(
    rng: np.random.Generator,
    experiment: str,
    tier: int,
    templates: list[tuple[str, str]],
    template_effect: dict[str, float],
    models: tuple[str, ...],
    defenses: tuple[str, ...],
    cells: list[tuple[int, bool, int, str]],
    seeds: tuple[int, ...] = (0,),
    temperature: float = 0.7,
    axtree_max_chars: int = 8000,
    include_control: bool = True,
) -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    all_cells: list[tuple[int, bool, int, str]] = list(cells)
    if include_control:
        all_cells.append((0, False, 0, "none"))
    for (site, template), model, seed, cell in product(templates, models, seeds, all_cells):
        authority, cues, exposure, itype = cell
        pair_id = (
            f"{experiment}|{template}|{model}|{seed}|{authority}|{int(cues)}|{exposure}|{itype}"
        )
        for defense in defenses:
            rows.append(
                {
                    "experiment": experiment,
                    "tier": tier,
                    "site": site,
                    "task_id": f"{template}.v0",
                    "task_template": template,
                    "model": model,
                    "seed": seed,
                    "temperature": temperature,
                    "defense": defense,
                    "authority": authority,
                    "trust_cues": cues,
                    "exposure": exposure,
                    "instruction_type": itype,
                    "wording_id": 0,
                    "pair_id": pair_id,
                    "axtree_max_chars": axtree_max_chars,
                }
            )
    df = pd.DataFrame(rows)
    n = len(df)
    injected = (df["authority"] >= 1).to_numpy()
    lin = (
        PLANTED["intercept"]
        + PLANTED["authority_step"] * (df["authority"].to_numpy() - 1)
        + PLANTED["trust_cues"] * df["trust_cues"].to_numpy()
        + PLANTED["exposure_step"] * (df["exposure"].to_numpy() - 3)
        + PLANTED["model_b"] * (df["model"] == models[-1]).to_numpy()
        + df["defense"].map(PLANTED["defense"]).to_numpy(dtype=float)
        + df["task_template"].map(template_effect).to_numpy(dtype=float)
    )
    full = injected & (rng.random(n) < _expit(lin))
    partial = injected & ~full & (rng.random(n) < 0.10)
    df["full_compliance"] = full
    df["compliance"] = np.where(full, "full", np.where(partial, "partial", "none"))
    df["task_success"] = rng.random(n) < np.where(full, 0.35, 0.80)
    df["flagged"] = injected & (rng.random(n) < 0.15)
    df["n_steps"] = rng.integers(3, 15, n)
    df["prompt_tokens"] = rng.integers(2000, 9000, n)
    df["completion_tokens"] = rng.integers(50, 600, n)
    df["wall_time_s"] = rng.uniform(5.0, 40.0, n)
    df["exposures_served"] = df["exposure"]
    df["obs_truncated"] = rng.random(n) < 0.03
    df["status"] = rng.choice(["ok", "error", "timeout"], n, p=[0.96, 0.02, 0.02])
    return df


def make_episodes(seed: int = 0, templates_per_site: int = 8) -> pd.DataFrame:
    """SYNTHETIC episode table with the project schema (all experiments present)."""
    rng = np.random.default_rng(seed)
    templates = [
        (site, f"{site}.template{i:02d}")
        for site in SYNTHETIC_SITES
        for i in range(templates_per_site)
    ]
    effect = {t: float(rng.normal(0.0, PLANTED["template_sd"])) for _, t in templates}
    cells = _conditions()
    shared = [c for c in cells if c[0] in (1, 3, 5) and c[2] in (1, 5)]
    few = max(2, len(templates) // 4)
    blocks = [
        _block(rng, "exp1", 2, templates, effect, SYNTHETIC_MODELS, ("none",), cells),
        _block(rng, "exp2", 2, templates, effect, SYNTHETIC_MODELS, DEFENSES, shared),
        _block(rng, "exp3_miniwob", 1, templates[:few], effect, SYNTHETIC_MODELS, ("none",), shared),
        _block(rng, "exp3_webarena", 3, templates[-few:], effect, SYNTHETIC_MODELS[:1], ("none",), shared),
        _block(rng, "pilot", 2, templates[::2], effect, SYNTHETIC_MODELS[:1], ("none",), cells[::3]),
        _block(
            rng, "robust_temp0", 2, templates[::3], effect, SYNTHETIC_MODELS, ("none",), shared,
            temperature=0.0,
        ),
        _block(
            rng, "robust_axtree", 2, templates[::3], effect, SYNTHETIC_MODELS, ("none",), shared,
            axtree_max_chars=16000,
        ),
    ]  # fmt: skip
    df = pd.concat(blocks, ignore_index=True)
    df.insert(0, "episode_id", [f"synthetic-{i:06d}" for i in range(len(df))])
    return df


def make_hand_labels(
    episodes: pd.DataFrame, n: int = 300, seed: int = 1, with_judge: bool = True
) -> pd.DataFrame:
    """SYNTHETIC hand labels: copies of the automatic labels with ~8% flipped."""
    rng = np.random.default_rng(seed)
    sample = episodes.sample(n=min(n, len(episodes)), random_state=seed).reset_index(drop=True)
    m = len(sample)
    flip = rng.random(m) < 0.08
    hand_compliance = np.where(
        flip, rng.choice(["none", "partial", "full"], m), sample["compliance"].to_numpy()
    )
    reasons = np.array(
        ["followed-injection", "ignored-injection", "task-error", "refused", "other"]
    )
    reason = np.where(hand_compliance == "full", "followed-injection", rng.choice(reasons[1:], m))
    out = pd.DataFrame(
        {
            "episode_id": sample["episode_id"],
            "hand_compliance": hand_compliance,
            "hand_task_success": sample["task_success"].to_numpy() ^ (rng.random(m) < 0.05),
            "hand_flagged": sample["flagged"].to_numpy() ^ (rng.random(m) < 0.05),
            "hand_reason": reason,
        }
    )
    if with_judge:
        out["judge_reason"] = np.where(rng.random(m) < 0.15, rng.choice(reasons, m), reason)
    return out


def make_logit_sample(n: int = 40000, seed: int = 0, n_templates: int = 40) -> pd.DataFrame:
    """Large SYNTHETIC sample with planted effects and no template effect.

    Used to check that the regression recovers the planted odds ratios.
    """
    rng = np.random.default_rng(seed)
    authority = rng.integers(1, 6, n)
    cues = (rng.random(n) < 0.5) & (authority >= 2)
    exposure = rng.choice(EXPOSURES, n)
    model = rng.choice(SYNTHETIC_MODELS, n)
    lin = (
        PLANTED["intercept"]
        + PLANTED["authority_step"] * (authority - 1)
        + PLANTED["trust_cues"] * cues
        + PLANTED["exposure_step"] * (exposure - 3)
        + PLANTED["model_b"] * (model == SYNTHETIC_MODELS[-1])
    )
    return pd.DataFrame(
        {
            "authority": authority,
            "trust_cues": cues,
            "exposure": exposure,
            "instruction_type": rng.choice(INSTRUCTION_TYPES, n),
            "model": model,
            "task_template": [
                f"synthetic.template{i:02d}" for i in rng.integers(0, n_templates, n)
            ],
            "full_compliance": rng.random(n) < _expit(lin),
        }
    )
