# -*- coding: utf-8 -*-
import unittest
from dgtf_super_agent.src import browser_auto


class TestBrowserAuto(unittest.TestCase):
    def test_status_contract(self):
        st = browser_auto.status()
        self.assertIn("open", st)

    def test_requires_url(self):
        self.assertFalse(browser_auto.goto("").get("ok"))
        self.assertFalse(browser_auto.fill("", "x").get("ok"))


if __name__ == "__main__":
    unittest.main()
