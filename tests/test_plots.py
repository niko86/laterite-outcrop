import numpy as np
import pytest

from outcrop import (
    Track,
    a_line,
    borehole_log,
    borehole_log_pages,
    plasticity_chart,
    save_pages,
    strip_log,
    u_line,
)
from outcrop.patterns import marks, primary_soil
from outcrop.plasticity import classify


def test_lines_match_their_equations():
    assert a_line(20) == 0 and a_line(50) == pytest.approx(21.9)
    assert u_line(8) == 0 and u_line(50) == pytest.approx(37.8)


def test_classify_uses_the_a_line_and_the_bs5930_zones():
    assert classify(30, 15) == "CL"
    assert classify(45, 5) == "MI"
    assert classify(60, 40) == "CH"
    assert classify(95, 20) == "ME"


def test_chart_plots_text_typed_numbers_and_reports_what_it_dropped():
    frame = {"LLPL_LL": ["43", "", 57.0, None], "LLPL_PI": ["19", "5", 32.0, 1.0]}
    ax = plasticity_chart(frame)
    assert sum(np.shape(c.get_offsets())[0] for c in ax.collections) == 2
    assert any("2 row(s)" in t.get_text() for t in ax.texts)


def test_strip_log_runs_depth_downwards_and_skips_bad_strata():
    geol = {
        "GEOL_TOP": [0.0, 4.5, None],
        "GEOL_BASE": [4.5, 11.25, 12.0],
        "GEOL_LEG": ["401", "201", "201"],
        "GEOL_DESC": ["Very dense SAND", "Firm CLAY", "no top"],
    }
    ax = strip_log(geol, samples={"SAMP_TOP": [0.5, 2.0, "x"]})
    top, bottom = ax.get_ylim()
    assert top == 11.25 and bottom == 0
    assert len(ax.patches) == 2
    assert len(ax.collections) >= 2  # both strata are hatched
    assert any("1 stratum row(s)" in t.get_text() for t in ax.texts)


def test_strip_log_refuses_an_empty_log():
    with pytest.raises(ValueError, match="no strata"):
        strip_log({"GEOL_TOP": [], "GEOL_BASE": [], "GEOL_LEG": [], "GEOL_DESC": []})


def test_primary_soil_is_the_capitalised_one():
    assert primary_soil("Firm brown sandy CLAY with gravel") == "clay"
    assert primary_soil("Very dense silica medium SAND, with shells") == "sand"
    assert primary_soil("(MADE GROUND) Dark brown clayey sandy GRAVEL") == "made ground"
    assert primary_soil("Weak grey SANDSTONE") == "sandstone"
    assert primary_soil("grey sandy clay") is None  # lower case names a modifier
    assert primary_soil(None) is None


def test_an_ags_legend_code_names_the_pattern_when_the_description_does_not():
    assert primary_soil("fill", "102") == "made ground"
    assert primary_soil("", "401") == "sand"
    assert primary_soil("Stiff CLAY", "401") == "clay"  # the description wins
    assert primary_soil("", "A") is None


def test_every_named_pattern_draws_something():
    from outcrop.patterns import SOILS

    for soil in SOILS:
        drawn = [marks(soil, i, j) for i in range(2) for j in range(2)]
        assert any(lines or polys or ellipses for lines, polys, ellipses in drawn), soil


def test_pattern_marks_repeat_for_the_same_tile():
    assert marks("sand", 3, 7) == marks("sand", 3, 7)
    assert marks("sand", 3, 7) != marks("sand", 4, 7)
    assert marks("no such soil", 0, 0) == ([], [], [])


def test_borehole_log_fills_its_header_and_counts_what_it_drops():
    geol = {
        "LOCA_ID": ["BH1", "BH1", "BH1"],
        "GEOL_TOP": [0.0, 2.0, None],
        "GEOL_BASE": [2.0, 9.5, 12.0],
        "GEOL_LEG": ["A", "B", "B"],
        "GEOL_DESC": ["Loose brown SAND", "Stiff grey CLAY", "no top"],
    }
    loca = {"LOCA_ID": ["BH1"], "LOCA_GL": [12.5], "LOCA_FDEP": ["10.0"]}
    proj = {"PROJ_NAME": ["Test Site"], "PROJ_ID": ["P1"]}
    track = Track({"D": [1.0, 5.0], "V": [40.0, 90.0]}, "D", "V", "cu (kPa)")
    samples = {"SAMP_TOP": [1.0, 3.0], "SAMP_TYPE": ["U", "D"]}
    fig = borehole_log(geol, loca=loca, proj=proj, samples=samples, tracks=[track])
    assert len(col(fig, "track0").lines) == 3  # two stratum rules and the readings
    samples_text = " ".join(a.get_text() for a in col(fig, "samples").texts)
    assert "1 × U" in samples_text and "1 × D" in samples_text
    header = " ".join(t.get_text() for t in col(fig, "header").texts)
    assert "Test Site" in header and "BH1" in header and "12.50 m" in header
    assert col(fig, "depth").get_ylim() == (10.0, 0.0)  # runs to the final depth
    footer = all_text(fig)
    assert "1 stratum row(s)" in footer and "2 samples" in footer


def test_borehole_log_needs_only_geol():
    geol = {"GEOL_TOP": [0], "GEOL_BASE": [3], "GEOL_LEG": ["X"], "GEOL_DESC": [""]}
    assert borehole_log(geol).axes


def test_log_text_is_fitted_to_its_cell_by_drawn_width():

    from outcrop.log import _Fitter

    fit = _Fitter()
    assert fit.width("WWWW", 8) > 2 * fit.width("iiii", 8)
    trimmed = fit.trim("A very long client name indeed", 60, 8)
    assert trimmed.endswith("…") and fit.width(trimmed, 8) <= 60
    lines, cut = fit.wrap("one two three four five six seven", 50, 8, 2)
    assert len(lines) == 2 and cut and all(fit.width(x, 8) <= 50 for x in lines)


NAN = float("nan")
GEOL = {
    "GEOL_TOP": [0, 2],
    "GEOL_BASE": [2, 9],
    "GEOL_LEG": ["A", "B"],
    "GEOL_DESC": ["Soft CLAY", "SAND"],
}


def col(fig, name):
    return next(ax for ax in fig.axes if ax.get_label() == name)


def legend_labels(ax):
    legend = ax.get_legend()
    assert legend is not None
    return [t.get_text() for t in legend.get_texts()]


def all_text(fig):
    return " | ".join(t.get_text() for ax in fig.axes for t in ax.texts) + " | ".join(
        t.get_text() for t in fig.texts
    )


def test_nan_is_a_missing_value_not_a_reading():
    frame = {"LLPL_LL": [40, NAN, 50], "LLPL_PI": [20, 3, NAN], "g": ["a", NAN, NAN]}
    ax = plasticity_chart(frame, by="g")
    assert any("1 result(s) plotted; 2 row(s)" in t.get_text() for t in ax.texts)


def test_a_group_with_no_name_is_still_plotted_and_listed():
    frame = {"LLPL_LL": [40, 45], "LLPL_PI": [20, 3], "g": ["_a", None]}
    ax = plasticity_chart(frame, by="g")
    assert legend_labels(ax) == ["_a", "Unspecified"]


def test_groups_past_the_palette_share_one_legend_entry():
    frame = {"LLPL_LL": [40] * 11, "LLPL_PI": [20] * 11, "g": list("abcdefghijk")}
    labels = legend_labels(plasticity_chart(frame, by="g"))
    assert labels[-1] == "Other (3 groups)" and len(labels) == 9


def test_results_beyond_the_chart_are_counted():
    ax = plasticity_chart({"LLPL_LL": [40, 150], "LLPL_PI": [20, 90]})
    assert any("1 beyond the chart" in t.get_text() for t in ax.texts)


def test_missing_values_never_print_as_nan():
    geol = {**GEOL, "GEOL_LEG": [NAN, "B"], "GEOL_DESC": [NAN, "SAND"]}
    loca = {"LOCA_GL": [NAN], "LOCA_ENDD": [NAN], "LOCA_FDEP": [NAN]}
    samples = {"SAMP_TOP": [1.0, NAN], "SAMP_TYPE": [NAN, "U"]}
    track = Track({"D": [1, 2, 3], "V": [NAN, 10, "inf"]}, "D", "V", "v")
    fig = borehole_log(geol, loca=loca, samples=samples, tracks=[track])
    assert "nan" not in all_text(fig).lower()
    assert "nan" not in " ".join(t.get_text() for t in strip_log(geol).texts).lower()


def test_strata_with_tied_depths_and_missing_text_still_sort():
    geol = {
        "GEOL_TOP": [0, 0],
        "GEOL_BASE": [2, 2],
        "GEOL_LEG": ["A", None],
        "GEOL_DESC": ["x", None],
    }
    assert borehole_log(geol).axes and strip_log(geol).patches


@pytest.mark.parametrize("depth", [0.3, 701, 5000])
def test_any_depth_gets_a_scale(depth):
    geol = {
        "GEOL_TOP": [0],
        "GEOL_BASE": [depth],
        "GEOL_LEG": ["A"],
        "GEOL_DESC": ["CLAY"],
    }
    fig = borehole_log(geol)
    assert 3 <= len(col(fig, "depth").texts) <= 14


def test_a_dollar_sign_in_data_is_drawn_as_text():
    geol = {**GEOL, "GEOL_DESC": ["CLAY cost $5 x_{ and $", "SAND"]}
    fig = borehole_log(geol, proj={"PROJ_NAME": ["Site $1"]}, credit="$")
    fig.canvas.draw()
    strip_log(geol).figure.canvas.draw()


def test_a_long_description_is_fitted_quickly():
    import time

    geol = {
        "GEOL_TOP": [0, 1],
        "GEOL_BASE": [1, 30],
        "GEOL_LEG": ["A", "B"],
        "GEOL_DESC": ["word " * 400, "W" * 400],
    }
    start = time.perf_counter()
    fig = borehole_log(geol)
    assert time.perf_counter() - start < 3
    assert "description(s) shortened" in all_text(fig)


def test_overlapping_strata_count_a_sample_once():
    geol = {
        "GEOL_TOP": [0, 0],
        "GEOL_BASE": [5, 5.5],
        "GEOL_LEG": ["A", "B"],
        "GEOL_DESC": ["CLAY", "SAND"],
    }
    fig = borehole_log(geol, samples={"SAMP_TOP": [1, 2, 99]})
    text = all_text(fig)
    assert "2 samples" in text and "1 sample(s) in no stratum" in text


def test_a_stratum_too_thin_for_a_line_is_counted_not_overprinted():
    n = 150
    geol = {
        "GEOL_TOP": [i / 10 for i in range(n)],
        "GEOL_BASE": [(i + 1) / 10 for i in range(n)],
        "GEOL_LEG": ["A"] * n,
        "GEOL_DESC": ["CLAY"] * n,
    }
    assert "for want of room: 150 description(s)" in all_text(borehole_log(geol))


def test_readings_outside_the_hole_are_counted():
    track = Track({"D": [1, 50], "V": [5, 6]}, "D", "V", "v")
    assert "1 reading(s) outside" in all_text(borehole_log(GEOL, tracks=[track]))


def test_every_track_is_drawn_however_many_there_are():
    tracks = [Track({"D": [1], "V": [5]}, "D", "V", f"t{i}") for i in range(10)]
    fig = borehole_log(GEOL, tracks=tracks)
    assert all(len(col(fig, f"track{n}").lines) == 3 for n in range(10))


def test_strip_log_counts_samples_outside_the_log():
    ax = strip_log(GEOL, samples={"SAMP_TOP": [1, 50]})
    assert any("1 sample(s) outside" in t.get_text() for t in ax.texts)


def test_a_word_wider_than_its_room_is_trimmed_on_every_line():

    from outcrop.log import _Fitter

    fit = _Fitter()
    lines, cut = fit.wrap("W" * 80 + " tail end", 100, 8, 3)
    assert cut and all(fit.width(x, 8) <= 100 for x in lines)


def groups_of_two_holes():
    import polars as pl

    return {
        "LOCA": pl.DataFrame({"LOCA_ID": ["BH1", "BH2"], "LOCA_GL": [10.0, 20.0]}),
        "GEOL": pl.DataFrame(
            {
                "LOCA_ID": ["BH1", "BH2", "BH2"],
                "GEOL_TOP": [0.0, 0.0, 3.0],
                "GEOL_BASE": [4.0, 3.0, 8.0],
                "GEOL_LEG": ["A", "B", "C"],
                "GEOL_DESC": ["Soft CLAY", "Loose SAND", "Dense GRAVEL"],
            }
        ),
        "SAMP": pl.DataFrame(
            {
                "LOCA_ID": ["BH1", "BH2", "BH2"],
                "SAMP_TOP": [1.0, 1.0, 5.0],
                "SAMP_TYPE": ["U", "D", "D"],
            }
        ),
        "LLPL": pl.DataFrame(
            {
                "LOCA_ID": ["BH1", "BH2"],
                "LLPL_LL": [40.0, 55.0],
                "LLPL_PI": [20.0, 30.0],
            }
        ),
        "PROJ": pl.DataFrame({"PROJ_NAME": ["Two Hole Site"]}),
    }


def test_the_plots_take_the_dict_of_groups_laterite_returns():
    groups = groups_of_two_holes()
    fig = borehole_log(groups, hole="BH2")
    text = all_text(fig)
    assert "Two Hole Site" in text and "BH2" in text and "20.00 m" in text
    assert "Loose SAND" in text and "Soft CLAY" not in text
    assert "2 samples" in text
    assert len(strip_log(groups, hole="BH1").patches) == 1
    assert legend_labels(plasticity_chart(groups, by="LOCA_ID")) == ["BH1", "BH2"]


def test_several_holes_in_one_frame_must_be_told_apart():
    groups = groups_of_two_holes()
    with pytest.raises(ValueError, match="holds 2 holes"):
        borehole_log(groups)
    with pytest.raises(ValueError, match="holds 2 holes"):
        strip_log(groups["GEOL"])
    with pytest.raises(ValueError, match="no strata"):
        borehole_log(groups, hole="BH9")


def test_a_pyarrow_table_is_read_like_any_other_frame():
    pa = pytest.importorskip("pyarrow")
    table = pa.table(
        {
            "GEOL_TOP": [0.0],
            "GEOL_BASE": [2.0],
            "GEOL_LEG": [None],
            "GEOL_DESC": ["CLAY"],
        }
    )
    assert "CLAY" in all_text(borehole_log(table))


DEEP = {
    "GEOL_TOP": [0, 4, 12, 26],
    "GEOL_BASE": [4, 12, 26, 33.5],
    "GEOL_LEG": ["A", "B", "C", "D"],
    "GEOL_DESC": ["Soft CLAY", "Loose SAND", "Stiff CLAY", "Dense GRAVEL"],
}


def sheet_text(fig):
    return all_text(fig)


def test_a_scaled_log_runs_over_as_many_sheets_as_the_hole_needs():
    sheets = borehole_log_pages(DEEP, scale=50)  # 10 m a sheet, 33.5 m of hole
    assert len(sheets) == 4
    assert [col(fig, "depth").get_ylim() for fig in sheets] == [
        (10, 0),
        (20, 10),
        (30, 20),
        (40, 30),
    ]
    assert "2 of 4 at 1:50" in sheet_text(sheets[1])


def test_one_centimetre_on_a_scaled_sheet_is_the_scale_in_metres():
    (sheet,) = borehole_log_pages(
        {**DEEP, "GEOL_BASE": [4, 5, 6, 7], "GEOL_TOP": [0, 4, 5, 6]}
    )
    box = col(sheet, "depth").get_position()
    height_cm = box.height * sheet.get_figheight() * 2.54
    assert height_cm == pytest.approx(20.0, abs=0.01)


def test_a_stratum_crossing_a_sheet_is_marked_continued_and_closed_once():
    sheets = borehole_log_pages(DEEP, scale=50)
    first, second = sheet_text(sheets[0]), sheet_text(sheets[1])
    assert "Loose SAND" in first and "(continued)" not in first
    assert "continued overleaf" in first
    assert "(continued) Loose SAND" in second and "Stiff CLAY" in second
    assert (
        "12.00" not in first and "12.00" in second
    )  # the base is printed where it lies


def test_the_last_sheet_rules_off_the_end_of_the_hole():
    sheets = borehole_log_pages(DEEP, scale=50)
    assert "End of hole at 33.50 m" in sheet_text(sheets[-1])
    assert all("End of hole" not in sheet_text(fig) for fig in sheets[:-1])


def test_samples_and_readings_land_on_exactly_one_sheet():
    samples = {"SAMP_TOP": [1, 10, 15, 33.5], "SAMP_TYPE": ["U", "U", "U", "U"]}
    track = Track({"D": [5, 10, 25], "V": [1, 2, 3]}, "D", "V", "v")
    sheets = borehole_log_pages(DEEP, scale=50, samples=samples, tracks=[track])
    listed = [
        sum(
            int(t.get_text().split(" × ")[0])
            for t in col(fig, "samples").texts
            if " × " in t.get_text()
        )
        for fig in sheets
    ]
    assert listed == [1, 2, 0, 1]
    assert (
        len({col(fig, "track0").get_xlim() for fig in sheets}) == 1
    )  # one value scale throughout


def test_a_scale_that_would_take_absurdly_many_sheets_is_refused():
    kilometre = {
        "GEOL_TOP": [0],
        "GEOL_BASE": [1000],
        "GEOL_LEG": ["A"],
        "GEOL_DESC": ["CLAY"],
    }
    with pytest.raises(ValueError, match="sheets"):
        borehole_log_pages(kilometre, scale=5)
    with pytest.raises(ValueError, match="positive"):
        borehole_log_pages(DEEP, scale=0)


def test_sheets_save_as_one_pdf(tmp_path):
    path = tmp_path / "log.pdf"
    save_pages(borehole_log_pages(DEEP, scale=100), path)
    assert (
        path.read_bytes().count(b"/Type /Page\n")
        + path.read_bytes().count(b"/Type /Page ")
        >= 2
    )


def test_water_strikes_get_a_column_and_a_remark():
    water = {"WSTG_DPTH": [3.5, 7.0], "WSTG_ROSE": [3.3, None]}
    fig = borehole_log(GEOL, water=water)
    marks_drawn = col(fig, "water").lines
    assert len(marks_drawn) == 3  # two strikes and one rise
    assert "Groundwater first struck at 3.50 m." in all_text(fig)
    assert not [ax for ax in borehole_log(GEOL).axes if ax.get_label() == "water"]


def test_a_water_group_with_no_strikes_gets_no_column():
    fig = borehole_log(GEOL, water={"WSTG_DPTH": []})
    assert not [ax for ax in fig.axes if ax.get_label() == "water"]


UNITS = {
    "GEOL_TOP": [0, 2, 5, 9],
    "GEOL_BASE": [2, 5, 9, 20],
    "GEOL_LEG": ["A", "B", "B", "C"],
    "GEOL_DESC": ["Fill", "Stiff CLAY", "Very stiff CLAY", "SAND"],
    "GEOL_GEOL": ["MG", "LC", "LC", "TS"],
}


def test_consecutive_strata_sharing_a_unit_are_named_once():
    names = [t.get_text() for t in col(borehole_log(UNITS), "unit").texts]
    assert names == ["MG", "LC", "TS"]


def test_a_unit_is_spelt_out_from_the_names_given():
    fig = borehole_log(UNITS, unit_names={"LC": "London Clay"})
    assert "London Clay" in [t.get_text() for t in col(fig, "unit").texts]


def test_a_name_too_long_for_its_span_gives_way_to_the_code():
    fig = borehole_log(UNITS, unit_names={"MG": "Made Ground of great length"})
    assert "MG" in [t.get_text() for t in col(fig, "unit").texts]


def test_a_unit_is_spelt_out_from_the_datas_own_abbreviations():
    abbr = {
        "ABBR_HDNG": ["GEOL_GEOL", "GEOL_LEG"],
        "ABBR_CODE": ["TS", "TS"],
        "ABBR_DESC": ["Thanet Sand", "not this one"],
    }
    fig = borehole_log({"GEOL": UNITS, "ABBR": abbr})
    assert "Thanet Sand" in [t.get_text() for t in col(fig, "unit").texts]


def test_data_without_units_gets_no_geology_column():
    assert not [ax for ax in borehole_log(GEOL).axes if ax.get_label() == "unit"]
    assert not [
        ax for ax in borehole_log(UNITS, unit=None).axes if ax.get_label() == "unit"
    ]


def test_a_boundary_between_two_slivers_is_ruled_faintly():
    geol = {
        "GEOL_TOP": [0, 0.1, 0.2],
        "GEOL_BASE": [0.1, 0.2, 40],
        "GEOL_LEG": ["A", "B", "C"],
        "GEOL_DESC": ["Tarmac", "Concrete", "CLAY"],
    }
    rules = {
        line.get_ydata()[0]: line.get_linewidth()
        for line in col(borehole_log(geol), "desc").lines
    }
    assert (
        rules[0.1] < rules[0.2]
    )  # sliver over sliver, then sliver over a described one


def test_the_legend_is_plain_unless_colour_is_asked_for():
    plain_fill = col(borehole_log(GEOL), "legend").patches[0].get_facecolor()
    tinted = col(borehole_log(GEOL, colour=True), "legend").patches[0].get_facecolor()
    assert plain_fill[:3] == (1.0, 1.0, 1.0) and tinted[:3] != (1.0, 1.0, 1.0)
    assert "Legend colour: A, B" in all_text(borehole_log(GEOL, colour=True))


def test_header_text_never_runs_past_its_cell():
    long = "A VERY LONG PROJECT NAME THAT GOES ON AND ON " * 4
    fig = borehole_log(GEOL, proj={"PROJ_NAME": [long], "PROJ_ID": ["P" * 80]})
    from matplotlib.backends.backend_agg import FigureCanvasAgg

    canvas = FigureCanvasAgg(fig)
    canvas.draw()
    header = col(fig, "header")
    renderer = canvas.get_renderer()
    edge = header.transData.transform((0.63, 0))[0]  # where the right-hand labels begin
    name = next(t for t in header.texts if t.get_text().startswith("A VERY LONG"))
    assert name.get_window_extent(renderer).x1 <= edge


def test_strata_are_drawn_in_depth_order_whatever_order_the_file_has_them():
    """Public data is not always in depth order: a BGS export had 52 of 53 holes shuffled."""
    shuffled = {
        "GEOL_TOP": [6.0, 0.0, 2.5],
        "GEOL_BASE": [9.0, 2.5, 6.0],
        "GEOL_LEG": ["C", "A", "B"],
        "GEOL_DESC": ["Dense GRAVEL", "Soft CLAY", "Loose SAND"],
    }
    described = [t.get_text() for t in col(borehole_log(shuffled), "desc").texts]
    assert described == ["Soft CLAY", "Loose SAND", "Dense GRAVEL"]
    ax = strip_log(shuffled)
    to_data = ax.transData.inverted()
    bars = [
        tuple(
            round(float(v), 6)
            for v in sorted(to_data.transform(bar.get_extents())[:, 1])
        )
        for bar in ax.patches
    ]
    assert bars == [(0.0, 2.5), (2.5, 6.0), (6.0, 9.0)]  # top and base of each bar
