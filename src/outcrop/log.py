"""A one-page borehole log: a header from PROJ and LOCA, then columns against depth.

The page carries the project and hole details, a depth scale, reduced levels,
a hatched legend, the full stratum descriptions, sample marks and any number
of test results plotted against depth. The whole hole is drawn on one page,
so the depth scale follows from the hole's depth; this does not page a deep
hole across continuation sheets.
"""

from __future__ import annotations

import math
from collections.abc import Mapping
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
SHADE = "#eef1f4"  # label cells and column headings
WATER = "#1b64be"
_LINE_IN = 0.125  # one line of small text, in inches
_SLACK = 1.03  # measured widths are padded a little: a clipped letter is worse than a short line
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

    def __init__(self) -> None:
        self._widths: dict[tuple[str, float, str], float] = {}

    def width(self, text: str, size: float, weight: str = "normal") -> float:
        """Drawn width of one line, in points.

        Measured from the font's outlines, not from a rendered bitmap: a raster
        renderer rounds each glyph to whole pixels, so its answer changes with
        the resolution the figure is later saved at.
        """
        from matplotlib.font_manager import FontProperties
        from matplotlib.textpath import text_to_path

        key = (text, size, weight)
        if key not in self._widths:
            prop = FontProperties(size=size, weight=weight)
            w, _h, _d = text_to_path.get_text_width_height_descent(
                text, prop, ismath=False
            )
            self._widths[key] = w * _SLACK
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


@dataclass
class _Hole:
    """One hole, read and counted once, then drawn on one sheet or on several."""

    strata: list[tuple[float, float, str, str]]
    samples: list[list[tuple[float, str]]] | None  # per stratum, or None for no column
    water: (
        list[tuple[float, float | None]] | None
    )  # (struck, rose to), or None for no column
    tracks: list[tuple[str, list[tuple[float, float]], tuple[float, float] | None]]
    units: list[tuple[float, float, str, str]]  # (top, base, name, code) per unit
    colours: dict[str, str]
    depth: float
    level0: float | None
    name: str
    loca: Any
    proj: Any
    notes: list[str]  # what could not be drawn at all, said on every sheet


def _units(
    geol: Any,
    abbr: Any,
    top: str,
    base: str,
    unit: str | None,
    given: Mapping[str, str] | None,
) -> list[tuple[float, float, str, str]]:
    """Each run of consecutive strata sharing a geological unit, as one span.

    A log that names the unit beside every stratum says "London Clay" six
    times; a span says it once. A unit's code is spelt out from ``given``,
    or else from ``ABBR`` where the data defines it there.
    """
    if unit is None:
        return []
    try:
        codes = [text(c) for c in column(geol, unit)]
    except Exception:  # no such heading: the log just has no geology column
        return []
    names: dict[str, str] = {}
    if abbr is not None:
        try:
            rows = zip(
                column(abbr, "ABBR_HDNG"),
                column(abbr, "ABBR_CODE"),
                column(abbr, "ABBR_DESC"),
                strict=True,
            )
            names = {
                text(c): text(d) for h, c, d in rows if text(h) == unit and text(d)
            }
        except Exception:
            names = {}
    tops, bases = numbers(column(geol, top)), numbers(column(geol, base))
    rows = sorted(
        (t, b, c)
        for t, b, c in zip(tops, bases, codes, strict=True)
        if t is not None and b is not None and b > t
    )
    runs: list[tuple[float, float, str]] = []
    for t, b, c in rows:
        if runs and runs[-1][2] == c and abs(runs[-1][1] - t) < 1e-9:
            runs[-1] = (runs[-1][0], b, c)
        else:
            runs.append((t, b, c))
    names |= given or {}
    return [(t, b, names.get(c, c), c) for t, b, c in runs if c]


def _read(
    geol: Any,
    hole: str | None,
    loca: Any,
    proj: Any,
    samples: Any,
    water: Any,
    tracks: list[Track] | tuple[Track, ...],
    code: str,
    top: str,
    base: str,
    desc: str,
    unit: str | None,
    unit_names: Mapping[str, str] | None,
) -> _Hole:
    groups = geol
    loca = for_hole(other(geol, "LOCA") if loca is None else loca, hole)
    samples = for_hole(other(geol, "SAMP") if samples is None else samples, hole)
    proj = other(geol, "PROJ") if proj is None else proj
    water = for_hole(other(geol, "WSTG") if water is None else water, hole)
    geol = for_hole(group(geol, "GEOL", top), hole)
    strata, dropped = _strata(geol, top, base, code, desc)
    units = _units(geol, other(groups, "ABBR"), top, base, unit, unit_names)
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

    strikes: list[tuple[float, float | None]] | None = None
    if water is not None:
        struck = numbers(column(water, "WSTG_DPTH"))
        rose: list[float | None] = [None] * len(struck)
        for heading in ("WSTG_ROSE", "WSTG_POST"):  # AGS4, then the AGS3 name
            try:
                rose = numbers(column(water, heading))
                break
            except Exception:
                continue
        strikes = sorted(
            ((s, r) for s, r in zip(struck, rose, strict=True) if s is not None),
            key=lambda pair: pair[0],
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
        water=strikes,
        tracks=read_tracks,
        units=units,
        colours=slots([c or "Unspecified" for _t, _b, c, _d in strata]),
        depth=depth,
        level0=numbers([_first(loca, "LOCA_GL")])[0],
        name=_show(_first(loca, "LOCA_ID") or _first(geol, "LOCA_ID")),
        loca=loca,
        proj=proj,
        notes=notes,
    )


def _header(
    fig: Figure,
    fit: _Fitter,
    box: tuple[float, float, float, float],
    h: _Hole,
    sheet_text: str,
) -> None:
    """A ruled table of project and hole details, title and hole ID on its first row."""
    ax = fig.add_axes(box, label="header")
    ax.set(xlim=(0, 1), ylim=(0, 1))
    ax.set_xticks([])
    ax.set_yticks([])
    for side in ax.spines.values():
        side.set_linewidth(0.9)
    width_pt = box[2] * A4[0] * 72
    proj, loca = h.proj, h.loca
    datum = _first(loca, "LOCA_DATM") or _first(loca, "LOCA_ZDTM")
    level = _show(_first(loca, "LOCA_GL"), "m") + (f" {datum}" if datum else "")
    east, north = _first(loca, "LOCA_NATE"), _first(loca, "LOCA_NATN")
    grid = (
        "-" if east is None and north is None else f"E {_show(east)}  N {_show(north)}"
    )
    start, end = _show(_first(loca, "LOCA_STAR")), _show(_first(loca, "LOCA_ENDD"))
    dates = start if end in ("-", start) else f"{start} to {end}"
    rows = [
        ("Project", _show(_first(proj, "PROJ_NAME")), "Project no.", _show(_first(proj, "PROJ_ID"))),
        ("Client", _show(_first(proj, "PROJ_CLNT")), "Engineer", _show(_first(proj, "PROJ_ENG"))),
        ("Method", _show(_first(loca, "LOCA_TYPE")), "Ground level", level),
        ("Coordinates", grid, "Dates", dates),
        ("Final depth", _show(_first(loca, "LOCA_FDEP") or h.depth, "m"), "Sheet", sheet_text),
    ]  # fmt: skip
    # Column edges: label, value, label, value.
    c0, c1, c2, c3 = 0.0, 0.125, 0.63, 0.775
    row_h = 1 / (len(rows) + 1.35)  # the title row is a little taller
    title_floor = 1 - 1.35 * row_h
    pad = 0.012

    ax.fill([c2, c3, c3, c2], [0, 0, 1, 1], color=SHADE, lw=0)
    for edge in (c2, c3):
        ax.plot([edge, edge], [0, 1], color=INK, lw=0.5)
    ax.plot([c1, c1], [0, title_floor], color=INK, lw=0.5)
    for k in range(len(rows)):
        y = title_floor - k * row_h
        ax.plot([0, 1], [y, y], color=INK, lw=0.5 if k else 0.9)

    mid = (1 + title_floor) / 2
    ax.text(
        pad, mid, "BOREHOLE LOG", fontsize=12, weight="bold", color=INK, va="center"
    )
    ax.text(
        c2 + pad, mid, "Borehole", fontsize=7.5, weight="bold", color=INK, va="center"
    )
    name = fit.trim(h.name, (1 - c3 - 2 * pad) * width_pt, 12, "bold")
    ax.text(
        c3 + pad, mid, plain(name), fontsize=12, weight="bold", color=INK, va="center"
    )
    for k, (label_a, value_a, label_b, value_b) in enumerate(rows):
        y = title_floor - (k + 0.5) * row_h
        for x, label, value, room in (
            (c0, label_a, value_a, c2 - c1),
            (c2, label_b, value_b, 1 - c3),
        ):
            ax.text(
                x + pad, y, label, fontsize=7, weight="bold", color=INK, va="center"
            )
            value = fit.trim(value, (room - 2 * pad) * width_pt, 7.5)
            x_value = (c1 if x == c0 else c3) + pad
            ax.text(x_value, y, plain(value), fontsize=7.5, color=INK, va="center")


def _sheet(
    h: _Hole,
    window: tuple[float, float],
    sheet: tuple[int, int],
    scale: int | None,
    credit: str | None,
    tile_mm: float,
    colour: bool,
) -> Figure:
    """Draw the part of the hole between ``window``'s two depths on one A4 sheet."""
    from matplotlib.figure import Figure
    from matplotlib.ticker import MaxNLocator

    w0, w1 = window
    span = w1 - w0
    paged = scale is not None
    fig = Figure(figsize=A4)
    fit = _Fitter()
    left, right, body_top, band = 0.06, 0.94, 0.795, 0.03
    # A paged body is exactly BODY_CM tall, so that 1:N is true on paper.
    body_bottom = body_top - BODY_CM / (A4[1] * 2.54) if paged else 0.125
    foot_top, foot_bottom = (
        body_bottom - 0.022,
        0.045,
    )  # room for the tracks' value ticks
    sheet_text = f"{sheet[0]} of {sheet[1]}" + (f" at 1:{scale}" if paged else "")
    _header(fig, fit, (left, 0.845, right - left, 0.115), h, sheet_text)

    # A water column with no strike in it is an empty box the full height of the page.
    has_samples, has_water = h.samples is not None, bool(h.water)
    datum = _first(h.loca, "LOCA_DATM") or _first(h.loca, "LOCA_ZDTM")
    columns = [("depth", "Depth\n[m]", 0.07), ("legend", "Legend", 0.08)]
    if h.units:
        columns.append(("unit", "Geology", 0.058))
    columns.append(("desc", "Description of strata", 0.40))
    columns.append(("level", f"Level\n[m{f' {datum}' if datum else ''}]", 0.085))
    if has_samples:
        columns.append(("samples", "Samples", 0.085))
    if has_water:
        columns.append(("water", "Water", 0.08))
    columns += [(f"track{n}", label, 0.22 / len(h.tracks)) for n, (label, _p, _l) in enumerate(h.tracks)]  # fmt: skip
    unit = (right - left) / sum(w for _k, _t, w in columns)
    axes: dict[str, Any] = {}
    widths: dict[str, float] = {}
    x = left
    for key, title, width in columns:
        head = fig.add_axes(
            (x, body_top, width * unit, band), facecolor=SHADE, label=f"head:{key}"
        )
        head.set_xticks([])
        head.set_yticks([])
        for side in head.spines.values():
            side.set_linewidth(0.6)
        head.text(
            0.5, 0.5, title, ha="center", va="center", fontsize=6.6, color=INK,
            weight="bold", linespacing=1.05, transform=head.transAxes,
        )  # fmt: skip
        # Labelled, so a caller can find a column: fig.axes by get_label().
        ax = fig.add_axes(
            (x, body_bottom, width * unit, body_top - body_bottom), label=key
        )
        ax.set(xlim=(0, 1), ylim=(w1, w0))
        ax.set_xticks([])
        ax.set_yticks([])
        for side in ax.spines.values():
            side.set_linewidth(0.6)
        axes[key] = ax
        widths[key] = width * unit * A4[0] * 72  # in points
        x += width * unit
    ax_depth, ax_legend, ax_desc, ax_level = (axes[k] for k in ("depth", "legend", "desc", "level"))  # fmt: skip
    ax_samp = axes.get("samples")
    track_axes = [axes[f"track{n}"] for n in range(len(h.tracks))]
    ruled = [ax_desc, ax_level, *([ax_samp] if ax_samp else [])]

    body_in = (body_top - body_bottom) * A4[1]
    per_m = body_in / span  # inches of page per metre of hole

    end = min(w1, h.depth)  # the scale stops where the hole does
    step = nice_step(span, 14)
    for minor in (True, False):
        gap = step / 2 if minor else step
        mark = (math.floor(w0 / gap + 1e-9) + 1) * gap
        while mark < end - 1e-9:
            ax_depth.plot([0.9 if minor else 0.78, 1], [mark, mark], color=INK, lw=0.5)
            if not minor:
                ax_depth.text(0.7, mark, f"{mark:g}", ha="right", va="center", fontsize=6.8, color=INK)  # fmt: skip
            mark += gap
    if paged:  # a continuation sheet has to say where it starts and stops
        for at, va, dy in ((w0, "top", -_PAD_PT), (w1, "bottom", _PAD_PT)):
            if at > h.depth:
                continue
            ax_depth.annotate(
                f"{at:g}", (0.7, at), (0, dy), textcoords="offset points",
                ha="right", va=va, fontsize=6.8, color=INK, weight="bold",
            )  # fmt: skip

    desc_pt = widths["desc"] - 2 * _PAD_PT - 2
    samp_pt = widths.get("samples", 0.0) - 2 * _PAD_PT
    hatched, shortened, unlabelled, undescribed, unlisted = [], 0, 0, 0, 0
    overleaf = False

    def lines_in(t: float, b: float) -> int:
        """How many lines of description fit in a stratum's part of this sheet."""
        return int(((min(b, w1) - max(t, w0)) * per_m - 0.07) / _LINE_IN)

    for n, (t, b, c, d) in enumerate(h.strata):
        top, bottom = max(t, w0), min(b, w1)
        if bottom <= top:
            continue
        carried, ends = t < w0, b <= w1 + 1e-9
        overleaf = overleaf or not ends
        thick_in = (bottom - top) * per_m
        if ends:
            # Between two strata too thin to describe, a full rule only stacks
            # hairlines on each other; the legend column still shows the boundary.
            below = h.strata[n + 1] if n + 1 < len(h.strata) else None
            faint = (
                lines_in(t, b) < 1 and below is not None and lines_in(*below[:2]) < 1
            )
            for ax in ruled:
                ax.plot(
                    [0, 1],
                    [b, b],
                    color=GRID if faint else INK,
                    lw=0.4 if faint else 0.5,
                )
            for ax in track_axes:
                # axhline spans the column whatever value range the readings set.
                ax.axhline(b, color=INK, lw=0.5, zorder=1)
            label = (
                f"({b:.2f})" if h.level0 is None else f"{h.level0 - b:.2f}\n({b:.2f})"
            )
            if thick_in >= _LINE_IN * (label.count("\n") + 1) + 0.06:
                ax_level.annotate(
                    label, (0.5, b), (0, _PAD_PT), textcoords="offset points",
                    ha="center", va="bottom", fontsize=6.3, color=INK, linespacing=1.1,
                )  # fmt: skip
            else:
                unlabelled += 1
        tint = h.colours[c or "Unspecified"] if colour else "white"
        (bar,) = ax_legend.bar(
            0.5, bottom - top, bottom=top, width=1.0, color=tint,
            alpha=0.4 if colour else 1.0, edgecolor=INK, linewidth=0.5,
        )  # fmt: skip
        soil = _patterns.primary_soil(d, c)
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

        room = lines_in(t, b)
        label = (d or c) if not carried else f"(continued) {d or c}".strip()
        if colour and c and d:
            label = f"{c}: {label}"
        if room < 1:
            # A sliver that carries on overleaf is described there, so it is not lost.
            undescribed += bool(label) and ends
            continue
        lines, cut = fit.wrap(label, desc_pt, 6.6, room)
        shortened += cut
        ax_desc.annotate(
            plain("\n".join(lines)), (0, top), (_PAD_PT + 1, -_PAD_PT),
            xycoords=("axes fraction", "data"), textcoords="offset points", ha="left",
            va="top", fontsize=6.6, color=INK, linespacing=1.2,
        )  # fmt: skip

    if paged and w0 < h.depth <= w1 + 1e-9:
        for ax in axes.values():
            ax.axhline(h.depth, color=INK, lw=1.3, zorder=4)
        if (w1 - h.depth) * per_m >= _LINE_IN + 0.08:
            ax_desc.annotate(
                f"End of hole at {h.depth:.2f} m", (0, h.depth), (_PAD_PT + 1, -_PAD_PT - 1),
                xycoords=("axes fraction", "data"), textcoords="offset points", ha="left",
                va="top", fontsize=6.6, color=INK, weight="bold",
            )  # fmt: skip

    if h.units:
        ax_unit = axes["unit"]
        for t, b, full, short in h.units:
            top, bottom = max(t, w0), min(b, w1)
            if bottom <= top:
                continue
            if b <= w1 + 1e-9:
                ax_unit.plot([0, 1], [b, b], color=INK, lw=0.5)
            # Read up the page, as on a drawing's margin. A name too long for its
            # span gives way to the unit's code: "AL" says more than "Al…".
            room = (bottom - top) * per_m * 72 - 2 * _PAD_PT
            name = fit.trim(full, room, 6.6, "bold")
            if name != full:
                name = fit.trim(short, room, 6.6, "bold")
            if name:
                ax_unit.text(
                    0.5, (top + bottom) / 2, plain(name), rotation=90, ha="center",
                    va="center", fontsize=6.6, weight="bold", color=INK,
                )  # fmt: skip

    if has_water and h.water is not None:
        ax_water = axes["water"]
        for struck, rose in h.water:
            for at, filled, word in (
                (struck, False, "struck"),
                (rose, True, "rose to"),
            ):
                if at is None or not w0 <= at <= w1:
                    continue
                ax_water.plot(
                    [0.22], [at], marker="v", ms=5.5, mec=WATER, mew=0.9,
                    mfc=WATER if filled else "white", ls="none", zorder=3, clip_on=False,
                )  # fmt: skip
                note = fit.trim(f"{word} {at:.2f}", widths["water"] * 0.62, 5.6)
                ax_water.text(0.36, at, note, fontsize=5.6, color=WATER, va="center")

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
        ax.tick_params(axis="x", labelsize=5.8, length=2, pad=1)
        ax.grid(axis="x", color=GRID, lw=0.5)
        ax.set_axisbelow(True)

    notes: list[str] = []
    if h.water:
        notes.append(
            f"Groundwater first struck at {min(s for s, _r in h.water):.2f} m."
        )
    counts = [f"{len(h.strata)} strata"]
    if h.samples is not None:
        counts.append(f"{sum(len(s) for s in h.samples)} samples, by type per stratum")
    if not paged:
        counts.append(f"1 cm : {span / (body_in * 2.54):.2g} m")
    notes.append(" · ".join(counts))
    left_off = [
        f"{count} {what}"
        for count, what in (
            (undescribed, "description(s)"),
            (unlabelled, "base depth(s)"),
            (unlisted, "sample(s)"),
        )
        if count
    ]
    if left_off:
        notes.append("Not printed for want of room: " + ", ".join(left_off))
    if shortened:
        notes.append(f"{shortened} description(s) shortened to fit")
    notes += h.notes
    if colour:
        notes.append("Legend colour: " + ", ".join(h.colours))

    foot = fig.add_axes(
        (left, foot_bottom, right - left, foot_top - foot_bottom), label="footer"
    )
    foot.set(xlim=(0, 1), ylim=(0, 1))
    foot.set_xticks([])
    foot.set_yticks([])
    for side in foot.spines.values():
        side.set_linewidth(0.9)
    width_pt = (right - left) * A4[0] * 72 - 4 * _PAD_PT
    foot_in = (foot_top - foot_bottom) * A4[1]
    line_frac = 0.125 / foot_in
    room = max(1, int((foot_in - 0.12) / 0.125) - 1)
    lines, _cut = fit.wrap("  ·  ".join(notes), width_pt, 6.3, room)
    for row, line in enumerate(lines):
        foot.text(0.008, 1 - (row + 0.75) * line_frac, plain(line), fontsize=6.3, color=INK, va="center")  # fmt: skip
    where = f"Depth {w0:g} to {min(w1, h.depth):g} m of {h.depth:g} m  ·  Sheet {sheet[0]} of {sheet[1]}"
    if paged and overleaf:
        where += "  ·  continued overleaf"
    credit_w = fit.width(credit, 6.3) + 12 if credit else 0
    foot.text(0.008, 0.6 * line_frac, fit.trim(where, width_pt - credit_w, 6.3), fontsize=6.3, color=MUTED, va="center")  # fmt: skip
    if credit:
        foot.text(0.992, 0.6 * line_frac, plain(credit), fontsize=6.3, color=MUTED, va="center", ha="right")  # fmt: skip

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
    ``PROJ`` where it has them, and ``WSTG`` for a water column. ``loca``,
    ``proj``, ``samples`` and ``water`` pass those groups directly; any left
    out simply stays blank or drops its column. Data holding several
    holes needs ``hole`` to say which one to draw.
    ``unit`` names the heading holding each stratum's geological unit; consecutive
    strata sharing one are bracketed in a Geology column, and ``None`` leaves it out.
    A unit is named by ``unit_names`` (code to name), else by the data's own ``ABBR``,
    else by its code.
    ``tracks`` adds a column per test result. The legend is hatched by each
    stratum's principal soil or rock; ``colour=True`` also tints it by ``code``. Text is fitted to its cell by its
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
    water: Any = None,
    tracks: list[Track] | tuple[Track, ...] = (),
    code: str = "GEOL_LEG",
    top: str = "GEOL_TOP",
    base: str = "GEOL_BASE",
    desc: str = "GEOL_DESC",
    unit: str | None = "GEOL_GEOL",
    unit_names: Mapping[str, str] | None = None,
    credit: str | None = None,
    tile_mm: float = 2.5,
    colour: bool = False,
) -> Figure:
    """Draw one borehole on a single A4 sheet, at whatever scale fits it.

    For a hole too deep to read on one sheet, use ``borehole_log_pages``.
    """
    h = _read(
        geol,
        hole,
        loca,
        proj,
        samples,
        water,
        tracks,
        code,
        top,
        base,
        desc,
        unit,
        unit_names,
    )
    return _sheet(h, (0.0, h.depth), (1, 1), None, credit, tile_mm, colour)


def borehole_log_pages(
    geol: Any,
    *,
    scale: int = 50,
    hole: str | None = None,
    loca: Any = None,
    proj: Any = None,
    samples: Any = None,
    water: Any = None,
    tracks: list[Track] | tuple[Track, ...] = (),
    code: str = "GEOL_LEG",
    top: str = "GEOL_TOP",
    base: str = "GEOL_BASE",
    desc: str = "GEOL_DESC",
    unit: str | None = "GEOL_GEOL",
    unit_names: Mapping[str, str] | None = None,
    credit: str | None = None,
    tile_mm: float = 2.5,
    colour: bool = False,
) -> list[Figure]:
    """Draw one borehole at 1:``scale`` over as many A4 sheets as it needs.

    Each sheet's body is 20 cm tall, so 1:50 puts 10 m on a sheet. A stratum
    that crosses a sheet boundary is marked "(continued)" on the next sheet,
    and the last sheet rules off the end of the hole. Save the sheets as one
    PDF with ``save_pages``.
    """
    if scale <= 0:
        raise ValueError("scale is the N of 1:N and must be positive")
    h = _read(
        geol,
        hole,
        loca,
        proj,
        samples,
        water,
        tracks,
        code,
        top,
        base,
        desc,
        unit,
        unit_names,
    )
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
            colour,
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
