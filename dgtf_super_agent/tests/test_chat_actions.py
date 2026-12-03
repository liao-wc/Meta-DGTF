# -*- coding: utf-8 -*-
"""对话文件快路径的单元测试。"""
from __future__ import annotations

import unittest
from pathlib import Path

from dgtf_super_agent.src.dgtf_arch import chat_actions as ca

WORK = Path(__file__).resolve().parents[2] / 'dgtf_memory' / 'evals' / 'work'
NAME = 'sa_chat_action_test.txt'


class TestFileAction(unittest.TestCase):
    def setUp(self):
        (WORK / NAME).unlink(missing_ok=True)

    def tearDown(self):
        (WORK / NAME).unlink(missing_ok=True)

    def test_write_then_read(self):
        r = ca.simple_file_action('写一个 %s 文件，内容 hi' % NAME)
        self.assertTrue(r and r.get('ok'), r)
        self.assertTrue((WORK / NAME).is_file())
        self.assertEqual((WORK / NAME).read_text(encoding='utf-8').strip(), 'hi')
        r2 = ca.simple_file_action('读一下 %s 文件' % NAME)
        self.assertTrue(r2 and r2.get('ok'), r2)
        self.assertIn('hi', r2.get('answer', ''))

    def test_unsafe_path_rejected(self):
        self.assertIsNone(ca.simple_file_action('写一个 ../evil.txt 文件，内容 x'))

    def test_non_file_returns_none(self):
        self.assertIsNone(ca.simple_file_action('你好'))
        self.assertIsNone(ca.simple_file_action('你能做什么'))


if __name__ == '__main__':
    unittest.main()


class TestGoalAndStatus(unittest.TestCase):
    def test_goal_create_and_list(self):
        r = ca.simple_task_action('帮我创建一个目标：测试对话目标')
        self.assertTrue(r and r.get('ok'), r)
        self.assertIn('目标建好了', r.get('answer', ''))
        r2 = ca.simple_task_action('看看我现在的目标')
        self.assertTrue(r2 and r2.get('ok'), r2)
        self.assertIn('测试对话目标', r2.get('answer', ''))

    def test_repo_status(self):
        r = ca.simple_task_action('帮我看下当前项目的仓库状态')
        self.assertTrue(r and r.get('ok'), r)
        self.assertIn('项目状态', r.get('answer', ''))

