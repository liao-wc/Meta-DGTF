# -*- coding: utf-8 -*-
import tempfile
import unittest

from dgtf_super_agent.src.subagent_store import load, list_recent, save


class TestSubagentStore(unittest.TestCase):
    def test_save_load_list(self):
        with tempfile.TemporaryDirectory() as td:
            self.assertTrue(save(td, "sub-1", task="t", messages=[
                {"role": "system", "content": "s"},
                {"role": "assistant", "content": "a"}], output="done"))
            row = load(td, "sub-1")
            self.assertEqual(row["subagent_id"], "sub-1")
            self.assertEqual(row["output"], "done")
            self.assertEqual(len(row["messages"]), 2)
            rows = list_recent(td, 5)
            self.assertEqual(rows[0]["subagent_id"], "sub-1")

    def test_missing(self):
        with tempfile.TemporaryDirectory() as td:
            self.assertEqual(load(td, "nope"), {})
            self.assertEqual(list_recent(td), [])


class TestResumeSubagent(unittest.TestCase):
    class FakeLLM:
        total_tokens = 0
        cache_hit_tokens = 0
        cache_miss_tokens = 0
        last_usage = {}
        def __init__(self):
            self.calls = 0
        def chat(self, messages, **kwargs):
            self.calls += 1
            has_prior = any("继续任务" in str(m.get("content") or "")
                            for m in messages)
            return {"content": "resumed" if has_prior else "first",
                    "tool_calls": []}

    class T:
        root = "."
        permission = "read-only"
        search_fn = None
        approval_fn = None
        changed = []
        external_tools = {}
        backup_dir = ""
        tool_cache_hits = 0
        tool_cache_misses = 0
        calls = 0
        def specs(self):
            return []
        def close(self):
            pass

    def test_delegate_then_resume_keeps_context(self):
        from dgtf_engine.sa.autonomous import AutonomousPhaseExecutor
        with tempfile.TemporaryDirectory() as td:
            T = type("TT", (self.T,), {"root": td})
            ex = AutonomousPhaseExecutor(self.FakeLLM(), T(), "x",
                                         lambda ev: None, profile="standard")
            first = ex._delegate_task({"task": "第一段"})
            self.assertTrue(first.get("ok"))
            self.assertEqual(first.get("output"), "first")
            sid = first.get("subagent_id")
            self.assertTrue(sid)
            resumed = ex._delegate_task({"task": "第二段", "subagent_id": sid})
            self.assertTrue(resumed.get("ok"))
            self.assertEqual(resumed.get("output"), "resumed")
            from dgtf_super_agent.src.subagent_store import load
            row = load(td, sid)
            self.assertGreaterEqual(len(row.get("messages") or []), 4)


if __name__ == "__main__":
    unittest.main()
