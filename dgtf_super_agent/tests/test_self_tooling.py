# -*- coding: utf-8 -*-
import unittest
from dgtf_engine.sa import self_tooling as st


class TestSelfTooling(unittest.TestCase):
    def test_inventory_contract(self):
        inv = st.inventory()
        self.assertTrue(inv.get("ok"))
        tools = inv.get("tools") or {}
        for key in ("jq", "tabulate", "humanize", "rich", "winget"):
            self.assertIn(key, tools)
        self.assertTrue(tools["jq"]["available"])

    def test_dependency_status_contract(self):
        d = st.dependency_status()
        self.assertTrue(d.get("ok"))
        self.assertIn("missing", d)
        self.assertIn("present", d)
        self.assertIn("rich", d["present"])

    def test_real_local_tool_exercise(self):
        r = st.exercise()
        self.assertTrue(r.get("ok"), r)
        names = {c["name"] for c in r.get("checks") or []}
        self.assertIn("jq_parse", names)
        self.assertIn("tabulate_render", names)
        self.assertIn("humanize_time", names)
        self.assertIn("rich_render", names)


if __name__ == "__main__":
    unittest.main()
