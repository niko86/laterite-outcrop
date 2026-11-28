"""The optional laterite door: an AGS4 file in, a plot out."""

import builtins

import numpy as np
import pytest

from outcrop import Track, ags

pytest.importorskip("laterite")


def group(code, headings, units, types, rows):
    quote = lambda cells: ",".join(f'"{c}"' for c in cells)  # noqa: E731
    lines = [quote(["GROUP", code]), quote(["HEADING", *headings])]
    lines += [quote(["UNIT", *units]), quote(["TYPE", *types])]
    lines += [quote(["DATA", *row]) for row in rows]
    return "\r\n".join(lines) + "\r\n"


@pytest.fixture
def site(tmp_path):
    text = "\r\n".join(
        [
            group(
                "PROJ",
                ["PROJ_ID", "PROJ_NAME"],
                ["", ""],
                ["ID", "X"],
                [["P1", "Harbour Road"]],
            ),
            group(
                "LOCA",
                ["LOCA_ID", "LOCA_GL", "LOCA_FDEP"],
                ["", "m", "m"],
                ["ID", "2DP", "2DP"],
                [["BH1", "12.50", "8.00"], ["BH2", "9.00", "5.00"]],
            ),
            group(
                "GEOL",
                ["LOCA_ID", "GEOL_TOP", "GEOL_BASE", "GEOL_DESC", "GEOL_LEG"],
                ["", "m", "m", "", ""],
                ["ID", "2DP", "2DP", "X", "PA"],
                [
                    ["BH1", "0.00", "3.00", "Soft brown CLAY", "201"],
                    ["BH1", "3.00", "8.00", "Dense grey SAND", "401"],
                    ["BH2", "0.00", "5.00", "Loose GRAVEL", "501"],
                ],
            ),
            group(
                "ISPT",
                ["LOCA_ID", "ISPT_TOP", "ISPT_NVAL"],
                ["", "m", ""],
                ["ID", "2DP", "0DP"],
                [["BH1", "2.00", "8"], ["BH1", "5.00", "31"]],
            ),
            group(
                "LLPL",
                ["LOCA_ID", "LLPL_LL", "LLPL_PI"],
                ["", "%", "%"],
                ["ID", "0DP", "0DP"],
                [["BH1", "45", "22"], ["BH2", "62", "35"]],
            ),
        ]
    )
    path = tmp_path / "site.ags"
    path.write_bytes(text.encode())
    return path


def texts(fig):
    return " | ".join(t.get_text() for ax in fig.axes for t in ax.texts) + " | ".join(
        t.get_text() for t in fig.texts
    )


def test_a_log_from_a_file_and_a_hole_id(site):
    fig = ags.borehole_log(
        site, "BH1", tracks=[Track("ISPT", "ISPT_TOP", "ISPT_NVAL", "SPT N")]
    )
    drawn = texts(fig)
    assert "Harbour Road" in drawn and "BH1" in drawn and "12.50 m" in drawn
    assert "Soft brown CLAY" in drawn and "Loose GRAVEL" not in drawn
    track = next(ax for ax in fig.axes if ax.get_label() == "track0")
    assert np.size(track.lines[-1].get_xdata()) == 2


def test_a_track_whose_group_the_hole_lacks_is_reported(site):
    fig = ags.borehole_log(
        site, "BH2", tracks=[Track("ISPT", "ISPT_TOP", "ISPT_NVAL", "N")]
    )
    assert "no readings to show for N" in texts(fig)


def test_strip_log_and_plasticity_chart_from_a_file(site):
    assert len(ags.strip_log(site, "BH1").patches) == 2
    legend = ags.plasticity_chart(site, by="LOCA_ID").get_legend()
    assert legend is not None
    assert [t.get_text() for t in legend.get_texts()] == ["BH1", "BH2"]


def test_an_open_laterite_file_is_used_as_it_is(site):
    import laterite

    assert ags.borehole_log(laterite.read(site), "BH2").axes


def test_without_laterite_the_error_says_how_to_get_it(site, monkeypatch):
    real = builtins.__import__

    def no_laterite(name, *args, **kwargs):
        if name == "laterite":
            raise ImportError(name)
        return real(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", no_laterite)
    with pytest.raises(ImportError, match=r"laterite-outcrop\[laterite\]"):
        ags.borehole_log(site, "BH1")
