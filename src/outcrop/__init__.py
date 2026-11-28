"""laterite-outcrop: a plasticity chart and a borehole strip log, in matplotlib."""

from importlib.metadata import version

from .log import Track, borehole_log
from .patterns import primary_soil
from .plasticity import a_line, classify, plasticity_chart, u_line
from .striplog import strip_log

__all__ = [
    "Track",
    "a_line",
    "borehole_log",
    "classify",
    "plasticity_chart",
    "primary_soil",
    "strip_log",
    "u_line",
]
__version__ = version("laterite-outcrop")
