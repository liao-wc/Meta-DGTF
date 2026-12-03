# -*- coding: utf-8 -*-
import unittest
from dgtf_engine.sa.autonomy.review import Reviewer


class TestReviewerMcp(unittest.TestCase):
    def test_mcp_tool_verified(self):
        ev = [{"type": "mcp", "ok": True,
               "tool": "sa-desktop.desktop_shell",
               "output": " ____    _"}]
        r = Reviewer(required=True).review(
            {"title": "MCP运行pyfiglet", "objective": "通过 MCP 运行 pyfiglet"},
            {"evidence": ev}, {"ok": True, "evidence": ev}, use_model=False)
        self.assertTrue(r.get("ok"), r)
        self.assertIn("mcp_tool_verified", r.get("reasons") or [])


if __name__ == "__main__":
    unittest.main()
