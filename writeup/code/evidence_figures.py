"""Figures of the write-up evidence, drawn from the tables in ``writeup/results`` (stage W1).

Every figure reads only CSV and JSON files that ``evidence_tables.py`` wrote, so a figure
and its table always agree and a figure can be redrawn without the cache. Each figure is
saved as PDF (for the paper) and PNG (for reading on screen) under ``writeup/figures``.

Conventions (FACTS F-32): labelled axes with units, English text, a scale bar on maps.
Colour follows the job of the data: one blue ramp for magnitudes, blue against red around
a grey midpoint for values above and below a reference, and two categorical hues (blue,
orange) next to greys. A series is never told apart by colour alone: it also has its own
marker shape, fill or position, and every figure has its table.
"""

from __future__ import annotations

import json
import warnings
from typing import Any

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from evidence_paths import FIGURES, RESULTS  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap, PowerNorm, TwoSlopeNorm  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.patches import Patch, Rectangle  # noqa: E402
from matplotlib.ticker import FuncFormatter, MultipleLocator  # noqa: E402

INK = "#191919"
INK_SOFT = "#666666"
GRID = "#e7e7e7"
AXIS = "#c2c2c2"
BLUE = "#257de0"
ORANGE = "#d9541a"
GREY = "#767676"
FIT_GREY = "#949494"
BLUES = LinearSegmentedColormap.from_list(
    "blues", ["#eaf3fe", "#cce3fd", "#84b9f3", "#338ced", "#1b64be", "#0e3d7e"]
)
DIVERGING = LinearSegmentedColormap.from_list(
    "diverging", ["#0e3d7e", "#338ced", "#b6d5f8", "#efefef", "#f6b8b8", "#dc3c3d", "#8f1d1e"]
)
WIDTH = 5.9  # inches: text width of an A4 page with 3 cm margins
DPI = 300
SMALL = 6.3  # points: annotations and dense tick labels

# label, column prefix in baseline_comparison.csv, colour, marker, hollow
SERIES = (
    ("held-out model", "ens", BLUE, "o", False),
    ("excess energy", "physics", ORANGE, "s", False),
    ("received level", "level", INK_SOFT, "^", True),
    ("constant", "constant", GREY, "D", False),
)

# Schematic coastline of South Africa: approximate positions of coastal landmarks from the
# Orange River mouth round the Cape to Kosi Bay, typed by hand. For orientation only; it is
# not survey data and no map data set is used.
COAST = [
    (16.45, -28.63),
    (16.87, -29.25),
    (17.27, -30.30),
    (17.88, -31.25),
    (18.23, -31.82),
    (18.30, -32.09),
    (18.33, -32.31),
    (17.85, -32.83),
    (17.93, -33.07),
    (18.15, -33.35),
    (18.44, -33.73),
    (18.43, -33.90),
    (18.38, -33.92),
    (18.35, -34.05),
    (18.47, -34.36),
    (18.43, -34.19),
    (18.43, -34.14),
    (18.47, -34.11),
    (18.82, -34.12),
    (18.87, -34.16),
    (18.83, -34.39),
    (19.23, -34.42),
    (19.30, -34.63),
    (20.00, -34.83),
    (20.85, -34.47),
    (21.42, -34.38),
    (22.15, -34.18),
    (23.06, -34.08),
    (23.37, -34.06),
    (23.90, -34.02),
    (24.83, -34.21),
    (24.92, -34.05),
    (25.03, -33.97),
    (25.70, -34.03),
    (25.62, -33.96),
    (25.63, -33.86),
    (25.68, -33.78),
    (25.85, -33.72),
    (26.30, -33.76),
    (26.47, -33.77),
    (26.90, -33.60),
    (27.91, -33.02),
    (28.38, -32.68),
    (29.55, -31.63),
    (30.23, -31.05),
    (30.45, -30.74),
    (30.75, -30.29),
    (31.03, -29.87),
    (31.21, -29.54),
    (31.50, -29.22),
    (32.10, -28.80),
    (32.42, -28.38),
    (32.68, -27.54),
    (32.88, -26.86),
]
# title, longitudes, latitudes, scale bar in km, corner of the scale bar, tick steps (x, y)
REGIONS = [
    ("West coast and\nCape Peninsula", (17.0, 18.9), (-34.4, -32.8), 50, "upper left", (0.5, 0.5)),
    ("St Francis Bay and Algoa Bay", (24.7, 26.5), (-34.4, -33.6), 20, "lower left", (0.5, 0.2)),
    ("KwaZulu-Natal\ncoast", (30.6, 32.6), (-30.3, -28.4), 50, "lower right", (0.5, 0.5)),
]
TWO_POSITION_STATION = 13  # its deployment has two candidate coordinates in stations.csv


def style() -> None:
    plt.rcParams.update(
        {
            "font.family": "DejaVu Sans",
            "font.size": 7.5,
            "axes.titlesize": 8,
            "axes.titleweight": "bold",
            "axes.titlelocation": "left",
            "axes.labelsize": 7.5,
            "axes.labelcolor": INK_SOFT,
            "axes.edgecolor": AXIS,
            "axes.linewidth": 0.7,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "axes.grid": True,
            "axes.axisbelow": True,
            "grid.color": GRID,
            "grid.linewidth": 0.6,
            "xtick.color": INK_SOFT,
            "ytick.color": INK_SOFT,
            "xtick.labelsize": 7,
            "ytick.labelsize": 7,
            "xtick.major.size": 2.5,
            "ytick.major.size": 2.5,
            "xtick.major.width": 0.6,
            "ytick.major.width": 0.6,
            "text.color": INK,
            "legend.fontsize": 7,
            "legend.frameon": False,
            "lines.linewidth": 1.4,
            "lines.markersize": 4.5,
            "hatch.linewidth": 0.5,
            "figure.dpi": 100,
            "savefig.dpi": DPI,
            "pdf.fonttype": 42,
        }
    )


def save(fig: Any, name: str) -> None:
    """Write ``<name>.pdf`` and ``<name>.png`` without timestamps, so reruns are identical."""
    FIGURES.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIGURES / f"{name}.pdf", metadata={"CreationDate": None, "ModDate": None})
    fig.savefig(FIGURES / f"{name}.png", metadata={"Software": None})
    plt.close(fig)


def table(name: str) -> pd.DataFrame:
    return pd.read_csv(RESULTS / name)


def table_json(name: str) -> Any:
    return json.loads((RESULTS / name).read_text(encoding="utf-8"))


def _inch_axes(fig: Any, x: float, y_top: float, width: float, height: float) -> Any:
    """Axes ``x`` inches from the left edge and ``y_top`` inches below the top edge."""
    total_w, total_h = fig.get_size_inches()
    return fig.add_axes(
        (x / total_w, 1.0 - (y_top + height) / total_h, width / total_w, height / total_h)
    )


def _inch_text(fig: Any, x: float, y_top: float, text: str, **kwargs: Any) -> None:
    """Text anchored ``x`` inches from the left edge and ``y_top`` inches below the top edge."""
    total_w, total_h = fig.get_size_inches()
    fig.text(x / total_w, 1.0 - y_top / total_h, text, **kwargs)


def _marks(
    ax: Any,
    x: Any,
    y: Any,
    low: Any = None,
    high: Any = None,
    *,
    colour: str,
    horizontal: bool = True,
    marker: str = "o",
    hollow: bool = False,
    size: float = 4.5,
    label: str | None = None,
) -> None:
    """Markers with optional interval whiskers along x (``horizontal``) or along y."""
    x, y = np.atleast_1d(np.asarray(x, dtype=float)), np.atleast_1d(np.asarray(y, dtype=float))
    if low is not None and high is not None:
        low, high = np.atleast_1d(np.asarray(low, float)), np.atleast_1d(np.asarray(high, float))
        if horizontal:
            ax.hlines(y, low, high, color=colour, linewidth=1.0, zorder=2)
        else:
            ax.vlines(x, low, high, color=colour, linewidth=1.0, zorder=2)
    ax.plot(
        x,
        y,
        marker,
        color=colour,
        markerfacecolor="white" if hollow else colour,
        markeredgewidth=0.9,
        markersize=size,
        linestyle="none",
        label=label,
        zorder=3,
    )


def _handle(label: str, colour: str, marker: str, hollow: bool = False, size: float = 4.5) -> Any:
    return Line2D(
        [],
        [],
        marker=marker,
        color=colour,
        markerfacecolor="white" if hollow else colour,
        markeredgewidth=0.9,
        markersize=size,
        linestyle="none",
        label=label,
    )


def _overlap(a: tuple[float, float, float, float], b: tuple[float, float, float, float]) -> float:
    width = min(a[2], b[2]) - max(a[0], b[0])
    height = min(a[3], b[3]) - max(a[1], b[1])
    return width * height if width > 0.0 and height > 0.0 else 0.0


def place_labels(
    ax: Any,
    points: Any,
    texts: list[str],
    *,
    size: float = SMALL,
    gap: float = 4.5,
    radius: float = 3.6,
    **kwargs: Any,
) -> None:
    """Label points so that labels avoid the markers, each other and the edge of the axes.

    Greedy and deterministic: the points are taken in the given order, and a label takes
    the first of eight positions around its point (right, left, above, below, then the
    diagonals) that overlaps nothing placed so far, or the one that overlaps least. Sizes
    are estimated from the character count, so the result does not depend on a renderer.
    """
    fig = ax.figure
    fig.canvas.draw()  # settles the position of the axes
    scale = 72.0 / fig.dpi
    xy = ax.transData.transform(np.asarray(points, dtype=float).reshape(-1, 2)) * scale
    frame = ax.get_window_extent()
    inside = (frame.x0 * scale, frame.y0 * scale, frame.x1 * scale, frame.y1 * scale)
    taken = [(x - radius, y - radius, x + radius, y + radius) for x, y in xy]
    width_of = 0.58 * size
    height = 1.25 * size
    choices = [(1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)]
    where = np.asarray(points, dtype=float).reshape(-1, 2)
    for (x, y), text, point in zip(xy, texts, where, strict=True):
        width = width_of * len(text)
        best: tuple[float, tuple[int, int], tuple[float, float, float, float]] | None = None
        for dx, dy in choices:
            cx = x + dx * (gap + width / 2.0)
            cy = y + dy * (gap + height / 2.0)
            box = (cx - width / 2.0, cy - height / 2.0, cx + width / 2.0, cy + height / 2.0)
            cost = sum(_overlap(box, other) for other in taken)
            cost += width * height - _overlap(box, inside)  # the part outside the axes
            if best is None or cost < best[0] - 1e-9:
                best = (cost, (dx, dy), box)
            if cost <= 1e-9:
                break
        assert best is not None
        _, (dx, dy), box = best
        taken.append(box)
        note = ax.annotate(
            text,
            (point[0], point[1]),
            xytext=(dx * gap, dy * gap),
            textcoords="offset points",
            ha={1: "left", -1: "right", 0: "center"}[dx],
            va={1: "bottom", -1: "top", 0: "center"}[dy],
            fontsize=size,
            zorder=6,
            **kwargs,
        )
        note.set_in_layout(False)


# --- 1. held-out design -------------------------------------------------------------------------


def fig_design() -> None:
    """Which days of each station the held-out model was trained on, and which were held out."""
    design = table("holdout_design.csv")
    days = table("holdout_days.csv")
    days["day"] = pd.to_datetime(days["day"])
    # role -> (upper edge, lower edge of the mark within the lane, colour, z-order)
    lanes = {
        "fit": (-0.36, 0.36, FIT_GREY, 2),
        "selection_period": (0.03, 0.36, ORANGE, 3),
        "selection_station": (0.03, 0.36, ORANGE, 3),
        "heldout_period": (-0.36, -0.03, BLUE, 4),
        "heldout_station": (-0.36, -0.03, BLUE, 4),
    }
    fig, ax = plt.subplots(figsize=(WIDTH, 3.1), layout="constrained")
    sites = design["site_id"].tolist()
    for position, site in enumerate(sites):
        part = days[days["site_id"] == site]
        for role, (upper, lower, colour, order) in lanes.items():
            own = part[part["design_role"] == role]
            if len(own):
                ax.vlines(
                    own["day"],
                    position + upper,
                    position + lower,
                    color=colour,
                    linewidth=0.5,
                    zorder=order,
                )
    labels = [f"{row['site_id']} {row['station']}" for row in design.to_dict("records")]
    ax.set_yticks(range(len(sites)), labels)
    ax.set_ylim(len(sites) - 0.4, -0.6)
    ax.set_xlabel("Date on the export clock (time zone unverified)")
    ax.grid(axis="y", visible=False)
    handles = [
        Patch(facecolor=BLUE, label="held out in this study (upper half of a lane)"),
        Patch(facecolor=ORANGE, label="used to select the model (lower half)"),
        Patch(facecolor=FIT_GREY, label="training of the held-out model (full lane)"),
    ]
    fig.legend(handles=handles, loc="outside lower center", ncol=2, handlelength=1.2)
    ax.set_title("Recording days with a usable 15-minute window, by role in the design")
    save(fig, "fig_holdout_design")


# --- 2. controlled evidence ---------------------------------------------------------------------


def fig_controlled() -> None:
    curve = table("calibration_curve.csv")
    bins = table("controlled_by_bin.csv")
    wide = table("baseline_comparison.csv")
    fig = plt.figure(figsize=(WIDTH, 5.0), layout="constrained")
    grid = fig.add_gridspec(2, 2, height_ratios=[1.0, 1.25], width_ratios=[1.0, 1.3])

    ax = fig.add_subplot(grid[0, 0])
    ax.plot([0, 1], [0, 1], color=AXIS, linewidth=0.9, zorder=1)
    for tier, colour, marker, label in (
        ("station", BLUE, "o", "held-out stations"),
        ("period", ORANGE, "s", "held-out weeks"),
    ):
        part = curve[(curve["variant"] == "v6-mix") & (curve["tier"] == tier)]
        ax.plot(
            part["mean_pred"],
            part["mean_true"],
            marker=marker,
            color=colour,
            markersize=3.8,
            linewidth=1.1,
            label=label,
        )
    ax.set_xlabel("Predicted share (mean of a tenth of the windows)")
    ax.set_ylabel("True share (mean)")
    ax.set_xlim(-0.02, 1.02)
    ax.set_ylim(-0.02, 1.02)
    ax.set_aspect("equal")
    ax.legend(loc="lower right", handlelength=1.6, borderaxespad=0.2)
    ax.set_title("a  Calibration (v6-mix)")

    offsets = np.linspace(-0.27, 0.27, len(SERIES))
    ax = fig.add_subplot(grid[0, 1])
    part = bins[bins["variant"] == "v6-mix"]
    order = list(dict.fromkeys(part["true_share_bin"]))
    y = np.arange(len(order))
    for (label, _, colour, marker, hollow), offset in zip(SERIES, offsets, strict=True):
        own = part[part["model"] == label].set_index("true_share_bin").loc[order]
        _marks(
            ax,
            own["rmse"],
            y + offset,
            own["rmse_low"],
            own["rmse_high"],
            colour=colour,
            marker=marker,
            hollow=hollow,
            size=3.8,
        )
    ax.set_yticks(y, order)
    ax.set_ylim(len(order) - 0.5, -0.5)
    ax.set_ylabel("True share of the window")
    ax.set_xlabel("RMSE of the share")
    ax.set_xlim(left=0.0)
    ax.grid(axis="y", visible=False)
    for edge in y[:-1] + 0.5:
        ax.axhline(edge, color=GRID, linewidth=0.6, zorder=1)
    ax.set_title("b  Error by true share (v6-mix)")

    ax = fig.add_subplot(grid[1, :])
    part = wide[wide["tier"] == "mean"].reset_index(drop=True)
    y = np.arange(len(part))
    for (_, prefix, colour, marker, hollow), offset in zip(SERIES, offsets, strict=True):
        _marks(
            ax,
            part[f"{prefix}_one_minus_rmse"],
            y + offset,
            part[f"{prefix}_ci_low"],
            part[f"{prefix}_ci_high"],
            colour=colour,
            marker=marker,
            hollow=hollow,
            size=3.8,
        )
    names = [f"{name} (model's own)" if name == "v6-mix" else name for name in part["variant"]]
    ax.set_yticks(y, names)
    ax.set_ylim(len(part) - 0.5, -0.5)
    ax.set_xlabel("1 − RMSE of the share, mean of the two held-out sets")
    ax.set_xlim(0.5, 1.0)
    ax.grid(axis="y", visible=False)
    for edge in y[:-1] + 0.5:
        ax.axhline(edge, color=GRID, linewidth=0.6, zorder=1)
    ax.set_title("c  All frozen simulator variants")
    handles = [
        _handle(label, colour, marker, hollow) for label, _, colour, marker, hollow in SERIES
    ]
    handles.append(Line2D([], [], color=INK_SOFT, linewidth=1.0, label="95% interval"))
    fig.legend(handles=handles, loc="outside lower center", ncol=5, handletextpad=0.3)
    save(fig, "fig_controlled")


# --- 3. real windows ----------------------------------------------------------------------------

SIDES = (
    ("held-out", BLUE, "o", -0.17, "held out in this study"),
    ("selection", ORANGE, "s", 0.17, "used to select the model (first split)"),
)


def fig_real_station() -> None:
    stations = table("real_by_station.csv")
    stations = stations[stations["tier"] != "all"].copy()
    stations["side"] = np.where(stations["tier"].str.startswith("heldout"), "held-out", "selection")
    order = sorted(stations["site_id"].unique())
    names = {
        int(r["site_id"]): f"{int(r['site_id'])} {r['station']}"
        for r in stations.to_dict("records")
    }
    panels = [
        ("share", "Mean predicted share", "a  Vessel-like share"),
        ("active_10", "Fraction with share ≥ 0.1", "b  Active windows"),
        ("level_db_q50", "Median, dB (export convention)", "c  Total level"),
    ]
    fig, axes = plt.subplots(1, 3, figsize=(WIDTH, 3.2), sharey=True, layout="constrained")
    for ax, (column, xlabel, title) in zip(axes, panels, strict=True):
        for side, colour, marker, offset, _ in SIDES:
            part = stations[stations["side"] == side]
            y = np.array([order.index(site) for site in part["site_id"]]) + offset
            reliable = part["ci_reliable"].to_numpy(bool)
            for mask, hollow in ((reliable, False), (~reliable, True)):
                if mask.any():
                    own = part[mask]
                    _marks(
                        ax,
                        own[column],
                        y[mask],
                        own[f"{column}_low"],
                        own[f"{column}_high"],
                        colour=colour,
                        marker=marker,
                        hollow=hollow,
                    )
        ax.set_xlabel(xlabel)
        ax.set_title(title)
        ax.grid(axis="y", visible=False)
    axes[0].set_xlim(left=0.0)
    axes[1].set_xlim(left=-0.005)
    axes[0].set_yticks(range(len(order)), [names[site] for site in order])
    axes[0].set_ylim(len(order) - 0.5, -0.5)
    handles = [_handle(label, colour, marker) for _, colour, marker, _, label in SIDES]
    handles.append(_handle("fewer than 5 days: interval unreliable", INK_SOFT, "s", hollow=True))
    fig.legend(handles=handles, loc="outside lower center", ncol=2)
    save(fig, "fig_real_station")


def fig_real_time() -> None:
    hours = table("real_by_hour.csv")
    weekdays = table("real_by_weekday.csv")
    stations = table("real_by_station.csv")
    overall = stations[stations["tier"] == "all"]
    chosen = overall[overall["n_days"] >= 14].sort_values("site_id")
    sites = chosen["site_id"].tolist()
    shown = hours[hours["site_id"].isin(sites)]["share_high"].max()
    shown = max(shown, weekdays[weekdays["site_id"].isin(sites)]["share_high"].max())
    top = float(np.ceil(shown / 0.02) * 0.02)
    columns = 4
    rows = int(np.ceil(len(sites) / columns))
    fig = plt.figure(figsize=(WIDTH, 2.55 * rows + 0.5), layout="constrained")
    upper, lower = fig.subfigures(2, 1)
    by_hour = upper.subplots(rows, columns, sharex=True, sharey=True, squeeze=False)
    by_day = lower.subplots(rows, columns, sharex=True, sharey=True, squeeze=False)
    for index, site in enumerate(sites):
        name = f"{site} {chosen.loc[chosen['site_id'] == site, 'station'].iloc[0]}"
        ax = by_hour[index // columns][index % columns]
        part = hours[hours["site_id"] == site].sort_values("hour")
        ax.fill_between(
            part["hour"], part["share_low"], part["share_high"], color=BLUE, alpha=0.2, linewidth=0
        )
        for edge in ("share_low", "share_high"):  # the band's edge stays visible on white
            ax.plot(part["hour"], part[edge], color=BLUE, linewidth=0.4, alpha=0.8)
        ax.plot(part["hour"], part["share"], color=BLUE, linewidth=1.2)
        ax.set_xticks([0, 6, 12, 18, 23])
        ax.set_ylim(0.0, top)
        ax.set_title(name, fontsize=7, fontweight="normal")
        ax = by_day[index // columns][index % columns]
        part = weekdays[weekdays["site_id"] == site].sort_values("weekday_index")
        reliable = part["ci_reliable"].to_numpy(bool)
        for mask, hollow in ((reliable, False), (~reliable, True)):
            own = part[mask]
            _marks(
                ax,
                own["weekday_index"],
                own["share"],
                own["share_low"],
                own["share_high"],
                colour=BLUE,
                horizontal=False,
                hollow=hollow,
                size=3.8,
            )
        ax.set_xticks(range(7), ["Mo", "Tu", "We", "Th", "Fr", "Sa", "Su"])
        ax.set_xlim(-0.6, 6.6)
        ax.set_ylim(0.0, top)
        ax.tick_params(axis="x", labelsize=SMALL)
        ax.set_title(name, fontsize=7, fontweight="normal")
    for index in range(len(sites), rows * columns):
        by_hour[index // columns][index % columns].set_visible(False)
        by_day[index // columns][index % columns].set_visible(False)
    label = {"fontsize": 7.5, "color": INK_SOFT}
    upper.supylabel("Mean predicted share", **label)
    lower.supylabel("Mean predicted share", **label)
    upper.supxlabel("a  Hour of the day on the export clock (time zone unverified)", **label)
    lower.supxlabel(
        "b  Day of the week on the export clock; a day without a mark has no evaluated "
        "window;\nhollow marks: fewer than 5 days, interval unreliable",
        **label,
    )
    save(fig, "fig_real_time")


# --- 4. case studies ----------------------------------------------------------------------------

CASE_TITLES = {
    "clear_event": "strong activity",
    "weak_activity": "weak activity",
    "interference_like": "possible interference",
    "missing_data": "missing data",
    "members_disagree": "failure: members disagree",
    "controlled_miss": "failure: missed addition",
}
CONTRIBUTION_TOP = 0.1  # colour scale of the per-cell contributions ends here


def _band_ticks(ax: Any, bands: np.ndarray) -> None:
    wanted = [31.6, 100.0, 316.2, 1000.0, 3162.3, 7943.3]
    positions = [int(np.argmin(np.abs(bands - hz))) for hz in wanted]
    ax.set_yticks(positions, ["31.6", "100", "316", "1k", "3.2k", "7.9k"])


def _case_text(case: dict[str, Any]) -> str:
    when = str(case["start_export_clock"]).replace("T", " ")[:16]
    lines = [f"{case['station']}, {when}"]
    if int(case["valid_minutes"]) < 15:
        lines[0] += f", {int(case['valid_minutes'])} valid min"
    lines.append(f"predicted share {case['share']:.2f}")
    lines.append(f"network {case['share_nn']:.2f}, trees {case['share_gbdt']:.2f}")
    if np.isnan(case["true_share"]):
        lines.append(f"energy baseline {case['excess_energy']:.2f}; real window")
    else:
        lines.append(f"true share {case['true_share']:.2f}; simulated addition")
    return "\n".join(lines)


def fig_cases() -> None:
    cases = table("case_studies.csv")
    cells = table("case_windows.csv")
    columns = 3
    rows = int(np.ceil(len(cases) / columns))
    left, right, top, bottom = 0.46, 0.05, 0.05, 0.80
    gap_x, pair_gap = 0.42, 0.07
    text_h, image_h, below_h = 0.80, 1.0, 0.36
    cell_w = (WIDTH - left - right - (columns - 1) * gap_x) / columns
    image_w = (cell_w - pair_gap) / 2.0
    row_h = text_h + image_h + below_h
    fig = plt.figure(figsize=(WIDTH, top + rows * row_h + bottom), layout="none")
    level_cmap = DIVERGING.copy()
    level_cmap.set_bad("white")
    level_image = contribution_image = None
    for number, case in enumerate(cases.to_dict("records")):
        x0 = left + (number % columns) * (cell_w + gap_x)
        y0 = top + (number // columns) * row_h
        own = cells[cells["case"] == case["case"]]
        bands = np.sort(own["band_hz"].unique())
        level = own.pivot(index="band_hz", columns="minute", values="level_db").to_numpy()
        contribution = own.pivot(
            index="band_hz", columns="minute", values="nn_contribution"
        ).to_numpy()
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", RuntimeWarning)  # a band without any valid minute
            relative = level - np.nanmedian(level, axis=1, keepdims=True)
        _inch_text(
            fig,
            x0,
            y0,
            f"{case['number']}  {CASE_TITLES[case['case']]}",
            fontsize=7.5,
            fontweight="bold",
            va="top",
        )
        _inch_text(fig, x0, y0 + 0.15, _case_text(case), fontsize=SMALL, va="top", linespacing=1.3)
        pair = []
        for position, caption in enumerate(("level", "attribution")):
            x = x0 + position * (image_w + pair_gap)
            _inch_text(
                fig, x, y0 + text_h - 0.03, caption, fontsize=SMALL, color=INK_SOFT, va="bottom"
            )
            ax = _inch_axes(fig, x, y0 + text_h, image_w, image_h)
            ax.grid(visible=False)
            ax.set_xticks([1, 5, 10, 15])
            ax.tick_params(labelsize=6, length=2)
            ax.set_xlabel("Minute", fontsize=SMALL, labelpad=1.5)
            for spine in ("top", "right"):
                ax.spines[spine].set_visible(True)
            pair.append(ax)
        extent = (0.5, 15.5, -0.5, len(bands) - 0.5)
        level_image = pair[0].imshow(
            relative,
            origin="lower",
            aspect="auto",
            cmap=level_cmap,
            norm=TwoSlopeNorm(0.0, -15.0, 15.0),
            interpolation="nearest",
            extent=extent,
        )
        contribution_image = pair[1].imshow(
            contribution,
            origin="lower",
            aspect="auto",
            cmap=BLUES,
            norm=PowerNorm(0.5, vmin=0.0, vmax=CONTRIBUTION_TOP),
            interpolation="nearest",
            extent=extent,
        )
        absent = np.flatnonzero(np.isnan(level).all(axis=0)) + 1
        for ax in pair:
            for minute in absent:
                ax.add_patch(
                    Rectangle(
                        (minute - 0.5, -0.5),
                        1.0,
                        len(bands),
                        facecolor="white",
                        edgecolor=GREY,
                        hatch="/////",
                        linewidth=0.0,
                    )
                )
        _band_ticks(pair[0], bands)
        pair[0].set_ylabel("Band (Hz)", fontsize=SMALL, labelpad=1.5)
        pair[1].set_yticks([])
    bar_y = top + rows * row_h + 0.06
    bar_w = 2.35
    bar = _inch_axes(fig, left, bar_y, bar_w, 0.09)
    fig.colorbar(level_image, cax=bar, orientation="horizontal", extend="both")
    bar.set_xlabel("Level minus the band's median over the window (dB)", fontsize=SMALL)
    bar.tick_params(labelsize=6, length=2)
    bar = _inch_axes(fig, WIDTH - right - bar_w - 0.12, bar_y, bar_w, 0.09)
    fig.colorbar(contribution_image, cax=bar, orientation="horizontal", extend="max")
    bar.set_xticks([0.0, 0.005, 0.02, 0.05, 0.1], ["0", "0.005", "0.02", "0.05", "0.1"])
    bar.set_xlabel("Part of the share the network member assigns to a cell", fontsize=SMALL)
    bar.tick_params(labelsize=6, length=2)
    note = _inch_axes(fig, left, bar_y + 0.50, 0.16, 0.09)
    note.add_patch(
        Rectangle((0, 0), 1, 1, facecolor="white", edgecolor=GREY, hatch="/////", linewidth=0.0)
    )
    note.set_xticks([])
    note.set_yticks([])
    for spine in ("top", "right"):
        note.spines[spine].set_visible(True)
    _inch_text(
        fig,
        left + 0.22,
        bar_y + 0.545,
        "minute without data.  White cells in a level panel: no value.  Times are on the "
        "export clock.",
        fontsize=SMALL,
        color=INK_SOFT,
        va="center",
    )
    save(fig, "fig_case_studies")


# --- 5. controls --------------------------------------------------------------------------------

CONDITION_LABELS = {
    "none": "unchanged",
    "minute_shuffle": "minutes shuffled",
    "time_average": "bands averaged over time",
    "low_bands_only": "bands up to 1 kHz only",
    "high_bands_only": "bands above 1 kHz only",
    "bg_minute_jitter_3": "background jitter 3 dB per minute",
    "bg_minute_jitter_6": "background jitter 6 dB per minute",
    "bg_cell_jitter_3": "background jitter 3 dB per cell",
    "flat_addition": "addition constant over time",
    "flat_matched_addition": "addition constant, background-shaped",
}


def fig_controls() -> None:
    ablations = table("ablations_mean.csv")
    probe = table("contrast_probe_heldout_mean.csv")
    twins = table("contrast_probe_mean.csv")
    twins = twins[twins["model"].str.startswith("twin of")]
    rows = []
    for condition in CONDITION_LABELS:
        source = ablations if condition in set(ablations["condition"]) else probe
        own = source[(source["condition"] == condition) & (source["model"] == "held-out model")]
        rows.append(own.iloc[0])
    held = pd.DataFrame(rows).reset_index(drop=True)
    y = np.arange(len(held))
    fig, axes = plt.subplots(1, 2, figsize=(WIDTH, 3.3), sharey=True, layout="constrained")
    for ax, column, low, high, xlabel, title in (
        (axes[0], "one_minus_rmse", "ci_low", "ci_high", "1 − RMSE of the share", "a  Share"),
        (axes[1], "auc", "auc_low", "auc_high", "ROC AUC of the score", "b  Detection"),
    ):
        for position, condition in enumerate(held["condition"]):
            own = twins[twins["condition"] == condition]
            if len(own):
                _marks(
                    ax,
                    own[column],
                    np.full(len(own), position + 0.2),
                    colour=GREY,
                    marker="D",
                    hollow=True,
                    size=2.8,
                )
        _marks(ax, held[column], y - 0.1, held[low], held[high], colour=BLUE)
        ax.set_xlabel(xlabel)
        ax.set_title(title)
        ax.grid(axis="y", visible=False)
    axes[0].plot(held["best_constant"], y - 0.1, "|", color=INK, markersize=9, markeredgewidth=1.2)
    axes[1].axvline(0.5, color=INK, linewidth=0.8)
    axes[0].set_yticks(y, [CONDITION_LABELS[c] for c in held["condition"]])
    axes[0].set_ylim(len(held) - 0.5, -0.5)
    axes[0].set_xlim(0.35, 1.0)
    axes[1].set_xlim(0.1, 1.0)
    handles = [
        _handle("held-out model on held-out backgrounds and hulls (95% interval)", BLUE, "o"),
        _handle(
            "retrained copies of the eight candidate models on the selection sets",
            GREY,
            "D",
            hollow=True,
            size=2.8,
        ),
        Line2D(
            [],
            [],
            marker="|",
            color=INK,
            linestyle="none",
            markersize=9,
            markeredgewidth=1.2,
            label="best constant of the changed sets (a); AUC of one half (b)",
        ),
    ]
    fig.legend(handles=handles, loc="outside lower center", ncol=1)
    save(fig, "fig_controls")


# --- 6. site map --------------------------------------------------------------------------------


def _status_marker(status: str) -> str:
    """Circle: station held out whole here; diamond: selection station; square: training."""
    if status.startswith("held out"):
        return "o"
    return "D" if status.startswith("selection station") else "s"


def _scale_bar(
    ax: Any, km: float, xlim: tuple[float, float], ylim: tuple[float, float], corner: str
) -> None:
    span_x, span_y = xlim[1] - xlim[0], ylim[1] - ylim[0]
    latitude = ylim[1] - 0.14 * span_y if corner.startswith("upper") else ylim[0] + 0.07 * span_y
    degrees = km / (111.32 * np.cos(np.radians(latitude)))
    x0 = xlim[1] - 0.06 * span_x - degrees if corner.endswith("right") else xlim[0] + 0.06 * span_x
    ax.plot(
        [x0, x0 + degrees],
        [latitude, latitude],
        color=INK,
        linewidth=1.6,
        solid_capstyle="butt",
        zorder=5,
    )
    ax.text(
        x0 + degrees / 2.0,
        latitude + 0.03 * span_y,
        f"{km:g} km",
        ha="center",
        va="bottom",
        fontsize=6,
        zorder=5,
    )


def _degrees(ax: Any, steps: tuple[float, float]) -> None:
    ax.xaxis.set_major_locator(MultipleLocator(steps[0]))
    ax.yaxis.set_major_locator(MultipleLocator(steps[1]))
    ax.xaxis.set_major_formatter(FuncFormatter(lambda value, _: f"{value:g}"))
    ax.yaxis.set_major_formatter(FuncFormatter(lambda value, _: f"{abs(value):g}"))
    ax.tick_params(labelsize=6, length=2)


def _site_marker(ax: Any, x: float, y: float, status: str, colour: Any, size: float = 5.6) -> None:
    ax.plot(
        [x],
        [y],
        _status_marker(status),
        markersize=size,
        markerfacecolor=colour,
        markeredgecolor=INK,
        markeredgewidth=0.7,
        linestyle="none",
        zorder=4,
    )


def _two_positions(ax: Any, site: dict[str, Any], colour: Any) -> None:
    """Inset of the parent map panel that keeps the two candidate positions apart."""
    x, y = site["longitude_candidate"], site["latitude_candidate"]
    other_x, other_y = site["longitude_alternative"], site["latitude_alternative"]
    centre_x, centre_y = (x + other_x) / 2.0, (y + other_y) / 2.0
    place = (0.03, 0.035, 0.50, 0.44)  # of the parent axes: its open-sea corner
    box = ax.get_position()
    fig_w, fig_h = ax.figure.get_size_inches()
    width_in, height_in = place[2] * box.width * fig_w, place[3] * box.height * fig_h
    half_x = 0.075
    half_y = half_x * np.cos(np.radians(centre_y)) * height_in / width_in
    inset = ax.inset_axes(place)
    inset.set_xlim(centre_x - half_x, centre_x + half_x)
    inset.set_ylim(centre_y - half_y, centre_y + half_y)
    inset.set_xticks([])
    inset.set_yticks([])
    inset.grid(visible=False)
    for spine in inset.spines.values():
        spine.set_visible(True)
        spine.set_edgecolor(INK_SOFT)
    inset.plot([x, other_x], [y, other_y], color=INK_SOFT, linewidth=0.7, zorder=2)
    _site_marker(inset, x, y, str(site["status"]), colour, size=4.6)
    _site_marker(inset, other_x, other_y, str(site["status"]), "white", size=4.6)
    _scale_bar(inset, 5, inset.get_xlim(), inset.get_ylim(), "lower right")
    inset.text(
        0.06,
        0.95,
        f"{int(site['site_id'])}, zoom",
        transform=inset.transAxes,
        ha="left",
        va="top",
        fontsize=5.6,
    )
    ax.indicate_inset_zoom(inset, edgecolor=INK_SOFT, linewidth=0.6, alpha=1.0)


def fig_map() -> None:
    sites = table("site_map.csv").sort_values("longitude_candidate").reset_index(drop=True)
    left, right, top = 0.50, 0.70, 0.40
    gap = 0.40
    ratios = [
        (xlim[1] - xlim[0]) * np.cos(np.radians(np.mean(ylim))) / (ylim[1] - ylim[0])
        for _, xlim, ylim, _, _, _ in REGIONS
    ]
    map_h = (WIDTH - left - right - gap * (len(REGIONS) - 1)) / sum(ratios)
    below_map, row_gap, below_rows, legend_h = 0.42, 0.26, 0.42, 0.82
    rows_h = 0.155 * len(sites)
    rows_top = top + map_h + below_map + row_gap
    fig = plt.figure(
        figsize=(WIDTH, rows_top + rows_h + below_rows + legend_h),
        layout="none",
    )
    top_share = float(np.ceil(sites["share"].max() / 0.01) * 0.01)
    colour_of = {
        int(row["site_id"]): BLUES(row["share"] / top_share) for row in sites.to_dict("records")
    }

    drawn: list[int] = []
    x0 = left
    for number, ((title, xlim, ylim, km, corner, steps), ratio) in enumerate(
        zip(REGIONS, ratios, strict=True)
    ):
        ax = _inch_axes(fig, x0, top, map_h * ratio, map_h)
        x0 += map_h * ratio + gap
        coast = np.array(COAST)
        ax.plot(coast[:, 0], coast[:, 1], color=GREY, linewidth=0.8, linestyle=(0, (4, 2)))
        ax.set_xlim(*xlim)
        ax.set_ylim(*ylim)
        _degrees(ax, steps)
        ax.set_title(title, fontsize=7.2, linespacing=1.1)
        ax.set_xlabel("Longitude (°E)", fontsize=6.5, labelpad=1.5)
        if number == 0:
            ax.set_ylabel("Latitude (°S)", fontsize=6.5, labelpad=1.5)
        inside = sites[
            sites["longitude_candidate"].between(*xlim) & sites["latitude_candidate"].between(*ylim)
        ]
        for site in inside.to_dict("records"):
            colour = colour_of[int(site["site_id"])]
            _site_marker(
                ax,
                site["longitude_candidate"],
                site["latitude_candidate"],
                str(site["status"]),
                colour,
            )
            if int(site["site_id"]) == TWO_POSITION_STATION:
                _two_positions(ax, site, colour)
            drawn.append(int(site["site_id"]))
        place_labels(
            ax,
            inside[["longitude_candidate", "latitude_candidate"]].to_numpy(),
            [str(int(site)) for site in inside["site_id"]],
            size=6.5,
            fontweight="bold",
        )
        _scale_bar(ax, km, xlim, ylim, corner)
    if sorted(drawn) != sorted(int(site) for site in sites["site_id"]):
        raise ValueError(f"every station must be drawn once on the map, drawn: {sorted(drawn)}")
    _inch_text(fig, 0.05, 0.05, "a", fontsize=8, fontweight="bold", va="top")
    bar = _inch_axes(fig, WIDTH - right + 0.10, top, 0.09, map_h)
    fig.colorbar(
        plt.cm.ScalarMappable(norm=plt.Normalize(0.0, top_share), cmap=BLUES),
        cax=bar,
    )
    bar.set_ylabel("Mean predicted share", fontsize=6.5)
    bar.tick_params(labelsize=6, length=2)

    names_w, share_w, level_w, between = 1.10, 1.62, 1.30, 0.20
    y = np.arange(len(sites))
    labels = [f"{int(row['site_id'])} {row['station']}" for row in sites.to_dict("records")]
    panels = (
        (names_w, share_w, "share", BLUE, "b  Inferred vessel-like share", "Mean predicted share"),
        (
            names_w + share_w + between,
            level_w,
            "level_db_q50",
            INK,
            "c  Total received level",
            "Median (dB, export convention)",
        ),
    )
    for x, width, column, colour, title, xlabel in panels:
        ax = _inch_axes(fig, x, rows_top, width, rows_h)
        for position, site in enumerate(sites.to_dict("records")):
            _marks(
                ax,
                site[column],
                position,
                site[f"{column}_low"],
                site[f"{column}_high"],
                colour=colour,
                marker=_status_marker(str(site["status"])),
                hollow=not bool(site["ci_reliable"]),
                size=4.0,
            )
        ax.set_ylim(len(sites) - 0.5, -0.5)
        ax.set_yticks(y, labels if column == "share" else [])
        ax.tick_params(labelsize=6.5, length=2)
        ax.grid(axis="y", visible=False)
        ax.set_xlabel(xlabel, fontsize=6.5, labelpad=1.5)
        ax.set_title(title, fontsize=7.2)
        if column == "share":
            ax.set_xlim(left=0.0)
    text_x = names_w + share_w + between + level_w + 0.08
    ax = _inch_axes(fig, text_x, rows_top, WIDTH - text_x - 0.04, rows_h)
    ax.axis("off")
    ax.set_ylim(len(sites) - 0.5, -0.5)
    ax.set_xlim(0.0, 1.0)
    stops = (0.30, 0.52, 1.0)
    for stop, header in zip(stops, ("Windows", "Days", "Years"), strict=True):
        ax.text(stop, -0.95, header, ha="right", va="center", fontsize=6.5, fontweight="bold")
    for position, site in enumerate(sites.to_dict("records")):
        first, last = str(site["first_day"])[:4], str(site["last_day"])[:4]
        years = first if first == last else f"{first}–{last}"
        for stop, value in zip(
            stops, (f"{int(site['n_windows']):,}", f"{int(site['n_days'])}", years), strict=True
        ):
            ax.text(stop, position, value, ha="right", va="center", fontsize=6.5)
    handles = [
        _handle("station held out whole in this study", GREY, "o"),
        _handle("station used to select the model (first split)", GREY, "D"),
        _handle("training station: its held-out and selection weeks", GREY, "s"),
        _handle("second candidate position of station 13 (inset)", INK, "D", hollow=True),
        Line2D(
            [],
            [],
            color=GREY,
            linewidth=0.8,
            linestyle=(0, (4, 2)),
            label="schematic coastline, for orientation only",
        ),
        _handle("fewer than 5 days: interval unreliable (b, c)", INK_SOFT, "D", hollow=True),
    ]
    total_h = fig.get_size_inches()[1]
    fig.legend(
        handles=handles,
        loc="lower center",
        bbox_to_anchor=(0.5, 0.30 / total_h),
        ncol=2,
        fontsize=6.5,
        columnspacing=1.2,
        handletextpad=0.4,
    )
    fig.text(
        0.5,
        0.06 / total_h,
        "Relative acoustic activity, uncalibrated. Levels differ between recorders and are not "
        "comparable between stations.\nDates and times are on the export clock (time zone "
        "unverified). Intervals: 95%, days resampled within a station.",
        ha="center",
        va="bottom",
        fontsize=6,
        color=INK_SOFT,
        linespacing=1.25,
    )
    save(fig, "fig_site_map")


# --- 7. interpretability ------------------------------------------------------------------------


def fig_interpret() -> None:
    profile = table("interpret_band_minute.csv")
    occlusion = table("interpret_occlusion.csv")
    groups = table("interpret_gbdt_groups.csv")
    fig, axes = plt.subplots(2, 2, figsize=(WIDTH, 4.6), layout="constrained")
    pairs = (
        ("mean_true_contribution", GREY, "s", "true added energy"),
        ("mean_predicted_contribution", BLUE, "o", "network member"),
    )

    ax = axes[0][0]
    band = profile[profile["kind"] == "band"]
    for column, colour, marker, label in pairs:
        ax.plot(
            band["label"].astype(float),
            band[column],
            marker=marker,
            color=colour,
            markersize=3.4,
            linewidth=1.1,
            label=label,
        )
    ax.set_xscale("log")
    ax.set_xlabel("Band centre (Hz)")
    ax.set_ylabel("Mean part of the window share")
    ax.set_ylim(bottom=0.0)
    ax.set_title("a  Contribution by band")

    ax = axes[0][1]
    minute = profile[profile["kind"] == "minute"]
    for column, colour, marker, label in pairs:
        ax.plot(
            minute["index"],
            minute[column],
            marker=marker,
            color=colour,
            markersize=3.4,
            linewidth=1.1,
            label=label,
        )
    ax.set_xlabel("Minute of the window")
    ax.set_ylabel("Mean part of the window share")
    ax.set_xticks([1, 5, 10, 15])
    ax.set_ylim(bottom=0.0)
    ax.legend(loc="lower right", handlelength=1.8)
    ax.set_title("b  Contribution by minute")

    ax = axes[1][0]
    bands = occlusion[occlusion["occlusion"].str.startswith("bands ")]
    minutes = occlusion[occlusion["occlusion"].str.startswith("minute ")]
    labels = [name.replace("bands ", "") for name in bands["occlusion"]] + [
        "one minute\n(mean of 15)"
    ]
    values = [
        *bands["held_out_model_rmse_increase"],
        float(minutes["held_out_model_rmse_increase"].mean()),
    ]
    lows = [
        *bands["held_out_model_rmse_increase_low"],
        float(minutes["held_out_model_rmse_increase_low"].mean()),
    ]
    highs = [
        *bands["held_out_model_rmse_increase_high"],
        float(minutes["held_out_model_rmse_increase_high"].mean()),
    ]
    y = np.arange(len(labels))
    _marks(ax, values, y, lows, highs, colour=BLUE)
    ax.axvline(0.0, color=AXIS, linewidth=0.8)
    ax.set_yticks(y, labels)
    ax.invert_yaxis()
    ax.set_xlabel("Rise of the RMSE when blanked")
    ax.grid(axis="y", visible=False)
    ax.set_title("c  Blanking, whole model")

    ax = axes[1][1]
    groups = groups.sort_values("rmse_increase", ascending=True)
    ax.barh(groups["group"], groups["rmse_increase"], color=BLUE, height=0.62)
    for column in ("rmse_increase_period", "rmse_increase_station"):
        ax.plot(
            groups[column],
            groups["group"],
            "|",
            color=INK,
            markersize=6,
            markeredgewidth=0.9,
            linestyle="none",
        )
    ax.set_xlabel("Rise of the RMSE when shuffled\n(ticks: each of the two held-out sets)")
    ax.grid(axis="y", visible=False)
    ax.tick_params(axis="y", labelsize=SMALL)
    ax.set_title("d  Feature groups of the tree member", loc="right")
    save(fig, "fig_interpretability")


# --- 8. public score against validation ---------------------------------------------------------


def fig_public() -> None:
    scores = table("public_vs_validation.csv")
    models = scores[scores["family"] != "constant"].reset_index(drop=True)
    constants = scores[scores["family"] == "constant"]
    y = np.arange(len(models))
    labels = [
        f"{str(row['cid']).split('-')[0]}  {row['family']}, {row['variant_ids']}"
        for row in models.to_dict("records")
    ]
    labels = [
        label.replace("ensemble(nn-tfmixer-rel + gbdt-hgb)", "network + trees") for label in labels
    ]
    dashed = (0, (4, 2))
    fig, axes = plt.subplots(
        1, 2, figsize=(WIDTH, 0.34 * len(models) + 1.25), sharey=True, layout="constrained"
    )
    panels = (
        ("one_minus_rmse", "1 − RMSE of the share", float(scores["benchmark"].iloc[0]), "a  Share"),
        ("auc", "ROC AUC of the score", 0.5, "b  Detection"),
    )
    for ax, (metric, xlabel, reference, title) in zip(axes, panels, strict=True):
        ours = models[[c for c in models.columns if c.endswith(f"relchan_{metric}")]]
        ours = ours.join(models[f"validation_v6-mix_{metric}"])
        chosen = models[f"validation_v8-mix-relchan_{metric}"]
        public = models[f"public_{metric}"]
        ax.axvline(reference, color=INK, linewidth=0.8, zorder=1)
        if metric == "one_minus_rmse":
            for value in constants["public_one_minus_rmse"]:
                ax.axvline(value, color=INK, linewidth=0.9, linestyle=dashed, zorder=1)
        ax.hlines(y, public, chosen, color=AXIS, linewidth=0.8, zorder=1)
        ax.hlines(y, ours.min(axis=1), ours.max(axis=1), color=GREY, linewidth=2.2, zorder=2)
        _marks(ax, chosen, y, colour=GREY, marker="D", hollow=True, size=4.0)
        _marks(ax, public, y, colour=BLUE, marker="o")
        ax.set_xlabel(xlabel)
        ax.set_title(title)
        ax.grid(axis="y", visible=False)
    axes[0].set_yticks(y, labels)
    axes[0].set_ylim(len(models) - 0.5, -0.5)
    axes[0].set_xlim(0.6, 1.0)
    axes[1].set_xlim(0.4, 1.0)
    handles = [
        _handle("public leaderboard", BLUE, "o"),
        _handle(
            "our validation: retrained copy on v8-mix-relchan", GREY, "D", hollow=True, size=4.0
        ),
        Line2D(
            [], [], color=GREY, linewidth=2.2, label="range over v6-mix, v7-relchan, v8-mix-relchan"
        ),
        Line2D(
            [],
            [],
            color=INK,
            linewidth=0.8,
            label="benchmark row of the leaderboard (a); AUC of one half (b)",
        ),
    ]
    if len(constants):
        share = float(table_json("public_summary.json")["constant_share"])
        handles.append(
            Line2D(
                [],
                [],
                color=INK,
                linewidth=0.9,
                linestyle=dashed,
                label=f"constant share of {share:g} as a candidate, public score (a)",
            )
        )
    fig.legend(handles=handles, loc="outside lower center", ncol=2)
    save(fig, "fig_public_vs_validation")


def build_all() -> list[str]:
    """Draw every figure; return the base names written."""
    style()
    fig_design()
    fig_controlled()
    fig_real_station()
    fig_real_time()
    fig_cases()
    fig_controls()
    fig_map()
    fig_interpret()
    fig_public()
    return sorted(path.name for path in FIGURES.glob("fig_*"))
