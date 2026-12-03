# -*- coding: utf-8 -*-
import unittest

from dgtf_engine.sa.arch import preflight


class TestPreflight(unittest.TestCase):
    def test_app_actions(self):
        self.assertEqual(preflight.app_action("暂停目标")["name"], "goal_pause")
        self.assertEqual(preflight.app_action("恢复目标")["name"], "goal_resume")
        a = preflight.app_action("打开 Super Agent 配置")
        self.assertEqual(a["name"], "open_sheet")
        self.assertEqual(a["target"], "view-agent-config")
        self.assertIsNone(preflight.app_action("你好"))

    def test_classify(self):
        self.assertEqual(preflight.classify_executor("运行测试")[0], "dsh")
        self.assertEqual(preflight.classify_executor("运行测试", False)[0], "local")
        self.assertEqual(preflight.classify_executor("你好")[0], "local")

    def test_intent(self):
        self.assertEqual(preflight.intent("暂停目标")["kind"], "app_action")
        self.assertEqual(preflight.intent("运行测试")["kind"], "task")
        self.assertEqual(preflight.intent("你好")["kind"], "chat")


if __name__ == "__main__":
    unittest.main()
