"""laterite-outcrop: a plasticity chart and a borehole strip log, in matplotlib."""

from .plasticity import a_line, plasticity_chart, u_line
from .striplog import strip_log

__all__ = ["a_line", "plasticity_chart", "strip_log", "u_line"]
__version__ = "0.0.1"
