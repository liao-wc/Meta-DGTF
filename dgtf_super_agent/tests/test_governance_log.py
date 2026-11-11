# -*- coding: utf-8 -*-
import tempfile
import unittest
from pathlib import Path

from dgtf_app import governance_log as gl


class TestGovernanceLog(unittest.TestCase):
    def test_record_recent_last_filter(self):
        p = Path(tempfile.mkdtemp()) / "governance.jsonl"
        gl.record("s1", "检查 README", {"route": "执行型", "memory_hits": 2,
                                        "prompt_chars": 300}, path=p)
        gl.record("s2", "分析问题", {"route": "分析型", "memory_hits": 0,
                                     "prompt_chars": 200}, path=p)
        rows = gl.recent(limit=10, path=p)
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]["session_id"], "s2")
        only = gl.recent(limit=10, session_id="s1", path=p)
        self.assertEqual(len(only), 1)
        self.assertEqual(only[0]["route"], "执行型")
        self.assertEqual(gl.last(session_id="s1", path=p)["prompt_chars"], 300)

    def test_task_redaction(self):
        p = Path(tempfile.mkdtemp()) / "governance.jsonl"
        gl.record("s", "使用 sk-1234567890abcdef 和 token=abcdef",
                  {"route": "执行型"}, path=p)
        row = gl.last(path=p)
        self.assertNotIn("sk-1234567890abcdef", row["task"])
        self.assertNotIn("token=abcdef", row["task"])


if __name__ == "__main__":
    unittest.main()
