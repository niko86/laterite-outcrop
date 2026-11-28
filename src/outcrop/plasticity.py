"""The plasticity (Casagrande) chart: plasticity index against liquid limit.

Zones follow BS 5930: plasticity is low below a liquid limit of 35,
intermediate to 50, high to 70, very high to 90 and extremely high above. Soils
plotting above the A-line are clays (C), below it silts (M).
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from ._frames import GRID, INK, MUTED, OTHER, column, group, numbers, plain, slots, text

if TYPE_CHECKING:
    from matplotlib.axes import Axes

#: Upper liquid-limit bound of each plasticity zone, and its letter.
ZONES = (
    (35.0, "L", "Low"),
    (50.0, "I", "Intermediate"),
    (70.0, "H", "High"),
    (90.0, "V", "Very high"),
    (120.0, "E", "Extremely high"),
)
#: Where each zone's clay and silt labels sit: clear of both lines.
_LABELS = {
    "CL": (27, 12), "ML": (29, 2.5), "CI": (42, 25), "MI": (44, 6),
    "CH": (57, 36), "MH": (60, 14), "CV": (75, 55), "MV": (80, 22),
    "CE": (102, 66), "ME": (105, 32),
}  # fmt: skip
X_MAX, Y_MAX = 120.0, 70.0


def a_line(liquid_limit: float) -> float:
    """Plasticity index on the A-line: PI = 0.73 (LL - 20)."""
    return 0.73 * (liquid_limit - 20.0)


def u_line(liquid_limit: float) -> float:
    """Plasticity index on the U-line, the upper bound for natural soils: PI = 0.9 (LL - 8)."""
    return 0.9 * (liquid_limit - 8.0)


def classify(liquid_limit: float, plasticity_index: float) -> str:
    """The two-letter class, e.g. ``"CH"``: clay or silt, then the plasticity zone."""
    kind = "C" if plasticity_index >= a_line(liquid_limit) else "M"
    zone = next((z for bound, z, _name in ZONES if liquid_limit < bound), "E")
    return kind + zone


def plasticity_chart(
    frame: Any,
    *,
    ll: str = "LLPL_LL",
    pi: str = "LLPL_PI",
    by: str | None = None,
    ax: Axes | None = None,
    title: str | None = None,
) -> Axes:
    """Plot liquid limit against plasticity index on a BS 5930 plasticity chart.

    ``frame`` is the ``LLPL`` group as a polars frame (or pandas, or a dict of
    lists), or the ``{group: frame}`` dict from laterite's ``.frames()``. ``by`` names a column to colour the points by; past eight groups
    the rest share one "Other" entry. Rows missing either value are left out,
    and results beyond the chart's range cannot be seen; both are counted
    under the chart.
    """
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D

    if ax is None:
        _, ax = plt.subplots(figsize=(8, 5.2), layout="constrained")

    frame = group(frame, "LLPL", ll)
    xs, ys = numbers(column(frame, ll)), numbers(column(frame, pi))
    groups = (
        [text(g) or "Unspecified" for g in column(frame, by)] if by else [""] * len(xs)
    )
    rows = [
        (x, y, g)
        for x, y, g in zip(xs, ys, groups, strict=True)
        if x is not None and y is not None
    ]
    dropped = len(xs) - len(rows)
    outside = sum(not (0 <= x <= X_MAX and 0 <= y <= Y_MAX) for x, y, _g in rows)

    lower = 0.0
    for i, (bound, _zone, name) in enumerate(ZONES):
        if i % 2:
            ax.axvspan(lower, bound, color="#000000", alpha=0.045, lw=0)
        ax.text(
            (lower + bound) / 2,
            1.012,
            name,
            transform=ax.get_xaxis_transform(),
            ha="center",
            va="bottom",
            fontsize=8,
            color=MUTED,
        )
        lower = bound
    for name, (x, y) in _LABELS.items():
        ax.text(x, y, name, ha="center", va="center", color=MUTED, fontsize=9)

    ax.plot([20, X_MAX], [a_line(20), a_line(X_MAX)], color=INK, lw=1.2)
    ax.plot([16, X_MAX], [u_line(16), u_line(X_MAX)], color=INK, lw=0.9, ls="--")
    ax.text(
        100,
        a_line(100) - 2.5,
        "A-line  $I_P = 0.73\\,(w_L - 20)$",
        rotation=35,
        color=INK,
        fontsize=9,
        ha="center",
        va="top",
    )
    ax.text(
        46,
        u_line(46) + 2.5,
        "U-line  $I_P = 0.9\\,(w_L - 8)$",
        rotation=41,
        color=INK,
        fontsize=9,
        ha="center",
        va="bottom",
    )

    colours = slots([g for _x, _y, g in rows])
    for key, colour in colours.items():
        pts = [(x, y) for x, y, g in rows if g == key]
        ax.scatter(
            [x for x, _y in pts],
            [y for _x, y in pts],
            s=38,
            color=colour,
            edgecolor="white",
            linewidth=1.0,
            zorder=3,
        )
    if by and colours:
        # Built by hand: matplotlib drops a label that starts with an underscore.
        named = [(k, c) for k, c in colours.items() if c != OTHER]
        extra = len(colours) - len(named)
        if extra:
            named.append((f"Other ({extra} groups)", OTHER))
        handles = [
            Line2D([], [], ls="none", marker="o", ms=6, color=c, mec="white")
            for _k, c in named
        ]
        ax.legend(
            handles,
            [plain(k) for k, _c in named],
            title=plain(by),
            frameon=False,
            loc="upper left",
            fontsize=9,
            title_fontsize=9,
        )

    ax.set(
        xlim=(0, X_MAX),
        ylim=(0, Y_MAX),
        xlabel="Liquid limit  $w_L$  (%)",
        ylabel="Plasticity index  $I_P$  (%)",
    )
    ax.grid(color=GRID, lw=0.6)
    ax.set_axisbelow(True)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    if title:
        ax.set_title(title, loc="left", fontsize=11, color=INK, pad=20)
    note = f"{len(rows)} result(s) plotted"
    if outside:
        note += f", {outside} beyond the chart's range"
    if dropped:
        note += f"; {dropped} row(s) without both values left out"
    ax.annotate(
        note,
        (0, 0),
        (0, -38),
        xycoords="axes fraction",
        textcoords="offset points",
        fontsize=8,
        color=MUTED,
    )
    return ax
