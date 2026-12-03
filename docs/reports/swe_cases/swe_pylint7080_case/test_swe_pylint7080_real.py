import re
import sys
from pathlib import Path

REPO = Path(__file__).parent.parent / "repo_pylint7080"
sys.path.insert(0, str(REPO))

from pylint.lint.expand_modules import _is_ignored_file

PAT = re.compile(r"tests[/\\]functional")


def test_ignore_path_normalized():
    assert _is_ignored_file("./tests/functional/i.py", [], [], [PAT]) is True
    assert _is_ignored_file("tests/functional/i.py", [], [], [PAT]) is True
