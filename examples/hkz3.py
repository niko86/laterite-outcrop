"""Render both plots from the Fugro Hollandse Kust (zuid) site III boreholes.

Fetch the data first with laterite-quarry: ``quarry rvo pull hkz-wfs3-bh``.
Usage: ``python examples/hkz3.py <mirrored-dataset-dir> <output-dir>``
"""

import sys
from pathlib import Path

import laterite
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import polars as pl

from outcrop import plasticity_chart, strip_log

data, out = Path(sys.argv[1]), Path(sys.argv[2])
credit = (
    "Data: Netherlands Enterprise Agency (RVO) / Fugro, Hollandse Kust (zuid) WFS III"
)

files = sorted(data.glob("*.AGS"))
llpl = pl.concat(
    [laterite.read(f)["LLPL"] for f in files if "LLPL" in laterite.read(f).groups],
    how="diagonal_relaxed",
)
ax = plasticity_chart(llpl, title=f"Plasticity chart: {len(files)} offshore boreholes")
ax.figure.text(0.99, 0.01, credit, ha="right", fontsize=7, color="#6b6b6b")
ax.figure.savefig(out / "plasticity.png", dpi=200)
plt.close(ax.figure)

frames = (
    laterite.read(next(f for f in files if "BH01-SA" in f.name))
    .at("LOCA", ["HKZ3-BH01-SA"])
    .frames()
)
ax = strip_log(
    frames["GEOL"],
    samples=frames["SAMP"],
    code="GEOL_STAT",
    title="HKZ3-BH01-SA: strata by soil unit",
)
ax.figure.text(0.99, 0.01, credit, ha="right", fontsize=7, color="#6b6b6b")
ax.figure.savefig(out / "striplog.png", dpi=200)
