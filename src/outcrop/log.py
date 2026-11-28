"""A one-page borehole log: a header from PROJ and LOCA, then columns against depth.

The page carries the project and hole details, a depth scale, reduced levels,
a hatched legend, the full stratum descriptions, sample marks and any number
of test results plotted against depth. The whole hole is drawn on one page,
so the depth scale follows from the hole's depth; this does not page a deep
hole across continuation sheets.
"""

from __future__ import annotations

import textwrap
from dataclasses import dataclass
from datetime import date
from typing import TYPE_CHECKING, Any

from . import patterns as _patterns
from ._frames import GRID, INK, MUTED, SERIES, column, numbers, slots

if TYPE_CHECKING:
    from matplotlib.figure import Figure

A4 = (8.27, 11.69)
_LINE_IN = 0.125  # one line of 7 pt description text, in inches
_WRAP = 62  # characters of description text that fit the column


@dataclass(frozen=True)
class Track:
    """One test result plotted against depth, e.g. undrained shear strength."""

    frame: Any
    depth: str
    value: str
    label: str


def _first(frame: Any, name: str) -> object:
    """The first row's value for a heading, or None if the frame lacks it."""
    if frame is None:
        return None
    try:
        values = column(frame, name)
    except (KeyError, LookupError, AttributeError, ValueError):
        return None
    except Exception as e:  # polars raises its own ColumnNotFoundError
        if "NotFound" in type(e).__name__:
            return None
        raise
    return values[0] if values else None


def _show(value: object, unit: str = "") -> str:
    if value is None or value == "":
        return "-"
    if isinstance(value, date):
        return value.strftime("%Y-%m-%d")
    if isinstance(value, float):
        value = f"{value:.2f}"
    return f"{value} {unit}".strip()


def _header(
    fig: Figure, box: tuple[float, float, float, float], proj: Any, loca: Any, hole: str
) -> None:
    ax = fig.add_axes(box)
    ax.set(xlim=(0, 1), ylim=(0, 1))
    ax.set_xticks([])
    ax.set_yticks([])
    for side in ax.spines.values():
        side.set_linewidth(0.8)
    datum = _show(_first(loca, "LOCA_DATM") or _first(loca, "LOCA_ZDTM"))
    ax.text(0.012, 0.86, "BOREHOLE LOG", fontsize=8, color=MUTED, va="center")
    ax.text(
        0.988,
        0.80,
        hole,
        fontsize=15,
        weight="bold",
        color=INK,
        ha="right",
        va="center",
    )
    name = textwrap.shorten(_show(_first(proj, "PROJ_NAME")), 78, placeholder="…")
    ax.text(0.012, 0.68, name, fontsize=10.5, weight="bold", color=INK, va="center")
    ax.plot([0, 1], [0.56, 0.56], color=INK, lw=0.6)
    cells = [
        ("Project no.", _show(_first(proj, "PROJ_ID"))),
        ("Location", _show(_first(proj, "PROJ_LOC"))),
        ("Client", _show(_first(proj, "PROJ_CLNT"))),
        ("Contractor", _show(_first(proj, "PROJ_CONT"))),
        ("Hole type", _show(_first(loca, "LOCA_TYPE"))),
        ("Easting", _show(_first(loca, "LOCA_NATE"), "m")),
        ("Northing", _show(_first(loca, "LOCA_NATN"), "m")),
        ("Ground level", f"{_show(_first(loca, 'LOCA_GL'), 'm')} ({datum})"),
        ("Final depth", _show(_first(loca, "LOCA_FDEP"), "m")),
        ("Started", _show(_first(loca, "LOCA_STAR"))),
        ("Finished", _show(_first(loca, "LOCA_ENDD"))),
        ("Purpose", _show(_first(loca, "LOCA_PURP"))),
    ]
    for i, (label, value) in enumerate(cells):
        x, y = 0.012 + 0.25 * (i % 4), 0.47 - 0.17 * (i // 4)
        ax.text(x, y, label.upper(), fontsize=5.5, color=MUTED, va="center")
        value = textwrap.shorten(value, 34, placeholder="…")
        ax.text(x, y - 0.07, value, fontsize=7.5, color=INK, va="center")


def borehole_log(
    geol: Any,
    *,
    loca: Any = None,
    proj: Any = None,
    samples: Any = None,
    tracks: list[Track] | tuple[Track, ...] = (),
    code: str = "GEOL_LEG",
    top: str = "GEOL_TOP",
    base: str = "GEOL_BASE",
    desc: str = "GEOL_DESC",
    credit: str | None = None,
    tile_mm: float = 2.5,
) -> Figure:
    """Draw one borehole as an A4 log and return the figure.

    ``geol``, ``loca``, ``proj`` and ``samples`` are that hole's AGS4 groups as
    frames; all but ``geol`` are optional and their columns simply stay blank.
    ``tracks`` adds a column per test result. Strata without usable depths,
    and descriptions cut short to fit their stratum, are counted in the footer.
    """
    from matplotlib.figure import Figure
    from matplotlib.ticker import MaxNLocator

    tops, bases = numbers(column(geol, top)), numbers(column(geol, base))
    rows = zip(tops, bases, column(geol, code), column(geol, desc), strict=True)
    strata = sorted(
        (t, b, c, d) for t, b, c, d in rows if t is not None and b is not None and b > t
    )
    dropped = len(tops) - len(strata)
    if not strata:
        raise ValueError("no strata with both a top and a base depth")
    depth = max(b for _t, b, _c, _d in strata)
    final = numbers([_first(loca, "LOCA_FDEP")])[0]
    depth = max(depth, final or 0.0)
    level0 = numbers([_first(loca, "LOCA_GL")])[0]
    hole = _show(_first(loca, "LOCA_ID") or _first(geol, "LOCA_ID"))

    fig = Figure(figsize=A4)
    left, right, body_top, body_bottom = 0.06, 0.96, 0.815, 0.06
    _header(fig, (left, 0.855, right - left, 0.105), proj, loca, hole)

    widths = [0.07, 0.075, 0.085, 0.42, 0.10] + [0.25 / max(1, len(tracks))] * len(
        tracks
    )
    scale = (right - left) / sum(widths)
    titles = ["Depth\n(m)", "Level\n(m)", "Legend", "Description", "Samples"]
    titles += [t.label for t in tracks]
    axes, x = [], left
    for width, title in zip(widths, titles, strict=True):
        ax = fig.add_axes((x, body_bottom, width * scale, body_top - body_bottom))
        ax.set(xlim=(0, 1), ylim=(depth, 0))
        ax.set_xticks([])
        ax.set_yticks([])
        for side in ax.spines.values():
            side.set_linewidth(0.6)
        ax.text(
            0.5,
            1.008,
            title,
            transform=ax.transAxes,
            ha="center",
            va="bottom",
            fontsize=7,
            color=INK,
            weight="bold",
        )
        axes.append(ax)
        x += width * scale
    ax_depth, ax_level, ax_legend, ax_desc, ax_samp = axes[:5]

    step = next(s for s in (0.5, 1, 2, 5, 10, 20, 50) if depth / s <= 14)
    mark = 0.0
    while mark <= depth + 1e-9:
        ax_depth.plot([0.78, 1], [mark, mark], color=INK, lw=0.6)
        if 0 < mark < depth:
            ax_depth.text(
                0.7, mark, f"{mark:g}", ha="right", va="center", fontsize=7, color=INK
            )
        mark += step

    body_in = (body_top - body_bottom) * A4[1]
    colours = slots([c for _t, _b, c, _d in strata])
    hatched, shortened = [], 0
    for t, b, c, d in strata:
        for ax in (ax_level, ax_desc, ax_samp):
            ax.plot([0, 1], [b, b], color=INK, lw=0.5)
        if level0 is not None:
            ax_level.text(
                0.5,
                b,
                f"{level0 - b:.2f}",
                ha="center",
                va="bottom",
                fontsize=6.5,
                color=INK,
            )
        (bar,) = ax_legend.bar(
            0.5,
            b - t,
            bottom=t,
            width=1.0,
            color=colours[c],
            alpha=0.4,
            edgecolor=INK,
            linewidth=0.5,
        )
        soil = _patterns.primary_soil(d)
        if soil:
            hatched.append((soil, t, b, bar))
        room = int((b - t) / depth * body_in / _LINE_IN) - 1
        text = f"{c}: {d}" if d else str(c)
        lines = textwrap.wrap(text, _WRAP)
        if len(lines) > max(1, room):
            lines = textwrap.wrap(
                textwrap.shorten(text, _WRAP * max(1, room) - 2, placeholder="…"), _WRAP
            )
            shortened += 1
        ax_desc.text(
            0.015,
            t + 0.1 * depth / body_in,
            "\n".join(lines),
            ha="left",
            va="top",
            fontsize=6.6,
            color=INK,
            linespacing=1.15,
        )
        ax_desc.text(
            0.99, b, f"{b:.2f}", ha="right", va="bottom", fontsize=6.5, color=MUTED
        )

    marked = 0
    if samples is not None:
        depths = numbers(column(samples, "SAMP_TOP"))
        try:
            kinds = column(samples, "SAMP_TYPE")
        except Exception:  # a frame without the column just loses the labels
            kinds = [None] * len(depths)
        last = -1.0
        for at, kind in sorted(
            (d, k) for d, k in zip(depths, kinds, strict=True) if d is not None
        ):
            ax_samp.plot([0.08, 0.38], [at, at], color=INK, lw=0.9)
            marked += 1
            if kind and (at - last) / depth * body_in >= _LINE_IN:
                ax_samp.text(
                    0.46, at, str(kind), ha="left", va="center", fontsize=6, color=INK
                )
                last = at

    for ax, track, colour in zip(axes[5:], tracks, SERIES, strict=False):
        pts = sorted(
            (d, v)
            for d, v in zip(
                numbers(column(track.frame, track.depth)),
                numbers(column(track.frame, track.value)),
                strict=True,
            )
            if d is not None and v is not None
        )
        if not pts:
            continue
        values = [v for _d, v in pts]
        low, high = min(values), max(values)
        pad = (high - low) * 0.15 or abs(high) * 0.1 or 1.0
        # Start at zero unless that would squash the readings into a sliver.
        ax.set_xlim(0 if low >= 0 and low < 0.5 * high else low - pad, high + pad)
        ax.plot(
            values,
            [d for d, _v in pts],
            ls="none",
            marker="o",
            ms=3.2,
            color=colour,
            mec="white",
            mew=0.5,
        )
        ax.xaxis.set_major_locator(MaxNLocator(3, prune="both"))
        ax.tick_params(axis="x", labelsize=6, length=2, pad=1)
        ax.grid(axis="x", color=GRID, lw=0.5)
        ax.set_axisbelow(True)

    notes = [
        f"{len(strata)} strata to {depth:g} m",
        f"1 cm : {depth / (body_in * 2.54):.1f} m",
    ]
    if marked:
        notes.append(f"{marked} samples marked")
    if shortened:
        notes.append(f"{shortened} description(s) shortened to fit")
    if dropped:
        notes.append(f"{dropped} stratum row(s) without usable depths left out")
    fig.text(left, 0.04, " · ".join(notes), fontsize=6.5, color=MUTED, va="top")
    if credit:
        fig.text(right, 0.04, credit, fontsize=6.5, color=MUTED, va="top", ha="right")
    fig.text(
        left,
        0.025,
        "Legend colour: "
        + ", ".join(str(k) for k in colours)
        + ". Pattern: principal soil.",
        fontsize=6.5,
        color=MUTED,
        va="top",
    )

    if hatched:
        from matplotlib.backends.backend_agg import FigureCanvasAgg

        FigureCanvasAgg(fig).draw()
        box = ax_legend.get_window_extent()
        tile_px = tile_mm / 25.4 * fig.dpi
        tile_x, tile_y = tile_px / box.width, tile_px / (box.height / depth)
        for soil, t, b, bar in hatched:
            _patterns.draw(ax_legend, soil, 0.0, 1.0, t, b, tile_x, tile_y, bar)
    return fig
