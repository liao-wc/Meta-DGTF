# -*- coding: utf-8 -*-
"""SA 控制 App / 执行命令的端到端判据（无 LLM、只读命令）。"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from dgtf_super_agent.src import executor_port  # noqa: E402
from dgtf_engine.sa.arch import preflight  # noqa: E402


class TestSAAppControl(unittest.TestCase):
    def test_app_action_open_panel(self):
        act = preflight.app_action("打开 Super Agent 面板")
        self.assertEqual(act.get("name"), "open_sheet")
        self.assertEqual(act.get("target"), "view-agent")

    def test_app_action_refresh(self):
        act = preflight.app_action("刷新 App 全部数据")
        self.assertEqual(act.get("name"), "refresh_all")

    def test_command_whitelist_and_execute(self):
        ok, why, argv = executor_port.resolve_cmd(
            {"cmd": "python --version"})
        self.assertTrue(ok, why)
        self.assertEqual(argv[0], "python")
        ok2, note = executor_port.apply_action(
            ROOT, {"op": "run_cmd", "cmd": "python --version"})
        self.assertTrue(ok2, note)

    def test_dangerous_command_blocked(self):
        ok, why, _ = executor_port.resolve_cmd({"cmd": "rm -rf /"})
        self.assertFalse(ok)


if __name__ == "__main__":
    unittest.main()
