"""Ground patterns for the four basic soils: clay, silt, sand and gravel.

A pattern is a small square tile repeated over a stratum. Tiles are anchored to
depth zero, not to the stratum, so the hatching runs on unbroken from one
stratum into the next. The small irregularities (where each sand grain sits,
how round each gravel is) come from a hash of the tile's position, so the same
log draws the same marks every time.
"""

from __future__ import annotations

import math
import re
from typing import TYPE_CHECKING

from ._frames import INK

if TYPE_CHECKING:
    from matplotlib.axes import Axes
    from matplotlib.patches import Patch

SOILS = ("CLAY", "SILT", "SAND", "GRAVEL")
_PRIMARY = re.compile(r"\b(" + "|".join(SOILS) + r")\b")
_SAND = ((0.2, 0.15), (0.7, 0.2), (0.45, 0.5), (0.15, 0.75), (0.75, 0.72))
_GRAVEL = ((0.28, 0.3), (0.75, 0.76))
_DOT = 0.045  # dot radius, as a fraction of the tile


def primary_soil(description: object) -> str | None:
    """The principal soil of a description: its first of CLAY, SILT, SAND, GRAVEL in capitals.

    Descriptions to BS 5930 write the principal soil in capitals, as in
    "Firm brown sandy CLAY", so a lower-case "sandy" is not mistaken for it.
    """
    match = _PRIMARY.search(str(description or ""))
    return match.group(1) if match else None


def _rnd(i: int, j: int, k: int = 0) -> float:
    """A repeatable pseudo-random number in [0, 1) for tile (i, j), draw k."""
    h = (i * 73856093) ^ (j * 19349663) ^ (k * 83492791) ^ 0x5BD1E995
    h &= 0xFFFFFFFF
    h = ((h ^ (h >> 15)) * 0x2C1B3C6D) & 0xFFFFFFFF
    h = ((h ^ (h >> 12)) * 0x297A2D39) & 0xFFFFFFFF
    h ^= h >> 15
    return (h & 0xFFFFFF) / 0x1000000


def _jit(i: int, j: int, k: int, amount: float) -> float:
    return (_rnd(i, j, k) - 0.5) * 2 * amount


def marks(soil: str, i: int, j: int) -> tuple[list, list]:
    """One tile's marks in tile units: line segments, and (cx, cy, rx, ry, filled) ellipses."""
    lines: list = []
    ellipses: list = []
    if soil == "CLAY":
        lines += [((0.05, 0.25), (0.55, 0.25)), ((0.55, 0.75), (1.05, 0.75))]
    elif soil == "SILT":
        lines += [((0.05, 0.25), (0.42, 0.25)), ((0.55, 0.75), (0.92, 0.75))]
        ellipses += [(0.72, 0.25, _DOT, _DOT, True), (0.22, 0.75, _DOT, _DOT, True)]
    elif soil == "SAND":
        for k, (u, v) in enumerate(_SAND):
            ellipses.append(
                (
                    u + _jit(i, j, 2 * k, 0.08),
                    v + _jit(i, j, 2 * k + 1, 0.08),
                    _DOT,
                    _DOT,
                    True,
                )
            )
    elif soil == "GRAVEL":
        for k, (u, v) in enumerate(_GRAVEL):
            r = 0.13
            ellipses.append(
                (
                    u + _jit(i, j, 4 * k, 0.05),
                    v + _jit(i, j, 4 * k + 1, 0.05),
                    r * (0.95 + 0.25 * _rnd(i, j, 4 * k + 2)),
                    r * (0.75 + 0.2 * _rnd(i, j, 4 * k + 3)),
                    False,
                )
            )
    return lines, ellipses


def draw(
    ax: Axes,
    soil: str,
    x0: float,
    x1: float,
    top: float,
    base: float,
    tile_x: float,
    tile_y: float,
    clip: Patch,
) -> None:
    """Fill the box (x0..x1, top..base) with ``soil``'s pattern, clipped to ``clip``.

    ``tile_x`` and ``tile_y`` are one tile's size in the data units of each
    axis, chosen by the caller so that a tile is square on the page.
    """
    from matplotlib.collections import LineCollection, PatchCollection
    from matplotlib.patches import Ellipse

    segments, filled, hollow = [], [], []
    for j in range(math.floor(top / tile_y) - 1, math.floor(base / tile_y) + 2):
        for i in range(math.floor(x0 / tile_x) - 1, math.floor(x1 / tile_x) + 2):
            ox, oy = i * tile_x, j * tile_y
            lines, ellipses = marks(soil, i, j)
            for (ax0, ay0), (ax1, ay1) in lines:
                segments.append(
                    [
                        (ox + ax0 * tile_x, oy + ay0 * tile_y),
                        (ox + ax1 * tile_x, oy + ay1 * tile_y),
                    ]
                )
            for cx, cy, rx, ry, solid in ellipses:
                patch = Ellipse(
                    (ox + cx * tile_x, oy + cy * tile_y),
                    2 * rx * tile_x,
                    2 * ry * tile_y,
                )
                (filled if solid else hollow).append(patch)
    artists = []
    if segments:
        artists.append(LineCollection(segments, colors=INK, linewidths=0.6))
    if filled:
        artists.append(PatchCollection(filled, facecolor=INK, edgecolor="none"))
    if hollow:
        artists.append(
            PatchCollection(hollow, facecolor="none", edgecolor=INK, linewidths=0.6)
        )
    for artist in artists:
        artist.set_zorder(2)
        ax.add_collection(artist)
        artist.set_clip_path(clip)
