"""Read columns from whatever frame the caller has, without importing its library."""

from __future__ import annotations

import math
from collections.abc import Mapping
from typing import Any

#: Categorical hues in a fixed order. A series keeps its slot for as long as it
#: is drawn, and a ninth series folds into OTHER rather than getting a new hue.
SERIES = (
    "#257de0",
    "#f47230",
    "#00b894",
    "#f2a600",
    "#ee7fac",
    "#008a17",
    "#6a4ce2",
    "#ec4647",
)
OTHER = "#9c9c9c"
INK = "#1f1f1f"
MUTED = "#6b6b6b"
GRID = "#e4e4e4"


def column(frame: Any, name: str) -> list:
    """One column as a plain list, from a polars or pandas frame or a dict of lists."""
    col = frame[name]
    # polars and pandas, numpy-backed pandas, then a pyarrow table from laterite.compat.
    for method in ("to_list", "tolist", "to_pylist"):
        if hasattr(col, method):
            return getattr(col, method)()
    return list(col)


def group(source: Any, code: str, marker: str) -> Any:
    """The frame for one AGS4 group, from a frame or from a dict of groups.

    ``source`` may be the group's own frame, or the ``{code: frame}`` dict that
    laterite's ``.frames()`` returns. The two are told apart by ``marker``, a
    heading the frame itself would have: a dict of lists holding ``GEOL_TOP`` is
    a frame, and a dict holding ``GEOL`` is a set of groups.
    """
    if isinstance(source, Mapping) and marker not in source and code in source:
        return source[code]
    return source


def other(source: Any, code: str) -> Any:
    """Another group out of the same dict of groups, or None if there is none."""
    if isinstance(source, Mapping) and code in source and len(code) == 4:
        return source[code]
    return None


class _Rows:
    """Some rows of a frame, read a column at a time."""

    def __init__(self, frame: Any, keep: list[int]) -> None:
        self._frame, self._keep = frame, keep

    def __getitem__(self, name: str) -> list:
        values = column(self._frame, name)
        return [values[i] for i in self._keep]


def for_hole(frame: Any, hole: str | None, key: str = "LOCA_ID") -> Any:
    """The rows of ``frame`` for one hole.

    A frame with no ``LOCA_ID`` column, or holding a single hole, is returned
    as it is. One holding several holes needs ``hole`` to say which: drawing
    them as one would stack different boreholes into a single log.
    """
    if frame is None:
        return None
    try:
        ids = [text(v) for v in column(frame, key)]
    except Exception:
        return frame
    found = sorted({i for i in ids if i})
    if hole is None:
        if len(found) > 1:
            shown = ", ".join(found[:4]) + (", …" if len(found) > 4 else "")
            raise ValueError(
                f"the data holds {len(found)} holes ({shown}); pass hole=... to pick one"
            )
        return frame
    return _Rows(frame, [i for i, v in enumerate(ids) if v == hole])


def is_blank(value: object) -> bool:
    """True for the ways a frame says "no value": None, "", NaN and NaT.

    pandas turns a missing value into NaN (or NaT for a date), which is not
    None and would otherwise be drawn as the text "nan".
    """
    if value is None or value == "":
        return True
    try:
        return bool(value != value)  # NaN and NaT are the values unequal to themselves
    except (TypeError, ValueError):
        return False


def text(value: object) -> str:
    """A value as text to draw, with a missing value as the empty string."""
    return "" if is_blank(value) else str(value)


def plain(value: str) -> str:
    """Text from data, made safe to draw: matplotlib would read a ``$`` as maths."""
    return value.replace("$", r"\$")


def numbers(values: list) -> list[float | None]:
    """Values as finite floats, with anything else left out as None.

    Public AGS data often types a numeric column as text, so a depth can arrive
    as ``"12.5"`` or as an empty string, and pandas supplies NaN for a gap.
    """
    out: list[float | None] = []
    for v in values:
        try:
            number = None if is_blank(v) else float(v)
        except (TypeError, ValueError):
            number = None
        out.append(number if number is not None and math.isfinite(number) else None)
    return out


def strata(
    geol: Any, top: str, base: str, code: str, desc: str | None
) -> tuple[list[tuple[float, float, str, str]], int]:
    """A hole's strata as (top, base, code, description), shallowest first.

    Also returns how many rows were left out for want of a usable top and base.
    """
    tops, bases = numbers(column(geol, top)), numbers(column(geol, base))
    codes = [text(c) for c in column(geol, code)]
    descs = [text(d) for d in column(geol, desc)] if desc else [""] * len(tops)
    rows = [
        (t, b, c, d)
        for t, b, c, d in zip(tops, bases, codes, descs, strict=True)
        if t is not None and b is not None and b > t
    ]
    return sorted(rows), len(tops) - len(rows)


def nice_step(span: float, most: int) -> float:
    """The smallest of 1, 2, 5 times a power of ten giving at most ``most`` steps."""
    power = 10.0 ** math.floor(math.log10(span / most)) if span > 0 else 1.0
    return next(m * power for m in (1, 2, 5, 10) if span / (m * power) <= most)


def slots(keys: list) -> dict:
    """Assign each distinct key a colour by first appearance; extras share OTHER."""
    order: dict = {}
    for k in keys:
        if k not in order:
            order[k] = SERIES[len(order)] if len(order) < len(SERIES) else OTHER
    return order
