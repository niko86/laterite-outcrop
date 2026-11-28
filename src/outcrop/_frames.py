"""Read columns from whatever frame the caller has, without importing its library."""

from __future__ import annotations

import math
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
    for method in ("to_list", "tolist"):
        if hasattr(col, method):
            return getattr(col, method)()
    return list(col)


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
