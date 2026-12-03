# -*- coding: utf-8 -*-
import unittest
from dgtf_engine.sa import uia_ops as u


class TestUIAOps(unittest.TestCase):
    def test_available(self):
        self.assertTrue(u.available())

    def test_list_windows(self):
        rows = u.list_windows(20)
        self.assertTrue(rows)
        self.assertTrue(all("name" in r for r in rows))

    def test_status_contract(self):
        s = u.status()
        self.assertTrue(s.get("ok"))
        self.assertIn("last", s)


if __name__ == "__main__":
    unittest.main()
