"""Draw ``docs/assets/hero.svg``, the picture at the top of the repository's README.

    ./run python docs/assets/make_hero.py

The picture states the task: background sound plus a vessel passage gives the window that a
hydrophone records, and the question is which share of its energy the passage added. Every
panel is one input window of the challenge: 15 one-minute levels in 25 bands.

The values are made up (a smooth random background and a schematic passage); no recording is
used. The share is computed from the drawn panels with the challenge's definition, added
energy over the energy of the mixture. Text is written as outlines, so the picture looks the
same on every machine; the font falls back to DejaVu Sans where Avenir Next is missing.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
from matplotlib.font_manager import FontProperties
from matplotlib.textpath import TextPath

TARGET = Path(__file__).with_name("hero.svg")

MINUTES, BANDS = 15, 25
WIDTH, HEIGHT = 1600, 560
CELL_W, CELL_H, GAP = 18.0, 11.0, 2.5
PANEL_W = MINUTES * (CELL_W + GAP) - GAP
PANEL_H = BANDS * (CELL_H + GAP) - GAP
TOP = 138.0

INK, MUTED = "#EAF6F7", "#9FC3CC"
SEA = ("#0D3444", "#14586A", "#1F8C97", "#5CCFC8", "#C3F4E8")
VESSEL = ("#3A2A22", "#8A4B1F", "#DD7F24", "#FFB454", "#FFE7B8")
FONTS = ["Avenir Next", "Helvetica Neue", "DejaVu Sans"]


def ramp(colours: tuple[str, ...], values: np.ndarray) -> np.ndarray:
    """RGB (0 to 255) of values in 0 to 1 on a piecewise linear colour ramp."""
    stops = np.array([[int(c[i : i + 2], 16) for i in (1, 3, 5)] for c in colours], dtype=float)
    where = np.linspace(0.0, 1.0, len(stops))
    return np.stack([np.interp(values, where, stops[:, k]) for k in range(3)], axis=-1)


def panels() -> tuple[np.ndarray, np.ndarray]:
    """Background and added levels in dB, both (band, minute), low bands first."""
    rng = np.random.default_rng(7)
    minute, band = np.meshgrid(np.arange(MINUTES), np.arange(BANDS))
    noise = rng.normal(size=(BANDS + 4, MINUTES + 4))
    kernel = np.outer([1, 2, 3, 2, 1], [1, 2, 3, 2, 1]) / 81
    smooth = np.array(
        [
            [(noise[b : b + 5, t : t + 5] * kernel).sum() for t in range(MINUTES)]
            for b in range(BANDS)
        ]
    )
    background = 85.2 - 0.42 * band + 10.0 * smooth
    width = 3.9 - 0.075 * band  # the passage is shorter in the high bands
    added = 89.2 - 0.42 * np.abs(band - 7) - 8.5 * ((minute - 8.4) / width) ** 2
    return background, added


def text(
    x: float,
    y: float,
    content: str,
    size: float,
    fill: str,
    *,
    weight: int = 500,
    anchor: str = "start",
) -> str:
    """Text as an outline with its baseline at ``(x, y)``."""
    path = TextPath((0, 0), content, size=size, prop=FontProperties(family=FONTS, weight=weight))
    box = path.get_extents()
    shift = {"start": 0.0, "middle": -(box.x0 + box.x1) / 2, "end": -box.x1}[anchor]
    letters = {1: "M", 2: "L", 3: "Q", 4: "C", 79: "Z"}
    parts = []
    for points, code in path.iter_segments():
        pairs = np.asarray(points, dtype=float).reshape(-1, 2)
        numbers = " ".join(f"{x + shift + px:.1f} {y - py:.1f}" for px, py in pairs)
        parts.append(letters[int(code)] + ("" if int(code) == 79 else numbers))
    return f'<path fill="{fill}" d="{"".join(parts)}"/>'


def grid(x: float, colours: np.ndarray) -> str:
    """One panel; ``colours`` is (band, minute, rgb) with the lowest band at the bottom."""
    cells = []
    for band in range(BANDS):
        top = TOP + (BANDS - 1 - band) * (CELL_H + GAP)
        for minute in range(MINUTES):
            red, green, blue = (int(round(c)) for c in colours[band, minute])
            left = x + minute * (CELL_W + GAP)
            cells.append(
                f'<rect x="{left:.1f}" y="{top:.1f}" width="{CELL_W:g}" height="{CELL_H:g}" '
                f'rx="2.5" fill="#{red:02x}{green:02x}{blue:02x}"/>'
            )
    return "".join(cells)


def sign(x: float, kind: str) -> str:
    """A plus or equals sign centred on ``x`` at the middle of the panels."""
    y, half = TOP + PANEL_H / 2, 15
    bars = [(0, 0)] if kind == "plus" else [(0, -8), (0, 8)]
    lines = [f'<path d="M{x - half} {y + dy}h{2 * half}"/>' for _, dy in bars]
    if kind == "plus":
        lines.append(f'<path d="M{x} {y - half}v{2 * half}"/>')
    return f'<g stroke="{MUTED}" stroke-width="5" stroke-linecap="round">{"".join(lines)}</g>'


def main() -> None:
    background_db, added_db = panels()
    background, added = 10 ** (background_db / 10), 10 ** (added_db / 10)
    mixture = background + added
    share = added.sum() / mixture.sum()

    low, high = 68.0, 90.0

    def scaled(level: np.ndarray) -> np.ndarray:
        return np.clip((level - low) / (high - low), 0.0, 1.0)

    sea = ramp(SEA, scaled(background_db))
    vessel = ramp(VESSEL, scaled(added_db))
    part = (added / mixture)[..., None]
    level = scaled(10 * np.log10(mixture))
    recorded = (1 - part) * ramp(SEA, level) + part * ramp(VESSEL, level)

    space = 96.0
    bar_w = 62.0
    total = 3 * PANEL_W + 3 * space + bar_w + 24 + 170
    x1 = (WIDTH - total) / 2
    x2 = x1 + PANEL_W + space
    x3 = x2 + PANEL_W + space
    x4 = x3 + PANEL_W + space
    bottom = TOP + PANEL_H
    split = bottom - PANEL_H * share

    body = [
        text(x1 + PANEL_W / 2, 96, "Sea sound", 33, INK, weight=600, anchor="middle"),
        text(x2 + PANEL_W / 2, 96, "Vessel passage", 33, INK, weight=600, anchor="middle"),
        text(x3 + PANEL_W / 2, 96, "Recorded window", 33, INK, weight=600, anchor="middle"),
        text(x4, 96, "Vessel share", 33, INK, weight=600),
        grid(x1, sea),
        sign(x1 + PANEL_W + space / 2, "plus"),
        grid(x2, vessel),
        sign(x2 + PANEL_W + space / 2, "equals"),
        grid(x3, recorded),
        f'<path d="M{x3 + PANEL_W + 26:.1f} {TOP + PANEL_H / 2:.1f}h40m-13 -13l13 13l-13 13" '
        f'fill="none" stroke="{MUTED}" stroke-width="5" stroke-linecap="round" '
        'stroke-linejoin="round"/>',
        f'<clipPath id="bar"><rect x="{x4:.1f}" y="{TOP}" width="{bar_w}" height="{PANEL_H}" '
        'rx="9"/></clipPath>',
        f'<g clip-path="url(#bar)"><rect x="{x4:.1f}" y="{TOP}" width="{bar_w}" '
        f'height="{PANEL_H}" fill="url(#sea)"/><rect x="{x4:.1f}" y="{split:.1f}" '
        f'width="{bar_w}" height="{bottom - split:.1f}" fill="url(#vessel)"/>'
        f'<rect x="{x4:.1f}" y="{split - 2:.1f}" width="{bar_w}" height="4" fill="#0A2532"/></g>',
        text(x4 + bar_w + 24, split + 44, f"{share:.2f}", 62, "#FFB454", weight=700),
        text(x4 + bar_w + 26, split + 82, "of the energy", 25, INK),
        text(x1 + PANEL_W / 2, bottom + 46, "25 bands, 15 minutes", 25, MUTED, anchor="middle"),
        text(x2 + PANEL_W / 2, bottom + 46, "the energy it adds", 25, MUTED, anchor="middle"),
        text(x3 + PANEL_W / 2, bottom + 46, "all the model sees", 25, MUTED, anchor="middle"),
        text(x4, bottom + 46, "what it estimates", 25, MUTED),
    ]
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {WIDTH} {HEIGHT}" '
        f'width="{WIDTH}" height="{HEIGHT}" role="img" aria-labelledby="t">'
        '<title id="t">Sea sound plus a vessel passage gives the recorded window; the model '
        "estimates the share of its energy that the passage added</title><defs>"
        '<linearGradient id="deep" x1="0" y1="0" x2="1" y2="1"><stop offset="0" '
        'stop-color="#06141F"/><stop offset="1" stop-color="#0C3242"/></linearGradient>'
        f'<linearGradient id="sea" x1="0" y1="0" x2="0" y2="1"><stop offset="0" '
        f'stop-color="{SEA[3]}"/><stop offset="1" stop-color="{SEA[2]}"/></linearGradient>'
        f'<linearGradient id="vessel" x1="0" y1="0" x2="0" y2="1"><stop offset="0" '
        f'stop-color="{VESSEL[3]}"/><stop offset="1" stop-color="{VESSEL[2]}"/></linearGradient>'
        f'</defs><rect width="{WIDTH}" height="{HEIGHT}" rx="26" fill="url(#deep)"/>'
        + "".join(body)
        + "</svg>\n"
    )
    TARGET.write_text(svg, encoding="utf-8")
    print(f"wrote {TARGET.name}: {len(svg) / 1000:.0f} kB, drawn share {share:.3f}")


if __name__ == "__main__":
    main()
