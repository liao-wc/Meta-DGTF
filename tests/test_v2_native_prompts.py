# -*- coding: utf-8 -*-
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "dgtf_engine"))

from dgtf_v2.execution_plane import _NATIVE_PROMPTS


class TestV2NativePrompts(unittest.TestCase):
    def test_entries(self):
        for entry in ("0", "1", "both", "all"):
            self.assertIn(entry, _NATIVE_PROMPTS)
            system, schema = _NATIVE_PROMPTS[entry]
            self.assertTrue(system)
            self.assertIn("{", schema)
            self.assertIn("rendered", schema)


if __name__ == "__main__":
    unittest.main()
