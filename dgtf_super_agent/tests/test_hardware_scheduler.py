# -*- coding: utf-8 -*-
import unittest
from dgtf_engine.sa import hardware_scheduler as hs


class TestHardwareScheduler(unittest.TestCase):
    def test_choose_workers_bounded(self):
        c = hs.choose_workers()
        self.assertTrue(c.get("ok") or "workers" in c)
        self.assertGreaterEqual(int(c.get("workers") or 1), 1)
        self.assertLessEqual(int(c.get("workers") or 1), 8)

    def test_status_contract(self):
        s = hs.status()
        self.assertTrue(s.get("ok"))
        self.assertIn("choose", s)
        self.assertIn("last", s)


if __name__ == "__main__":
    unittest.main()
