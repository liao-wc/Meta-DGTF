# -*- coding: utf-8 -*-
import json
import unittest
from pathlib import Path
from dgtf_engine.sa.mcp_client import MCPClient

ROOT = Path(__file__).resolve().parents[2]


class TestMCPDesktop(unittest.TestCase):
    def test_desktop_mcp_tools(self):
        cfg = json.loads((ROOT / "configs" / "mcp_desktop.json").read_text(
            encoding="utf-8"))["servers"]["sa-desktop"]
        c = MCPClient("desktop", [cfg["command"], *cfg["args"]],
                      cwd=cfg["cwd"], env=cfg.get("env"), timeout=90)
        try:
            tools = c.start()
            names = {t.get("name") for t in tools}
            for n in ("desktop_windows", "desktop_click", "desktop_type",
                      "desktop_capture", "desktop_hotkey", "desktop_close",
                      "desktop_open_path", "desktop_shell"):
                self.assertIn(n, names)
            r = c.call_tool("desktop_windows", {})
            self.assertTrue(r.get("ok"), r)
            self.assertIn("window_list", json.dumps(r, ensure_ascii=False))
            closed = c.call_tool("desktop_close", {"title": "不存在的窗口XYZ"})
            inner = json.loads(closed.get("output") or "{}")
            self.assertFalse(inner.get("ok"))
            self.assertTrue(inner.get("approval_required"))
        finally:
            c.close()


if __name__ == "__main__":
    unittest.main()
