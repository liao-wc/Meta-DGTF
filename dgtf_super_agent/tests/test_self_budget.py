# -*- coding: utf-8 -*-
import tempfile
import unittest
from pathlib import Path

from dgtf_engine.sa import self_budget as sb


class TestSelfBudget(unittest.TestCase):
    def test_consume_and_limit(self):
        td = Path(tempfile.mkdtemp())
        d = sb.load(td)
        d["limits"]["self_iterations"] = 2
        sb.save(d, td)
        self.assertTrue(sb.consume("self_iterations", 1, td).get("ok"))
        self.assertTrue(sb.consume("self_iterations", 1, td).get("ok"))
        r = sb.consume("self_iterations", 1, td)
        self.assertFalse(r.get("ok"))
        self.assertEqual(r.get("error"), "budget_exceeded")
        self.assertEqual(sb.status(td)["remaining"]["self_iterations"], 0)

    def test_status_contract(self):
        td = Path(tempfile.mkdtemp())
        r = sb.status(td)
        self.assertTrue(r.get("ok"))
        self.assertIn("remaining", r)


if __name__ == "__main__":
    unittest.main()
