"""Read columns from whatever frame the caller has, without importing its library."""

from __future__ import annotations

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


def numbers(values: list) -> list[float | None]:
    """Values as floats, with anything that is not a number left out as None.

    Public AGS data often types a numeric column as text, so a depth can arrive
    as ``"12.5"`` or as an empty string.
    """
    out: list[float | None] = []
    for v in values:
        try:
            out.append(None if v is None or v == "" else float(v))
        except (TypeError, ValueError):
            out.append(None)
    return out


def slots(keys: list) -> dict:
    """Assign each distinct key a colour by first appearance; extras share OTHER."""
    order: dict = {}
    for k in keys:
        if k not in order:
            order[k] = SERIES[len(order)] if len(order) < len(SERIES) else OTHER
    return order
