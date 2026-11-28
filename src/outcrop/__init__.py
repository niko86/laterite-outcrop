"""laterite-outcrop: a plasticity chart and a borehole strip log, in matplotlib."""

from importlib.metadata import version

from .log import Track, borehole_log, borehole_log_pages, save_pages
from .patterns import primary_soil
from .plasticity import a_line, classify, plasticity_chart, u_line
from .striplog import strip_log

__all__ = [
    "Track",
    "a_line",
    "borehole_log",
    "borehole_log_pages",
    "classify",
    "plasticity_chart",
    "primary_soil",
    "save_pages",
    "strip_log",
    "u_line",
]
__version__ = version("laterite-outcrop")
