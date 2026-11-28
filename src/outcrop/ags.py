"""The same plots, straight from an AGS4 file. Needs the ``laterite`` extra.

``pip install "laterite-outcrop[laterite]"``, then::

    from outcrop import ags

    ags.borehole_log("site.ags", "BH01").savefig("BH01.pdf")

Everything else in outcrop works without laterite; only this module imports it.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from . import log as _log
from . import plasticity as _plasticity
from . import striplog as _striplog

if TYPE_CHECKING:
    from matplotlib.axes import Axes
    from matplotlib.figure import Figure


def _open(source: Any) -> Any:
    """A laterite file handle from a path, AGS4 text or bytes, or one already open."""
    if hasattr(source, "at") and hasattr(source, "groups"):
        return source
    try:
        import laterite
    except ImportError as e:
        raise ImportError(
            "reading an AGS4 file needs laterite: "
            'pip install "laterite-outcrop[laterite]"'
        ) from e
    return laterite.read(source)


def _hole(source: Any, hole: str) -> tuple[Any, dict]:
    ags = _open(source)
    frames = ags.at("LOCA", [hole]).frames()
    if "PROJ" in ags.groups:  # PROJ carries no LOCA_ID, so the fan-out leaves it out
        frames["PROJ"] = ags["PROJ"]
    return ags, frames


def borehole_log(source: Any, hole: str, **options: Any) -> Figure:
    """A one-page log of ``hole`` from an AGS4 file; options as for ``outcrop.borehole_log``.

    A ``Track`` may name its group instead of holding a frame:
    ``Track("ISPT", "ISPT_TOP", "ISPT_NVAL", "SPT N")``.
    """
    _ags, frames = _hole(source, hole)
    return _log.borehole_log(frames, hole=hole, **options)


def borehole_log_pages(
    source: Any, hole: str, *, scale: int = 50, **options: Any
) -> list[Figure]:
    """A log of ``hole`` at 1:``scale`` over as many sheets as it needs.

    Options as for ``outcrop.borehole_log_pages``.
    """
    _ags, frames = _hole(source, hole)
    return _log.borehole_log_pages(frames, hole=hole, scale=scale, **options)


def strip_log(source: Any, hole: str, **options: Any) -> Axes:
    """A strip log of ``hole`` from an AGS4 file; options as for ``outcrop.strip_log``."""
    _ags, frames = _hole(source, hole)
    return _striplog.strip_log(frames, hole=hole, **options)


def plasticity_chart(source: Any, **options: Any) -> Axes:
    """A plasticity chart of every ``LLPL`` result in an AGS4 file.

    Options as for ``outcrop.plasticity_chart``; ``by="LOCA_ID"`` colours by hole.
    """
    return _plasticity.plasticity_chart(_open(source)["LLPL"], **options)
