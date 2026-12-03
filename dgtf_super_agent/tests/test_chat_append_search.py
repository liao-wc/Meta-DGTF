# -*- coding: utf-8 -*-
"""追加/搜索动作的单元测试。"""
import unittest
from pathlib import Path

from dgtf_super_agent.src.dgtf_arch import chat_actions as ca

WORK = Path(__file__).resolve().parents[2] / 'dgtf_memory' / 'evals' / 'work'
NAME = 'sa_chat_append_test.txt'


class TestAppendSearch(unittest.TestCase):
    def setUp(self):
        (WORK / NAME).write_text('hi\n', encoding='utf-8')

    def tearDown(self):
        (WORK / NAME).unlink(missing_ok=True)

    def test_append(self):
        r = ca.simple_task_action('把 %s 文件追加一行 world' % NAME)
        self.assertTrue(r and r.get('ok'), r)
        self.assertIn('world', (WORK / NAME).read_text(encoding='utf-8'))

    def test_search(self):
        r = ca.simple_task_action('在项目里搜索 chat_style 这个模块')
        self.assertTrue(r and r.get('ok'), r)
        self.assertIn('chat_style', r.get('answer', ''))


if __name__ == '__main__':
    unittest.main()


class TestCalculator(unittest.TestCase):
    def test_multiply(self):
        r = ca.simple_task_action('123 乘 456 等于多少？只给数字')
        self.assertTrue(r and r.get('ok'), r)
        self.assertEqual(r.get('answer'), '56088')

    def test_paren(self):
        r = ca.simple_task_action('(12+3)*4 等于多少')
        self.assertTrue(r and r.get('ok'), r)
        self.assertIn('60', r.get('answer', ''))

    def test_reject_injection(self):
        self.assertIsNone(ca.simple_task_action('__import__(1) 等于多少'))

