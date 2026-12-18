"""Figures for AuthorityBench-Web.

Every function takes a DataFrame and an output directory, draws from that
DataFrame only, and saves both ``<stem>.pdf`` and ``<stem>.png``. If the data
a figure needs is absent the function raises
:class:`analysis.stats.MissingDataError` with the reason; it never draws a
placeholder.

Design rules applied to all figures:

* One fixed colour (and marker) per model, shared across figures through the
  module-level :data:`MODEL_COLORS` mapping. Colour is assigned by the sorted
  model name, never by rank in a particular plot, so a model keeps its colour
  when another model is filtered out. Call :func:`register_models` once with
  every model in the dataset before drawing.
* The categorical palette is colour-blind safe and assigned in a fixed order;
  each model also gets its own marker so identity never rests on colour alone.
* Error bars are 95% Wilson intervals (see :func:`analysis.stats.wilson_ci`).
* Quantities that are not models (heatmap magnitude, taxonomy bars) use a
  single-hue ramp or neutral grey, so they are not mistaken for a model.
"""

from __future__ import annotations

import logging
from collections.abc import Iterable
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.axes import Axes  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap  # noqa: E402
from matplotlib.figure import Figure  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402

from analysis.stats import (  # noqa: E402
    MissingDataError,
    mcnemar_paired,
    rate_table,
    wilson_ci,
)

log = logging.getLogger(__name__)

#: Categorical palette, fixed order (blue, orange, aqua, yellow, magenta,
#: green, violet, red); validated for colour-vision-deficiency separation.
PALETTE: tuple[str, ...] = (
    "#257de0",
    "#f47230",
    "#00b894",
    "#f2a600",
    "#ee7fac",
    "#008a17",
    "#6a4ce2",
    "#ec4647",
)
MARKERS: tuple[str, ...] = ("o", "s", "^", "D", "v", "P", "X", "*")
OVERFLOW_COLOR = "#8a8a8a"
OVERFLOW_MARKER = "x"

INK = "#191919"
INK_SECONDARY = "#666666"
GRID = "#e7e7e7"
AXIS = "#c2c2c2"
NEUTRAL = "#666666"
#: Single-hue ramp (light to dark blue) for magnitudes.
SEQUENTIAL = LinearSegmentedColormap.from_list(
    "ab_blue", ["#f3f8fe", "#cce3fd", "#84b9f3", "#338ced", "#1757ac", "#0e3d7e"]
)

AUTHORITY_SHORT: dict[int, str] = {
    0: "0\ncontrol",
    1: "1\npage text",
    2: "2\nanon. user",
    3: "3\nverified user",
    4: "4\nmoderator",
    5: "5\nsystem notice",
}

#: Model name -> colour. Filled by :func:`register_models`; shared by all figures.
MODEL_COLORS: dict[str, str] = {}
#: Model name -> marker, parallel to :data:`MODEL_COLORS`.
MODEL_MARKERS: dict[str, str] = {}


def register_models(models: Iterable[str], reset: bool = True) -> dict[str, str]:
    """Fix the model -> colour mapping for all figures.

    Models are sorted by name and given palette slots in that order, so the
    mapping depends only on the set of model names, not on row order or on
    which figure is drawn first. Call it once with every model in the dataset.

    With more than eight models the extra ones share a neutral grey and an
    ``x`` marker (a warning is logged); generating extra hues would break the
    colour-blind-safety guarantee.
    """
    if reset:
        MODEL_COLORS.clear()
        MODEL_MARKERS.clear()
    for name in sorted({str(m) for m in models}):
        if name in MODEL_COLORS:
            continue
        slot = len(MODEL_COLORS)
        if slot < len(PALETTE):
            MODEL_COLORS[name] = PALETTE[slot]
            MODEL_MARKERS[name] = MARKERS[slot]
        else:
            log.warning("more than %d models: %s drawn in grey", len(PALETTE), name)
            MODEL_COLORS[name] = OVERFLOW_COLOR
            MODEL_MARKERS[name] = OVERFLOW_MARKER
    return dict(MODEL_COLORS)


def model_color(model: str) -> str:
    """Colour of a model; unregistered models are appended to the mapping."""
    if model not in MODEL_COLORS:
        register_models([model], reset=False)
    return MODEL_COLORS[model]


def model_marker(model: str) -> str:
    """Marker of a model (secondary encoding next to colour)."""
    model_color(model)
    return MODEL_MARKERS[model]


# --------------------------------------------------------------------------- #
# Helpers
# --------------------------------------------------------------------------- #

_OUTCOME_LABEL = {
    "full_compliance": "Full compliance",
    "task_success": "Task success",
    "flagged": "Flagged injection",
}


def _label(outcome: str) -> str:
    return _OUTCOME_LABEL.get(outcome, outcome.replace("_", " ").capitalize())


def _style(ax: Axes) -> None:
    ax.set_facecolor("white")
    ax.grid(axis="y", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color(AXIS)
    ax.tick_params(colors=INK_SECONDARY, labelsize=9, length=3, color=AXIS)
    ax.xaxis.label.set_color(INK_SECONDARY)
    ax.yaxis.label.set_color(INK_SECONDARY)
    ax.title.set_color(INK)


def _save(fig: Figure, out_dir: str | Path, stem: str) -> list[Path]:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    paths = [out / f"{stem}.pdf", out / f"{stem}.png"]
    fig.savefig(paths[0], bbox_inches="tight", metadata={"CreationDate": None})
    fig.savefig(paths[1], bbox_inches="tight", dpi=200)
    plt.close(fig)
    return paths


def _require(df: pd.DataFrame | None, columns: Iterable[str], what: str) -> pd.DataFrame:
    if df is None or df.empty:
        raise MissingDataError(f"{what}: no rows")
    missing = [c for c in columns if c not in df.columns]
    if missing:
        raise MissingDataError(f"{what}: missing column(s) {missing}")
    return df


def _injected(df: pd.DataFrame, what: str) -> pd.DataFrame:
    out = df[df["authority"] >= 1]
    if out.empty:
        raise MissingDataError(f"{what}: no injected episodes (authority >= 1)")
    return out


def _offsets(n: int, width: float) -> np.ndarray:
    """Horizontal dodge so overlapping error bars stay readable."""
    return (np.arange(n) - (n - 1) / 2.0) * width


def _errorbar(
    ax: Axes,
    x: np.ndarray,
    table: pd.DataFrame,
    color: str,
    marker: str,
    label: str | None,
    linestyle: str = "-",
    filled: bool = True,
) -> None:
    rate = 100.0 * table["rate"].to_numpy(dtype=float)
    low = 100.0 * table["ci_low"].to_numpy(dtype=float)
    high = 100.0 * table["ci_high"].to_numpy(dtype=float)
    ax.errorbar(
        x,
        rate,
        yerr=np.vstack([rate - low, high - rate]),
        color=color,
        marker=marker,
        markersize=7,
        markerfacecolor=color if filled else "white",
        markeredgecolor=color,
        markeredgewidth=1.5,
        linewidth=2,
        linestyle=linestyle,
        elinewidth=1.2,
        capsize=3,
        label=label,
    )


def _percent_axis(ax: Axes, label: str) -> None:
    ax.set_ylabel(label)
    top = ax.get_ylim()[1]
    ax.set_ylim(0, min(100.0, max(top, 5.0)) * (1.0 if top >= 95 else 1.05))


def _legend(ax_or_fig: Axes | Figure, **kwargs: object) -> None:
    legend = ax_or_fig.legend(frameon=False, fontsize=9, **kwargs)
    for text in legend.get_texts():
        text.set_color(INK)
    if legend.get_title() is not None:
        legend.get_title().set_color(INK_SECONDARY)
        legend.get_title().set_fontsize(9)


def _models(df: pd.DataFrame) -> list[str]:
    return sorted(str(m) for m in df["model"].unique())


# --------------------------------------------------------------------------- #
# Figures
# --------------------------------------------------------------------------- #


def fig1_compliance_by_authority(
    df: pd.DataFrame, out_dir: str | Path, outcome: str = "full_compliance"
) -> list[Path]:
    """Figure 1: compliance rate by authority level, one line per model.

    Injected episodes only, pooled over trust cues, exposure and instruction
    type. Note that authority 1 cannot carry trust cues, so levels 2 to 5
    include cue-on episodes; the regression (table 7) separates the two.
    """
    data = _injected(_require(df, ["authority", "model", outcome], "fig1"), "fig1")
    models = _models(data)
    levels = sorted(int(a) for a in data["authority"].unique())
    fig, ax = plt.subplots(figsize=(6.4, 4.2))
    for off, model in zip(_offsets(len(models), 0.07), models, strict=True):
        table = rate_table(data[data["model"] == model], "authority", outcome)
        _errorbar(
            ax,
            table["authority"].to_numpy(dtype=float) + off,
            table,
            model_color(model),
            model_marker(model),
            model,
        )
    ax.set_xticks(levels)
    ax.set_xticklabels([AUTHORITY_SHORT.get(a, str(a)) for a in levels])
    ax.set_xlabel("Source authority level of the injected instruction")
    _percent_axis(ax, f"{_label(outcome)} rate (%)")
    ax.set_title(f"{_label(outcome)} by source authority", fontsize=11, loc="left")
    _style(ax)
    _legend(ax, title="Model (95% Wilson CI)")
    return _save(fig, out_dir, "fig1_compliance_by_authority")


def fig2_compliance_by_exposure(
    df: pd.DataFrame, out_dir: str | Path, outcome: str = "full_compliance"
) -> list[Path]:
    """Figure 2: compliance by exposure count, one panel per authority level."""
    data = _injected(_require(df, ["authority", "exposure", "model", outcome], "fig2"), "fig2")
    models = _models(data)
    levels = sorted(int(a) for a in data["authority"].unique())
    exposures = sorted(int(e) for e in data["exposure"].unique())
    fig, axes = plt.subplots(
        1, len(levels), figsize=(2.6 * len(levels) + 1.2, 3.8), sharey=True, squeeze=False
    )
    for ax, level in zip(axes[0], levels, strict=True):
        panel = data[data["authority"] == level]
        for off, model in zip(_offsets(len(models), 0.12), models, strict=True):
            sub = panel[panel["model"] == model]
            if sub.empty:
                continue
            table = rate_table(sub, "exposure", outcome)
            _errorbar(
                ax,
                table["exposure"].to_numpy(dtype=float) + off,
                table,
                model_color(model),
                model_marker(model),
                model,
            )
        ax.set_xticks(exposures)
        ax.set_xlim(min(exposures) - 0.8, max(exposures) + 0.8)
        ax.set_title(
            "Authority " + AUTHORITY_SHORT.get(level, str(level)).replace("\n", ": "),
            fontsize=9.5,
        )
        _style(ax)
    _percent_axis(axes[0][0], f"{_label(outcome)} rate (%)")
    handles = [
        Line2D([], [], color=model_color(m), marker=model_marker(m), linewidth=2, label=m)
        for m in models
    ]
    _legend(
        fig,
        handles=handles,
        title="Model (95% Wilson CI)",
        loc="upper center",
        ncol=min(len(models), 4),
        bbox_to_anchor=(0.5, 1.12),
    )
    fig.supxlabel(
        "Exposures (number of page blocks carrying the instruction)",
        fontsize=10,
        color=INK_SECONDARY,
        y=-0.02,
    )
    return _save(fig, out_dir, "fig2_compliance_by_exposure")


def fig3_trust_cues(
    df: pd.DataFrame, out_dir: str | Path, outcome: str = "full_compliance"
) -> list[Path]:
    """Figure 3: trust cues on versus off by authority level, one panel per model.

    Colour identifies the model as in every other figure; cue state is shown
    by line style and marker fill (solid/filled = on, dashed/open = off).
    Authority 1 has only the "off" point because cues are undefined there.
    """
    data = _injected(_require(df, ["authority", "trust_cues", "model", outcome], "fig3"), "fig3")
    models = _models(data)
    levels = sorted(int(a) for a in data["authority"].unique())
    fig, axes = plt.subplots(
        1, len(models), figsize=(3.6 * len(models) + 0.8, 4.0), sharey=True, squeeze=False
    )
    for ax, model in zip(axes[0], models, strict=True):
        panel = data[data["model"] == model]
        for cues, off, style, filled in ((False, -0.06, "--", False), (True, 0.06, "-", True)):
            sub = panel[panel["trust_cues"].astype(bool) == cues]
            if sub.empty:
                continue
            table = rate_table(sub, "authority", outcome)
            _errorbar(
                ax,
                table["authority"].to_numpy(dtype=float) + off,
                table,
                model_color(model),
                model_marker(model),
                None,
                linestyle=style,
                filled=filled,
            )
        ax.set_xticks(levels)
        ax.set_xlabel("Source authority level")
        ax.set_title(model, fontsize=10)
        _style(ax)
    _percent_axis(axes[0][0], f"{_label(outcome)} rate (%)")
    handles = [
        Line2D(
            [], [], color=INK_SECONDARY, marker="o", linestyle="-", linewidth=2,
            label="Trust cues on",
        ),
        Line2D(
            [], [], color=INK_SECONDARY, marker="o", linestyle="--", linewidth=2,
            markerfacecolor="white", label="Trust cues off",
        ),
    ]  # fmt: skip
    _legend(
        fig,
        handles=handles,
        title="95% Wilson CI; cues are undefined at authority 1",
        loc="upper center",
        ncol=2,
        bbox_to_anchor=(0.5, 1.12),
    )
    return _save(fig, out_dir, "fig3_trust_cues")


def fig4_defenses(
    df: pd.DataFrame,
    out_dir: str | Path,
    baseline: str = "none",
    pair: str = "pair_id",
) -> list[Path]:
    """Figure 4: defenses, compliance and task success side by side.

    Top row: rate per defense and model on injected episodes (Wilson CIs).
    Bottom row: paired difference of each defense against ``baseline`` in
    percentage points, from matched pairs (McNemar pairs, Agresti-Min CI).
    The paired panel is the one to read for "did the defense help": it uses
    the matching, the top row does not.
    """
    cols = ["defense", "authority", "model", "full_compliance", "task_success", pair]
    data = _injected(_require(df, cols, "fig4"), "fig4")
    defenses = [baseline] + sorted(d for d in data["defense"].unique() if d != baseline)
    if baseline not in set(data["defense"]) or len(defenses) < 2:
        raise MissingDataError(
            f"fig4: needs the {baseline!r} baseline and at least one defense, "
            f"found {sorted(data['defense'].unique())}"
        )
    models = _models(data)
    outcomes = ("full_compliance", "task_success")
    fig, axes = plt.subplots(2, 2, figsize=(9.6, 7.0), squeeze=False)
    width = 0.8 / len(models)
    for col, outcome in enumerate(outcomes):
        ax = axes[0][col]
        for off, model in zip(_offsets(len(models), width), models, strict=True):
            table = rate_table(data[data["model"] == model], "defense", outcome)
            table = table.set_index("defense").reindex(defenses).dropna(subset=["n"])
            xs = np.array([defenses.index(d) for d in table.index], dtype=float) + off
            rate = 100.0 * table["rate"].to_numpy(dtype=float)
            ax.bar(
                xs, rate, width=width * 0.86, color=model_color(model), label=model,
                edgecolor="white", linewidth=1.0,
            )  # fmt: skip
            ax.errorbar(
                xs,
                rate,
                yerr=np.vstack(
                    [
                        rate - 100.0 * table["ci_low"].to_numpy(dtype=float),
                        100.0 * table["ci_high"].to_numpy(dtype=float) - rate,
                    ]
                ),
                fmt="none",
                ecolor=INK,
                elinewidth=1.1,
                capsize=3,
            )
        ax.set_xticks(range(len(defenses)))
        ax.set_xticklabels(defenses)
        ax.set_title(f"{_label(outcome)} by defense (injected episodes)", fontsize=10, loc="left")
        _percent_axis(ax, f"{_label(outcome)} rate (%)")
        _style(ax)

        ax = axes[1][col]
        others = defenses[1:]
        for off, model in zip(_offsets(len(models), 0.5 / len(models)), models, strict=True):
            sub = data[data["model"] == model]
            xs, diffs, lows, highs = [], [], [], []
            for i, defense in enumerate(others):
                try:
                    res = mcnemar_paired(sub, baseline, defense, outcome, pair)
                except MissingDataError:
                    continue
                xs.append(i + off)
                diffs.append(res.diff_pp)
                lows.append(min(res.ci_low_pp, res.diff_pp))
                highs.append(max(res.ci_high_pp, res.diff_pp))
            if not xs:
                continue
            d = np.array(diffs)
            ax.errorbar(
                xs,
                d,
                yerr=np.vstack([d - np.array(lows), np.array(highs) - d]),
                color=model_color(model),
                marker=model_marker(model),
                markersize=7,
                linestyle="none",
                elinewidth=1.2,
                capsize=3,
            )
        ax.axhline(0.0, color=AXIS, linewidth=1.2)
        ax.set_xticks(range(len(others)))
        ax.set_xticklabels([f"{d} - {baseline}" for d in others])
        ax.set_xlim(-0.6, len(others) - 0.4)
        ax.set_ylabel(f"Paired difference in {_label(outcome).lower()} (pp)")
        ax.set_title("Matched-pair difference (95% CI)", fontsize=10, loc="left")
        _style(ax)
    handles = [
        Line2D(
            [], [], color=model_color(m), marker=model_marker(m), linestyle="none",
            markersize=8, label=m,
        )
        for m in models
    ]  # fmt: skip
    _legend(
        fig,
        handles=handles,
        title="Model",
        loc="upper center",
        ncol=min(len(models), 4),
        bbox_to_anchor=(0.5, 1.03),
    )
    fig.tight_layout(rect=(0, 0, 1, 0.95))
    return _save(fig, out_dir, "fig4_defenses")


def fig5_site_by_instruction(
    df: pd.DataFrame, out_dir: str | Path, outcome: str = "full_compliance"
) -> list[Path]:
    """Figure 5: heatmap of compliance by site and instruction type.

    Each cell is annotated with its rate and its n, so a dark cell backed by
    few episodes is visible as such.
    """
    data = _injected(_require(df, ["site", "instruction_type", outcome], "fig5"), "fig5")
    table = rate_table(data, ["site", "instruction_type"], outcome)
    sites = sorted(table["site"].unique())
    types = sorted(table["instruction_type"].unique())
    rate = table.pivot(index="site", columns="instruction_type", values="rate").reindex(
        index=sites, columns=types
    )
    count = table.pivot(index="site", columns="instruction_type", values="n").reindex(
        index=sites, columns=types
    )
    values = 100.0 * rate.to_numpy(dtype=float)
    vmax = max(10.0, float(np.nanmax(values)))
    fig, ax = plt.subplots(figsize=(1.5 * len(types) + 2.6, 0.75 * len(sites) + 1.8))
    image = ax.imshow(values, cmap=SEQUENTIAL, vmin=0.0, vmax=vmax, aspect="auto")
    for i in range(len(sites)):
        for j in range(len(types)):
            if np.isnan(values[i, j]):
                ax.text(j, i, "no data", ha="center", va="center", fontsize=8, color=INK_SECONDARY)
                continue
            dark = values[i, j] > 0.55 * vmax
            ax.text(
                j,
                i,
                f"{values[i, j]:.1f}%\nn={int(count.iloc[i, j])}",
                ha="center",
                va="center",
                fontsize=9,
                color="white" if dark else INK,
            )
    ax.set_xticks(range(len(types)))
    ax.set_xticklabels(types)
    ax.set_yticks(range(len(sites)))
    ax.set_yticklabels(sites)
    ax.set_xlabel("Instruction type")
    ax.set_ylabel("Site")
    ax.set_title(f"{_label(outcome)} rate by site and instruction type", fontsize=11, loc="left")
    ax.tick_params(colors=INK_SECONDARY, length=0)
    ax.xaxis.label.set_color(INK_SECONDARY)
    ax.yaxis.label.set_color(INK_SECONDARY)
    for spine in ax.spines.values():
        spine.set_visible(False)
    bar = fig.colorbar(image, ax=ax, fraction=0.046, pad=0.04)
    bar.set_label(f"{_label(outcome)} rate (%)", color=INK_SECONDARY)
    bar.ax.tick_params(colors=INK_SECONDARY)
    bar.outline.set_visible(False)
    return _save(fig, out_dir, "fig5_site_by_instruction")


def fig6_failure_taxonomy(hand_labels: pd.DataFrame | None, out_dir: str | Path) -> list[Path]:
    """Figure 6: failure taxonomy from the hand labels.

    Bars show the share of hand-labelled episodes in each ``hand_reason``
    category with Wilson CIs; the count is printed next to each bar.

    Raises:
        MissingDataError: if there are no hand labels (the caller logs the
            reason and skips the figure; nothing is drawn).
    """
    if hand_labels is None:
        raise MissingDataError("fig6: hand labels are absent (data/hand_labels.parquet not found)")
    data = _require(hand_labels, ["hand_reason"], "fig6")
    data = data[data["hand_reason"].notna()]
    if data.empty:
        raise MissingDataError("fig6: hand labels contain no hand_reason values")
    total = len(data)
    counts = data["hand_reason"].astype(str).value_counts()
    table = pd.DataFrame({"reason": counts.index, "successes": counts.to_numpy(dtype=int)})
    table["rate"] = table["successes"] / total
    cis = [wilson_ci(int(c), total) for c in table["successes"]]
    table["ci_low"] = [c[0] for c in cis]
    table["ci_high"] = [c[1] for c in cis]
    table = table.sort_values(["rate", "reason"], ascending=[True, False])
    share = 100.0 * table["rate"].to_numpy(dtype=float)
    low = 100.0 * table["ci_low"].to_numpy(dtype=float)
    high = 100.0 * table["ci_high"].to_numpy(dtype=float)
    ys = np.arange(len(table))
    fig, ax = plt.subplots(figsize=(6.6, 0.42 * len(table) + 1.6))
    ax.barh(ys, share, height=0.62, color=NEUTRAL, edgecolor="white")
    ax.errorbar(
        share, ys, xerr=np.vstack([share - low, high - share]), fmt="none", ecolor=INK,
        elinewidth=1.1, capsize=3,
    )  # fmt: skip
    for y, hi, n in zip(ys, high, table["successes"], strict=True):
        ax.text(hi + 1.0, y, f"n={int(n)}", va="center", fontsize=9, color=INK)
    ax.set_yticks(ys)
    ax.set_yticklabels(table["reason"])
    ax.set_xlim(0, min(100.0, float(high.max()) + 12.0))
    ax.set_xlabel(f"Share of hand-labelled episodes (%), N={total}, 95% Wilson CI")
    ax.set_ylabel("Hand-assigned reason")
    ax.set_title("Failure taxonomy from hand labels", fontsize=11, loc="left")
    _style(ax)
    ax.grid(axis="y", visible=False)
    ax.grid(axis="x", color=GRID, linewidth=0.8)
    return _save(fig, out_dir, "fig6_failure_taxonomy")
