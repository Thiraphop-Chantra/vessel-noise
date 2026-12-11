"""Figures of the write-up evidence, drawn from the tables in ``writeup/results`` (stage W1).

Every figure reads only CSV and JSON files that ``evidence_tables.py`` wrote, so a figure
and its table always agree and a figure can be redrawn without the cache. Each figure is
saved as PDF (for the paper) and PNG (for reading on screen) under ``writeup/figures``.

Conventions (FACTS F-32): labelled axes with units, English text, a scale bar on maps.
Colour follows the job of the data: one blue ramp for magnitudes, blue against red around
a grey midpoint for values above and below a reference, and at most three categorical
hues (blue, orange, aqua) whose separation was checked for colour-vision deficiencies.
Grey marks context. Every figure has its table, so no value is carried by colour alone.
"""

from __future__ import annotations

from typing import Any

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from evidence_paths import FIGURES, RESULTS  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap, TwoSlopeNorm  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402

INK = "#191919"
INK_SOFT = "#666666"
GRID = "#e7e7e7"
AXIS = "#c2c2c2"
BLUE = "#257de0"
ORANGE = "#f47230"
AQUA = "#00b894"
GREY = "#9c9c9c"
PALE = "#d9d9d9"
BLUES = LinearSegmentedColormap.from_list(
    "blues", ["#eaf3fe", "#cce3fd", "#84b9f3", "#338ced", "#1b64be", "#0e3d7e"]
)
ORANGES = LinearSegmentedColormap.from_list(
    "oranges", ["#fdeee6", "#fbd0bb", "#f7a57d", "#f47230", "#c2511a", "#8a3609"]
)
DIVERGING = LinearSegmentedColormap.from_list(
    "diverging", ["#0e3d7e", "#338ced", "#b6d5f8", "#efefef", "#f6b8b8", "#dc3c3d", "#8f1d1e"]
)
WIDTH = 5.9  # inches: text width of an A4 page with 3 cm margins
DPI = 300
TIER_COLOUR = {"held-out": BLUE, "selection": ORANGE}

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
REGIONS = [
    ("West coast and Cape Peninsula", (17.35, 19.05), (-34.50, -32.70), 20),
    ("St Francis Bay and Algoa Bay", (24.60, 26.75), (-34.45, -33.45), 20),
    ("KwaZulu-Natal coast", (30.55, 32.60), (-30.30, -28.40), 50),
]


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
            "figure.dpi": 100,
            "savefig.dpi": DPI,
            "pdf.fonttype": 42,
            "figure.constrained_layout.use": True,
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


def _errorbar(
    ax: Any,
    x: Any,
    y: Any,
    low: Any,
    high: Any,
    *,
    colour: str,
    horizontal: bool,
    marker: str = "o",
    label: str | None = None,
    hollow: bool = False,
) -> None:
    """Markers with interval whiskers along x (``horizontal``) or along y."""
    x, y = np.asarray(x, dtype=float), np.asarray(y, dtype=float)
    low, high = np.asarray(low, dtype=float), np.asarray(high, dtype=float)
    face = "white" if hollow else colour
    if horizontal:
        ax.hlines(y, low, high, color=colour, linewidth=1.1)
        ax.plot(
            x,
            y,
            marker,
            color=colour,
            markerfacecolor=face,
            markeredgewidth=0.9,
            linestyle="none",
            label=label,
        )
    else:
        ax.vlines(x, low, high, color=colour, linewidth=1.1)
        ax.plot(
            x,
            y,
            marker,
            color=colour,
            markerfacecolor=face,
            markeredgewidth=0.9,
            linestyle="none",
            label=label,
        )


# --- 1. held-out design -------------------------------------------------------------------------


def fig_design() -> None:
    """Which days of each station the held-out model was trained on, and which were held out."""
    design = table("holdout_design.csv")
    days = table("holdout_days.csv")
    days["day"] = pd.to_datetime(days["day"])
    kinds = {
        "fit": ("training (fit)", PALE, 1),
        "heldout_guard": ("guard day, unused", "#f0f0f0", 0),
        "selection_guard": ("guard day, unused", "#f0f0f0", 0),
        "selection_period": ("selection sets of stage S2", ORANGE, 2),
        "selection_station": ("selection sets of stage S2", ORANGE, 2),
        "heldout_period": ("held out in this study", BLUE, 3),
        "heldout_station": ("held out in this study", BLUE, 3),
    }
    fig, ax = plt.subplots(figsize=(WIDTH, 2.9))
    sites = design["site_id"].tolist()
    for position, site in enumerate(sites):
        part = days[days["site_id"] == site]
        for role, (_, colour, order) in kinds.items():
            own = part[part["design_role"] == role]
            if len(own):
                ax.vlines(
                    own["day"],
                    position - 0.36,
                    position + 0.36,
                    color=colour,
                    linewidth=0.5,
                    zorder=2 + order,
                )
    labels = [f"{row['site_id']} {row['station']}" for row in design.to_dict("records")]
    ax.set_yticks(range(len(sites)), labels)
    ax.set_ylim(len(sites) - 0.4, -0.6)
    ax.set_xlabel("Date on the export clock (time zone unverified)")
    ax.grid(axis="y", visible=False)
    handles = [
        Line2D([], [], color=colour, linewidth=3, label=label)
        for label, colour in (
            ("held out in this study", BLUE),
            ("selection sets of stage S2", ORANGE),
            ("training (fit)", PALE),
        )
    ]
    ax.legend(handles=handles, loc="upper center", bbox_to_anchor=(0.5, 1.16), ncol=3)
    ax.set_title("Recording days with a usable 15-minute window, by role in the design", pad=20)
    save(fig, "fig_holdout_design")


# --- 2. controlled evidence ---------------------------------------------------------------------


def fig_controlled() -> None:
    curve = table("calibration_curve.csv")
    bins = table("controlled_by_bin.csv")
    wide = table("baseline_comparison.csv")
    fig, axes = plt.subplots(1, 3, figsize=(WIDTH, 2.45), width_ratios=[1.0, 1.0, 1.25])

    ax = axes[0]
    ax.plot([0, 1], [0, 1], color=AXIS, linewidth=0.9, zorder=1)
    for tier, colour, label in (
        ("station", BLUE, "held-out stations"),
        ("period", ORANGE, "held-out weeks"),
    ):
        part = curve[(curve["variant"] == "v6-mix") & (curve["tier"] == tier)]
        ax.plot(part["mean_pred"], part["mean_true"], "o-", color=colour, label=label)
    ax.set_xlabel("Predicted share (mean of bin)")
    ax.set_ylabel("True share (mean of bin)")
    ax.set_xlim(-0.02, 1.02)
    ax.set_ylim(-0.02, 1.02)
    ax.set_aspect("equal")
    ax.legend(loc="upper left", handlelength=1.2)
    ax.set_title("a  Calibration")

    ax = axes[1]
    part = bins[bins["variant"] == "v6-mix"]
    order = list(dict.fromkeys(part["true_share_bin"]))
    offsets = {"held-out model": -0.18, "excess energy": 0.0, "constant": 0.18}
    colours = {"held-out model": BLUE, "excess energy": ORANGE, "constant": GREY}
    for model, offset in offsets.items():
        own = part[part["model"] == model].set_index("true_share_bin").loc[order]
        x = np.arange(len(order)) + offset
        ax.plot(x, own["rmse"], "o", color=colours[model], label=model)
    ax.set_xticks(range(len(order)), order, rotation=30, ha="right")
    ax.set_xlabel("True share")
    ax.set_ylabel("RMSE of the share")
    ax.set_ylim(bottom=0.0)
    ax.legend(loc="upper left", handlelength=0.8)
    ax.set_title("b  Error by true share")

    ax = axes[2]
    part = wide[wide["tier"] == "mean"].reset_index(drop=True)
    y = np.arange(len(part))
    _errorbar(
        ax,
        part["ens_one_minus_rmse"],
        y,
        part["ens_ci_low"],
        part["ens_ci_high"],
        colour=BLUE,
        horizontal=True,
        label="held-out model",
    )
    ax.plot(part["physics_one_minus_rmse"], y, "s", color=ORANGE, label="excess energy")
    ax.plot(part["constant_one_minus_rmse"], y, "D", color=GREY, label="constant")
    ax.set_yticks(y, part["variant"])
    ax.invert_yaxis()
    ax.set_xlabel("1 − RMSE (mean of the two tiers)")
    ax.set_xlim(0.5, 1.0)
    ax.grid(axis="y", visible=False)
    ax.set_title("c  All simulator variants")
    save(fig, "fig_controlled")


# --- 3. real windows ----------------------------------------------------------------------------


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
        ("share", "Mean predicted share", "a  Inferred vessel-like share"),
        ("active_10", "Fraction of windows", "b  Windows with a share of 0.1 or more"),
        ("level_db_q50", "dB, export convention", "c  Total received level (median)"),
    ]
    fig, axes = plt.subplots(1, 3, figsize=(WIDTH, 3.0), sharey=True)
    for ax, (column, xlabel, title) in zip(axes, panels, strict=True):
        for side, offset in (("held-out", -0.16), ("selection", 0.16)):
            part = stations[stations["side"] == side]
            y = np.array([order.index(site) for site in part["site_id"]]) + offset
            reliable = part["ci_reliable"].to_numpy(bool)
            for mask, hollow in ((reliable, False), (~reliable, True)):
                if mask.any():
                    own = part[mask]
                    _errorbar(
                        ax,
                        own[column],
                        y[mask],
                        own[f"{column}_low"],
                        own[f"{column}_high"],
                        colour=TIER_COLOUR[side],
                        horizontal=True,
                        hollow=hollow,
                    )
        ax.set_xlabel(xlabel)
        ax.set_title(title, fontsize=7.5)
        ax.grid(axis="y", visible=False)
    axes[0].set_yticks(range(len(order)), [names[site] for site in order])
    axes[0].set_ylim(len(order) - 0.5, -0.5)
    handles = [
        Line2D([], [], marker="o", color=BLUE, linestyle="none", label="held out in this study"),
        Line2D(
            [], [], marker="o", color=ORANGE, linestyle="none", label="selection side (first split)"
        ),
        Line2D(
            [],
            [],
            marker="o",
            color=INK_SOFT,
            markerfacecolor="white",
            linestyle="none",
            label="fewer than 5 days: interval unreliable",
        ),
    ]
    fig.legend(handles=handles, loc="outside lower center", ncol=3)
    save(fig, "fig_real_station")


def fig_real_time() -> None:
    hours = table("real_by_hour.csv")
    weekdays = table("real_by_weekday.csv")
    stations = table("real_by_station.csv")
    overall = stations[stations["tier"] == "all"]
    chosen = overall[overall["n_days"] >= 14].sort_values("site_id")
    sites = chosen["site_id"].tolist()
    columns = 4
    rows = int(np.ceil(len(sites) / columns))
    fig, axes = plt.subplots(
        2 * rows, columns, figsize=(WIDTH, 1.25 * 2 * rows + 0.35), sharey=True, squeeze=False
    )
    for index, site in enumerate(sites):
        name = f"{site} {chosen.loc[chosen['site_id'] == site, 'station'].iloc[0]}"
        ax = axes[index // columns][index % columns]
        part = hours[hours["site_id"] == site].sort_values("hour")
        ax.fill_between(
            part["hour"], part["share_low"], part["share_high"], color=BLUE, alpha=0.18, linewidth=0
        )
        ax.plot(part["hour"], part["share"], color=BLUE)
        ax.set_xticks([0, 6, 12, 18, 23])
        ax.set_title(name, fontsize=7, fontweight="normal")
        ax = axes[rows + index // columns][index % columns]
        part = weekdays[weekdays["site_id"] == site].sort_values("weekday_index")
        _errorbar(
            ax,
            part["weekday_index"],
            part["share"],
            part["share_low"],
            part["share_high"],
            colour=BLUE,
            horizontal=False,
        )
        ax.set_xticks(range(7), ["M", "T", "W", "T", "F", "S", "S"])
        ax.set_title(name, fontsize=7, fontweight="normal")
    for index in range(len(sites), rows * columns):
        axes[index // columns][index % columns].set_visible(False)
        axes[rows + index // columns][index % columns].set_visible(False)
    for row in range(rows):
        axes[row][0].set_ylabel("Mean predicted share")
        axes[rows + row][0].set_ylabel("Mean predicted share")
    for ax in axes[rows - 1]:
        ax.set_xlabel("Hour of the export clock")
    for ax in axes[2 * rows - 1]:
        ax.set_xlabel("Day of the week (export clock)")
    save(fig, "fig_real_time")


# --- 4. case studies ----------------------------------------------------------------------------


def _band_ticks(ax: Any, bands: np.ndarray) -> None:
    wanted = [31.6, 100.0, 316.2, 1000.0, 3162.3, 7943.3]
    positions = [int(np.argmin(np.abs(bands - hz))) for hz in wanted]
    ax.set_yticks(positions, ["31.6", "100", "316", "1k", "3.2k", "7.9k"])


def fig_cases() -> None:
    cases = table("case_studies.csv")
    cells = table("case_windows.csv")
    count = len(cases)
    fig, axes = plt.subplots(
        count, 3, figsize=(WIDTH, 1.18 * count + 0.5), width_ratios=[1.0, 1.0, 1.15]
    )
    level_image = contribution_image = None
    for row, case in enumerate(cases.to_dict("records")):
        own = cells[cells["case"] == case["case"]]
        bands = np.sort(own["band_hz"].unique())
        level = own.pivot(index="band_hz", columns="minute", values="level_db").to_numpy()
        contribution = own.pivot(
            index="band_hz", columns="minute", values="nn_contribution"
        ).to_numpy()
        with np.errstate(invalid="ignore"):
            relative = level - np.nanmedian(level, axis=1, keepdims=True)
        ax = axes[row][0]
        level_image = ax.imshow(
            relative,
            origin="lower",
            aspect="auto",
            cmap=DIVERGING,
            norm=TwoSlopeNorm(0.0, -15.0, 15.0),
            interpolation="nearest",
            extent=(0.5, 15.5, -0.5, 24.5),
        )
        ax.set_facecolor("white")
        ax = axes[row][1]
        contribution_image = ax.imshow(
            contribution,
            origin="lower",
            aspect="auto",
            cmap=BLUES,
            vmin=0.0,
            vmax=0.02,
            interpolation="nearest",
            extent=(0.5, 15.5, -0.5, 24.5),
        )
        for ax in axes[row][:2]:
            ax.grid(visible=False)
            _band_ticks(ax, bands)
            ax.set_xticks([1, 5, 10, 15])
            ax.set_ylabel("Band (Hz)")
        truth = "" if np.isnan(case["true_share"]) else f"; true share {case['true_share']:.2f}"
        text = (
            f"{case['number']}  {case['kind']}\n"
            f"{case['station']}, {case['start_export_clock'].replace('T', ' ')}\n"
            f"{case['source']}\n"
            f"valid minutes {case['valid_minutes']}\n"
            f"predicted share {case['share']:.2f}{truth}\n"
            f"network {case['share_nn']:.2f}, trees {case['share_gbdt']:.2f}\n"
            f"excess-energy baseline {case['excess_energy']:.2f}"
        )
        ax = axes[row][2]
        ax.axis("off")
        ax.text(
            0.0,
            1.0,
            text,
            va="top",
            ha="left",
            fontsize=6.6,
            linespacing=1.35,
            transform=ax.transAxes,
        )
    axes[0][0].set_title("Level minus the band's median (dB)", fontsize=7.5)
    axes[0][1].set_title("Network member: part of the share", fontsize=7.5)
    for ax in axes[-1][:2]:
        ax.set_xlabel("Minute of the window")
    fig.colorbar(
        level_image,
        ax=axes[:, 0],
        location="bottom",
        shrink=0.9,
        pad=0.02,
        label="dB relative to the band median of the window",
    )
    fig.colorbar(
        contribution_image,
        ax=axes[:, 1],
        location="bottom",
        shrink=0.9,
        pad=0.02,
        label="share attributed to the cell",
        extend="max",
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
    fig, axes = plt.subplots(1, 2, figsize=(WIDTH, 3.0), sharey=True)
    for ax, column, low, high, xlabel in (
        (axes[0], "one_minus_rmse", "ci_low", "ci_high", "1 − RMSE of the share"),
        (axes[1], "auc", "auc_low", "auc_high", "ROC AUC of the score"),
    ):
        for position, condition in enumerate(held["condition"]):
            own = twins[twins["condition"] == condition]
            if len(own):
                ax.plot(
                    own[column],
                    np.full(len(own), position + 0.2),
                    "o",
                    color=GREY,
                    markersize=3,
                    markerfacecolor="white",
                    markeredgewidth=0.7,
                )
        _errorbar(ax, held[column], y - 0.1, held[low], held[high], colour=BLUE, horizontal=True)
        ax.set_xlabel(xlabel)
        ax.grid(axis="y", visible=False)
    axes[0].plot(held["best_constant"], y - 0.1, "|", color=INK, markersize=9, markeredgewidth=1.2)
    axes[1].axvline(0.5, color=INK, linewidth=0.8)
    axes[0].set_yticks(y, [CONDITION_LABELS[c] for c in held["condition"]])
    axes[0].set_ylim(len(held) - 0.5, -0.5)
    axes[0].set_xlim(0.35, 1.0)
    axes[1].set_xlim(0.1, 1.0)
    handles = [
        Line2D(
            [],
            [],
            marker="o",
            color=BLUE,
            linestyle="none",
            label="held-out model, held-out backgrounds and hulls (95% interval)",
        ),
        Line2D(
            [],
            [],
            marker="o",
            color=GREY,
            markerfacecolor="white",
            linestyle="none",
            markersize=3,
            label="twins of the uploaded candidates, selection sets",
        ),
        Line2D(
            [],
            [],
            marker="|",
            color=INK,
            linestyle="none",
            markersize=9,
            label="best constant of the perturbed sets; AUC of one half",
        ),
    ]
    fig.legend(handles=handles, loc="outside lower center", ncol=1)
    save(fig, "fig_controls")


# --- 6. site map --------------------------------------------------------------------------------


def _scale_bar(ax: Any, km: float, xlim: tuple[float, float], ylim: tuple[float, float]) -> None:
    latitude = ylim[0] + 0.08 * (ylim[1] - ylim[0])
    degrees = km / (111.32 * np.cos(np.radians(latitude)))
    x0 = xlim[0] + 0.06 * (xlim[1] - xlim[0])
    ax.plot(
        [x0, x0 + degrees], [latitude, latitude], color=INK, linewidth=1.6, solid_capstyle="butt"
    )
    ax.text(
        x0 + degrees / 2,
        latitude + 0.025 * (ylim[1] - ylim[0]),
        f"{km:g} km",
        ha="center",
        va="bottom",
        fontsize=6.3,
    )


def _map_panel(
    ax: Any,
    sites: pd.DataFrame,
    column: str,
    cmap: Any,
    vmin: float,
    vmax: float,
    xlim: tuple[float, float],
    ylim: tuple[float, float],
    km: float,
    fmt: str,
) -> Any:
    coast = np.array(COAST)
    ax.plot(coast[:, 0], coast[:, 1], color=GREY, linewidth=0.8, linestyle=(0, (4, 2)), zorder=1)
    image = None
    for site in sites.to_dict("records"):
        x, y = site["longitude_candidate"], site["latitude_candidate"]
        if not (xlim[0] <= x <= xlim[1] and ylim[0] <= y <= ylim[1]):
            continue
        whole = not str(site["status"]).startswith("training station")
        marker = "o" if whole else "s"
        if not np.isnan(site["longitude_alternative"]):
            ax.plot(
                [x, site["longitude_alternative"]],
                [y, site["latitude_alternative"]],
                color=INK_SOFT,
                linewidth=0.7,
                zorder=2,
            )
            ax.scatter(
                [site["longitude_alternative"]],
                [site["latitude_alternative"]],
                s=34,
                marker=marker,
                facecolor="white",
                edgecolor=INK,
                linewidth=0.7,
                zorder=3,
            )
        image = ax.scatter(
            [x],
            [y],
            c=[site[column]],
            cmap=cmap,
            vmin=vmin,
            vmax=vmax,
            s=42,
            marker=marker,
            edgecolor=INK,
            linewidth=0.7,
            zorder=4,
        )
        ax.annotate(
            f"{int(site['site_id'])}  {fmt.format(site[column])}",
            (x, y),
            xytext=(5, 4),
            textcoords="offset points",
            fontsize=6.3,
            zorder=5,
        )
    ax.set_xlim(*xlim)
    ax.set_ylim(*ylim)
    ax.set_aspect(1.0 / np.cos(np.radians(np.mean(ylim))))
    ax.grid(visible=True)
    ax.tick_params(labelsize=6.3)
    _scale_bar(ax, km, xlim, ylim)
    return image


def fig_map() -> None:
    sites = table("site_map.csv")
    ratios = [
        (xlim[1] - xlim[0]) * np.cos(np.radians(np.mean(ylim))) / (ylim[1] - ylim[0])
        for _, xlim, ylim, _ in REGIONS
    ]
    fig, axes = plt.subplots(2, 3, figsize=(WIDTH, 4.6), width_ratios=ratios)
    rows = [
        (
            "level_db_q50",
            ORANGES,
            "{:.0f} dB",
            "Total received level, median of the windows (dB in the export convention, "
            "uncalibrated)",
        ),
        (
            "share",
            BLUES,
            "{:.2f}",
            "Inferred vessel-like share of the received energy, mean of the windows (0 to 1)",
        ),
    ]
    for row, (column, cmap, fmt, label) in enumerate(rows):
        vmin, vmax = float(sites[column].min()), float(sites[column].max())
        if column == "share":
            vmin = 0.0
        image = None
        for ax, (name, xlim, ylim, km) in zip(axes[row], REGIONS, strict=True):
            drawn = _map_panel(ax, sites, column, cmap, vmin, vmax, xlim, ylim, km, fmt)
            image = drawn if drawn is not None else image
            if row == 0:
                ax.set_title(name, fontsize=7.2)
            if row == 1:
                ax.set_xlabel("Longitude (°E)")
        axes[row][0].set_ylabel("Latitude (°N)")
        fig.colorbar(
            image,
            ax=axes[row],
            location="right",
            shrink=0.85,
            pad=0.01,
            label=label if len(label) < 40 else None,
        )
        axes[row][1].annotate(
            label,
            (0.5, 1.13 if row == 0 else 1.04),
            xycoords="axes fraction",
            ha="center",
            va="bottom",
            fontsize=7,
            color=INK,
        )
    handles = [
        Line2D(
            [],
            [],
            marker="o",
            color=INK,
            markerfacecolor=PALE,
            linestyle="none",
            label="station never used in training (all windows)",
        ),
        Line2D(
            [],
            [],
            marker="s",
            color=INK,
            markerfacecolor=PALE,
            linestyle="none",
            label="training station: held-out and selection weeks only",
        ),
        Line2D(
            [],
            [],
            marker="o",
            color=INK,
            markerfacecolor="white",
            linestyle="none",
            label="second candidate position of station 13",
        ),
        Line2D(
            [],
            [],
            color=GREY,
            linewidth=0.8,
            linestyle=(0, (4, 2)),
            label="schematic coastline (approximate, orientation only)",
        ),
    ]
    fig.legend(handles=handles, loc="outside lower center", ncol=2)
    save(fig, "fig_site_map")


# --- 7. interpretability ------------------------------------------------------------------------


def fig_interpret() -> None:
    profile = table("interpret_band_minute.csv")
    occlusion = table("interpret_occlusion.csv")
    groups = table("interpret_gbdt_groups.csv")
    fig, axes = plt.subplots(2, 2, figsize=(WIDTH, 4.4))

    ax = axes[0][0]
    band = profile[profile["kind"] == "band"]
    hz = band["label"].astype(float)
    ax.plot(hz, band["mean_true_contribution"], "o-", color=GREY, label="true added energy")
    ax.plot(hz, band["mean_predicted_contribution"], "o-", color=BLUE, label="network member")
    ax.set_xscale("log")
    ax.set_xlabel("Band centre (Hz)")
    ax.set_ylabel("Mean part of the window share")
    ax.legend(loc="upper right")
    ax.set_title("a  Contribution by band")

    ax = axes[0][1]
    minute = profile[profile["kind"] == "minute"]
    ax.plot(minute["index"], minute["mean_true_contribution"], "o-", color=GREY)
    ax.plot(minute["index"], minute["mean_predicted_contribution"], "o-", color=BLUE)
    ax.set_xlabel("Minute of the window")
    ax.set_ylabel("Mean part of the window share")
    ax.set_xticks([1, 5, 10, 15])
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
    _errorbar(ax, values, y, lows, highs, colour=BLUE, horizontal=True)
    ax.axvline(0.0, color=AXIS, linewidth=0.8)
    ax.set_yticks(y, labels)
    ax.invert_yaxis()
    ax.set_xlabel("Rise of the RMSE when blanked")
    ax.grid(axis="y", visible=False)
    ax.set_title("c  Occlusion, whole ensemble")

    ax = axes[1][1]
    groups = groups.sort_values("rmse_increase", ascending=True)
    ax.barh(groups["group"], groups["rmse_increase"], color=BLUE, height=0.62)
    ax.set_xlabel("Rise of the RMSE when shuffled")
    ax.grid(axis="y", visible=False)
    ax.tick_params(axis="y", labelsize=6.3)
    ax.set_title("d  Feature groups, tree member")
    save(fig, "fig_interpretability")


# --- 8. public score against validation ---------------------------------------------------------


def fig_public() -> None:
    scores = table("public_vs_validation.csv")
    models = scores[scores["family"] != "constant"]
    fig, axes = plt.subplots(1, 2, figsize=(WIDTH, 2.7))
    for ax, x, y, xlabel, ylabel, reference in (
        (
            axes[0],
            "validation_v8-mix-relchan_one_minus_rmse",
            "public_one_minus_rmse",
            "Our validation: 1 − RMSE, twin on v8-mix-relchan",
            "Public leaderboard: 1 − RMSE",
            float(scores["benchmark"].iloc[0]),
        ),
        (
            axes[1],
            "validation_v8-mix-relchan_auc",
            "public_auc",
            "Our validation: ROC AUC, twin on v8-mix-relchan",
            "Public leaderboard: ROC AUC",
            0.5,
        ),
    ):
        ax.axhline(reference, color=INK, linewidth=0.8)
        ax.plot(models[x], models[y], "o", color=BLUE)
        for row in models.to_dict("records"):
            if np.isfinite(row[x]) and np.isfinite(row[y]):
                ax.annotate(
                    str(row["cid"]).split("-")[0],
                    (row[x], row[y]),
                    xytext=(4, 3),
                    textcoords="offset points",
                    fontsize=6.3,
                )
        ax.set_xlabel(xlabel)
        ax.set_ylabel(ylabel)
    axes[0].set_ylim(0.6, 0.8)
    axes[0].annotate(
        "constant benchmark",
        (0.02, float(scores["benchmark"].iloc[0])),
        xycoords=("axes fraction", "data"),
        xytext=(0, 3),
        textcoords="offset points",
        fontsize=6.3,
        color=INK_SOFT,
    )
    axes[1].set_ylim(0.4, 1.0)
    axes[1].annotate(
        "no separation",
        (0.02, 0.5),
        xycoords=("axes fraction", "data"),
        xytext=(0, 3),
        textcoords="offset points",
        fontsize=6.3,
        color=INK_SOFT,
    )
    axes[0].set_title("a  Share: 1 − RMSE")
    axes[1].set_title("b  Score: ROC AUC")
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
