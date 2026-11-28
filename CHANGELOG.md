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
- Missing values (nulls, NaN, NaT) are treated as missing throughout, and
  text taken from data is never read as maths.
- Each plot takes one group's frame or the `{group: frame}` dict from
  laterite's `.frames()`; `hole=` picks one borehole out of data holding several.
- Optional `laterite` extra: `outcrop.ags` draws the same plots from an AGS4
  file and a hole ID. A `Track` may name its group by code.
- `borehole_log_pages` and `save_pages`: a log at 1:N over as many A4 sheets as
  the hole needs, with sheet numbers, continued strata and an end-of-hole rule.
- The log has a ruled header and footer, shaded column headings, a water
  column, and patterns for fifteen soils and rocks, chosen from the description
  or from an AGS legend code.
