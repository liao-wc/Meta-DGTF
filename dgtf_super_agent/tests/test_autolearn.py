# -*- coding: utf-8 -*-
import json
import tempfile
import unittest
from pathlib import Path

from dgtf_app import autolearn


class TestAutoLearn(unittest.TestCase):
    def _events(self):
        return [
            {"type": "status", "phase": "turn_start", "seq": 1, "idx": 0},
            {"type": "user", "seq": 2, "idx": 0,
             "text": "来自Meta-DGTF app 的“DSH 本对话”入口任务。\n\n检查 README 第一行"},
            {"type": "thinking", "seq": 3, "idx": 0, "text": "先读文件"},
            {"type": "text", "seq": 4, "idx": 0, "text": "README 第一行是 Meta-DGTF。"},
            {"type": "status", "phase": "turn_end", "seq": 5, "idx": 0},
        ]

    def test_extract_turn(self):
        t = autolearn.extract_completed_turn(self._events())
        self.assertIsNotNone(t)
        self.assertEqual(t["task"], "检查 README 第一行")
        self.assertIn("README", t["answer"])

    def test_governed_prompt_task_extracted(self):
        ev = [
            {"type": "status", "phase": "turn_start", "seq": 1, "idx": 0},
            {"type": "user", "seq": 2, "idx": 0,
             "text": "【Super Agent 治理层】\n规则……\n任务：\n请只回复：收到。"},
            {"type": "text", "seq": 3, "idx": 0, "text": "收到。"},
            {"type": "status", "phase": "turn_end", "seq": 4, "idx": 0},
        ]
        turn = autolearn.extract_completed_turn(ev)
        self.assertEqual(turn["task"], "请只回复：收到。")

    def test_retry_prompt_task_extracted(self):
        ev = [
            {"type": "status", "phase": "turn_start", "seq": 1, "idx": 0},
            {"type": "user", "seq": 2, "idx": 0,
             "text": "【Super Agent 自我迭代】\n原任务：\n请只回复：收到。\n\n上一轮答案：\n收到。"},
            {"type": "text", "seq": 3, "idx": 0, "text": "收到。"},
            {"type": "status", "phase": "turn_end", "seq": 4, "idx": 0},
        ]
        turn = autolearn.extract_completed_turn(ev)
        self.assertEqual(turn["task"], "请只回复：收到。")

    def test_nested_retry_prompt_task_extracted(self):
        ev = [
            {"type": "status", "phase": "turn_start", "seq": 1, "idx": 0},
            {"type": "user", "seq": 2, "idx": 0,
             "text": "来自Meta-DGTF app 的入口任务。\n\n【Super Agent 自我迭代】\n"
                     "原任务：\n任务：\n来自 Super Agent（由 DSH 接管）：请只回复：收到。\n\n"
                     "上一轮答案：\n收到。"},
            {"type": "text", "seq": 3, "idx": 0, "text": "收到。"},
            {"type": "status", "phase": "turn_end", "seq": 4, "idx": 0},
        ]
        turn = autolearn.extract_completed_turn(ev)
        self.assertEqual(turn["task"], "请只回复：收到。")

    def test_goal_round_skipped(self):
        ev = self._events()
        ev[1]["text"] = "<goal_round>\nObjective: x"
        self.assertIsNone(autolearn.extract_completed_turn(ev))

    def test_learn_and_dedupe(self):
        root = Path(tempfile.mkdtemp())
        state = root / "state.json"
        log = root / "learning.jsonl"
        first = autolearn.learn("s1", self._events(), root=root,
                                state_path=state, log_path=log)
        self.assertTrue(first["learned"])
        self.assertIn("quality", first)
        second = autolearn.learn("s1", self._events(), root=root,
                                 state_path=state, log_path=log)
        self.assertFalse(second["learned"])
        self.assertEqual(second["reason"], "duplicate")
        self.assertTrue(state.exists())
        self.assertTrue(log.exists())
        row = json.loads(log.read_text(encoding="utf-8").splitlines()[0])
        self.assertEqual(row["session_id"], "s1")
        recent = autolearn.recent_learning(limit=10, session_id="s1", path=log)
        self.assertEqual(len(recent), 1)
        self.assertIn("README", recent[0].get("answer_preview") or "")
        self.assertIn(recent[0].get("gates_verdict") or "",
                      ("pass", "caveat", "blocked", ""))
        sample = autolearn.sample_learning(limit=5, session_id="s1", path=log)
        self.assertEqual(len(sample), 1)
        self.assertTrue(autolearn.mark_retry_queued(
            "s1", "检查 README 第一行", path=log))
        marked = autolearn.recent_learning(limit=1, session_id="s1", path=log)[0]
        self.assertTrue(marked.get("retry_queued"))
        stats = autolearn.learning_stats(session_id="s1", path=log)
        self.assertEqual(stats["total"], 1)
        self.assertEqual(stats["remembered"], 1)
        self.assertEqual(stats["blocked"], 0)

    def test_retry_prompt_and_claim_once(self):
        turn = autolearn.extract_completed_turn(self._events())
        prompt = autolearn.build_retry_prompt(turn, {"block": True, "keys": ["qtype"]})
        self.assertIn("未通过", prompt)
        self.assertIn("检查 README 第一行", prompt)
        state = Path(tempfile.mkdtemp()) / "state.json"
        self.assertTrue(autolearn.claim_retry("s1", turn["task"], state_path=state))
        self.assertFalse(autolearn.claim_retry("s1", turn["task"], state_path=state))

    def test_real_blocked_answer_sets_quality_and_retry(self):
        events = [
            {"type": "status", "phase": "turn_start", "seq": 1, "idx": 0},
            {"type": "user", "seq": 2, "idx": 0,
             "text": "成年人正常心率是多少次每分钟"},
            {"type": "text", "seq": 3, "idx": 0,
             "text": "成年人正常心率因年龄而异。"},
            {"type": "status", "phase": "turn_end", "seq": 4, "idx": 0},
        ]
        out = autolearn.learn("sim-blocked", events, persist=False)
        self.assertTrue(out["learned"])
        self.assertTrue(out["blocked"])
        self.assertEqual(out["quality"], 40)
        self.assertFalse(out["remembered"])
        turn = autolearn.extract_completed_turn(events)
        prompt = autolearn.build_retry_prompt(turn, out["gates"])
        self.assertGreater(len(prompt), 50)

    def test_search_evaluation_maintain(self):
        import time
        d = Path(tempfile.mkdtemp())
        log = d / "learning.jsonl"
        now = int(time.time())
        rows = [
            {"ts": now - 100, "session_id": "s1", "task": "检查 README",
             "quality": 80, "blocked": False, "remembered": True},
            {"ts": now - 90, "session_id": "s1", "task": "分析方案",
             "quality": 40, "blocked": True, "remembered": False},
            {"ts": 1, "session_id": "s1", "task": "旧任务",
             "quality": 10, "blocked": False, "remembered": True},
        ]
        log.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows),
                       encoding="utf-8")
        found = autolearn.search_learning("README", path=log)
        self.assertEqual(len(found), 1)
        ev = autolearn.evaluation(path=log, state_path=d / "state.json")
        self.assertEqual(ev["total"], 3)
        self.assertEqual(ev["blocked"], 1)
        self.assertAlmostEqual(ev["blocked_rate"], 0.3333, places=3)
        tr = autolearn.trend(days=7, path=log)
        self.assertEqual(sum(x["total"] for x in tr), 2)
        self.assertEqual(sum(x["blocked"] for x in tr), 1)
        aud = autolearn.audit(path=log)
        self.assertEqual(aud["total"], 3)
        self.assertGreaterEqual(aud["issue_count"], 1)
        out = autolearn.maintain(log_path=log, state_path=d / "state.json",
                                 max_age_days=1)
        self.assertEqual(out["before"], 3)
        self.assertEqual(out["after"], 2)


if __name__ == "__main__":
    unittest.main()
