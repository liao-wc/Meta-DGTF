# -*- coding: utf-8 -*-
"""SA V0.16.24 判据：小SA 自述真实性（在线双心跳 / 文件未知不宣称可用 / 状态新鲜 /
技能数量单一口径 / 能力问句不被学习事实截走）。

覆盖：
  A：在线需 daemon+guardian 均新鲜；只 daemon 新鲜/guardian 过期/缺失都答“未确认在线”；
     控制文件/state 读不到时答“未知”，不答“可用”；
  B：state 版本旧于 APP_VERSION 时 answer_query 先刷新再答；
  C：技能库 count 只取 lifecycle total（legacy 另列 legacy_count），不再 57 vs 33；
  D：“会不会打开浏览器”走 capability_check，不被 learning_recall 截成学习事实；
     “会不会用 git”仍可走 learning_recall；
  E：版本 ≥ 0.16.24。
"""
from __future__ import annotations

import json
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from dgtf_engine.sa import learning_recall as lr
from dgtf_engine.sa import xiaosa as xs


class _TruthCase(unittest.TestCase):
    def setUp(self):
        self.td = Path(tempfile.mkdtemp())
        self._orig = (xs.ROOT, xs.SELF_DIR, xs.STATE_PATH, xs.JOURNAL_PATH,
                      xs.AUTONOMY_DIR, xs.MAX_JOURNAL)
        xs.ROOT = self.td
        xs.SELF_DIR = self.td / "dgtf_memory" / "self"
        xs.STATE_PATH = xs.SELF_DIR / "state.json"
        xs.JOURNAL_PATH = xs.SELF_DIR / "journal.jsonl"
        xs.AUTONOMY_DIR = self.td / "dgtf_memory" / "autonomy"
        xs.MAX_JOURNAL = 5000
        xs.SELF_DIR.mkdir(parents=True, exist_ok=True)
        xs.AUTONOMY_DIR.mkdir(parents=True, exist_ok=True)
        (self.td / "dgtf_app").mkdir(parents=True, exist_ok=True)
        (self.td / "dgtf_app" / "server.py").write_text(
            'APP_VERSION = "9.9.9"\n', encoding="utf-8")
        st = xs._default_state()
        st["identity"]["version"] = "9.9.9"
        st["capabilities"] = [
            {"id": "browser", "label": "浏览器自动化", "available": False,
             "evidence": "selenium"},
            {"id": "desktop", "label": "桌面控制", "available": True,
             "evidence": "desktop"},
            {"id": "files", "label": "文件读写", "available": True,
             "evidence": "action_governor.file_*"},
        ]
        xs.save_state(st)
        self._obs = mock.patch(
            "dgtf_engine.sa.skill_lifecycle.observe_run", lambda *a, **k: {})
        self._obs.start()

    def tearDown(self):
        self._obs.stop()
        (xs.ROOT, xs.SELF_DIR, xs.STATE_PATH, xs.JOURNAL_PATH,
         xs.AUTONOMY_DIR, xs.MAX_JOURNAL) = self._orig

    def _hb(self, name, age_s):
        (xs.AUTONOMY_DIR / name).write_text(json.dumps({
            "ts": time.time() - age_s, "ticks": 3}), encoding="utf-8")


class TestRuntimeTruth(_TruthCase):
    def test_only_daemon_fresh_is_not_online(self):
        self._hb("daemon_heartbeat.json", 5)
        r = xs.answer_query("你现在在线吗")
        self.assertTrue(r.get("handled"))
        a = str(r.get("answer") or "")
        self.assertIn("未确认在线", a)
        self.assertNotIn("SA 在线状态：在线", a)

    def test_both_fresh_is_online(self):
        self._hb("daemon_heartbeat.json", 5)
        self._hb("guardian_heartbeat.json", 8)
        r = xs.answer_query("你现在在线吗")
        a = str(r.get("answer") or "")
        self.assertIn("SA 在线状态：在线", a)
        self.assertIn("daemon+guardian", a)
        self.assertNotIn("未确认在线", a)

    def test_stale_guardian_is_not_online(self):
        self._hb("daemon_heartbeat.json", 5)
        self._hb("guardian_heartbeat.json", 999)
        a = str(xs.answer_query("你现在在线吗").get("answer") or "")
        self.assertIn("未确认在线", a)
        self.assertNotIn("SA 在线状态：在线", a)

    def test_missing_control_and_state_are_unknown_not_available(self):
        # 没有控制文件/没有 state 文件时（清掉 state 后先不刷新，直接检查 runtime
        # 对不可读文件的措辞）；双心跳缺失也应未确认在线。
        a = str(xs.answer_query("守护状态怎么样").get("answer") or "")
        self.assertIn("未确认在线", a)
        self.assertIn("未知（控制文件未读取/损坏）", a)
        self.assertNotIn("可用（控制文件未读取", a)


class TestStaleStateRefresh(_TruthCase):
    def test_old_version_state_refreshed_before_answer(self):
        st = xs.load_state()
        st["identity"]["version"] = "0.0.0"
        xs.save_state(st)
        r = xs.answer_query("你是谁")
        self.assertTrue(r.get("handled"))
        self.assertIn("9.9.9", str(r.get("answer") or ""),
                      "自指回答应使用刷新后的当前版本")
        self.assertEqual(
            (xs.load_state().get("identity") or {}).get("version"), "9.9.9")


class TestSkillsSingleSource(_TruthCase):
    def test_skill_count_uses_lifecycle_total(self):
        legacy = xs.ROOT / "dgtf_memory" / "sa_skills.jsonl"
        legacy.write_text(
            json.dumps({"name": "legacy-a"}) + "\n" +
            json.dumps({"name": "legacy-b"}) + "\n", encoding="utf-8")
        fake = {"total": 3, "active": 1, "candidate": 1,
                "path": str(self.td / "dgtf_memory" / "self" / "skills.jsonl"),
                "skills": [{"name": "active-x", "status": "active"},
                           {"name": "cand-y", "status": "candidate"}]}
        with mock.patch("dgtf_engine.sa.skill_lifecycle.summary",
                        return_value=fake):
            sk = xs._skills_snapshot()
        self.assertEqual(sk["count"], 3, "count 只取 lifecycle total")
        self.assertEqual(sk["legacy_count"], 2)
        self.assertEqual(sk["active"], 1)
        self.assertEqual(sk["candidate"], 1)
        self.assertIn("skills.jsonl", sk["path"])
        self.assertIn("sa_skills.jsonl", sk["legacy_path"])


class TestCapabilityQuestion(_TruthCase):
    def test_learning_recall_skips_action_capability_queries(self):
        self.assertFalse(lr.answer("你会不会打开浏览器").get("handled"))
        self.assertFalse(lr.answer("你能不能操作窗口").get("handled"))
        self.assertTrue(lr.answer("你会不会用 git").get("handled"))

    def test_browser_question_answers_capability_not_learning_facts(self):
        r = xs.answer_query("你会不会打开浏览器")
        self.assertTrue(r.get("handled"))
        self.assertEqual(r.get("kind"), "capability_check")
        a = str(r.get("answer") or "")
        self.assertIn("浏览器自动化", a)
        self.assertIn("不可用/未安装依赖", a)
        self.assertIn("不等同于保证本次成功", a)
        self.assertNotIn("学习事实", a)

    def test_desktop_question_available(self):
        r = xs.answer_query("你能不能操作窗口")
        self.assertEqual(r.get("kind"), "capability_check")
        a = str(r.get("answer") or "")
        self.assertIn("桌面控制", a)
        self.assertIn("可用", a)


class TestVersion(unittest.TestCase):
    def test_semver_ge(self):
        from dgtf_engine.sa.version import SEMVER, VERSION
        self.assertGreaterEqual(
            tuple(int(x) for x in SEMVER.split(".")), (0, 16, 24))
        self.assertRegex(VERSION, r"^V\d+\.\d+\.\d+$")


if __name__ == "__main__":
    unittest.main()
