"""A one-page borehole log: a header from PROJ and LOCA, then columns against depth.

The page carries the project and hole details, a depth scale, reduced levels,
a hatched legend, the full stratum descriptions, sample marks and any number
of test results plotted against depth. The whole hole is drawn on one page,
so the depth scale follows from the hole's depth; this does not page a deep
hole across continuation sheets.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import TYPE_CHECKING, Any

from . import patterns as _patterns
from ._frames import (
    GRID,
    INK,
    MUTED,
    SERIES,
    column,
    for_hole,
    group,
    is_blank,
    nice_step,
    numbers,
    other,
    plain,
    slots,
    text,
)  # fmt: skip
from ._frames import strata as _strata

if TYPE_CHECKING:
    from matplotlib.figure import Figure

A4 = (8.27, 11.69)
_LINE_IN = 0.125  # one line of small text, in inches
_PAD_PT = 3.0  # space kept between text and the rule or edge beside it


@dataclass(frozen=True)
class Track:
    """One test result plotted against depth, e.g. undrained shear strength.

    ``frame`` is the group's frame, or its four-letter code when the log is
    drawn from a dict of groups: ``Track("ISPT", "ISPT_TOP", "ISPT_NVAL", "N")``.
    """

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
    value = values[0] if values else None
    return None if is_blank(value) else value


def _show(value: object, unit: str = "") -> str:
    if is_blank(value):
        return "-"
    if isinstance(value, date):
        return value.strftime("%Y-%m-%d")
    if isinstance(value, float):
        value = f"{value:.2f}"
    return f"{value} {unit}".strip()


class _Fitter:
    """Wraps and trims text by its drawn width, so nothing spills out of its cell.

    Counting characters cannot do this: in a proportional font "WWW" and "ill"
    differ threefold in width.
    """

    def __init__(self, fig: Figure) -> None:
        from matplotlib.backends.backend_agg import FigureCanvasAgg

        self._renderer = FigureCanvasAgg(fig).get_renderer()
        self._dpi = fig.dpi
        self._widths: dict[tuple[str, float, str], float] = {}

    def width(self, text: str, size: float, weight: str = "normal") -> float:
        """Drawn width of one line, in points."""
        from matplotlib.font_manager import FontProperties

        key = (text, size, weight)
        if key not in self._widths:
            prop = FontProperties(size=size, weight=weight)
            w, _h, _d = self._renderer.get_text_width_height_descent(
                text, prop, ismath=False
            )
            self._widths[key] = w * 72 / self._dpi
        return self._widths[key]

    def trim(self, text: str, room: float, size: float, weight: str = "normal") -> str:
        """``text`` cut to fit ``room`` points, ending in an ellipsis if it was cut."""
        if self.width(text, size, weight) <= room:
            return text
        # Width grows with length, so bisect for the longest prefix that fits.
        low, high = 0, len(text)
        while low < high:
            mid = (low + high + 1) // 2
            if self.width(text[:mid].rstrip() + "…", size, weight) <= room:
                low = mid
            else:
                high = mid - 1
        return text[:low].rstrip() + "…"

    def wrap(
        self, text: str, room: float, size: float, lines: int
    ) -> tuple[list[str], bool]:
        """Greedy word wrap into at most ``lines`` lines; also whether it was cut.

        Every line returned fits ``room``: a single word wider than that is
        itself trimmed.
        """
        space = self.width(" ", size)
        out: list[str] = []
        current, used = "", 0.0
        words = text.split()
        for n, word in enumerate(words):
            w = self.width(word, size)
            if not current:
                current, used = word, w
            elif used + space + w <= room:
                current, used = f"{current} {word}", used + space + w
            elif len(out) == lines - 1:
                # Only as much of the rest as could possibly fit is worth measuring.
                rest = " ".join([current, *words[n:]])[: len(current) + 200]
                return [*out, self.trim(rest, room, size)], True
            else:
                out.append(current)
                current, used = word, w
        if current:
            out.append(current)
        fitted = [self.trim(line, room, size) for line in out]
        return fitted, fitted != out


def _header(
    fig: Figure,
    fit: _Fitter,
    box: tuple[float, float, float, float],
    proj: Any,
    loca: Any,
    hole: str,
) -> None:
    """The title strip and a four-by-three table of project and hole details."""
    ax = fig.add_axes(box)
    ax.set(xlim=(0, 1), ylim=(0, 1))
    ax.set_xticks([])
    ax.set_yticks([])
    for side in ax.spines.values():
        side.set_linewidth(0.8)
    width_pt = box[2] * A4[0] * 72
    title_floor = 0.66
    ax.plot([0, 1], [title_floor, title_floor], color=INK, lw=0.8)
    ax.text(0.012, 0.915, "BOREHOLE LOG", fontsize=6.5, color=MUTED, va="center")
    hole_w = fit.width(hole, 14, "bold")
    ax.text(
        0.988,
        0.83,
        plain(hole),
        fontsize=14,
        weight="bold",
        color=INK,
        ha="right",
        va="center",
    )
    full, room = _show(_first(proj, "PROJ_NAME")), width_pt * 0.976 - hole_w - 24
    # Step the project name down a size or two before cutting it short.
    size = next((s for s in (10, 9, 8) if fit.width(full, s, "bold") <= room), 8)
    name = fit.trim(full, room, size, "bold")
    ax.text(
        0.012, 0.775, plain(name), fontsize=size, weight="bold", color=INK, va="center"
    )

    datum = _first(loca, "LOCA_DATM") or _first(loca, "LOCA_ZDTM")
    level = _show(_first(loca, "LOCA_GL"), "m") + (f" ({datum})" if datum else "")
    cells = [
        ("Project no.", _show(_first(proj, "PROJ_ID"))),
        ("Location", _show(_first(proj, "PROJ_LOC"))),
        ("Client", _show(_first(proj, "PROJ_CLNT"))),
        ("Contractor", _show(_first(proj, "PROJ_CONT"))),
        ("Hole type", _show(_first(loca, "LOCA_TYPE"))),
        ("Easting", _show(_first(loca, "LOCA_NATE"), "m")),
        ("Northing", _show(_first(loca, "LOCA_NATN"), "m")),
        ("Ground level", level),
        ("Final depth", _show(_first(loca, "LOCA_FDEP"), "m")),
        ("Started", _show(_first(loca, "LOCA_STAR"))),
        ("Finished", _show(_first(loca, "LOCA_ENDD"))),
        ("Purpose", _show(_first(loca, "LOCA_PURP"))),
    ]
    row_h = title_floor / 3
    for k in range(1, 4):
        ax.plot([k / 4, k / 4], [0, title_floor], color=INK, lw=0.4)
    for k in range(1, 3):
        ax.plot([0, 1], [k * row_h, k * row_h], color=INK, lw=0.4)
    cell_pt = width_pt / 4 - 0.012 * width_pt - 2 * _PAD_PT
    for i, (label, value) in enumerate(cells):
        x = (i % 4) / 4 + 0.012
        top = title_floor - (i // 4) * row_h
        ax.text(
            x, top - row_h * 0.30, label.upper(), fontsize=5.2, color=MUTED, va="center"
        )
        ax.text(
            x,
            top - row_h * 0.70,
            plain(fit.trim(value, cell_pt, 7.5)),
            fontsize=7.5,
            color=INK,
            va="center",
        )


def borehole_log(
    geol: Any,
    *,
    hole: str | None = None,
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

    ``geol`` is the ``GEOL`` group, or the ``{group: frame}`` dict from
    laterite's ``.frames()``, which then also supplies ``LOCA``, ``SAMP`` and
    ``PROJ`` where it has them. ``loca``, ``proj`` and ``samples`` pass those
    groups directly; any left out simply stays blank. Data holding several
    holes needs ``hole`` to say which one to draw.
    ``tracks`` adds a column per test result. Text is fitted to its cell by its
    drawn width. Whatever does not fit or cannot be drawn is counted in the
    footer: strata without usable depths, descriptions cut short or left off
    a stratum too thin for a line, base depths and sample counts left off for
    want of room, samples in no stratum, and readings outside the hole's depth.
    """
    from matplotlib.figure import Figure
    from matplotlib.ticker import MaxNLocator

    groups = geol
    loca = for_hole(other(geol, "LOCA") if loca is None else loca, hole)
    samples = for_hole(other(geol, "SAMP") if samples is None else samples, hole)
    proj = other(geol, "PROJ") if proj is None else proj
    geol = for_hole(group(geol, "GEOL", top), hole)
    strata, dropped = _strata(geol, top, base, code, desc)
    if not strata:
        raise ValueError("no strata with both a top and a base depth")
    final = numbers([_first(loca, "LOCA_FDEP")])[0]
    depth = max(max(b for _t, b, _c, _d in strata), final or 0.0)
    level0 = numbers([_first(loca, "LOCA_GL")])[0]
    hole = _show(_first(loca, "LOCA_ID") or _first(geol, "LOCA_ID"))
    codes = [c or "Unspecified" for _t, _b, c, _d in strata]

    fig = Figure(figsize=A4)
    fit = _Fitter(fig)
    left, right, body_top, body_bottom = 0.06, 0.96, 0.80, 0.06
    _header(fig, fit, (left, 0.845, right - left, 0.115), proj, loca, hole)

    has_samples = samples is not None
    widths = [0.065, 0.085, 0.085, 0.43] + ([0.085] if has_samples else [])
    titles = ["Depth\n(m)", "Base\n(level)", "Legend", "Description"]
    titles += ["Samples"] if has_samples else []
    widths += [0.25 / max(1, len(tracks))] * len(tracks)
    titles += [t.label for t in tracks]
    scale = (right - left) / sum(widths)
    axes, x = [], left
    for width, title in zip(widths, titles, strict=True):
        ax = fig.add_axes((x, body_bottom, width * scale, body_top - body_bottom))
        ax.set(xlim=(0, 1), ylim=(depth, 0))
        ax.set_xticks([])
        ax.set_yticks([])
        for side in ax.spines.values():
            side.set_linewidth(0.6)
        ax.annotate(
            title, (0.5, 1), (0, 4), xycoords="axes fraction", textcoords="offset points",
            ha="center", va="bottom", fontsize=6.8, color=INK, weight="bold",
        )  # fmt: skip
        axes.append(ax)
        x += width * scale
    ax_depth, ax_base, ax_legend, ax_desc = axes[:4]
    ax_samp = axes[4] if has_samples else None
    track_axes = axes[5 if has_samples else 4 :]

    body_in = (body_top - body_bottom) * A4[1]
    per_m = body_in / depth  # inches of page per metre of hole

    step = nice_step(depth, 14)
    mark = step
    while mark < depth - 1e-9:
        ax_depth.plot([0.82, 1], [mark, mark], color=INK, lw=0.6)
        ax_depth.text(
            0.72, mark, f"{mark:g}", ha="right", va="center", fontsize=6.8, color=INK
        )
        mark += step

    desc_pt = widths[3] * scale * A4[0] * 72 - 2 * _PAD_PT - 2
    colours = slots(codes)
    hatched, shortened, unlabelled, undescribed = [], 0, 0, 0
    for t, b, c, d in strata:
        for ax in (ax_base, ax_desc):
            ax.plot([0, 1], [b, b], color=INK, lw=0.5)
        for ax in track_axes:
            # axhline spans the column whatever value range the readings set.
            ax.axhline(b, color=INK, lw=0.5, zorder=1)
        thick_in = (b - t) * per_m
        label = f"{b:.2f}" if level0 is None else f"{b:.2f}\n({level0 - b:.2f})"
        if thick_in >= _LINE_IN * (label.count("\n") + 1) + 0.06:
            ax_base.annotate(
                label, (0.5, b), (0, _PAD_PT), textcoords="offset points",
                ha="center", va="bottom", fontsize=6.3, color=INK, linespacing=1.1,
            )  # fmt: skip
        else:
            unlabelled += 1
        (bar,) = ax_legend.bar(
            0.5, b - t, bottom=t, width=1.0, color=colours[c or "Unspecified"], alpha=0.4,
            edgecolor=INK, linewidth=0.5,
        )  # fmt: skip
        soil = _patterns.primary_soil(d)
        if soil:
            hatched.append((soil, t, b, bar))
        room = int((thick_in - 0.07) / _LINE_IN)
        label = f"{c}: {d}" if c and d else c or d
        if room < 1:
            undescribed += bool(label)
            continue
        lines, cut = fit.wrap(label, desc_pt, 6.6, room)
        shortened += cut
        ax_desc.annotate(
            plain("\n".join(lines)), (0, t), (_PAD_PT + 1, -_PAD_PT),
            xycoords=("axes fraction", "data"), textcoords="offset points", ha="left",
            va="top", fontsize=6.6, color=INK, linespacing=1.2,
        )  # fmt: skip

    counted = uncounted = 0
    if ax_samp is not None:
        depths = numbers(column(samples, "SAMP_TOP"))
        try:
            kinds = column(samples, "SAMP_TYPE")
        except Exception:  # a frame without the column just loses the type codes
            kinds = [None] * len(depths)
        taken = [
            (d, text(k)) for d, k in zip(depths, kinds, strict=True) if d is not None
        ]
        placed: set[int] = set()  # so overlapping strata cannot count a sample twice
        samp_pt = widths[4] * scale * A4[0] * 72 - 2 * _PAD_PT
        for n, (t, b, _c, _d) in enumerate(strata):
            ax_samp.plot([0, 1], [b, b], color=INK, lw=0.5)
            last = n == len(strata) - 1
            tally: dict[str, int] = {}
            for i, (at, kind) in enumerate(taken):
                if i not in placed and (t <= at < b or (last and at == b)):
                    placed.add(i)
                    tally[kind] = tally.get(kind, 0) + 1
            room = max(0, int(((b - t) * per_m - 0.07) / _LINE_IN))
            lines = [
                f"{count} × {kind}" if kind else str(count)
                for kind, count in sorted(tally.items())
            ]
            shown = lines[:room]
            counted += sum(tally[k] for k in sorted(tally)[: len(shown)])
            ax_samp.annotate(
                plain("\n".join(fit.trim(line, samp_pt, 6.3) for line in shown)), (0.5, t),
                (0, -_PAD_PT), xycoords=("axes fraction", "data"), textcoords="offset points",
                ha="center", va="top", fontsize=6.3, color=INK, linespacing=1.2,
            )  # fmt: skip
        uncounted = len(taken) - counted

    below = 0
    absent: list[str] = []  # columns left empty, named in the footer
    for n, (ax, track) in enumerate(zip(track_axes, tracks, strict=True)):
        # Each column has its own heading, so a ninth may reuse the first colour.
        colour = SERIES[n % len(SERIES)]
        readings = track.frame
        if isinstance(readings, str):
            readings = other(groups, readings)
            if readings is None:
                absent.append(track.label.split("\n")[0])
                continue
        readings = for_hole(readings, hole)
        pts = sorted(
            (d, v)
            for d, v in zip(
                numbers(column(readings, track.depth)),
                numbers(column(readings, track.value)),
                strict=True,
            )
            if d is not None and v is not None
        )
        below += sum(not 0 <= d <= depth for d, _v in pts)
        pts = [(d, v) for d, v in pts if 0 <= d <= depth]
        if not pts:
            absent.append(track.label.split("\n")[0])
            continue
        values = [v for _d, v in pts]
        low, high = min(values), max(values)
        pad = (high - low) * 0.15 or abs(high) * 0.1 or 1.0
        # Start at zero unless that would squash the readings into a sliver.
        ax.set_xlim(0 if low >= 0 and low < 0.5 * high else low - pad, high + pad)
        ax.plot(
            values, [d for d, _v in pts], ls="none", marker="o", ms=3.2,
            color=colour, mec="white", mew=0.5,
        )  # fmt: skip
        ax.xaxis.set_major_locator(MaxNLocator(3, prune="both"))
        ax.tick_params(axis="x", labelsize=6, length=2, pad=1)
        ax.grid(axis="x", color=GRID, lw=0.5)
        ax.set_axisbelow(True)

    notes = [
        f"{len(strata)} strata to {depth:g} m",
        f"1 cm : {depth / (body_in * 2.54):.2g} m",
    ]
    if counted or uncounted:
        notes.append(f"{counted + uncounted} samples, by type per stratum")
    if uncounted:
        notes.append(f"{uncounted} sample(s) not shown")
    if shortened:
        notes.append(f"{shortened} description(s) shortened to fit")
    if undescribed:
        notes.append(f"{undescribed} description(s) not printed: stratum too thin")
    if absent:
        notes.append(f"no readings to show for {', '.join(absent)}")
    if below:
        notes.append(f"{below} reading(s) outside the hole's depth not shown")
    if unlabelled:
        notes.append(f"{unlabelled} base depth(s) not printed")
    if dropped:
        notes.append(f"{dropped} stratum row(s) without usable depths left out")
    width_pt = (right - left) * A4[0] * 72
    key = "Legend colour: " + ", ".join(colours) + ". Pattern: principal soil."
    credit_w = fit.width(credit, 6.3) + 12 if credit else 0
    for y, footer, room in (
        (0.045, " · ".join(notes), width_pt),
        (0.031, key, width_pt - credit_w),
    ):
        fig.text(
            left,
            y,
            plain(fit.trim(footer, room, 6.3)),
            fontsize=6.3,
            color=MUTED,
            va="top",
        )
    if credit:
        fig.text(
            right, 0.031, plain(credit), fontsize=6.3, color=MUTED, va="top", ha="right"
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
