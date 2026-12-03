# -*- coding: utf-8 -*-
import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
SERVER = ROOT / "scripts" / "dgtf_mcp_server.py"


class TestDgtfMcp(unittest.TestCase):
    def test_handshake_list_and_call(self):
        p = subprocess.Popen([sys.executable, str(SERVER)],
                             stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                             stderr=subprocess.PIPE, text=True,
                             encoding="utf-8", cwd=str(ROOT))
        def send(o):
            p.stdin.write(json.dumps(o, ensure_ascii=False) + "\n")
            p.stdin.flush()
        def recv():
            return json.loads(p.stdout.readline())
        try:
            send({"jsonrpc": "2.0", "id": 1, "method": "initialize",
                  "params": {"protocolVersion": "2024-11-05",
                             "capabilities": {},
                             "clientInfo": {"name": "test", "version": "1"}}})
            init = recv()
            self.assertEqual(init["result"]["serverInfo"]["name"], "dgtf-mcp")
            send({"jsonrpc": "2.0", "method": "notifications/initialized"})
            send({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
            names = {t["name"] for t in recv()["result"]["tools"]}
            self.assertEqual(names, {"dgtf_verify", "dgtf_engine",
                                     "dgtf_memory_recall",
                                     "dgtf_memory_remember"})
            send({"jsonrpc": "2.0", "id": 3, "method": "tools/call",
                  "params": {"name": "dgtf_verify",
                             "arguments": {"task": "检查答案",
                                           "answer": "这是一个有效答案。"}}})
            out = recv()["result"]
            self.assertFalse(out["isError"])
            payload = json.loads(out["content"][0]["text"])
            self.assertTrue(payload["ok"])
        finally:
            try:
                p.stdin.close()
            except Exception:
                pass
            try:
                p.wait(timeout=10)
            except Exception:
                p.kill()

    def test_inventory_lists_tools(self):
        from dgtf_engine.sa.mcp_client import inventory
        mock = ROOT / "dgtf_super_agent" / "tests" / "mock_mcp_server.py"
        out = inventory({"mock": {"command": [sys.executable, str(mock)]}},
                        timeout=10)
        self.assertTrue(out["ok"])
        self.assertEqual(out["count"], 1)
        row = out["servers"][0]
        self.assertTrue(row["ok"])
        self.assertTrue(row["tools"])


if __name__ == "__main__":
    unittest.main()
