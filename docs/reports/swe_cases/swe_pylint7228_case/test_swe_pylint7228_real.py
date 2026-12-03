import contextlib
import io
import sys
from pathlib import Path

REPO = Path(__file__).parent.parent / "repo_pylint7228"
sys.path.insert(0, str(REPO))

from pylint.testutils._run import _Run as Run

EMPTY = str(Path(__file__).parent / "empty_mod.py")


def test_invalid_regex_option_errors_cleanly():
    err = io.StringIO()
    exited = False
    try:
        with contextlib.redirect_stderr(err):
            Run([EMPTY, r"--function-rgx=[\p{Han}a-z_]"], exit=False)
    except SystemExit:
        exited = True
    text = err.getvalue()
    assert exited, ("no SystemExit; stderr=" + text[-600:])
    assert "Error in provided regular expression" in text
