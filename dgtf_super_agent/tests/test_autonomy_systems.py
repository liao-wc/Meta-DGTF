# -*- coding: utf-8 -*-
import json
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch
from concurrent.futures import ThreadPoolExecutor

import sys
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from dgtf_super_agent.src.retry import is_retryable, retry_call
from dgtf_super_agent.src.task_queue import TaskQueue
from dgtf_super_agent.src.llm import OpenAICompatibleClient


class _Resp:
    def __init__(self, payload):
        self._payload = payload
    def read(self):
        return json.dumps(self._payload).encode("utf-8")
    def __enter__(self):
        return self
    def __exit__(self, *args):
        return False


class TestAutonomySystems(unittest.TestCase):
    def test_retry(self):
        self.assertTrue(is_retryable("MALFORMED_RESPONSE"))
        state = {"n": 0}
        def f():
            state["n"] += 1
            if state["n"] < 2:
                raise RuntimeError("timeout")
            return "ok"
        self.assertEqual(retry_call(f, attempts=2, delay=0), "ok")

    def test_llm_tool_calls(self):
        payload = {"choices": [{"message": {
            "content": "",
            "tool_calls": [{"id": "c1", "type": "function",
                            "function": {"name": "read_file",
                                         "arguments": "{\"path\": \"README.md\"}"}}]}}]}
        client = OpenAICompatibleClient(base_url="http://127.0.0.1:1/v1", model="x")
        with patch("urllib.request.urlopen", return_value=_Resp(payload)):
            msg = client.chat([{"role": "user", "content": "x"}],
                              tools=[{"type": "function", "function": {"name": "read_file"}}])
        self.assertEqual(len(msg.tool_calls), 1)
        self.assertEqual(msg.tool_calls[0].function.name, "read_file")

    def test_queue_claim_atomic(self):
        path = Path(tempfile.mkdtemp()) / "q.json"
        q = TaskQueue(path)
        for i in range(5):
            q.enqueue("并发任务 %d" % i)
        with ThreadPoolExecutor(max_workers=5) as ex:
            rows = list(ex.map(lambda _: TaskQueue(path).claim(), range(5)))
        ids = [r["id"] for r in rows if r]
        self.assertEqual(len(ids), 5)
        self.assertEqual(len(set(ids)), 5)
        tasks = json.loads(path.read_text(encoding="utf-8"))["tasks"]
        self.assertEqual(sum(1 for x in tasks if x.get("status") == "running"), 5)

    def test_queue_recover(self):
        path = Path(tempfile.mkdtemp()) / "q.json"
        q = TaskQueue(path)
        row = q.enqueue("恢复", max_attempts=2)
        q.claim()
        tasks = json.loads(path.read_text(encoding="utf-8"))["tasks"]
        for t in tasks:
            t["started"] = time.time() - 3600
        q._save(tasks)
        self.assertEqual(len(q.recover_stale(60)), 1)
        self.assertEqual(q.get(row["id"])["status"], "queued")


if __name__ == "__main__":
    unittest.main()