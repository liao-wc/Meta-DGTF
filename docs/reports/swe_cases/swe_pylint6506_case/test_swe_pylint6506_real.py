import contextlib
import io
import sys
from pathlib import Path

REPO = Path(__file__).parent.parent / "repo_pylint6506"
sys.path.insert(0, str(REPO))

from pylint.testutils._run import _Run as Run

EMPTY = str(Path(__file__).parent / "empty_mod.py")


def test_unknown_option_uses_argparse_error():
    err = io.StringIO()
    exited = False
    try:
        with contextlib.redirect_stderr(err):
            Run([EMPTY, "--unknown-option=yes"], exit=False)
    except SystemExit:
        exited = True
    text = err.getvalue()
    assert exited, ("no SystemExit; stderr=" + text[-500:])
    assert "usage: pylint" in text
    assert "Unrecognized option" in text
