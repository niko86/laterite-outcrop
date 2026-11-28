"""A one-page borehole log: a header from PROJ and LOCA, then columns against depth.

The page carries the project and hole details, a depth scale, reduced levels,
a hatched legend, the full stratum descriptions, sample marks and any number
of test results plotted against depth. The whole hole is drawn on one page,
so the depth scale follows from the hole's depth; this does not page a deep
hole across continuation sheets.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import date
from os import PathLike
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
BODY_CM = 20.0  # height of a paged sheet's depth columns, so 1:50 is 10 m a sheet
MAX_SHEETS = 200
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
    strap: str = "BOREHOLE LOG",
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
    ax.text(0.012, 0.915, strap, fontsize=6.5, color=MUTED, va="center")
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
    cell_pt = width_pt / 4 - 0.012 * width_pt - 2 * _PAD_PT - 3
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


@dataclass
class _Hole:
    """One hole, read and counted once, then drawn on one sheet or on several."""

    strata: list[tuple[float, float, str, str]]
    samples: list[list[tuple[float, str]]] | None  # per stratum, or None for no column
    tracks: list[tuple[str, list[tuple[float, float]], tuple[float, float] | None]]
    colours: dict[str, str]
    depth: float
    level0: float | None
    name: str
    loca: Any
    proj: Any
    notes: list[str]  # what could not be drawn at all, said on every sheet


def _read(
    geol: Any,
    hole: str | None,
    loca: Any,
    proj: Any,
    samples: Any,
    tracks: list[Track] | tuple[Track, ...],
    code: str,
    top: str,
    base: str,
    desc: str,
) -> _Hole:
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
    notes: list[str] = []

    per_stratum: list[list[tuple[float, str]]] | None = None
    if samples is not None:
        depths = numbers(column(samples, "SAMP_TOP"))
        try:
            kinds = column(samples, "SAMP_TYPE")
        except Exception:  # a frame without the column just loses the type codes
            kinds = [None] * len(depths)
        taken = [
            (d, text(k)) for d, k in zip(depths, kinds, strict=True) if d is not None
        ]
        placed: set[int] = set()  # so overlapping strata cannot count a sample twice
        per_stratum = []
        for n, (t, b, _c, _d) in enumerate(strata):
            last = n == len(strata) - 1
            mine = []
            for i, (at, kind) in enumerate(taken):
                if i not in placed and (t <= at < b or (last and at == b)):
                    placed.add(i)
                    mine.append((at, kind))
            per_stratum.append(mine)
        if len(taken) > len(placed):
            notes.append(
                f"{len(taken) - len(placed)} sample(s) in no stratum not shown"
            )

    outside = 0
    absent: list[str] = []
    read_tracks: list[
        tuple[str, list[tuple[float, float]], tuple[float, float] | None]
    ] = []
    for track in tracks:
        readings = track.frame
        if isinstance(readings, str):
            readings = other(groups, readings)
        pts: list[tuple[float, float]] = []
        if readings is not None:
            readings = for_hole(readings, hole)
            pairs = zip(
                numbers(column(readings, track.depth)),
                numbers(column(readings, track.value)),
                strict=True,
            )
            every = sorted((d, v) for d, v in pairs if d is not None and v is not None)
            pts = [(d, v) for d, v in every if 0 <= d <= depth]
            outside += len(every) - len(pts)
        limits = None
        if pts:
            low, high = min(v for _d, v in pts), max(v for _d, v in pts)
            pad = (high - low) * 0.15 or abs(high) * 0.1 or 1.0
            # Start at zero unless that would squash the readings into a sliver.
            limits = (0 if low >= 0 and low < 0.5 * high else low - pad, high + pad)
        else:
            absent.append(track.label.split("\n")[0])
        read_tracks.append((track.label, pts, limits))
    if absent:
        notes.append(f"no readings to show for {', '.join(absent)}")
    if outside:
        notes.append(f"{outside} reading(s) outside the hole's depth not shown")
    if dropped:
        notes.append(f"{dropped} stratum row(s) without usable depths left out")
    return _Hole(
        strata=strata,
        samples=per_stratum,
        tracks=read_tracks,
        colours=slots([c or "Unspecified" for _t, _b, c, _d in strata]),
        depth=depth,
        level0=numbers([_first(loca, "LOCA_GL")])[0],
        name=_show(_first(loca, "LOCA_ID") or _first(geol, "LOCA_ID")),
        loca=loca,
        proj=proj,
        notes=notes,
    )


def _sheet(
    h: _Hole,
    window: tuple[float, float],
    sheet: tuple[int, int],
    scale: int | None,
    credit: str | None,
    tile_mm: float,
) -> Figure:
    """Draw the part of the hole between ``window``'s two depths on one A4 sheet."""
    from matplotlib.figure import Figure
    from matplotlib.ticker import MaxNLocator

    w0, w1 = window
    span = w1 - w0
    paged = scale is not None
    fig = Figure(figsize=A4)
    fit = _Fitter(fig)
    left, right, body_top = 0.06, 0.96, 0.80
    # A paged body is exactly BODY_CM tall, so that 1:N is true on paper.
    body_bottom = body_top - BODY_CM / (A4[1] * 2.54) if paged else 0.06
    strap = "BOREHOLE LOG"
    if paged:
        strap += f"  ·  SHEET {sheet[0]} OF {sheet[1]}  ·  SCALE 1:{scale}"
    _header(fig, fit, (left, 0.845, right - left, 0.115), h.proj, h.loca, h.name, strap)

    has_samples = h.samples is not None
    widths = [0.065, 0.085, 0.085, 0.43] + ([0.085] if has_samples else [])
    titles = ["Depth\n(m)", "Base\n(level)", "Legend", "Description"]
    titles += ["Samples"] if has_samples else []
    widths += [0.25 / max(1, len(h.tracks))] * len(h.tracks)
    titles += [label for label, _pts, _limits in h.tracks]
    unit = (right - left) / sum(widths)
    axes, x = [], left
    for width, title in zip(widths, titles, strict=True):
        ax = fig.add_axes((x, body_bottom, width * unit, body_top - body_bottom))
        ax.set(xlim=(0, 1), ylim=(w1, w0))
        ax.set_xticks([])
        ax.set_yticks([])
        for side in ax.spines.values():
            side.set_linewidth(0.6)
        ax.annotate(
            title, (0.5, 1), (0, 4), xycoords="axes fraction", textcoords="offset points",
            ha="center", va="bottom", fontsize=6.8, color=INK, weight="bold",
        )  # fmt: skip
        axes.append(ax)
        x += width * unit
    ax_depth, ax_base, ax_legend, ax_desc = axes[:4]
    ax_samp = axes[4] if has_samples else None
    track_axes = axes[5 if has_samples else 4 :]

    body_in = (body_top - body_bottom) * A4[1]
    per_m = body_in / span  # inches of page per metre of hole

    step = nice_step(span, 14)
    mark = (math.floor(w0 / step + 1e-9) + 1) * step
    end = min(w1, h.depth)  # the scale stops where the hole does
    while mark < end - 1e-9:
        ax_depth.plot([0.82, 1], [mark, mark], color=INK, lw=0.6)
        ax_depth.text(
            0.72, mark, f"{mark:g}", ha="right", va="center", fontsize=6.8, color=INK
        )
        mark += step
    if paged:  # a continuation sheet has to say where it starts and stops
        for at, va, dy in ((w0, "top", -_PAD_PT), (w1, "bottom", _PAD_PT)):
            if at > h.depth:
                continue
            ax_depth.annotate(
                f"{at:g}", (0.72, at), (0, dy), textcoords="offset points",
                ha="right", va=va, fontsize=6.8, color=INK, weight="bold",
            )  # fmt: skip

    desc_pt = widths[3] * unit * A4[0] * 72 - 2 * _PAD_PT - 2
    samp_pt = widths[4] * unit * A4[0] * 72 - 2 * _PAD_PT if has_samples else 0.0
    hatched, shortened, unlabelled, undescribed, unlisted = [], 0, 0, 0, 0
    for n, (t, b, c, d) in enumerate(h.strata):
        top, bottom = max(t, w0), min(b, w1)
        if bottom <= top:
            continue
        carried, ends = t < w0, b <= w1 + 1e-9
        thick_in = (bottom - top) * per_m
        if ends:
            for ax in (ax_base, ax_desc, *([ax_samp] if ax_samp else [])):
                ax.plot([0, 1], [b, b], color=INK, lw=0.5)
            for ax in track_axes:
                # axhline spans the column whatever value range the readings set.
                ax.axhline(b, color=INK, lw=0.5, zorder=1)
            label = f"{b:.2f}" if h.level0 is None else f"{b:.2f}\n({h.level0 - b:.2f})"
            if thick_in >= _LINE_IN * (label.count("\n") + 1) + 0.06:
                ax_base.annotate(
                    label, (0.5, b), (0, _PAD_PT), textcoords="offset points",
                    ha="center", va="bottom", fontsize=6.3, color=INK, linespacing=1.1,
                )  # fmt: skip
            else:
                unlabelled += 1
        (bar,) = ax_legend.bar(
            0.5, bottom - top, bottom=top, width=1.0,
            color=h.colours[c or "Unspecified"], alpha=0.4, edgecolor=INK, linewidth=0.5,
        )  # fmt: skip
        soil = _patterns.primary_soil(d)
        if soil:
            hatched.append((soil, top, bottom, bar))

        if ax_samp is not None and h.samples is not None:
            tally: dict[str, int] = {}
            for at, kind in h.samples[n]:
                # Half-open, so a sample on a sheet boundary is listed on one sheet only.
                if top <= at < bottom or at == b == bottom:
                    tally[kind] = tally.get(kind, 0) + 1
            lines = [
                f"{count} × {kind}" if kind else str(count)
                for kind, count in sorted(tally.items())
            ]
            fits = lines[: max(0, int((thick_in - 0.07) / _LINE_IN))]
            unlisted += sum(tally.values()) - sum(
                tally[k] for k in sorted(tally)[: len(fits)]
            )
            ax_samp.annotate(
                plain("\n".join(fit.trim(line, samp_pt, 6.3) for line in fits)), (0.5, top),
                (0, -_PAD_PT), xycoords=("axes fraction", "data"), textcoords="offset points",
                ha="center", va="top", fontsize=6.3, color=INK, linespacing=1.2,
            )  # fmt: skip

        room = int((thick_in - 0.07) / _LINE_IN)
        name = f"{c} (continued)" if carried and c else "(continued)" if carried else c
        label = f"{name}: {d}" if name and d else name or d
        if room < 1:
            undescribed += bool(label)
            continue
        lines, cut = fit.wrap(label, desc_pt, 6.6, room)
        shortened += cut
        ax_desc.annotate(
            plain("\n".join(lines)), (0, top), (_PAD_PT + 1, -_PAD_PT),
            xycoords=("axes fraction", "data"), textcoords="offset points", ha="left",
            va="top", fontsize=6.6, color=INK, linespacing=1.2,
        )  # fmt: skip

    if paged and w0 < h.depth <= w1 + 1e-9:
        for ax in axes:
            ax.axhline(h.depth, color=INK, lw=1.3, zorder=4)
        if (w1 - h.depth) * per_m >= _LINE_IN + 0.08:
            ax_desc.annotate(
                f"End of hole at {h.depth:.2f} m", (0, h.depth), (_PAD_PT + 1, -_PAD_PT - 1),
                xycoords=("axes fraction", "data"), textcoords="offset points", ha="left",
                va="top", fontsize=6.6, color=INK, weight="bold",
            )  # fmt: skip

    for n, (ax, (_label, pts, limits)) in enumerate(
        zip(track_axes, h.tracks, strict=True)
    ):
        if limits is None:
            continue
        ax.set_xlim(*limits)  # the whole hole's range, so sheets read on one scale
        here = [(d, v) for d, v in pts if w0 <= d <= w1]
        ax.plot(
            [v for _d, v in here], [d for d, _v in here], ls="none", marker="o", ms=3.2,
            # Each column has its own heading, so a ninth may reuse the first colour.
            color=SERIES[n % len(SERIES)], mec="white", mew=0.5,
        )  # fmt: skip
        ax.xaxis.set_major_locator(MaxNLocator(3, prune="both"))
        ax.tick_params(axis="x", labelsize=6, length=2, pad=1)
        ax.grid(axis="x", color=GRID, lw=0.5)
        ax.set_axisbelow(True)

    if paged:
        notes = [f"{w0:g} m to {min(w1, h.depth):g} m of {h.depth:g} m"]
    else:
        notes = [
            f"{len(h.strata)} strata to {h.depth:g} m",
            f"1 cm : {span / (body_in * 2.54):.2g} m",
        ]
    if h.samples is not None:
        total = sum(len(s) for s in h.samples)
        notes.append(f"{total} samples, by type per stratum")
    if unlisted:
        notes.append(f"{unlisted} sample(s) not listed for want of room")
    if shortened:
        notes.append(f"{shortened} description(s) shortened to fit")
    if undescribed:
        notes.append(f"{undescribed} description(s) not printed: stratum too thin")
    if unlabelled:
        notes.append(f"{unlabelled} base depth(s) not printed")
    notes += h.notes
    width_pt = (right - left) * A4[0] * 72
    key = "Legend colour: " + ", ".join(h.colours) + ". Pattern: principal soil."
    credit_w = fit.width(credit, 6.3) + 12 if credit else 0
    foot = body_bottom - 0.022
    lines, _cut = fit.wrap(" · ".join(notes), width_pt, 6.3, 2)
    lines.append(fit.trim(key, width_pt - credit_w, 6.3))
    for row, line in enumerate(lines):
        fig.text(
            left, foot - 0.014 * row, plain(line), fontsize=6.3, color=MUTED, va="top"
        )
    if credit:
        fig.text(
            right, foot - 0.014 * (len(lines) - 1), plain(credit),
            fontsize=6.3, color=MUTED, va="top", ha="right",
        )  # fmt: skip

    if hatched:
        from matplotlib.backends.backend_agg import FigureCanvasAgg

        FigureCanvasAgg(fig).draw()
        box = ax_legend.get_window_extent()
        tile_px = tile_mm / 25.4 * fig.dpi
        tile_x, tile_y = tile_px / box.width, tile_px / (box.height / span)
        for soil, top, bottom, bar in hatched:
            # Tiles are anchored to depth zero, so hatching carries on unbroken
            # from one sheet to the next.
            _patterns.draw(ax_legend, soil, 0.0, 1.0, top, bottom, tile_x, tile_y, bar)
    return fig


_DOC = """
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
    """Draw one borehole on a single A4 sheet, at whatever scale fits it.

    For a hole too deep to read on one sheet, use ``borehole_log_pages``.
    """
    h = _read(geol, hole, loca, proj, samples, tracks, code, top, base, desc)
    return _sheet(h, (0.0, h.depth), (1, 1), None, credit, tile_mm)


def borehole_log_pages(
    geol: Any,
    *,
    scale: int = 50,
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
) -> list[Figure]:
    """Draw one borehole at 1:``scale`` over as many A4 sheets as it needs.

    Each sheet's body is 20 cm tall, so 1:50 puts 10 m on a sheet. A stratum
    that crosses a sheet boundary is marked "(continued)" on the next sheet,
    and the last sheet rules off the end of the hole. Save the sheets as one
    PDF with ``save_pages``.
    """
    if scale <= 0:
        raise ValueError("scale is the N of 1:N and must be positive")
    h = _read(geol, hole, loca, proj, samples, tracks, code, top, base, desc)
    per_sheet = BODY_CM * scale / 100  # metres of hole on one sheet
    count = max(1, math.ceil(h.depth / per_sheet - 1e-9))
    if count > MAX_SHEETS:
        raise ValueError(
            f"1:{scale} would take {count} sheets for {h.depth:g} m; "
            f"choose a smaller scale (the limit is {MAX_SHEETS} sheets)"
        )
    return [
        _sheet(
            h,
            (i * per_sheet, (i + 1) * per_sheet),
            (i + 1, count),
            scale,
            credit,
            tile_mm,
        )
        for i in range(count)
    ]


borehole_log.__doc__ = (borehole_log.__doc__ or "") + _DOC
borehole_log_pages.__doc__ = (borehole_log_pages.__doc__ or "") + _DOC


def save_pages(figures: list[Figure], path: str | PathLike[str]) -> None:
    """Write log sheets to one multi-page PDF, in order."""
    from matplotlib.backends.backend_pdf import PdfPages

    with PdfPages(path) as pdf:
        for figure in figures:
            pdf.savefig(figure)
