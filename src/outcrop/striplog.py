"""A borehole strip log: strata as a column against depth, with sample marks.

This is a figure for a notebook, a report draft or a post. It is not a paged,
drawing-standard borehole log.
"""

from __future__ import annotations

import textwrap
from typing import Any

from ._frames import INK, MUTED, column, numbers, slots


def strip_log(
    geol: Any,
    *,
    top: str = "GEOL_TOP",
    base: str = "GEOL_BASE",
    code: str = "GEOL_LEG",
    desc: str | None = "GEOL_DESC",
    samples: Any = None,
    sample_top: str = "SAMP_TOP",
    ax=None,
    title: str | None = None,
    wrap: int = 58,
):
    """Draw one borehole's strata, coloured by ``code``, with depth increasing down.

    ``geol`` holds one borehole's strata; ``samples``, if given, its samples.
    Strata missing a top or base depth are left out and counted under the plot.
    """
    import matplotlib.pyplot as plt
    from matplotlib.patches import Patch

    tops, bases = numbers(column(geol, top)), numbers(column(geol, base))
    codes = column(geol, code)
    descs = column(geol, desc) if desc else [None] * len(tops)
    strata = sorted(
        (t, b, c, d)
        for t, b, c, d in zip(tops, bases, codes, descs, strict=True)
        if t is not None and b is not None and b > t
    )
    dropped = len(tops) - len(strata)
    if not strata:
        raise ValueError("no strata with both a top and a base depth")
    depth = max(b for _t, b, _c, _d in strata)

    if ax is None:
        _, ax = plt.subplots(
            figsize=(8, max(4.0, min(11.0, depth * 0.16 + 2))), layout="constrained"
        )

    colours = slots([c for _t, _b, c, _d in strata])
    for t, b, c, d in strata:
        ax.bar(
            0.5,
            b - t,
            bottom=t,
            width=1.0,
            color=colours[c],
            edgecolor="white",
            linewidth=1.5,
        )
        if d:
            room = max(1, min(3, int((b - t) / (depth * 0.03))))
            text = textwrap.shorten(str(d), width=wrap * room, placeholder="…")
            lines = textwrap.wrap(text, wrap)
            ax.text(
                1.35,
                t + (b - t) * 0.08,
                "\n".join(lines),
                va="top",
                ha="left",
                fontsize=8,
                color=INK,
            )
        ax.plot([1.0, 1.3], [t, t], color=MUTED, lw=0.6)

    if samples is not None:
        marks = [s for s in numbers(column(samples, sample_top)) if s is not None]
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
        marks = []

    ax.set(xlim=(0, 9), ylim=(depth, 0), ylabel="Depth (m)")
    ax.set_xticks([])
    for side in ("top", "right", "bottom"):
        ax.spines[side].set_visible(False)
    handles = [Patch(facecolor=col, label=str(key)) for key, col in colours.items()]
    ax.legend(
        handles=handles,
        title=code,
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
    return ax
