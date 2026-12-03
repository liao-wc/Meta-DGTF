# -*- coding: utf-8 -*-
import unittest
from unittest import mock
from dgtf_engine.sa import browser_mcp as bm


class TestBrowserGotoFallback(unittest.TestCase):
    def test_new_tab_when_tab_missing(self):
        calls = []

        def fake(tool, args=None, timeout=60):
            calls.append((tool, args))
            if tool == "tab_goto":
                return {"ok": False, "result": "Browser 1 tab 1 does not exist"}
            if tool == "tabs_new":
                return {"ok": True, "result": {"tab_id": 1,
                                               "url": args.get("url")}}
            if tool == "tab_focus":
                return {"ok": True, "result": {"applied": True}}
            return {"ok": False}

        with mock.patch.object(bm, "_session_call", side_effect=fake):
            r = bm.goto("https://example.com")
        self.assertTrue(r.get("ok"), r)
        self.assertEqual(r.get("opened_by"), "tabs_new")
        self.assertEqual([c[0] for c in calls],
                         ["tab_goto", "tabs_new", "tabs_get", "tab_focus"])
        self.assertTrue(r.get("focused"))


if __name__ == "__main__":
    unittest.main()
