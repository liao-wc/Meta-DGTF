# -*- coding: utf-8 -*-
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT))

from dgtf_engine.sa.code_gate import apply, propose  # noqa: E402


class TestCodeGate(unittest.TestCase):
    def test_propose_and_apply(self):
        root = Path(tempfile.mkdtemp())
        target = root / "sample.py"
        target.write_text("VALUE = 1\n", encoding="utf-8")
        row = propose(root, "sample.py", "VALUE = 1", "VALUE = 2",
                      "test patch")
        self.assertEqual(row.get("status"), "pending")
        res = apply(root, row["id"], run_tests=False)
        self.assertTrue(res.get("ok"), res)
        self.assertEqual(target.read_text(encoding="utf-8"), "VALUE = 2\n")

    def test_compile_failure_rolls_back(self):
        root = Path(tempfile.mkdtemp())
        target = root / "sample.py"
        target.write_text("VALUE = 1\n", encoding="utf-8")
        row = propose(root, "sample.py", "VALUE = 1",
                      "VALUE = = 2", "bad patch")
        res = apply(root, row["id"], run_tests=False)
        self.assertFalse(res.get("ok"))
        self.assertEqual(target.read_text(encoding="utf-8"), "VALUE = 1\n")


if __name__ == "__main__":
    unittest.main()
