import numpy as np
import pytest

from outcrop import Track, a_line, borehole_log, plasticity_chart, strip_log, u_line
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
    assert primary_soil("Firm brown sandy CLAY with gravel") == "CLAY"
    assert primary_soil("Very dense silica medium SAND, with shells") == "SAND"
    assert primary_soil("MADE GROUND: brick fill") is None
    assert primary_soil(None) is None


def test_pattern_marks_repeat_for_the_same_tile():
    assert marks("SAND", 3, 7) == marks("SAND", 3, 7)
    assert marks("SAND", 3, 7) != marks("SAND", 4, 7)
    assert marks("PEAT", 0, 0) == ([], [])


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
    assert len(fig.axes) == 7  # header, five fixed columns, one track
    assert len(fig.axes[6].lines) == 3  # two stratum rules and the readings
    samples_text = " ".join(a.get_text() for a in fig.axes[5].texts)
    assert "1 × U" in samples_text and "1 × D" in samples_text
    header = " ".join(t.get_text() for t in fig.axes[0].texts)
    assert "Test Site" in header and "BH1" in header and "12.50 m" in header
    assert fig.axes[1].get_ylim() == (10.0, 0.0)  # runs to the final depth
    footer = " ".join(t.get_text() for t in fig.texts)
    assert "1 stratum row(s)" in footer and "2 samples" in footer


def test_borehole_log_needs_only_geol():
    geol = {"GEOL_TOP": [0], "GEOL_BASE": [3], "GEOL_LEG": ["X"], "GEOL_DESC": [""]}
    assert borehole_log(geol).axes


def test_log_text_is_fitted_to_its_cell_by_drawn_width():
    from matplotlib.figure import Figure

    from outcrop.log import _Fitter

    fit = _Fitter(Figure())
    assert fit.width("WWWW", 8) > 2 * fit.width("iiii", 8)
    trimmed = fit.trim("A very long client name indeed", 60, 8)
    assert trimmed.endswith("…") and fit.width(trimmed, 8) <= 60
    lines, cut = fit.wrap("one two three four five six seven", 50, 8, 2)
    assert len(lines) == 2 and cut and all(fit.width(x, 8) <= 50 for x in lines)
