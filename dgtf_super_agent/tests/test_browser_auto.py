# -*- coding: utf-8 -*-
import os
import unittest
from unittest import mock

from dgtf_super_agent.src import browser_auto


class TestBrowserAuto(unittest.TestCase):
    def test_status_contract(self):
        st = browser_auto.status()
        self.assertIn("open", st)

    def test_requires_url(self):
        self.assertFalse(browser_auto.goto("").get("ok"))
        self.assertFalse(browser_auto.fill("", "x").get("ok"))

    def test_headless_default(self):
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("DGTF_BROWSER_HEADLESS", None)
            self.assertTrue(browser_auto._headless_default())
        with mock.patch.dict(os.environ, {"DGTF_BROWSER_HEADLESS": "0"}):
            self.assertFalse(browser_auto._headless_default())


if __name__ == "__main__":
    unittest.main()
