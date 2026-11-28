"""Ground patterns: a small tile per soil or rock, repeated over a stratum.

Tiles are anchored to depth zero, not to the stratum, so hatching runs on
unbroken from one stratum into the next and from sheet to sheet. The small
irregularities (where each sand grain sits, how round each gravel is) come from
a hash of the tile's position, so the same log draws the same marks every time.

A tile is described as marks in tile units: lines, open or closed polylines,
and ellipses. ``draw`` turns them into matplotlib artists.
"""

from __future__ import annotations

import math
import re
from typing import TYPE_CHECKING

from ._frames import INK

if TYPE_CHECKING:
    from matplotlib.axes import Axes
    from matplotlib.patches import Patch

Point = tuple[float, float]
#: One tile's marks: line segments, polylines (points, closed), ellipses
#: (cx, cy, rx, ry, filled).
Marks = tuple[
    list[tuple[Point, Point]],
    list[tuple[list[Point], bool]],
    list[tuple[float, float, float, float, bool]],
]

_DOT = 0.045  # dot radius, as a fraction of the tile
_SAND = ((0.2, 0.15), (0.7, 0.2), (0.45, 0.5), (0.15, 0.75), (0.75, 0.72))
_SANDSTONE = ((0.2, 0.3), (0.62, 0.25), (0.4, 0.7), (0.82, 0.72))

#: What a description calls each pattern, written as BS 5930 writes the
#: principal constituent: in capitals. Longer names first, so that MADE GROUND
#: is not read as GROUND and SANDSTONE never as SAND.
NAMES = {
    "MADE GROUND": "made ground",
    "TOPSOIL": "topsoil",
    "CONCRETE": "concrete",
    "SANDSTONE": "sandstone",
    "SILTSTONE": "siltstone",
    "MUDSTONE": "mudstone",
    "CLAYSTONE": "mudstone",
    "LIMESTONE": "limestone",
    "CHALK": "chalk",
    "BOULDERS": "boulders",
    "COBBLES": "cobbles",
    "GRAVEL": "gravel",
    "SAND": "sand",
    "SILT": "silt",
    "CLAY": "clay",
    "PEAT": "peat",
}
SOILS = tuple(dict.fromkeys(NAMES.values()))
_PRIMARY = re.compile(r"\b(" + "|".join(NAMES) + r")\b")
#: The first digit of an AGS legend code (GEOL_LEG 101, 204, …) names a family.
_FAMILY = {"1": "made ground", "2": "clay", "3": "silt", "4": "sand", "5": "gravel", "6": "peat", "7": "cobbles"}  # fmt: skip


def primary_soil(description: object, code: object = None) -> str | None:
    """The pattern for a stratum: its principal soil or rock, or None.

    The description decides, by the first of the known names it writes in
    capitals: "Firm brown sandy CLAY" is clay, and "(MADE GROUND) clayey
    GRAVEL" is made ground. Failing that, a three-digit AGS legend code decides
    by its family: 2xx is clay, 4xx sand.
    """
    match = _PRIMARY.search(str(description or ""))
    if match:
        return NAMES[match.group(1)]
    digits = str(code or "").strip()
    if len(digits) == 3 and digits.isdigit():
        return _FAMILY.get(digits[0])
    return None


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


def _triangle(cx: float, cy: float, s: float, angle: float) -> tuple[list[Point], bool]:
    third = 2 * math.pi / 3
    points = [(cx + s * math.cos(angle + k * third), cy + s * math.sin(angle + k * third)) for k in range(3)]  # fmt: skip
    return points, True


def _tuft(cx: float, by: float, s: float, base: bool) -> list[tuple[Point, Point]]:
    """Three ticks rising from one spot: a marsh tuft with a base line, grass without."""
    lean = 0.25 if base else 0.08
    ticks = [
        ((cx, by), (cx, by - 0.55 * s)),
        ((cx - lean * s, by), (cx - 0.4 * s, by - 0.41 * s)),
        ((cx + lean * s, by), (cx + 0.4 * s, by - 0.41 * s)),
    ]
    return [((cx - 0.5 * s, by), (cx + 0.5 * s, by)), *ticks] if base else ticks


def marks(soil: str, i: int, j: int) -> Marks:
    """One tile's marks for ``soil``, in tile units with y increasing downwards."""
    lines: list[tuple[Point, Point]] = []
    polys: list[tuple[list[Point], bool]] = []
    ellipses: list[tuple[float, float, float, float, bool]] = []
    bedding = ((0.0, 0.0), (1.0, 0.0))
    shift = 0.5 if j % 2 else 0.0  # alternate rows of a rock's short dashes

    if soil == "clay":
        lines += [((0.05, 0.25), (0.55, 0.25)), ((0.55, 0.75), (1.05, 0.75))]
    elif soil == "silt":
        lines += [((0.05, 0.25), (0.42, 0.25)), ((0.55, 0.75), (0.92, 0.75))]
        ellipses += [(0.72, 0.25, _DOT, _DOT, True), (0.22, 0.75, _DOT, _DOT, True)]
    elif soil == "sand":
        for k, (u, v) in enumerate(_SAND):
            x, y = u + _jit(i, j, 2 * k, 0.08), v + _jit(i, j, 2 * k + 1, 0.08)
            ellipses.append((x, y, _DOT, _DOT, True))
    elif soil == "gravel":
        for k, (u, v) in enumerate(((0.28, 0.3), (0.75, 0.76))):
            rx = 0.13 * (0.95 + 0.25 * _rnd(i, j, 4 * k + 2))
            ry = 0.13 * (0.75 + 0.2 * _rnd(i, j, 4 * k + 3))
            x, y = u + _jit(i, j, 4 * k, 0.05), v + _jit(i, j, 4 * k + 1, 0.05)
            ellipses.append((x, y, rx, ry, False))
    elif soil == "cobbles":
        size = 0.9 + 0.15 * _rnd(i, j, 2)
        x, y = 0.5 + _jit(i, j, 0, 0.05), 0.5 + _jit(i, j, 1, 0.05)
        ellipses.append(
            (x, y, 0.37 * size, (0.27 + 0.05 * _rnd(i, j, 3)) * size, False)
        )
    elif soil == "boulders":
        if j % 2 == 0 and (i + j // 2) % 2 == 0:  # one large stone to four tiles
            x, y = 1 + _jit(i, j, 0, 0.05), 1 + _jit(i, j, 1, 0.05)
            ellipses.append((x, y, 0.8, 0.62, False))
    elif soil == "peat":
        lines += _tuft(0.28, 0.42, 0.44, True) + _tuft(0.78, 0.92, 0.44, True)
    elif soil == "topsoil":
        lines += _tuft(0.25, 0.42, 0.42, False) + _tuft(0.75, 0.92, 0.42, False)
    elif soil == "made ground":
        lines += [((0.0, 0.0), (1.0, 1.0)), ((1.0, 0.0), (0.0, 1.0))]
    elif soil == "concrete":
        polys.append(_triangle(0.3, 0.35, 0.17, _rnd(i, j, 0) * 2 * math.pi))
        polys.append(_triangle(0.75, 0.78, 0.12, _rnd(i, j, 1) * 2 * math.pi))
        ellipses += [(u, v, _DOT, _DOT, True) for u, v in ((0.72, 0.3), (0.2, 0.8), (0.5, 0.6))]  # fmt: skip
    elif soil == "chalk":
        lines += [((0.08, 0.0), (0.92, 0.0)), ((-0.42, 0.5), (0.42, 0.5))]
        lines += [((0.5, 0.12), (0.5, 0.38)), ((0.0, 0.62), (0.0, 0.88))]
    elif soil == "limestone":
        lines += [bedding, ((0.0, 0.5), (1.0, 0.5))]
        lines += [((0.0, 0.0), (0.0, 0.5)), ((0.5, 0.5), (0.5, 1.0))]
    elif soil == "mudstone":
        lines += [bedding, ((shift + 0.1, 0.5), (shift + 0.6, 0.5))]
    elif soil == "siltstone":
        lines += [bedding, ((shift + 0.05, 0.5), (shift + 0.4, 0.5))]
        ellipses.append((shift + 0.7, 0.5, _DOT, _DOT, True))
    elif soil == "sandstone":
        lines.append(bedding)
        for k, (u, v) in enumerate(_SANDSTONE):
            x, y = u + _jit(i, j, 2 * k, 0.06), v + _jit(i, j, 2 * k + 1, 0.05)
            ellipses.append((x, y, _DOT, _DOT, True))
    return lines, polys, ellipses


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
    from matplotlib.patches import Ellipse, Polygon

    segments: list[list[Point]] = []
    outlines: list[Patch] = []
    filled: list[Patch] = []
    # A mark may reach a whole tile past its own, so look one tile further out.
    for j in range(math.floor(top / tile_y) - 2, math.floor(base / tile_y) + 2):
        for i in range(math.floor(x0 / tile_x) - 2, math.floor(x1 / tile_x) + 2):
            ox, oy = i * tile_x, j * tile_y

            def at(p: Point, ox: float = ox, oy: float = oy) -> Point:
                return ox + p[0] * tile_x, oy + p[1] * tile_y

            lines, polys, ellipses = marks(soil, i, j)
            segments += [[at(a), at(b)] for a, b in lines]
            for points, closed in polys:
                if closed:
                    outlines.append(Polygon([at(p) for p in points], closed=True))
                else:
                    segments.append([at(p) for p in points])
            for cx, cy, rx, ry, solid in ellipses:
                patch = Ellipse(at((cx, cy)), 2 * rx * tile_x, 2 * ry * tile_y)
                (filled if solid else outlines).append(patch)
    artists = []
    if segments:
        artists.append(LineCollection(segments, colors=INK, linewidths=0.6))
    if filled:
        artists.append(PatchCollection(filled, facecolor=INK, edgecolor="none"))
    if outlines:
        artists.append(
            PatchCollection(outlines, facecolor="none", edgecolor=INK, linewidths=0.6)
        )
    for artist in artists:
        artist.set_zorder(2)
        ax.add_collection(artist)
        artist.set_clip_path(clip)
