# /// script
# requires-python = ">=3.12"
# dependencies = [
#     "laterite>=0.17.1",
#     "laterite-outcrop>=0.1.0",
#     "laterite-quarry[rvo]>=0.1.0",
# ]
# ///
"""Draw a borehole log, a strip log and a plasticity chart from public data.

Run it with uv, from anywhere; the header above installs what it needs:

    uv run examples/hkz3.py [output-dir]

The data is the Fugro Hollandse Kust (zuid) site III boreholes, published by
the Netherlands Enterprise Agency (RVO). laterite-quarry downloads it once and
keeps it; later runs make no requests.
"""

import sys
from pathlib import Path

import laterite
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import polars as pl
from laterite_quarry import cli as quarry
from laterite_quarry import store

from outcrop import (
    Track,
    borehole_log,
    borehole_log_pages,
    plasticity_chart,
    save_pages,
    strip_log,
)

out = Path(sys.argv[1]) if len(sys.argv) > 1 else Path()
out.mkdir(parents=True, exist_ok=True)
if quarry.main(["rvo", "pull", "hkz-wfs3-bh"]) != 0:
    sys.exit("could not fetch the dataset")
data = store.dataset_dir("rvo", "hkz-wfs3-bh")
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

ags = laterite.read(next(f for f in files if "BH01-SA" in f.name))
frames = ags.at("LOCA", ["HKZ3-BH01-SA"]).frames()

ax = strip_log(frames, code="GEOL_STAT", title="HKZ3-BH01-SA: strata by soil unit")
ax.figure.text(0.99, 0.01, credit, ha="right", fontsize=7, color="#6b6b6b")
ax.figure.savefig(out / "striplog.png", dpi=200)
plt.close(ax.figure)

tracks = [
    Track("LDEN", "SPEC_DPTH", "LDEN_BDEN", "Unit weight\n[kN/m³]"),
    Track("TRIT", "SPEC_DPTH", "TRIT_CU", "UU $c_u$\n[kPa]"),
]
fig = borehole_log(frames, proj=ags["PROJ"], tracks=tracks, credit=credit)
fig.savefig(out / "borehole_log.png", dpi=200)

# The same hole at a true 1:100, over as many sheets as it needs.
sheets = borehole_log_pages(
    frames, proj=ags["PROJ"], scale=100, tracks=tracks, credit=credit
)
save_pages(sheets, out / "borehole_log.pdf")
sheets[1].savefig(out / "borehole_log_sheet2.png", dpi=200)
