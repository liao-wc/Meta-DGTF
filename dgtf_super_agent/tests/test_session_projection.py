# -*- coding: utf-8 -*-
import unittest

from dgtf_engine.sa.session_projection import (
    build_payload, compact_history, project_history)


def _hist(n=12):
    return [{"task": "任务%d" % i, "final": "结论%d" % i,
             "ts": 100 + i, "run_id": "run-%d" % i} for i in range(n)]


class TestSessionProjection(unittest.TestCase):
    def test_project(self):
        p = project_history(_hist(3))
        self.assertEqual(p["entries"], 3)
        self.assertEqual(p["tasks"], 3)
        self.assertEqual(p["with_final"], 3)
        self.assertGreater(p["chars"], 0)
        self.assertEqual(p["run_ids"], ["run-0", "run-1", "run-2"])
        self.assertEqual(p["last_task"], "任务2")

    def test_compact_keeps_recent_and_summarizes_old(self):
        hist = _hist(12)
        out = compact_history(hist, keep_recent=8)
        self.assertEqual(out["kept"], 8)
        self.assertEqual(out["dropped"], 4)
        self.assertEqual(out["history"][0]["task"], "任务4")
        self.assertEqual(out["history"][-1]["task"], "任务11")
        self.assertIn("更早会话摘要", out["memory"])
        self.assertIn("任务0", out["memory"])
        self.assertTrue(out["compacted"])
        self.assertEqual(len(hist), 12)  # 原列表未被修改

    def test_no_compaction_when_small(self):
        out = compact_history(_hist(3), keep_recent=8)
        self.assertFalse(out["compacted"])
        self.assertEqual(out["dropped"], 0)
        self.assertEqual(len(out["history"]), 3)

    def test_build_payload_merges_memory(self):
        out = build_payload(_hist(12), memory="长期记忆", keep_recent=8)
        self.assertIn("长期记忆", out["memory"])
        self.assertIn("更早会话摘要", out["memory"])
        self.assertEqual(len(out["history"]), 8)
        self.assertIn("projection", out)

    def test_short_summary_cap(self):
        hist = _hist(80)
        out = compact_history(hist, keep_recent=8, max_summary_chars=200)
        self.assertLessEqual(len(out["memory"]), 400)
        self.assertIn("更早会话摘要", out["memory"])


if __name__ == "__main__":
    unittest.main()
