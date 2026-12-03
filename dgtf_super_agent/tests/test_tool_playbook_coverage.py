# -*- coding: utf-8 -*-
"""Every desktop MCP tool must be documented in the operation playbook."""
from __future__ import annotations
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[2]
from dgtf_engine.sa import sa_desktop_mcp as desktop  # noqa: E402

class TestToolPlaybookCoverage(unittest.TestCase):
    def test_every_desktop_tool_documented(self):
        pb = json.loads((ROOT / "dgtf_memory" / "tool_playbook.json")
                        .read_text(encoding="utf-8"))
        rows = list(pb.get("tools") or [])
        names = [str(x.get("name") or "") for x in rows]
        missing = [t["name"] for t in desktop.TOOLS if t["name"] not in names]
        self.assertEqual(missing, [])
        self.assertEqual(len(names), len(set(names)))
        for row in rows:
            self.assertTrue(str(row.get("purpose") or "").strip())
            self.assertTrue(str(row.get("examples") or "").strip())

if __name__ == "__main__":
    unittest.main()
