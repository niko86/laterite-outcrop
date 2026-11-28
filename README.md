# laterite-outcrop

An outcrop is where the ground shows itself. This library is where AGS4 data does: `import outcrop`.

Two small matplotlib plots for AGS4 geotechnical data.

- `plasticity_chart(llpl)`: plasticity index against liquid limit, with the
  A-line, the U-line and the BS 5930 plasticity zones.
- `strip_log(geol, samples=...)`: one borehole's strata as a column against
  depth, with sample depths marked. Strata described as CLAY, SILT, SAND or
  GRAVEL are hatched with that soil's pattern.

Both take any frame with named columns (polars, pandas, or a dict of lists),
default to the AGS4 heading names, and return the matplotlib axes so you can
keep styling. Numbers typed as text are read as numbers; rows that cannot be
plotted are left out and counted under the plot.

**Status: early scaffold.** Not published to PyPI. Install from source:

```bash
pip install "laterite-outcrop @ git+https://github.com/niko86/laterite-outcrop"
```

```python
import laterite
from outcrop import plasticity_chart, strip_log

frames = laterite.read("site.ags").at("LOCA", ["BH01"]).frames()

plasticity_chart(frames["LLPL"]).figure.savefig("plasticity.png", dpi=200)
strip_log(frames["GEOL"], samples=frames["SAMP"]).figure.savefig("log.png", dpi=200)
```

## Gallery

| `plasticity_chart` | `strip_log` |
|---|---|
| ![Plasticity chart](docs/plasticity.png) | ![Borehole strip log](docs/striplog.png) |

Data in both: Netherlands Enterprise Agency (RVO) / Fugro, Hollandse Kust (zuid)
Wind Farm Site III.

`examples/hkz3.py` renders both from a public Fugro dataset fetched with
[laterite-quarry](https://github.com/niko86/laterite-quarry).

## What this is not

`strip_log` is a figure for a notebook, a draft or a post. It is not a paged,
drawing-standard borehole log with a full symbol set, in-situ test columns and
continuation sheets.

## Related

- [laterite](https://github.com/niko86/laterite): read, validate and query AGS4.
- [laterite-quarry](https://github.com/niko86/laterite-quarry): fetch public AGS4 datasets.
- [laterite-forge](https://github.com/niko86/laterite-forge): generate synthetic AGS4.

## Developing

```bash
uv sync
uv run ruff check . && uv run ruff format --check . && uv run ty check && uv run pytest -q
```

MIT licensed.
