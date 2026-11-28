import matplotlib
import pytest

matplotlib.use("Agg")


@pytest.fixture(autouse=True)
def default_style():
    """Run every test in matplotlib's own defaults, whatever this machine's rc file says.

    Text is fitted by its drawn width, so a machine-wide font setting would
    otherwise change what fits and make the tests pass on one machine only.
    """
    with matplotlib.rc_context():
        matplotlib.rcdefaults()
        yield
