import matplotlib

matplotlib.use("Agg")

import numpy as np
import pytest

from outcrop import a_line, plasticity_chart, strip_log, u_line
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
