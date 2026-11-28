# Changelog

Notable changes to laterite-outcrop.

## 0.1.2 - 2026-11-28

No change to the library. The README now describes the Geology column and
`unit_names` that 0.1.1 added, says what the example script writes, and no
longer reuses the name `ags` for both a file handle and the module. The
example script asks for 0.1.1 or later.

## 0.1.1 - 2026-11-28

A log of a hole with many strata in few units read as the same thing said
again and again. These changes are all to `borehole_log` and
`borehole_log_pages`.

- A Geology column brackets consecutive strata that share a geological unit
  and names the unit once. It reads `GEOL_GEOL` (`unit=` picks another
  heading, `unit=None` leaves the column out) and appears only when the data
  has the heading. A unit is named from `unit_names=`, else from the data's
  own `ABBR`, else by its code.
- The boundary between two strata both too thin to describe is ruled faintly,
  so a run of thin strata no longer stacks hairlines across the sheet. The
  legend column still shows every boundary.
- A water group with no strikes in it no longer gets an empty Water column.
- The footer says what was left off for want of room in one line, not four.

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
