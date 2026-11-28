"""A borehole strip log: strata as a column against depth, with sample marks.

This is a figure for a notebook, a report draft or a post. It is not a paged,
drawing-standard borehole log.
"""

from __future__ import annotations

import textwrap
from typing import TYPE_CHECKING, Any

from . import patterns as _patterns
from ._frames import INK, MUTED, column, for_hole, group, numbers, other, plain, slots
from ._frames import strata as _strata

if TYPE_CHECKING:
    from matplotlib.axes import Axes


def strip_log(
    geol: Any,
    *,
    hole: str | None = None,
    top: str = "GEOL_TOP",
    base: str = "GEOL_BASE",
    code: str = "GEOL_LEG",
    desc: str | None = "GEOL_DESC",
    samples: Any = None,
    sample_top: str = "SAMP_TOP",
    ax: Axes | None = None,
    title: str | None = None,
    wrap: int = 58,
    patterns: bool = True,
    tile_mm: float = 3.0,
) -> Axes:
    """Draw one borehole's strata, coloured by ``code``, with depth increasing down.

    ``geol`` is the ``GEOL`` group, or the ``{group: frame}`` dict from
    laterite's ``.frames()``, whose ``SAMP`` group then supplies ``samples``.
    Data holding several holes needs ``hole`` to say which one to draw.
    Strata missing a top or base depth are left out and counted under the plot.

    With ``patterns``, a stratum whose description names CLAY, SILT, SAND or
    GRAVEL in capitals is hatched with that soil's pattern over a tint of its
    colour; any other stratum keeps the plain tint. Tiles are ``tile_mm`` wide
    at the size the figure has when this is called, so set the figure size
    first.
    """
    import matplotlib.pyplot as plt
    from matplotlib.patches import Patch

    if samples is None:
        samples = other(geol, "SAMP")
    geol = for_hole(group(geol, "GEOL", top), hole)
    samples = for_hole(samples, hole)
    strata, dropped = _strata(geol, top, base, code, desc)
    if not strata:
        raise ValueError("no strata with both a top and a base depth")
    depth = max(b for _t, b, _c, _d in strata)

    if ax is None:
        _, ax = plt.subplots(
            figsize=(8, max(4.0, min(11.0, depth * 0.16 + 2))), layout="constrained"
        )

    colours = slots([c or "Unspecified" for _t, _b, c, _d in strata])
    alpha = 0.45 if patterns else 1.0
    hatched = []
    for t, b, c, d in strata:
        (bar,) = ax.bar(
            0.5,
            b - t,
            bottom=t,
            width=1.0,
            color=colours[c or "Unspecified"],
            alpha=alpha,
            edgecolor="white",
            linewidth=1.5,
        )
        soil = _patterns.primary_soil(d, c) if patterns else None
        if soil:
            hatched.append((soil, t, b, bar))
        if d:
            room = max(1, min(3, int((b - t) / (depth * 0.03))))
            text = textwrap.shorten(d, width=wrap * room, placeholder="…")
            lines = textwrap.wrap(text, wrap)
            ax.text(
                1.35,
                t + (b - t) * 0.08,
                plain("\n".join(lines)),
                va="top",
                ha="left",
                fontsize=8,
                color=INK,
            )
        ax.plot([1.0, 1.3], [t, t], color=MUTED, lw=0.6)

    if samples is not None:
        taken = [s for s in numbers(column(samples, sample_top)) if s is not None]
        marks = [s for s in taken if 0 <= s <= depth]
        beyond = len(taken) - len(marks)
        ax.scatter(
            [1.15] * len(marks),
            marks,
            marker="_",
            s=90,
            color=INK,
            linewidth=1.2,
            zorder=3,
        )
    else:
        marks, beyond = [], 0

    ax.set(xlim=(0, 9), ylim=(depth, 0), ylabel="Depth (m)")
    ax.set_xticks([])
    for side in ("top", "right", "bottom"):
        ax.spines[side].set_visible(False)
    handles = [
        Patch(facecolor=col, alpha=alpha, label=plain(key))
        for key, col in colours.items()
    ]
    ax.legend(
        handles=handles,
        title=plain(code),
        frameon=False,
        loc="lower right",
        fontsize=8,
        title_fontsize=8,
    )
    if title:
        ax.set_title(title, loc="left", fontsize=11, color=INK)
    note = f"{len(strata)} strata to {depth:g} m"
    if marks:
        note += f"; {len(marks)} sample(s) marked"
    if beyond:
        note += f"; {beyond} sample(s) outside the logged depth not shown"
    if dropped:
        note += f"; {dropped} stratum row(s) without usable depths left out"
    ax.annotate(
        note,
        (0, 0),
        (0, -14),
        xycoords="axes fraction",
        textcoords="offset points",
        fontsize=8,
        color=MUTED,
    )
    if hatched:
        ax.figure.canvas.draw()  # settle the layout, so a tile can be made square
        box = ax.get_window_extent()
        tile_px = tile_mm / 25.4 * ax.figure.dpi
        tile_x, tile_y = tile_px / (box.width / 9), tile_px / (box.height / depth)
        for soil, t, b, bar in hatched:
            _patterns.draw(ax, soil, 0.0, 1.0, t, b, tile_x, tile_y, bar)
    return ax
