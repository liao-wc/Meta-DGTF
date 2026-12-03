# -*- coding: utf-8 -*-
import tempfile
import unittest
from pathlib import Path

from dgtf_engine.sa import skill_lifecycle as sl


class TestSkillLifecycle(unittest.TestCase):
    def setUp(self):
        self.td = Path(tempfile.mkdtemp())
        self._orig = (sl.SKILLS_DIR, sl.SKILLS_PATH)
        sl.SKILLS_DIR = self.td / "self"
        sl.SKILLS_PATH = sl.SKILLS_DIR / "skills.jsonl"

    def tearDown(self):
        sl.SKILLS_DIR, sl.SKILLS_PATH = self._orig

    def test_candidate_to_active_and_retrieve(self):
        r = sl.propose("填写测试表单", "点击输入框并输入文字",
                       ["click", "type", "click"], ["mouse_click", "keyboard_type"],
                       "clicked:", ["docs/reports/x.json"])
        self.assertTrue(r.get("ok"))
        sid = r["skill"]["id"]
        self.assertEqual(r["skill"]["status"], "candidate")
        a = sl.validate(sid, True, "evidence1")
        b = sl.validate(sid, True, "evidence2")
        self.assertEqual(b["skill"]["status"], "active")
        hits = sl.retrieve("填写测试表单")
        self.assertTrue(any(x["id"] == sid for x in hits))
        self.assertIn("可复用技能", sl.prompt_block("填写测试表单"))

    def test_observe_run(self):
        run = {"id": "r1", "status": "done", "task": "桌面点击测试",
               "evidence": [{"type": "mouse_click"}, {"type": "keyboard_type"}]}
        r = sl.observe_run(run)
        self.assertTrue(r.get("ok"))
        self.assertTrue(r.get("skill") or r.get("created") is False)

    def test_fail_retires(self):
        sid = sl.propose("危险操作", "x", ["a"], ["shell"])["skill"]["id"]
        for i in range(2):
            sl.validate(sid, True, "ok")
        for i in range(3):
            r = sl.validate(sid, False, "fail")
        self.assertEqual(r["skill"]["status"], "retired")


if __name__ == "__main__":
    unittest.main()
