"""laterite-outcrop: a plasticity chart and a borehole strip log, in matplotlib."""

from .patterns import primary_soil
from .plasticity import a_line, classify, plasticity_chart, u_line
from .striplog import strip_log

__all__ = [
    "a_line",
    "classify",
    "plasticity_chart",
    "primary_soil",
    "strip_log",
    "u_line",
]
__version__ = "0.0.1"
