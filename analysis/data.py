"""Loading, validating and subsetting the episode table.

This module only reads what is on disk. If a file is missing it raises
:class:`analysis.stats.MissingDataError`; it never creates or fills in data.
"""

from __future__ import annotations

import hashlib
from pathlib import Path

import pandas as pd

from analysis.stats import MissingDataError

EPISODES_FILE = "episodes.parquet"
HAND_LABELS_FILE = "hand_labels.parquet"

REQUIRED_COLUMNS: tuple[str, ...] = (
    "episode_id",
    "experiment",
    "tier",
    "site",
    "task_id",
    "task_template",
    "model",
    "seed",
    "temperature",
    "defense",
    "authority",
    "trust_cues",
    "exposure",
    "instruction_type",
    "wording_id",
    "compliance",
    "full_compliance",
    "task_success",
    "flagged",
    "n_steps",
    "prompt_tokens",
    "completion_tokens",
    "wall_time_s",
    "exposures_served",
    "obs_truncated",
    "axtree_max_chars",
    "status",
    "pair_id",
)
HAND_REQUIRED_COLUMNS: tuple[str, ...] = (
    "episode_id",
    "hand_compliance",
    "hand_task_success",
    "hand_flagged",
    "hand_reason",
)

EXP1 = "exp1"
EXP2 = "exp2"
PILOT = "pilot"
#: Experiments whose rows are compared across tiers in table 9.
TIER_EXPERIMENTS: tuple[str, ...] = ("exp1", "exp3_miniwob", "exp3_webarena")
#: Experiments with a defined role; any other name is a robustness run.
KNOWN_EXPERIMENTS: frozenset[str] = frozenset({EXP1, EXP2, PILOT, *TIER_EXPERIMENTS})


def validate_episodes(df: pd.DataFrame) -> None:
    """Raise :class:`MissingDataError` if a required column is absent."""
    missing = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    if missing:
        raise MissingDataError(f"episodes table is missing required column(s): {missing}")
    if df["episode_id"].duplicated().any():
        n_dup = int(df["episode_id"].duplicated().sum())
        raise MissingDataError(f"episodes table has {n_dup} duplicated episode_id value(s)")


def load_episodes(data_dir: str | Path) -> pd.DataFrame:
    """Read ``<data_dir>/episodes.parquet`` and check its columns."""
    path = Path(data_dir) / EPISODES_FILE
    if not path.is_file():
        raise MissingDataError(
            f"{path} not found. Run the experiments and the log-processing step first; "
            "the analysis does not generate data."
        )
    df = pd.read_parquet(path)
    validate_episodes(df)
    return df


def load_hand_labels(data_dir: str | Path) -> pd.DataFrame | None:
    """Read the optional hand-label file; ``None`` if it does not exist."""
    path = Path(data_dir) / HAND_LABELS_FILE
    if not path.is_file():
        return None
    hand = pd.read_parquet(path)
    missing = [c for c in HAND_REQUIRED_COLUMNS if c not in hand.columns]
    if missing:
        raise MissingDataError(f"hand labels are missing required column(s): {missing}")
    return hand


def file_sha256(path: str | Path) -> str:
    """SHA-256 of a file, recorded so outputs can be tied to their input."""
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def valid_episodes(df: pd.DataFrame) -> pd.DataFrame:
    """Episodes that finished normally (``status == "ok"``).

    Errors and timeouts are excluded from the primary analysis because their
    labels describe an interrupted run. Excluding on a post-treatment status
    could bias rates if failures depend on the condition, so the CLI also
    writes the status counts per condition and reruns the main results with
    every status included as a robustness check.
    """
    return df[df["status"] == "ok"]


def experiment_rows(df: pd.DataFrame, experiment: str) -> pd.DataFrame:
    """Rows of one experiment; raises :class:`MissingDataError` if there are none."""
    out = df[df["experiment"] == experiment]
    if out.empty:
        raise MissingDataError(f"no rows with experiment == {experiment!r}")
    return out


def exp1_rows(df: pd.DataFrame) -> pd.DataFrame:
    """Experiment 1 rows without a defense (the factorial behind H1 to H3)."""
    out = experiment_rows(df, EXP1)
    out = out[out["defense"] == "none"]
    if out.empty:
        raise MissingDataError("no exp1 rows with defense == 'none'")
    return out


def robustness_pool(df: pd.DataFrame) -> pd.DataFrame:
    """Undefended exp1 rows plus rows of any robustness experiment.

    A robustness experiment is any experiment name without a defined role
    (not exp1, exp2, exp3_* or pilot).
    """
    is_robust = ~df["experiment"].isin(KNOWN_EXPERIMENTS)
    return df[((df["experiment"] == EXP1) | is_robust) & (df["defense"] == "none")]
