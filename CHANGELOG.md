# Changelog

Notable changes to laterite-outcrop.

## 0.1.0 - 2026-11-28

First release.

- `borehole_log` and `Track`: a one-page log with a header from `PROJ` and
  `LOCA`, levels, a hatched legend, descriptions, samples and test columns.
- `plasticity_chart`: BS 5930 plasticity chart with the A-line, U-line and
  named zones; `a_line`, `u_line` and `classify` for the arithmetic.
- `strip_log`: one borehole's strata against depth with sample marks, and
  patterns for clay, silt, sand and gravel; `primary_soil` for the lookup.
- Type hints throughout, shipped with a `py.typed` marker.
- Missing values from pandas (NaN, NaT) are treated as missing throughout, and
  text taken from data is never read as maths.
