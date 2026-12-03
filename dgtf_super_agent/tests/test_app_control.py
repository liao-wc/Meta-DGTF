# -*- coding: utf-8 -*-
"""SA App 控制/命令执行入口测试。"""
from __future__ import annotations

import unittest
from pathlib import Path

from dgtf_engine.sa.arch.app_control import control

ROOT = Path(__file__).resolve().parents[2]


class TestAppControl(unittest.TestCase):
    def test_open_panel(self):
        out = control("打开 Super Agent 面板", root=ROOT)
        self.assertTrue(out.get("ok"))
        self.assertEqual(out.get("kind"), "app_action")
        self.assertEqual((out.get("action") or {}).get("target"), "view-agent")

    def test_refresh(self):
        out = control("刷新 App 全部数据", root=ROOT)
        self.assertEqual(out.get("action", {}).get("name"), "refresh_all")

    def test_command_dry_run(self):
        out = control("执行命令: python --version", root=ROOT)
        self.assertTrue(out.get("ok"))
        self.assertTrue(out.get("executed") is False)

    def test_command_blocked(self):
        out = control("执行命令: rm -rf /", root=ROOT)
        self.assertFalse(out.get("ok"))
        self.assertEqual(out.get("kind"), "command")

    def test_command_execute_safe(self):
        out = control("执行命令: python --version", root=ROOT,
                      execute_command=True)
        self.assertTrue(out.get("ok"), out)
        self.assertTrue(out.get("executed"))


if __name__ == "__main__":
    unittest.main()
