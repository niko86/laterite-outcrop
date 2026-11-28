import matplotlib

matplotlib.use("Agg")

import pytest

from outcrop import a_line, plasticity_chart, strip_log, u_line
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
    assert sum(len(c.get_offsets()) for c in ax.collections) == 2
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
    assert any("1 stratum row(s)" in t.get_text() for t in ax.texts)


def test_strip_log_refuses_an_empty_log():
    with pytest.raises(ValueError):
        strip_log({"GEOL_TOP": [], "GEOL_BASE": [], "GEOL_LEG": [], "GEOL_DESC": []})
