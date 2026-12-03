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


class TestMoreActions(unittest.TestCase):
    def setUp(self):
        (WORK / 'sa_more_test.txt').write_text('hi there\n', encoding='utf-8')

    def tearDown(self):
        (WORK / 'sa_more_test.txt').unlink(missing_ok=True)

    def test_time(self):
        r = ca.simple_task_action('今天几号？')
        self.assertTrue(r and r.get('ok'), r)
        self.assertIn('年', r.get('answer', ''))
        self.assertIn('月', r.get('answer', ''))

    def test_delete_confirm_and_restore(self):
        r = ca.simple_task_action('删除 sa_more_test.txt 文件')
        self.assertTrue(r and r.get('ok'), r)
        self.assertIn('确认删除', r.get('answer', ''))
        self.assertTrue((WORK / 'sa_more_test.txt').is_file())
        r2 = ca.simple_task_action('确认删除 sa_more_test.txt')
        self.assertTrue(r2 and r2.get('ok'), r2)
        self.assertIn('回收站', r2.get('answer', ''))
        self.assertFalse((WORK / 'sa_more_test.txt').is_file())
        r3 = ca.simple_task_action('恢复最近删除的文件')
        self.assertTrue(r3 and r3.get('ok'), r3)
        self.assertTrue((WORK / 'sa_more_test.txt').is_file())

    def test_list_missing(self):
        r = ca.simple_task_action('列一下 no_such_dir_abc 目录下有哪些文件')
        self.assertTrue(r and not r.get('ok'), r)
        self.assertIn('失败', r.get('answer', ''))

    def test_summary_last_file(self):
        ca.simple_task_action('读一下 sa_more_test.txt 文件')
        r = ca.simple_task_action('总结这个文件')
        self.assertTrue(r and r.get('ok'), r)
        self.assertIn('hi there', r.get('answer', ''))

