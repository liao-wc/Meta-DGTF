import sys
from pathlib import Path

REPO = Path(__file__).parent.parent / "repo_pylint5859"
sys.path.insert(0, str(REPO))

from pylint.checkers import misc
from pylint.testutils import (
    CheckerTestCase,
    MessageTest,
    _tokenize_str,
    set_config,
)


class TestNonAlphanumericCodetag(CheckerTestCase):
    CHECKER_CLASS = misc.EncodingChecker

    @set_config(notes=["???"])
    def test_non_alphanumeric_codetag(self):
        code = """a = 1
                #???
                """
        with self.assertAddsMessages(
            MessageTest(msg_id="fixme", line=2, args="???", col_offset=17)
        ):
            self.checker.process_tokens(_tokenize_str(code))
