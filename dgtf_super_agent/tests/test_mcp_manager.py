# -*- coding: utf-8 -*-
import json
import sys
import tempfile
import unittest
from pathlib import Path

from dgtf_super_agent.src.mcp_manager import MCPManager
from dgtf_engine.sa.mcp_client import load_mcp_servers

ROOT = Path(__file__).resolve().parents[2]
MOCK = ROOT / "dgtf_super_agent" / "tests" / "mock_mcp_server.py"


class TestMcpManager(unittest.TestCase):
    def test_start_list_stop(self):
        mgr = MCPManager()
        try:
            out = mgr.start({"mock": {"command": [sys.executable, str(MOCK)]}},
                            timeout=10)
            self.assertTrue(out["ok"])
            self.assertEqual(out["count"], 1)
            rows = mgr.list()["servers"]
            self.assertTrue(rows[0]["tools"])
            self.assertIn("mock", [r["name"] for r in rows])
        finally:
            mgr.close()
        self.assertEqual(mgr.list()["count"], 0)

    def test_bad_server_isolated(self):
        mgr = MCPManager()
        out = mgr.start({"bad": {"command": [sys.executable, "-c",
                                            "import sys; sys.exit(1)"]}},
                        timeout=5)
        self.assertEqual(out["count"], 1)
        self.assertFalse(out["servers"][0]["ok"])
        mgr.close()

    def test_load_servers_json(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "mcp.json"
            p.write_text(json.dumps({"servers": {"a": {"command": ["x"]}}}),
                         encoding="utf-8")
            self.assertIn("a", load_mcp_servers(p))


if __name__ == "__main__":
    unittest.main()
