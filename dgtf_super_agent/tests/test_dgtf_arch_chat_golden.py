# -*- coding: utf-8 -*-
"""Pure-chat golden parity gate: 32 frozen prompts must keep exact answers."""
from __future__ import annotations

import shutil
import tempfile
import unittest
from pathlib import Path

from dgtf_super_agent.tests import chat_golden_support as golden


class TestChatGoldenParity(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = Path(tempfile.mkdtemp(prefix="sa_golden_"))
        cls.cases = golden.load_cases()

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.root, ignore_errors=True)

    def test_corpus_is_frozen(self):
        self.assertEqual(len(self.cases), 32, "golden corpus count changed")
        ids = [str(x.get("id")) for x in self.cases]
        self.assertEqual(len(ids), len(set(ids)), "duplicate golden id")

    def test_pure_chat_answers_unchanged(self):
        for case in self.cases:
            with self.subTest(case=case.get("id")):
                out = golden.run_case(case, root=self.root)
                bad = golden.check_case(case, out)
                self.assertFalse(bad, "; ".join(bad))


if __name__ == "__main__":
    unittest.main()
